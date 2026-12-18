// Dashboard: solo pinta lo que recibe de data.json (la lógica vive en dashboard/build.py).
const VISTAS = ["hoy", "plan", "progreso", "ayuda", "grupo", "viaje", "monito"];   // Progreso tiene dos subvistas: Corridas (#progreso) y Cuerpo (#progreso/cuerpo)
let datos = null;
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

const SEMAFORO_BASE = { verde: ["ok", "✓"], amarillo: ["warn", "!"], rojo: ["bad", "✕"], sin_datos: ["nd", "—"] };
const estadoSemaforo = (id) => {
  const b = SEMAFORO_BASE[id];
  return b && { clase: b[0], icono: b[1], titulo: T(`sitio.semaforo.${id}`), texto: T(`sitio.semaforo.${id}_t`) };
};

const badge = (clase, simbolo, etiqueta) => DS.insignia(clase, simbolo, etiqueta);

const estadoSenal = (estado) => (estado === "ok" ? { clase: "ok", simbolo: "✓" } : estado === "fuera" ? { clase: "warn", simbolo: "!" } : { clase: "nd", simbolo: "—" });

// --- vista Hoy ---

const ui = () => (datos && datos.ui) || { categorias: [], textos: {} };
const categoria = (id) => ui().categorias.find((c) => c.id === id) || { id, nombre: id, letra: id.slice(0, 2).toUpperCase(), clase: "azul" };
const nombreSenal = (id) => (["hrv", "rhr", "sueno"].includes(id) ? T(`sitio.senal.${id}`) : id);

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
    ? (tr.fc_trote ? T("sitio.ritmo_trotando_fc", { r: mmss(tr.ritmo_trote_s), fc: fmt(tr.fc_trote, 0) }) : T("sitio.ritmo_trotando", { r: mmss(tr.ritmo_trote_s) })) + (u.caminadora ? ` · ${T("sitio.caminadora")}` : "")
    : null;
  return [barraRW(tr), h("p", { class: "nota" }, patron), ritmo ? h("p", {}, ritmo) : null].filter(Boolean);
}

// --- Sesiones del plan ---

/** Estado de una sesión del plan como {clase, simbolo, texto, etiqueta} para DS.filaSesion. */
function estadoSesion(est) {
  if (!est) return null;
  if (est.estado === "pendiente") return { clase: "nd", simbolo: "—", texto: T("sitio.ses.pendiente"), etiqueta: T("sitio.ses.pendiente_e") };
  if (est.estado === "no_hecha") return { clase: "nd", simbolo: "✗", texto: T("sitio.nohecha"), etiqueta: T("sitio.nohecha_e") };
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

/** Línea 3 de Hoy: «● Recuperación ⌄». El punto lleva el color del semáforo (verde, amarillo, rojo o gris sin datos); al abrirla salen
 *  el estado, las señales y lo de ayer. Es el único amarillo que no se cierra con «Entendido»: es un dato, no un aviso. */
function recuperacionHoy(d) {
  const sem = d.hoy.semaforo, color = SEMAFORO_BASE[sem.color] ? sem.color : "sin_datos", est = estadoSemaforo(color);
  const ayer = d.hoy.ayer ? T("sitio.ayer", { cat: d.hoy.ayer.categoria, esf: d.hoy.ayer.esfuerzo != null ? T("sitio.ayer_esfuerzo", { v: fmt(d.hoy.ayer.esfuerzo, 1) }) : "" }) : null;
  return DS.desplegable({ titulo: [DS.punto(est.clase, T(`sitio.rec.sr_${color}`)), T("sitio.rec.titulo")], clase: "rec-linea" },
    h("p", { class: "b-t" }, T("sitio.recuperacion", { estado: color === "sin_datos" ? T("sitio.sin_datos_min") : est.titulo.toLowerCase() })),
    DS.senales({ senales: (d.hoy["señales"] || []).map((x) => ({ ...estadoSenal(x.estado), nombre: nombreSenal(x.id), texto: x.texto })), nota: ayer }),
    ligaPorque((ui().porques || {}).semaforo));
}

/** Saludo de Hoy. El nombre NUNCA viene en data.json: la web lo pone en `<main data-nombre>` (solo en tu propia página). La 2.ª línea la arma Python (`hoy.titular`); su ranura siempre existe. */
function saludoHoy(d, enViaje = false) {
  const nombre = ($("app") && $("app").dataset.nombre) || "";
  const titulo = h("h1", {}, nombre ? T("sitio.hoy.hola", { nombre }) : T("sitio.hoy.hola_sin"));
  if (enViaje) {   // arriba de Viajes: solo el saludo con el «+» a la derecha (la línea de hoy va aparte)
    const reg = (ui().primer_inicio || {}).registrar;
    return h("header", { class: "hoy-saludo hoy-saludo-fila ancha" }, titulo,
      reg ? h("a", { class: "card-mas", href: reg, "aria-label": T("sitio.pi.registrar_a"), title: T("sitio.pi.registrar_a") }, "+") : null);
  }
  return h("header", { class: "hoy-saludo ancha" }, titulo,
    h("p", { class: "hoy-estado" }, (d.hoy && d.hoy.titular) || "\u00a0"),
    d.hoy && d.hoy.semaforo ? recuperacionHoy(d) : null);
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
    try {
      const r = await fetch("/avisos/ocultar", { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({ csrf: app.dataset.csrf, id, huella }) });
      if (!r.ok) return;
    } catch (e) { return; }
    app.dataset.avisosOcultos = JSON.stringify({ ...ocultos, [id]: huella });
    repintarVistas();   // el hueco se cierra
  };
  return DS.aviso({ ...props, onEntendido: entendido });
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
  return tipo === "trote_continuo" ? (v >= 95 ? T("sitio.prueba.seguidos", { v: fmt(v, 0) }) : T("sitio.prueba.pct_trote", { v: fmt(v, 0) })) : tipo === "5k" ? tiempoLargo(v) : `${mmss(v)} /km`;
}

