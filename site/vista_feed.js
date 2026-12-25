// Feed de actividades de Juntos y perfil de una persona (#juntos/persona/<id>): el servidor decide todo; aquí solo se pinta. Va después de vista_chat.js.
// ---- Feed de actividades de Juntos: lo que entrenan las personas con las que compartes un grupo (el servidor decide quién aparece) ----
const feedCache = { items: [], siguiente: null, emojis: [], listo: false, vuelo: null };
const feedAbiertas = new Set();

/** Manda (o quita) una reacción a una actividad y devuelve las reacciones nuevas. El CSRF va como campo de formulario, nunca en JSON. */
async function feedReaccionar(it, emoji) {
  const r = await fetchRed("/api/juntos/reaccionar", { method: "POST", headers: { Accept: "application/json" },
    body: new URLSearchParams({ csrf: $("app").dataset.csrf || "", dueno: String(it.usuario_id), clave: it.clave, emoji }) });
  if (!r.ok) throw await falloHttp(r);
  return (await r.json()).reacciones || {};
}

function feedCuando(fecha) {
  const hoy = new Date(); hoy.setHours(0, 0, 0, 0);
  const dias = Math.round((hoy - parseFecha(fecha)) / 864e5);
  return dias <= 0 ? T("sitio.gr.f.hoy") : dias === 1 ? T("sitio.gr.f.ayer") : dias < 7 ? T("sitio.gr.f.hace", { n: dias }) : fechaCorta(fecha);
}

function feedDetalle(it) {
  const d = it.detalle || {}, z = d.zonas, t = it.trote;
  const p = (txt) => h("p", {}, txt);
  return [
    it.fc_prom || d.fc_max ? p([it.fc_prom ? T("sitio.gr.f.fc", { v: it.fc_prom }) : null, d.fc_max ? T("sitio.gr.f.fcmax", { v: d.fc_max }) : null].filter(Boolean).join(" · ")) : null,
    d.kcal || d.desnivel_m ? p([d.kcal ? T("sitio.gr.f.kcal", { v: fmt(d.kcal, 0) }) : null, d.desnivel_m ? T("sitio.gr.f.desnivel", { v: d.desnivel_m }) : null].filter(Boolean).join(" · ")) : null,
    z ? p(T("sitio.gr.f.zonas", { bajo: fmt(z.bajo, 0), limbo: fmt(z.limbo, 0), alto: fmt(z.alto, 0) })) : null,
    t ? p(T("sitio.gr.f.trote", { pct: fmt(t.pct_trote, 0), t: fmt(t.trote_min, 0), c: fmt(t.camina_min, 0) })) : null,
    it.partes && it.partes.length > 1 ? p(T("sitio.gr.f.partes", { n: it.partes.length })) : null,
  ].filter(Boolean);
}

/** Comentarios de una actividad (texto plano: el panel los pinta como nodos de texto). Se bajan al abrir la fila la primera vez. */
function feedPostComentarios(url, campos) {
  return fetchRed(url, { method: "POST", headers: { Accept: "application/json" }, body: new URLSearchParams({ csrf: $("app").dataset.csrf || "", ...campos }) })
    .then(async (r) => {
      if (r.status === 429) throw new Error(T("sitio.gr.f.com_limite"));
      if (!r.ok) throw await falloHttp(r);
      return r.json();
    });
}

function feedComentarios(it, alCambiar) {
  let estado = { cargando: true, items: [], listo: false };
  const aItems = (r) => r.comentarios.map((c) => ({ id: c.id, texto: c.texto, puede_borrar: c.puede_borrar, puede_reportar: c.puede_reportar,
    nombre: c.mia ? T("sitio.gr.f.yo") : c.nombre || T("sitio.gr.f.alguien"), cuando: feedCuando(c.creado.slice(0, 10)) }));
  const recibir = (r) => { estado = { listo: true, items: aItems(r) }; it.comentarios = r.n; panel.pintar(estado); alCambiar(); };
  const panel = DS.panelComentarios({ max: 280, ayuda: T("sitio.gr.f.com_ayuda"), etiquetaCaja: T("sitio.gr.f.com_caja"), placeholder: T("sitio.gr.f.com_ph"),
    enviarTxt: T("sitio.gr.f.com_enviar"), borrarTxt: T("sitio.gr.f.com_borrar"), reportarTxt: T("sitio.mod.reportar"),
    onReportar: (c) => modReportar("comentario", c.id, () => { estado = { ...estado, items: estado.items.filter((x) => x.id !== c.id) }; it.comentarios = Math.max(0, (it.comentarios || 1) - 1); panel.pintar(estado); alCambiar(); }), vacio: T("sitio.gr.f.com_vacio"), cargandoTxt: T("sitio.gr.f.com_cargando"),
    onEnviar: async (texto) => recibir(await feedPostComentarios("/api/juntos/comentar", { dueno: String(it.usuario_id), clave: it.clave, texto })),
    onBorrar: async (c) => { try { recibir(await feedPostComentarios("/api/juntos/comentario/borrar", { id: String(c.id) })); } catch (e) { panel.pintar({ ...estado, error: e.message }); } } });
  panel.cargar = async () => {
    if (estado.listo) return;
    panel.pintar({ cargando: true });
    try { recibir(await grupoGet(`/api/juntos/comentarios?dueno=${it.usuario_id}&clave=${encodeURIComponent(it.clave)}`)); }
    catch (e) { panel.pintar({ error: T("sitio.gr.f.com_err"), items: [] }); }
  };
  panel.pintar(estado);
  return panel;
}

