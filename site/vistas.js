// Ayuda, tema, rutas, menú y arranque. Se carga al final, después de vista_*.js.
// --- Plan: zonas y reglas · Progreso: carga ---

const DET = {};

function tarjetaFcMax(d) {
  const f = (d.detalles || {}).fc_max || {};
  const u = (d.detalles || {}).umbrales || {};
  const ses = f.sesiones || [];
  const faltan = Math.max(0, 2 - (f.semanas_medidas || 0));
  const cuerpo = !ses.length
    ? [h("p", { class: "nota" }, ui().textos.fcmax_vacia || T("sitio.fcm.vacia"))]
    : [h("div", { class: "kv" }, h("span", {}, T("sitio.fcm.clases")), h("span", {}, ses.length)),
      h("div", { class: "kv" }, h("span", {}, T("sitio.fcm.pico")), h("span", {}, `${fmt(f.pico, 0)} ${T("sitio.lpm")}`)),
      h("div", { class: "kv" }, h("span", {}, T("sitio.fcm.est", { m: fmt(u.max_hr_floor, 0) })),
        h("span", {}, `${fmt(f.estimacion, 0)} ${T("sitio.lpm")}`)),
      f.listo ? DS.estado("ok", "✓", T("sitio.fcm.lista"), T("sitio.fcm.lista_e"))
        : DS.estado("nd", "—", Tn("sitio.fcm.faltan", faltan), T("sitio.fcm.en_curso")),
      f.revisar ? avisoCerrable("fcmax",
        { clase: "warn", simbolo: "!", texto: T("sitio.fcm.revisar", { v: fmt(u.max_hr_review_above, 0) }) }) : null];
  const zonas = d.zonas || [];
  return DS.tarjeta({ titulo: T("sitio.fcz.titulo") }, ...cuerpo,
    zonas.length ? h("div", { class: "zonas-fc" },
      h("p", { class: "nota" }, T("sitio.fcz.uso", {
        v: fmt(f.config, 0),
        f: T(f.fuente === "reloj" ? "sitio.fcz.reloj" : "sitio.fcz.respaldo"),
        r: fmt(d.rhr_promedio_7d, 0),
      })),
      h("p", { class: "nota" }, `${T(`sitio.zonas.origen_${ui().zonas_origen || "calculadas"}`)} `,
        ui().zonas_url ? h("a", { href: ui().zonas_url }, T("sitio.zonas.cambiar")) : null),
      DS.tabla({
        etiqueta: T("sitio.fcz.tabla"),
        columnas: [{ texto: T("sitio.fcz.zona") }, { texto: T("sitio.fcz.rango"), num: true }],
        filas: zonas.map((z) => ({ celdas: [
          h("span", { class: "zchip" }, h("i", { style: `background:var(--${z.zona.toLowerCase()})`, "aria-hidden": "true" }), z.zona),
          `${z.piso}–${z.techo}`,
        ] })),
      }))
      : DS.estadoVacio({ icono: null, titulo: T("sitio.fcz.sin") }));
}

// --- ayuda (#ayuda): bloques ya armados en Python con la config de cada persona ---

let rutaPrevia = conViajes() ? "#viaje" : "#hoy";   // a dónde regresa «← Volver»

function renderAyuda(d) {
  const bloques = d.ayuda || [];
  const irAtras = () => { location.hash = rutaPrevia; };
  const volver = h("div", { class: "ancha" }, DS.boton(T("sitio.ay.volver"), { variante: "texto", onclick: irAtras }));
  const tarjeta = (b) => DS.tarjeta({ titulo: b.titulo, clase: "ancha ayuda-bloque" },
    ...(b.parrafos || []).map((p) => h("p", {}, p)),
    (b.lista || []).length
      ? h("ul", { class: "reglas" }, b.lista.map((i) => h("li", {}, i.t ? h("strong", {}, `${i.t}: `) : null, i.x)))
      : null);
  // first the trips and walks (for everyone), then the training blocks Python built, each under its own heading
  const viajes = [
    tarjeta({ titulo: T("sitio.ay.v1_t"), parrafos: [T("sitio.ay.v1_x")] }),
    tarjeta({ titulo: T("sitio.ay.v2_t"), parrafos: [T("sitio.ay.v2_x")] }),
    tarjeta({ titulo: T("sitio.ay.v3_t"), parrafos: [T("sitio.ay.v3_x")] }),
    tarjeta({ titulo: T("sitio.ay.v4_t"), parrafos: [T("sitio.ay.v4_x")] }),
    tarjeta({ titulo: T("sitio.ay.v5_t"), parrafos: [T("sitio.ay.v5_x")] }),
  ];
  const entreno = bloques.length ? [h("h3", { class: "titular ancha" }, T("sitio.ay.entreno_t")), ...bloques.map(tarjeta)] : [];
  $("vista-ayuda").replaceChildren(volver, h("h2", { class: "titular ancha" }, T("sitio.ay.titulo")),
    h("h3", { class: "titular ancha" }, T("sitio.ay.via_t")), ...viajes, ...entreno);
}

function tarjetaCarga(det) {
  PINTAR.progreso.push(dibujarDetalles);
  const c = bloqueCarga(det);
  DET.carga = { sub: h("p", { class: "nota" }), chart: h("div", { class: "chart-wrap" }), extra: h("div", { class: "pie-graf" }) };
  const titulo = h("h3", { class: "titular" }, T("sitio.ult_n_sem", { n: (det.carga_semanas || []).length }));
  c.append(titulo, DET.carga.sub, DET.carga.chart, DET.carga.extra);
  c.classList.add("ancha");
  return c;
}

