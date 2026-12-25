// Chat del grupo (#juntos/<id>/chat): la API (web/chat.py) decide todo; aquí solo se pinta y se pregunta por mensajes nuevos. Va después de vista_grupo.js.
// ---- Chat del grupo (#juntos/<id>/chat): la API (web/chat.py) decide todo; aquí solo se pinta y se pregunta por mensajes nuevos ----
const chatSinLeer = (id) => { const x = (grupoCache.lista || []).find((y) => String(y.id) === String(id)); return x ? x.sin_leer || 0 : 0; };
const chatChicoNuevos = (n) => (n > 0 ? T("sitio.chico.nuevos", { n }) : "");
/** Las iniciales (hasta dos) de un nombre, para el avatar de una burbuja. */
const chatIniciales = (nombre) => nombre.split(/\s+/).filter(Boolean).slice(0, 2).map((x) => x[0].toUpperCase()).join("") || "?";
/** Pone en todos los globitos de la pantalla (pestaña Chat, «Tus grupos», tarjeta del modo sencillo) lo que dice la lista en caché. */
function chatPonerGlobitos() {
  document.querySelectorAll(".globito[data-grupo]").forEach((el) => { const n = chatSinLeer(el.dataset.grupo); DS.globito.poner(el, n, T("sitio.chat.sin_leer", { n })); });
  document.querySelectorAll(".chat-chico[data-grupo]").forEach((el) => el.poner(undefined, chatChicoNuevos(chatSinLeer(el.dataset.grupo))));   // «N nuevos» del encabezado del chat chico de las tarjetas de Viajes
  pintarPuntoViajes();
}
/** Vuelve a pedir la lista de grupos (trae `sin_leer`) y actualiza los globitos; los fallos se ignoran. */
function chatRefrescarLista() {
  grupoGet("/api/grupos").then((l) => { grupoCache.lista = l; l.forEach((x) => { if (grupoLeidos.delete(String(x.id))) x.sin_leer = 0; }); chatPonerGlobitos(); }).catch(() => {});
}

