// Dashboard: solo pinta lo que recibe de data.json (la lógica vive en dashboard/build.py).
const VISTAS = ["hoy", "plan", "progreso", "ayuda", "grupo", "viaje", "monito", "actividades", "sueno"];   // + #progreso/cuerpo
let datos = null;
let datosDesde = Date.now();   // when `datos` was last fetched (vistas.js `refrescarSiViejo`)
// Lo que cada vista vuelve a dibujar cuando ya tiene ancho (gráficas) o cambia el tamaño; lo llena su render.
const PINTAR = { hoy: [], plan: [], progreso: [], cuerpo: [], viaje: [] };   // `cuerpo` = subvista Cuerpo de Progreso

// --- utilidades (h, fmt, parseFecha y MESES viven en base.js) ---

function fechaCorta(iso) {
  const f = parseFecha(iso);
  return `${DIAS_LARGO[f.getDay()]} ${f.getDate()} ${MESES[f.getMonth()]}`;
}

function haceCuanto(iso) {
  if (!iso) return null;
  const t = Date.parse(iso.replace(/T(\d\d:\d\d)([+-]\d\d:\d\d)$/, "T$1:00$2"));
  if (Number.isNaN(t)) return null;
  const min = Math.max(0, Math.round((Date.now() - t) / 60000));
  if (min < 1) return T("sitio.hace_momento");
  if (min < 60) return T("sitio.hace_min", { n: min });
  if (min < 1440) return T("sitio.hace_h", { n: Math.round(min / 60) });
  return T("sitio.hace_d", { n: Math.round(min / 1440) });
}

// --- estado con ícono + texto ---

const badge = (clase, simbolo, etiqueta) => DS.insignia(clase, simbolo, etiqueta);

// --- vista Hoy ---

const ui = () => (datos && datos.ui) || { categorias: [], textos: {} };
const categoria = (id) => ui().categorias.find((c) => c.id === id) || { id, nombre: id, letra: id.slice(0, 2).toUpperCase(), clase: "azul" };

/** «¿Por qué?»: liga discreta a la lectura de Aprende de esa parte; Python elige cuál (`ui.porques`, solo en la web). Sin URL, nada. */
const ligaPorque = (url) => (url ? h("p", { class: "porque" }, h("a", { class: "liga", href: url }, T("sitio.porque"))) : null);
const porqueSesion = (n, id) => ((ui().porques || {}).sesiones || {})[`${n}/${id}`];

/** "Esfuerzo 8.7 · RPE 7" (el RPE solo si existe). */
const textoEsfuerzo = (x) => [x.esfuerzo != null ? T("sitio.esfuerzo", { v: fmt(x.esfuerzo, 1) }) : null, x.rpe != null ? T("sitio.rpe", { v: fmt(x.rpe, 0) }) : null].filter(Boolean).join(" · ");
const etiquetaPaso = (k) => (["warmup", "run", "walk", "cooldown"].includes(k) ? T(`sitio.paso.${k}`) : k);

function pasoLi(p) {
  if (p.kind === "repeat") {
    return h("li", {}, h("span", { class: "min" }, `${p.times}× (`), h("ul", {}, p.steps.map(pasoLi)), h("span", { class: "min" }, ")"));
  }
  const z = p.zone;
  // Mismos colores que la silueta de la sesión (zonas de Garmin); cada paso trae una sola zona.
  const color = z.startsWith("Z") ? `var(--g${z.slice(1, 2)})` : "var(--axis)";
  const nota = p.note && !(p.optional && p.nota_id === "opcional") && p.note !== etiquetaPaso(p.kind) ? ` · ${p.note}` : "";
  return h("li", {},
    h("span", { class: "min" }, `${p.minutes} min`),
    h("span", { class: "zchip" }, h("i", { style: `background:${color}`, "aria-hidden": "true" }), z),
    p.lpm ? h("span", { class: "lpm" }, `${p.lpm[0]}–${p.lpm[1]} ${T("sitio.lpm")}`) : null,
    h("span", { class: "nota" }, T(`sitio.sensacion.${z}`), " · ", etiquetaPaso(p.kind), p.optional ? ` ${T("sitio.paso.opcional")}` : "", nota));
}

const mmss = (seg) => {
  if (seg === null || seg === undefined) return "—";
  const t = Math.round(seg);
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
};

function barraRW(tr) {
  const total = tr.trote_min + tr.camina_min;
  return total <= 0 ? null : DS.barraTroteCaminata({ trote: Math.round(tr.trote_min), caminata: Math.round(tr.camina_min) });
}

function detalleTrote(u) {
  const tr = u.trote;
  if (!tr) return [h("p", { class: "nota" }, T("sitio.sin_tramos"))];
  const patron = tr.caminatas > 0
    ? T("sitio.patron", { c: T(tr.caminatas === 1 ? "sitio.caminata_1" : "sitio.caminata_n", { n: tr.caminatas }), a: mmss((tr.patron_trote_min || 0) * 60), b: mmss((tr.patron_camina_min || 0) * 60) })
    : T("sitio.sin_caminatas");
  const ritmo = tr.ritmo_trote_s
    ? (tr.fc_trote ? T("sitio.ritmo_trotando_fc", { r: mmss(U.pace(tr.ritmo_trote_s)), fc: fmt(tr.fc_trote, 0) }) : T("sitio.ritmo_trotando", { r: mmss(U.pace(tr.ritmo_trote_s)) })) + (u.caminadora ? ` · ${T("sitio.caminadora")}` : "")
    : null;
  return [barraRW(tr), h("p", { class: "nota" }, patron), ritmo ? h("p", {}, ritmo) : null].filter(Boolean);
}

// --- Sesiones del plan ---

/** Estado de una sesión del plan como {clase, simbolo, texto, etiqueta} para DS.filaSesion. */
function estadoSesion(est) {
  if (!est) return null;
  if (est.estado === "pendiente") return { clase: "nd", simbolo: "—", texto: T("sitio.ses.pendiente"), etiqueta: T("sitio.ses.pendiente_e") };
  if (est.estado === "no_hecha") return { clase: "nd", simbolo: "✗", texto: T("sitio.nohecha"), etiqueta: T("sitio.nohecha_e") };
  // the first week back from an injury: an unfinished session is the plan working (easing in), not a reprimand
  if (est.estado === "incompleta" && ui().regreso) {
    return { clase: "nd", simbolo: "·", texto: T("sitio.ses.vuelta_suave"), etiqueta: T("sitio.ses.vuelta_suave_e") };
  }
  if (est.estado === "incompleta") return { clase: "nd", simbolo: "!", texto: T("sitio.ses.incompleta"), etiqueta: T("sitio.ses.incompleta_e") };
  if (est.ajustada) return { clase: "ok", simbolo: "✓", texto: T("sitio.ses.ajustada"), etiqueta: T("sitio.ses.ajustada_e") };
  return { clase: "ok", simbolo: "✓", texto: T("sitio.ses.hecha"), etiqueta: T("sitio.ses.hecha_e") };
}

/** Sesión de calidad: estructura legible y zona objetivo con sus lpm. */
function bloqueCalidad(s) {
  if (!s || !s.objetivo) return null;
  const o = s.objetivo;
  return h("div", { class: "calidad" }, h("p", { class: "b-t" }, s.estructura),
    h("p", { class: "nota" }, T("sitio.zona_objetivo", { z: o.zona, lpm: o.lpm ? ` (${o.lpm[0]}–${o.lpm[1]} ${T("sitio.lpm")})` : "", min: o.minutos })));
}

/** Título y silueta a color de la sesión; los minutos y la zona de cada tramo van escritos arriba (sin leyenda). */
function bloqueSilueta(ses) {
  if (!ses || !ses.silueta || !ses.silueta.length) return null;
  return h("div", { class: "bloque-sil" }, ses.titulo ? h("p", { class: "titulo-sil" }, ses.titulo) : null,
    DS.silueta(ses.silueta, { alto: 40, conTip: true, rachas: ses.rachas, con_calentamiento: ses.con_calentamiento, con_enfriamiento: ses.con_enfriamiento }), leyendaRachas(ses.rachas));
}

/** Leyenda de una silueta compacta (más de una zona: arriba solo van los minutos): color, zona y sus lpm. */
function leyendaRachas(rachas) {
  if (!rachas || rachas.length <= 1) return null;
  const lpm = {};
  for (const r of rachas) lpm[r.zona] = lpm[r.zona] || r.lpm;
  return DS.leyenda(Object.keys(lpm).sort().map((z) =>
    [`var(--g${z.slice(1)})`, [h("b", {}, z), lpm[z] ? h("small", {}, ` ${lpm[z][0]}–${lpm[z][1]}`) : null]]));
}

/** Lo que la silueta no dice. Sesión sencilla (hasta 3 rachas, sin repeticiones): solo las notas de sus pasos
 *  ("Trote: arranca suave…"). Si no, la lista de pasos dentro de un "Ver pasos" cerrado. */
function detallePasos(ses) {
  const pasos = ses.steps || [];
  if ((ses.rachas || []).length <= 3 && !pasos.some((p) => p.kind === "repeat")) {
    const notas = pasos.filter((p) => p.note && p.nota_id !== "opcional" && p.note !== etiquetaPaso(p.kind)).map((p) => {
      const tipo = etiquetaPaso(p.kind);
      return h("p", { class: "nota" }, `${tipo[0].toUpperCase()}${tipo.slice(1)}${p.optional ? ` ${T("sitio.paso.opcional")}` : ""}: ${p.note}`);
    });
    const zonas = [...new Set(pasos.map((p) => p.zone).filter(Boolean))];
    return h("div", { class: "notas-paso" }, ...zonas.map((z) => h("p", { class: "nota" }, `${z} · ${T(`sitio.sensacion.${z}`)}`)), ...notas);
  }
  return DS.desplegable({ titulo: T("sitio.ver_pasos"), liga: true }, h("ul", { class: "pasos-ses" }, pasos.map(pasoLi)));
}