/** Tarjeta "Plan terminado": resultado de la prueba contra el inicio (o contra la prueba anterior) y el siguiente paso. */
function tarjetaPlanTerminado(d) {
  const t = d.hoy.tarjeta;
  if (t.tipo !== "plan_terminado") return null;
  const p = t.prueba;
  const c = DS.tarjeta({ titulo: T("sitio.fin.titulo"), clase: "ancha plan-fin" });
  if (!p) c.append(DS.estado("nd", "—", T("sitio.fin.falta"), T("sitio.estado.falta")));
  else {
    c.append(h("p", { class: "big" }, p.valor == null ? T("sitio.fin.sin_resultado", { p: nombrePrueba(p.tipo) }) : valorPrueba(p.tipo, p.valor)),
      h("p", { class: "nota" }, T("sitio.fin.prueba", { p: nombrePrueba(p.tipo), fecha: fechaCorta(p.fecha), km: p.km ? ` · ${fmt(p.km, 2)} km` : "" })));
    if (p.base && p.dif != null) {
      const donde = p.base.fuente === "prueba" ? T("sitio.fin.prueba_del", { fecha: fechaCorta(p.base.fecha) }) : p.base.fuente === "mejor_5k" ? T("sitio.fin.mejor5k", { fecha: fechaCorta(p.base.fecha) }) : T("sitio.fin.inicio");
      const mag = p.tipo === "trote_continuo" ? T("sitio.fin.puntos", { v: fmt(Math.abs(p.dif), 0) }) : p.tipo === "5k" ? tiempoLargo(Math.abs(p.dif)) : T("sitio.fin.spkm", { v: fmt(Math.abs(p.dif), 0) });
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
function lineaSemana(st, vacio, extra = [], clase = "titular") {
  st = st || {};
  const partes = st.corridas
    ? [Tn("sitio.corrida", st.corridas), st.minutos != null ? T("sitio.min_n", { n: fmt(st.minutos, 0) }) : null,
      st.km != null ? T("sitio.km_n", { n: fmt(st.km) }) : null, st.pct_trote != null ? T("sitio.trote_pct", { v: fmt(st.pct_trote, 0) }) : null, ...extra].filter(Boolean)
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
  const bajo = (r.intensidad || {}).bajo;
  const resumen = lineaSemana(r.stats, T("sitio.sin_corridas"), bajo != null ? [T("sitio.sp.bajas", { v: fmt(bajo, 0) })] : [], "sp-resumen");
  const verSemana = () => { semIdx = idxPasada; pintarSemana(d); const x = $("hoy-semana"); if (x && x.firstElementChild) x.firstElementChild.scrollIntoView({ behavior: "smooth", block: "start" }); };
  // La línea 2 vive en el summary: tocar «Entendido» no debe abrir ni cerrar el detalle.
  const linea2 = !sug ? null : sug.tipo === "sigue" ? h("p", { class: "sp-sigue" }, sug.texto)
    : avisoCerrable("sugerencia", { clase: "warn", simbolo: "!", extra: "una-linea", texto: sug.titulo || sug.texto });
  if (linea2 && sug.tipo !== "sigue") linea2.addEventListener("click", (e) => e.preventDefault());
  return DS.tarjeta({ clase: "semana-pasada" }, DS.desplegable({ clase: "cab-d",
    titulo: h("span", { class: "sp-cab" },
      h("span", { class: "sp-linea" }, tiene ? T("sitio.sp.t_sesiones", { a: r.sesiones_hechas, b: r.sesiones_total }) : T("sitio.sp.t_min", { n: fmt(minutos, 0) })),
      tiene ? h("span", { class: `sem-barra${pct >= 100 ? " completa" : ""}`, role: "img", "aria-label": T("sitio.sp.t_sesiones", { a: r.sesiones_hechas, b: r.sesiones_total }) }, h("i", { style: `width:${pct}%` })) : null,
      linea2) },
  h("div", { class: "sp-cuerpo" },
    sug && sug.tipo !== "sigue" && sug.titulo ? h("p", { class: "nota" }, sug.texto) : null,
    resumen,
    idxPasada >= 0 ? DS.boton(T("sitio.sp.ver"), { variante: "texto", chico: true, onclick: verSemana }) : null)));
}

// --- semanas navegables: selector, esta semana, calendario ---

let semIdx = null;           // índice en d.semanas_hoy de la semana elegida
let semInicial = 0;          // desplazamiento pedido por #hoy?sem=+1 (solo se lee al arrancar)

function leerSemanaInicial() {
  const m = location.hash.match(/[?&]sem=([+-]?\d+)/);
  semInicial = m ? parseInt(m[1], 10) : 0;
  if (/[?&]carrera\b/.test(location.hash)) abrirCarrera = true;   // para capturas: #progreso?carrera abre la carrera más nueva
}

const semanasHoy = (d) => d.semanas_hoy || [];

function rangoSemana(s) {
  const a = parseFecha(s.inicio), b = parseFecha(s.fin);
  return a.getMonth() === b.getMonth()
    ? `${a.getDate()}–${b.getDate()} ${MESES[b.getMonth()]}`
    : `${a.getDate()} ${MESES[a.getMonth()]}–${b.getDate()} ${MESES[b.getMonth()]}`;
}

function etiquetaSelector(d, s) {
  if (s.antes_plan) return T("sitio.sel.antes", { r: rangoSemana(s) });
  const total = (d.plan || {}).largo || 0;
  return s.n !== null && s.n !== undefined
    ? (total ? T("sitio.sel.semana_de", { n: s.n, t: total, r: rangoSemana(s) }) : T("sitio.sel.semana", { n: s.n, r: rangoSemana(s) })) + (s.kind ? ` · ${tipoSemana(s.kind)}` : "")
    : T("sitio.sel.del", { r: rangoSemana(s) });
}

function selectorSemana(d) {
  const sems = semanasHoy(d), s = sems[semIdx];
  const mover = (delta) => () => { semIdx = Math.min(Math.max(semIdx + delta, 0), sems.length - 1); pintarSemana(d); };
  const hoyIdx = d.semana_hoy_idx ?? 0;
  return h("div", { class: "selector ancha" },
    DS.selectorSemana({ texto: etiquetaSelector(d, s), sinAnterior: semIdx <= 0, sinSiguiente: semIdx >= sems.length - 1, onAnterior: mover(-1), onSiguiente: mover(1) }),
    semIdx !== hoyIdx ? DS.boton(T("sitio.sel.volver"), { variante: "texto", chico: true, onclick: () => { semIdx = hoyIdx; pintarSemana(d); } }) : null);
}

function tituloSemana(d, s) {
  if (s.estado === "actual") return T("sitio.tit.actual");
  return s.estado === "pasada" && s.inicio === (d.hoy.semana_pasada || {}).inicio ? T("sitio.tit.pasada") : T("sitio.tit.esa");
}

function comparacion(s) {
  const a = s.anterior, st = s.stats;
  if (!a || s.estado === "futura") return null;
  const previa = T(s.estado === "actual" ? "sitio.cmp.pasada" : "sitio.cmp.anterior");
  if (!a.minutos && !a.km) return T("sitio.cmp.sin", { p: previa });
  const total = T("sitio.cmp.total", { p: previa, m: fmt(a.minutos, 0), k: fmt(a.km) });
  // Solo se compara cuando esta semana ya la superó; a media semana una flecha ▼ asusta sin razón.
  if ((st.minutos || 0) < a.minutos) return total;
  const dm = Math.round(st.minutos - a.minutos), dk = Math.round(((st.km || 0) - a.km) * 10) / 10;
  return T("sitio.cmp.supero", { t: total, a: flecha(dm, T("sitio.min_n", { n: Math.abs(dm) })), b: flecha(dk, T("sitio.km_n", { n: fmt(Math.abs(dk)) })) });
}

const flecha = (delta, texto) => `${delta > 0 ? "▲" : delta < 0 ? "▼" : "="} ${texto}`;

/** El anillo de minutos de una semana contra el plan (Hoy, y Plan recién guardado). */
function anilloSemanaPlan(s) {
  const p = s.plan, min = (s.stats || {}).minutos || 0, pct = p.min_pct != null ? p.min_pct : 0;
  return DS.anilloPlan({ pct, titulo: `${fmt(min, 0)} / ${fmt(p.plan_min, 0)} min · ${pct} %`,
    texto: T("sitio.plan.hechas", { h: p.hechas, t: p.total, inc: p.incompletas ? ` · ${Tn("sitio.incompleta", p.incompletas)}` : "" }),
    etiqueta: T("sitio.plan.min_de", { a: fmt(min, 0), b: fmt(p.plan_min, 0) }) });
}

function tarjetaEstaSemana(d, s, accion) {
  const st = s.stats || {};
  const c = DS.tarjeta({ titulo: tituloSemana(d, s), clase: "ancha", accion }, lineaSemana(st, T(s.estado === "futura" ? "sitio.aun_no" : "sitio.sin_corridas")), intensidadCompacta(s));
  if (s.plan_empieza) {   // antes del plan: la semana de hoy liga a la semana 1
    const e = s.plan_empieza;
    c.append(h("p", { class: "nota" }, `${e.texto} · `, DS.boton(T("sitio.sel.ver_s1"), { variante: "texto", chico: true, onclick: () => { semIdx = e.idx; pintarSemana(d); } })));
  }
  const p = s.plan;
  if (p) {
    if (p.faltan) c.append(h("p", { class: "nota" }, p.faltan));
    if (s.estado === "futura") c.append(h("p", { class: "nota" }, T("sitio.plan.futura", { t: p.total, m: fmt(p.plan_min, 0) })));
    else c.append(anilloSemanaPlan(s));
  }
  const comp = comparacion(s);
  if (comp) c.append(h("p", { class: "nota" }, comp));
  c.append(calendarioSemana(d, s));
  return c;
}

const diaTexto = (x) => {
  const partes = [];
  if (x.corrida) partes.push(T("sitio.dia.de", { k: T(x.corrida.carrera ? "sitio.dia.carrera" : "sitio.dia.corrida"), m: fmt(x.corrida.minutos, 0), s: x.corrida.sesion_nombre, e: ["hecha", "incompleta", "extra"].includes(x.corrida.estado) ? T(`sitio.dia.${x.corrida.estado}`) : x.corrida.estado }));
  if (x.corridas_n > 1) partes.push(T("sitio.dia.corridas", { n: x.corridas_n }));
  for (const cf of x.otras || []) {
    partes.push(`${categoria(cf.cat).nombre}${cf.minutos ? ` ${T("sitio.min_n", { n: fmt(cf.minutos, 0) })}` : ""}${cf.esfuerzo != null ? T("sitio.dia.esfuerzo", { v: fmt(cf.esfuerzo, 1) }) : ""}${cf.rpe != null ? T("sitio.dia.rpe", { v: fmt(cf.rpe, 0) }) : ""}`);
  }
  return `${fechaCorta(x.fecha)}: ${partes.length ? partes.join("; ") : T("sitio.dia.sin")}`;
};

/** Varias sesiones en un día: una fila reservada de íconos chicos (máx. 3) y «+n» si hay más; el alto de la celda no cambia. */
const MAX_MARCAS_DIA = 3;
function marcasVarias(marcas) {
  if (marcas.length < 2) return marcas;
  const extra = marcas.length - MAX_MARCAS_DIA;
  return [h("span", { class: "cf-varias" }, ...marcas.slice(0, MAX_MARCAS_DIA), extra > 0 ? h("span", { class: "cf-mas" }, `+${extra}`) : null)];
}

function diaCalendario(x, hoyIso, seleccionado, alTocar) {
  const varias = ui().categorias.length > 1;   // con una sola categoría no hace falta distinguir por color
  const marcaCat = (cat, cfTxt) => {
    const c = categoria(cat);
    return h("span", { class: `cf${varias ? ` cat ${c.clase}` : ""}`, title: c.nombre }, DS.ico(c.icono), cfTxt ? h("span", {}, cfTxt) : null);
  };
  let marca = [];
  if (x.corrida) {
    const cls = x.corrida.estado === "hecha" ? "" : x.corrida.estado === "incompleta" ? " incompleta" : " extra";
    marca = [h("span", { class: `circ${cls}${x.corrida.carrera ? " carrera" : ""}`, "aria-hidden": "true" }, parseFecha(x.fecha).getDate()),
      h("span", { class: "sn" }, DS.ico(x.corrida.icono || (x.corrida.carrera ? "medalla" : "correr")), h("span", {}, `${fmt(x.corrida.minutos, 0)}' ${x.corrida.sesion_nombre}` + (x.corridas_n > 1 ? ` +${x.corridas_n - 1}` : ""))),
      x.corrida.carrera ? h("span", { class: "sn-carrera" }, T("sitio.dia.carrera")) : null];
  }
  const otras = x.otras || [];
  const cfMarca = otras.length === 1 ? [marcaCat(otras[0].cat, otras[0].esfuerzo != null ? fmt(otras[0].esfuerzo, 1) : null)] : marcasVarias(otras.map((cf) => marcaCat(cf.cat, null)));
  return DS.diaCal({ nombre: x.dia_semana, numero: parseFecha(x.fecha).getDate(), hoy: x.fecha === hoyIso, titulo: diaTexto(x), numeroEnMarca: marca.length > 0, hijos: [...marca, ...cfMarca], seleccionado, alTocar });
}

/** ⋯ al fondo del detalle de una corrida: «Marcar / Quitar como carrera». Solo si Python mandó `ref` (la corrida) y `ui.carrera_url` (puede editar);
 *  de alto fijo: el botón flota sobre el ⋯. Al guardar se recarga para que todo (Progreso, calendario) se repinte con lo nuevo. */
function menuCarrera(a) {
  const url = ui().carrera_url, csrf = $("app").dataset.csrf;
  if (!url || !csrf || !a.ref) return null;
  const mandar = async () => {
    try {
      const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({ csrf, ref: a.ref, valor: a.carrera ? "no" : "si" }) });
      if (r.ok) location.reload(); else boton.textContent = T("sitio.act.carrera_err");
    } catch (e) { boton.textContent = T("sitio.act.carrera_err"); }
  };
  const boton = DS.boton(T(a.carrera ? "sitio.act.quitar_carrera" : "sitio.act.marcar_carrera"), { variante: "sec", chico: true, onclick: mandar });
  return h("details", { class: "act-mas" }, h("summary", { "aria-label": T("sitio.act.mas") }, "⋯"), boton);
}

/** El detalle de una actividad (todo viene calculado de Python; lo que falta no se pinta). */
function detalleActividad(dt, a) {
  const tile = (k, valor, unidad) => (valor == null ? null : DS.tile({ k: T(`sitio.act.${k}`), valor, unidad }));
  const ritmo = dt.ritmo_s != null ? tile("ritmo", mmss(dt.ritmo_s), `/${dt.ritmo_unidad || "km"}`) : tile("vel", dt.vel_kmh != null ? fmt(dt.vel_kmh, 1) : null, "km/h");
  const tiles = [tile("duracion", fmt(dt.duracion_min, 0), T("sitio.sl.min")), tile("dist", dt.km != null ? fmt(dt.km) : null, "km"), ritmo,
    tile("fc", dt.fc_prom != null ? fmt(dt.fc_prom, 0) : null, T("sitio.lpm")), tile("fcmax", dt.fc_max != null ? fmt(dt.fc_max, 0) : null, T("sitio.lpm")),
    tile("kcal", dt.kcal != null ? fmt(dt.kcal, 0) : null, "kcal"), tile("desnivel", dt.desnivel_m != null ? fmt(dt.desnivel_m, 0) : null, "m"),
    tile("cadencia", dt.cadencia != null ? fmt(dt.cadencia, 0) : null, T("sitio.act.ppm"))].filter(Boolean);
  const te = dt.te_aerobico != null || dt.te_anaerobico != null
    ? h("p", {}, T("sitio.act.te", { a: dt.te_aerobico != null ? fmt(dt.te_aerobico, 1) : "—", n: dt.te_anaerobico != null ? fmt(dt.te_anaerobico, 1) : "—" }) + (dt.te_etiqueta ? ` · ${dt.te_etiqueta}` : "")) : null;
  const pulso = dt.pulso ? h("p", { class: "nota" }, T("sitio.act.pulso", { p: T(dt.pulso === "banda" ? "sitio.act.pulso_banda" : "sitio.act.pulso_muneca") })
    + (dt.pulso === "muñeca" && dt.ritmo_s != null ? ` · ${T("sitio.act.sin_deriva")}` : "")) : null;
  const partes = (a.partes || []).length > 1 ? h("p", { class: "nota" }, T("sitio.act.partes", { n: a.partes.length, l: a.partes.map((p) => `${p.nombre} ${fmt(p.minutos, 0)}′`).join(" · ") })) : null;
  return h("div", { class: "act-cuerpo" }, partes, DS.tiles({ etiqueta: a.nombre, clase: "act-tiles" }, ...tiles), pulso,
    dt.zonas ? h("div", {}, h("p", { class: "nota" }, T("sitio.act.zonas")), DS.barraZonas(dt.zonas, { compacta: true, sinMeta: true, leyenda: true })) : null, te,
    dt.ritmos_km ? h("p", { class: "nota" }, `${T("sitio.act.por_km")}: ${dt.ritmos_km.map(mmss).join(" · ")}`) : null,
    dt.curva_fc ? h("div", {}, h("p", { class: "nota" }, T("sitio.act.curva_t")), DS.curvaFc(dt.curva_fc)) : null,
    a.cat === "run" ? menuCarrera(a) : null);
}

/** Una actividad del día: tipo, minutos, km y FC prom.; en corridas, la sesión del plan y si se hizo. Al tocarla se abre su detalle. */
function filaActividad(a) {
  const datos = [T("sitio.min_n", { n: fmt(a.minutos, 0) }), a.km != null ? T("sitio.km_n", { n: fmt(a.km) }) : null,
    a.fc_prom != null ? `${fmt(a.fc_prom, 0)} ${T("sitio.lpm")}` : null,
    a.manual && a.rpe != null ? T("sitio.dia.esfuerzo_n", { v: fmt(a.rpe, 0) }) : null].filter(Boolean).join(" · ");
  const ses = a.sesion ? `${a.sesion.nombre} · ${["hecha", "incompleta", "extra", "no_hecha", "pendiente"].includes(a.sesion.estado) ? T(`sitio.dia.${a.sesion.estado}`) : a.sesion.estado}` : null;
  // a mano: la marca y «Editar» (Python manda `manual` y, solo si puede editar, la ruta en ui.editar_manual); van en la misma línea del título, sin cambiar la altura
  const ruta = a.manual ? (ui().editar_manual || {})[a.id] : null;
  const marca = a.manual ? [h("span", { class: "act-mano" }, T("sitio.dia.a_mano")),
    ruta ? h("a", { class: "act-editar", href: ruta, onclick: (e) => e.stopPropagation() }, T("sitio.dia.editar")) : null] : [];
  const cabeza = [h("span", { class: "act-t" }, DS.ico(a.icono || "punto"), a.nombre, ...marca), h("span", {}, [ses, datos].filter(Boolean).join(" · "))];
  if (!a.detalle) return h("div", { class: "act-fila" }, ...cabeza);
  const det = DS.desplegable({ titulo: h("span", { class: "act-fila" }, ...cabeza), clase: "act-det", abierto: detalleAbierto() }, detalleActividad(a.detalle, a));
  det.addEventListener("toggle", () => guardarDetalleAbierto(det.open));
  return det;
}

/* Si el detalle de la actividad está abierto: se recuerda al cambiar de día (en memoria y en localStorage). Por defecto cerrado.
 * EXCEPCIÓN A LA ALTURA FIJA, acordada con Pedro: con el detalle abierto la tarjeta puede cambiar de alto entre días; cerrado, el alto sigue fijo. */
let _detAbierto = null;
function detalleAbierto() {
  if (_detAbierto === null) { try { _detAbierto = localStorage.getItem("detalle_dia_abierto") === "1"; } catch (e) { _detAbierto = false; } }
  return _detAbierto;
}
function guardarDetalleAbierto(v) {
  _detAbierto = !!v;
  try { localStorage.setItem("detalle_dia_abierto", v ? "1" : "0"); } catch (e) { /* sin almacenamiento: queda en memoria */ }
}

/** Día sin actividad: el plan es un orden de sesiones, no días fijos, así que el día solo dice que no hubo actividad (lo pendiente va en «Te faltan»). */
function vacioDia() {
  return [T("sitio.dia.sin_act"), null];
}

/** Tarjeta del día tocado, de alto fijo: cabecera (fecha + «+N más» a la derecha) y una sola ranura (`.dia-ranura`) para el caso normal:
 *  1 actividad, día planeado o descanso. Con 2 o más, se ve la primera y «+N más» abre todas (crecer ahí es explícito). */
function tarjetaDia(x, hoyIso) {
  const acts = x.actividades || [];
  const ranura = (...hijos) => h("div", { class: "dia-ranura" }, ...hijos);
  const caja = h("div", { class: "dia-filas" });
  const cab = h("div", { class: "dia-cab" }, h("p", { class: "prog-t" }, fechaCorta(x.fecha)));
  if (!acts.length) {
    const [t, sub] = vacioDia();
    caja.append(ranura(h("div", { class: "act-fila" }, h("span", { class: "act-t" }, t), sub ? h("span", { class: "nota" }, sub) : null)));
  } else if (acts.length === 1) caja.append(ranura(filaActividad(acts[0])));
  else {
    caja.append(ranura(filaActividad(acts[0])));
    const mas = h("button", { type: "button", class: "dia-mas", onclick: () => { caja.replaceChildren(...acts.map((a) => ranura(filaActividad(a)))); mas.remove(); } },
      T("sitio.dia.mas", { n: acts.length - 1 }));
    cab.append(mas);
  }
  return h("div", { class: "dia-det", "aria-live": "polite" }, cab, caja);
}

/** Calendario de 7 días tocables + la tarjeta del día elegido (hoy; en otra semana, el último con actividad). `mk(x, sel, alTocar)` pinta cada día. */
function calendarioTocable(dias, hoyIso, mk) {
  if (!dias.length) return [];
  const inicial = dias.find((x) => x.fecha === hoyIso) || [...dias].reverse().find((x) => (x.actividades || []).length) || dias[0];
  const det = h("div", {}), botones = [];
  const elegir = (x) => {
    for (const [b, f] of botones) { b.classList.toggle("dia-sel", f === x.fecha); b.setAttribute("aria-pressed", String(f === x.fecha)); }
    det.replaceChildren(tarjetaDia(x, hoyIso));
  };
  const cal = DS.calendario(dias.map((x) => { const b = mk(x, x.fecha === inicial.fecha, () => elegir(x)); botones.push([b, x.fecha]); return b; }));
  elegir(inicial);
  return [cal, det];
}

function calendarioSemana(d, s) {
  const hoyIso = (d.generado || "").slice(0, 10);
  return h("div", { class: "cal-caja" }, ...calendarioTocable(s.dias || [], hoyIso, (x, sel, tocar) => diaCalendario(x, hoyIso, sel, tocar)),
    h("p", { class: "nota" }, T("sitio.cal.nota")));
}

/** Plan vs real por zona: "Z3 o más · 2 de 4 min · 50 %" con ✓/⚠; con una sola zona planeada, "Z2 · 19 de 20 min ✓". */
function lineasPlanVsReal(filas) {
  if (!filas || !filas.length) return null;
  const solo = filas.length === 1;
  return h("div", { class: "pvr" }, filas.map((f) => {
    const nombre = solo ? f.zona : f.zona === "Z5" ? "Z5" : T("sitio.pvr.o_mas", { z: f.zona });
    const v = { n: nombre, h: fmt(f.hecho_min, 0), p: fmt(f.plan_min, 0), pct: f.pct };
    const txt = T(solo ? "sitio.pvr.fila" : "sitio.pvr.fila_pct", v);
    return f.ok ? DS.estado("ok", "✓", `${txt} ✓`, T("sitio.pvr.cumplido")) : DS.estado("nd", "!", `${txt} ⚠`, T("sitio.pvr.debajo"));
  }), filas[0].mucho_arriba
    ? DS.estado("nd", "!", T("sitio.pvr.arriba", { m: fmt(filas[0].arriba_min, 0), z: filas[0].zona }), T("sitio.pvr.muy_arriba"))
    : null);
}

function lineaTecho(c) {
  const txt = T("sitio.techo.txt", { m: fmt(c.min_sobre_techo), t: fmt(c.tolerancia_min, 0) });
  return c.techo_ok ? DS.estado("ok", "✓", txt, T("sitio.techo.ok")) : DS.estado("nd", "!", txt, T("sitio.techo.no"));
}

function lineaDeriva(c) {
  const txt = T("sitio.deriva.txt", { v: fmt(c.deriva_pct, 1) });
  return c.deriva_ok ? DS.estado("ok", "✓", `${txt} ✓`, T("sitio.deriva.baja")) : DS.estado("nd", "!", T("sitio.deriva.buena", { t: txt }), T("sitio.deriva.alta"));
}

/** Fila de una corrida hecha o extra: estado + título, y al abrirla datos, techo y detalle de trote/caminata. */
function filaCorrida(estado, titulo, c, extra = {}) {
  c = c || {};
  const datos = [c.minutos != null ? `${fmt(c.minutos, 0)}'` : null, c.km != null ? T("sitio.km_n", { n: fmt(c.km) }) : null,
    c.pct_trote != null ? T("sitio.trote_pct", { v: fmt(c.pct_trote, 0) }) : null,
    c.ritmo_trote_s ? `${mmss(c.ritmo_trote_s)} /km${c.caminadora ? ` (${T("sitio.caminadora")})` : ""}` : null, textoEsfuerzo(c) || null].filter(Boolean);
  return DS.filaSesion({ nombre: titulo, estado, ...extra, cuerpo: [
    c.carrera ? DS.chip(T("sitio.carrera_chip"), "neutro") : null,
    datos.length ? h("p", {}, datos.join(" · ")) : null,
    c.plan_vs_real ? lineasPlanVsReal(c.plan_vs_real) : null,
    c.techo_ok !== undefined ? lineaTecho(c) : null,
    c.deriva_pct != null ? lineaDeriva(c) : null,
    DS.desplegable({ titulo: T("sitio.ver_detalle"), liga: true }, ...detalleTrote({ trote: c.trote_min != null ? c : null, caminadora: c.caminadora }),
      c.ritmo_ref_s ? h("p", {}, T("sitio.ritmo_fc", { fc: (datos.progreso || {}).fc_ref, r: mmss(c.ritmo_ref_s) })) : null)].filter(Boolean) });
}

const filaHecha = (e) => filaCorrida(estadoSesion(e), `${e.name} · ${e.fecha ? fechaCorta(e.fecha) : ""}`, e.corrida);

function filaExtra(x) {
  return filaCorrida({ clase: "nd", simbolo: "+", texto: T("sitio.extra"), etiqueta: T("sitio.extra_e") }, T("sitio.extra_f", { f: fechaCorta(x.fecha) }), x);
}

function filaNoHecha(e, s) {
  return DS.filaSesion({ nombre: e.name, sub: s ? T("sitio.min_n", { n: s.minutes }) : null, estado: { clase: "nd", simbolo: "✗", texto: T("sitio.nohecha"), etiqueta: T("sitio.nohecha_e") } });
}

/** Hoy con selector de versión (normal / suave / descanso). Solo pinta: Python manda `opciones` y `recomendada`.
 *  Todas las versiones viven en la misma celda (alto fijo); elegir solo cambia cuál se ve. No se guarda la elección. */
function filaHoyElegir(e, s, t, porque) {
  const rec = t.recomendada, ops = t.opciones;
  const sesDe = (v) => (v === "suave" ? s.easy : s);
  const cuerpoDe = (v) => (v === "descanso" ? [h("p", {}, T("sitio.descanso"))]
    : [bloqueSilueta(sesDe(v)), bloqueCalidad(sesDe(v)), detallePasos(sesDe(v))].filter(Boolean));
  const nombreDe = (v) => T(`sitio.hoy.n_${v}`, { n: e.name });
  const minDe = (v) => (v === "descanso" ? "" : `· ${T("sitio.min_n", { n: sesDe(v).minutes })}`);
  const textoPor = (v) => {
    if (v !== rec) return T("sitio.hoy.elegiste", { e: T(`sitio.hoy.l_${v}`), r: T(`sitio.hoy.l_${rec}`) });
    if (rec === "normal") return T("sitio.hoy.rec_normal");
    return t.motivo ? T(`sitio.hoy.rec_${rec}_m`, { m: t.motivo }) : T(`sitio.hoy.rec_${rec}`);
  };
  const nom = h("span", {}, nombreDe(rec)), mi = h("small", {}, minDe(rec));
  const por = h("p", { class: "nota hoy-por" }, textoPor(rec));   // ranura reservada de 2 líneas: elegir no cambia el alto
  // Todas las versiones en la misma celda: el alto es el de la más alta y no cambia al elegir; solo se ve la activa.
  const vers = Object.fromEntries(ops.map((v) => [v, h("div", { class: "hoy-ver", "aria-hidden": String(v !== rec) }, ...cuerpoDe(v))]));
  const mostrar = (v) => { for (const [k, el] of Object.entries(vers)) { el.classList.toggle("oculta", k !== v); el.setAttribute("aria-hidden", String(k !== v)); } };
  mostrar(rec);
  const cont = h("div", { class: "hoy-vers" }, ...Object.values(vers));
  const seg = DS.segmento({ etiqueta: T("sitio.hoy.aria"), modo: "botones", activo: rec,
    opciones: ops.map((v) => ({ id: v, texto: v === "descanso" ? T("sitio.hoy.v_descanso") : T(`sitio.hoy.v_${v}`, { min: sesDe(v).minutes }) })),
    onCambio: (v) => { nom.textContent = nombreDe(v); mi.textContent = minDe(v); por.textContent = textoPor(v); mostrar(v); } });
  return DS.filaSesion({ nombre: h("span", {}, nom, " ", mi), hoy: true,
    estado: { clase: "nd", simbolo: "—", texto: T("sitio.ses.pendiente"), etiqueta: T("sitio.ses.pendiente_e") }, cuerpo: [seg, por, cont, ligaPorque(porque)].filter(Boolean) });
}

function filaHoy(e, s, t, porque) {
  if (s && s.easy && Array.isArray(t.opciones) && t.opciones.length && t.opciones.includes(t.recomendada)) return filaHoyElegir(e, s, t, porque);
  const suave = t.version === "suave";
  const ses = s && suave ? s.easy : s;
  const cuerpo = [];
  if (t.motivo) cuerpo.push(h("p", { class: "nota" }, T("sitio.por", { m: t.motivo })));
  if (t.version === "descanso") cuerpo.push(h("p", {}, T("sitio.descanso")));
  else if (ses) cuerpo.push(...[bloqueSilueta(ses), bloqueCalidad(ses), detallePasos(ses), suave ? null : versionSuave(s), ligaPorque(porque)].filter(Boolean));
  return DS.filaSesion({ nombre: t.version === "descanso" ? e.name : `${e.name}${suave ? T("sitio.suave_par") : ""}`, minutos: t.version === "descanso" || !ses ? null : ses.minutes,
    hoy: true, estado: { clase: "nd", simbolo: "—", texto: T("sitio.ses.pendiente"), etiqueta: T("sitio.ses.pendiente_e") }, cuerpo });
}

function filaPendiente(e, s, porque) {
  const larga = e.tipo === "larga";
  return DS.filaSesion({ nombre: e.name, sub: `${s ? T("sitio.min_n", { n: s.minutes }) : ""}${larga ? `${s ? " · " : ""}${T("sitio.sab_dom")}` : ""}` || null,
    estado: { clase: "nd", simbolo: "—", texto: T("sitio.ses.pendiente"), etiqueta: T("sitio.ses.pendiente_e") },
    cuerpo: s ? [...cuerpoPlan(s), ligaPorque(porque)].filter(Boolean) : [] });
}

const sesionPendiente = (e) => e.estado !== "hecha" && e.estado !== "incompleta" && e.estado !== "no_hecha";

/** La sesión del plan (pasos, minutos, silueta) detrás de una sesión de la semana `s`. */
function sesionDelPlan(d, s, id) {
  const w = s.n != null ? ((d.plan || {}).semanas || []).find((x) => x.n === s.n) : null;
  return w ? (w.sessions || []).find((x) => x.id === id) : null;
}

/** La sesión que va arriba, a la vista: la elige Python (`hoy.tarjeta.arriba_id`) en la semana en curso. {s: semana, e: sesión} o null
 *  (semana completa, plan en pausa, antes de empezar o terminado). Navegar con las flechas no la cambia. */
function sesionArriba(d) {
  const s = semanasHoy(d)[d.semana_hoy_idx ?? 0], t = (d.hoy || {}).tarjeta || {};
  const id = "arriba_id" in t ? t.arriba_id : t.sesion_id || t.proxima_id;   // datos de antes de la clave
  if (!s || s.estado !== "actual" || !id) return null;
  const e = (s.sesiones || []).find((x) => x.id === id);
  return e && sesionPendiente(e) ? { s, e } : null;
}

/** «Lo que sigue»: la sesión de arriba, cerrada como todas. La de hoy trae adentro sus versiones y motivo, y su aviso queda a la
 *  vista debajo; si hoy ya corriste o hiciste algo intenso (lo dice el saludo), va la siguiente tal cual. */
function tarjetaSigue(d) {
  const a = sesionArriba(d);
  if (!a) return null;
  const t = d.hoy.tarjeta, ses = sesionDelPlan(d, a.s, a.e.id);
  const esHoy = t.tipo === "sesion" && t.sesion_id === a.e.id;
  const porque = porqueSesion(a.s.n, a.e.id);
  const fila = esHoy ? filaHoy(a.e, t.sesion || ses, t, porque) : filaPendiente(a.e, ses, porque);
  const aviso = esHoy && t.aviso ? avisoCerrable("hoy", { clase: "warn", simbolo: "!", texto: t.aviso, accion: accionRepetir(t) }) : null;
  return DS.tarjeta({ titulo: T("sitio.hoy.sigue_t"), clase: "filas ancha hoy-sigue" }, ...[fila, aviso].filter(Boolean));
}

/** Las corridas de la semana elegida, todas cerradas. En la semana en curso, sin la que ya va arriba («Otras corridas»; null si no
 *  queda ninguna); sin tarjeta arriba o en otra semana, todas. `accion`: el «+» de registrar. */
function tarjetaTusCorridas(d, s, accion) {
  const a = sesionArriba(d), arriba = a && a.s === s ? a.e.id : null;
  const filas = (s.sesiones || []).filter((e) => e.id !== arriba).map((e) => {
    const ses = sesionDelPlan(d, s, e.id);
    if (e.estado === "hecha" || e.estado === "incompleta") return filaHecha(e);
    if (e.estado === "no_hecha") return filaNoHecha(e, ses);
    return filaPendiente(e, ses, porqueSesion(s.n, e.id));
  });
  filas.push(...(s.extras || []).map(filaExtra));
  if (arriba && !filas.length) return null;
  return DS.tarjeta({ titulo: T(arriba ? "sitio.otras_corridas" : "sitio.tus_corridas"), clase: "filas ancha", accion },
    ...(filas.length ? filas : [DS.estadoVacio({ icono: null, titulo: T("sitio.sin_corridas_sem") })]));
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
  const accion = accionRegistrar(), corridas = tarjetaTusCorridas(d, s, accion);   // el «+» va en la lista; sin lista, en la semana
  caja.replaceChildren(...[selectorSemana(d), tarjetaEstaSemana(d, s, corridas ? null : accion), corridas].filter(Boolean));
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
    h("p", { class: "big" }, T("sitio.rc.linea", { km: fmt(c.distancia_km, 2), t: tiempoLargo(c.tiempo_s), r: c.ritmo_s ? mmss(c.ritmo_s) : "—" })),
    logro ? h("p", {}, logro) : null,
    comp ? h("p", { class: "nota" }, comp) : null,
    extra ? h("p", { class: "nota" }, extra) : null,
    h("a", { class: "liga", href: "#progreso", onclick: () => { abrirCarrera = true; } }, T("sitio.rc.ver")));
}

