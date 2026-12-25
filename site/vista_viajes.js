// Viajes: una sola pantalla (#viaje) con los viajes de la persona y lo que hicieron sus amigos; #viaje/mio es su mapa personal.
// Python decide qué viajes salen y en qué orden (ui.sencillo); aquí solo se pinta, con lo que ya existe (tarjetaCamino, monitos, feed).

/** ¿La persona ve Viajes? Todas en su propia página (la web pone `ui.entreno` y, antes de data.json, <main data-grupos>); el coach viendo a su
 *  atleta y el build local de Pedro no tienen Viajes: solo Entreno (Semana, Plan, Progreso, Cuerpo). docs/historial/PLAN_VIAJES.md V1. */
const conViajes = () => (datos && datos.ui ? !datos.ui.coach && "entreno" in datos.ui : !!$("app") && $("app").dataset.grupos != null);
/** ¿Tiene Entreno (Hoy, Plan, Progreso)? Sin Viajes, siempre; con Viajes lo decide Python (ui.entreno; antes de data.json, <main data-entreno>). */
const hayEntreno = () => !conViajes() || (datos && datos.ui ? !!datos.ui.entreno : !!$("app") && $("app").dataset.entreno === "1");
/** ¿Tiene plan para mostrar la parte Plan de Entreno? Antes de data.json y sin Viajes se supone que sí. */
const planEntreno = () => !conViajes() || !(datos && datos.ui) || !!datos.ui.entreno_plan;

/** A dónde manda una ruta (con Viajes): Juntos (la lista) y Progreso › Tu viaje son de Viajes; sin Entreno, Hoy, Plan y Progreso también. */
function rutaViajes(ruta) {
  const [a, b, c] = ruta.replace(/^grupo(?=\/|$)/, "juntos").split("/");
  if (a === "juntos" && !b) return "viaje";
  if (a === "juntos" && /^\d+$/.test(b) && !c) return `viaje/g/${b}`;   // la página del grupo ya no existe: todo está en su tarjeta (ligas viejas y avisos caen ahí)
  if (a === "progreso" && b === "viaje") return "viaje/mio";
  if ((a === "hoy" || a === "plan" || a === "progreso" || a === "sueno") && !hayEntreno()) return "viaje";
  if (a === "plan" && !planEntreno()) return "hoy";
  return ruta;
}

let sencilloTurno = 0;   // descarta lo que llega tarde si la persona cambió de pantalla

/** Un nombre de grupo: el que ya mandó Python en ui.viajes_grupo o el de la lista de grupos (escrito por la gente: va como texto). */
function sencilloNombre(id) {
  const v = (ui().viajes_grupo || []).find((y) => y.grupo_id === id);
  const g = grupoCache.grupos[id], l = (grupoCache.lista || []).find((x) => x.id === id);
  return (v && v.grupo) || (g && g.grupo.nombre) || (l && l.nombre) || "";
}

/** «Unirme con una liga»: se pega la liga que mandaron y se abre su página de unirse (la que ya existe en la web). */
function sencilloUnirme() {
  const caja = h("input", { type: "text", inputmode: "url", autocomplete: "off", "aria-label": T("sitio.sencillo.liga_et") });
  const error = h("p", { class: "sn-error", role: "alert" });
  const ir = () => {
    const m = String(caja.value).match(/\/grupos\/unirse\/([\w-]+)/);
    if (!m) { error.textContent = T("sitio.sencillo.liga_mal"); return; }
    location.href = `/grupos/unirse/${m[1]}`;
  };
  const d = grupoDialogo(T("sitio.sencillo.unirme"), [h("p", {}, T("sitio.sencillo.liga_x")),
    h("label", { class: "campo" }, h("span", { class: "campo-t" }, T("sitio.sencillo.liga_et")), caja), error,
    h("div", { class: "botones" }, DS.boton(T("sitio.sencillo.liga_ir"), { onclick: ir }), DS.boton(T("sitio.ds.cerrar"), { variante: "sec", onclick: () => d.close() }))]);
  caja.focus();
}

/** No group yet (`ui.sin_grupo`, decided by Python): one compact card with the two ways in. Same content every time, so the height never changes. */
function tarjetaSinGrupo() {
  const crear = ((ui().vacios || {}).grupos || {}).crear || "/grupos/nuevo";
  const salida = (ui().salida_grupo || {}).texto;   // «Saliste de Familia» / «Ya no estás en Familia» (Python wrote it)
  return DS.tarjeta({ clase: "ancha sn-sin-grupo" }, salida ? h("p", { class: "nota" }, salida) : null,
    h("h3", {}, T("sitio.sencillo.sg_t")), h("p", {}, T("sitio.sencillo.sg_x")),
    h("div", { class: "botones" }, DS.boton(T("sitio.sencillo.sg_crear"), { variante: "sec", href: crear }),
      DS.boton(T("sitio.sencillo.sg_unirme"), { variante: "sec", onclick: sencilloUnirme })));
}

/** «+ Nuevo viaje»: one dialog with what applies (`ui.sencillo.nuevo`, Python decides; old data falls back to the same rule):
 *  start my own trip (only when none is in progress), create a group, join with an invitation. */
function sencilloNuevoViaje(s) {
  const crear = ((ui().vacios || {}).grupos || {}).crear || "/grupos/nuevo";
  const quiere = s.nuevo || [...(s.puede_empezar ? ["empezar"] : []), "crear", "unirme"];
  const unirme = () => {
    d.close();
    sencilloUnirme();
  };
  const opciones = {
    empezar: () => DS.boton(T("sitio.sencillo.empezar"), { href: "#viaje/mio", class: "boton sec ancha", onclick: () => d.close() }),
    crear: () => DS.boton(T("sitio.sencillo.crear_grupo"), { href: crear, class: "boton sec ancha" }),
    unirme: () => DS.boton(T("sitio.sencillo.unirme"), { class: "boton sec ancha", onclick: unirme }),
  };
  const botones = quiere.filter((k) => opciones[k]).map((k) => opciones[k]());
  const d = grupoDialogo(T("sitio.sencillo.nuevo"), [h("div", { class: "sn-nuevo-opciones" }, ...botones)]);
  return d;
}