function dibujarDetalles() {
  if (!DET.carga || !datos) return;
  const ancho = DET.carga.chart.clientWidth;
  if (!ancho) return;
  const t = DET.carga;
  const semanas = ((datos.detalles || {}).carga_semanas || []);
  const cats = ui().categorias;
  const clases = [...cats.map((c) => c.clase), "s2"];
  const nombres = [...cats.map((c) => c.nombre), T("sitio.carga.corrida")];
  const barras = semanas.map((s) => ({
    inicio: s.inicio,
    actual: s.actual,
    valores: [...cats.map((c) => (s.cargas || {})[c.id] || 0), s.carga_corrida || 0],
  }));
  const suma = (s) => s.valores.reduce((a, v) => a + v, 0);
  t.sub.textContent = T("sitio.carga.nota");
  t.chart.replaceChildren(barChart({
    ancho, semanas: barras, etiqueta: T("sitio.carga.et"), clases,
    texto: (s) => T("sitio.carga.txt", {
      f: fechaLarga(s.inicio),
      n: nombres.map((n, i) => `${n} ${fmt(s.valores[i], 0)}`).join(" · "),
      t: fmt(suma(s), 0),
    }),
  }));
  t.extra.replaceChildren(DS.leyenda(clases.map((c, i) => [COLOR_CLASE[c], nombres[i]])),
    barras.length ? tablaDatos(
      [T("sitio.vol.cols").split(",")[0], ...nombres],
      barras.slice().reverse().map((s) => [fechaLarga(s.inicio), ...s.valores.map((v) => fmt(v, 0))]),
    ) : "");
}

// --- tema ---

const temaActual = () => (document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark");

function cambiarTema(ev) {
  const nuevo = temaActual() === "light" ? "dark" : "light";
  const aplicar = () => {
    document.documentElement.setAttribute("data-theme", nuevo);
    document.querySelector('meta[name="color-scheme"]').setAttribute("content", nuevo);
    try { localStorage.setItem("tema", nuevo); } catch (e) { /* sin almacenamiento: vale solo esta visita */ }
    ponerColorBarra();
    avisarTemaApp(nuevo);   // the native app follows the theme
    pintarEncabezado();
  };
  DS.animar.tema(aplicar, ev && ev.currentTarget);
}

// --- arranque ---


// Plan y Hoy redibujan lo suyo; Progreso, solo la subvista visible (las gráficas necesitan ancho).
const REDIBUJAR = {
  hoy: () => PINTAR.hoy.forEach((f) => f()),
  plan: () => PINTAR.plan.forEach((f) => f()),
  progreso: () => {
    const sub = subProgreso === "cuerpo" ? "cuerpo" : subProgreso === "viaje" ? "viaje" : "progreso";
    // una gráfica que truena no frena las demás
    PINTAR[sub].forEach((f) => { try { f(); } catch (e) { console.error("Progress chart:", e); } });
  },
  ayuda: () => {},
  viaje: () => {},   // se pinta al entrar (renderSencillo / renderSencilloMio)
  grupo: () => {},   // se baja de la red al entrar (cargarGrupo), no al cambiar el tamaño
  actividades: () => {},   // asked for on entering (abrirActividades), not on resize
  monito: () => {},   // se pide al entrar (cargarMonito)
  sueno: () => {},   // painted on entering (renderSleepDetail); its charts follow the width by themselves
};
let vistaActual = null;

// Rutas viejas que siguen sirviendo.
const ALIAS_RUTA = { cuerpo: "progreso/cuerpo", detalles: "plan" };

// Cuántos grupos hay: con data.json, el suyo; antes, el que la web puso en <main data-grupos> (sin atributo: 0).
const nGrupos = () => datos && ui().grupos != null ? ui().grupos : parseInt(($("app") && $("app").dataset.grupos) || "0", 10) || 0;
/** La barra de pestañas Viajes | Entreno: sin Entreno no hay barra;
 *  sin Viajes (coach, build local) tampoco: Entreno lleva su propio segmento. */
const pintarTabs = () => {
  const tabs = !conViajes() || !hayEntreno() ? [] : [DS.tabs({ items: tabsViajes(), actual: null })];
  $("tabs").replaceChildren(...tabs);
  pintarFlotante(vistaActual);
};
let ultimoEntreno = "#hoy";   // la pestaña Entreno abre el último segmento que viste
const ENTRENO = ["hoy", "plan", "progreso"];
const RUTA_ENTRENO = { hoy: "#hoy", plan: "#plan", progreso: "#progreso", cuerpo: "#progreso/cuerpo" };
/** Qué pestaña se enciende con cada vista: Hoy/Plan/Progreso son Entreno y el resto es Viajes. */
const tabDe = (v) => (ENTRENO.includes(v) || v === "actividades" || v === "sueno" ? "entreno" : v === "ayuda" ? null : "viajes");
/** Las pestañas de la barra nueva: Viajes y Entreno (Entreno abre el último segmento visto). */
const tabsViajes = () => [{ id: "viajes", texto: T("sitio.tab.viajes"), icono: "globo", href: "#viaje", punto: true, nuevo: puntoViajes() },
  { id: "entreno", texto: T("sitio.tab.entreno"), icono: "hoy", href: ultimoEntreno }];
/** Puntito en Viajes cuando estás en Entreno y algún grupo tiene mensajes sin leer (lo dice `sin_leer` de /api/grupos, ya en caché). */
const puntoViajes = () => conViajes() && ENTRENO.includes(vistaActual) && (grupoCache.lista || []).some((x) => x.sin_leer > 0);
const pintarPuntoViajes = () => {
  const tab = document.querySelector('#tabs [data-tab="viajes"]');
  if (tab) tab.dataset.nuevo = String(puntoViajes());
};
const selBotonMenu = () => `#encabezado [aria-label="${T("sitio.ds.menu")}"]`;

/** Ícono de cada liga del menú ☰ (si ui.menu trae `icono`, gana el suyo). */
const ICONO_MENU = {
  "/instalar?ver=1": "descarga",
  "/ajustes": "engrane",
  "/ajustes/inicio": "engrane",
  "/aprende": "ayuda",
  "/salir": "salida",
  "/admin": "personas",
  "/admin/panel": "progreso",
  "/admin/uso": "progreso",
  "/diseno": "hoy",
  "/perfil": "persona",
  "/notificaciones": "campana",
  "/#monito": "monito",
  "/actividad/nueva": "editar",
  "/plan/nuevo": "plan",
};

/** «Instalar app» solo tiene sentido en un teléfono o tableta donde la app no está instalada (eso solo lo sabe el navegador). */
function puedeInstalar() {
  const ua = navigator.userAgent || "";
  const instalada = (window.matchMedia && matchMedia("(display-mode: standalone)").matches) || navigator.standalone;
  return !ui().app && !instalada && (/iPhone|iPad|iPod|Android/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1));
}