let chatS = null;   // el chat a la vista (null si no hay): su estado, su temporizador y sus nodos
const chatFecha = (iso) => new Date(/Z$|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`);   // el servidor manda UTC sin zona
const chatClaveDia = (f) => `${f.getFullYear()}-${f.getMonth()}-${f.getDate()}`;
// the local day as a number: days are compared in order
const chatInicioDia = (f) => new Date(f.getFullYear(), f.getMonth(), f.getDate()).getTime();
const chatDiaTexto = (f) => {
  const hoy = new Date(), ayer = new Date(hoy.getFullYear(), hoy.getMonth(), hoy.getDate() - 1);
  if (chatClaveDia(f) === chatClaveDia(hoy)) return T("sitio.gr.f.hoy");
  if (chatClaveDia(f) === chatClaveDia(ayer)) return T("sitio.gr.f.ayer");
  return fechaCorta(`${f.getFullYear()}-${String(f.getMonth() + 1).padStart(2, "0")}-${String(f.getDate()).padStart(2, "0")}`);
};
const chatHora = (f) => f.toLocaleTimeString(LOCALES[IDIOMA] || "es-MX", { hour: "2-digit", minute: "2-digit" });
const chatCsrf = () => ($("app") && $("app").dataset.csrf) || "";
const chatVivo = (S) => S === chatS && S.panel.isConnected;   // sigue siendo el chat de la página montada (la página persiste entre pestañas)
/** ¿Está el panel Chat a la vista y con datos? Solo entonces se sondea, se avisa «leído» y cuenta la presencia. */
const chatALaVista = (S) => chatVivo(S) && S.listo && !S.panel.hidden && !$("vista-grupo").hidden && document.visibilityState === "visible";

/** POST de formulario con CSRF; devuelve el JSON. Si falla con respuesta del servidor, el Error trae su texto y `status`; sin respuesta (red), ninguno. */
function chatCuerpo(campos) {
  if (!Object.values(campos).some((v) => typeof Blob !== "undefined" && v instanceof Blob)) return new URLSearchParams(campos);
  const f = new FormData();   // con foto: multipart (el navegador pone el boundary)
  for (const [k, v] of Object.entries(campos)) { if (v instanceof Blob) f.append(k, v, "foto.jpg"); else f.append(k, v); }
  return f;
}
/** The short code the server sent with its error (`tope`, `foto_dia`...), "" if none. */
async function chatCodigo(resp) {
  try {
    const j = await (typeof resp.clone === "function" ? resp.clone() : resp).json();
    return String((j && j.codigo) || "");
  } catch (e) { return ""; }
}
async function chatPost(url, campos, extra = {}) {
  const foto = Object.values(campos).some((v) => typeof Blob !== "undefined" && v instanceof Blob);
  const r = await fetchRed(url, { method: "POST", headers: { Accept: "application/json" }, ...extra, body: chatCuerpo({ csrf: chatCsrf(), ...campos }) }, foto ? 60000 : ESPERA_RED_MS);
  if (!r.ok) {
    const e = await falloHttp(r);   // the server's own text (`error`) when it sent one, else offline / timeout / server error
    e.codigo = await chatCodigo(r);
    throw e;
  }
  try { return await r.json(); } catch (e) { return null; }
}
const chatTextoError = (e, clave) => textoError(e, clave);

/** ¿La lista va pegada al final? Con el panel escondido no se puede medir: vale lo último que se midió (`alFondo`). */
const chatCerca = (S) => (!S.lista || S.panel.hidden || !S.lista.clientHeight ? S.alFondo !== false : S.lista.scrollHeight - S.lista.scrollTop - S.lista.clientHeight < 80);

/** The bubble of a message the server has: names, photo, mentions, reactions and the menu all come from the message. */
function chatBurbuja(S, m, mismo) {
  const nombre = m.autor ? m.autor.nombre : "";
  const altFoto = m.yo ? T("sitio.chat.foto_mia") : T("sitio.chat.foto_de", { nombre });
  return DS.burbujaChat({
    yo: m.yo, borrado: m.borrado, textoBorrado: T("sitio.chat.borrado"), nombre, foto: m.autor && m.autor.foto,
    iniciales: chatIniciales(nombre), color: m.autor ? m.autor.id : 0, mostrarAutor: !mismo, texto: m.texto || "",
    menciones: m.menciones || null, imagen: m.foto || null, altImagen: altFoto,
    hora: chatHora(chatFecha(m.creado)), reacciones: m.reacciones || [],
    etiquetaChip: (r) => T("sitio.chat.reaccion_aria", { emoji: r.emoji, n: r.n }), etiquetaMenu: m.yo ? T("sitio.chat.opciones_mio") : T("sitio.chat.opciones", { nombre }),
    onChip: m.yo ? null : (emoji) => chatReaccionar(S, m, emoji), onMenu: () => chatMenu(S, m),
  });
}

/** Los nodos de la lista: separadores de día, avisos automáticos y burbujas (consecutivos del mismo autor y día: nombre y foto una sola vez). */
function chatNodos(S) {
  const out = [];
  let prev = null, diaPrev = null, inicioPrev = -Infinity;
  const animar = S.pintado && !S.sinAnimar && !S.panel.hidden;
  const todos = [...S.msgs, ...S.pend.map((p) => ({ pendiente: p, yo: true, creado: p.creado }))];
  for (const m of todos) {
    const f = chatFecha(m.creado), dia = chatClaveDia(f);
    const inicio = chatInicioDia(f);
    // a day separator only when the local day moves forward (the same rule for notices and messages)
    if (dia !== diaPrev && inicio > inicioPrev) {
      out.push(DS.chatDia(chatDiaTexto(f)));
      diaPrev = dia;
      inicioPrev = inicio;
      prev = null;
    }
    const clave = m.pendiente ? m.pendiente.tmp : m.id;
    const entra = animar && !S.vistos.has(clave);
    S.vistos.add(clave);
    if (m.tipo === "auto") {
      const aviso = DS.chatAuto({ texto: m.texto, href: m.url, detalle: m.detalle });
      if (entra) aviso.classList.add("cb-entra");
      out.push(aviso);
      prev = null;
      continue;
    }
    const nombre = m.autor ? m.autor.nombre : "";
    const mismo = !!(prev && !prev.borrado && !m.borrado && (m.yo ? prev.yo : !prev.yo && prev.autor && m.autor && prev.autor.id === m.autor.id));
    const burbuja = m.pendiente ? chatPendienteNodo(S, m.pendiente, !mismo) : chatBurbuja(S, m, mismo);
    if (entra) burbuja.classList.add("cb-entra");
    if (!m.pendiente && S.firmes.delete(m.id)) burbuja.classList.add("cb-firme");
    out.push(burbuja);
    prev = m;
  }
  return out;
}

/** Scrolls the list to the newest message now and again once the layout (entry animation, fonts) has settled; a photo that loads later
 *  also keeps it at the end while the person has not scrolled up (`alFondo`). */
function chatBajar(S) {
  const abajo = () => { if (chatVivo(S) && S.alFondo !== false && !S.panel.hidden) S.lista.scrollTop = S.lista.scrollHeight; };
  S.lista.scrollTop = S.lista.scrollHeight;
  requestAnimationFrame(abajo);
  setTimeout(abajo, 350);
  if (!S.escuchaFotos) {
    S.escuchaFotos = true;
    S.lista.addEventListener("load", abajo, true);
  }
}

/** Repinta la lista. `abajo`: baja al final; `delta`: se agregaron anteriores arriba (el scroll no salta); si no, se queda donde estaba. */
function chatPintar(S, { abajo = false, delta = false } = {}) {
  const oculto = S.panel.hidden, alto = S.lista.scrollHeight, top = S.lista.scrollTop;
  S.sinAnimar = delta;   // older messages added on top do not rise
  S.items.replaceChildren(...(S.msgs.length || S.pend.length ? chatNodos(S)
    : [DS.estadoVacio({ arte: ARTE.personas({ libres: true }), titulo: T("sitio.chat.vacio_t"), texto: T("sitio.chat.vacio_x") })]));
  S.anteriores.hidden = !S.hayAnteriores;
  if (oculto) { if (abajo) S.alFondo = true; }   // sin medidas: al mostrar el panel se baja o se vuelve a donde iba (`chatMostrar`)
  else if (abajo) { chatBajar(S); S.alFondo = true; }
  else S.lista.scrollTop = delta ? top + (S.lista.scrollHeight - alto) : top;
  if (abajo || chatCerca(S)) { S.nuevos.hidden = true; S.visto = S.ultimo; }
  S.pintado = true;
  chatMarcar(S);
}

/** Avisa que ya se leyó hasta lo visible (el mayor id a la vista), y apaga el globito local cuando no queda nada pendiente. */
const grupoLeidos = new Set();   // grupos que acabo de marcar leídos: una respuesta de /api/grupos pedida antes no los pisa
function chatMarcar(S) {
  if (!chatALaVista(S) || S.visto <= S.leido) return;
  const hasta = S.visto;
  S.leido = hasta;
  chatPost(`/api/grupos/${encodeURIComponent(S.id)}/chat/leido`, { ultimo_id: String(hasta) }).catch(() => { if (S.leido === hasta) S.leido = 0; });
  if (hasta >= S.ultimo) {
    const x = (grupoCache.lista || []).find((y) => String(y.id) === String(S.id));
    if (x) x.sin_leer = 0;
    grupoLeidos.add(String(S.id));   // la lista que viene en camino no debe prender otra vez el puntito
    chatPonerGlobitos();
  }
}

/** Suma mensajes (sin repetir) y devuelve cuántos eran nuevos. Los míos que coinciden con un mensaje en camino lo reemplazan
 *  (`propio`: la respuesta de mi propio envío, que ya quitó el suyo y no debe llevarse otro igual). */
/** Strictly by time (ties by id): a line written late but dated earlier sits where it happened. */
const chatPorHora = (a, b) => (a.creado < b.creado ? -1 : a.creado > b.creado ? 1 : a.id - b.id);
function chatSumar(S, nuevos, { propio = false } = {}) {
  const ya = new Set(S.msgs.map((m) => m.id));
  const de = nuevos.filter((m) => !ya.has(m.id));
  if (!de.length) return 0;
  if (!propio) chatPendienteCoincide(S, de);
  S.msgs = [...S.msgs, ...de].sort(chatPorHora);
  S.ultimo = Math.max(S.ultimo, ...S.msgs.map((m) => m.id));
  return de.length;
}

// ---- Optimistic sending: the message shows the moment it is sent (dimmed) and becomes firm when the server confirms it ----
// S (the full chat) and the small chat's adapter both carry `pend` (the messages on their way), `vistos`/`firmes` (ids already painted
// / just confirmed) and `alConfirmar(m)` (what to do with the server's copy). The server's order wins once a message is confirmed.
let chatPendienteSeq = 0;
/** Line breaks as one «\n»: a photo caption goes as multipart, where the browser and the server turn them into CRLF. */
const chatSaltos = (texto) => String(texto || "").replace(/\r\n?/g, "\n");
const chatMaxId = (S) => S.msgs.reduce((max, m) => Math.max(max, m.id || 0), 0);
/** A photo preview for a message in flight: the blob itself when the browser can show it, else the small thumbnail. */
function chatVistaFoto(blob, vista) {
  try {
    if (blob && typeof URL !== "undefined" && URL.createObjectURL) return URL.createObjectURL(blob);
  } catch (e) { /* use the thumbnail */ }
  return vista || "";
}
function chatPendienteCrear(S, texto, blob, vista) {
  const p = { tmp: `p${++chatPendienteSeq}`, texto, blob, vista: blob ? chatVistaFoto(blob, vista) : "", estado: "cola",
    creado: new Date().toISOString(), base: chatMaxId(S) };
  S.pend.push(p);
  return p;
}
/** The text of a message in flight as the server will read it back: «@{id}» mentions become «@Name». */
function chatTextoPendiente(S, texto) {
  return texto.replace(/@\{(\d+)\}/g, (todo, id) => {
    const miembro = (S.miembros || []).find((x) => String(x.id) === id);
    return miembro ? `@${miembro.nombre}` : todo;
  });
}
function chatPendienteQuitar(S, p) {
  const i = S.pend.indexOf(p);
  if (i >= 0) S.pend.splice(i, 1);
  try { if (p.vista && p.blob && URL.revokeObjectURL) URL.revokeObjectURL(p.vista); } catch (e) { /* nothing to free */ }
  return i >= 0;
}
/** My messages that arrived from the server (poll or refresh) before their own POST answered replace the message in flight. */
function chatPendienteCoincide(S, mensajes) {
  for (const m of mensajes) {
    if (!m.yo || m.tipo === "auto") continue;
    const igual = (x) => chatSaltos(m.texto) === chatSaltos(chatTextoPendiente(S, x.texto));
    const p = S.pend.find((x) => m.id > x.base && !!m.foto === !!x.blob && igual(x));
    if (!p) continue;
    chatPendienteQuitar(S, p);
    chatConfirmado(S, m.id);
  }
}
/** A message confirmed in place: no rise (the provisional one already rose) and a short «firm» fade from the dimmed look. */
function chatConfirmado(S, id) {
  if (S.vistos) S.vistos.add(id);
  S.firmes.add(id);
}
function chatRepintarPend(S, abajo = false) {
  if (S.repintar) S.repintar();
  else if (chatVivo(S)) chatPintar(S, { abajo });
}
/** What the server said when a send failed: the known reasons show next to «No se envió» (`tope` = wait a moment);
 *  the ones that would fail again with the same message (too long, bad photo, photo limit of the day) have no retry, only «Quitar». */
const CHAT_MOTIVOS = { tope: true, largo: false, foto_dia: false, foto_formato: false, foto_grande: false };   // code: can be retried
function chatMotivo(e, p) {
  const codigo = e && e.status && e.tipo === "mensaje" ? e.codigo : "";
  if (!(codigo in CHAT_MOTIVOS)) return;
  p.motivo = e.message;
  p.sinReintento = !CHAT_MOTIVOS[codigo];
}
/** Sends one message in flight (in order, one at a time per chat); on success the server's copy replaces it, on failure it is marked
 *  «No se envió · Reintentar» and keeps its text (and photo). A message is `cola` (waiting its turn), `enviando` or `fallo`; it only
 *  leaves from `cola`, so a second call (a double tap) or a message already confirmed or removed sends nothing. */
function chatPendienteEnviar(S, p) {
  const enviar = async () => {
    if (!S.pend.includes(p) || p.estado !== "cola") return;
    p.estado = "enviando";
    chatRepintarPend(S);
    try {
      const url = `/api/grupos/${encodeURIComponent(S.id)}/chat`;
      const m = await chatPost(url, p.blob ? { texto: p.texto, foto: p.blob } : { texto: p.texto });
      if (!m || !m.id) throw new Error("");
      chatPendienteQuitar(S, p);
      chatConfirmado(S, m.id);
      vibrarApp("listo");
      S.alConfirmar(m);
    } catch (e) {
      if (!S.pend.includes(p)) return;
      p.estado = "fallo";
      chatMotivo(e, p);
      chatRepintarPend(S);
    }
  };
  S.cola = (S.cola || Promise.resolve()).then(enviar);
  return S.cola;
}
/** «Reintentar»: only a failed message goes back to the queue, and it shows «Enviando…» at once. */
function chatPendienteReintentar(S, p) {
  if (p.estado !== "fallo" || !S.pend.includes(p)) return;
  p.estado = "cola";
  p.motivo = "";
  p.sinReintento = false;
  chatRepintarPend(S);
  chatPendienteEnviar(S, p);
}
/** The bubble of a message in flight: mine, dimmed while sending; marked with a retry button (and the reason, if known) when it failed. */
function chatPendienteNodo(S, p, mostrarAutor) {
  const fallo = p.estado === "fallo";
  const yoTxt = T("sitio.gr.f.yo");
  const nodo = DS.burbujaChat({ yo: true, mostrarAutor, texto: chatTextoPendiente(S, p.texto), hora: chatHora(chatFecha(p.creado)),
    imagen: p.vista ? { url: p.vista } : null, altImagen: T("sitio.chat.foto_de", { nombre: yoTxt }) });
  nodo.classList.add(fallo ? "fallo" : "enviando");
  nodo.dataset.pend = p.tmp;
  if (!fallo) nodo.setAttribute("aria-busy", "true");
  if (fallo) {
    const col = nodo.querySelector(".cb-col");
    if (p.motivo) col.append(h("p", { class: "cb-motivo", role: "alert" }, p.motivo));
    if (p.sinReintento) {
      const quitar = h("button", { type: "button", class: "cb-quitar", onclick: () => {
        chatPendienteQuitar(S, p);
        chatRepintarPend(S);
      } }, T("sitio.chat.no_enviado_quitar"));
      col.append(quitar);
    } else {
      col.append(h("button", { type: "button", class: "cb-reintentar", onclick: () => chatPendienteReintentar(S, p) },
        T("sitio.chat.no_enviado")));
    }
  }
  return nodo;
}

/** The loading placeholder of the Chat panel: a few bubbles (theirs left, mine right) in the space the list will take. */
function chatEsqueleto() {
  return DS.esqueletoPagina("chat", T("sitio.gr.cargando"), { pagina: true });
}

/** S is the full chat's state, or a small chat's adapter ({id, emojis, msgs, caja, vivo(), repintar()}: vista_viajes). */
async function chatReaccionar(S, m, emoji) {
  try {
    const nuevo = await chatPost(`/api/grupos/${encodeURIComponent(S.id)}/chat/${m.id}/reaccion`, { emoji });
    if (!(S.vivo ? S.vivo() : chatVivo(S))) return;
    const i = S.msgs.findIndex((x) => x.id === m.id);
    if (i >= 0) S.msgs[i] = nuevo;
    if (S.repintar) S.repintar(); else chatPintar(S);
  } catch (e) { S.caja.error(chatTextoError(e, "sitio.chat.err_accion")); }
}

/** The reporter no longer sees a message they reported (the server hides it from now on). */
function chatQuitar(S, m) {
  if (!(S.vivo ? S.vivo() : chatVivo(S))) return;
  S.msgs = S.msgs.filter((x) => x.id !== m.id);
  if (S.repintar) S.repintar(); else chatPintar(S);
}

/** The person was just blocked: none of their messages stay on screen. */
function chatQuitarDe(S, uid) {
  if (!(S.vivo ? S.vivo() : chatVivo(S))) return;
  S.msgs = S.msgs.filter((x) => !(x.autor && x.autor.id === uid));
  if (S.repintar) S.repintar(); else chatPintar(S);
}

async function chatBorrar(S, m) {
  try {
    await chatPost(`/api/grupos/${encodeURIComponent(S.id)}/chat/${m.id}/borrar`, {});
    if (!(S.vivo ? S.vivo() : chatVivo(S))) return;
    const i = S.msgs.findIndex((x) => x.id === m.id);
    if (i >= 0) S.msgs[i] = { ...S.msgs[i], texto: null, borrado: true, reacciones: [], puede_borrar: false };
    if (S.repintar) S.repintar(); else chatPintar(S);
  } catch (e) { S.caja.error(chatTextoError(e, "sitio.chat.err_accion")); }
}

/** Report dialog (chat message/photo, feed comment, person): reason picker + optional note. `tipo`: chat_mensaje | chat_foto | comentario | persona.
 *  After sending, the server hides that content for this person only; `alTerminar` runs when the thanks dialog closes (the caller removes it from view). */
function modReportar(tipo, id, alTerminar) {
  let motivo = "ofensivo";
  const nota = h("textarea", { class: "coments-caja", rows: "2", maxlength: "500", "aria-label": T("sitio.mod.nota"), placeholder: T("sitio.mod.nota_ph") });
  const error = h("p", { class: "coments-error", role: "alert" });
  const enviar = DS.boton(T("sitio.mod.enviar"), { onclick: async () => {
    enviar.disabled = true;
    error.textContent = "";
    try {
      await chatPost("/api/reportes", { tipo, id: String(id), motivo, nota: nota.value.trim() });
      d.close();
      const g = grupoDialogo(T("sitio.mod.gracias_t"), [h("p", {}, T("sitio.mod.gracias_x")), h("div", { class: "botones" }, DS.boton(T("sitio.mod.listo"), { onclick: () => g.close() }))]);
      g.addEventListener("close", () => { if (alTerminar) alTerminar(); });
    } catch (e) { error.textContent = chatTextoError(e, "sitio.mod.err"); enviar.disabled = false; }
  } });
  const motivos = DS.segmento({ etiqueta: T("sitio.mod.titulo"), modo: "grupo", activo: motivo,
    opciones: ["ofensivo", "spam", "otro"].map((x) => ({ id: x, texto: T(`sitio.mod.${x}`) })), onCambio: (x) => { motivo = x; } });
  const d = grupoDialogo(T("sitio.mod.titulo"), [motivos, nota, error,
    h("div", { class: "botones" }, enviar, DS.boton(T("sitio.ds.cancelar"), { variante: "sec", onclick: () => d.close() }))]);
}

/** Block dialog (chat message menu, a person's profile): says what happens, then asks. After blocking the server hides that person both ways
 *  (they are not told); `alTerminar` runs when the thanks dialog closes (the caller removes them from view). */
function modBloquear(id, nombre, alTerminar) {
  const error = h("p", { class: "coments-error", role: "alert" });
  const si = DS.boton(T("sitio.mod.bloq_si"), { onclick: async () => {
    si.disabled = true;
    error.textContent = "";
    try {
      await chatPost("/api/bloqueos", { id: String(id) });
      d.close();
      const g = grupoDialogo(T("sitio.mod.bloq_listo_t"), [h("p", {}, T("sitio.mod.bloq_listo_x", { nombre })), h("div", { class: "botones" }, DS.boton(T("sitio.mod.listo"), { onclick: () => g.close() }))]);
      g.addEventListener("close", () => { if (alTerminar) alTerminar(); });
    } catch (e) { error.textContent = chatTextoError(e, "sitio.mod.bloq_err"); si.disabled = false; }
  } });
  const d = grupoDialogo(T("sitio.mod.bloq_t", { nombre }), [h("p", {}, T("sitio.mod.bloq_x")), error,
    h("div", { class: "botones" }, si, DS.boton(T("sitio.ds.cancelar"), { variante: "sec", onclick: () => d.close() }))]);
}

/** El menú de un mensaje: los emojis y, si se puede, «Borrar» (que pide confirmar). Es un diálogo del sistema de diseño: no se corta en el borde de la lista. */
function chatMenu(S, m) {
  const cuerpo = m.yo ? [] : [DS.selectorReaccion({ emojis: S.emojis, onElegir: (e) => { d.close(); chatReaccionar(S, m, e); } })];
  const textoBorrar = T(m.yo ? "sitio.chat.borrar_mio" : "sitio.chat.borrar");
  if (m.puede_borrar) cuerpo.push(DS.boton(textoBorrar, { variante: "sec", onclick: () => { d.close(); chatConfirmarBorrar(S, m); } }));
  if (!m.yo) cuerpo.push(DS.boton(T("sitio.mod.reportar"), { variante: "texto", onclick: () => { d.close(); modReportar(m.foto ? "chat_foto" : "chat_mensaje", m.id, () => chatQuitar(S, m)); } }));
  if (!m.yo && m.autor && m.autor.id) cuerpo.push(DS.boton(T("sitio.mod.bloquear"), { variante: "texto", onclick: () => { d.close(); modBloquear(m.autor.id, m.autor.nombre, () => chatQuitarDe(S, m.autor.id)); } }));
  if (!cuerpo.length) return;
  const d = grupoDialogo(T(m.yo ? "sitio.chat.menu_mio" : "sitio.chat.reaccionar"), h("div", { class: "cb-menu" }, cuerpo));
}
function chatConfirmarBorrar(S, m) {
  const d = grupoDialogo(T("sitio.chat.borrar_t"), [h("p", {}, T("sitio.chat.borrar_x")),
    h("div", { class: "botones" }, DS.boton(T("sitio.chat.borrar"), { onclick: () => { d.close(); chatBorrar(S, m); } }),
      DS.boton(T("sitio.ds.cancelar"), { variante: "sec", onclick: () => d.close() }))]);
}

/** Pide lo que llegó después del último mensaje que se ve. */
async function chatPreguntar(S) {
  if (!chatALaVista(S) || S.vuelo) return;
  S.vuelo = true;
  S.dentro = true;   // esta pregunta renueva la presencia en el servidor (`visto`)
  try {
    // the poll cursor moves only with poll answers, never with my own confirmed message
    const r = await grupoGet(`/api/grupos/${encodeURIComponent(S.id)}/chat?despues=${S.cursor}`);
    if (!chatVivo(S)) return;
    for (const m of r.mensajes || []) S.cursor = Math.max(S.cursor, m.id);
    const cerca = chatCerca(S);
    if (chatSumar(S, r.mensajes || [])) {
      S.novedad = Date.now();
      const deOtros = r.mensajes.some((x) => !x.yo);
      chatPintar(S, { abajo: cerca });
      if (!cerca && deOtros) S.nuevos.hidden = false;
    }
  } catch (e) { /* sin red: se vuelve a intentar en el siguiente turno */ }
  finally { S.vuelo = false; }
}
/** El siguiente turno: cada 3 s; tras 2 min sin nada nuevo, cada 6 s. Con la página oculta no se agenda nada (al volver se pide de inmediato). */
function chatAgendar(S) {
  clearTimeout(S.timer);
  if (!chatALaVista(S)) return;
  S.timer = setTimeout(async () => { if (!chatALaVista(S)) return; await chatPreguntar(S); chatAgendar(S); }, Date.now() - S.novedad > 120000 ? 6000 : 3000);
}
function chatParar() { if (chatS) { clearTimeout(chatS.timer); chatFuera(chatS); } chatS = null; }
/** Avisa al servidor que ya no estoy en el chat (`visto` a nulo: la siguiente push sí llega). Solo si había presencia; sobrevive al cierre de la página. */
function chatFuera(S) {
  if (!S || !S.dentro) return;
  S.dentro = false;
  chatPost(`/api/grupos/${encodeURIComponent(S.id)}/chat/leido`, { fuera: "1" }, { keepalive: true }).catch(() => null);
}
/** Con el chat fuera de la vista (otro panel, otra página, pestaña oculta o página cerrada) se quita la presencia. */
function chatRevisarFuera() { const S = chatS; if (S && !chatALaVista(S)) { clearTimeout(S.timer); chatFuera(S); } }
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") chatRevisarFuera(); });
window.addEventListener("pagehide", chatRevisarFuera);
window.addEventListener("hashchange", () => setTimeout(chatRevisarFuera, 50));
/** Pregunta ya por mensajes nuevos si el chat está a la vista (la llama el service worker al llegar una push del chat). */
function chatPedirYa() {
  const S = chatS;
  if (!S || !chatALaVista(S)) return;
  chatPreguntar(S).then(() => chatAgendar(S));
}
/** Una push del chat con la app abierta (la manda sw.js): si el panel Chat está a la vista, se pide ya; si no, solo se refresca el globito de sin leer. */
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.addEventListener("message", (e) => {
    const d = e.data;
    if (!d || d.tipo !== "chat") return;
    if (chatS && String(chatS.id) === String(d.grupo) && chatALaVista(chatS)) chatPedirYa(); else chatRefrescarLista();
  });
}
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible" && chatS && chatALaVista(chatS)) { chatPedirYa(); chatMarcar(chatS); } });

/** El estado del chat de la página montada: se crea al montar y vive mientras la página esté; sus nodos se llenan cuando llega la petición previa. */
function chatCrear(M) {
  const S = { id: M.id, M, panel: M.panelChat, msgs: [], ultimo: 0, cursor: 0, leido: 0, visto: 0,
    hayAnteriores: false, silenciado: false, emojis: [],
    novedad: Date.now(), vuelo: false, timer: 0, listo: false, alFondo: true, top: 0, silenciar: null,
    pend: [], vistos: new Set(), firmes: new Set(), pintado: false, cola: null };
  S.alConfirmar = (m) => {
    chatSumar(S, [m], { propio: true });
    S.novedad = Date.now();
    if (chatVivo(S)) chatPintar(S, { abajo: chatCerca(S) });
  };
  chatS = S;
  S.panel.replaceChildren(chatEsqueleto());   // the placeholder lives only inside the Chat panel
  return S;
}

/** La petición previa: se pide al montar la página, en segundo plano. `previa=1`: no cuenta como presencia (no toca `visto`). */
async function chatPrevia(S) {
  try {
    const r = await grupoGet(`/api/grupos/${encodeURIComponent(S.id)}/chat?previa=1`);
    if (!chatVivo(S)) return;
    DS.conFundido(S.panel, () => chatLleno(S, r));
  } catch (e) {
    if (!chatVivo(S)) return;
    const fuera = e && /: 404$/.test(e.message || "");
    S.panel.replaceChildren(DS.errorCarga(fuera
      ? { titulo: T("sitio.viaje.g_fuera_t"), texto: T("sitio.viaje.g_fuera_x"), onReintentar: () => { location.hash = "#juntos"; } }
      : { titulo: T("sitio.gr.err_t"), texto: T("sitio.gr.err"), detalle: e && e.message ? e.message : String(e),
        onReintentar: () => { S.panel.replaceChildren(chatEsqueleto()); chatPrevia(S); } }));
  }
}

/** Con la respuesta previa, arma el chat dentro de su panel y actualiza el globito de sin leer. */
function chatLleno(S, r) {
  const url = `/api/grupos/${encodeURIComponent(S.id)}/chat`;
  S.miembros = r.miembros || []; S.hayAnteriores = !!r.anteriores; S.silenciado = !!r.silenciado; S.emojis = r.emojis || [];
  S.items = h("div", { class: "chat-items" });
  S.anteriores = h("div", { class: "chat-anteriores", hidden: "" });
  S.lista = h("div", { class: "chat-lista cb-lista", role: "log", "aria-live": "polite", "aria-label": T("sitio.chat.tab_chat"), tabindex: "0" }, S.anteriores, S.items);
  S.nuevos = h("button", { type: "button", class: "boton chico chat-nuevos", hidden: "", onclick: () => { S.nuevos.hidden = true; chatPintar(S, { abajo: true }); } }, T("sitio.chat.nuevos"));
  S.caja = DS.chatCaja({ miembros: () => S.miembros, etiquetaMenciones: T("sitio.chat.menciones"), max: r.max || 500, etiqueta: T("sitio.chat.escribir"), placeholder: T("sitio.chat.placeholder"), enviarTxt: T("sitio.chat.enviar"),
    foto: {
      adjuntar: T("sitio.chat.adjuntar"),
      quitar: T("sitio.chat.quitar_foto"),
      subiendo: T("sitio.chat.subiendo"),
      aviso: T("sitio.chat.foto_aviso"),
    },
    optimista: true,
    onEnviar: (texto, foto, vista) => {
      const p = chatPendienteCrear(S, texto, foto, vista);
      S.novedad = Date.now();
      chatPintar(S, { abajo: true });
      chatPendienteEnviar(S, p);
    } });
  const silenciar = S.silenciar = DS.boton("", { variante: "texto", chico: true, onclick: async () => {
    silenciar.disabled = true;
    try {
      const j = await chatPost(`${url}/silenciar`, { silenciado: S.silenciado ? "0" : "1" });
      S.silenciado = !!j.silenciado;
      textoSilencio();
      S.caja.aviso(T(S.silenciado ? "sitio.chat.silenciado_ok" : "sitio.chat.activado_ok"));   // in the composer's one-line slot
    } catch (e) { S.caja.error(chatTextoError(e, "sitio.chat.err_accion")); }
    silenciar.disabled = false;
  } });
  const textoSilencio = () => { silenciar.textContent = T(S.silenciado ? "sitio.chat.activar" : "sitio.chat.silenciar"); silenciar.setAttribute("aria-pressed", String(S.silenciado)); };
  textoSilencio();
  silenciar.hidden = S.M.panel !== "chat";
  S.M.cab.append(silenciar);
  S.anteriores.append(DS.boton(T("sitio.chat.anteriores"), { variante: "sec", chico: true, onclick: async (ev) => {
    const b = ev.currentTarget;
    b.disabled = true;
    try {
      const antes = Math.min(...S.msgs.map((m) => m.id));
      const mas = await grupoGet(`${url}?antes=${antes}`);
      if (!chatVivo(S)) return;
      const n = chatSumar(S, mas.mensajes || []);
      S.hayAnteriores = !!mas.anteriores && n > 0;
      chatPintar(S, { delta: true });
    } catch (e) { S.caja.error(T("sitio.chat.err_accion")); }
    b.disabled = false;
  } }));
  S.lista.addEventListener("scroll", () => {
    if (S.panel.hidden) return;
    S.alFondo = chatCerca(S);
    if (S.alFondo) { S.nuevos.hidden = true; if (S.visto < S.ultimo) { S.visto = S.ultimo; chatMarcar(S); } }
  }, { passive: true });
  S.panel.replaceChildren(h("section", { class: "chat ancha", id: "grupo-chat", "aria-label": T("sitio.chat.tab_chat") }, h("div", { class: "chat-caja" }, S.lista, S.nuevos), S.caja));
  S.listo = true;
  chatSumar(S, r.mensajes || []);
  S.cursor = S.ultimo;
  chatPintar(S, { abajo: true });
  // el globito de la pestaña: lo no leído que trae la previa (mensajes de persona ajenos tras lo leído); sin ese dato, lo que dice la lista en caché
  if (typeof r.leido === "number") {
    const n = S.msgs.filter((m) => m.tipo !== "auto" && !m.yo && !m.borrado && m.id > r.leido).length;
    const x = (grupoCache.lista || []).find((y) => String(y.id) === String(S.id));
    if (x && !chatALaVista(S)) { x.sin_leer = n; grupoLeidos.delete(String(S.id)); chatPonerGlobitos(); }
  }
  if (S.M.panel === "chat") chatMostrar(S);
}

/** El panel Chat pasó a la vista: se recuerda el scroll, se pide lo nuevo de inmediato (renueva la presencia), se marca leído y se sondea. */
function chatMostrar(S) {
  if (!S.listo) return;
  if (S.alFondo) chatBajar(S); else S.lista.scrollTop = S.top;
  if (S.alFondo) { S.nuevos.hidden = true; S.visto = S.ultimo; }
  chatMarcar(S);
  chatPedirYa();
}