const abiertoGrupo = {};   // {grupoId: true}: qué grupos de Viajes tienen abierto el panel de monitos (en memoria, como `expandidoChico`)

/** La tarjeta de un viaje de grupo, en dos partes {arriba, resto}. Lo que ya se sabe sale al instante;
 *  el nombre (si falta) y los monitos entran en su lugar reservado. */
function sencilloTarjetaGrupo(x, ranuras) {
  const id = x.grupo_id, hoy = (ui().viajes_grupo || []).find((y) => y.grupo_id === id && viajeEnCurso(y));
  const nombre = h("h2", { class: "sn-n" }, sencilloNombre(id));
  const monitos = h("div", { class: "sn-monitos ancha" });
  monitos.append(h("div", { class: "sn-monitos-esq" }, ...[0, 1, 2].map(() => DS.esqueleto({ forma: "circulo", ancho: "4.5em" }))));   // espera suave mientras llega el detalle del grupo
  const chico = sencilloChatChico(id);   // el chat vive en la tarjeta (V3)
  let cuerpo;
  const titular = x.titular || null;   // Python's headline; old cached data has none and keeps today's texts
  // Python: the admin, or anyone while the group has no active route (old cached data only has `admin`)
  const puede = x.puede_elegir !== undefined ? x.puede_elegir : x.admin;
  const siguiente = (href) => DS.boton(T("sitio.viaje.elegir_siguiente"), { href, class: "boton grande ancha" });
  // arrived: «choose the next trip» is the main action, only for who may choose (Python says `puede_elegir`)
  if (x.pausado) {   // paused: the tab stays (it must not read as being removed); the group page has «Reanudar»
    cuerpo = h("div", { class: "sn-sin-ruta ancha" }, h("p", {}, T("sitio.viaje.g_pausa")),
      DS.boton(T("sitio.viaje.g_pausa_ir"), { href: `#juntos/${id}`, class: "boton grande ancha" }));
  } else if (hoy && hoy.estado === "llego" && puede) {
    cuerpo = h("div", { class: "sn-sin-ruta ancha" }, tarjetaCamino({ ...hoy, corto: true, monitos: false, titular }),
      h("p", { class: "sn-quien" }, T("sitio.viaje.g_quien_elige")), siguiente(`#juntos/${id}/viaje`));
  } else if (hoy) cuerpo = tarjetaCamino({ ...hoy, corto: true, monitos: false, titular });
  else if (puede) cuerpo = h("div", { class: "sn-sin-ruta ancha" }, titular ? titularNodo(titular, "sn-titular") : null,
    h("p", {}, T("sitio.viaje.g_sin_ruta_admin")),
    // primary action on top when there is no route
    DS.boton(T("sitio.viaje.g_elegir"), { href: `#juntos/${id}/viaje`, class: "boton grande ancha" }));
  else cuerpo = h("div", { class: "sn-sin-ruta ancha" }, titular ? titularNodo(titular, "sn-titular") : null,
    h("div", { class: "card viaje-hoy ancha" }, DS.ico("globo"), h("span", { class: "vh-n vh-llego" }, T("sitio.viaje.g_sin_ruta_otros"))));
  // todo el grupo en su tarjeta (docs/historial/PLAN_VIAJES.md): nombre con caritas y chevron, panel de monitos cerrado y «Últimas corridas»; entran cuando llega el detalle del grupo
  const caras = h("span", { class: "sn-caras", "aria-hidden": "true" }, ...[0, 1, 2].map(() => DS.esqueleto({ forma: "circulo" })));
  const btn = h("button", { type: "button", class: "sn-pastilla sn-ver", "aria-expanded": "false", "aria-label": T("sitio.gr.ver_grupo") }, caras, DS.ico("flecha-abajo"));   // caritas y chevron: un solo botón
  const cab = h("div", { class: "sn-cab" }, nombre, btn);
  const panel = h("div", { class: "sn-panel" }, h("div", { class: "sn-panel-i" }, h("div", { class: "sn-caja" }, monitos,
    h("a", { class: "boton texto chico sn-integrantes", href: `#juntos/${id}` }, T("sitio.gr.ver_integrantes")))));
  const poner = (on) => {   // el estado se guarda por grupo en memoria: un repintado lo deja igual
    if (on) abiertoGrupo[id] = true; else delete abiertoGrupo[id];
    btn.setAttribute("aria-expanded", String(on));
    btn.setAttribute("aria-label", T(on ? "sitio.gr.ocultar_grupo" : "sitio.gr.ver_grupo"));
    cab.classList.toggle("sn-abierto", on);
    panel.classList.toggle("sn-abierto", on);
    if (on && monitos.firstChild && monitos.firstChild.abrir) monitos.firstChild.abrir();   // los monitos cargan y llegan corriendo solo al abrir
  };
  btn.addEventListener("click", () => poner(!abiertoGrupo[id]));
  cab.classList.toggle("sn-abierto", !!abiertoGrupo[id]); panel.classList.toggle("sn-abierto", !!abiertoGrupo[id]);
  btn.setAttribute("aria-expanded", String(!!abiertoGrupo[id])); if (abiertoGrupo[id]) btn.setAttribute("aria-label", T("sitio.gr.ocultar_grupo"));
  const corr = h("div", { class: "sn-corridas" }, esqueletoCorridas());   // skeleton until the group detail arrives
  const dCorr = h("div", { class: "sn-corr-b" }, h("h3", { class: "sn-corr-t" }, T("sitio.gr.corr_t")), corr);   // siempre abierta (Pedro: es lo que sí interesa)
  const pie = x.admin ? h("div", { class: "ancha grupo-pie" }) : null;   // reservado desde el principio: solo quien administra lo ve
  const llenarCaras = () => {   // de la lista de grupos (`caras`) cuando ya llegó; el hueco ya está reservado
    const x = (grupoCache.lista || []).find((y) => y.id === id), c = (x && x.caras) || {};
    DS.sustituye(caras, ...DS.carasGrupo({ caras: c.caras, mas: c.mas, textoMas: (n) => T("sitio.selector.mas", { n }) }));
  };
  ranuras.push({ id, nombre, monitos, hoy: !!hoy, chico, llenarCaras, abierto: () => !!abiertoGrupo[id], nav: { corr, dCorr, pie } });
  // the progress goes first on the screen (`arriba`), then the chat entry (it must be on the first screen), then the group name and its
  // panel of members; the runs and the footer follow (`resto`)
  const seccion = (...hijos) => h("section", { class: "sn-viaje ancha" }, ...hijos);
  // the headline (inside the card, or above the «choose route» button) comes first
  return { arriba: seccion(cuerpo, chico, cab, panel), resto: seccion(dCorr, pie) };
}