/** «Tu semana» (domingo desde las 18:00 y todo el lunes): Python manda `hoy.tu_semana` ya decidido; aquí solo se pinta lo que viene.
 *  `desde` es hora local del aparato. El lunes es la misma semana que `hoy.semana_pasada` y la reemplaza (`renderHoy`). */
function tarjetaTuSemana(d) {
  const r = (d.hoy || {}).tu_semana;
  if (!r || new Date() < new Date(r.desde)) return null;
  const idx = semanasHoy(d).findIndex((x) => x.inicio === r.inicio);
  const min = Math.round(r.minutos || 0);
  const tiempo = min >= 60 ? T("sitio.h_min", { h: Math.floor(min / 60), m: String(min % 60).padStart(2, "0") }) : T("sitio.min_n", { n: min });
  const d_ = r.destacado, v = r.viaje;
  const logro = !d_ ? null : d_.tipo === "record" ? T("sitio.ts.record", { marca: d_.marca }) : d_.tipo === "larga" ? T("sitio.ts.larga", { km: fmt(d_.km) }) : T("sitio.ts.completa");
  const verSemana = () => {
    semIdx = idx;
    if ($("hoy-semana")) pintarSemana(d);
    if (navViajes() && vistaActual !== "hoy") { location.hash = "#hoy"; return; }   // desde Viajes: la semana está en Entreno › Semana
    const x = $("hoy-semana");
    if (x && x.firstElementChild) x.firstElementChild.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  return DS.tarjeta({ titulo: T("sitio.ts.titulo"), clase: "tu-semana ancha" },
    h("p", { class: "big" }, r.sesiones_total != null ? T("sitio.ts.sesiones", { a: r.sesiones_hechas, b: r.sesiones_total }) : Tn("sitio.corrida", r.corridas)),
    h("p", {}, T("sitio.ts.cifras", { km: fmt(r.km), t: tiempo })),
    logro ? h("p", {}, logro) : null,
    v ? h("p", { class: "nota" }, T("sitio.ts.viaje", { km: fmt(v.km), lugar: v.lugar })) : null,
    idx >= 0 ? DS.boton(T("sitio.ts.ver"), { variante: "texto", chico: true, onclick: verSemana }) : null);
}

/** Sin plan: «tu semana». Python ya calculó todo (`semana_libre`); aquí solo se pinta. */
/** Aviso fijo (sin «Entendido»): Garmin rechazó la key y hay que cambiarla. Solo en la web (`ui.sync.key_rechazada`). */
function avisoKeyRechazada() {
  if (!(ui().sync || {}).key_rechazada) return null;
  return DS.aviso({ clase: "bad", simbolo: "✕", extra: "ancha", texto: T("sitio.key.aviso"),
    accion: { texto: T("sitio.key.cambiarla"), onclick: () => { location.href = "/garmin/key"; } } });
}

/** Cuántas barras encendidas vio ya este teléfono de esa cuenta (null: nunca, o sin almacenamiento). */
function barrasVistas(llave) {
  try { const n = parseInt(localStorage.getItem(`pasos-${llave}`), 10); return Number.isNaN(n) ? null : n; } catch (e) { return null; }
}
function guardarBarrasVistas(llave, n) {
  try { localStorage.setItem(`pasos-${llave}`, String(n)); } catch (e) { /* sin almacenamiento: no se recuerda */ }
}

/** Las 5 barras de los primeros pasos (ui.primer_inicio.barras: Python decide vista, hechos, siguiente, lista y ligas). Lo único del
 *  sitio es recordar cuántas se vieron: las nuevas se encienden una vez, y con 5 de 5 brincan y la tarjeta se va, solo si aquí se
 *  había visto incompleta (con «reducir movimiento» ya no sale). «Saltar» y «No tengo Garmin» vuelven a pedir data.json. */
function tarjetaPasos(b) {
  const { vista, hechos: n, llave } = b, antes = barrasVistas(llave), completa = vista === "completa";
  if (completa) {
    if (antes === null || antes >= n) return null;
    if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) { guardarBarrasVistas(llave, n); return null; }
  }
  const csrf = $("app").dataset.csrf || "", paso = b.pasos.find((p) => p.id === b.siguiente);
  const post = (url, extra = {}) => fetch(url, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ csrf, ...extra }) });
  const saltar = (texto) => {
    if (!csrf) return null;
    const boton = DS.boton(texto, { variante: "texto", onclick: async () => {
      boton.disabled = true;
      try { if ((await post(b.ocultar, { id: paso.saltar, huella: "0" })).ok) await recargarDatos(); } catch (e) { /* sin red: todo sigue igual */ }
      boton.disabled = false;
    } });
    return boton;
  };
  const props = { vista, barras: { hechos: n, desde: antes ?? 0, sigue: vista !== "historial", etiqueta: T(vista === "historial" ? "sitio.pi.barras_espera" : "sitio.pi.barras", { n }) },
    lista: b.lista.map((id) => ({ texto: T(`sitio.pi.paso_${id}`), href: b.pasos.find((p) => p.id === id).url })) };
  if (vista === "garmin") {
    const msg = h("p", { class: "pi-msg", role: "status" }, "\u00a0");   // ranura reservada: el resultado de «Enviarme la guía» no empuja nada
    const mandar = async () => {
      let clave = "liga_error";
      try { const r = await post(b.liga); if (r.ok) clave = /liga=limite/.test(r.url) ? "liga_limite" : "liga_ok"; } catch (e) { /* queda el error */ }
      msg.textContent = T(`sitio.pi.${clave}`);
    };
    Object.assign(props, { cuenta: T("sitio.pi.cuenta", { n }), titulo: T("sitio.pi.garmin_t"), texto: T("sitio.pi.garmin_x"), nota: csrf ? msg : null,
      acciones: [DS.boton(T("sitio.pi.conectar"), { href: paso.url }), csrf ? DS.boton(T("sitio.pi.liga"), { variante: "sec", onclick: mandar }) : null,
        saltar(T("sitio.pi.sin_garmin"))].filter(Boolean) });
  } else if (vista === "historial") {
    const m = b.meses;   // historial por bloques de un mes: cuántos van (ausente en datos viejos)
    Object.assign(props, { titulo: T("sitio.pi.historial_t"), mientras: T("sitio.pi.mientras"),
      texto: m && m.hechos ? T("sitio.pi.historial_n", { n: m.hechos, total: m.total }) : T("sitio.pi.historial_x") });
  } else if (paso) {
    Object.assign(props, { titulo: T("sitio.pi.compacta", { n, paso: T(`sitio.pi.sigue_${paso.id}`) }),
      acciones: [DS.boton(T(`sitio.pi.paso_${paso.id}`), { href: paso.url }), saltar(T("sitio.pi.saltar"))].filter(Boolean) });
  } else props.titulo = T("sitio.pi.n_de", { n });
  const ranura = h("div", { class: "pi-ranura ancha", "data-una-vez": `pasos-${llave}-${vista}-${n}` }, h("div", { class: "pi-colapsa" }, DS.primerosPasos(props)));
  ranura.setAttribute("data-en-pantalla", "");   // abajo en Hoy: se anima (y se despide) cuando de veras se ve
  ranura.alVerse = () => {   // mientras llega el historial las barras no muestran cuántas van: no se dan por vistas
    guardarBarrasVistas(llave, vista === "historial" ? Math.min(antes ?? 0, n) : n);
    if (completa) setTimeout(() => { ranura.classList.add("cerrada"); setTimeout(() => ranura.remove(), 400); }, 2200);
  };
  return ranura;
}