/** Cuerpo de una sesión del plan, lo que se ve al abrirla: silueta, pasos y versión suave. */
function cuerpoPlan(s) {
  return [bloqueSilueta(s), bloqueCalidad(s), s.nota ? h("p", { class: "nota" }, s.nota) : null, detallePasos(s), versionSuave(s)].filter(Boolean);
}

function versionSuave(s) {
  return s.easy ? DS.desplegable({ titulo: T("sitio.version_suave", { min: s.easy.minutes }), liga: true }, bloqueSilueta(s.easy), detallePasos(s.easy)) : null;
}

/** Fila de una sesión del plan, cerrada: nombre, minutos y estado; al abrirla, silueta, pasos y versión suave. */
function filaSesion(s, est, extra = {}) {
  return DS.filaSesion({ nombre: s.name, minutos: s.minutes, estado: estadoSesion(est), cuerpo: cuerpoPlan(s), ...extra });
}

const nombreSesion = (estado, id) => ((estado || []).find((e) => e.id === id) || {}).name;

/** Saludo de Hoy. El nombre NUNCA viene en data.json: la web lo pone en `<main data-nombre>` (solo en tu propia página). La 2.ª línea la arma Python (`hoy.titular`); su ranura siempre existe. */
function saludoHoy(d) {
  const nombre = ($("app") && $("app").dataset.nombre) || "";
  const titulo = h("h1", {}, nombre ? T("sitio.hoy.hola", { nombre }) : T("sitio.hoy.hola_sin"));
  const masLarga = ((d.hoy && d.hoy.mas_larga) || []).map((m) => h("p", { class: "hoy-estado" }, textoMasLarga(m)));
  return h("header", { class: "hoy-saludo ancha" }, titulo,
    h("p", { class: "hoy-estado" }, (d.hoy && d.hoy.titular) || "\u00a0"), ...masLarga);
}

/** The one thing waiting for the person (`ui.pendiente`, decided in Python: a pet to choose, a trip to pick, a group without route).
 *  A fixed-height link line (two lines at most); nothing when there is nothing. */
function lineaPendiente() {
  const p = ui().pendiente;
  if (!p || !p.texto || !p.href) return null;
  const texto = h("span", { class: "pendiente-t" }, p.texto);
  const clase = p.tipo === "mascota" ? "pendiente ancha premio" : "pendiente ancha";
  return h("a", { class: clase, href: p.href }, texto, h("span", { "aria-hidden": "true" }, "›"));
}

/** Aviso que se puede dar por «Entendido» (solo en tu propia cuenta de la web). Python da `ui.avisos[id]` = huella de lo que dice;
 *  si ya lo diste por visto con esa huella no se pinta, y si cambió, vuelve. Sin huella o sin sesión propia, sale normal. */
function avisoCerrable(id, props) {
  const huella = (ui().avisos || {})[id], app = $("app");
  let ocultos = {};
  try { ocultos = JSON.parse(app.dataset.avisosOcultos || "{}"); } catch (e) { /* sin mapa: nada oculto */ }
  if (huella && ocultos[id] === huella) return null;
  if (!huella || ui().coach || !app.dataset.csrf) return DS.aviso(props);   // al coach, sin «Entendido»: se guardaría en su cuenta
  const entendido = async () => {
    const res = await accion(null, () => fetchRed("/avisos/ocultar", { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ csrf: app.dataset.csrf, id, huella }) }), { clave: `avisos-ocultar-${id}` });
    if (!res.ok) return;
    app.dataset.avisosOcultos = JSON.stringify({ ...ocultos, [id]: huella });
    repintarVistas();   // el hueco se cierra
  };
  return DS.aviso({ ...props, onEntendido: entendido });
}

/** True when the person hid the notice `id` with the fingerprint Python sent in `ui.avisos` (cards with «Ocultar»). */
function avisoOculto(id) {
  const huella = (ui().avisos || {})[id];
  let ocultos = {};
  try { ocultos = JSON.parse($("app").dataset.avisosOcultos || "{}"); } catch (e) { /* no map: nothing hidden */ }
  return !huella || ocultos[id] === huella;
}

/** «Ocultar» of a card (`ui.avisos[id]` = its fingerprint), stored on the account. Null for a coach or without a session. */
function botonOcultar(id) {
  const huella = (ui().avisos || {})[id], app = $("app");
  if (!huella || ui().coach || !app.dataset.csrf) return null;
  const enviar = () => fetchRed("/avisos/ocultar", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ csrf: app.dataset.csrf, id, huella }),
  });
  const ocultar = async () => {
    const res = await accion(null, enviar, { clave: `avisos-ocultar-${id}` });
    if (!res.ok) return;
    let ocultos = {};
    try { ocultos = JSON.parse(app.dataset.avisosOcultos || "{}"); } catch (e) { /* no map */ }
    app.dataset.avisosOcultos = JSON.stringify({ ...ocultos, [id]: huella });
    repintarVistas();
  };
  return DS.boton(T("sitio.mientras.ocultar"), { variante: "texto", chico: true, onclick: ocultar });
}

/** «Mientras no estabas» (`ui.mientras`, Python decides the rows): plain text, no animation; a link to the passport and «Ocultar». */
function tarjetaMientras() {
  const m = ui().mientras;
  if (!m || !m.filas || !m.filas.length || avisoOculto("mientras")) return null;
  const filas = m.filas.map((fila) => h("li", {}, fila));
  if (m.mas) filas.push(h("li", { class: "nota" }, m.mas));
  const textoEnlace = m.enlace || T("sitio.mientras.pasaporte");   // the group line points to the group's trip, not to the passport
  const pasaporte = DS.boton(textoEnlace, { variante: "texto", chico: true, href: m.href });
  return DS.tarjeta({ clase: "mientras ancha" },
    h("div", { class: "card-cab" }, h("h3", { class: "card-t" }, m.titulo)),
    h("ul", { class: "mientras-filas" }, ...filas),
    h("div", { class: "botones" }, pasaporte, botonOcultar("mientras")));
}

/** Minutes as «1 h 05 min» or «40 min». */
function textoMinutos(minutos) {
  const min = Math.round(minutos || 0);
  if (min < 60) return T("sitio.min_n", { n: min });
  return T("sitio.h_min", { h: Math.floor(min / 60), m: String(min % 60).padStart(2, "0") });
}

/** «Tu febrero» (`hoy.tu_mes`, Python decides): the month that ended, told like the weekly card. «Ocultar» hides it. */
function tarjetaTuMes(d) {
  const r = (d.hoy || {}).tu_mes;
  if (!r || avisoOculto("mes")) return null;
  const tiempo = textoMinutos(r.minutos);
  const larga = r.larga;
  const claveLarga = larga && larga.tipo === "caminata" ? "sitio.mes.larga_caminata" : "sitio.ts.larga";
  const lineas = [
    h("p", { class: "big" }, r.cuenta || Tn("sitio.ts.dias", r.dias_activos || 0)),
    h("p", {}, Tn("sitio.ts.dias", r.dias_activos || 0)),
    h("p", {}, Tm("sitio.ts.cifras", { km: fmt(U.dist(r.km)), t: tiempo })),
    larga ? h("p", {}, Tm(claveLarga, { km: fmt(U.dist(larga.km)) })) : null,
    r.llegadas ? h("p", {}, Tn("sitio.mes.llegadas", r.llegadas)) : null,
    r.vs ? h("p", { class: "nota" }, Tm("sitio.mes.mas", { km: fmt(U.dist(r.vs.km)), mes: r.vs.mes })) : null,
  ];
  return DS.tarjeta({ clase: "tu-mes ancha" },
    h("div", { class: "card-cab" }, h("h3", { class: "card-t" }, r.titulo)),
    ...lineas,
    h("div", { class: "botones" }, botonOcultar("mes")));
}

/** «Repetir semanas» (Hoy, tras dos días en rojo): abre el diálogo con las opciones; la persona elige desde qué semana (ver `abrirRepetirRetomar`). */
function accionRepetir(t) {
  if (!t.repetir || !ui().propuesta_url || !$("app").dataset.csrf) return null;
  return { texto: T("sitio.hoy.repetir"), onclick: () => abrirRepetirRetomar() };
}

/** «Llevas N días sin correr»: repetir desde la semana X (misma vista previa) o crear un plan nuevo. Nada se aplica solo. */
function avisoRetomar(d) {
  const r = d.hoy && d.hoy.retomar;
  if (!r) return null;
  const app = $("app"), u = ui(), nuevo = u.plan_nuevo_url || u.plan_url || "/plan/nuevo";
  const puede = u.propuesta_url && app.dataset.csrf;
  const botones = h("div", { class: "botones" },
    puede ? DS.boton(r.accion === "repetir" ? T("sitio.hoy.retomar_repetir") : T("sitio.hoy.retomar", { x: r.semana }), { variante: "sec",
      onclick: () => abrirRepetirRetomar(r.accion === "repetir" ? { accion: "repetir" } : { accion: "retomar", semana: r.semana }) }) : null,
    DS.boton(T("sitio.hoy.retomar_nuevo"), { variante: "sec", href: nuevo }));
  return avisoCerrable("retomar", { clase: "warn", simbolo: "!", extra: "ancha", texto: [h("strong", {}, T("sitio.hoy.retomar_t", { n: r.dias })), botones] });
}

const nombrePrueba = (tipo) => T(`sitio.prueba.${tipo}`);

/** "7:42 /km", "93 % de trote" o "25:00" según la prueba. */
function valorPrueba(tipo, v) {
  return tipo === "trote_continuo" ? (v >= 95 ? T("sitio.prueba.seguidos", { v: fmt(v, 0) }) : T("sitio.prueba.pct_trote", { v: fmt(v, 0) })) : tipo === "5k" ? tiempoLargo(v) : `${mmss(U.pace(v))} ${U.paceLabel()}`;
}

