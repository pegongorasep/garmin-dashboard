// Pestaña Juntos: grupos, feed y perfil de una persona (todo lo calcula la web; aquí solo se pinta).
// --- Grupo: la pestaña con la gente de tus grupos (todo lo calcula la web; aquí solo se pinta) ---
let grupoTurno = 0;   // descarta respuestas viejas si la persona cambia de ruta mientras carga
const NOV_EMOJI = { semana_completa: "🎉", record_distancia: "🏃", racha: "🔥", carrera_cerca: "🏁" };

const grupoGet = async (url) => {
  const r = await fetch(url, { headers: { Accept: "application/json" }, cache: "no-store" });
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
};

const grupoAbiertos = () => { try { return JSON.parse(localStorage.getItem("grupoAbiertos") || "{}"); } catch (e) { return {}; } };
const grupoGuardarAbierto = (clave, on) => {
  try { const a = grupoAbiertos(); if (on) a[clave] = 1; else delete a[clave]; localStorage.setItem("grupoAbiertos", JSON.stringify(a)); } catch (e) { /* sin almacenamiento: solo no se recuerda */ }
};

const grupoTiempo = (min) => {
  const hh = Math.floor(min / 60), mm = Math.round(min % 60);
  return hh && mm ? T("sitio.gr.t_hm", { h: hh, m: mm }) : hh ? T("sitio.gr.t_h", { h: hh }) : T("sitio.gr.t_m", { m: mm });
};

function grupoTextoNovedad(n, nombre) {
  const d = n.datos || {};
  if (n.tipo === "semana_completa") return d.total ? T("sitio.gr.nov.semana_completa", { nombre, n: d.n, total: d.total }) : T("sitio.gr.nov.semana_completa_sola", { nombre, n: d.n });
  if (n.tipo === "record_distancia") return T("sitio.gr.nov.record_distancia", { nombre, km: fmt(d.km, 1) });
  if (n.tipo === "racha") return T("sitio.gr.nov.racha", { nombre, semanas: d.semanas });
  if (n.tipo === "carrera_cerca") return d.dias === 0 ? T("sitio.gr.nov.carrera_hoy", { nombre }) : d.dias === 1 ? T("sitio.gr.nov.carrera_manana", { nombre }) : T("sitio.gr.nov.carrera_cerca", { nombre, dias: d.dias });
  return "";
}

function grupoDialogo(titulo, cuerpo) {
  const d = DS.dialogo({ titulo, cuerpo });
  d.addEventListener("close", () => d.remove());
  document.body.append(d);
  d.showModal();
  return d;
}

/** A dónde vuelve un «←» que apuntaba a la página del grupo: con Viajes (barra nueva) esa página ya no existe, es la tarjeta del grupo. */
const grupoRuta = (id) => (navViajes() ? `#viaje/g/${id}` : `#juntos/${id}`);

/** El viaje del grupo en su página. Con el viaje en Hoy (`ui.viajes_grupo`: en camino o recién llegado) va la misma tarjeta lineal con «Ver mapa
 *  completo ›»; si no está ahí (llegó hace tiempo) el servidor manda `g.viaje` {estado, ruta, sentido} y sale un renglón con el globo. Sin viaje
 *  o sin ruta: quien administra (`g.admin`) ve «Elegir ruta»; los demás, «Todavía no eligen ruta». En el sitio del coach, nada. */
function tarjetaViajeGrupo(g) {
  if (deCoach()) return null;
  const id = g.grupo.id, href = `#juntos/${id}/viaje`;
  const hoy = (ui().viajes_grupo || []).find((y) => y.grupo_id === id && viajeEnCurso(y));
  if (hoy) return tarjetaCamino({ ...hoy, corto: true });
  const v = g.viaje;
  if (v && ["en_camino", "llego"].includes(v.estado) && v.ruta) {
    const texto = T((v.estado === "llego" ? "sitio.viaje.g_tarjeta_llego" : "sitio.viaje.g_tarjeta_camino") + (v.sentido === "regreso" ? "_regreso" : ""), { ruta: v.ruta });
    return h("a", { class: "card viaje-hoy ancha", href, "aria-label": `${T("sitio.viaje.g_abrir")}: ${texto}` },
      DS.ico("globo"), h("span", { class: "vh-n vh-llego" }, texto));
  }
  if (g.admin) {
    return h("a", { class: "card viaje-hoy ancha", href, "aria-label": T("sitio.viaje.g_elegir") },
      DS.ico("globo"), h("span", { class: "vh-n" }, T("sitio.viaje.g_sin_ruta_admin")), h("span", { class: "vh-ver" }, T("sitio.viaje.g_elegir")));
  }
  return h("div", { class: "card viaje-hoy ancha" }, DS.ico("globo"), h("span", { class: "vh-n vh-llego" }, T("sitio.viaje.g_sin_ruta_otros")));
}

/** Las filas de «Últimas corridas y caminatas del grupo» (hasta 5, compactas: `g.corridas`, de quienes comparten sin pausa) y «Ver todas ›», sin tarjeta alrededor
 *  (la tarjeta de Viajes las mete en un desplegable). Sin corridas, null. */
function listaCorridasGrupo(g) {
  const c = g.corridas;
  if (!c || !c.items || !c.items.length) return null;
  const filas = c.items.map((it) => {
    const nombre = it.mia ? T("sitio.gr.f.yo") : it.nombre.split(/\s+/)[0];
    const camina = it.cat === "caminar", ritmo = camina ? null : (it.detalle || {}).ritmo_s;
    const partes = [nombre, camina ? T("sitio.gr.corr_caminata") : null, it.km != null ? T("sitio.km_n", { n: fmt(it.km, 1) }) : null, ritmo ? `${mmss(ritmo)} /km` : null, fechaCorta(it.fecha)].filter(Boolean);
    const iniciales = it.nombre.split(/\s+/).filter(Boolean).slice(0, 2).map((x) => x[0].toUpperCase()).join("") || "?";
    const av = DS.avatar({ iniciales, color: it.usuario_id, foto: it.foto });
    av.classList.add("sm");
    return h("li", {}, h("a", { class: "corr-fila", href: `#juntos/persona/${it.usuario_id}`, "aria-label": T("sitio.gr.corr_ver", { nombre }) }, av, h("span", { class: "corr-txt" }, partes.join(" · "))));
  });
  return [h("ul", { class: "corr-lista" }, filas), h("a", { class: "corr-todas", href: `#juntos/${g.grupo.id}/corridas` }, `${T("sitio.gr.corr_todas")} ›`)];
}

/** «Últimas corridas y caminatas del grupo» como tarjeta. Sin corridas, nada. */
function tarjetaCorridasGrupo(g) {
  const l = listaCorridasGrupo(g);
  return l && DS.tarjeta({ titulo: T("sitio.gr.corr_t"), clase: "ancha" }, ...l);
}

/** «Juntos llevan N km y T esta semana». */
const grupoTotalTexto = (g) => T("sitio.gr.juntos", { km: fmt(g.total.km, 1), tiempo: grupoTiempo(g.total.minutos) });

/** Los monitos grandes del grupo (`g.monitos`: quiénes y en qué orden lo decide Python). Tocar uno lo pone a bailar. El corredor se pide
 *  aparte (corredor.js); mientras llega, cada lugar ya tiene su tamaño, así que nada brinca. */
// caja angosta: brazos y brinco salen por fuera (overflow visible) para que la cara se vea más grande
const MONITO_CAJA = "-22 -76 44 82";
const MONITO_MIN = 46;   // lo menos que ocupa uno en la fila (px), sin el hueco
/** Cuántos monitos caben en una fila de `ancho` px con `hueco` px entre uno y otro (al menos 1, a lo más `n`). */
function monitosCaben(n, ancho, hueco) {
  return Math.max(1, Math.min(n, Math.floor((ancho + hueco) / (MONITO_MIN + hueco))));
}
/** Cuáles de `lista` se ven: los `cuantos` de menor `turno` (sin `turno`: los primeros), en el orden de la lista. -> arreglo de índices. */
function monitosElegidos(lista, cuantos) {
  const t = (q, i) => (typeof q.turno === "number" ? q.turno : i);
  const dentro = lista.map((q, i) => [t(q, i), i]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, cuantos).map((x) => x[1]);
  return dentro.sort((a, b) => a - b);
}
/** ¿Falta pulsar la marca «⋯» de tu monito? (una vez por teléfono, hasta el primer toque; nunca con «reducir movimiento»). */
function monitoMenuNuevo(quieto) {
  if (quieto) return false;
  try { return !localStorage.getItem("monito-menu-visto"); } catch (e) { return false; }
}
/** `todos` (tarjeta de Viajes al abrir al grupo): sin tarjeta ni «Corren juntos», TODOS en una cuadrícula que se acomoda en filas, en el orden de `orden` (Python),
 *  con sus dos líneas (`km`, `ses`: ya redactadas) bajo el nombre. No carga ni anima nada hasta que se llama `fila.abrir()` (al abrir el panel). */