function feedFila(it, aviso, conPerfil = true) {
  const nombre = it.mia ? T("sitio.gr.f.yo") : it.nombre;
  const fila = h("div", { class: "reacciones" });
  let articulo = null;
  const panel = feedComentarios(it, () => repintar());
  const botonCom = () => DS.botonComentarios({ n: it.comentarios || 0, etiqueta: T(it.mia ? "sitio.gr.f.com_n_mio" : "sitio.gr.f.com_n", { n: it.comentarios || 0, tipo: it.tipo, nombre }),
    onclick: () => { const cab = articulo.querySelector(".act-cab"); if (cab.getAttribute("aria-expanded") !== "true") cab.click(); articulo.querySelector(".coments-caja").focus(); } });
  const repintar = (nuevo) => {
    fila.replaceChildren(...[...feedCache.emojis.filter((e) => it.reacciones[e]).map((e) => {
      const r = it.reacciones[e], quienes = r.quienes.join(", ");
      return DS.chipReaccion({ emoji: e, n: r.n, mia: r.mia, nueva: e === nuevo,
        etiqueta: r.mia ? T("sitio.gr.quitar", { emoji: e, quienes }) : T("sitio.gr.ver_quienes", { emoji: e, quienes }),
        onclick: r.mia ? () => enviar(e)
          : () => grupoDialogo(T("sitio.gr.quienes_t", { emoji: e }), [h("p", {}, T("sitio.gr.quienes", { emoji: e })), quienes ? h("p", {}, quienes) : null].filter(Boolean)) });
    }), it.mia ? null : DS.botonReaccion({ etiqueta: T("sitio.gr.f.reaccionar", { nombre: it.nombre }), onclick: elegir }), botonCom()].filter(Boolean));
  };
  const enviar = async (emoji) => {
    const antes = !!(it.reacciones[emoji] && it.reacciones[emoji].mia);
    const res = await accion(null, async () => { it.reacciones = await feedReaccionar(it, emoji); return true; }, { clave: `reaccion-${it.clave}`, exito: "", alFallar: () => true });
    if (res.ok) { aviso.replaceChildren(); repintar(antes ? null : emoji); return; }
    if (res.tipo !== "ocupado") aviso.replaceChildren(DS.aviso({ clase: "bad", simbolo: "!", texto: res.tipo === "offline" || res.tipo === "timeout" || res.tipo === "servidor" ? res.texto : T("sitio.gr.err_reaccion") }));
  };
  const elegir = () => {
    const d = grupoDialogo(T("sitio.gr.f.reaccionar", { nombre: it.nombre }), [DS.selectorReaccion({ emojis: feedCache.emojis, onElegir: (e) => { d.close(); enviar(e); } })]);
  };
  repintar();
  const iniciales = it.nombre.split(/\s+/).filter(Boolean).slice(0, 2).map((x) => x[0].toUpperCase()).join("") || "?";
  const resumen = [it.manual && !it.desde_app ? T("sitio.dia.a_mano") : null, it.km != null ? Tm("sitio.km_n", { n: fmt(U.dist(it.km), 1) }) : null, it.minutos ? T("sitio.min_n", { n: fmt(it.minutos, 0) }) : null].filter(Boolean).join(" · ");
  // own hand-logged row only: the shortest way to edit or delete it
  const editarEnlace = it.editar ? h("a", { class: "pers-ver", href: it.editar }, T("sitio.dia.editar")) : null;
  articulo = DS.filaActividad({ nombre, foto: it.foto, iniciales, color: it.usuario_id, cuando: feedCuando(it.fecha), emoji: it.emoji, tipo: it.tipo, resumen,
    esfuerzo: textoEsfuerzo(it), sesion: it.sesion ? T("sitio.gr.f.sesion", { sesion: it.sesion.nombre, n: it.sesion.n }) : null,
    detalle: [...feedDetalle(it), editarEnlace, conPerfil ? personaEnlace(it.usuario_id, it.nombre, it.mia) : null].filter(Boolean),
    alPersona: conPerfil ? () => { location.hash = `#juntos/persona/${it.usuario_id}`; } : null, reacciones: fila, comentarios: panel, abierto: feedAbiertas.has(it.clave), etiquetaAbrir: T(it.mia ? "sitio.gr.f.ver_mio" : "sitio.gr.f.ver", { tipo: it.tipo, nombre, cuando: feedCuando(it.fecha) }),
    onAlternar: (on) => { if (on) { feedAbiertas.add(it.clave); panel.cargar(); } else feedAbiertas.delete(it.clave); } });
  if (feedAbiertas.has(it.clave)) panel.cargar();
  return articulo;
}