/** Tarjeta "Plan terminado": resultado de la prueba contra el inicio (o contra la prueba anterior) y el siguiente paso. */
function tarjetaPlanTerminado(d) {
  const t = d.hoy.tarjeta;
  if (t.tipo !== "plan_terminado") return null;
  const p = t.prueba;
  const c = DS.tarjeta({ titulo: T("sitio.fin.titulo"), clase: "ancha plan-fin" });
  if (t.carrera) {   // the race line, then congratulation, pace and record (Python wrote them)
    const detalles = [t.carrera.felicitacion, t.carrera.ritmo, t.carrera.record].filter(Boolean);
    c.append(h("p", { class: "big" }, t.carrera.texto), ...detalles.map((texto) => h("p", { class: "nota" }, texto)));
  }
  if (!p && t.con_prueba !== false) c.append(DS.estado("nd", "—", T("sitio.fin.falta"), T("sitio.estado.falta")));
  else if (p) {
    c.append(h("p", { class: "big" }, p.valor == null ? T("sitio.fin.sin_resultado", { p: nombrePrueba(p.tipo) }) : valorPrueba(p.tipo, p.valor)),
      h("p", { class: "nota" }, T("sitio.fin.prueba", { p: nombrePrueba(p.tipo), fecha: fechaCorta(p.fecha), km: p.km ? ` · ${fmt(U.dist(p.km), 2)} ${U.label()}` : "" })));
    if (p.base && p.dif != null) {
      const donde = p.base.fuente === "prueba" ? T("sitio.fin.prueba_del", { fecha: fechaCorta(p.base.fecha) }) : p.base.fuente === "mejor_5k" ? T("sitio.fin.mejor5k", { fecha: fechaCorta(p.base.fecha) }) : T("sitio.fin.inicio");
      const mag = p.tipo === "trote_continuo" ? T("sitio.fin.puntos", { v: fmt(Math.abs(p.dif), 0) }) : p.tipo === "5k" ? tiempoLargo(Math.abs(p.dif)) : T("sitio.fin.spkm", { v: fmt(U.pace(Math.abs(p.dif)), 0) });
      const mejor = T(p.tipo === "trote_continuo" ? "sitio.fin.mas_trote" : "sitio.fin.mas_rapido"), peor = T(p.tipo === "trote_continuo" ? "sitio.fin.menos_trote" : "sitio.fin.mas_lento");
      c.append(p.mejor == null ? DS.estado("nd", "=", T("sitio.fin.igual", { donde, v: valorPrueba(p.tipo, p.base.valor) }), T("sitio.estado.igual"))
        : DS.estado(p.mejor ? "ok" : "warn", p.mejor ? "✓" : "!", T("sitio.fin.comp", { mag, dir: p.mejor ? mejor : peor, donde, v: valorPrueba(p.tipo, p.base.valor) }), T(p.mejor ? "sitio.estado.mejor" : "sitio.estado.peor")));
    } else if (!p.base) c.append(h("p", { class: "nota" }, T("sitio.fin.sin_base")));
  }
  c.append(h("p", {}, t.siguiente || T("sitio.fin.siguiente"),
    t.siguiente_url ? [" · ", h("a", { href: t.siguiente_url }, T("sitio.fin.armar"))] : null));
  return c;
}

/** La línea de resumen de una semana («1 corrida · 24 min · 3.1 km · 94 % trote»): la usan Esta semana y Semana pasada. `extra` = items al final. */
/** «Sin corridas» only for someone who runs; a walker (no plan, or no training tab) gets «Sin actividad». */
function textoSinActividad() {
  const camina = ui().sin_plan || (typeof hayEntreno === "function" && !hayEntreno());
  return T(camina ? "sitio.dia.sin_act" : "sitio.sin_corridas");
}

function lineaSemana(st, vacio, extra = [], clase = "titular") {
  st = st || {};
  const km = st.km_todo != null ? st.km_todo : st.km;   // runs and walks together (Python decides the count text in `cuenta`)
  const hayActividad = st.cuenta || st.corridas;
  const partes = hayActividad
    ? [st.cuenta || Tn("sitio.corrida", st.corridas),
      st.corridas && st.minutos != null ? T("sitio.min_n", { n: fmt(st.minutos, 0) }) : null,
      km != null ? Tm("sitio.km_n", { n: fmt(U.dist(km)) }) : null,
      st.pct_trote != null ? T("sitio.trote_pct", { v: fmt(st.pct_trote, 0) }) : null, ...extra].filter(Boolean)
    : [vacio];
  return h("p", { class: clase }, partes.join(" · "));
}

/** Resumen de la semana pasada (calculado en Python): el veredicto en dos líneas y, al abrir, el mismo resumen que Esta semana. */
function resumenSemanaPasada(d) {
  const r = d.hoy.semana_pasada;
  if (!r) return null;
  const sug = r.sugerencia, idxPasada = semanasHoy(d).findIndex((x) => x.inicio === r.inicio);
  const tiene = r.sesiones_total != null;
  const pct = tiene && r.pct != null ? r.pct : 0;
  const minutos = (r.stats || {}).minutos || 0;
  const bajo = (r.intensidad || {}).sin_fc ? null : (r.intensidad || {}).bajo;   // no heart-rate data that week: no zone percentage
  const resumen = lineaSemana(r.stats, textoSinActividad(), bajo != null ? [T("sitio.sp.bajas", { v: fmt(bajo, 0) })] : [], "sp-resumen");
  const verSemana = () => { semIdx = idxPasada; pintarSemana(d); const x = $("hoy-semana"); if (x && x.firstElementChild) x.firstElementChild.scrollIntoView({ behavior: "smooth", block: "start" }); };
  // La línea 2 vive en el summary: tocar «Entendido» no debe abrir ni cerrar el detalle.
  const linea2 = !sug ? null : sug.tipo === "sigue" ? h("p", { class: "sp-sigue" }, sug.texto)
    : avisoCerrable("sugerencia", { clase: "warn", simbolo: "!", extra: "una-linea", texto: sug.titulo || sug.texto });
  if (linea2 && sug.tipo !== "sigue") linea2.addEventListener("click", (e) => e.preventDefault());
  return DS.tarjeta({ clase: "semana-pasada" }, DS.desplegable({ clase: "cab-d",
    titulo: h("span", { class: "sp-cab" },
      h("span", { class: "sp-linea" }, tiene ? T("sitio.sp.t_sesiones", { a: r.sesiones_hechas, b: r.sesiones_total }) : T("sitio.sp.t_min", { n: fmt(minutos, 0) })),
      tiene ? h("span", { class: `sem-barra${pct >= 100 ? " completa" : ""}`, role: "img", "aria-label": T("sitio.sp.t_sesiones", { a: r.sesiones_hechas, b: r.sesiones_total }) }, h("i", { style: `width:${pct}%` })) : null,
      r.faltaron ? h("span", { class: "sp-falto" }, r.faltaron) : null,   // which sessions were missed (Python wrote it)
      linea2) },
  h("div", { class: "sp-cuerpo" },
    r.nota ? h("p", { class: "nota" }, r.nota) : null,
    sug && sug.tipo !== "sigue" && sug.titulo ? h("p", { class: "nota" }, sug.texto) : null,
    resumen,
    idxPasada >= 0 ? DS.boton(T("sitio.sp.ver"), { variante: "texto", chico: true, onclick: verSemana }) : null)));
}

// --- cómo vas mejorando ---

const mesAnio = (iso) => { const f = parseFecha(iso); return `${f.getDate()} ${MESES[f.getMonth()]} ${f.getFullYear()}`; };

/** Cambio respecto a la medición anterior: ▼/▲ con 1 decimal; verde si es bueno, tinta neutra si no (sin rojo). */
function deltaInbody(delta, buenoSiBaja) {
  if (delta === null || delta === undefined) return null;
  if (delta === 0) return h("span", { class: "delta neutro" }, "= 0.0");
  const bueno = buenoSiBaja ? delta < 0 : delta > 0;
  return h("span", { class: `delta${bueno ? "" : " neutro"}` }, `${delta > 0 ? "▲" : "▼"}${Math.abs(delta).toFixed(1)}`);
}

/** Leyenda con los íconos de entreno que aparecen arriba de las barras (`semanas[].entrenos`), detrás de `base`. */
function leyendaIconos(semanas, base) {
  const vistos = new Map();
  for (const e of semanas.flatMap((s) => s.entrenos || [])) vistos.set(e.icono, e.nombre);
  const ley = DS.leyenda(base);
  ley.append(...[...vistos].map(([ic, nombre]) => h("span", {}, DS.ico(ic), nombre)));
  return ley;
}

/** Diálogo del ⓘ de la deriva: qué es, cómo se lee, qué pide una corrida y, si hay, por qué no entraron las más largas con banda
 *  (Python manda esos textos ya escritos). */
function porQueDeriva(v) {
  const por = v.por_que || [];
  const dl = DS.dialogo({ titulo: T("sitio.mej.pq_titulo"), cuerpo: [h("p", {}, T("sitio.mej.dc_que")), h("p", {}, T("sitio.mej.dc_como")),
    h("p", {}, T("sitio.mej.pq_cierre")),
    ...(por.length ? [h("p", {}, T("sitio.mej.pq_intro")), h("ul", { class: "lista-pq" }, ...por.map((x) => h("li", {}, `${fechaCorta(x.fecha)}: ${x.texto}`)))] : [])] });
  document.body.append(dl);
  dl.addEventListener("close", () => dl.remove());
  dl.showModal();
}

/** Tarjeta "Cómo vas mejorando": cuadritos con lo ya calculado en Python (ritmo a FC ref, deriva y, si hay, la prueba).
 *  Verde = mejora, ámbar = empeora; siempre con flecha y texto. */