/** Las ligas de ui.menu y, aparte y con su letrero, las de ui.menu_admin (Python solo la manda a quien es admin). */
function itemsMenu() {
  const liga = (i) => ({ texto: i.texto, href: i.url, icono: i.icono || ICONO_MENU[i.url.replace(/^\/a\/\d+/, "")] || "punto",
    onclick: i.url === "/salir" ? confirmarSalir : undefined });
  const adm = ui().menu_admin;
  const propias = (ui().menu || []).filter((i) => !i.url.startsWith("/instalar") || puedeInstalar());
  // Inside the native apps (App Store 5.1.1(v)): an explicit entry to delete the account, right before «Salir»
  // (the page asks to type the word).
  const borrar = { texto: T("sitio.menu.borrar_cuenta"), href: "/privacidad/mis-datos", icono: "punto" };
  const items = propias.map(liga);
  if (ui().app) {
    const corte = propias.findIndex((i) => i.url === "/salir");
    items.splice(corte < 0 ? items.length : corte, 0, borrar);
  }
  const tema = temaActual() === "light" ? "dark" : "light";
  const filaTema = { texto: T(tema === "light" ? "sitio.ds.tema_claro" : "sitio.ds.tema_oscuro"), icono: tema === "light" ? "sol" : "luna",
    onclick: (ev) => { cambiarTema(ev); ponerMenu(false, false); } };
  return [filaTema, ...items, ...(adm ? [{ separador: true }, { titulo: adm.titulo }, ...adm.items.map(liga)] : [])];
}

/** «Salir» del ☰: pide confirmar en un diálogo y manda el mismo POST /salir que la página
 *  (sin CSRF a mano, sin JS queda la página /salir). */
function confirmarSalir(ev) {
  const csrf = $("app").dataset.csrf;
  if (!csrf) return;   // sin token no hay POST posible: la liga lleva a la página de siempre
  ev.preventDefault();
  if (menuAbierto) ponerMenu(false, false);
  const salir = DS.boton(T("sitio.salir.si"), { onclick: async (e) => {
    const res = await accion(e.currentTarget,
      () => fetchRed("/salir", { method: "POST", credentials: "same-origin", body: new URLSearchParams({ csrf }) }));
    if (res.ok) location.assign("/");   // sin sesión carga la entrada, que avisa a la app nativa (sesionCerrada)
  } });
  const d = grupoDialogo(T("sitio.salir.titulo"), [h("p", {}, T("sitio.salir.texto")), h("div", { class: "botones" },
    salir,
    DS.boton(T("sitio.ds.cancelar"), { variante: "sec", onclick: () => d.close() }))]);
}

let menuAbierto = false;

/** Abre o cierra el menú ☰: Esc y tocar fuera lo cierran, y el foco regresa al botón. */
function ponerMenu(abrir, foco = true) {
  const pop = $("menu-pop"), btn = document.querySelector(selBotonMenu());
  menuAbierto = abrir;
  pop.hidden = !abrir;
  if (btn) btn.setAttribute("aria-expanded", String(abrir));
  if (abrir) {
    pop.replaceChildren(DS.menu({ quien: ui().usuario || null, items: itemsMenu() }));
    const primera = pop.querySelector("a, button");
    if (primera) primera.focus();
  } else if (foco && btn) btn.focus();
}

/** Texto con **negritas** → nodos (texto y <strong>). */
function conNegritas(texto) {
  return String(texto).split("**").map((x, i) => (i % 2 ? h("strong", {}, x) : x));
}

/** Diálogo «Autoriza una vez»: explica qué pasa en GitHub antes de mandar a la persona (liga `url`, normalmente ui.sync.url_autorizar).
 *  El nombre de su copia sale de ui.sync.repo. El dibujo es el mismo SVG de la guía, metido inline para que tome los colores del tema;
 *  su caja reserva el alto (aspect-ratio) y, si no carga, queda vacía sin mover nada. */
function dialogoAutorizar(url) {
  const repo = (ui().sync || {}).repo;
  const dibujo = h("div", { class: "dl-dibujo", role: "img", "aria-label": T("sitio.auth.dibujo_aria") });
  fetch("/dibujo-github.svg")
    .then((r) => (r.ok ? r.text() : ""))
    .then((svg) => { if (svg.startsWith("<svg")) dibujo.innerHTML = svg; })
    .catch(() => {});
  const d = DS.dialogo({ titulo: T("sitio.auth.titulo"), cerrar: T("sitio.auth.ahora_no"), cuerpo: [
    h("p", {}, T("sitio.auth.intro")),
    h("ol", { class: "auth-pasos" },
      h("li", {}, conNegritas(T("sitio.auth.p1"))),
      h("li", {}, conNegritas(repo ? T("sitio.auth.p2", { repo }) : T("sitio.auth.p2_sin"))),
      h("li", {}, conNegritas(T("sitio.auth.p3")), " ", h("small", { class: "auth-nota" }, T("sitio.auth.nota")))),
    dibujo,
    h("p", {}, T("sitio.auth.vuelta")),
    h("p", { class: "auth-nota" }, T("sitio.auth.permisos")),
    h("div", { class: "acciones" },
      DS.boton(T("sitio.auth.ir"), { href: url || "/conectar/github?para=conectado" }),
      DS.boton(T("sitio.auth.ahora_no"), { variante: "sec", onclick: () => d.close() })),
  ] });
  d.classList.add("dialogo-autorizar");
  d.addEventListener("close", () => d.remove());
  document.body.append(d);
  d.showModal();
  return d;
}