/** Un mensaje del chat chiquito (lo que trae `chat.ultimos` de /api/grupos): aviso automático como tarjetita; de persona, burbuja de una línea con «Nombre: texto». */
function sencilloMensajeChico(m, S) {
  if (m.tipo === "auto") return DS.chatAuto({ texto: m.texto, detalle: m.detalle });
  const nombre = m.autor ? m.autor.nombre : "";
  const altFoto = m.yo ? T("sitio.chat.foto_mia") : T("sitio.chat.foto_de", { nombre });
  return DS.burbujaChat({ yo: m.yo, borrado: m.borrado, textoBorrado: T("sitio.chat.borrado"), nombre, foto: m.autor && m.autor.foto,
    iniciales: chatIniciales(nombre), color: m.autor ? m.autor.id : 0, autor: m.autor ? m.autor.id : "", texto: m.texto, menciones: m.menciones || null,
    imagen: m.foto || null, altImagen: altFoto, reacciones: m.reacciones || [],
    // the same touches as the full chat: long press or «⋯» opens the menu, a chip adds or removes that reaction
    etiquetaChip: (r) => T("sitio.chat.reaccion_aria", { emoji: r.emoji, n: r.n }), etiquetaMenu: m.yo ? T("sitio.chat.opciones_mio") : T("sitio.chat.opciones", { nombre }),
    onChip: S && !m.yo ? (emoji) => chatReaccionar(S, m, emoji) : null, onMenu: S ? () => chatMenu(S, m) : null });
}

/** El chat chiquito de la tarjeta de un grupo (DS.chatChico). Se pinta vacío con su altura ya reservada y `sencilloLlenar` le pone los mensajes
 *  cuando llega /api/grupos. Enviar usa el mismo POST del chat; el servidor ya marca lo previo como leído al contestar (ver no marca leído). */
const borradoresChico = {};   // {grupoId: texto}: lo que se está escribiendo en cada chat chiquito, para que un repintado no lo pierda
let focoChico = null;         // el grupo cuya caja tenía el foco
const expandidoChico = {};    // {grupoId: true}: qué chats chiquitos están expandidos (en memoria, para que un repintado los deje igual)
const MAX_CHICO = 20;
const pendientesChico = {};   // {grupoId: [message in flight]}: kept across repaints, so a failed message and its text are never lost
const vistosChico = {};       // {grupoId: Set of message keys already painted}: only the ones not in it rise when they enter
const firmesChico = {};       // {grupoId: Set of ids just confirmed}: they fade from the dimmed look once
const previosChico = {};      // {grupoId: {msgs, hay}}: the older pages loaded with «Ver anteriores» (`hay`: null until the first ask)
/** The messages of a small chat, oldest first, no repeats: the older pages already loaded plus the last ones /api/grupos brought. */
function chicoMensajes(ultimos, previos) {
  if (!previos || !previos.msgs.length) return ultimos || [];
  const vistos = new Set();
  const todos = [...((previos && previos.msgs) || []), ...(ultimos || [])];
  return todos.filter((m) => !vistos.has(m.id) && vistos.add(m.id)).sort((a, b) => a.id - b.id);
}
/** Is there an older page to ask for? Unknown until the first ask: the last ones came full. */
function chicoHayAnteriores(ultimos, previos) {
  if (previos && previos.hay !== null && previos.hay !== undefined) return previos.hay;
  return (ultimos || []).length >= MAX_CHICO;
}
/** The same endpoint the full chat reads, `antes` = the oldest id painted (`previa`: this is not presence). */
const chicoUrlAnteriores = (id, mensajes) => `/api/grupos/${id}/chat?antes=${Math.min(...mensajes.map((m) => m.id))}&previa=1`;
/** The one-line summary of the last message of a small chat: «Name: text» (an automatic notice is just its text).
 *  Empty when there is none. */