function tarjetaMonitosGrupo(g, { todos = false } = {}) {
  const lista = todos ? [...(g.monitos || [])].sort((a, b) => (a.orden ?? 0) - (b.orden ?? 0)) : g.monitos || [];
  if (!lista.length) return null;
  const quieto = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const lugares = lista.map((q) => {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", MONITO_CAJA);
    svg.setAttribute("aria-hidden", "true");
    const nombre = q.yo ? T("sitio.gr.monito_tu") : q.nombre;
    const mio = !!q.yo && hayViaje();   // tu monito abre «Mi monito» (en la zona del viaje de este grupo); los de los demás bailan
    const boton = h("button", { type: "button", class: "gm-uno", hidden: "", "aria-label": mio ? T("sitio.monito.menu_etq") : T("sitio.gr.monito_baila", { nombre }), ...(mio ? { "aria-haspopup": "menu" } : {}) },
      svg, mio ? h("span", { class: "gm-mas" + (monitoMenuNuevo(quieto) ? " gm-pulso" : ""), "aria-hidden": "true" }, "⋯") : null, h("span", { class: "gm-n" }, nombre),
      todos ? h("span", { class: "gm-ls" }, q.km ? h("span", { class: "gm-l" + (q.ses ? "" : " gm-l-mu") }, q.km) : null, q.ses ? h("span", { class: "gm-l" }, q.ses) : null) : null);
    return { q, svg, boton, mono: null, baila: 0, llega: false, visible: false };
  });
  const bailar = (l) => {
    if (!l.mono || l.baila || l.llega || !l.visible) return;
    const ini = performance.now(), dura = quieto ? 900 : 1800;
    l.boton.classList.toggle("gm-baila", !quieto);
    const paso = (t) => {
      const ms = t - ini;
      if (ms >= dura) { l.mono.pose("quieto"); l.boton.classList.remove("gm-baila"); l.baila = 0; return; }
      // brazos arriba y abajo al ritmo: alterna «gana» y «festeja»; sin movimiento, solo «gana» quieto
      if (quieto) l.mono.pose("gana", 0); else l.mono.pose(Math.floor(ms / 225) % 2 ? "festeja" : "gana", ms / 90);
      l.baila = requestAnimationFrame(paso);
    };
    l.baila = requestAnimationFrame(paso);
  };
  const enViaje = (ui().viajes_grupo || []).find((x) => x.grupo_id === (g.grupo || {}).id), aMonito = `#monito${enViaje && enViaje.zona ? `/${enViaje.zona}` : ""}`;
  // tu monito abre un menú chico (Ver mi monito · Bailar); los de los demás bailan directo
  lugares.forEach((l) => l.boton.addEventListener("click", () => {
    if (!(l.q.yo && hayViaje())) { bailar(l); return; }
    const mas = l.boton.querySelector(".gm-mas");
    if (mas) mas.classList.remove("gm-pulso");
    try { localStorage.setItem("monito-menu-visto", "1"); } catch (e) { /* sin almacenamiento */ }
    DS.menuChico(l.boton, [{ texto: T("sitio.monito.menu_ver"), alElegir: () => { location.hash = aMonito; } }, { texto: T("sitio.monito.menu_bailar"), alElegir: () => bailar(l) }], { etiqueta: T("sitio.monito.menu_etq") });
  }));
  let listo = false, llego = false, cuantos = null;   // listo: corredor.js ya está; llego: ya corrieron a su lugar (una vez)
  // llegan corriendo desde la izquierda, uno tras otro, y se quedan parados (solo los que se ven)
  const llegar = () => {
    llego = true;
    const ini = performance.now(), sale = (l) => -(l.boton.offsetLeft + l.boton.offsetWidth + 8), ven = lugares.filter((l) => l.visible && l.mono);
    ven.forEach((l) => { l.llega = true; l.desde = sale(l); });
    const paso = (t) => {
      let falta = false;
      ven.forEach((l, i) => {
        if (!l.llega) return;
        if (!l.visible) { l.llega = false; l.svg.style.transform = ""; return; }   // se escondió corriendo
        const k = Math.min(1, Math.max(0, (t - ini - i * 130) / 750)), x = l.desde * Math.pow(1 - k, 2);
        l.svg.style.transform = k < 1 ? `translateX(${x.toFixed(1)}px)` : "";
        if (k < 1) { l.mono.pose("corre", (t - ini) / 70); falta = true; } else { l.mono.pose("quieto"); l.llega = false; }
      });
      if (falta) requestAnimationFrame(paso);
    };
    requestAnimationFrame(paso);
  };
  const ponMono = (l) => {   // el monito de un lugar que se ve (sin cargar ni animar los escondidos)
    if (l.mono || !listo) return;
    l.mono = CORREDOR.monito(l.svg, { foto: l.q.foto, reloj: l.q.reloj, viste: l.q.viste, color: "var(--" + "viaje-g" + l.q.color + ")" });
    l.mono.pose("quieto");
    if (!quieto && !llego) l.svg.style.transform = "translateX(-200vw)";   // fuera de la tarjeta hasta que se vea
  };
  /** Muestra los `n` que tocan; los demás quedan `hidden` (y si uno bailaba, se cancela). Solo actúa si cambió cuántos caben. */
  const mostrar = (n) => {
    if (n === cuantos) return;
    cuantos = n;
    const ven = new Set(monitosElegidos(lista, n));
    lugares.forEach((l, i) => {
      l.visible = ven.has(i);
      l.boton.hidden = !l.visible;
      if (!l.visible && l.baila) { cancelAnimationFrame(l.baila); l.baila = 0; l.boton.classList.remove("gm-baila"); if (l.mono) l.mono.pose("quieto"); }
      if (l.visible) ponMono(l);
    });
  };
  const fila = h("div", { class: "gm-fila" + (todos ? " gm-todos" : "") }, lugares.map((l) => l.boton));
  const hueco = () => parseFloat(getComputedStyle(fila).columnGap) || 8;
  // antes de conocer el ancho no se ven doce apretados: solo los 6 de menor turno
  mostrar(todos ? lista.length : Math.min(lista.length, 6));
  if (!todos && typeof ResizeObserver !== "undefined") {
    const mira = new ResizeObserver((cambios) => {
      if (!fila.isConnected) { mira.disconnect(); return; }
      const ancho = cambios[cambios.length - 1].contentRect.width;
      if (ancho > 0) mostrar(monitosCaben(lista.length, ancho, hueco()));
    });
    mira.observe(fila);
  }
  const liga = document.getElementById("dif-corredor-js"), cosas = document.getElementById("dif-vestuario-js");
  const cargar = () => Promise.resolve(typeof CORREDOR === "undefined" && cosas && typeof VESTUARIO === "undefined" ? pedirGuion(cosas).catch(() => null) : null)   // el vestuario va antes que el corredor
    .then(() => (typeof CORREDOR === "undefined" && liga ? pedirGuion(liga) : null)).then(() => {
    if (typeof CORREDOR === "undefined") return;
    listo = true;
    if (!todos && fila.clientWidth > 0) { cuantos = null; mostrar(monitosCaben(lista.length, fila.clientWidth, hueco())); }
    lugares.forEach(ponMono);
    if (quieto) return;
    if (!window.IntersectionObserver) return llegar();
    const ojo = new IntersectionObserver((vistas) => {
      if (vistas.some((v) => v.isIntersecting)) { ojo.disconnect(); llegar(); }
    }, { threshold: 0.5 });
    ojo.observe(fila);
  }).catch(() => {});
  if (todos) { let pedido = false; fila.abrir = () => { if (!pedido) { pedido = true; cargar(); } }; return fila; }
  cargar();
  return DS.tarjeta({ titulo: T("sitio.gr.monitos"), clase: "ancha" }, fila);
}