/** Ranura de sincronizar del encabezado. Con la GitHub App encendida (ui.sync trae `puede` o `url_autorizar`)
 *  siempre es el botón «Sincronizar»
 *  (con `puede` sincroniza; sin él lleva a autorizar la app una vez); apagada, la liga «jalar datos» de siempre. */
function accionSync(u) {
  const sy = u.sync || {};
  if (sy.puede || sy.url_autorizar) {
    const viva = !!(window.Franja && window.Franja.viva());
    const onclick = () => {
      if (sy.puede) {
        if (window.Franja) window.Franja.empezar("normal");
      } else dialogoAutorizar(sy.url_autorizar);
    };
    return h("button", { id: "sync-btn", class: "enlace-boton", type: "button", disabled: sy.puede && viva, onclick },
      T(sy.puede ? "sitio.sync.boton" : "sitio.sync.autorizar"));
  }
  if (!u.acciones_url) return null;
  return h("a", { id: "acciones-link", href: u.acciones_url, target: "_blank", rel: "noopener", title: T("sitio.enc.acciones_tip") },
    T("sitio.enc.jalar"));
}

/** Encabezado del sistema: logo y título, «Actualizado hace…» (con la liga a Garmin si existe), ayuda, tema y, en la web, el ☰. */
function pintarEncabezado() {
  const u = ui();
  const items = u.menu || [];
  if (u.titulo) document.title = u.titulo;
  const act = h("span", { id: "actualizado", "aria-live": "polite" });
  const jalar = accionSync(u);
  const enc = DS.encabezado({
    nombre: u.titulo || T("sitio.titulo_defecto"),
    tema: temaActual() === "light" ? "claro" : "oscuro",
    conAyuda: !!(datos && (datos.ayuda || []).length),
    conMenu: items.length > 0,
    menuAbierto,
    actualizado: [act, ...(jalar ? [" · ", jalar] : [])],
    onAyuda: () => { location.hash = "#ayuda"; },
    onTema: items.length ? undefined : cambiarTema,   // the theme row is the first line of the menu; without a menu, the old button
    onMenu: () => ponerMenu(!menuAbierto),
  });
  $("encabezado").replaceChildren(enc);
  if (!items.length) ponerMenu(false, false);
  actualizarEncabezado();
  if (window.Franja) window.Franja.reponer();   // si estaba sincronizando, la franja se vuelve a colgar del encabezado nuevo
  // Barra de «Modo coach» (la decide Python: ui.coach = {nombre, volver} solo cuando un coach ve a su atleta).
  const bc = $("barra-coach");
  bc.hidden = !u.coach;
  bc.replaceChildren(...(u.coach ? [DS.avisoCoach(u.coach)] : []));
  // Aviso de repo atrasado (lo decide Python: ui.repo_estado = {texto, ligas}).
  const re = $("repo-estado");
  const est = u.repo_estado;
  re.hidden = !est;
  const avisoRepo = () => {
    const ligas = (est.ligas || []).map((l) => h("a", { href: l.url, target: "_blank", rel: "noopener" }, `${l.texto} `));
    return DS.aviso({ clase: "warn", simbolo: "!", texto: [est.texto, " ", ...ligas] });
  };
  re.replaceChildren(...(est ? [avisoRepo()] : []));
  // Avisos de cambios del coach o de tu IA (data.avisos, solo en la web): ver y deshacer en el historial.
  const av = $("avisos-web");
  const lista = (datos && datos.avisos) || [];
  av.hidden = !lista.length;
  const csrf = $("app").dataset.csrf;
  const cerrar = (a) => async (caja) => {   // ✕ «Entendido»: solo InBody (lo decide Python con `cerrable`)
    const enviar = () => fetchRed(`/historial/${a.id}/visto`,
      { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: new URLSearchParams({ csrf }) });
    const res = await accion(null, enviar, { clave: `visto-${a.id}` });
    if (!res.ok) return;
    caja.style.height = `${caja.offsetHeight}px`;   // colapsa suave: alto → 0, luego se quita
    caja.classList.add("cerrando");
    requestAnimationFrame(() => { caja.style.height = "0px"; });
    setTimeout(() => { caja.remove(); av.hidden = !av.children.length; }, 300);
  };
  av.replaceChildren(...lista.map((a) => DS.bannerCambio({
    texto: a.texto,
    verHref: a.url,
    verTexto: T("sitio.ds.ver"),
    onCerrar: a.cerrable && csrf && !u.coach ? cerrar(a) : undefined,
  })));
}

function actualizarEncabezado() {
  const iso = datos && datos.datos_al;
  const hace = haceCuanto(iso);
  const act = $("actualizado");
  if (act) act.textContent = hace ? T("sitio.enc.actualizado", { h: hace }) : "";
}