function tarjetaMejora(d) {
  const mj = (d.progreso || {}).mejora;
  if (!mj || !mj.ritmo) return null;
  const clase = (v) => (v == null ? "neutro" : v ? "" : "mal");   // "" = verde (mejora); "mal" = ámbar; "neutro" = tinta
  const cuadro = (titulo, valor, sub, bueno, extra) => DS.tile({ k: titulo, valor: valor ?? "—", deltas: [[sub, clase(bueno)], ...(extra ? [[extra, "neutro"]] : [])] });
  const r = mj.ritmo, v = mj.deriva, p = mj.prueba;
  const cuadros = [cuadro(T("sitio.mej.ritmo", { fc: r.fc_ref }), r.valor,
    r.valor == null ? r.motivo : r.cambio ? `${r.cambio}${r.mejora == null ? "" : T(r.mejora ? "sitio.mej.mejor" : "sitio.mej.lento")}` : r.motivo,
    r.mejora, r.valor != null && r.cambio ? r.motivo : null)];
  if (v) {   // sin banda en 3 meses, Python no la manda
    const t = cuadro(T("sitio.mej.deriva"), v.valor,
      v.valor == null ? v.motivo : `${T(v.ok ? "sitio.mej.cumple" : "sitio.mej.paso")} · ${v.cuando || fechaCorta(v.fecha)}`, v.valor == null ? null : v.ok);
    t.classList.add("con-info");   // el ⓘ (arriba a la derecha, sin cambiar la altura): qué es la deriva y, si no se ha actualizado, por qué
    t.append(DS.botonIco("ayuda", T("sitio.mej.pq_info"), { onclick: () => porQueDeriva(v) }));
    cuadros.push(t);
  }
  if (p) cuadros.push(cuadro(T("sitio.mej.prueba", { n: p.nombre }), p.valor, p.cambio, p.mejor));
  return DS.tarjeta({ titulo: T("sitio.mej.titulo"), clase: "ancha" }, DS.tiles({ etiqueta: T("sitio.mej.titulo"), clase: "mejora" }, ...cuadros));
}

/** " · 2× Corrida · 1× CrossFit" a partir de los entrenos de la semana (para el globito y lectores de pantalla). */
const textoEntrenos = (entrenos) => (entrenos || []).map((e) => ` · ${e.n}× ${e.nombre}`).join("");

function pintarSemana(d) {
  const sems = semanasHoy(d), s = sems[semIdx];
  const caja = $("hoy-semana");
  if (!s) { caja.replaceChildren(); return; }
  const corridas = tarjetaTusCorridas(d, s);
  caja.replaceChildren(...[selectorSemana(d), tarjetaEstaSemana(d, s), corridas].filter(Boolean));
  DS.animar.unaVez();   // el selector repinta sin cambiar de vista
}

// --- carrera destacada (últimos 7 días) ---

let abrirCarrera = false;   // «Ver en Progreso › Carreras» pide abrir y mostrar la carrera más nueva

/** hh:mm:ss si pasa de una hora, si no mm:ss. */
const tiempoLargo = (seg) => {
  const t = Math.round(seg), hh = Math.floor(t / 3600);
  return hh ? `${hh}:${String(Math.floor((t % 3600) / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}` : mmss(t);
};

/** «Tu resultado» (hoy, ayer o anteayer): Python manda `hoy.resultado_carrera` ya decidido; aquí solo se pinta lo que viene. */
function tarjetaResultadoCarrera(d) {
  const c = (d.hoy || {}).resultado_carrera;
  if (!c) return null;
  const cmp = c.comparacion, dif = cmp && cmp.dif_tiempo_s;
  const comp = dif ? T(dif < 0 ? "sitio.rc.mas_rapido" : "sitio.rc.dif", { d: tiempoLargo(Math.abs(dif)), f: fechaCorta(cmp.fecha) }) : null;
  const logro = c.primera ? T("sitio.rc.primera") : c.mejor ? T(c.marca ? `sitio.rc.mejor_${c.marca}` : "sitio.rc.mejor") : null;
  const extra = [c.km_mas_rapido_s ? T("sitio.rc.extra", { km: mmss(c.km_mas_rapido_s) }) : null,
    c.fc_prom != null ? T("sitio.rc.fc", { fc: fmt(c.fc_prom, 0) }) : null].filter(Boolean).join(" · ");
  return DS.tarjeta({ titulo: [DS.ico("medalla"), T("sitio.rc.titulo")], clase: "carrera ancha" },
    h("p", { class: "big" }, T("sitio.rc.linea", { km: fmt(U.dist(c.distancia_km), 2), t: tiempoLargo(c.tiempo_s), r: c.ritmo_s ? mmss(U.pace(c.ritmo_s)) : "—" })),
    logro ? h("p", {}, logro) : null,
    comp ? h("p", { class: "nota" }, comp) : null,
    extra ? h("p", { class: "nota" }, extra) : null,
    h("a", { class: "liga", href: "#progreso", onclick: () => { abrirCarrera = true; } }, T("sitio.rc.ver")));
}

/** «Tu semana» (domingo desde las 18:00 y todo el lunes): Python manda `hoy.tu_semana` ya decidido; aquí solo se pinta lo que viene.
 *  `desde` es hora local del aparato. El lunes es la misma semana que `hoy.semana_pasada` y la reemplaza (`renderHoy`). */