/** La tarjeta de una persona del grupo (`g` = /api/grupos/<id>, `m` = uno de `g.miembros`); la usan la página del grupo y la tarjeta de Viajes. */
function grupoTarjetaMiembro(g, m) {
  const catEmoji = (c) => (g.emoji_cat || {})[c] || (g.emoji_cat || {}).otra || "🤸";
  const t = m.tarjeta, clave = `${g.grupo.id}:${m.usuario_id}`;
  const pausa = t.estado === "pausa";
  const ins = g.insignias.filter((i) => i.usuario_ids.includes(m.usuario_id)).map((i) => T(`sitio.gr.ins.${i.clave}`));
  const partes = [];
  if (t.semana) {
    const s = t.semana;
    if (s.km > 0 || s.minutos > 0) partes.push(`🏃 ${T("sitio.gr.corrida", { km: fmt(s.km, 1), min: fmt(s.minutos, 0) })}`);
    for (const [c, n] of Object.entries(s.otras || {})) partes.push(`${catEmoji(c)} ${n}`);
  }
  const sp = t.sem_plan, letras = [0, 1, 2, 3, 4, 5, 6].map((i) => T(`sitio.gr.c.d${i}`));
  const semana = DS.semanaPlanTarjeta(pausa || !sp ? {} : {
    minutos: sp.objetivo ? T("sitio.gr.p.min_de", { hechos: fmt(sp.minutos, 0), meta: fmt(sp.objetivo, 0) }) : T("sitio.gr.p.min_solo", { hechos: fmt(sp.minutos, 0) }),
    faltan: !sp.objetivo ? "" : sp.faltan.length ? T("sitio.gr.p.faltan", { lista: personaFaltan(sp.faltan) }) : T("sitio.gr.c.completa"),
    completa: !!sp.objetivo && !sp.faltan.length });
  const cal = !pausa && t.cal && t.cal.length === 7 ? DS.miniSemana({ letras, etiqueta: T("sitio.gr.c.dias_aria", { n: t.dias_hechos || 0 }),
    celdas: t.cal.map((d) => ({ hecha: d.hecha, hoy: d.hoy, emoji: d.cats.length ? (d.cats[0] === "run" ? "🏃" : catEmoji(d.cats[0])) : null })) }) : DS.miniSemana({ letras });
  const detalle = [];
  if (t.plan && t.plan.n) {
    const p = t.progreso;
    detalle.push(h("p", {}, t.plan.total ? T("sitio.gr.semana_n", { n: t.plan.n, total: t.plan.total }) : T("sitio.gr.semana_sola", { n: t.plan.n })));
    if (t.plan.total) detalle.push(DS.barraFina({ pct: t.plan.pct || 0, etiqueta: T("sitio.gr.semana_n", { n: t.plan.n, total: t.plan.total }) }));
    if (p && !t.semana) detalle.push(h("p", {}, T("sitio.gr.progreso_aria", { hechas: p.hechas, total: p.total })));
  }
  if (t.adherencia !== null && t.adherencia !== undefined) detalle.push(h("p", {}, T("sitio.gr.adherencia", { pct: fmt(t.adherencia, 0) })));
  if (t.carrera) detalle.push(h("p", {}, t.meta || t.carrera.nombre ? T("sitio.gr.carrera", { nombre: t.carrera.nombre || t.meta, dias: t.carrera.dias }) : T("sitio.gr.carrera_sola", { dias: t.carrera.dias })));
  const racha = t.racha || 0;
  if (racha > 0) detalle.push(h("p", {}, `🔥 ${T("sitio.gr.racha", { n: racha })}`));
  if (t.ultima) detalle.push(h("p", {}, T("sitio.gr.ultima", { fecha: fechaCorta(t.ultima) })));
  const iniciales = m.nombre.split(/\s+/).filter(Boolean).slice(0, 2).map((x) => x[0].toUpperCase()).join("") || "?";
  return DS.tarjetaMiembro({ nombre: m.nombre, foto: m.foto, iniciales, color: m.usuario_id, insignias: ins,
    pct: !pausa && t.progreso && t.progreso.total ? t.progreso.pct : null,
    etiquetaAnillo: t.progreso ? T("sitio.gr.progreso_aria", { hechas: t.progreso.hechas, total: t.progreso.total }) : null,
    pausa: pausa ? T("sitio.gr.pausa") : null,
    linea: partes.length ? partes.join(" · ") : T(t.semana ? "sitio.gr.sin_actividad" : "sitio.gr.sin_datos"),
    dias: t.dias || [], etiquetaDias: T("sitio.gr.dias_aria", { n: t.dias_n || 0 }),
    semana, calendario: cal,
    detalle: [...detalle, personaEnlace(m.usuario_id, m.nombre)], alPersona: () => { location.hash = `#juntos/persona/${m.usuario_id}`; },
    abierto: !!grupoAbiertos()[clave], etiquetaAbrir: T("sitio.gr.detalle", { nombre: m.nombre }),
    onAlternar: (on) => grupoGuardarAbierto(clave, on) });
}

function pintarGrupo(g) {
  const nav = navViajes();
  const M = grupoMontar(g.grupo.id), huella = JSON.stringify([g, ui().viajes_grupo || null]);
  if (M.huella === huella) return;   // nada cambió: no se reconstruye (las animaciones y lo abierto siguen como están)
  M.huella = huella;
  M.titulo.textContent = g.grupo.nombre;
  M.adm.href = g.admin_url;
  M.adm.hidden = nav || M.panel === "chat";
  const porId = Object.fromEntries(g.miembros.map((m) => [m.usuario_id, m]));
  const tarjeta = (m) => grupoTarjetaMiembro(g, m);

  const nov = g.novedades.filter((n) => porId[n.usuario_id]);
  const total = h("p", { class: "grupo-total ancha" }, grupoTotalTexto(g));
  if (nav) {   // Viajes (V4): monitos, chat chiquito, mapa, «Esta semana», corridas y, al pie, los ajustes; las novedades ya salen en el chat como avisos
    const chico = deCoach() ? null : sencilloChatChico(g.grupo.id);
    M.panelGrupo.replaceChildren(...[tarjetaMonitosGrupo(g), chico, tarjetaViajeGrupo(g),
      h("h3", { class: "grupo-sec ancha" }, T("sitio.gr.esta_semana")), total, ...g.miembros.map(tarjeta), tarjetaCorridasGrupo(g),
      g.admin_url ? h("div", { class: "ancha grupo-pie" }, DS.boton(T("sitio.gr.ajustes_invitar"), { variante: "texto", chico: true, href: g.admin_url })) : null].filter(Boolean));
    if (chico) chico.llenar();
    return;
  }
  M.panelGrupo.replaceChildren(...[
    total,
    tarjetaMonitosGrupo(g),
    tarjetaViajeGrupo(g),
    tarjetaCorridasGrupo(g),
    nov.length ? DS.tarjeta({ titulo: T("sitio.gr.novedades"), clase: "ancha" }, h("ul", { class: "novedades" }, nov.map((n) => {
      const m = porId[n.usuario_id];
      return h("li", { class: "nov-fila" }, h("span", {}, `${NOV_EMOJI[n.tipo] || "•"} ${grupoTextoNovedad(n, m.nombre)}`));
    }))) : null,
    ...g.miembros.map(tarjeta)].filter(Boolean));
}