/** Segmento de Entreno «Semana | Plan | Progreso | Cuerpo» (Plan solo con plan). Cambia el hash; mostrarVista hace el resto. */
function entrenoSegmento(activo) {
  const opciones = [
    { id: "hoy", texto: T("sitio.entreno.semana") },
    ...(planEntreno() ? [{ id: "plan", texto: T("sitio.tab.plan") }] : []),
    { id: "progreso", texto: T("sitio.tab.progreso") },
    { id: "cuerpo", texto: T("sitio.prog.cuerpo") },
  ];
  return DS.segmento({ etiqueta: T("sitio.entreno.aria"), activo, opciones, onCambio: (id) => { location.hash = RUTA_ENTRENO[id]; } });
}

/** Muestra u oculta el segmento de Entreno arriba de Hoy, Plan y Progreso y marca la opción de la vista.
 *  Solo se reconstruye si cambian sus opciones. */
function mostrarEntreno(v) {
  const caja = $("entreno-seg");
  if (!caja) return;
  const en = hayEntreno() && ENTRENO.includes(v);
  caja.hidden = !en;
  if (!en) return;
  const activo = v === "progreso" && subProgreso === "cuerpo" ? "cuerpo" : v;
  const llave = String(planEntreno());
  if (caja.dataset.plan !== llave || !caja.children.length) {
    caja.dataset.plan = llave;
    caja.replaceChildren(entrenoSegmento(activo));
  }
  caja.querySelectorAll("button").forEach((b) => {
    const on = b.dataset.id === activo;
    b.setAttribute("aria-selected", String(on));
    b.tabIndex = on ? 0 : -1;
  });
}

/** «Empezar» (salir a caminar o correr con GPS): solo dentro de la app nativa (`ui.app`), en todas las vistas.
 *  Con pestañas, círculo ▶ al centro de la barra; sin ellas, pastilla abajo a la derecha. Llama al puente `window.AhiApp`. */
function pintarFlotante(v) {
  const hay = !!(datos && ui().app && window.AhiApp && window.AhiApp.salir);
  let el = document.getElementById("flotante-app");
  if (!hay) { if (el) el.hidden = true; return; }
  if (!el) {
    el = DS.flotante(T("sitio.app.empezar"), { ico: "play", onclick: () => window.AhiApp.salir() });
    el.id = "flotante-app";
    document.body.append(el);
  }
  el.classList.toggle("en-barra", !!$("tabs").firstChild);
  el.hidden = false;
}

/** The scroll key of a MAIN tab screen (Viajes, and the Entreno segments Semana / Plan / Progreso / Cuerpo); null for sub-screens
 *  (a group, the full map, a chat, sleep, activities...), which always start at the top. */
function claveScroll(v, sub) {
  if (v === "viaje") return sub === "mio" ? null : "viaje";
  if (v === "progreso") return sub === "cuerpo" ? "cuerpo" : sub ? null : "progreso";
  return v === "hoy" || v === "plan" ? v : null;
}
if ("scrollRestoration" in history) history.scrollRestoration = "manual";   // the browser must not restore a position before we save it
const scrollGuardado = new Map();   // main tab key -> where you left it (in memory only)
let claveScrollActual = null;

/** Leaving a main tab remembers where it was; arriving at one gives that position back (null = the top). Sub-screens: the top. */
function cambiarScroll(claveNueva) {
  if (claveScrollActual) scrollGuardado.set(claveScrollActual, window.scrollY || 0);
  claveScrollActual = claveNueva;
  return claveNueva ? scrollGuardado.get(claveNueva) || 0 : 0;
}

/** A short fade-in of the screen you arrive at (opacity only over --dur-normal: nothing waits and input is never blocked).
 *  Not for the first paint, nor for a repaint of the same screen. The CSS rule is off under prefers-reduced-motion. */
function fundirVista(id) {
  const el = $(`vista-${id}`);
  if (!el) return;
  el.classList.remove("vista-entra");
  void el.offsetWidth;   // restarts the animation when you come back fast
  el.classList.add("vista-entra");
  el.addEventListener("animationend", () => el.classList.remove("vista-entra"), { once: true });
}