function tarjetaTuSemana(d, enTuViaje = true) {
  const r = (d.hoy || {}).tu_semana;
  if (!r || new Date() < new Date(r.desde)) return null;
  // The ✕ hides this week's card on this phone; next week's comes back once
  const llave = `tu-semana-cerrada-${r.inicio}`;
  try { if (localStorage.getItem(llave)) return null; } catch (e) { /* no storage: it stays */ }
  const idx = semanasHoy(d).findIndex((x) => x.inicio === r.inicio);
  const min = Math.round(r.minutos || 0);
  const tiempo = min >= 60 ? T("sitio.h_min", { h: Math.floor(min / 60), m: String(min % 60).padStart(2, "0") }) : T("sitio.min_n", { n: min });
  const d_ = r.destacado, v = r.viaje, carrera = r.carrera;
  const lineaCarrera = !carrera ? null : carrera.marca
    ? T("sitio.ts.carrera", { marca: carrera.marca, tiempo: carrera.tiempo })
    : Tm("sitio.ts.carrera_km", { km: fmt(U.dist(carrera.distancia_km)), tiempo: carrera.tiempo });
  const titular = r.sesiones_total != null ? T("sitio.ts.sesiones", { a: r.sesiones_hechas, b: r.sesiones_total })
    : r.corridas ? Tn("sitio.corrida", r.corridas) : Tn("sitio.ts.dias", r.dias_activos || 0);
  const logro = !d_ ? null : d_.tipo === "record" ? T("sitio.ts.record", { marca: d_.marca }) : d_.tipo === "larga" ? Tm(d_.record ? "sitio.ts.larga_record" : "sitio.ts.larga", { km: fmt(U.dist(d_.km)) }) : T("sitio.ts.completa");
  const verSemana = () => {
    semIdx = idx;
    if ($("hoy-semana")) pintarSemana(d);
    if (conViajes() && vistaActual !== "hoy") { location.hash = "#hoy"; return; }   // desde Viajes: la semana está en Entreno › Semana
    const x = $("hoy-semana");
    if (x && x.firstElementChild) x.firstElementChild.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  const cerrar = h("button", { class: "boton-ico card-x", type: "button", "aria-label": T("sitio.ts.cerrar"), title: T("sitio.ts.cerrar"),
    onclick: () => { try { localStorage.setItem(llave, "1"); } catch (e) { /* no storage */ } el.remove(); } }, "✕");
  const el = DS.tarjeta({ clase: "tu-semana ancha" },
    h("div", { class: "card-cab" }, h("h3", { class: "card-t" }, T(r.pasada ? "sitio.ts.titulo_pasada" : "sitio.ts.titulo")), cerrar),
    lineaCarrera ? h("p", { class: "big" }, lineaCarrera) : null,
    h("p", { class: lineaCarrera ? "" : "big" }, titular),
    r.faltaron ? h("p", { class: "nota" }, r.faltaron) : null,
    h("p", {}, Tm("sitio.ts.cifras", { km: fmt(U.dist(r.km)), t: tiempo })),
    logro ? h("p", {}, logro) : null,
    r.caminatas ? h("p", { class: "nota" }, Tn("sitio.ts.camina", r.caminatas, { km: fmt(U.dist(r.km_caminatas)) })) : null,
    v && enTuViaje ? h("p", { class: "nota" }, T("sitio.ts.viaje", { km: fmt(U.dist(v.km)), lugar: v.lugar })) : null,
    // without Entreno there is no week to open
    idx >= 0 && hayEntreno() ? DS.boton(T("sitio.ts.ver"), { variante: "texto", chico: true, onclick: verSemana }) : null);
  return el;
}

/** Sin plan: «tu semana». Python ya calculó todo (`semana_libre`); aquí solo se pinta. */
/** Aviso fijo (sin «Entendido»): Garmin rechazó la key y hay que cambiarla. Solo en la web (`ui.sync.key_rechazada`). */
function avisoKeyRechazada() {
  if (!(ui().sync || {}).key_rechazada) return null;
  return DS.aviso({ clase: "bad", simbolo: "✕", extra: "ancha", texto: T("sitio.key.aviso"),
    accion: { texto: T("sitio.key.cambiarla"), onclick: () => { location.href = "/garmin/key"; } } });
}

/** Reminder to delete the GitHub copy we disconnected (`ui.tube_farewell`, texts and timing decided by Python). */
function avisoCopiaGithub() {
  const farewell = ui().tube_farewell, app = $("app");
  if (!farewell) return null;
  const notNow = async () => {
    const send = () => fetchRed("/avisos/copia-github/luego", { method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: new URLSearchParams({ csrf: app.dataset.csrf }) });
    const res = await accion(null, send, { clave: "copia-github-luego" });
    if (!res.ok) return;
    delete ui().tube_farewell;
    repintarVistas();
  };
  return DS.aviso({ clase: "warn", simbolo: "!", extra: "ancha", texto: farewell.texto,
    accion: { texto: farewell.guia.texto, onclick: () => { location.href = farewell.guia.url; } },
    onEntendido: app.dataset.csrf ? notNow : undefined, textoEntendido: farewell.luego });
}

/** Cuántas barras encendidas vio ya este teléfono de esa cuenta (null: nunca, o sin almacenamiento). */
function barrasVistas(llave) {
  try { const n = parseInt(localStorage.getItem(`pasos-${llave}`), 10); return Number.isNaN(n) ? null : n; } catch (e) { return null; }
}
function guardarBarrasVistas(llave, n) {
  try { localStorage.setItem(`pasos-${llave}`, String(n)); } catch (e) { /* sin almacenamiento: no se recuerda */ }
}

/** Los 5 sellos de los primeros pasos (ui.primer_inicio.barras: Python decide vista, hechos, siguiente, lista y ligas). Lo único del
 *  sitio es recordar cuántas se vieron: las nuevas se encienden una vez, y con 5 de 5 brincan y la tarjeta se va, solo si aquí se
 *  había visto incompleta (con «reducir movimiento» ya no sale). «Saltar» y «No tengo Garmin» vuelven a pedir data.json. */
function tarjetaPasos(b) {
  const { vista, hechos: n, llave } = b, total = b.total || 5, antes = barrasVistas(llave), completa = vista === "completa";
  if (completa) {
    if (antes === null || antes >= n) return null;
    if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) { guardarBarrasVistas(llave, n); return null; }
  }
  const csrf = $("app").dataset.csrf || "", paso = b.pasos.find((p) => p.id === b.siguiente);
  const post = (url, extra = {}) => fetchRed(url, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ csrf, ...extra }) });
  let ranura = null;   // the card itself: «No tengo reloj» / «Saltar» take it off the screen at once, before the data comes back
  const saltar = (texto, confirmacion = null) => {
    if (!csrf) return null;
    const boton = DS.boton(texto, { variante: "texto", onclick: async () => {
      if (ranura) ranura.classList.add("cerrada");
      const res = await accion(boton, () => post(b.ocultar, { id: paso.saltar, huella: "0" }));
      if (res.ok && confirmacion) avisarAccion(T(confirmacion));   // the card leaves: say why, so it does not look like a loss
      if (res.ok) await recargarDatos();
      else if (ranura) ranura.classList.remove("cerrada");   // it could not be saved: the card stays
    } });
    return boton;
  };
  const props = { vista, barras: { total, hechos: n, desde: antes ?? 0, sigue: vista !== "historial", etiqueta: T(vista === "historial" ? "sitio.pi.sellos_espera" : "sitio.pi.sellos", { n, total }) },
    lista: b.lista.map((id) => {
      const entrada = b.pasos.find((p) => p.id === id);
      return { texto: T(entrada.opcional ? `sitio.pi.paso_${id}_opcional` : `sitio.pi.paso_${id}`), href: entrada.url };
    }) };
  if (vista === "garmin") {
    const msg = h("p", { class: "pi-msg", role: "status" }, "\u00a0");   // ranura reservada: el resultado de «Enviarme la guía» no empuja nada
    const mandar = async () => {
      let clave = "liga_error";
      try { const r = await post(b.liga); if (r.ok) clave = /liga=limite/.test(r.url) ? "liga_limite" : "liga_ok"; } catch (e) { /* queda el error */ }
      msg.textContent = T(`sitio.pi.${clave}`);
    };
    Object.assign(props, { cuenta: T("sitio.pi.cuenta", { n, total }), titulo: T("sitio.pi.garmin_t"), texto: T("sitio.pi.garmin_x"), nota: csrf ? msg : null,
      acciones: [DS.boton(T("sitio.pi.conectar"), { href: paso.url }), csrf ? DS.boton(T("sitio.pi.liga"), { variante: "sec", onclick: mandar }) : null,
        saltar(T("sitio.pi.sin_garmin"))].filter(Boolean) });
  } else if (vista === "reloj") {
    // Python decides the step; inside the Android app (ui.app + the bridge) it opens the native screen, anywhere else it is only a line of text.
    const enApp = !!ui().app, puente = !!(window.AhiApp && window.AhiApp.conectarReloj);
    const abrir = () => { try { window.AhiApp.conectarReloj(); } catch (e) { /* sin puente: nada */ } };
    // on the web nothing can be connected: the step says to download the app, with the stores that are public
    const tiendas = enApp ? [] : (b.tiendas || []).map((s) => DS.boton(T(`sitio.pi.reloj_si_${s.id}`), { href: s.url }));
    Object.assign(props, { cuenta: T("sitio.pi.cuenta", { n, total }), titulo: T(enApp ? "sitio.pi.reloj_t" : "sitio.pi.reloj_web_t"),
      texto: T(enApp && puente ? "sitio.pi.reloj_x" : enApp ? "sitio.pi.reloj_vieja" : "sitio.pi.reloj_web"),
      acciones: [enApp && puente ? DS.boton(T("sitio.pi.reloj_b"), { onclick: abrir }) : null, ...tiendas,
        saltar(T(enApp ? "sitio.pi.reloj_no" : "sitio.pi.reloj_sin"), enApp ? null : "sitio.pi.reloj_sin_listo")].filter(Boolean) });   // on the web «No tengo reloj» answers the question
  } else if (vista === "historial") {
    const m = b.meses;   // historial por bloques de un mes: cuántos van (ausente en datos viejos)
    Object.assign(props, { titulo: T("sitio.pi.historial_t"), mientras: T("sitio.pi.mientras"),
      texto: m && m.hechos ? T("sitio.pi.historial_n", { n: m.hechos, total: m.total }) : T("sitio.pi.historial_x") });
  } else if (paso) {
    Object.assign(props, { titulo: T("sitio.pi.compacta", { total, n, paso: T(`sitio.pi.sigue_${paso.id}`) }),
      acciones: [DS.boton(T(`sitio.pi.paso_${paso.id}`), { href: paso.url }), saltar(T("sitio.pi.saltar"))].filter(Boolean) });
  } else props.titulo = T("sitio.pi.n_de", { n, total });
  ranura = h("div", { class: "pi-ranura ancha", "data-una-vez": `pasos-${llave}-${vista}-${n}` }, h("div", { class: "pi-colapsa" }, DS.primerosPasos(props)));
  ranura.setAttribute("data-en-pantalla", "");   // abajo en Hoy: se anima (y se despide) cuando de veras se ve
  ranura.alVerse = () => {   // mientras llega el historial las barras no muestran cuántas van: no se dan por vistas
    guardarBarrasVistas(llave, vista === "historial" ? Math.min(antes ?? 0, n) : n);
    if (completa) setTimeout(() => { ranura.classList.add("cerrada"); setTimeout(() => ranura.remove(), 400); }, 2200);
  };
  return ranura;
}

/** Under the cards of Hoy, only for someone with NO connected source (`ui.primer_inicio.con_fuente`, decided in Python):
 *  a small link to log by hand. Everyone else finds «Anotar a mano» in the menu; the right way to use the app is a watch
 *  or the phone. Old data without the key: nothing. */
function botonRegistrar() {
  const pi = ui().primer_inicio || {};
  return pi.registrar && pi.con_fuente === false
    ? h("p", { class: "pi-registrar-liga ancha" }, h("a", { href: pi.registrar }, T("sitio.pi.registrar_liga"))) : null;
}

/** Los primeros pasos: en tu cuenta, las barras (`barras`); al coach, la lista «Primeros pasos» (`pasos`). null si no hay nada
 *  que ofrecer (terminados o saltados, y ya despedidos en este teléfono). */
function tarjetaPrimerosPasos() {
  const pi = ui().primer_inicio || {};
  if (pi.barras) return tarjetaPasos(pi.barras);
  return (pi.pasos || []).length ? DS.tarjeta({ titulo: T("sitio.pi.pasos_t"), clase: "ancha" },
    DS.listaPasos(pi.pasos.map((p) => ({ texto: T(`sitio.pi.paso_${p.id}`), href: p.url })))) : null;
}

/** Hoy invita a UNA sola cosa: primero los primeros pasos; al terminarlos o saltarlos, las notificaciones. Va al final;
 *  sin ni una actividad todavía (`sin_actividad`), los primeros pasos van arriba. Devuelve {arriba, abajo}: a lo más uno. */
function invitaciones() {
  const pasos = tarjetaPrimerosPasos();
  if (pasos && (ui().primer_inicio || {}).sin_actividad) return { arriba: pasos, abajo: null };
  return { arriba: null, abajo: pasos || tarjetaNotificaciones() || tarjetaViajeInvita() };
}

/** Tu viaje en Hoy (`ui.viaje`, solo en tu propia página; Python decide el estado y ya no la manda si la cerraste). Sin la clave, nada.
 *  «invitar»: una tarjeta que NO empieza el viaje, solo abre Progreso > Tu viaje; va entre las invitaciones y nunca junto a otra. */
function tarjetaViajeInvita() {
  const v = ui().viaje;
  if (!v || v.estado !== "invitar" || deCoach()) return null;
  const el = DS.aviso({ clase: "ok", simbolo: "✓", titulo: T("sitio.viaje.hoy_inv_t"), texto: T("sitio.viaje.hoy_inv_x"), extra: "ancha viaje-inv",
    accion: { texto: T("sitio.viaje.hoy_inv_boton"), onclick: () => { location.hash = "#progreso/viaje"; } }, textoEntendido: T("sitio.viaje.hoy_inv_no"),
    onEntendido: async () => {
      el.remove();   // se va al instante; si no se pudo guardar, avisa y vuelve en la siguiente carga
      const res = await accion(null, () => fetchRed(v.ocultar, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({ csrf: $("app").dataset.csrf || "" }) }), { clave: "viaje-ocultar" });
      if (res.ok) delete datos.ui.viaje;
    } });
  return el;
}

/** Una tarjeta de viaje (en camino o llegada): `v` = `ui.viaje` (abre el segmento) o una de `ui.viajes_grupo` (trae `grupo`, escrito por la
 *  gente: va como texto; abre el viaje del grupo). Con `v.corto` el título no repite el nombre del grupo (la página del grupo ya lo trae). Al pie, el renglón «Ver mapa completo ›»
 *  (altura fija). Aquí van el título y los textos, con su altura completa desde el principio; el camino, las
 *  ciudades y los corredores los pone viaje_hoy.js, que se pide solo si hay viaje en curso. Sin `lugares` (datos de antes) queda con los textos. */
/** El renglón de abajo de la tarjeta de Tu viaje (altura fija): «Ver mapa completo ›». Mi monito no va aquí (con varios viajes se repetía): se entra desde el mapa. */
function renglonPie() {
  return h("span", { class: "vr-mapa" }, T("sitio.viaje.hoy_mapa"));
}

/** The name of the person: never in data.json, the web puts it in `<main data-nombre>` (only on their own page). */
const nombrePersona = () => ($("app") && $("app").dataset.nombre) || "";