/** #juntos/<id>/viaje: Tu viaje del grupo. Todo lo arma el servidor; aquí se pide viaje.js (el mismo `cargarViaje` de Progreso) y se pinta. */
async function cargarViajeGrupo(id) {
  const turno = ++grupoTurno, raiz = $("vista-grupo");
  if (!(nGrupos() > 0)) { pintarSinGrupos(); return; }
  const nombreConocido = () => {
    const g = grupoCache.grupos[id], l = (grupoCache.lista || []).find((x) => String(x.id) === String(id));
    return g ? g.grupo.nombre : l ? l.nombre : null;
  };
  const csrf = ($("app") && $("app").dataset.csrf) || "";
  const pintar = async (mensaje) => {
    raiz.replaceChildren(DS.cargando(T("sitio.viaje.cargando"), { pagina: true }));
    try {
      await cargarViaje();
      const pedidos = [grupoGet(`/api/grupos/${encodeURIComponent(id)}/viaje`)];
      if (!nombreConocido()) pedidos.push(grupoBajar(id));
      const [d] = await Promise.all(pedidos);
      if (turno !== grupoTurno) return;
      const nombre = nombreConocido() || T("sitio.tab.grupo");
      const caja = h("div", { class: "ancha", id: "grupo-viaje" });
      raiz.replaceChildren(
        h("div", { class: "grupo-cab ancha" }, h("h2", {}, T("sitio.viaje.g_titulo", { grupo: nombre }))),
        h("div", { class: "ancha" }, DS.boton(`← ${nombre}`, { variante: "texto", chico: true, onclick: () => { location.hash = grupoRuta(id); } })),
        caja);
      VIAJE.pintarGrupo(caja, d, { csrf, url: `/api/grupos/${encodeURIComponent(id)}/viaje/elegir`, mensaje,
        alElegir: () => { delete grupoCache.grupos[id]; },   // la tarjeta de la página del grupo se vuelve a pedir
        recargar: (m) => { setTimeout(() => { if (turno === grupoTurno) pintar(m); }, 1200); } });
    } catch (e) {
      if (turno !== grupoTurno) return;
      const fuera = e && /: 404$/.test(e.message || "");
      raiz.replaceChildren(DS.errorCarga(fuera
        ? { titulo: T("sitio.viaje.g_fuera_t"), texto: T("sitio.viaje.g_fuera_x"), onReintentar: () => { location.hash = "#juntos"; } }
        : { titulo: T("sitio.viaje.g_error_t"), texto: T("sitio.viaje.error_x"), onReintentar: () => pintar() }));
    }
  };
  pintar();
}

/** #juntos/<id>/corridas: todas las corridas del grupo (el feed con `grupo` y `solo=run`), con «Ver más». */
async function cargarCorridasGrupo(id) {
  const turno = ++grupoTurno, raiz = $("vista-grupo");
  if (!(nGrupos() > 0)) { pintarSinGrupos(); return; }
  raiz.replaceChildren(DS.cargando(T("sitio.gr.cargando"), { pagina: true }));
  const url = (antes) => `/api/juntos/feed?grupo=${encodeURIComponent(id)}&solo=run_walk${antes ? `&antes=${encodeURIComponent(antes)}` : ""}`;
  try {
    const nombreConocido = () => {
      const g = grupoCache.grupos[id], l = (grupoCache.lista || []).find((x) => String(x.id) === String(id));
      return g ? g.grupo.nombre : l ? l.nombre : null;
    };
    const [r] = await Promise.all([grupoGet(url()), nombreConocido() ? null : grupoGet("/api/grupos").then((l) => { grupoCache.lista = l; }).catch(() => {})]);
    const nombre = nombreConocido() || T("sitio.tab.grupo");
    if (turno !== grupoTurno) return;
    if (!feedCache.emojis.length) feedCache.emojis = r.emojis || [];
    const lista = h("div", { class: "pers-acts" }), aviso = h("div", { "aria-live": "polite" }), mas = h("div", { class: "feed-mas" });
    let siguiente = r.siguiente;
    const pintarMas = () => mas.replaceChildren(...(siguiente ? [DS.boton(T("sitio.gr.feed_mas"), { variante: "sec", chico: true, onclick: async (e) => {
      e.currentTarget.disabled = true;
      try {
        const m = await grupoGet(url(siguiente));
        lista.append(...m.items.map((it) => feedFila(it, aviso)));
        siguiente = m.siguiente;
      } catch (err) { /* el botón se reactiva abajo */ }
      pintarMas();
    } })] : []));
    lista.append(aviso, ...r.items.map((it) => feedFila(it, aviso)));
    if (!r.items.length) lista.append(h("p", { class: "pers-oculto" }, T("sitio.gr.corr_vacio")));
    pintarMas();
    raiz.replaceChildren(
      h("div", { class: "grupo-cab ancha" }, h("h2", {}, T("sitio.gr.corr_t"))),
      h("div", { class: "ancha" }, DS.boton(`← ${nombre}`, { variante: "texto", chico: true, onclick: () => { location.hash = grupoRuta(id); } })),
      h("section", { class: "juntos-feed ancha", "aria-label": T("sitio.gr.corr_t") }, lista, mas));
    DS.animar.unaVez();
  } catch (e) {
    if (turno !== grupoTurno) return;
    const fuera = e && /: 404$/.test(e.message || "");
    raiz.replaceChildren(DS.errorCarga(fuera
      ? { titulo: T("sitio.viaje.g_fuera_t"), texto: T("sitio.viaje.g_fuera_x"), onReintentar: () => { location.hash = "#juntos"; } }
      : { titulo: T("sitio.gr.err_t"), texto: T("sitio.gr.err"), detalle: e && e.message ? e.message : String(e), onReintentar: () => cargarCorridasGrupo(id) }));
  }
}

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

/** Grupo | Chat bajo el encabezado del grupo; la pestaña Chat lleva el globito de sin leer (su lugar siempre está reservado). El coach no ve el chat.
 *  Tocar una pestaña solo cambia de panel (`grupoVerPanel`) y el hash, sin pedir nada. */
function grupoSegmento(M, activo) {
  if (deCoach() || navViajes()) return null;   // en Viajes el chat es un chiquito en la página y una pantalla completa aparte
  const caja = DS.segmento({ etiqueta: T("sitio.chat.tabs_aria"), activo, clase: "dos",
    opciones: [{ id: "grupo", texto: T("sitio.chat.tab_grupo") }, { id: "chat", texto: T("sitio.chat.tab_chat") }],
    onCambio: (op) => { grupoVerPanel(M, op); location.hash = op === "chat" ? `#juntos/${M.id}/chat` : `#juntos/${M.id}`; } });
  const n = chatSinLeer(M.id);
  caja.querySelector('[data-id="chat"]').append(DS.globito({ n, etiqueta: T("sitio.chat.sin_leer", { n }), grupo: M.id }));
  return caja;
}