/** «+» de «Registrar actividad» para el encabezado de una tarjeta, solo con Garmin (`ui.primer_inicio.discreto`) y si se puede registrar; si no, null.
 *  Con Garmin el botón grande (`botonRegistrar`) se va, salvo que Hoy no tenga ninguna tarjeta donde ponerlo. */
function accionRegistrar() {
  const pi = ui().primer_inicio || {};
  return pi.discreto === true && pi.registrar ? { href: pi.registrar, etiqueta: T("sitio.pi.registrar_a") } : null;
}

/** «+ Registrar actividad» grande, bajo la sesión (lo decide Python, ui.primer_inicio): sin Garmin, o con Garmin si Hoy no tiene
 *  ninguna tarjeta donde poner el «+» (`hayTarjeta` = false). Sin la clave o sin permiso, null. */
function botonRegistrar(hayTarjeta = true) {
  const pi = ui().primer_inicio || {};
  return pi.registrar && !(pi.discreto === true && hayTarjeta)
    ? h("div", { class: "pi-registrar ancha" }, DS.boton(T("sitio.pi.registrar"), { variante: "sec", href: pi.registrar })) : null;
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
      el.remove();   // se va al instante; si no se pudo guardar, vuelve en la siguiente carga
      try {
        await fetch(v.ocultar, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
          body: new URLSearchParams({ csrf: $("app").dataset.csrf || "" }) });
        delete datos.ui.viaje;
      } catch (e) { /* sin red: vuelve a salir */ }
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