function sencilloResumenChico(mensajes) {
  const ultimo = (mensajes || []).slice(-1)[0];
  if (!ultimo) return "";
  const texto = ultimo.borrado ? T("sitio.chat.borrado") : ultimo.texto || (ultimo.foto ? T("sitio.chat.foto_resumen") : "");
  if (!texto || ultimo.tipo === "auto") return texto;
  const quien = ultimo.yo ? T("sitio.gr.f.yo") : (ultimo.autor && ultimo.autor.nombre) || "";
  return quien ? `${quien}: ${texto}` : texto;
}
function sencilloChatChico(id) {
  const alAbrir = () => { location.hash = `#juntos/${id}/chat`; };
  const entrada = () => (grupoCache.lista || []).find((x) => x.id === id);
  const ultimos = () => (entrada() && entrada().chat && entrada().chat.ultimos) || [];   // /api/grupos ya trae los últimos 20: expandir no pide nada
  const lista = () => chicoMensajes(ultimos(), previosChico[id]);
  const S = { id, get emojis() { return (entrada() && entrada().chat && entrada().chat.emojis) || []; }, get msgs() { return lista(); },
    // the full chat's reaction code works on this adapter
    get caja() { return chico.caja; }, vivo: () => chico.isConnected, repintar: () => repintarVivo(),
    pend: (pendientesChico[id] ||= []), firmes: (firmesChico[id] ||= new Set()), get vistos() { return vistosChico[id]; },
    alConfirmar: (m) => confirmarChico(m) };
  let animar = false;
  const pinta = (m) => {
    const nodo = sencilloMensajeChico(m, S);
    if (S.vistos && !S.vistos.has(m.id) && animar) nodo.classList.add("cb-entra");
    if (S.vistos) S.vistos.add(m.id);
    if (S.firmes.delete(m.id)) nodo.classList.add("cb-firme");
    return nodo;
  };
  const pintaEnCamino = (p) => {
    const nodo = chatPendienteNodo(S, p, true);
    if (S.vistos && !S.vistos.has(p.tmp) && animar) nodo.classList.add("cb-entra");
    if (S.vistos) S.vistos.add(p.tmp);
    return nodo;
  };
  const todosNodos = (mensajes) => {
    const cargado = !!(entrada() && entrada().chat);
    animar = cargado && !!vistosChico[id];   // the first paint with data does not animate anything
    if (cargado && !vistosChico[id]) vistosChico[id] = new Set();
    return [...mensajes.map(pinta), ...S.pend.map(pintaEnCamino)];
  };
  const repintarChico = () => {
    chico.poner(todosNodos(lista()));
    chico.resumir(sencilloResumenChico(lista()));
  };
  // the page may have been repainted while a message was in flight: the live copy of this chat is painted instead
  const repintarVivo = () => {
    if (chico.isConnected) repintarChico();
    else document.querySelectorAll(`.chat-chico[data-grupo="${id}"]`).forEach((el) => { if (el.llenar) el.llenar(); });
  };
  const confirmarChico = (m) => {
    delete borradoresChico[id];
    const x = entrada();
    const yaEsta = x && x.chat && x.chat.ultimos.some((y) => y.id === m.id);
    if (x && !yaEsta) { x.chat = { ultimos: [...((x.chat && x.chat.ultimos) || []), m].slice(-MAX_CHICO), sin_leer: 0 }; x.sin_leer = 0; }
    if (!S.vivo()) { repintarVivo(); return; }
    chico.poner(todosNodos(x ? lista() : [m]), chatChicoNuevos(0));
    chico.resumir(sencilloResumenChico(x ? lista() : [m]));
    chatPonerGlobitos();
    selectorActualizar();
  };
  const chico = DS.chatChico({ mensajes: null, vacio: T("sitio.chico.vacio"), titulo: T("sitio.chico.titulo"), abrir: T("sitio.chico.abrir"), etiqueta: T("sitio.chico.mensajes"), alAbrir,
    verMas: T("sitio.chico.ver_mas"), verMenos: T("sitio.chico.ver_menos"), expandido: !!expandidoChico[id], compacto: true,
    anteriores: T("sitio.chat.anteriores"), hayAnteriores: () => chicoHayAnteriores(ultimos(), previosChico[id]),
    alAnteriores: async () => {
      try {
        const pagina = await grupoGet(chicoUrlAnteriores(id, lista()));
        const previos = (previosChico[id] ||= { msgs: [], hay: null });
        previos.msgs = chicoMensajes(pagina.mensajes || [], previos);
        previos.hay = !!pagina.anteriores && (pagina.mensajes || []).length > 0;
        chico.verTodos = true;
        chico.poner(todosNodos(lista()), undefined, true);
      } catch (e) { chico.caja.error(T("sitio.chat.err_accion")); }
    },
    alExpandir: (si) => { if (si) expandidoChico[id] = true; else delete expandidoChico[id]; if (si) chico.poner(todosNodos(lista())); },
    caja: { max: 500, etiqueta: T("sitio.chat.escribir"), placeholder: T("sitio.chat.placeholder"), enviarTxt: T("sitio.chat.enviar"),
      optimista: true,
      foto: {
        adjuntar: T("sitio.chat.adjuntar"),
        quitar: T("sitio.chat.quitar_foto"),
        subiendo: T("sitio.chat.subiendo"),
        aviso: T("sitio.chat.foto_aviso"),
      },
      onEnviar: (texto, foto, vista) => {
        delete borradoresChico[id];
        const p = chatPendienteCrear(S, texto, foto, vista);
        repintarChico();
        return chatPendienteEnviar(S, p);
      } } });
  const campo = chico.caja.querySelector("textarea");
  if (campo) {
    if (borradoresChico[id]) { campo.value = borradoresChico[id]; campo.dispatchEvent(new Event("input")); }   // el input reajusta altura y botón
    campo.addEventListener("input", () => { if (campo.value) borradoresChico[id] = campo.value; else delete borradoresChico[id]; });
    campo.addEventListener("focusin", () => { focoChico = id; });
    campo.addEventListener("focusout", () => setTimeout(() => { if (chico.isConnected && focoChico === id) focoChico = null; }));   // al quitar el nodo en un repintado no cuenta
    if (focoChico === id) queueMicrotask(() => { if (chico.isConnected) chico.caja.foco(); });   // ya montado: devuelve el foco
  }
  chico.dataset.grupo = String(id);   // chatPonerGlobitos actualiza su «N nuevos»
  chico.llenar = () => {
    const x = entrada();
    if (x && x.chat) chatPendienteCoincide(S, lista());   // my message that the server already lists replaces the one in flight
    if (x && x.chat) chico.poner(todosNodos(lista()), chatChicoNuevos(x.sin_leer || 0)); else chico.poner(todosNodos([]));
    chico.resumir(sencilloResumenChico(lista()));
  };
  chico.resumir("", T("sitio.gr.cargando"));   // until /api/grupos answers: a neutral line of the same height, not «no messages»
  return chico;
}