// ---- La página del grupo: encabezado fijo y dos paneles (Grupo | Chat) montados una sola vez; cambiar de pestaña solo alterna `hidden` ----
let grupoMontado = null;   // {id, cab, titulo, adm, seg, panelGrupo, panelChat, panel, huella, S}
const grupoMontadoVivo = (id) => !!grupoMontado && String(grupoMontado.id) === String(id) && grupoMontado.cab.isConnected && $("vista-grupo").contains(grupoMontado.cab);
/** El panel que pide la ruta: «#juntos/<id>/chat» es Chat (menos para el coach, que no tiene chat); todo lo demás, Grupo. */
const grupoPanelDeHash = () => (!deCoach() && /^#juntos\/\d+\/chat$/.test(location.hash.split("?")[0]) ? "chat" : "grupo");

function grupoNombreConocido(id) {
  const g = grupoCache.grupos[id], l = (grupoCache.lista || []).find((x) => String(x.id) === String(id));
  return g ? g.grupo.nombre : l ? l.nombre : "";
}

let chatVolver = "#viaje";   // de dónde se abrió el chat completo (lo fija mostrarVista): Viajes o el grupo
/** El renglón «←» de arriba. Con Viajes: «← Viajes» en el grupo y «← <grupo>» (o «← Viajes») en el chat completo; si no, «Todos mis grupos». */
function grupoPonerAtras(M, panel) {
  let texto = T(enViajes() ? "sitio.sencillo.volver" : "sitio.gr.todos"), destino = "#juntos";
  if (navViajes()) {
    const alGrupo = panel === "chat" && chatVolver === `#viaje/g/${M.id}`;
    texto = `← ${alGrupo ? grupoNombreConocido(M.id) || T("sitio.tab.grupo") : T("sitio.viajes.volver")}`;
    destino = panel === "chat" ? chatVolver : "#viaje";
  }
  M.atras.replaceChildren(DS.boton(texto, { variante: "texto", chico: true, onclick: () => { location.hash = destino; } }));
}

/** Monta (o devuelve, si ya está a la vista) la página de ese grupo: encabezado, «Todos», pestañas y los dos paneles; pide el chat en segundo plano. */
function grupoMontar(id) {
  if (grupoMontadoVivo(id)) return grupoMontado;
  const raiz = $("vista-grupo");
  chatParar();
  const M = { id, panel: "grupo", huella: "", S: null };
  M.titulo = h("h2", {}, grupoNombreConocido(id));
  M.adm = h("a", { href: "#juntos" }, T("sitio.gr.administrar"));
  M.cab = h("div", { class: "grupo-cab grupo-cab-fija ancha" }, M.titulo, M.adm);
  M.seg = grupoSegmento(M, "grupo");
  M.panelGrupo = h("div", { class: "grupo-panel" });
  M.panelChat = deCoach() ? null : h("div", { class: "grupo-panel chat", hidden: "" });
  M.atras = h("div", { class: "ancha grupo-todos" });
  grupoPonerAtras(M, "grupo");
  raiz.replaceChildren(...[M.cab, M.atras,
    M.seg ? h("div", { class: "ancha" }, M.seg) : null, M.panelGrupo, M.panelChat].filter(Boolean));
  grupoMontado = M;
  if (M.panelChat) { M.S = chatCrear(M); chatPrevia(M.S); }
  return M;
}

/** Muestra un panel (sin pedir ni reconstruir nada): alterna `hidden`, marca la pestaña y arranca o detiene el sondeo del chat. */
function grupoVerPanel(M, panel) {
  if (!M.panelChat) panel = "grupo";
  const S = M.S;
  if (S && M.panel === "chat" && panel !== "chat") { S.alFondo = chatCerca(S); S.top = S.lista ? S.lista.scrollTop : 0; clearTimeout(S.timer); chatFuera(S); }   // se recuerda dónde iba
  M.panel = panel;
  M.panelGrupo.hidden = panel !== "grupo";
  if (M.panelChat) M.panelChat.hidden = panel !== "chat";
  M.adm.hidden = navViajes() || panel === "chat" || !M.huella;
  if (navViajes()) grupoPonerAtras(M, panel);
  if (S && S.silenciar) S.silenciar.hidden = panel !== "chat";
  if (M.seg) M.seg.querySelectorAll("button").forEach((b) => { const on = b.dataset.id === panel; b.setAttribute("aria-selected", String(on)); b.tabIndex = on ? 0 : -1; });
  if (S && panel === "chat") chatMostrar(S);
  if (panel === "chat" && window.usoPantalla) window.usoPantalla("chat");
}

let chatS = null;   // el chat a la vista (null si no hay): su estado, su temporizador y sus nodos
const chatFecha = (iso) => new Date(/Z$|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`);   // el servidor manda UTC sin zona
const chatClaveDia = (f) => `${f.getFullYear()}-${f.getMonth()}-${f.getDate()}`;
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
async function chatPost(url, campos, extra = {}) {
  const r = await fetch(url, { method: "POST", headers: { Accept: "application/json" }, ...extra, body: new URLSearchParams({ csrf: chatCsrf(), ...campos }) });
  let j = null;
  try { j = await r.json(); } catch (e) { /* sin cuerpo */ }
  if (!r.ok) { const e = new Error((j && j.error) || ""); e.status = r.status; throw e; }
  return j;
}
const chatTextoError = (e, clave) => (e && e.status && e.message ? e.message : T(clave));

/** ¿La lista va pegada al final? Con el panel escondido no se puede medir: vale lo último que se midió (`alFondo`). */
const chatCerca = (S) => (!S.lista || S.panel.hidden || !S.lista.clientHeight ? S.alFondo !== false : S.lista.scrollHeight - S.lista.scrollTop - S.lista.clientHeight < 80);

/** Los nodos de la lista: separadores de día, avisos automáticos y burbujas (consecutivos del mismo autor y día: nombre y foto una sola vez). */
function chatNodos(S) {
  const out = [];
  let prev = null, diaPrev = null;
  for (const m of S.msgs) {
    const f = chatFecha(m.creado), dia = chatClaveDia(f);
    if (dia !== diaPrev) { out.push(DS.chatDia(chatDiaTexto(f))); diaPrev = dia; prev = null; }
    if (m.tipo === "auto") { out.push(DS.chatAuto({ texto: m.texto, href: m.url })); prev = null; continue; }
    const nombre = m.autor ? m.autor.nombre : "";
    const mismo = !!(prev && !prev.borrado && !m.borrado && (m.yo ? prev.yo : !prev.yo && prev.autor && m.autor && prev.autor.id === m.autor.id));
    out.push(DS.burbujaChat({ yo: m.yo, borrado: m.borrado, textoBorrado: T("sitio.chat.borrado"), nombre, foto: m.autor && m.autor.foto,
      iniciales: chatIniciales(nombre), color: m.autor ? m.autor.id : 0,
      mostrarAutor: !mismo, texto: m.texto, hora: chatHora(f), reacciones: m.reacciones || [],
      etiquetaChip: (r) => T("sitio.chat.reaccion_aria", { emoji: r.emoji, n: r.n }), etiquetaMenu: T("sitio.chat.opciones", { nombre: m.yo ? T("sitio.gr.f.yo") : nombre }),
      onChip: m.yo ? null : (emoji) => chatReaccionar(S, m, emoji), onMenu: () => chatMenu(S, m) }));
    prev = m;
  }
  return out;
}

/** Repinta la lista. `abajo`: baja al final; `delta`: se agregaron anteriores arriba (el scroll no salta); si no, se queda donde estaba. */
function chatPintar(S, { abajo = false, delta = false } = {}) {
  const oculto = S.panel.hidden, alto = S.lista.scrollHeight, top = S.lista.scrollTop;
  S.items.replaceChildren(...(S.msgs.length ? chatNodos(S)
    : [DS.estadoVacio({ arte: ARTE.personas({ libres: true }), titulo: T("sitio.chat.vacio_t"), texto: T("sitio.chat.vacio_x") })]));
  S.anteriores.hidden = !S.hayAnteriores;
  if (oculto) { if (abajo) S.alFondo = true; }   // sin medidas: al mostrar el panel se baja o se vuelve a donde iba (`chatMostrar`)
  else if (abajo) { S.lista.scrollTop = S.lista.scrollHeight; S.alFondo = true; }
  else S.lista.scrollTop = delta ? top + (S.lista.scrollHeight - alto) : top;
  if (abajo || chatCerca(S)) { S.nuevos.hidden = true; S.visto = S.ultimo; }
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

/** Suma mensajes (sin repetir) y devuelve cuántos eran nuevos. */
function chatSumar(S, nuevos) {
  const ya = new Set(S.msgs.map((m) => m.id));
  const de = nuevos.filter((m) => !ya.has(m.id));
  if (!de.length) return 0;
  S.msgs = [...S.msgs, ...de].sort((a, b) => a.id - b.id);
  S.ultimo = Math.max(S.ultimo, ...S.msgs.map((m) => m.id));
  return de.length;
}

async function chatReaccionar(S, m, emoji) {
  try {
    const nuevo = await chatPost(`/api/grupos/${encodeURIComponent(S.id)}/chat/${m.id}/reaccion`, { emoji });
    if (!chatVivo(S)) return;
    const i = S.msgs.findIndex((x) => x.id === m.id);
    if (i >= 0) S.msgs[i] = nuevo;
    chatPintar(S);
  } catch (e) { S.caja.error(chatTextoError(e, "sitio.chat.err_accion")); }
}

async function chatBorrar(S, m) {
  try {
    await chatPost(`/api/grupos/${encodeURIComponent(S.id)}/chat/${m.id}/borrar`, {});
    if (!chatVivo(S)) return;
    const i = S.msgs.findIndex((x) => x.id === m.id);
    if (i >= 0) S.msgs[i] = { ...S.msgs[i], texto: null, borrado: true, reacciones: [], puede_borrar: false };
    chatPintar(S);
  } catch (e) { S.caja.error(chatTextoError(e, "sitio.chat.err_accion")); }
}

/** El menú de un mensaje: los emojis y, si se puede, «Borrar» (que pide confirmar). Es un diálogo del sistema de diseño: no se corta en el borde de la lista. */
function chatMenu(S, m) {
  const cuerpo = m.yo ? [] : [DS.selectorReaccion({ emojis: S.emojis, onElegir: (e) => { d.close(); chatReaccionar(S, m, e); } })];
  if (m.puede_borrar) cuerpo.push(DS.boton(T("sitio.chat.borrar"), { variante: "sec", onclick: () => { d.close(); chatConfirmarBorrar(S, m); } }));
  if (!cuerpo.length) return;
  const d = grupoDialogo(T("sitio.chat.reaccionar"), h("div", { class: "cb-menu" }, cuerpo));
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
    const r = await grupoGet(`/api/grupos/${encodeURIComponent(S.id)}/chat?despues=${S.ultimo}`);
    if (!chatVivo(S)) return;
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
  const S = { id: M.id, M, panel: M.panelChat, msgs: [], ultimo: 0, leido: 0, visto: 0, hayAnteriores: false, silenciado: false, emojis: [],
    novedad: Date.now(), vuelo: false, timer: 0, listo: false, alFondo: true, top: 0, silenciar: null };
  chatS = S;
  S.panel.replaceChildren(DS.cargando(T("sitio.gr.cargando")));   // el «cargando» vive solo dentro del panel Chat
  return S;
}

/** La petición previa: se pide al montar la página, en segundo plano. `previa=1`: no cuenta como presencia (no toca `visto`). */
async function chatPrevia(S) {
  try {
    const r = await grupoGet(`/api/grupos/${encodeURIComponent(S.id)}/chat?previa=1`);
    if (!chatVivo(S)) return;
    chatLleno(S, r);
  } catch (e) {
    if (!chatVivo(S)) return;
    const fuera = e && /: 404$/.test(e.message || "");
    S.panel.replaceChildren(DS.errorCarga(fuera
      ? { titulo: T("sitio.viaje.g_fuera_t"), texto: T("sitio.viaje.g_fuera_x"), onReintentar: () => { location.hash = "#juntos"; } }
      : { titulo: T("sitio.gr.err_t"), texto: T("sitio.gr.err"), detalle: e && e.message ? e.message : String(e),
        onReintentar: () => { S.panel.replaceChildren(DS.cargando(T("sitio.gr.cargando"))); chatPrevia(S); } }));
  }
}

/** Con la respuesta previa, arma el chat dentro de su panel y actualiza el globito de sin leer. */
function chatLleno(S, r) {
  const url = `/api/grupos/${encodeURIComponent(S.id)}/chat`;
  S.hayAnteriores = !!r.anteriores; S.silenciado = !!r.silenciado; S.emojis = r.emojis || [];
  S.items = h("div", { class: "chat-items" });
  S.anteriores = h("div", { class: "chat-anteriores", hidden: "" });
  S.lista = h("div", { class: "chat-lista cb-lista", role: "log", "aria-live": "polite", "aria-label": T("sitio.chat.tab_chat"), tabindex: "0" }, S.anteriores, S.items);
  S.nuevos = h("button", { type: "button", class: "boton chico chat-nuevos", hidden: "", onclick: () => { S.nuevos.hidden = true; chatPintar(S, { abajo: true }); } }, T("sitio.chat.nuevos"));
  S.caja = DS.chatCaja({ max: r.max || 500, etiqueta: T("sitio.chat.escribir"), placeholder: T("sitio.chat.placeholder"), enviarTxt: T("sitio.chat.enviar"),
    onEnviar: async (texto) => {
      try {
        const m = await chatPost(url, { texto });
        chatSumar(S, [m]);
        S.novedad = Date.now();
        if (chatVivo(S)) chatPintar(S, { abajo: true });
      } catch (e) { throw new Error(chatTextoError(e, "sitio.chat.err_envio")); }
    } });
  const silenciar = S.silenciar = DS.boton("", { variante: "texto", chico: true, onclick: async () => {
    silenciar.disabled = true;
    try {
      const j = await chatPost(`${url}/silenciar`, { silenciado: S.silenciado ? "0" : "1" });
      S.silenciado = !!j.silenciado;
      textoSilencio();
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
  S.lista.scrollTop = S.alFondo ? S.lista.scrollHeight : S.top;
  if (S.alFondo) { S.nuevos.hidden = true; S.visto = S.ultimo; }
  chatMarcar(S);
  chatPedirYa();
}


// ---- Feed de actividades de Juntos: lo que entrenan las personas con las que compartes un grupo (el servidor decide quién aparece) ----
const feedCache = { items: [], siguiente: null, emojis: [], listo: false, vuelo: null };
const feedAbiertas = new Set();

/** Manda (o quita) una reacción a una actividad y devuelve las reacciones nuevas. El CSRF va como campo de formulario, nunca en JSON. */
async function feedReaccionar(it, emoji) {
  const r = await fetch("/api/juntos/reaccionar", { method: "POST", headers: { Accept: "application/json" },
    body: new URLSearchParams({ csrf: $("app").dataset.csrf || "", dueno: String(it.usuario_id), clave: it.clave, emoji }) });
  if (!r.ok) throw new Error(String(r.status));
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
  return fetch(url, { method: "POST", headers: { Accept: "application/json" }, body: new URLSearchParams({ csrf: $("app").dataset.csrf || "", ...campos }) })
    .then(async (r) => {
      if (r.status === 429) throw new Error(T("sitio.gr.f.com_limite"));
      if (!r.ok) throw new Error(T("sitio.gr.f.com_err"));
      return r.json();
    });
}

function feedComentarios(it, alCambiar) {
  let estado = { cargando: true, items: [], listo: false };
  const aItems = (r) => r.comentarios.map((c) => ({ id: c.id, texto: c.texto, puede_borrar: c.puede_borrar,
    nombre: c.mia ? T("sitio.gr.f.yo") : c.nombre || T("sitio.gr.f.alguien"), cuando: feedCuando(c.creado.slice(0, 10)) }));
  const recibir = (r) => { estado = { listo: true, items: aItems(r) }; it.comentarios = r.n; panel.pintar(estado); alCambiar(); };
  const panel = DS.panelComentarios({ max: 280, ayuda: T("sitio.gr.f.com_ayuda"), etiquetaCaja: T("sitio.gr.f.com_caja"), placeholder: T("sitio.gr.f.com_ph"),
    enviarTxt: T("sitio.gr.f.com_enviar"), borrarTxt: T("sitio.gr.f.com_borrar"), vacio: T("sitio.gr.f.com_vacio"), cargandoTxt: T("sitio.gr.f.com_cargando"),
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
  const botonCom = () => DS.botonComentarios({ n: it.comentarios || 0, etiqueta: T("sitio.gr.f.com_n", { n: it.comentarios || 0, tipo: it.tipo, nombre }),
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
    try {
      const antes = !!(it.reacciones[emoji] && it.reacciones[emoji].mia);
      it.reacciones = await feedReaccionar(it, emoji);
      aviso.replaceChildren();
      repintar(antes ? null : emoji);
    } catch (e) { aviso.replaceChildren(DS.aviso({ clase: "bad", simbolo: "!", texto: T("sitio.gr.err_reaccion") })); }
  };
  const elegir = () => {
    const d = grupoDialogo(T("sitio.gr.f.reaccionar", { nombre: it.nombre }), [DS.selectorReaccion({ emojis: feedCache.emojis, onElegir: (e) => { d.close(); enviar(e); } })]);
  };
  repintar();
  const iniciales = it.nombre.split(/\s+/).filter(Boolean).slice(0, 2).map((x) => x[0].toUpperCase()).join("") || "?";
  const resumen = [it.manual ? T("sitio.dia.a_mano") : null, it.km != null ? T("sitio.km_n", { n: fmt(it.km, 1) }) : null, it.minutos ? T("sitio.min_n", { n: fmt(it.minutos, 0) }) : null].filter(Boolean).join(" · ");
  articulo = DS.filaActividad({ nombre, foto: it.foto, iniciales, color: it.usuario_id, cuando: feedCuando(it.fecha), emoji: it.emoji, tipo: it.tipo, resumen,
    esfuerzo: textoEsfuerzo(it), sesion: it.sesion ? T("sitio.gr.f.sesion", { sesion: it.sesion.nombre, n: it.sesion.n }) : null,
    detalle: [...feedDetalle(it), conPerfil ? personaEnlace(it.usuario_id, it.mia ? T("sitio.gr.f.yo") : it.nombre) : null].filter(Boolean),
    alPersona: conPerfil ? () => { location.hash = `#juntos/persona/${it.usuario_id}`; } : null, reacciones: fila, comentarios: panel, abierto: feedAbiertas.has(it.clave), etiquetaAbrir: T("sitio.gr.f.ver", { tipo: it.tipo, nombre }),
    onAlternar: (on) => { if (on) { feedAbiertas.add(it.clave); panel.cargar(); } else feedAbiertas.delete(it.clave); } });
  if (feedAbiertas.has(it.clave)) panel.cargar();
  return articulo;
}