function mostrarVista() {
  let ruta = location.hash.slice(1).split("?")[0];   // "#hoy?sem=+1" solo se lee al arrancar
  const conViaje = conViajes();
  if (conViaje) {   // Viajes: solo lo que no tiene dónde caer
    const nueva = rutaViajes(ALIAS_RUTA[ruta] || ruta);
    if (nueva !== ruta) { history.replaceState(null, "", `#${nueva}`); ruta = nueva; }
  }
  // #grupo y #grupo/<id> (viejos) valen como #juntos
  const [nombre0, sub, sub2] = (ALIAS_RUTA[ruta] || ruta.replace(/^grupo(?=\/|$)/, "juntos")).split("/");
  const nombre = nombre0 === "juntos" ? "grupo" : nombre0;
  if (/^grupo(\/|$)/.test(ruta)) history.replaceState(null, "", `#${ruta.replace(/^grupo/, "juntos")}`);
  const inicio = conViaje ? "viaje" : "hoy";
  const v = nombre === "grupo" && !(conViaje && nGrupos() > 0) ? inicio
    : nombre === "viaje" && !conViaje ? "hoy"
      : nombre === "monito" && !hayViaje() ? inicio   // Mi monito no existe en el sitio del coach
        : VISTAS.includes(nombre) ? nombre : inicio;
  subProgreso = v === "viaje" && sub === "mio" ? "viaje" : v === "progreso" && sub === "cuerpo" ? "cuerpo" : "corridas";
  // el «volver» del perfil; sin historial, a Juntos
  if (v === "grupo" && sub === "persona" && !/^#(juntos\/persona\/|actividades)/.test(rutaPrevia)) {
    personaVolver = /^#(juntos(\/\d+)?|viaje\/g\/\d+)$/.test(rutaPrevia) ? rutaPrevia : "#juntos";
  }
  // the «← Volver» of my activities
  if (v === "actividades" && !/^#actividades(\/|$)/.test(rutaPrevia)) {
    actividadesVolver = vistaActual ? rutaPrevia : "#hoy";   // opened directly: back goes to the week
  }
  // de donde vienes (cambiar de zona no cuenta)
  if (v === "monito" && !/^#monito(\/|$)/.test(rutaPrevia)) monitoVolver = rutaPrevia;
  // el «←» del chat completo
  if (v === "grupo" && sub2 === "chat" && !/^#juntos\/\d+\/chat$/.test(rutaPrevia)) {
    chatVolver = rutaPrevia === `#juntos/${sub}` || rutaPrevia === `#viaje/g/${sub}` ? rutaPrevia : "#viaje";
  }
  if (v !== "ayuda") rutaPrevia = `#${ruta.replace(/^grupo(?=\/|$)/, "juntos") || inicio}`;
  const vistaAntes = vistaActual;
  vistaActual = v;
  const scrollNuevo = cambiarScroll(claveScroll(v, sub));
  for (const id of VISTAS) $(`vista-${id}`).hidden = id !== v;
  if (vistaAntes && vistaAntes !== v) fundirVista(v);
  for (const a of document.querySelectorAll(".tabs a")) {
    if (a.dataset.tab === tabDe(v)) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  pintarPuntoViajes();
  pintarFlotante(v);
  if (ENTRENO.includes(v)) {
    ultimoEntreno = v === "progreso" && sub === "cuerpo" ? "#progreso/cuerpo" : `#${v}`;
    const e = document.querySelector('.tabs [data-tab="entreno"]');
    if (e) e.setAttribute("href", ultimoEntreno);
  }
  mostrarSubvista();
  mostrarEntreno(v);
  if (v !== "viaje") quitarSelector();
  if (v === "viaje" && datos) {
    if (sub === "mio") renderSencilloMio(sub2 === "pasaporte");
    else renderSencillo();
  }
  REDIBUJAR[v]();
  CELEBRA_HOY.revisar();
  // la página de ese grupo ya está montada: solo cambia de panel
  const mismoGrupo = v === "grupo" && /^\d+$/.test(sub || "") && grupoMontadoVivo(sub);
  if (v === "actividades" && datos && (vistaAntes !== v || misAct.datos !== datos)) abrirActividades();
  if (v === "sueno" && datos) renderSleepDetail(datos);
  if (v === "monito") {
    if (datos) cargarMonito(/^[a-z_]{3,20}$/.test(sub || "") ? sub : null);
  }
  if (v === "grupo") {
    if (nGrupos() > 0 && sub === "persona" && /^\d+$/.test(sub2 || "")) cargarPersona(sub2);
    else if (nGrupos() > 0 && /^\d+$/.test(sub || "") && sub2 === "viaje" && hayViaje()) cargarViajeGrupo(sub);
    else if (nGrupos() > 0 && /^\d+$/.test(sub || "") && sub2 === "corridas") cargarCorridasGrupo(sub);
    else if (nGrupos() > 0 && /^\d+$/.test(sub || "")) cargarGrupo(sub);
  }
  DS.animar.unaVez();
  // cambiar de pestaña dentro del mismo grupo no sube la página
  if (!(v === "grupo" && /^\d+$/.test(sub || "") && (!sub2 || sub2 === "chat") && mismoGrupo)) window.scrollTo(0, scrollNuevo);
  if (datos && /[?&]abrir\b/.test(location.hash)) {   // para capturas: ?abrir despliega sesiones y "Ver todos los tipos"
    document.querySelectorAll(`#vista-${v} details.fila-ses, #vista-${v} details.todos-tipos`).forEach((x) => { x.open = true; });
  }
  // para capturas: #cuerpo?hoja abre «Ver hoja completa»
  if (v === "progreso" && subProgreso === "cuerpo" && /[?&]hoja\b/.test(location.hash)) {
    const hoja = document.querySelector(".ib-hoja");
    if (hoja) hoja.open = true;
  }
  if (datos && abrirCarrera && v === "progreso" && subProgreso === "corridas") {   // venimos de la tarjeta de carrera de Hoy
    abrirCarrera = false;
    const det = document.querySelector("#prog-carreras details");
    if (det) { det.open = true; det.scrollIntoView({ block: "start" }); }
  }
}

function aviso(id, msg) {
  $(`vista-${id}`).replaceChildren(DS.estadoVacio({ icono: null, titulo: msg }));
}

/** Quita la pantalla de carga inicial: la clase que esconde el sitio y el logo de `#carga` (también lo usan los errores). */
function quitarCarga() {
  document.body.classList.remove("cargando-app");
  $("carga").replaceChildren();
}

async function iniciar() {
  // data.json se pide ya, en paralelo con los textos: el que dejó pronto.js (se toma una sola vez) o, sin él, uno propio.
  // El error se maneja más abajo (el .catch vacío evita unhandledrejection).
  const pedido = window.PEDIDO_DATOS || fetch("data.json", { cache: "no-cache" });
  window.PEDIDO_DATOS = null;
  pedido.catch(() => {});
  try {
    // El último idioma visto o el del navegador; con data.json se corrige si hace falta.
    // Sin ningún texto no se pinta la app (saldrían las claves).
    if (!(await cargarIdioma(idiomaInicial()))) {
      TEXTOS = TEXTOS_ERROR[idiomaInicial()];
      $("app").hidden = true;
      quitarCarga();
      $("carga").replaceChildren(DS.errorCarga({ onReintentar: () => location.reload() }));
      return;
    }
    // El logo ya viene escrito en index.html (no se recrea: no reinicia su animación); aquí solo va la frase.
    const frase = document.querySelector("#carga .frase");
    if (frase) frase.textContent = T("sitio.carga_frase");
    pintarTabs();
    pintarEncabezado();
    document.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && menuAbierto) ponerMenu(false); });
    document.addEventListener("pointerdown", (ev) => {
      if (menuAbierto && !ev.target.closest(`#menu-pop, ${selBotonMenu()}`)) ponerMenu(false, false);
    });
    leerSemanaInicial();
    window.addEventListener("hashchange", mostrarVista);
    let resizeT;
    window.addEventListener("resize", () => {
      clearTimeout(resizeT);
      resizeT = setTimeout(() => { for (const f of Object.values(REDIBUJAR)) f(); }, 150);
    });
    $("app").hidden = true;   // antes de pintar: nada cuenta como «a la vista» (ni gasta su animación) hasta que llegue data.json
    mostrarVista();
    try {
      const resp = await pedido;
      if (!resp.ok) throw new Error(`data.json: ${resp.status}`);
      datos = await resp.json();
      datosDesde = Date.now();
      // Idioma: el de data.json (lo manda la web); sin él, el del navegador.
      const idioma = idiomaDe(datos.idioma || navigator.language);
      avisarTemaApp(temaActual());
      if (datos.idioma) avisarIdiomaApp(idioma);   // the native app follows the account's language
      if (idioma !== IDIOMA) {
        await cargarIdioma(idioma);   // si falla, se queda en el idioma que sí cargó
        pintarTabs();
      }
    } catch (e) {
      quitarCarga();
      $("carga").replaceChildren(DS.errorCarga({ texto: T("sitio.err.texto"),
        detalle: e && e.message ? e.message : String(e), onReintentar: () => location.reload() }));
      return;
    }
    // Todo en un mismo turno síncrono: la app se muestra y se pinta sin que quede nada a medias en pantalla.
    quitarCarga();
    $("app").hidden = false;
    pintarEncabezado();
    setInterval(actualizarEncabezado, 60000);
    pintarTabs();
    repintarVistas();
    precargarGrupo();
    seguirZonaDelTelefono();
    sincronizarNotificaciones();   // R5: con las notificaciones encendidas, este navegador queda suscrito sin tocar nada
  } finally {
    document.body.classList.remove("cargando-app");   // cualquier excepción inesperada también deja ver la página
  }
}