/** Llena nombres y monitos con lo que bajó /api/grupos (la caché de Juntos). Si un grupo no llega, su lugar se queda como estaba. */
async function sencilloLlenar(ranuras, turno) {
  try {
    if (grupoCache.vuelo) await grupoCache.vuelo;
    if (!grupoCache.lista) await grupoBajar(null);
  } catch (e) { /* los nombres que falten se quedan vacíos */ }
  chatPonerGlobitos();
  selectorActualizar();
  for (const r of ranuras) {
    if (turno !== sencilloTurno) return;
    if (r.chico) r.chico.llenar();
    if (r.llenarCaras) r.llenarCaras();
    if (!r.nombre.textContent) r.nombre.textContent = sencilloNombre(r.id);
  }
  grupoGet("/api/grupos").then((l) => {   // la lista de la caché puede venir vieja: se refresca en silencio y el chat chiquito se vuelve a llenar
    if (turno !== sencilloTurno) return;
    grupoCache.lista = l;
    ranuras.forEach((r) => { if (r.chico) r.chico.llenar(); if (r.llenarCaras) r.llenarCaras(); });
    chatPonerGlobitos();
    selectorActualizar();
  }).catch(() => {});
  await Promise.all(ranuras.map(async (r) => {
    const pintar = () => {   // del detalle del grupo (caché o recién bajado): monitos, y con la barra nueva «Cómo va cada quien», corridas y ajustes
      const g = grupoCache.grupos[r.id];
      if (!g || turno !== sencilloTurno) return;
      sencilloPintarGrupo(r, g);
    };
    try {
      if (grupoCache.grupos[r.id]) pintar();
      await grupoBajar(r.id);
      pintar();
    } catch (e) { if (!grupoCache.grupos[r.id]) { r.monitos.hidden = true; r.nav.dCorr.hidden = true; } }
  }));
}

/** Paints the group detail into the slots of its card. The slots are hidden when there is nothing for them, never removed: a later fill
 *  (the card is kept when the screen is painted again) can show them. */
function sencilloPintarGrupo(r, g) {
  const nueva = JSON.stringify(g);
  if (nueva === r.huellaGrupo) return;   // kept on the slot: a silent refresh leaves the monitos alone if the group did not change
  r.huellaGrupo = nueva;
  const t = tarjetaMonitosGrupo(g, { todos: true });   // todos, con sus líneas, y cargan al abrir el panel
  r.monitos.hidden = !t;
  if (t) { DS.sustituye(r.monitos, t); if (r.abierto()) t.abrir(); }
  if (!r.nombre.textContent) r.nombre.textContent = g.grupo.nombre;
  sencilloLlenarGrupo(r, g);
}

/** Llena corridas y ajustes de la tarjeta de un grupo (docs/historial/PLAN_VIAJES.md «Todo el grupo en su tarjeta»). */
function sencilloLlenarGrupo(r, g) {
  const n = r.nav;
  const l = listaCorridasGrupo(g);
  n.dCorr.hidden = !l;
  if (l) n.corr.replaceChildren(...l);
  if (n.pie) n.pie.hidden = !g.admin_url;
  if (n.pie && g.admin_url) n.pie.replaceChildren(DS.boton(T("sitio.gr.ajustes_invitar"), { variante: "sec", href: g.admin_url }));
}

/** La línea de hoy de Viajes (`ui.hoy_linea`, la arma Python): «toca» lleva a Entreno › Semana. Una sola línea con «…», altura fija. */
function lineaHoyViajes() {
  const l = ui().hoy_linea;
  if (!l) return null;
  return l.estado === "toca" ? h("a", { class: "hoy-linea ancha", href: "#hoy" }, l.texto) : h("p", { class: "hoy-linea ancha" }, l.texto);
}

/** Someone with NO connected source (`ui.primer_inicio.con_fuente`, decided in Python) gets a small link to log by hand under the cards;
 *  everyone else has «Anotar a mano» in the menu. */
function sinFuenteLiga() {
  const pi = ui().primer_inicio || {};
  return pi.con_fuente === false && pi.registrar
    ? h("p", { class: "pi-registrar-liga ancha" }, h("a", { href: pi.registrar }, T("sitio.pi.registrar_liga"))) : null;
}

/** The row under the headline: today's line (if any). Logging by hand is no longer a button here:
 *  it lives in the menu («Anotar a mano»). */
function filaMasViajes() {
  const linea = lineaHoyViajes();
  if (!linea) return null;
  linea.classList.remove("ancha");
  return h("div", { class: "hoy-fila-mas ancha" }, linea);
}

/** Invitations to a group sent by search (GET /api/invitaciones; Python decides which are pending and valid): one card each on top of Viajes with
 *  [Unirme] [No, gracias]. The box stays hidden (no height) until there is something to show, so people without invitations see no change. */
function cajaInvitaciones() {
  const caja = h("div", { class: "sn-invs ancha", hidden: "" });
  if (deCoach()) return caja;
  const responder = async (inv, aceptar, fila, botones) => {
    botones.forEach((b) => { b.disabled = true; });
    let clave = "error";
    try {
      const r = await fetchRed(`/api/invitaciones/${inv.id}/${aceptar ? "aceptar" : "rechazar"}`, { method: "POST", credentials: "same-origin",
        body: new URLSearchParams({ csrf: $("app").dataset.csrf || "", json: "1" }) });
      const j = await r.json().catch(() => ({}));
      if (r.ok) { if (aceptar) { location.reload(); return; } fila.remove(); if (!caja.children.length) caja.hidden = true; return; }
      clave = { nombre: "nombre", lleno: "lleno", muchos: "muchos", no_disponible: "no_disponible" }[j.estado] || "error";
    } catch (e) { /* queda el error */ }
    fila.querySelector(".sn-inv-e").textContent = T(`sitio.inv.${clave}`);
    botones.forEach((b) => { b.disabled = false; });
  };
  const pedir = () => fetchRed("/api/invitaciones", { credentials: "same-origin" });
  caja.recargar = () => pedir().then((r) => (r.ok ? r.json() : null)).then((j) => {
    if (!j || !caja.isConnected) return;   // a failed request leaves what is there
    const lista = j.invitaciones || [];
    if (!lista.length) {
      if (!caja.children.length) return;
      caja.replaceChildren();
      caja.hidden = true;
      return;
    }
    caja.replaceChildren(...lista.map((inv) => {
      const si = DS.boton(T("sitio.inv.unirme"), { chico: true }), no = DS.boton(T("sitio.inv.no"), { variante: "texto", chico: true });
      const fila = DS.tarjeta({ clase: "ancha sn-inv" }, h("h3", {}, inv.grupo),
        h("p", {}, `${T("sitio.inv.de", { nombre: inv.de })} · ${Tn("sitio.inv.personas", inv.miembros)}`),
        h("p", { class: "sn-inv-e", role: "alert" }), h("div", { class: "botones" }, si, no));
      si.onclick = () => responder(inv, true, fila, [si, no]);
      no.onclick = () => responder(inv, false, fila, [si, no]);
      return fila;
    }));
    caja.hidden = false;
  }).catch(() => {});
  caja.recargar();
  return caja;
}