// ---- Perfil de una persona dentro de Juntos (#juntos/persona/<id>): todo lo arma /api/juntos/persona/<id>; aquí solo se pinta ----
let personaVolver = "#juntos";
const personaEnlace = (id, nombre, mia = false) =>
  h("a", { class: "pers-ver", href: `#juntos/persona/${id}` }, mia ? T("sitio.gr.corr_ver_mio") : T("sitio.gr.p.ver", { nombre }));
const personaIniciales = (n) => n.split(/\s+/).filter(Boolean).slice(0, 2).map((x) => x[0].toUpperCase()).join("") || "?";
const personaLista = (partes) => (partes.length < 2 ? partes.join("") : `${partes.slice(0, -1).join(", ")} ${T("sitio.gr.p.y")} ${partes[partes.length - 1]}`);

function personaFaltan(f) {
  return personaLista(f.map((x) => (x.k === "facil" ? T(x.n === 1 ? "sitio.gr.p.f_facil_uno" : "sitio.gr.p.f_facil_n", { n: x.n }) : T(`sitio.gr.p.f_${x.k}`))));
}

/** Minutos o km de carrera por semana del perfil: todas las semanas (con ceros), la actual marcada; el selector solo cambia qué valor se pinta. */
function graficaPersona(semanas, periodos) {
  const caja = h("div", { class: "pers-graf" });
  const ops = periodos && periodos.length ? periodos : [4, 8, 12].map((n) => ({ n, todo: false }));
  let sel = ops.some((p) => p.n === 8 && !p.todo) ? 8 : ops[0].n, todo = false;   // altura fija: elegir solo cambia las barras
  const selector = h("div", {});
  const pintar = () => {
    const km = unidad === "km";
    const ven = ventanaSemanas(semanas, ops, sel, todo);
    caja.replaceChildren(DS.graficaBarras({ alto: 120, clases: ["s1"], etiqueta: Tn(km ? "sitio.gr.p.graf_km" : "sitio.gr.p.graf", ven.length),
      semanas: ven.map((w) => ({ inicio: w.inicio, actual: w.actual, valores: [(km ? w.km : w.minutos) || 0] })),
      texto: (w) => (km ? T("sitio.gr.p.graf_tip_km", { fecha: fechaCorta(w.inicio), km: fmt(U.dist(w.valores[0], 1), 1) }) : T("sitio.gr.p.graf_tip", { fecha: fechaCorta(w.inicio), min: fmt(w.valores[0], 0) })) }));
  };
  const pintarSel = () => selector.replaceChildren(DS.segmento({ etiqueta: T("sitio.prog.periodo"), modo: "grupo", activo: todo ? "todo" : sel,
    opciones: ops.map((p) => ({ id: p.todo ? "todo" : p.n, texto: p.todo ? T("sitio.prog.todo") : T("sitio.prog.n_sem", { n: p.n }) })),
    onCambio: (id) => { todo = id === "todo"; if (!todo) sel = Number(id); pintarSel(); pintar(); } }));
  REPINTAR_UNIDAD.push({ conectado: () => caja.isConnected, pintar });
  pintarSel();
  pintar();
  return h("div", {}, selectorUnidad(), selector, caja);
}

