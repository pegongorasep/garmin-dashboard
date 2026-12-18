// Modo sencillo: una sola pantalla (#viaje) con los viajes de la persona y lo que hicieron sus amigos; #viaje/mio es su mapa personal.
// Python decide qué viajes salen y en qué orden (ui.sencillo); aquí solo se pinta, con lo que ya existe (tarjetaCamino, monitos, feed).

/** ¿Está la cuenta en modo sencillo? Antes de tener data.json lo dice <main data-modo> (así no parpadea la barra de pestañas). */
const sencillo = () => (datos && datos.ui ? datos.ui.modo === "sencillo" : !!$("app") && $("app").dataset.modo === "sencillo");

/** Barra nueva «Viajes | Entreno» (interruptor de Python: ui.nav, y antes de data.json <main data-nav>; docs/PLAN_VIAJES.md V1). */
const navViajes = () => (datos && datos.ui ? datos.ui.nav === "viajes" : !!$("app") && $("app").dataset.nav === "viajes");
/** ¿Tiene Entreno (Hoy, Plan, Progreso)? Lo decide Python (ui.entreno; antes de data.json, <main data-entreno>). */
const hayEntreno = () => (datos && datos.ui ? !!datos.ui.entreno : !!$("app") && $("app").dataset.entreno === "1");
/** ¿Tiene plan para mostrar la parte Plan de Entreno? Antes de data.json se supone que sí. */
const planEntreno = () => (datos && datos.ui ? !!datos.ui.entreno_plan : true);
/** ¿Se pinta la pantalla #viaje (sencillo o la barra nueva)? */
const enViajes = () => sencillo() || navViajes();

/** A dónde manda una ruta con la barra nueva: Juntos (la lista) y Progreso › Tu viaje son de Viajes; sin Entreno, Hoy, Plan y Progreso también. */
function rutaViajes(ruta) {
  const [a, b, c] = ruta.replace(/^grupo(?=\/|$)/, "juntos").split("/");
  if (a === "juntos" && !b) return "viaje";
  if (a === "juntos" && /^\d+$/.test(b) && !c) return `viaje/g/${b}`;   // la página del grupo ya no existe: todo está en su tarjeta (ligas viejas y avisos caen ahí)
  if (a === "progreso" && b === "viaje") return "viaje/mio";
  if ((a === "hoy" || a === "plan" || a === "progreso") && !hayEntreno()) return "viaje";
  if (a === "plan" && !planEntreno()) return "hoy";
  return ruta;
}

/** A dónde manda una ruta en modo sencillo: no hay Hoy, Plan, Progreso ni lista de Juntos; todo eso es #viaje. Quedan #viaje/mio, #ayuda y
 *  #juntos/<id>[/viaje] o #juntos/persona/<id>. `ruta` va sin «#» y ya con los alias viejos aplicados. */