/** «Tu caminata más larga hasta hoy: 3 km» under the Viajes headline (`hoy.mas_larga`, Python decided it); nothing when there is none. */
const masLargaViajes = (d) => ((d.hoy && d.hoy.mas_larga) || []).map((m) => h("p", { class: "hoy-estado ancha" }, textoMasLarga(m)));

/** What goes under the headline of Viajes, in this order: invitations to a group, the row with today's line and «+ Registrar»,
 *  the key notice, the watch notice, the first steps on top, Tu semana and the race result (docs/historial/PLAN_VIAJES.md V2).
 *  The greeting is the headline itself. */
const arribaViajes = (d, inv, enTuViaje) => [lineaPendiente(), cajaInvitaciones(), filaMasViajes(), ...masLargaViajes(d),
  avisoKeyRechazada(), avisoReloj(), inv.arriba, tarjetaMientras(), tarjetaTuMes(d), tarjetaTuSemana(d, enTuViaje),
  tarjetaResultadoCarrera(d)];

/** El selector de grupos de Viajes (barra nueva): una tarjetita por elemento de `ui.sencillo`, en el orden de Python. Id = el del grupo o «tu». */
const SELECTOR_GUARDADO = "viajes.selector";
const selectorLeer = () => { try { return sessionStorage.getItem(SELECTOR_GUARDADO); } catch (e) { return null; } };
const selectorGuardar = (id) => { try { sessionStorage.setItem(SELECTOR_GUARDADO, id); } catch (e) { /* sin almacenamiento: solo no se recuerda */ } };
/** Cuál se ve: #viaje/g/<id> o #viaje/tu si existen; #viaje, la última elegida (si sigue ahí) o la primera; un id que no existe, la primera. */
function selectorElegido(ids) {
  const [, sub, id] = location.hash.slice(1).split("?")[0].split("/");
  const quiere = sub === "g" ? id : sub === "tu" ? "tu" : sub ? null : selectorLeer();
  return ids.includes(quiere) ? quiere : ids[0];
}
/** Lo de una tarjetita: nombre y renglón de Python (`linea`); las caritas y el puntito salen de la lista de grupos (`caras`, `sin_leer`) cuando ya llegó. */
function selectorItem(e) {
  if (e.id === "tu") return { id: "tu", titulo: T("sitio.selector.tu"), linea: e.x.linea || "", globo: true };
  const x = (grupoCache.lista || []).find((y) => y.id === e.x.grupo_id) || {}, c = x.caras || {};
  return { id: e.id, titulo: sencilloNombre(e.x.grupo_id) || T("sitio.selector.grupo"), linea: e.x.linea || "", caras: c.caras || [], mas: c.mas || 0, nuevo: x.sin_leer > 0 };
}
let selectorElementos = [];
/** Pone nombres, caritas y puntitos con lo que ya haya en la caché de grupos (las ranuras ya están: la altura no cambia). */
function selectorActualizar() {
  const caja = document.querySelector("#selector-grupos .selector-grupos");
  if (caja) caja.llenar(selectorElementos.map(selectorItem));
}
const quitarSelector = () => { const c = $("selector-grupos"); if (c) c.replaceChildren(); document.body.classList.remove("con-selector"); };
/** The page ends above the fixed bottom bars: `--barra-inferior` = the real height of the fixed container that holds both of them (the
 *  group strip + the tab bar + the safe area), so the last element (the chat's «Abrir chat», the footer) always clears them whatever the
 *  font size. Until it is measured, componentes.css keeps a fallback big enough for both. */
function medirBarraInferior() {
  const barras = $("barras-fijas");
  if (!barras) return;
  document.body.style.setProperty("--barra-inferior", `${Math.ceil(barras.getBoundingClientRect().height)}px`);
}
window.addEventListener("resize", medirBarraInferior);
// the bars change height by themselves (faces arrive later, fonts settle, the tab bar appears):
// measure again every time the container resizes
if (typeof ResizeObserver !== "undefined" && $("barras-fijas")) new ResizeObserver(medirBarraInferior).observe($("barras-fijas"));
medirBarraInferior();

/** Tu viaje en Viajes: tu monito en grande (con lo que llevas en la zona de tu viaje; tocarlo abre Mi monito) y tus km de la semana. Altura fija:
 *  la ranura mide lo mismo antes y después de que llegue el dibujo. Los números de la semana ya vienen en `semanas_hoy` (Python). */