/** The headline of a trip (`titular`, every phrase built by Python): «Ana, te faltan <big>17 km</big> para Dzibilchaltún».
 *  The name goes in front only when there is one; the number (if any) is the big part. */
function titularNodo(t, clase) {
  const nombre = nombrePersona();
  const partes = [nombre ? `${nombre}, ${t.pre_n || t.pre}` : t.pre];
  if (t.cifra !== undefined) partes.push(" ", h("b", { class: "vr-cifra" }, `${t.cifra} ${t.unidad}`), ` ${t.post}`);
  return h("span", { class: clase, role: "heading", "aria-level": "1" }, ...partes);
}

/** One line about the km the route just chosen brought from the previous one (`trae`: {km, guardados}); the group says it as the group's.
 *  What is kept saved for the NEXT route is not said on the card of a route in progress (only in the picker and after the arrival). */
function traeTexto(trae, grupo) {
  if (!(trae.km > 0)) return "";
  return T(grupo ? "sitio.viaje.trae_g" : "sitio.viaje.trae", { km: fmt(U.dist(trae.km, 1), 1) });
}

/** A real button in the auto-start notice: opens the trip page in change mode (`window.VIAJE_CAMBIAR`, read once by viaje.js). */
function cambiarBoton(v, grupo, textoClave) {
  const destino = grupo ? `#juntos/${v.grupo_id}/viaje` : "#viaje/mio";
  const alTocar = (e) => {
    e.preventDefault();
    e.stopPropagation();
    window.VIAJE_CAMBIAR = Date.now();
    location.hash = destino;
  };
  const texto = T(textoClave || (grupo ? "sitio.viaje.cambiar_grupo" : "sitio.viaje.cambiar_mio"));
  return h("button", { type: "button", class: "vr-cambiar boton sec", onclick: alTocar }, texto);
}

/** First week of a route the group chose: «Cambiar de ruta» for who may change it, the line saying who to ask for the rest.
 *  Same slot as the auto-start notice, which never shows together with it. */
function cambioSemana(v, grupo, llego) {
  if (!grupo || llego || !v.cambiar_semana) return [];
  if (v.es_admin) return [cambiarBoton(v, grupo, "sitio.viaje.abandonar")];
  const linea = v.admin_nombre ? T("sitio.viaje.g_cambiar_quien_con", { nombre: v.admin_nombre }) : T("sitio.viaje.g_cambiar_quien");
  return [h("span", { class: "vr-aviso" }, linea)];
}

function tarjetaCamino(v) {
  const grupo = typeof v.grupo === "string", llego = v.estado === "llego", regreso = v.sentido === "regreso";
  const num = (n) => {   // already in the person's unit: whole from 10 on, one decimal below
    const r = Math.abs(n) >= 10 ? Math.round(n) : Math.round(n * 10) / 10;
    return fmt(r, r % 1 ? 1 : 0);
  };
  // walking: the title keeps only the route name (the long «· versión caminata» got cut); the version goes on a small line below
  const nombre = v.ruta;
  const tit = v.titular || null;   // Python's headline (old cached data has none: the card keeps today's texts)
  const deOrden = v.orden ? textosOrdenHoy(v, v.km) : null;   // an ordered trip: the next place and the goal of its piece
  const titulo = tit ? tit.etiqueta : deOrden ? deOrden.titulo : v.corto
    ? T(llego ? "sitio.viaje.hoy_g_llegaron" : regreso ? "sitio.viaje.hoy_regreso_t" : "sitio.viaje.hoy_gc_t", { ruta: nombre })
    : grupo
    ? T(llego ? "sitio.viaje.hoy_g_llego_t" : regreso ? "sitio.viaje.hoy_g_regreso_t" : "sitio.viaje.hoy_g_t", { grupo: v.grupo, ruta: nombre })
    : T(llego ? "sitio.viaje.hoy_llego_t" : regreso ? "sitio.viaje.hoy_regreso_t" : "sitio.viaje.hoy_t", { ruta: nombre });
  // with the headline the distance left is already said big above:
  // the footer keeps only the progress (and «Elige tu siguiente ruta» on arrival)
  // a group card already has «Ver mapa completo»: no cut-off «Ve el mapa…»
  const faltaBase = deOrden ? deOrden.falta : llego ? (grupo ? "" : T("sitio.viaje.hoy_sigue"))
    : tit ? "" : v.falta ? T("sitio.viaje.hoy_falta", { n: num(U.dist(v.falta.km, 1)), lugar: v.falta.lugar }) : "";
  const cuentaHoy = v.desde_hoy && !llego ? T("sitio.viaje.cuenta_hoy") : "";   // first card of a new trip
  const traeCard = v.trae ? traeTexto(v.trae, grupo) : "";
  const hayParte = grupo && typeof v.mi_km === "number";   // the viewer's share of the group's km
  const claveParte = v.mi_tope ? "sitio.viaje.hoy_tu_parte_tope" : "sitio.viaje.hoy_tu_parte";
  const tuParte = hayParte ? T(claveParte, { km: num(U.dist(v.mi_km, 1)) }) : "";
  const autoTxt = v.auto && !llego ? T(grupo ? "sitio.viaje.auto_g" : "sitio.viaje.auto", { ruta: nombre }) : "";   // started by the system
  const falta = [faltaBase, traeCard ? "" : cuentaHoy, tuParte].filter(Boolean).join(" · ");
  // «Cuenta desde que entraste» lives on the trip page
  const igualAlGrupo = traeCard && v.trae && Math.abs(v.trae.km - v.mi_incluye) < 0.05;   // «arrancó con 2.1» already says it
  const mostrarParte = hayParte && v.mi_incluye && !igualAlGrupo;
  const notaParte = mostrarParte ? T("sitio.viaje.parte_incluye", { km: fmt(U.dist(v.mi_incluye, 1), 1) }) : "";
  const desdeTxt = grupo && v.mi_desde && !llego ? T("sitio.viaje.cuenta_desde_entrada", { fecha: fechaCorta(v.mi_desde) }) : "";
  const versionTxt = v.version && !v.corto ? T("sitio.viaje.version_caminata") : "";
  const espera = deOrden ? deOrden.espera : "";   // a repeat: the goal that waits, with what was done towards it
  const avisos = [autoTxt, traeCard, desdeTxt, notaParte, versionTxt, espera].filter(Boolean);   // long sentences wrap under the footer
  const cifrasHoy = { km: num(U.dist(v.km, 1)), total: U.total(v.total) };
  const km = typeof v.km === "number" && !espera ? T("sitio.viaje.hoy_km", cifrasHoy) : "";   // a repeat says it above
  const abrir = grupo ? "sitio.viaje.g_abrir" : "sitio.viaje.hoy_abrir";
  const grande = tit ? titularNodo(tit, "vr-titular") : null;
  const clase = tit ? "card viaje-ruta vr-con-titular ancha" : "card viaje-ruta ancha";
  const el = h("a", { class: clase, href: (grupo ? `#juntos/${v.grupo_id}/viaje` : "#viaje/mio"),
    "aria-label": frases([grande ? grande.textContent : titulo, falta, ...avisos, km, T(abrir)]) },
    h("span", { class: "vr-cab" }, h("span", { class: tit ? "vr-t vr-et" : "vr-t" }, titulo)),
    grande,
    v.lugares ? h("span", { class: v.monitos === false ? "vr-dib vr-sin" : "vr-dib", "aria-hidden": "true" }) : null,
    h("span", { class: "vr-pie" }, h("span", { class: "vr-falta" }, falta), h("span", { class: "vr-km" }, km)),
    ...avisos.flatMap((texto) => [h("span", { class: "vr-aviso" }, texto), texto === autoTxt && v.cambio ? cambiarBoton(v, grupo) : null])
      .filter(Boolean),   // the change button sits right under the notice that mentions it
    ...cambioSemana(v, grupo, llego),
    renglonPie(v));
  // sin el código (sin red) la tarjeta se queda con sus textos
  if (v.lugares) cargarViajeHoy(hayMascota(v, v.corredores)).then(() => VIAJE_HOY.pintar(el, v, (((ui().primer_inicio || {}).barras) || {}).llave)).catch(() => {});
  return el;
}

/** The two lines of the Hoy card of an ordered trip with `k` km done in its piece: «{next}: faltan N km» and «Tu meta: {goal}, faltan N km»
 *  (`v.orden.meta` = the goal of the piece). Past the goal there is no next place. */
function textosOrdenHoy(v, k) {
  const sigue = v.lugares.find((s) => s.km > k + 0.001);
  const meta = v.orden.meta;
  const cuanto = (km) => U.cuanto(km);
  if (!sigue) return { titulo: T("sitio.viaje.orden.llegaste", { meta: meta.nombre }), falta: "" };
  const titulo = T("sitio.viaje.orden.sigue_faltan", { lugar: sigue.nombre, n: cuanto(sigue.km - k) });
  const repite = v.orden.repite;
  if (repite) {   // a repeat: what is being repeated first, and the goal with what was already done towards it (never a 0)
    const grupo = typeof v.grupo === "string";
    return {
      titulo,
      falta: T(grupo ? "sitio.viaje.orden.g_repite" : "sitio.viaje.orden.repite",
        { etapa: repite.nombre, n: cuanto(repite.km_hechos), total: cuanto(repite.km) }),
      espera: T(grupo ? "sitio.viaje.orden.g_te_espera" : "sitio.viaje.orden.te_espera",
        { meta: meta.nombre, n: cuanto(k), total: U.total(v.total) }),
    };
  }
  return { titulo, falta: T("sitio.viaje.orden.meta_faltan", { lugar: meta.nombre, n: cuanto(meta.km - k) }) };
}

const viajeEnCurso = (v) => !!v && (v.estado === "en_camino" || v.estado === "llego");

/** La tarjeta de tu viaje; null sin viaje en curso o recién llegado, y en el sitio del coach. */
function tarjetaViajeHoy(titular = null) {
  const v = ui().viaje;
  return viajeEnCurso(v) && !deCoach() ? tarjetaCamino(titular ? { ...v, titular } : v) : null;
}