function pintarFeed(sec, error) {
  const f = feedCache, aviso = h("div", { "aria-live": "polite" });
  const mas = f.siguiente ? h("div", { class: "feed-mas" }, DS.boton(T("sitio.gr.feed_mas"), { variante: "sec", chico: true, onclick: (e) => feedMas(sec, e.currentTarget) })) : null;
  const cuerpo = f.items.length ? [aviso, ...f.items.map((it) => feedFila(it, aviso)), mas]
    : f.listo ? [DS.tarjeta({}, DS.estadoVacio({ arte: ARTE.personas(), titulo: T("sitio.gr.feed_vacio_t"), texto: T("sitio.gr.feed_vacio"), unaVez: "grupos",
      accion: { texto: T("sitio.gr.feed_vacio_acc"), href: ((ui().vacios || {}).grupos || {}).invitar || "/grupos" } }))]
    : error ? [DS.errorCarga({ titulo: T("sitio.gr.err_t"), texto: T("sitio.gr.feed_err"), detalle: error, onReintentar: () => feedRefrescar() })]
    : [DS.cargando(T("sitio.gr.cargando"))];
  sec.replaceChildren(h("h3", {}, sec.dataset.titulo || T("sitio.gr.feed")), ...cuerpo.filter(Boolean));
  if (sec.isConnected) DS.animar.unaVez();   // el feed llega tarde; con la sección aún suelta, lo que está en la página es lo viejo y gastaría la animación
}