function tuMonitoNodo(v) {
  const href = v.zona ? `#monito/${v.zona}` : "#monito";
  const ranura = h("a", { class: "tv-mono", href, "aria-label": T("sitio.tuviaje.monito_aria") },
    h("span", { class: "tv-mono-esq" }, DS.esqueleto({ forma: "circulo", ancho: "96px", alto: "96px" }), DS.esqueleto({ forma: "linea", ancho: "72px" })));
  cargarViajeHoy(!!v.mascota).then(() => {
    if (typeof CORREDOR === "undefined" || !ranura.isConnected) return;
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "-90 -90 180 102"); svg.setAttribute("aria-hidden", "true");
    // the horizon: sky, hills, ground and, small on the right, the drawing of the next place of the trip
    // (Python gives its id; none = neutral)
    CORREDOR.horizonte(svg, v.estado === "en_camino" && v.falta ? v.falta.dibujo : "");
    // Your pet (`v.mascota`, chosen in Mi monito) stands beside the figure, same spots as in Mi monito (the bike is on the right)
    const lugar = typeof MASCOTAS !== "undefined" && v.mascota && MASCOTAS.LISTA[v.mascota] ? ({ bici: { fig: -18, pet: 22 }, iguana: { fig: 16, pet: -14 } }[v.mascota] || { fig: 14, pet: -24 }) : null;
    const pet = lugar ? MASCOTAS.dibujar(svg, v.mascota, { x: lugar.pet, y: 0 }) : null;
    const fig = CORREDOR.figura(svg, { foto: v.foto || null, reloj: !!v.reloj, viste: v.viste });
    fig.coloca(lugar ? lugar.fig : 0, 0, 1, 1); fig.pose("quieto");
    if (pet) pet.paso(0, "quieto");
    DS.sustituye(ranura, svg);
    // A short celebration when it appears (monito and pet together); with reduced motion, the pet only stands still
    if (pet && !(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches)) {
      const ini = performance.now(), tic = (t) => {
        const ms = t - ini;
        if (!svg.isConnected || ms > 1800) { fig.pose("quieto"); pet.paso(t, "quieto"); return; }
        fig.pose(Math.floor(ms / 225) % 2 ? "festeja" : "gana", ms / 90); pet.paso(t, "festeja");
        requestAnimationFrame(tic);
      };
      requestAnimationFrame(tic);
    }
  }).catch(() => {});
  const s = ((datos && datos.semanas_hoy) || []).find((x) => x.estado === "actual"), st = (s && s.stats) || {};
  const km = st.km_todo != null ? st.km_todo : st.km;
  const cifras = st.cuenta || st.corridas
    ? [st.cuenta || Tn("sitio.corrida", st.corridas), km != null ? Tm("sitio.km_n", { n: fmt(U.dist(km)) }) : null].filter(Boolean).join(" · ")
    : textoSinActividad();
  // the week, the stamps and «Ver pasaporte ›» are one block with one spacing
  const semana = h("p", { class: "tv-semana" }, h("b", {}, T("sitio.tuviaje.semana")), " · ", cifras);
  return [ranura, h("div", { class: "tv-bloque" }, semana, tuPasaporteNodo())];
}

let tuPasCache = null;   // la respuesta de /api/viaje mientras no cambie tu viaje
let viajeCambios = 0;   // counts «viaje:cambio» events: part of what Viajes paints
window.addEventListener("viaje:cambio", () => { tuPasCache = null; ++viajeCambios; });
/** La tira del pasaporte: tus últimos sellos (el más reciente primero; los dorados salen como en el pasaporte) y «Ver pasaporte ›». Altura fija; llena al llegar. */
function tuPasaporteNodo() {
  const sellos = h("div", { class: "tv-sellos", "aria-live": "polite" }, ...[0, 1, 2, 3].map(() => DS.esqueleto({ forma: "bloque" })));
  const ver = h("a", { class: "tv-ver", href: "#viaje/mio/pasaporte" }, T("sitio.tuviaje.ver_pas"));
  const pas = h("div", { class: "tv-pas" }, sellos, ver);
  const vacio = () => {   // no stamps yet: the block shrinks to its two real lines (no empty slot for stamps)
    pas.classList.add("tv-pas-vacio");
    DS.sustituye(sellos, h("p", { class: "tv-vacio" }, T("sitio.tuviaje.pas_vacio")));
  };
  const pide = () => (tuPasCache ? Promise.resolve(tuPasCache) : fetch("/api/viaje", { credentials: "same-origin", headers: { Accept: "application/json" } })
    .then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); }).then((j) => { tuPasCache = j; return j; }));
  cargarViaje().then(pide).then((j) => {
    if (!sellos.isConnected) return;
    const pas = j.pasaporte, ganados = {};
    if (pas) pas.hojas.forEach((x) => x.sellos.forEach((q) => { if (q.hecho) ganados[q.id] = q; }));
    const mios = pas ? pas.orden.map((id) => ganados[id]).filter(Boolean).reverse().slice(0, 4) : [];
    if (!mios.length) { vacio(); return; }
    DS.sustituye(sellos, ...mios.map((q) => {
      const a = h("a", { class: "tv-sello", href: "#viaje/mio/pasaporte", "aria-label": frases([q.nombre, q.fecha]) });
      a.innerHTML = VIAJE.sello(q, VIAJE.giro(q.id));
      return a;
    }));
  }).catch(() => { if (sellos.isConnected) vacio(); });
  return pas;
}

const datosIds = new WeakMap();   // each `datos` object gets a number: a reload (new object) always repaints Viajes
let datosSiguiente = 0;
let sencilloRanuras = [];   // the slots of the cards painted now: a skipped repaint still refreshes them in silence
/** What Viajes paints, as a string: the same string means the cards on screen are still right. The group cache is not here:
 *  its fill runs on every visit and only touches what changed. */
function sencilloHuella(elegida) {
  if (datos && !datosIds.has(datos)) datosIds.set(datos, ++datosSiguiente);
  const app = $("app") || { dataset: {} };
  return JSON.stringify([datos ? datosIds.get(datos) : 0, ui(), elegida, document.documentElement.lang, app.dataset.nombre || "",
    hayEntreno(), viajeCambios]);
}
/** The next renderSencillo paints from scratch (a data repaint, or another screen took over #vista-viaje). */
function sencilloInvalidar() {
  const raiz = $("vista-viaje");
  if (raiz) delete raiz.dataset.huella;
}

/** One primary action per screen: the first filled button in the page is the primary one;
 *  any later one (the next first step, «Registrar caminata»...) is painted as a secondary button. */
function sencilloUnaPrimaria(raiz) {
  const primarias = [...raiz.querySelectorAll(".boton")].filter((b) => !b.classList.contains("sec") && !b.classList.contains("texto"));
  for (const boton of primarias.slice(1)) {
    boton.classList.remove("grande");
    boton.classList.add("sec");
  }
}

/** #viaje: Viajes (solo la tarjeta del grupo elegido). It only rebuilds when `sencilloHuella` changed: coming back to the same screen keeps
 *  its cards (no skeleton flash, the open/closed small chat and group panel stay) and just refreshes the group data in silence. */