function tarjetaCamino(v) {
  const grupo = typeof v.grupo === "string", llego = v.estado === "llego", regreso = v.sentido === "regreso", num = (n) => fmt(n, n % 1 ? 1 : 0);
  const titulo = v.corto
    ? T(llego ? "sitio.viaje.hoy_g_llegaron" : regreso ? "sitio.viaje.hoy_regreso_t" : "sitio.viaje.hoy_gc_t", { ruta: v.ruta })
    : grupo
    ? T(llego ? "sitio.viaje.hoy_g_llego_t" : regreso ? "sitio.viaje.hoy_g_regreso_t" : "sitio.viaje.hoy_g_t", { grupo: v.grupo, ruta: v.ruta })
    : T(llego ? "sitio.viaje.hoy_llego_t" : regreso ? "sitio.viaje.hoy_regreso_t" : "sitio.viaje.hoy_t", { ruta: v.ruta });
  const falta = llego ? T(grupo ? "sitio.viaje.hoy_g_sigue" : "sitio.viaje.hoy_sigue") : v.falta ? T("sitio.viaje.hoy_falta", { n: num(v.falta.km), lugar: v.falta.lugar }) : "";
  const km = typeof v.km === "number" ? T("sitio.viaje.hoy_km", { km: num(v.km), total: fmt(v.total, 0) }) : "";
  const abrir = grupo ? "sitio.viaje.g_abrir" : "sitio.viaje.hoy_abrir";
  const el = h("a", { class: "card viaje-ruta ancha", href: (grupo ? `#juntos/${v.grupo_id}/viaje` : enViajes() ? "#viaje/mio" : "#progreso/viaje"),
    "aria-label": [titulo, falta, km, T(abrir)].filter(Boolean).join(". ") },
    h("span", { class: "vr-cab" }, h("span", { class: "vr-t" }, titulo)),
    v.lugares ? h("span", { class: v.monitos === false ? "vr-dib vr-sin" : "vr-dib", "aria-hidden": "true" }) : null,
    h("span", { class: "vr-pie" }, h("span", { class: "vr-falta" }, falta), h("span", { class: "vr-km" }, km)),
    renglonPie(v));
  // sin el código (sin red) la tarjeta se queda con sus textos
  if (v.lugares) cargarViajeHoy().then(() => VIAJE_HOY.pintar(el, v, (((ui().primer_inicio || {}).barras) || {}).llave)).catch(() => {});
  return el;
}