/** La zona sigue al teléfono: si la del dispositivo difiere de `ui.zona` (la decide Python), la web la cambia y avisa una sola vez.
 *  Solo la propia persona (con `ui.zona`, sin coach, con csrf); una vez por carga. */
async function seguirZonaDelTelefono() {
  const app = $("app");
  const u = ui();
  let local = "";
  try { local = Intl.DateTimeFormat().resolvedOptions().timeZone || ""; } catch (e) { return; }
  if (!local || !u.zona || u.coach || !app.dataset.csrf || local === u.zona) return;
  try {
    const r = await fetch("/api/zona", { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ csrf: app.dataset.csrf, zona: local }) });
    if (r.status !== 200) return;
    const { texto } = await r.json();
    const caja = h("div", { class: "aviso-pasajero" }, DS.aviso({ clase: "ok", simbolo: "✓", texto }));
    document.body.append(caja);
    setTimeout(() => retirarSuave(caja), 5000);
    recargarDatos();   // el «hoy» pudo cambiar
  } catch (e) { /* sin red: se intenta en la próxima carga */ }
}

/** Al terminar una sincronización (franja:lista): vuelve a pedir data.json y repinta sin recargar la página.
 *  `soloViaje` (elegiste ruta en Tu viaje): toma solo `ui.viaje` y repinta Hoy, sin tocar Progreso. */
/** When `datos` was fetched: somebody else can walk (and make the group arrive) while this page stays open. */
const DATOS_VIEJOS_MS = 30000;
/** Coming back to the app, or moving between the trip tabs and Hoy, with data older than 30 s: fetch it again quietly. */
function refrescarSiViejo() {
  if (document.hidden || Date.now() - datosDesde < DATOS_VIEJOS_MS) return;
  datosDesde = Date.now();   // one request at a time
  actualizarPagina();
}
const pedirDatosNuevos = () => fetch("data.json", { cache: "no-cache" });
async function recargarDatos(soloViaje = false) {
  try {
    const resp = await pedirDatosNuevos();
    if (!resp.ok) return;
    if (soloViaje === true) {
      const nuevo = await resp.json();
      if (nuevo.ui && nuevo.ui.viaje) datos.ui.viaje = nuevo.ui.viaje;
      else delete datos.ui.viaje;
      datos.ui.novedades = (nuevo.ui && nuevo.ui.novedades) || [];
      datos.ui.pendiente = nuevo.ui ? nuevo.ui.pendiente : undefined;
      if (conViajes()) {   // Viajes: lo mismo, y si estás viendo Hoy también se repinta
        for (const k of ["sencillo", "viajes_grupo"]) {
          if (nuevo.ui && nuevo.ui[k]) datos.ui[k] = nuevo.ui[k];
          else delete datos.ui[k];
        }
        if (vistaActual === "viaje" || !hayEntreno()) return;
        renderHoy(datos);
        return;
      }
      renderHoy(datos);
      return;
    }
    datos = await resp.json();
    datosDesde = Date.now();
    pintarEncabezado();
    repintarVistas();
  } catch (e) { console.error("recargarDatos:", e); }
}
/** Refreshes what the page shows without a reload: data.json and the groups list (fetched in parallel), repainted through
 *  `repintarVistas` (scroll and open/closed state stay as that path keeps them). Resolves true as soon as they are painted; the cached
 *  groups are re-fetched afterwards in the background. Resolves false when data.json did not arrive; never throws. Calls made
 *  while one is running share it (one set of requests). `{ aviso: true }` (the apps' pull to refresh) also shows «Actualizado» /
 *  «Ya estás al día» (nothing changed: same data without `generado`) / «No se pudo actualizar» through `avisarAccion`;
 *  the first call's option wins. Used by the apps (docs/CONTRATO_APP.md). */