/** La cuenta para `NOTIF`: la web la pone en <main> solo en tu propia página; el coach viendo a su atleta nunca suscribe ni invita. */
function cuentaNotif() {
  const ds = $("app").dataset;
  return deCoach() || (ui() || {}).app || !ds.csrf || !ds.notif ? null : { estado: ds.notif, clave: ds.notifClave, csrf: ds.csrf };
}
let notifToque = false;   // hay permiso, pero este navegador solo deja suscribirse tras un toque

/** Al abrir la app (vistas.js): mantiene la suscripción de este navegador sin tocar nada; si pide un toque, repinta Hoy con la tarjeta. */
async function sincronizarNotificaciones() {
  if ((await NOTIF.sincronizar(cuentaNotif())) !== "toque") return;
  notifToque = true;
  renderHoy(datos);
}

/** La tarjeta de notificaciones de Hoy; cuál toca lo dice `NOTIF.tarjeta` según la cuenta y este aparato. Cerrarla la quita en este teléfono.
 *  "invitar" (nunca elegido) lleva a /notificaciones sin pedir nada aquí; "aqui" (encendidas, falta este aparato) las activa con un toque;
 *  "iphone" solo explica cómo agregar la app a inicio. */
function tarjetaNotificaciones() {
  const cuenta = cuentaNotif();
  const cual = cuenta && NOTIF.tarjeta(cuenta.estado, notifToque);
  if (!cual) return null;
  const llave = { invitar: "notif-tarjeta", aqui: "notif-aqui", iphone: "notif-iphone" }[cual];
  try { if (localStorage.getItem(llave)) return null; } catch (e) { return null; }
  const recordar = () => { try { localStorage.setItem(llave, "1"); } catch (e) { /* sin almacén: volverá a salir */ } };
  const textos = { invitar: ["card_t", "card_x"], aqui: ["aqui_t", "aqui_x"], iphone: ["iphone_t", "iphone_x"] }[cual];
  let ocupado = false;
  const tocar = {
    invitar: () => { recordar(); location.href = "/notificaciones"; },
    aqui: async (ev) => {
      if (ocupado) return;
      ocupado = true;
      const boton = ev && ev.currentTarget instanceof HTMLElement ? ev.currentTarget : null;
      await accion(boton, async () => {
        await NOTIF.activar(cuenta);
        notifToque = false;
        if (NOTIF.tarjeta(cuenta.estado, false) !== "aqui") el.remove();   // activadas o bloqueadas: ya no toca; sin responder, se queda
        return true;
      }, { clave: "notif-activar" });   // sin red o no se pudo: avisa y la tarjeta se queda para intentar otra vez
      ocupado = false;
    },
  }[cual];
  const el = DS.aviso({ clase: "ok", simbolo: "✓", titulo: T(`sitio.notif.${textos[0]}`), texto: T(`sitio.notif.${textos[1]}`), extra: "ancha",
    accion: tocar ? { texto: T("sitio.notif.card_boton"), onclick: tocar } : null,
    onEntendido: () => { recordar(); el.remove(); } });
  return el;
}

/** Una corrida llegó más alto que la FC máxima en uso (Python decide: `ui.sugerir_fc_max` = {valor}; sin la clave, nada). «Usar» la guarda como tu máxima,
 *  «No» no vuelve a preguntar por ese valor. Solo en tu cuenta (el coach no la ve) y con sesión. */
function avisoSugerirFcMax() {
  const sug = ui().sugerir_fc_max, url = ui().fc_max_url;
  if (!sug || !sug.valor || !url || ui().coach) return null;
  const app = $("app");
  if (!app || !app.dataset.csrf) return null;
  const responder = (queHacer) => async (ev) => {
    const boton = ev && ev.currentTarget instanceof HTMLElement ? ev.currentTarget : null;
    const res = await accion(boton, () => fetchRed(`${url}/${queHacer}`, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ csrf: app.dataset.csrf, valor: String(sug.valor) }) }), { clave: "fc-max" });
    if (!res.ok) return;
    if (queHacer === "aceptar") location.reload();   // las zonas cambian: se vuelve a pedir data.json
    else { delete ui().sugerir_fc_max; repintarVistas(); }
  };
  return DS.aviso({ clase: "warn", simbolo: "!", extra: "ancha", titulo: T("sitio.fc.sugerir_t", { v: sug.valor }), texto: T("sitio.fc.sugerir_x"),
    accion: { texto: T("sitio.fc.usar", { v: sug.valor }), onclick: responder("aceptar") }, onEntendido: responder("rechazar"), textoEntendido: T("sitio.fc.no") });
}

/** Cuenta regresiva de la carrera (la decide Python: `cuenta_regresiva`; sin la clave, nada). El nombre lo escribe la persona: va como texto. */
function cuentaRegresiva(d) {
  const c = d.cuenta_regresiva;
  if (!c || typeof c.dias !== "number" || !c.fecha) return null;
  const co = deCoach(), nombre = String(c.nombre || ""), fecha = fechaLarga(c.fecha);
  const titulo = c.dias === 0 ? T("sitio.cr.hoy_t") : T(c.dias === 1 ? "sitio.cr.faltan_1" : "sitio.cr.faltan_n", { n: c.dias });
  const linea = c.dias === 0 ? T(`sitio.cr.${co}hoy`, { nombre }) : c.dias === 1 ? T(`sitio.cr.${co}manana`, { nombre })
    : c.quedan ? T(`sitio.cr.${co}quedan_${c.quedan === 1 ? "1" : "n"}`, { n: c.quedan }) : null;
  return DS.cuentaRegresiva({ modo: c.modo === "tarjeta" ? "tarjeta" : "renglon", titulo, nombre, fecha, linea, href: "#plan" });
}

/** «¿Corriste? Anótalo» en Hoy: solo con datos viejos (sin `discreto`); ahí lo reemplaza «+ Registrar actividad». */
function recordatorioCorrida() {
  if (typeof (ui().primer_inicio || {}).discreto === "boolean") return null;
  return h("div", { class: "ancha" }, botonCorrida());
}

/** El botón «¿Corriste? Anótalo» (Hoy y «Cambiar algo» de Plan); null si Python no lo manda. */
function botonCorrida() {
  const r = ui().recordatorio_corrida;
  return r ? DS.boton(T("sitio.recordatorio_corrida"), { variante: "sec", href: r.url }) : null;
}

/** Opens the native «Conecta tu reloj» screen; null on the web or in an app too old to have it. */
function abrirReloj() {
  if (!(window.AhiApp && window.AhiApp.conectarReloj)) return null;
  return () => { try { window.AhiApp.conectarReloj(); } catch (e) { /* no bridge: nothing */ } };
}

/** The one line of Hoy about the watch (`ui.avisos_reloj.hoy`, Python decides): a permission is missing or nothing arrives any more.
 *  «Ahora no» hides that reason for good. Null on the web. */
function avisoReloj() {
  const aviso = (ui().avisos_reloj || {}).hoy, abrir = abrirReloj(), csrf = $("app").dataset.csrf;
  if (!aviso || !abrir) return null;
  const texto = aviso.motivo === "permiso" ? T(aviso.n === 1 ? "sitio.reloj.permiso_1" : "sitio.reloj.permiso_n", { n: aviso.n })
    : T(aviso.todo ? "sitio.reloj.parado_todo" : "sitio.reloj.parado_act", { n: aviso.n });
  const ahoraNo = async () => {
    el.remove();   // gone at once; if it could not be saved it comes back on the next load
    const res = await accion(null, () => fetchRed("/avisos/ocultar", { method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: new URLSearchParams({ csrf, id: aviso.id, huella: "0" }) }),
    { clave: `avisos-ocultar-${aviso.id}` });
    if (!res.ok) return;
    ui().avisos_reloj.hoy = null;
    repintarVistas();   // the other screen with the line drops it too
  };
  const el = DS.aviso({ clase: "warn", simbolo: "!", extra: "ancha reloj-aviso", texto,
    accion: { texto: T("sitio.reloj.revisar"), onclick: abrir }, textoEntendido: T("sitio.reloj.ahora_no"), onEntendido: csrf ? ahoraNo : null });
  return el;
}