const viajeEnCurso = (v) => !!v && (v.estado === "en_camino" || v.estado === "llego");

/** La tarjeta de tu viaje; null sin viaje en curso o recién llegado, y en el sitio del coach. */
function tarjetaViajeHoy() {
  const v = ui().viaje;
  return viajeEnCurso(v) && !deCoach() ? tarjetaCamino(v) : null;
}

/** Una tarjeta por cada viaje de grupo que manda Python (`ui.viajes_grupo`); en el sitio del coach, ninguna. */
function tarjetasViajeGrupo() {
  return deCoach() ? [] : (ui().viajes_grupo || []).filter(viajeEnCurso).map((v) => tarjetaCamino(v));
}

/** La cuenta para `NOTIF`: la web la pone en <main> solo en tu propia página; el coach viendo a su atleta nunca suscribe ni invita. */
function cuentaNotif() {
  const ds = $("app").dataset;
  return deCoach() || !ds.csrf || !ds.notif ? null : { estado: ds.notif, clave: ds.notifClave, csrf: ds.csrf };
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
    aqui: async () => {
      if (ocupado) return;
      ocupado = true;
      try {
        await NOTIF.activar(cuenta);
        notifToque = false;
        if (NOTIF.tarjeta(cuenta.estado, false) !== "aqui") el.remove();   // activadas o bloqueadas: ya no toca; sin responder, se queda
      } catch (e) { /* sin red o no se pudo: la tarjeta se queda para intentar otra vez */ }
      ocupado = false;
    },
  }[cual];
  const el = DS.aviso({ clase: "ok", simbolo: "✓", titulo: T(`sitio.notif.${textos[0]}`), texto: T(`sitio.notif.${textos[1]}`), extra: "ancha",
    accion: tocar ? { texto: T("sitio.notif.card_boton"), onclick: tocar } : null,
    onEntendido: () => { recordar(); el.remove(); } });
  return el;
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
  const rec = sl.recuperacion, nada = !!(ui().primer_inicio || {}).sin_actividad;   // sin ni una actividad: fuera las tarjetas vacías
  const accion = accionRegistrar(), enSemana = !nada;   // el «+» va en la tarjeta de la semana; si no sale, en Recuperación; si tampoco, botón grande
  const racha = sl.racha_semanas || 0, invita = navViajes() ? {} : invitaciones();   // con la barra nueva las invitaciones viven en Viajes
  $("vista-hoy").replaceChildren(...[
    saludoHoy(d),
    avisoKeyRechazada(),
    invita.arriba,
    nada ? null : selector,
    nada ? null : DS.tarjeta({ titulo: T("sitio.sl.titulo"), clase: "ancha", accion },
      sl.actividades ? DS.tiles({ etiqueta: T("sitio.sl.titulo") },
        DS.tile({ k: T("sitio.sl.minutos"), valor: fmt(sl.minutos, 0), unidad: T("sitio.sl.min"), deltas: dif(sl.minutos, sl.promedio_minutos, T("sitio.sl.min")) }),
        DS.tile({ k: T("sitio.sl.km"), valor: fmt(sl.km, 1), unidad: "km", deltas: dif(sl.km, sl.promedio_km, "km") }),
        DS.tile({ k: T("sitio.sl.racha"), valor: String(racha), unidad: T(racha === 1 ? "sitio.sl.semana_1" : "sitio.sl.semana_n") }))
        : DS.estadoVacio({ icono: null, titulo: T("sitio.sl.vacia"), texto: T("sitio.sl.vacia_x") }),
      h("div", { class: "cal-caja" }, ...dias)),
    botonRegistrar(enSemana || !!rec),
    recordatorioCorrida(),
    sl.intensidad ? zonaBar(sl.intensidad) : null,
    rec ? DS.tarjeta({ titulo: T("sitio.sl.recup"), accion: enSemana ? null : accion },
      rec.hrv_7d != null ? h("div", { class: "kv" }, h("span", {}, T("sitio.sl.hrv")), h("span", {}, `${fmt(rec.hrv_7d, 0)} ms`)) : null,
      rec.rhr_7d != null ? h("div", { class: "kv" }, h("span", {}, T("sitio.sl.rhr")), h("span", {}, `${fmt(rec.rhr_7d, 0)} ${T("sitio.lpm")}`)) : null,
      rec["sueño_7d"] != null ? h("div", { class: "kv" }, h("span", {}, T("sitio.sl.sueno")), h("span", {}, T("sitio.sl.horas", { n: fmt(rec["sueño_7d"], 1) }))) : null)
      : nada || !esta ? null : DS.tarjeta({ titulo: T("sitio.sl.recup") }, DS.estadoVacio({ icono: null, titulo: T("sitio.sl.recup_vacia"), texto: T("sitio.sl.recup_vacia_x") })),
    cuentaRegresiva(d),
    ...(navViajes() ? [] : [tarjetaViajeHoy(), ...tarjetasViajeGrupo()]),
    d.aviso_zonas ? avisoCerrable("zonas", { clase: "warn", simbolo: "!", extra: "ancha", texto: d.aviso_zonas }) : null,
    invita.abajo].filter(Boolean));
}