let refrescoEnCurso = null;
let refrescoCambio = false;
/** data.json as text without `generado` (the minute it was built, which changes on every request):
 *  equal text = nothing changed. */
const huellaDatos = (d) => JSON.stringify({ ...(d || {}), generado: null });
function actualizarPagina(opciones) {
  if (refrescoEnCurso) return refrescoEnCurso;
  const conAviso = !!(opciones && opciones.aviso === true);
  refrescoEnCurso = refrescarTodo()
    .catch((e) => { console.warn("actualizarPagina:", e); return false; })
    .then((ok) => {
      if (conAviso) avisarAccion(T(!ok ? "sitio.refresco_mal" : refrescoCambio ? "sitio.refresco_ok" : "sitio.refresco_igual"), !ok);
      return ok;
    })
    .finally(() => { refrescoEnCurso = null; });
  return refrescoEnCurso;
}
async function refrescarTodo() {
  const pedidoLista = nGrupos() > 0 ? grupoGet("/api/grupos").catch(() => null) : null;
  const resp = await pedirDatosNuevos();
  if (!resp.ok) return false;
  const nuevos = await resp.json();
  const hayGrupos = Number((nuevos.ui || {}).grupos || 0) > 0 || nGrupos() > 0;
  const lista = hayGrupos ? await (pedidoLista || grupoGet("/api/grupos").catch(() => null)) : null;
  const listaAntes = JSON.stringify(grupoCache.lista);
  if (lista) grupoCache.lista = lista;
  refrescoCambio = huellaDatos(datos) !== huellaDatos(nuevos) || (!!lista && JSON.stringify(lista) !== listaAntes);
  datos = nuevos;
  datosDesde = Date.now();
  pintarEncabezado();
  repintarVistas();
  repintarChats();
  refrescarGruposAtras();
  return true;
}
function repintarChats() {
  document.querySelectorAll("#vista-grupo .chat-chico").forEach((el) => { if (el.llenar) el.llenar(); });
  chatPonerGlobitos();
}
/** Background half of the refresh: each cached group is fetched again (in parallel) and the chats repainted when they are back. */
function refrescarGruposAtras() {
  const ids = Object.keys(grupoCache.grupos);
  if (!ids.length) return;
  Promise.all(ids.map((id) => grupoBajar(id).catch(() => null))).then(repintarChats).catch(() => {});
}
// Otras páginas de la web (p. ej. la vista previa de «Quiero un plan») cargan estos scripts solo para pintar piezas (tarjetaPlan):
// sin #app no arranca nada.
const ES_SITIO = !!$("app");
if (ES_SITIO) {
window.addEventListener("viaje:cambio", (e) => {
  const recarga = recargarDatos(true);
  if (e.detail && e.detail.llegada) recarga.then(() => CELEBRA_HOY.pintarViajes());   // the chosen route was finished on the spot
});
window.addEventListener("franja:lista", () => recargarDatos());
/** Hook for the Android app (`evaluateJavascript`): a native sync (Health Connect) changed data on the server while this page is open;
 *  re-fetch data.json quietly, like after `franja:lista` (no bar, no reload). Plain Chrome never calls it. */
window.AhiDatos = { refrescar: () => recargarDatos() };
document.addEventListener("click", (ev) => {   // light tap on the bottom tabs (apps only)
  if (ev.target && ev.target.closest && ev.target.closest(".tabs a")) vibrarApp("toque");
});
/** Pull-to-refresh for the apps: `AhiDatos.actualizar({ aviso: true })` -> Promise<boolean> (see `actualizarPagina`). */
window.AhiDatos.actualizar = (opciones) => actualizarPagina(opciones);
window.addEventListener("franja:mes", () => {   // llegó otro mes del historial: «Llevamos N de 12 meses» de Hoy se pone al día
  const barras = (((datos || {}).ui || {}).primer_inicio || {}).barras;
  if (barras && barras.vista === "historial") recargarDatos();
});
// lo que esperaba a que se viera
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) DS.animar.unaVez();
  CELEBRA_HOY.revisar();
  refrescarSiViejo();
});
window.addEventListener("hashchange", refrescarSiViejo);
// desinstalaron la app: el encabezado vuelve a ofrecer autorizar
window.addEventListener("franja:sin_app", (ev) => { ev.preventDefault(); recargarDatos(); });
window.addEventListener("franja:estado", (ev) => {
  const b = $("sync-btn");
  if (b && b.tagName === "BUTTON") b.disabled = !!(ev.detail && ev.detail.viva);
});
}

/** Pinta todas las vistas con `datos` (al arrancar y cuando cambia algo local, como dar un aviso por «Entendido»). */
function repintarVistas() {
  // sin Entreno no hay Hoy, Plan ni Progreso (y el mapa personal vive en #viaje/mio, sin su caja de Progreso)
  const vistas = !hayEntreno() ? { ayuda: renderAyuda }
    : { hoy: renderHoy, plan: renderPlan, progreso: renderProgreso, ayuda: renderAyuda };
  const y = window.scrollY;
  sencilloInvalidar();   // a data repaint paints Viajes again
  for (const [id, fn] of Object.entries(vistas)) {
    try { fn(datos); } catch (e) { console.error(`Vista ${id}:`, e); aviso(id, T("sitio.err.vista")); }
  }
  mostrarVista();
  if (y) window.scrollTo(0, y);   // repintar no es navegar: «Saltar» o «Entendido» abajo en Hoy no brincan al inicio
}

if (ES_SITIO) iniciar();