function renderHoySinPlan(d) {
  // flechas entre semanas (`semanas_libres`, de la más vieja a esta; datos viejos: solo esta, sin flechas)
  const libres = d.semanas_libres && d.semanas_libres.length ? d.semanas_libres : [d.semana_libre || {}], ultima = libres.length - 1;
  if (semIdx === null || semIdx > ultima) semIdx = Math.max(ultima + Math.min(semInicial, 0), 0);
  const sl = libres[semIdx], esta = semIdx === ultima;
  const selector = libres.length > 1 && sl.inicio ? h("div", { class: "selector ancha" },
    DS.selectorSemana({ texto: T("sitio.sel.del", { r: rangoSemana(sl) }), sinAnterior: semIdx <= 0, sinSiguiente: esta,
      onAnterior: () => { semIdx = Math.max(semIdx - 1, 0); renderHoySinPlan(d); }, onSiguiente: () => { semIdx = Math.min(semIdx + 1, ultima); renderHoySinPlan(d); } }),
    esta ? null : DS.boton(T("sitio.sel.volver"), { variante: "texto", chico: true, onclick: () => { semIdx = ultima; renderHoySinPlan(d); } })) : null;
  const dif = (v, prom, unidad) => (prom ? [[T("sitio.sl.vs", { p: fmt(prom, 0), u: unidad }), "neutro"]] : [[T("sitio.sl.sin_prom"), "neutro"]]);
  const hoyIso = esta ? (d.generado || "").slice(0, 10) : "";
  const dias = calendarioTocable(sl.dias || [], hoyIso, (x, sel, tocar) => DS.diaCal({ nombre: x.dia_semana, numero: parseFecha(x.fecha).getDate(), hoy: x.hoy,
    titulo: `${fechaCorta(x.fecha)}: ${x.actividades.length ? x.actividades.map((a) => `${a.nombre} ${T("sitio.min_n", { n: fmt(a.minutos, 0) })}`).join("; ") : T("sitio.dia.sin")}`,
    hijos: x.actividades.length === 1 ? [h("span", { class: "cf" }, DS.ico(x.actividades[0].icono || "punto"), h("span", {}, fmt(x.actividades[0].minutos, 0)))]
      : marcasVarias(x.actividades.map((a) => h("span", { class: "cf" }, DS.ico(a.icono || "punto")))), seleccionado: sel, alTocar: tocar }));
  const nada = !!(ui().primer_inicio || {}).sin_actividad;   // sin ni una actividad: fuera las tarjetas vacías
  const racha = sl.racha_semanas || 0, invita = conViajes() ? {} : invitaciones();   // con Viajes las invitaciones viven allá; el coach y el build local las ven en Hoy
  $("vista-hoy").replaceChildren(...[
    saludoHoy(d),
    lineaPendiente(),
    avisoKeyRechazada(),
    avisoCopiaGithub(),
    avisoReloj(),
    buildSleepCard(d),
    invita.arriba,
    nada ? null : selector,
    nada ? null : DS.tarjeta({ titulo: T("sitio.sl.titulo"), clase: "ancha" },
      sl.actividades ? DS.tiles({ etiqueta: T("sitio.sl.titulo") },
        DS.tile({ k: T("sitio.sl.minutos"), valor: fmt(sl.minutos, 0), unidad: T("sitio.sl.min"), deltas: dif(sl.minutos, sl.promedio_minutos, T("sitio.sl.min")) }),
        DS.tile({
          k: Tm("sitio.sl.km"), valor: fmt(U.dist(sl.km), 1), unidad: U.label(), deltas: dif(sl.km, U.dist(sl.promedio_km), U.label()),
        }),
        DS.tile({ k: T("sitio.sl.racha"), valor: String(racha), unidad: T(racha === 1 ? "sitio.sl.semana_1" : "sitio.sl.semana_n") }))
        : DS.estadoVacio({ icono: null, titulo: T("sitio.sl.vacia"), texto: T("sitio.sl.vacia_x") }),
      h("div", { class: "cal-caja" }, ...dias)),
    tarjetaActividades(d),
    botonRegistrar(),
    recordatorioCorrida(),
    sl.intensidad ? zonaBar(sl.intensidad) : null,
    cuentaRegresiva(d),
    
    d.aviso_zonas ? avisoCerrable("zonas", { clase: "warn", simbolo: "!", extra: "ancha", texto: d.aviso_zonas }) : null,
    avisoSugerirFcMax(),
    invita.abajo].filter(Boolean));
}

/** Hoy, en orden: saludo y avisos urgentes, la sesión que sigue (o el plan terminado), la semana y sus días, las otras corridas,
 *  la carrera (cuenta regresiva y resultado reciente), la semana pasada y una sola invitación. */
function renderHoy(d) {
  PINTAR.hoy = [];
  if (ui().sin_plan && d.semana_libre) return renderHoySinPlan(d);
  const sems = semanasHoy(d);
  if (semIdx === null) semIdx = Math.min(Math.max((d.semana_hoy_idx ?? 0) + semInicial, 0), Math.max(sems.length - 1, 0));
  const invita = conViajes() ? {} : invitaciones();   // con Viajes las invitaciones viven allá; el coach y el build local las ven en Hoy
  $("vista-hoy").replaceChildren(...[
    bannerPausa(),
    bannerRegreso(),
    saludoHoy(d),
    lineaPendiente(),
    avisoKeyRechazada(),
    avisoCopiaGithub(),
    avisoReloj(),
    d.hoy.semaforo.repetir_semana
      ? avisoCerrable("repetir", { clase: "bad", simbolo: "✕", extra: "ancha", texto: [h("strong", {}, T("sitio.rep.t")), T("sitio.rep.d")] })
      : null,
    avisoRetomar(d),
    buildSleepCard(d),
    invita.arriba,
    tarjetaPlanTerminado(d) || tarjetaSigue(d),
    botonRegistrar(),
    recordatorioCorrida(),
    h("div", { id: "hoy-semana" }),
    tarjetaActividades(d),
    cuentaRegresiva(d),
    ...(conViajes() ? [] : [tarjetaResultadoCarrera(d)]),   // con Viajes el resultado va arriba de Viajes
    conViajes() ? null : tarjetaMientras(),
    conViajes() ? null : tarjetaTuMes(d),
    ...slotSemanaPasada(d),
    d.aviso_zonas ? avisoCerrable("zonas", { clase: "warn", simbolo: "!", extra: "ancha", texto: d.aviso_zonas }) : null,
    avisoSugerirFcMax(),
    invita.abajo].filter(Boolean));
  pintarSemana(d);
  DS.animar.entrada();
  CELEBRA_HOY.pintar(d);
}
/** El lugar de «semana pasada»: «Tu semana» va primero; cuando sale reemplaza a la de semana pasada (domingo desde las 18:00 y lunes; antes, la de semana pasada). */
function slotSemanaPasada(d) {
  const ts = conViajes() ? null : tarjetaTuSemana(d);   // con Viajes «Tu semana» va arriba de Viajes
  return ts ? [ts] : [resumenSemanaPasada(d)];
}

function bloqueCarga(s) {
  const a = s.carga.total, b = s.carga_anterior.total;
  let delta = T("sitio.carga.sin");
  if (b > 0) {
    const pct = Math.round(((a - b) / b) * 100);
    delta = T("sitio.carga.vs", { f: pct >= 0 ? "▲" : "▼", p: Math.abs(pct), b: fmt(b, 0) });
  }
  return DS.tarjeta({ titulo: T("sitio.carga.titulo") },
    h("p", { class: "big" }, fmt(a, 0)),
    h("p", { class: "nota" }, delta),
    ...ui().categorias.map((c) => h("div", { class: "kv" }, h("span", {}, c.nombre), h("span", {}, fmt(s.carga[c.id], 0)))),
    h("div", { class: "kv" }, h("span", {}, T("sitio.carga.corridas")), h("span", {}, fmt(s.carga.run, 0))));
}

/** 80/20 de una semana de Hoy, como la de Plan › Intensidad: zona y % dentro de la barra y "Bajo 72 % · meta 80 %".
 *  Sin minutos en zonas, no se pinta. */
function intensidadCompacta(s) {
  const dist = s.intensidad;
  if (!dist || !dist.minutos || dist.sin_fc || ui().pedir_nacimiento) return null;   // sin FC en la semana, o sin edad ni máxima: no hay zonas que pintar
  const barra = DS.barraZonas(dist, { etiquetas: true });
  if (!barra) return null;
  return h("div", { class: "int-sem" }, barra, h("p", { class: "nota" }, T("sitio.int.bajo_meta", { v: fmt(dist.bajo, 0) })));
}

/** Sin edad ni FC máxima (Python decide, `ui.pedir_nacimiento`): en lugar de la tarjeta de zonas, pide el año de nacimiento.
 *  Con la web (`ui.fc_inicio_url` y `ui.avisos.pedir_pulso`) es una pregunta de una sola vez: «Ahora no» la oculta para siempre. */
function tarjetaPedirAnio() {
  const preguntaUrl = ui().fc_inicio_url;
  if (preguntaUrl && (ui().avisos || {}).pedir_pulso && !ui().coach) {
    return avisoCerrable("pedir_pulso", { clase: "suave", extra: "ancha", titulo: T("sitio.zonas.pedir_t"),
      texto: T("sitio.zonas.pedir_x"), textoEntendido: T("sitio.zonas.pedir_ahora_no"),
      accion: { texto: T("sitio.zonas.pedir_boton"), onclick: () => { location.href = preguntaUrl; } } });
  }
  const url = ui().zonas_url;
  return DS.tarjeta({ titulo: T("sitio.int.titulo") },
    DS.estadoVacio({ icono: null, titulo: T("sitio.zonas.pedir_t"), texto: T("sitio.zonas.pedir_x"),
      accion: url ? { texto: T("sitio.zonas.pedir_boton"), href: url } : undefined }));
}

function zonaBar(dist) {
  if (dist.sin_fc) return null;   // ninguna actividad de la semana trae FC: sin tarjeta
  if (ui().pedir_nacimiento) return tarjetaPedirAnio();
  const z = ["Z1", "Z2", "Z3", "Z4", "Z5"];
  const total = z.reduce((a, k) => a + dist.minutos[k], 0);
  const raiz = DS.tarjeta({ titulo: [T("sitio.int.titulo"), DS.chip(T("sitio.int.ref"), "neutro")] });
  if (total <= 0) {
    raiz.append(DS.estadoVacio({ icono: null, titulo: T("sitio.int.sin") }));
    return raiz;
  }
  const pct = (k) => (dist.minutos[k] / total) * 100;
  raiz.append(DS.barraZonas(dist));
  const grupo = (zs, nombre, valor, meta) => h("div", { class: "grupo" },
    h("span", { class: "sw", "aria-hidden": "true" }, zs.map((k) => h("i", { style: `background:var(--${k.toLowerCase()})` }))),
    h("strong", {}, `${nombre} ${zs.length > 1 ? `${zs[0]}–${zs[1]}` : zs[0]}`),
    h("span", {}, `${fmt(valor, 0)} %`), meta ? h("span", { class: "nota" }, meta) : null);
  raiz.append(h("div", { class: "grupos" },
    grupo(["Z1", "Z2"], T("sitio.int.bajo"), dist.bajo, T("sitio.int.meta")),
    grupo(["Z3"], T("sitio.int.limbo"), dist.limbo, T("sitio.int.menos")),
    grupo(["Z4", "Z5"], T("sitio.int.alto"), dist.alto, T("sitio.int.veinte"))));
  raiz.append(h("p", { class: "nota" }, T("sitio.int.nota", { i: ui().textos.incluye || T("sitio.int.incluye") })));
  raiz.append(DS.desplegable({ titulo: T("sitio.int.tabla"), liga: true }, DS.tabla({ etiqueta: T("sitio.int.min_zona"),
    columnas: [{ texto: T("sitio.int.zona") }, { texto: T("sitio.int.min"), num: true }, { texto: "%", num: true }],
    filas: z.map((k) => ({ celdas: [k, fmt(dist.minutos[k]), fmt(pct(k), 0)] })) })));
  return raiz;
}