const feedSeccion = () => document.querySelector("#app .juntos-feed");   // en Juntos o en la pantalla del modo sencillo

async function feedMas(sec, boton) {
  boton.disabled = true;
  try {
    const r = await grupoGet(`/api/juntos/feed?antes=${encodeURIComponent(feedCache.siguiente)}`);
    const claves = new Set(feedCache.items.map((x) => x.clave));
    feedCache.items.push(...r.items.filter((x) => !claves.has(x.clave)));
    feedCache.siguiente = r.siguiente;
  } catch (e) { boton.disabled = false; return; }
  const actual = feedSeccion();
  if (actual) pintarFeed(actual);
}

/** Baja la primera página y repinta solo si cambió algo (así no se pierde lo abierto ni se salta la pantalla). */
function feedRefrescar() {
  if (feedCache.vuelo) return;
  feedCache.vuelo = grupoGet("/api/juntos/feed").then((r) => {
    const antes = JSON.stringify([feedCache.items.slice(0, r.items.length), feedCache.listo]);
    const igual = feedCache.listo && antes === JSON.stringify([r.items, true]);
    feedCache.emojis = r.emojis;
    if (!igual) { feedCache.items = r.items; feedCache.siguiente = r.siguiente; }
    feedCache.listo = true;
    const sec = feedSeccion();
    if (sec && !igual) pintarFeed(sec);
  }).catch((e) => { const sec = feedSeccion(); if (sec && !feedCache.listo) pintarFeed(sec, e && e.message ? e.message : String(e)); })
    .finally(() => { feedCache.vuelo = null; });
}

/** Los circulitos de un grupo (`x.cabezas`, lo decide el servidor: máximo 3, el propio primero y encima). Solo adorno, sin nombres; el
 *  hueco mide siempre lo de tres, para que los nombres queden alineados. */
function grupoCabezas(cabezas) {
  return h("span", { class: "gf-cabezas", "aria-hidden": "true" }, (cabezas || []).slice(0, 3).map((c) =>
    h("span", { class: "gf-cab", style: `--c: ${"var(--" + "viaje-g" + (Number(c.color) || 0)})` },
      c.foto ? h("img", { src: c.foto, alt: "", onerror: (ev) => ev.target.remove() }) : null)));
}

/** Una fila de «Tus grupos», siempre ligera: los circulitos, el nombre y una línea. Con viaje en curso o recién llegado (`ui.viajes_grupo`, lo
 *  que ya manda Python): «Rumbo a <lugar> · NN %» (en el regreso, a dónde regresan) o «Llegaron a <lugar>»; si no, cuántas personas son. */
function grupoLinea(x) {
  const v = deCoach() ? null : (ui().viajes_grupo || []).find((y) => y.grupo_id === x.id && viajeEnCurso(y));
  if (!v) return T("sitio.gr.personas", { n: x.miembros_n });
  return v.estado === "llego" ? T("sitio.gr.linea_llegaron", { ruta: v.ruta }) : T("sitio.gr.linea_rumbo", { ruta: v.ruta, pct: fmt(Math.floor(v.pct || 0), 0) });
}
function grupoFila(x) {
  return h("a", { class: "grupo-fila", href: `#juntos/${x.id}` }, grupoCabezas(x.cabezas),
    h("span", { class: "gf-txt" }, h("span", { class: "gf-n" }, x.nombre), h("small", {}, grupoLinea(x))),
    deCoach() ? null : DS.globito({ n: x.sin_leer || 0, etiqueta: T("sitio.chat.sin_leer", { n: x.sin_leer || 0 }), grupo: x.id }));
}

function pintarListaGrupos(lista) {
  const sec = h("section", { class: "juntos-feed ancha", "aria-label": T("sitio.gr.feed") });
  pintarFeed(sec);
  $("vista-grupo").replaceChildren(h("h2", { class: "grupo-cab ancha" }, T("sitio.gr.tus_grupos")),
    h("div", { class: "grupos-lista ancha" }, lista.map(grupoFila)), sec);
  DS.animar.unaVez();
  feedRefrescar();
}

// Caché en memoria de la pestaña Juntos: se precarga al abrir la app y se refresca en silencio al entrar.
const grupoCache = { lista: null, grupos: {}, vuelo: null };

/** Baja la lista (y el grupo si es único, o el pedido) y la deja en la caché. Devuelve { lista, g, gid }. */
async function grupoBajar(id) {
  let gid = id, lista = grupoCache.lista;
  if (!gid) {
    lista = await grupoGet("/api/grupos");
    grupoCache.lista = lista;
    return { lista, g: null, gid: null };   // el inicio de Juntos muestra siempre los botones, también con un solo grupo
  }
  const g = await grupoGet(`/api/grupos/${encodeURIComponent(gid)}`);
  grupoCache.grupos[gid] = g;
  return { lista, g, gid };
}