function pintarPersona(p) {
  const oculto = (clave) => h("p", { class: "pers-oculto" }, T(clave));
  const sec = (titulo, ...hijos) => DS.tarjeta({ titulo, clase: "pers-sec ancha" }, ...hijos.filter(Boolean));
  const nombre = p.mia ? T("sitio.gr.f.yo") : p.nombre;
  const enComun = p.grupos.map((g) => g.nombre).join(", ");
  const partes = [
    h("div", { class: "grupo-cab ancha" }, h("a", { href: personaVolver }, `← ${T("sitio.tab.grupo")}`)),
    DS.tarjeta({ clase: "ancha" }, DS.cabeceraPersona({ nombre: p.nombre, usuario: p.usuario, foto: p.foto, iniciales: personaIniciales(p.nombre), color: p.usuario_id,
      nivel: p.nivel ? T(`sitio.gr.p.nivel.${p.nivel}`) : null, grupos: p.mia ? T("sitio.gr.p.tus_grupos", { grupos: enComun }) : T("sitio.gr.p.en_comun", { grupos: enComun }) })),
  ];
  if (p.mia) {   // one's own profile: the way to the full list, then the notice of how others see it
    const verMias = DS.boton(T("sitio.ma.ver_mias"), { href: "#actividades" });
    if (ui().actividades_url) partes.push(h("div", { class: "acciones ancha" }, verMias));
    const ajustes = h("a", { href: "/ajustes#compartir" }, T("sitio.gr.p.asi_ajustes"));
    const texto = [T("sitio.gr.p.asi_a"), " ", ajustes];
    partes.push(DS.aviso({ clase: "ok", simbolo: "i", titulo: T("sitio.gr.p.asi_t"), texto, extra: "ancha" }));
  }
  if (!p.mia) partes.push(h("div", { class: "acciones ancha" }, DS.boton(T("sitio.mod.reportar_persona"), { variante: "texto", chico: true,
    onclick: () => modReportar("persona", p.usuario_id, () => { location.hash = personaVolver; }) }),
  DS.boton(T("sitio.mod.bloquear_persona"), { variante: "texto", chico: true, onclick: () => modBloquear(p.usuario_id, p.nombre, () => { location.hash = personaVolver; }) })));
  let semanaPos = partes.length + 1;   // las actividades van justo después de la semana
  if (p.pausa) partes.push(sec(T("sitio.gr.p.semana_t"), oculto(p.mia ? "sitio.gr.p.pausa_mia" : "sitio.gr.p.pausa")));
  else {
    // Esta semana contra el plan
    const s = p.semana;
    partes.push(sec(T("sitio.gr.p.semana_t"),
      s ? h("p", { class: "pers-dato" }, s.objetivo ? T("sitio.gr.p.min_de", { hechos: fmt(s.minutos, 0), meta: fmt(s.objetivo, 0) }) : T("sitio.gr.p.min_solo", { hechos: fmt(s.minutos, 0) })) : oculto("sitio.gr.p.sin_datos"),
      p.comparte.plan && s && s.objetivo ? h("p", { class: "pers-faltan" }, s.faltan.length ? T("sitio.gr.p.faltan", { lista: personaFaltan(s.faltan) }) : T("sitio.gr.p.al_dia")) : null,
      !p.comparte.plan ? oculto("sitio.gr.p.no_plan") : null));
    // El plan: el mismo bloque de la pestaña Plan (sin días de la semana: no los asignamos), con lo que su dueña comparte
    if (p.plan) partes.push(tarjetaPlan(p.plan, { titulo: p.plan.calendario_titulo || T("sitio.gr.p.plan_n", { n: p.plan.largo || (p.plan.semanas || []).length }), clase: "pers-sec ancha" }));
    // Progreso
    const pr = p.progreso;
    partes.push(sec(T("sitio.gr.p.prog_t"),
      pr && pr.semanas.length ? graficaPersona(pr.semanas, pr.periodos) : oculto("sitio.gr.p.sin_datos"),
      p.nivel ? h("p", { class: "pers-dato" }, T("sitio.gr.p.nivel_l", { nivel: T(`sitio.gr.p.nivel.${p.nivel}`) })) : null,
      pr && pr.racha !== null ? h("p", { class: "pers-dato" }, pr.racha > 0 ? `🔥 ${Tn("sitio.gr.racha", pr.racha)}` : T("sitio.gr.p.sin_racha")) : null,
      pr && pr.carreras ? (pr.carreras.length ? h("ul", { class: "pers-lista" }, pr.carreras.map((c) => h("li", {}, `🏁 ${c.distancia_km ? T("sitio.gr.p.carrera", { km: fmt(U.dist(c.distancia_km, 1), 1), fecha: fechaCorta(c.fecha) }) : T("sitio.gr.p.carrera_sola", { fecha: fechaCorta(c.fecha) })}`)))
        : h("p", { class: "pers-dato" }, T("sitio.gr.p.sin_carreras"))) : null));
    const lg = textoLogros(p.logros);   // solo lo que comparte (Python manda las claves permitidas)
    if (lg) partes.push(sec(T("sitio.lg.titulo"), h("p", { class: "pers-dato" }, lg)));
    // Actividades recientes (justo después de la semana; corridas de entrada, con selector Corridas | Todas si hay otras)
    let acts;
    if (p.actividades) {
      const lista = h("div", { class: "pers-acts" }), aviso = h("div", { "aria-live": "polite" });
      let siguiente = p.actividades.siguiente, solo = p.actividades.solo === "todas" ? "" : "run";
      if (!feedCache.emojis.length) feedCache.emojis = p.emojis || [];
      const mas = h("div", { class: "feed-mas" });
      const url = (antes) => `/api/juntos/feed?persona=${p.usuario_id}${solo ? `&solo=${solo}` : ""}${antes ? `&antes=${encodeURIComponent(antes)}` : ""}`;
      const pintarLista = (items) => lista.replaceChildren(aviso, ...items.map((it) => feedFila(it, aviso, false)),
        ...(items.length ? [] : [h("p", { class: "pers-oculto" }, T(solo ? "sitio.gr.p.sin_corr" : "sitio.gr.p.sin_act"))]));
      const pintarMas = () => mas.replaceChildren(...(siguiente ? [DS.boton(T("sitio.gr.feed_mas"), { variante: "sec", chico: true, onclick: async (e) => {
        e.currentTarget.disabled = true;
        try {
          const r = await grupoGet(url(siguiente));
          lista.append(...r.items.map((it) => feedFila(it, aviso, false)));
          siguiente = r.siguiente;
        } catch (err) { /* el botón se reactiva abajo */ }
        pintarMas();
      } })] : []));
      pintarLista(p.actividades.items);
      pintarMas();
      const selector = p.actividades.hay_otras ? DS.segmento({ etiqueta: T("sitio.gr.p.act_t"), modo: "grupo", clase: "pers-selector", activo: solo ? "run" : "todas",
        opciones: [{ id: "run", texto: T("sitio.gr.p.solo_corr") }, { id: "todas", texto: T("sitio.gr.p.todas") }],
        onCambio: async (id) => {
          solo = id === "run" ? "run" : "";
          try {
            const r = await grupoGet(url());
            siguiente = r.siguiente;
            pintarLista(r.items);
            pintarMas();
          } catch (err) { aviso.replaceChildren(DS.aviso({ clase: "bad", simbolo: "!", texto: T("sitio.gr.feed_err") })); }
        } }) : null;
      acts = h("section", { class: "juntos-feed ancha", "aria-label": T("sitio.gr.p.act_t") }, h("h3", {}, T("sitio.gr.p.act_t")), selector, lista, mas);
    } else acts = sec(T("sitio.gr.p.act_t"), oculto("sitio.gr.p.no_act"));
    partes.splice(semanaPos, 0, acts);
  }
  $("vista-grupo").replaceChildren(...partes.filter(Boolean));   // a null child would be painted as the text «null» (the «ya no eres tú» notice is null on other people's profiles)
}

async function cargarPersona(id) {
  const turno = ++personaTurno; ++grupoTurno;
  const raiz = $("vista-grupo");
  raiz.replaceChildren(DS.esqueletoPagina("persona", T("sitio.gr.p.cargando"), { pagina: true }));
  try {
    const p = await grupoGet(`/api/juntos/persona/${id}`);
    if (turno === personaTurno) DS.conFundido(raiz, () => pintarPersona(p));
  } catch (e) {
    if (turno !== personaTurno) return;
    const noEsta = e && /: 404$/.test(e.message || "");
    raiz.replaceChildren(noEsta ? DS.estadoVacio({ icono: "personas", titulo: T("sitio.gr.p.no_enc_t"), texto: T("sitio.gr.p.no_enc"), accion: { texto: T("sitio.tab.grupo"), href: "#juntos" } })
      : DS.errorCarga({ titulo: T("sitio.gr.err_t"), texto: T("sitio.gr.err"), detalle: e && e.message ? e.message : String(e), onReintentar: () => cargarPersona(id) }));
  }
}
let personaTurno = 0;