function rutaSencillo(ruta) {
  const [a, b, c] = ruta.replace(/^grupo(?=\/|$)/, "juntos").split("/");
  if (a === "progreso" && b === "viaje") return "viaje/mio";
  if (a === "ayuda") return "ayuda";
  if (a === "monito") return ruta;
  if (a === "juntos" && b) return ruta.replace(/^grupo/, "juntos");
  if (a === "viaje" && b === "mio") return c === "pasaporte" ? "viaje/mio/pasaporte" : "viaje/mio";
  return "viaje";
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

/** Las ligas discretas del final (y del estado vacío): crear grupo, unirse con una liga y, si hace falta, empezar el viaje propio. */
function sencilloLigas(s) {
  const crear = ((ui().vacios || {}).grupos || {}).crear || "/grupos/nuevo";
  return h("div", { class: "sn-ligas ancha" },
    DS.boton(T("sitio.sencillo.crear"), { variante: "texto", chico: true, href: crear }),
    DS.boton(T("sitio.sencillo.unirme"), { variante: "texto", chico: true, onclick: sencilloUnirme }),
    s.puede_empezar ? DS.boton(T("sitio.sencillo.empezar"), { variante: "texto", chico: true, href: "#viaje/mio" }) : null);
}

const abiertoGrupo = {};   // {grupoId: true}: qué grupos de Viajes tienen abierto el panel de monitos (en memoria, como `expandidoChico`)

/** La tarjeta de un viaje de grupo. Lo que ya se sabe sale al instante; el nombre (si falta) y los monitos entran en su lugar reservado. */
function sencilloTarjetaGrupo(x, ranuras) {
  const id = x.grupo_id, hoy = (ui().viajes_grupo || []).find((y) => y.grupo_id === id && viajeEnCurso(y));
  const nombre = h("h2", { class: "sn-n" }, sencilloNombre(id));
  const monitos = h("div", { class: "sn-monitos ancha" });
  const chico = navViajes() && !deCoach() ? sencilloChatChico(id) : null;   // con la barra nueva el chat vive en la tarjeta (V3); si no, la liga de siempre
  let chat = null;
  if (!chico) {
    chat = DS.boton(T("sitio.chat.entrada"), { variante: "texto", chico: true, href: `#juntos/${id}/chat` });
    chat.append(DS.globito({ n: 0, grupo: id }));   // lo llena chatPonerGlobitos cuando llega la lista de grupos (trae `sin_leer`)
  }
  const nav = navViajes();
  const ligas = nav ? [] : [DS.boton(T("sitio.sencillo.ver_grupo"), { variante: "texto", chico: true, href: `#juntos/${id}` }), chat].filter(Boolean);   // el mapa ya lo abre la tarjeta lineal
  let cuerpo;
  if (hoy) cuerpo = tarjetaCamino({ ...hoy, corto: true, monitos: false });
  else if (x.admin) cuerpo = h("a", { class: "card viaje-hoy ancha", href: `#juntos/${id}/viaje`, "aria-label": T("sitio.viaje.g_elegir") },
    DS.ico("globo"), h("span", { class: "vh-n" }, T("sitio.viaje.g_sin_ruta_admin")), h("span", { class: "vh-ver" }, T("sitio.viaje.g_elegir")));
  else cuerpo = h("div", { class: "card viaje-hoy ancha" }, DS.ico("globo"), h("span", { class: "vh-n vh-llego" }, T("sitio.viaje.g_sin_ruta_otros")));
  if (nav) {   // todo el grupo en su tarjeta (docs/PLAN_VIAJES.md): nombre con caritas y chevron, panel de monitos cerrado y «Últimas corridas»; entran cuando llega el detalle del grupo
    const caras = h("span", { class: "sn-caras", "aria-hidden": "true" });
    const btn = h("button", { type: "button", class: "sn-pastilla sn-ver", "aria-expanded": "false", "aria-label": T("sitio.gr.ver_grupo") }, caras, DS.ico("flecha-abajo"));   // caritas y chevron: un solo botón
    const cab = h("div", { class: "sn-cab" }, nombre, btn);
    const panel = h("div", { class: "sn-panel" }, h("div", { class: "sn-panel-i" }, h("div", { class: "sn-caja" }, monitos)));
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
    const corr = h("div", { class: "sn-corridas" });
    const dCorr = h("div", { class: "sn-corr-b" }, h("h3", { class: "sn-corr-t" }, T("sitio.gr.corr_t")), corr);   // siempre abierta (Pedro: es lo que sí interesa)
    const pie = x.admin ? h("div", { class: "ancha grupo-pie" }) : null;   // reservado desde el principio: solo quien administra lo ve
    const llenarCaras = () => {   // de la lista de grupos (`caras`) cuando ya llegó; el hueco ya está reservado
      const x = (grupoCache.lista || []).find((y) => y.id === id), c = (x && x.caras) || {};
      caras.replaceChildren(...DS.carasGrupo({ caras: c.caras, mas: c.mas, textoMas: (n) => T("sitio.selector.mas", { n }) }));
    };
    ranuras.push({ id, nombre, monitos, hoy: !!hoy, chico, llenarCaras, abierto: () => !!abiertoGrupo[id], nav: { corr, dCorr, pie } });
    return h("section", { class: "sn-viaje ancha" }, cab, panel, cuerpo, chico, dCorr, pie);
  }
  ranuras.push({ id, nombre, monitos, hoy: !!hoy, chico });
  return h("section", { class: "sn-viaje ancha" }, nombre, hoy ? monitos : null, cuerpo, chico, h("div", { class: "sn-pie" }, ligas));
}

/** Un mensaje del chat chiquito (lo que trae `chat.ultimos` de /api/grupos): aviso automático como tarjetita; de persona, burbuja de una línea con «Nombre: texto». */
function sencilloMensajeChico(m) {
  if (m.tipo === "auto") return DS.chatAuto({ texto: m.texto });
  const nombre = m.autor ? m.autor.nombre : "";
  return DS.burbujaChat({ yo: m.yo, borrado: m.borrado, textoBorrado: T("sitio.chat.borrado"), nombre, foto: m.autor && m.autor.foto,
    iniciales: chatIniciales(nombre), color: m.autor ? m.autor.id : 0, autor: m.autor ? m.autor.id : "", texto: m.texto });
}

/** El chat chiquito de la tarjeta de un grupo (DS.chatChico). Se pinta vacío con su altura ya reservada y `sencilloLlenar` le pone los mensajes
 *  cuando llega /api/grupos. Enviar usa el mismo POST del chat; el servidor ya marca lo previo como leído al contestar (ver no marca leído). */
const borradoresChico = {};   // {grupoId: texto}: lo que se está escribiendo en cada chat chiquito, para que un repintado no lo pierda
let focoChico = null;         // el grupo cuya caja tenía el foco
const expandidoChico = {};    // {grupoId: true}: qué chats chiquitos están expandidos (en memoria, para que un repintado los deje igual)
const completoChico = {};     // {grupoId: [mensajes]}: los últimos 20 que bajó el chat del grupo al expandir
const MAX_CHICO = 20;
function sencilloChatChico(id) {
  const alAbrir = () => { location.hash = `#juntos/${id}/chat`; };
  const entrada = () => (grupoCache.lista || []).find((x) => x.id === id);
  const lista = () => (expandidoChico[id] && completoChico[id]) || (entrada() && entrada().chat && entrada().chat.ultimos) || [];
  /** Al expandir pide el chat del grupo (el mismo GET del chat completo; `previa=1`: no cuenta como presencia ni marca leído) y se queda con los últimos 20. */
  const bajar = async () => {
    chico.ocupado(true);
    try {
      const r = await grupoGet(`/api/grupos/${encodeURIComponent(id)}/chat?previa=1`);
      completoChico[id] = (r.mensajes || []).slice(-MAX_CHICO);
    } catch (e) { /* sin red: se quedan los que ya había */ }
    chico.ocupado(false);
    if (chico.isConnected !== false && expandidoChico[id]) chico.poner(lista().map(sencilloMensajeChico));
  };
  const chico = DS.chatChico({ mensajes: null, vacio: T("sitio.chico.vacio"), titulo: T("sitio.chico.titulo"), abrir: T("sitio.chico.abrir"), etiqueta: T("sitio.chico.mensajes"), alAbrir,
    verMas: T("sitio.chico.ver_mas"), verMenos: T("sitio.chico.ver_menos"), expandido: !!expandidoChico[id],
    alExpandir: (si) => { if (si) expandidoChico[id] = true; else delete expandidoChico[id]; if (si) { chico.poner(lista().map(sencilloMensajeChico)); bajar(); } },
    caja: { max: 500, etiqueta: T("sitio.chat.escribir"), placeholder: T("sitio.chat.placeholder"), enviarTxt: T("sitio.chat.enviar"),
      onEnviar: async (texto) => {
        let m;
        try { m = await chatPost(`/api/grupos/${encodeURIComponent(id)}/chat`, { texto }); } catch (e) { throw new Error(chatTextoError(e, "sitio.chat.err_envio")); }
        delete borradoresChico[id];
        const x = entrada();
        if (x) { x.chat = { ultimos: [...((x.chat && x.chat.ultimos) || []), m].slice(-4), sin_leer: 0 }; x.sin_leer = 0; }
        if (completoChico[id]) completoChico[id] = [...completoChico[id], m].slice(-MAX_CHICO);
        chico.poner(x || completoChico[id] ? lista().map(sencilloMensajeChico) : [sencilloMensajeChico(m)], chatChicoNuevos(0));
        chatPonerGlobitos();
        selectorActualizar();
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
  chico.llenar = () => { const x = entrada(); if (x && x.chat) chico.poner(lista().map(sencilloMensajeChico), chatChicoNuevos(x.sin_leer || 0)); };
  if (expandidoChico[id] && !completoChico[id]) queueMicrotask(bajar);   // repintado con el chat abierto y aún sin los 20: los pide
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
  if (navViajes()) {   // la lista de la caché puede venir vieja: se refresca en silencio y el chat chiquito se vuelve a llenar
    grupoGet("/api/grupos").then((l) => {
      if (turno !== sencilloTurno) return;
      grupoCache.lista = l;
      ranuras.forEach((r) => { if (r.chico) r.chico.llenar(); if (r.llenarCaras) r.llenarCaras(); });
      chatPonerGlobitos();
      selectorActualizar();
    }).catch(() => {});
  }
  await Promise.all(ranuras.filter((r) => r.hoy || r.nav).map(async (r) => {
    let huella = null;
    const pintar = () => {   // del detalle del grupo (caché o recién bajado): monitos, y con la barra nueva «Cómo va cada quien», corridas y ajustes
      const g = grupoCache.grupos[r.id];
      if (!g || turno !== sencilloTurno) return;
      const nueva = JSON.stringify(g);
      if (nueva === huella) return;
      huella = nueva;
      const t = tarjetaMonitosGrupo(g, { todos: !!r.nav });   // con la barra nueva: todos, con sus líneas, y cargan al abrir el panel
      if (t) { r.monitos.replaceChildren(t); if (r.nav && r.abierto()) t.abrir(); } else r.monitos.remove();
      if (!r.nombre.textContent) r.nombre.textContent = g.grupo.nombre;
      if (r.nav) sencilloLlenarGrupo(r, g);
    };
    try {
      if (grupoCache.grupos[r.id]) pintar();
      await grupoBajar(r.id);
      pintar();
    } catch (e) { if (!grupoCache.grupos[r.id]) r.monitos.remove(); }
  }));
}

/** Con la barra nueva: llena corridas y ajustes de la tarjeta de un grupo (docs/PLAN_VIAJES.md «Todo el grupo en su tarjeta»). */
function sencilloLlenarGrupo(r, g) {
  const n = r.nav;
  const l = listaCorridasGrupo(g);
  if (l) n.corr.replaceChildren(...l); else n.dCorr.remove();
  if (n.pie && g.admin_url) n.pie.replaceChildren(DS.boton(T("sitio.gr.ajustes_invitar"), { variante: "texto", chico: true, href: g.admin_url }));
  else if (n.pie) n.pie.remove();
}

/** La línea de hoy de Viajes (`ui.hoy_linea`, la arma Python): «toca» lleva a Entreno › Semana. Una sola línea con «…», altura fija. */
function lineaHoyViajes() {
  const l = ui().hoy_linea;
  if (!l) return null;
  return l.estado === "toca" ? h("a", { class: "hoy-linea ancha", href: "#hoy" }, l.texto) : h("p", { class: "hoy-linea ancha" }, l.texto);
}

/** El renglón de abajo del saludo de Viajes: la línea de hoy a la izquierda (si hay) y el «+» (registrar actividad, 44px) a la derecha. Altura fija. */
function filaMasViajes() {
  const reg = (ui().primer_inicio || {}).registrar, linea = lineaHoyViajes();
  if (!reg && !linea) return null;
  if (linea) linea.classList.remove("ancha");
  return h("div", { class: "hoy-fila-mas ancha" }, linea,
    reg ? h("a", { class: "card-mas", href: reg, "aria-label": T("sitio.pi.registrar_a"), title: T("sitio.pi.registrar_a") }, "+") : null);
}

/** Lo de arriba de Viajes con la barra nueva, en este orden: saludo, el renglón de la línea de hoy con el «+», aviso de la key,
 *  invitaciones de arriba, Tu semana y el resultado de la carrera (docs/PLAN_VIAJES.md V2). */
const arribaViajes = (d, inv) => [saludoHoy(d, true), filaMasViajes(), avisoKeyRechazada(), inv.arriba, tarjetaTuSemana(d), tarjetaResultadoCarrera(d)];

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

/** Tu viaje en Viajes: tu monito en grande (con lo que llevas en la zona de tu viaje; tocarlo abre Mi monito) y tus km de la semana. Altura fija:
 *  la ranura mide lo mismo antes y después de que llegue el dibujo. Los números de la semana ya vienen en `semanas_hoy` (Python). */
function tuMonitoNodo(v) {
  const href = v.zona ? `#monito/${v.zona}` : "#monito";
  const ranura = h("a", { class: "tv-mono", href, "aria-label": T("sitio.tuviaje.monito_aria") });
  cargarViajeHoy().then(() => {
    if (typeof CORREDOR === "undefined" || !ranura.isConnected) return;
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "-50 -90 100 96"); svg.setAttribute("aria-hidden", "true");
    const fig = CORREDOR.figura(svg, { foto: v.foto || null, reloj: !!v.reloj, viste: v.viste });
    fig.coloca(0, 0, 1, 1); fig.pose("quieto");
    ranura.replaceChildren(svg);
  }).catch(() => {});
  const s = ((datos && datos.semanas_hoy) || []).find((x) => x.estado === "actual"), st = (s && s.stats) || {};
  const cifras = st.corridas ? [Tn("sitio.corrida", st.corridas), st.km != null ? T("sitio.km_n", { n: fmt(st.km) }) : null].filter(Boolean).join(" · ") : T("sitio.sin_corridas");
  return [ranura, h("p", { class: "tv-semana" }, h("b", {}, T("sitio.tuviaje.semana")), " · ", cifras)];
}

let tuPasCache = null;   // la respuesta de /api/viaje mientras no cambie tu viaje
window.addEventListener("viaje:cambio", () => { tuPasCache = null; });
/** La tira del pasaporte: tus últimos sellos (el más reciente primero; los dorados salen como en el pasaporte) y «Ver pasaporte ›». Altura fija; llena al llegar. */
function tuPasaporteNodo() {
  const sellos = h("div", { class: "tv-sellos", "aria-live": "polite" });
  const vacio = () => sellos.replaceChildren(h("p", { class: "tv-vacio" }, T("sitio.tuviaje.pas_vacio")));
  const ver = h("a", { class: "tv-ver", href: "#viaje/mio/pasaporte" }, T("sitio.tuviaje.ver_pas"));
  const pide = () => (tuPasCache ? Promise.resolve(tuPasCache) : fetch("/api/viaje", { credentials: "same-origin", headers: { Accept: "application/json" } })
    .then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); }).then((j) => { tuPasCache = j; return j; }));
  cargarViaje().then(pide).then((j) => {
    if (!sellos.isConnected) return;
    const pas = j.pasaporte, ganados = {};
    if (pas) pas.hojas.forEach((x) => x.sellos.forEach((q) => { if (q.hecho) ganados[q.id] = q; }));
    const mios = pas ? pas.orden.map((id) => ganados[id]).filter(Boolean).reverse().slice(0, 4) : [];
    if (!mios.length) { vacio(); return; }
    sellos.replaceChildren(...mios.map((q) => {
      const a = h("a", { class: "tv-sello", href: "#viaje/mio/pasaporte", "aria-label": [q.nombre, q.fecha].filter(Boolean).join(". ") });
      a.innerHTML = VIAJE.sello(q, VIAJE.giro(q.id));
      return a;
    }));
  }).catch(() => { if (sellos.isConnected) vacio(); });
  return h("div", { class: "tv-pas" }, sellos, ver);
}

/** #viaje: la pantalla única del modo sencillo (y, con la barra nueva, Viajes: solo la tarjeta del grupo elegido). */
function renderSencillo() {
  const raiz = $("vista-viaje"), turno = ++sencilloTurno;
  if (!raiz) return;
  const s = ui().sencillo || { viajes: [], puede_empezar: true }, ranuras = [], nav = navViajes();
  const tuViaje = () => {
    const t = tarjetaViajeHoy();
    if (!t) return null;
    // con la barra nueva: tu monito arriba, el mapa y la tira del pasaporte; en modo sencillo, la tarjeta sola
    return h("section", { class: "sn-viaje ancha" }, h("h2", { class: "sn-n" }, T("sitio.sencillo.mi_viaje")), ...(nav ? tuMonitoNodo(ui().viaje) : []), t, ...(nav ? [tuPasaporteNodo()] : []));
  };
  let tarjetas, tu = null;
  if (nav) {
    tu = s.viajes.some((x) => x.tipo !== "grupo") ? tuViaje() : null;
    const elementos = s.viajes.filter((x) => x.tipo === "grupo" || tu).map((x) => ({ id: x.tipo === "grupo" ? String(x.grupo_id) : "tu", x }));
    const ids = elementos.map((e) => e.id), elegida = selectorElegido(ids);
    tarjetas = elementos.filter((e) => e.id === elegida).map((e) => (e.id === "tu" ? tu : sencilloTarjetaGrupo(e.x, ranuras)));
    const previa = document.querySelector("#selector-grupos .selector-grupos"), despl = previa ? previa.scrollLeft : 0;
    const caja = $("selector-grupos");
    selectorElementos = elementos;
    if (caja) {
      caja.replaceChildren(...(elementos.length > 1 ? [DS.selectorGrupos({ etiqueta: T("sitio.selector.etiqueta"), actual: elegida, textoMas: (n) => T("sitio.selector.mas", { n }),
        items: elementos.map(selectorItem),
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
    }
    if (elegida) selectorGuardar(elegida);
  } else {
    tarjetas = s.viajes.map((x) => (x.tipo === "grupo" ? sencilloTarjetaGrupo(x, ranuras) : tuViaje())).filter(Boolean);
  }
  const hayGrupos = s.viajes.some((x) => x.tipo === "grupo") || nGrupos() > 0;
  const feed = hayGrupos && !nav ? h("section", { class: "juntos-feed ancha", "data-titulo": T("sitio.sencillo.amigos"), "aria-label": T("sitio.sencillo.amigos") }) : null;
  if (feed) pintarFeed(feed);
  const inv = nav ? invitaciones() : {};
  raiz.replaceChildren(...[
    ...(nav ? arribaViajes(datos, inv) : []),
    nav && hayEntreno() ? null : DS.boton(T("sitio.sencillo.anotar"), { href: "/caminata/nueva", class: "boton grande ancha" }),
    ...(tarjetas.length ? tarjetas : [DS.tarjeta({ clase: "ancha" }, DS.estadoVacio({ arte: ARTE.personas({ libres: true }), titulo: T("sitio.sencillo.vacio_t"), texto: T("sitio.sencillo.vacio_x") }))]),
    feed, sencilloLigas(s), inv.abajo].filter(Boolean));
  if (feed) feedRefrescar();
  if (ranuras.length) sencilloLlenar(ranuras, turno);
  else if (nav) sencilloLlenar([], turno);   // los puntos y nombres de el selector necesita la lista de grupos aunque la elegida sea Tu viaje
  DS.animar.unaVez();
}

let mioNivel = "mapa";   // #viaje/mio/pasaporte abre el pasaporte en vez del mapa
/** #viaje/mio: el mapa personal (el mismo de Progreso › Tu viaje) con su «← Volver». */
function renderSencilloMio(pasaporte = false) {
  mioNivel = pasaporte ? "pasaporte" : "mapa";
  const raiz = $("vista-viaje");
  quitarSelector();
  ++sencilloTurno;
  subProgreso = "viaje";
  raiz.replaceChildren(h("div", { class: "ancha" }, DS.boton(navViajes() ? `← ${T("sitio.viajes.volver")}` : T("sitio.sencillo.volver"), { variante: "texto", chico: true, onclick: () => { location.hash = "#viaje"; } })),
    h("div", { class: "sub", id: "prog-viaje" }));
  abrirViaje();
}