/** Pregunta en silencio si hay novedades (un GET ligero) y enciende o apaga el puntito de la pestaña. */
function juntosRevisar() {
  if (!(nGrupos() > 0)) return;
  grupoGet("/api/juntos/nuevo").then((r) => { juntosNuevo = !!r.nuevo && location.hash.replace(/^#/, "").split("/")[0] !== "juntos"; pintarPuntoJuntos(); }).catch(() => {});
}

/** Abrir el inicio de Juntos lo marca como visto (POST con CSRF) y apaga el puntito. */
function juntosVisto() {
  juntosNuevo = false; pintarPuntoJuntos();
  fetch("/api/juntos/visto", { method: "POST", headers: { Accept: "application/json" }, body: new URLSearchParams({ csrf: $("app").dataset.csrf || "" }) }).catch(() => {});
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && $("app")) juntosRevisar(); });

/** Precarga en segundo plano (tras data.json, con al menos un grupo). Los errores se ignoran: al entrar se reintenta. */
function precargarGrupo() {
  if (!(nGrupos() > 0) || grupoCache.vuelo) return;
  juntosRevisar();
  grupoCache.vuelo = grupoBajar(null).then(async (r) => {
    pintarPuntoViajes();   // y cada grupo, para que al tocarlo salga al instante
    await Promise.all(r.lista.slice(0, 8).map((x) => grupoBajar(x.id).catch(() => null)));
  }).catch(() => null).finally(() => { grupoCache.vuelo = null; });
}

const grupoPintarCache = (id) => {
  if (id) { const g = grupoCache.grupos[id]; if (g) { pintarGrupo(g); return true; } return false; }
  if (!grupoCache.lista) return false;
  pintarListaGrupos(grupoCache.lista);
  return true;
};

/** Sin ningún grupo: solo el estado vacío. */
function pintarSinGrupos() {
  const v = (ui().vacios || {}).grupos || {};
  $("vista-grupo").replaceChildren(DS.tarjeta({ clase: "ancha" }, DS.estadoVacio({ arte: ARTE.personas({ libres: true }), titulo: T("sitio.gr.sin_t"),
    texto: T("sitio.gr.sin_x"), unaVez: "grupos", accion: { texto: T("sitio.gr.sin_acc"), href: v.crear || "/grupos/nuevo" } })));
}

/** Entrar a la pestaña: pinta la caché al instante (sin cargador) y refresca en silencio; sin caché, baja con cargador.
 *  Con 0 grupos no se pide nada (ni lista, ni feed, ni «visto»). */
async function cargarGrupo(id) {
  const turno = ++grupoTurno, raiz = $("vista-grupo");
  if (!(nGrupos() > 0)) { pintarSinGrupos(); return; }
  if (id) { await cargarGrupoUno(id, turno); return; }
  juntosVisto();
  let pintado = grupoPintarCache(null);
  const antes = pintado ? JSON.stringify(grupoCache.lista) : "";
  try {
    if (!pintado) {
      raiz.replaceChildren(DS.cargando(T("sitio.gr.cargando"), { pagina: true }));   // al centro de la pantalla: en la vista de 2 columnas caería solo a la izquierda
      if (grupoCache.vuelo) { await grupoCache.vuelo; if (turno !== grupoTurno) return; if (grupoPintarCache(null)) pintado = true; }
      if (!pintado) {
        const r = await grupoBajar(null);
        if (turno !== grupoTurno) return;
        pintarListaGrupos(r.lista);
        return;
      }
    }
    const r = await grupoBajar(null);
    if (turno !== grupoTurno) return;
    if (JSON.stringify(grupoCache.lista) !== antes) pintarListaGrupos(r.lista);
  } catch (e) {
    if (turno !== grupoTurno || pintado) return;   // con la caché ya pintada, un fallo del refresco no tumba la vista
    raiz.replaceChildren(DS.errorCarga({ titulo: T("sitio.gr.err_t"), texto: T("sitio.gr.err"), detalle: e && e.message ? e.message : String(e), onReintentar: () => cargarGrupo(null) }));
  }
}

/** La página de un grupo (#juntos/<id> y #juntos/<id>/chat): si ya está montada solo cambia de panel; si no, la monta (con el chat pedido en
 *  segundo plano) y pinta el panel Grupo desde la caché al instante, refrescando en silencio. Ningún «cargando» tapa la página entera. */
async function cargarGrupoUno(id, turno) {
  if (navViajes()) grupoGet("/api/grupos").then((l) => { grupoCache.lista = l; chatPonerGlobitos(); document.querySelectorAll("#vista-grupo .chat-chico").forEach((el) => el.llenar && el.llenar()); }).catch(() => {});
  else chatRefrescarLista();
  const M = grupoMontar(id);
  grupoVerPanel(M, grupoPanelDeHash());
  const g0 = grupoCache.grupos[id];
  try {
    if (g0) pintarGrupo(g0);
    else {
      if (!M.huella) M.panelGrupo.replaceChildren(DS.cargando(T("sitio.gr.cargando"), { pagina: true }));
      if (grupoCache.vuelo) { await grupoCache.vuelo; if (turno !== grupoTurno) return; if (grupoCache.grupos[id]) pintarGrupo(grupoCache.grupos[id]); }
    }
    const r = await grupoBajar(id);
    if (turno !== grupoTurno) return;
    if (r.g) pintarGrupo(r.g);
  } catch (e) {
    if (turno !== grupoTurno || M.huella) return;   // con algo ya pintado, un fallo del refresco no tumba la vista
    const fuera = e && /: 404$/.test(e.message || "");
    M.panelGrupo.replaceChildren(DS.errorCarga(fuera
      ? { titulo: T("sitio.viaje.g_fuera_t"), texto: T("sitio.viaje.g_fuera_x"), onReintentar: () => { location.hash = "#juntos"; } }
      : { titulo: T("sitio.gr.err_t"), texto: T("sitio.gr.err"), detalle: e && e.message ? e.message : String(e), onReintentar: () => cargarGrupo(id) }));
  }
}

// ---- Perfil de una persona dentro de Juntos (#juntos/persona/<id>): todo lo arma /api/juntos/persona/<id>; aquí solo se pinta ----
let personaVolver = "#juntos";
const personaEnlace = (id, nombre) => h("a", { class: "pers-ver", href: `#juntos/persona/${id}` }, T("sitio.gr.p.ver", { nombre }));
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
    caja.replaceChildren(DS.graficaBarras({ alto: 120, clases: ["s1"], etiqueta: T(km ? "sitio.gr.p.graf_km" : "sitio.gr.p.graf", { n: ven.length }),
      semanas: ven.map((w) => ({ inicio: w.inicio, actual: w.actual, valores: [(km ? w.km : w.minutos) || 0] })),
      texto: (w) => (km ? T("sitio.gr.p.graf_tip_km", { fecha: fechaCorta(w.inicio), km: fmt(w.valores[0], 1) }) : T("sitio.gr.p.graf_tip", { fecha: fechaCorta(w.inicio), min: fmt(w.valores[0], 0) })) }));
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
    p.mia ? DS.aviso({ clase: "ok", simbolo: "i", titulo: T("sitio.gr.p.asi_t"),
      texto: [T("sitio.gr.p.asi_a"), " ", h("a", { href: "/ajustes#compartir" }, T("sitio.gr.p.asi_ajustes"))], extra: "ancha" }) : null,
    DS.tarjeta({ clase: "ancha" }, DS.cabeceraPersona({ nombre: p.nombre, foto: p.foto, iniciales: personaIniciales(p.nombre), color: p.usuario_id,
      nivel: p.nivel ? T(`sitio.gr.p.nivel.${p.nivel}`) : null, grupos: p.mia ? T("sitio.gr.p.tus_grupos", { grupos: enComun }) : T("sitio.gr.p.en_comun", { grupos: enComun }) })),
  ];
  let semanaPos = partes.length + 1;   // las actividades van justo después de la semana
  if (p.pausa) partes.push(sec(T("sitio.gr.p.semana_t"), oculto("sitio.gr.p.pausa")));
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
      pr && pr.racha !== null ? h("p", { class: "pers-dato" }, pr.racha > 0 ? `🔥 ${T("sitio.gr.racha", { n: pr.racha })}` : T("sitio.gr.p.sin_racha")) : null,
      pr && pr.carreras ? (pr.carreras.length ? h("ul", { class: "pers-lista" }, pr.carreras.map((c) => h("li", {}, `🏁 ${c.distancia_km ? T("sitio.gr.p.carrera", { km: fmt(c.distancia_km, 1), fecha: fechaCorta(c.fecha) }) : T("sitio.gr.p.carrera_sola", { fecha: fechaCorta(c.fecha) })}`)))
        : h("p", { class: "pers-dato" }, T("sitio.gr.p.sin_carreras"))) : null));
    const lg = textoLogros(p.logros);   // solo lo que comparte (Python manda las claves permitidas)
    if (lg) partes.push(sec(T("sitio.lg.titulo"), h("p", { class: "pers-dato" }, lg)));
    // Actividades recientes (justo después de la semana; corridas de entrada, con selector Corridas | Todas si hay otras)
    let acts;
    if (p.actividades) {
      const lista = h("div", { class: "pers-acts" }), aviso = h("div", { "aria-live": "polite" });
      let siguiente = p.actividades.siguiente, solo = "run";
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
      const selector = p.actividades.hay_otras ? DS.segmento({ etiqueta: T("sitio.gr.p.act_t"), modo: "grupo", clase: "pers-selector", activo: "run",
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
  $("vista-grupo").replaceChildren(...partes);
}

async function cargarPersona(id) {
  const turno = ++personaTurno; ++grupoTurno;
  const raiz = $("vista-grupo");
  raiz.replaceChildren(DS.cargando(T("sitio.gr.p.cargando"), { pagina: true }));
  try {
    const p = await grupoGet(`/api/juntos/persona/${id}`);
    if (turno === personaTurno) pintarPersona(p);
  } catch (e) {
    if (turno !== personaTurno) return;
    const noEsta = e && /: 404$/.test(e.message || "");
    raiz.replaceChildren(noEsta ? DS.estadoVacio({ icono: "personas", titulo: T("sitio.gr.p.no_enc_t"), texto: T("sitio.gr.p.no_enc"), accion: { texto: T("sitio.tab.grupo"), href: "#juntos" } })
      : DS.errorCarga({ titulo: T("sitio.gr.err_t"), texto: T("sitio.gr.err"), detalle: e && e.message ? e.message : String(e), onReintentar: () => cargarPersona(id) }));
  }
}
let personaTurno = 0;