function renderSencillo() {
  const raiz = $("vista-viaje");
  if (!raiz) return;
  const s = ui().sencillo || { viajes: [], puede_empezar: true }, ranuras = [];
  const hayTu = s.viajes.some((x) => x.tipo !== "grupo");
  const visibles = s.viajes.filter((x) => x.tipo === "grupo" || hayTu);
  const elementos = visibles.map((x) => ({ id: x.tipo === "grupo" ? String(x.grupo_id) : "tu", x }));
  const ids = elementos.map((e) => e.id), elegida = selectorElegido(ids);
  const huella = sencilloHuella(elegida);
  const igual = raiz.dataset.huella === huella && raiz.firstChild;
  const turno = igual ? sencilloTurno : ++sencilloTurno;
  const tuViaje = () => {
    // Tu viaje is always there: monito, the trip card (or «Start my trip» when none is in progress), the passport strip and, with no group, the join-or-create card
    const titular = (s.viajes.find((x) => x.tipo !== "grupo") || {}).titular || null;   // Python's headline; old cached data has none
    const t = tarjetaViajeHoy(titular);
    const empezar = DS.boton(T("sitio.sencillo.empezar"), { href: "#viaje/mio", class: "boton grande ancha" });
    const llegado = (ui().viaje || {}).estado === "llego";   // arrived: «choose the next trip» is the main action under the card
    const siguiente = DS.boton(T("sitio.viaje.elegir_siguiente"), { href: "#viaje/mio", class: "boton grande ancha" });
    const mapa = t && llegado ? h("div", { class: "sn-sin-ruta ancha" }, t, siguiente)
      : t || (titular ? h("div", { class: "sn-sin-ruta ancha" }, titularNodo(titular, "sn-titular"), empezar) : empezar);
    // the headline with the distance left (or «¿A dónde vamos?» and «Start my trip» with no route) goes first on the screen;
    // the big monito, the weekly block and the group card follow
    return { arriba: h("section", { class: "sn-viaje ancha" }, mapa),
      resto: h("section", { class: "sn-viaje ancha" }, ...tuMonitoNodo(ui().viaje || {}), ui().sin_grupo ? tarjetaSinGrupo() : null) };
  };
  const tu = !igual && hayTu ? tuViaje() : null;
  const elegidos = igual ? [] : elementos.filter((e) => e.id === elegida);
  const partes = elegidos.map((e) => (e.id === "tu" ? tu : sencilloTarjetaGrupo(e.x, ranuras)));
  const previa = document.querySelector("#selector-grupos .selector-grupos"), despl = previa ? previa.scrollLeft : 0;
  const caja = $("selector-grupos");
  selectorElementos = elementos;
  if (caja) {
    caja.replaceChildren(...(elementos.length ? [DS.selectorGrupos({ etiqueta: T("sitio.selector.etiqueta"), actual: elegida,
      textoMas: (n) => T("sitio.selector.mas", { n }),
      items: elementos.map(selectorItem),
      nuevo: { texto: T("sitio.sencillo.nuevo"), alElegir: () => sencilloNuevoViaje(s) },
      onCambio: (id) => {   // sin ensuciar el historial: «atrás» no recorre tarjetitas
        selectorGuardar(id); focoChico = null;
        history.replaceState(null, "", id === "tu" ? "#viaje/tu" : `#viaje/g/${id}`);
        renderSencillo();
        window.scrollTo(0, 0);
      } })] : []));
    const nueva = caja.firstChild;
    if (nueva) nueva.scrollLeft = despl;
    document.body.classList.toggle("con-selector", !!nueva);
    if (nueva) nueva.poner(elegida);   // la elegida a la vista
    if (nueva) {
      medirBarraInferior();
      nueva.addEventListener("pointerdown", () => { nueva.dataset.tocada = "1"; }, { once: true });
      setTimeout(() => {   // again once fonts and faces have settled; the active card back in view unless they already scrolled it
        medirBarraInferior();
        if (!nueva.dataset.tocada) nueva.poner(elegida);
      }, 400);
    }   // again once fonts and faces have settled
  }
  if (elegida) selectorGuardar(elegida);
  if (igual) {   // same inputs as what is on screen: keep it and only refresh the group data, the selector's dots and the invitations
    const cajaInv = raiz.querySelector(".sn-invs");
    if (cajaInv && cajaInv.recargar) cajaInv.recargar();
    sencilloLlenar(sencilloRanuras, turno);
    return;
  }
  const inv = invitaciones();
  const vacio = DS.tarjeta({ clase: "ancha" }, DS.estadoVacio({ arte: ARTE.personas({ libres: true }),
    titulo: T("sitio.sencillo.vacio_t"), texto: T("sitio.sencillo.vacio_x") }));
  raiz.replaceChildren(...[
    ...partes.map((p) => p.arriba),
    ...arribaViajes(datos, inv, elegida === "tu" || !hayTu),
    ...(partes.length ? partes.map((p) => p.resto) : [vacio]),
    sinFuenteLiga(),
    inv.abajo].filter(Boolean));
  sencilloUnaPrimaria(raiz);
  raiz.dataset.huella = huella;
  sencilloRanuras = ranuras;
  CELEBRA_HOY.pintarViajes(elegida);   // «¡Ganaste!» arriba de todo (una vez por teléfono y cosa)
  sencilloLlenar(ranuras, turno);   // los puntos y nombres del selector necesitan la lista de grupos aunque la elegida sea Tu viaje
  DS.animar.unaVez();
}

let mioNivel = "mapa";   // #viaje/mio/pasaporte abre el pasaporte en vez del mapa
/** #viaje/mio: el mapa personal (el mismo de Progreso › Tu viaje) con su «← Volver». */
function renderSencilloMio(pasaporte = false) {
  mioNivel = pasaporte ? "pasaporte" : "mapa";
  CELEBRA_HOY.quitarViajes();
  sencilloInvalidar();
  sencilloRanuras = [];
  const raiz = $("vista-viaje");
  quitarSelector();
  ++sencilloTurno;
  subProgreso = "viaje";
  raiz.replaceChildren(h("div", { class: "ancha" }, DS.boton(`← ${T("sitio.viajes.volver")}`, { variante: "texto", chico: true, onclick: () => { location.hash = "#viaje"; } })),
    h("div", { class: "sub", id: "prog-viaje" }));
  abrirViaje();
}