/** Hoy, en orden: saludo y avisos urgentes, la sesión que sigue (o el plan terminado), la semana y sus días, las otras corridas,
 *  la carrera (cuenta regresiva y resultado reciente), la semana pasada y una sola invitación. */
function renderHoy(d) {
  PINTAR.hoy = [];
  if (ui().sin_plan && d.semana_libre) return renderHoySinPlan(d);
  const sems = semanasHoy(d);
  if (semIdx === null) semIdx = Math.min(Math.max((d.semana_hoy_idx ?? 0) + semInicial, 0), Math.max(sems.length - 1, 0));
  const invita = navViajes() ? {} : invitaciones();   // con la barra nueva las invitaciones viven en Viajes
  $("vista-hoy").replaceChildren(...[
    saludoHoy(d),
    avisoKeyRechazada(),
    d.hoy.semaforo.repetir_semana
      ? avisoCerrable("repetir", { clase: "bad", simbolo: "✕", extra: "ancha", texto: [h("strong", {}, T("sitio.rep.t")), T("sitio.rep.d")] })
      : null,
    avisoRetomar(d),
    invita.arriba,
    tarjetaPlanTerminado(d) || tarjetaSigue(d),
    botonRegistrar(sems.length > 0),
    recordatorioCorrida(),
    h("div", { id: "hoy-semana" }),
    cuentaRegresiva(d),
    ...(navViajes() ? [] : [tarjetaViajeHoy(), ...tarjetasViajeGrupo(), tarjetaResultadoCarrera(d)]),
    ...slotSemanaPasada(d),
    d.aviso_zonas ? avisoCerrable("zonas", { clase: "warn", simbolo: "!", extra: "ancha", texto: d.aviso_zonas }) : null,
    invita.abajo].filter(Boolean));
  pintarSemana(d);
  DS.animar.entrada();
  CELEBRA_HOY.pintar(d);
}
/** El lugar de «semana pasada»: «Tu semana» va primero; cuando sale reemplaza a la de semana pasada (domingo desde las 18:00 y lunes; antes, la de semana pasada). */
function slotSemanaPasada(d) {
  const ts = navViajes() ? null : tarjetaTuSemana(d);   // con la barra nueva «Tu semana» va arriba de Viajes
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
  if (!dist || !dist.minutos) return null;
  const barra = DS.barraZonas(dist, { etiquetas: true });
  if (!barra) return null;
  return h("div", { class: "int-sem" }, barra, h("p", { class: "nota" }, T("sitio.int.bajo_meta", { v: fmt(dist.bajo, 0) })));
}

function zonaBar(dist) {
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
