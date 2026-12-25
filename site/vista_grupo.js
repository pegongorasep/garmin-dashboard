// Pestaña Juntos: grupos y la página de cada grupo (monitos, viaje, corridas, tarjetas, caché y rutas).
// Todo lo calcula la web; aquí solo se pinta.
// El chat está en vista_chat.js y el feed y el perfil de una persona en vista_feed.js;
// se cargan después de este (globales de script clásico).
// --- Grupo: la pestaña con la gente de tus grupos (todo lo calcula la web; aquí solo se pinta) ---
let grupoTurno = 0;   // descarta respuestas viejas si la persona cambia de ruta mientras carga

const grupoGet = async (url) => {
  const r = await fetch(url, { headers: { Accept: "application/json" }, cache: "no-store" });
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
};

const grupoAbiertos = () => { try { return JSON.parse(localStorage.getItem("grupoAbiertos") || "{}"); } catch (e) { return {}; } };
const grupoGuardarAbierto = (clave, on) => {
  try {
    const abiertos = grupoAbiertos();
    if (on) abiertos[clave] = 1;
    else delete abiertos[clave];
    localStorage.setItem("grupoAbiertos", JSON.stringify(abiertos));
  } catch (e) { /* sin almacenamiento: solo no se recuerda */ }
};

const grupoTiempo = (min) => {
  const hh = Math.floor(min / 60);
  const mm = Math.round(min % 60);
  return hh && mm ? T("sitio.gr.t_hm", { h: hh, m: mm }) : hh ? T("sitio.gr.t_h", { h: hh }) : T("sitio.gr.t_m", { m: mm });
};

function grupoDialogo(titulo, cuerpo) {
  const d = DS.dialogo({ titulo, cuerpo });
  d.addEventListener("close", () => d.remove());
  document.body.append(d);
  d.showModal();
  return d;
}

/** A dónde vuelve un «←» que apuntaba a la página del grupo: esa página ya no existe, es la tarjeta del grupo en Viajes. */
const grupoRuta = (id) => `#viaje/g/${id}`;

/** El viaje del grupo en su página. Con el viaje en Hoy (`ui.viajes_grupo`: en camino o recién llegado) va la misma tarjeta lineal con
 *  «Ver mapa completo ›»; si no está ahí (llegó hace tiempo) el servidor manda `g.viaje` {estado, ruta, sentido} y sale un renglón con el
 *  globo. Sin viaje o sin ruta: quien administra (`g.admin`) ve «Elegir ruta»; los demás, «Todavía no eligen ruta».
 *  En el sitio del coach, nada. */
function tarjetaViajeGrupo(g) {
  if (deCoach()) return null;
  const id = g.grupo.id;
  const href = `#juntos/${id}/viaje`;
  const hoy = (ui().viajes_grupo || []).find((y) => y.grupo_id === id && viajeEnCurso(y));
  if (hoy) return tarjetaCamino({ ...hoy, corto: true });
  const v = g.viaje;
  if (v && ["en_camino", "llego"].includes(v.estado) && v.ruta) {
    const clave = v.estado === "llego" ? "sitio.viaje.g_tarjeta_llego" : "sitio.viaje.g_tarjeta_camino";
    const texto = T(clave + (v.sentido === "regreso" ? "_regreso" : ""), { ruta: v.ruta });
    return h("a", { class: "card viaje-hoy ancha", href, "aria-label": `${T("sitio.viaje.g_abrir")}: ${texto}` },
      DS.ico("globo"), h("span", { class: "vh-n vh-llego" }, texto));
  }
  if (g.admin) {
    return h("a", { class: "card viaje-hoy ancha", href, "aria-label": T("sitio.viaje.g_elegir") },
      DS.ico("globo"), h("span", { class: "vh-n" }, T("sitio.viaje.g_sin_ruta_admin")),
      h("span", { class: "vh-ver" }, T("sitio.viaje.g_elegir")));
  }
  return h("div", { class: "card viaje-hoy ancha" },
    DS.ico("globo"), h("span", { class: "vh-n vh-llego" }, T("sitio.viaje.g_sin_ruta_otros")));
}

/** Five skeleton rows (avatar circle + line) with the same height as the real rows of `listaCorridasGrupo`;
 *  replaced when the data arrives. */
function esqueletoCorridas() {
  return h("ul", { class: "corr-lista" }, ...[58, 72, 46, 64, 52].map((w) =>
    h("li", {}, h("span", { class: "corr-fila" },
      DS.esqueleto({ forma: "circulo", ancho: "2.2em" }),
      DS.esqueleto({ forma: "linea", ancho: `${w}%` })))));
}

/** The reaction button at the end of a row of the list in Hoy: one tap opens the emoji chooser (no need to go through «Ver todas»).
 *  Shows what the person already reacted with (the emoji); the server decides what is allowed. */
function botonReaccionFila(it, emojis) {
  const mia = Object.keys(it.reacciones || {}).filter((e) => it.reacciones[e].mia);
  const nombre = it.nombre.split(/\s+/)[0];
  const boton = h("button", { type: "button", class: "corr-reac", "aria-label": T("sitio.gr.f.reaccionar", { nombre }) },
    mia.length ? mia.join("") : "＋");
  boton.addEventListener("click", () => {
    const elegir = async (emoji) => {
      dialogo.close();
      const res = await accion(null, async () => { it.reacciones = await feedReaccionar(it, emoji); return true; },
        { clave: `reaccion-${it.clave}` });
      if (res.ok) boton.textContent = Object.keys(it.reacciones).filter((e) => it.reacciones[e].mia).join("") || "＋";
    };
    const dialogo = grupoDialogo(T("sitio.gr.elegir"), [DS.selectorReaccion({ emojis, onElegir: elegir })]);
  });
  return boton;
}

/** Las filas de «Últimas corridas y caminatas del grupo» (hasta 5, compactas: `g.corridas`,
 *  de quienes comparten sin pausa) y «Ver todas ›»,
 *  sin tarjeta alrededor (la tarjeta de Viajes las mete en un desplegable). Sin corridas, null. */
function listaCorridasGrupo(g) {
  const c = g.corridas;
  if (!c || !c.items || !c.items.length) return null;
  const filas = c.items.map((it) => {
    const nombre = it.mia ? T("sitio.gr.f.yo") : it.nombre.split(/\s+/)[0];
    const camina = it.cat === "caminar";
    const ritmo = camina ? null : (it.detalle || {}).ritmo_s;
    const partes = [
      nombre,
      camina ? T("sitio.gr.corr_caminata") : null,
      it.km != null ? Tm("sitio.km_n", { n: fmt(U.dist(it.km), 1) }) : null,
      ritmo ? `${mmss(ritmo)} /km` : null, // unidades: ok (U6: social)
      fechaCorta(it.fecha),
    ].filter(Boolean);
    const iniciales = it.nombre.split(/\s+/).filter(Boolean).slice(0, 2).map((x) => x[0].toUpperCase()).join("") || "?";
    const av = DS.avatar({ iniciales, color: it.usuario_id, foto: it.foto });
    av.classList.add("sm");
    const etiqueta = it.mia ? T("sitio.gr.corr_ver_mio") : T("sitio.gr.corr_ver", { nombre });
    const liga = { class: "corr-fila", href: `#juntos/persona/${it.usuario_id}`, "aria-label": etiqueta };
    return h("li", { class: "corr-item" }, h("a", liga, av, h("span", { class: "corr-txt" }, partes.join(" · "))),
      it.mia || !it.clave ? null : botonReaccionFila(it, c.emojis || []));
  });
  return [h("ul", { class: "corr-lista" }, filas),
    h("a", { class: "corr-todas", href: `#juntos/${g.grupo.id}/corridas` }, `${T("sitio.gr.corr_todas")} ›`)];
}

/** «Últimas corridas y caminatas del grupo» como tarjeta. Sin corridas, nada. */
function tarjetaCorridasGrupo(g) {
  const l = listaCorridasGrupo(g);
  return l && DS.tarjeta({ titulo: T("sitio.gr.corr_t"), clase: "ancha" }, ...l);
}

/** «Juntos llevan N km y T esta semana». */
const grupoTotalTexto = (g) => T("sitio.gr.juntos", { km: fmt(U.dist(g.total.km, 1), 1), tiempo: grupoTiempo(g.total.minutos) });

/** Los monitos grandes del grupo (`g.monitos`: quiénes y en qué orden lo decide Python). Tocar uno lo pone a bailar.
 *  El corredor se pide aparte (corredor.js); mientras llega, cada lugar ya tiene su tamaño, así que nada brinca. */
// caja angosta: brazos y brinco salen por fuera (overflow visible) para que la cara se vea más grande
const MONITO_CAJA = "-22 -76 44 82";
const MONITO_MIN = 46;   // lo menos que ocupa uno en la fila (px), sin el hueco
/** Cuántos monitos caben en una fila de `ancho` px con `hueco` px entre uno y otro (al menos 1, a lo más `n`). */
function monitosCaben(n, ancho, hueco) {
  return Math.max(1, Math.min(n, Math.floor((ancho + hueco) / (MONITO_MIN + hueco))));
}
/** Cuáles de `lista` se ven: los `cuantos` de menor `turno` (sin `turno`: los primeros), en el orden de la lista.
 *  -> arreglo de índices. */
function monitosElegidos(lista, cuantos) {
  const t = (q, i) => (typeof q.turno === "number" ? q.turno : i);
  const porTurno = lista.map((q, i) => [t(q, i), i]).sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const dentro = porTurno.slice(0, cuantos).map((x) => x[1]);
  return dentro.sort((a, b) => a - b);
}
/** ¿Falta pulsar la marca «⋯» de tu monito? (una vez por teléfono, hasta el primer toque; nunca con «reducir movimiento»). */
function monitoMenuNuevo(quieto) {
  if (quieto) return false;
  try { return !localStorage.getItem("monito-menu-visto"); } catch (e) { return false; }
}
/** `todos` (tarjeta de Viajes al abrir al grupo): sin tarjeta ni «Corren juntos», TODOS en una cuadrícula que se acomoda en filas,
 *  en el orden de `orden` (Python), con sus dos líneas (`km`, `ses`: ya redactadas) bajo el nombre.
 *  No carga ni anima nada hasta que se llama `fila.abrir()` (al abrir el panel). */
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
    const etiqueta = mio ? T("sitio.monito.menu_etq") : T("sitio.gr.monito_baila", { nombre });
    const marca = () => h("span", { class: "gm-mas" + (monitoMenuNuevo(quieto) ? " gm-pulso" : ""), "aria-hidden": "true" }, "⋯");
    const lineas = () => h("span", { class: "gm-ls" },
      q.km ? h("span", { class: "gm-l" + (q.ses ? "" : " gm-l-mu") }, q.km) : null,
      q.ses ? h("span", { class: "gm-l" }, q.ses) : null);
    const boton = h("button",
      { type: "button", class: "gm-uno", hidden: "", "aria-label": etiqueta, ...(mio ? { "aria-haspopup": "menu" } : {}) },
      svg, mio ? marca() : null, h("span", { class: "gm-n" }, nombre),
      todos ? lineas() : null);
    return { q, svg, boton, mono: null, baila: 0, llega: false, visible: false };
  });
  // su baile (`q.baile` {zona, nivel}, de Python) si bailes.js llegó; si no, el baile básico de siempre
  const baileDe = (l) => (l.q.baile && typeof BAILES !== "undefined" && BAILES[l.q.baile.zona] ? l.q.baile : null);
  // The pet (mascotas.js, small at its monito's feet, inside the same box) celebrates while its owner dances;
  // with reduced motion, one still celebrate pose.
  const petFesteja = (l) => {
    if (!l.pet) return;
    if (quieto) {
      l.pet.paso(performance.now(), "festeja", 0.5);
      setTimeout(() => l.pet.paso(performance.now(), "quieto"), 900);
      return;
    }
    cancelAnimationFrame(l.petRaf);
    const tic = (ms) => {
      if (!l.baila || !l.visible) { l.pet.paso(ms, "quieto"); l.petRaf = 0; return; }
      l.pet.paso(ms, "festeja");
      l.petRaf = requestAnimationFrame(tic);
    };
    l.petRaf = requestAnimationFrame(tic);
  };
  const bailar = (l) => {
    if (!l.mono || l.baila || l.llega || !l.visible) return;
    const propio = baileDe(l);
    if (propio) {   // en su sitio: los vecinos están cerca; con «reducir movimiento», una pose quieta
      l.baila = -1;
      const alTerminar = () => { l.baila = 0; l.cancela = null; };
      const cancela = BAILES.animar(l.mono, l.svg, propio.zona, propio.nivel, { quieto, enSitio: true, alTerminar });
      if (l.baila) l.cancela = cancela;
      petFesteja(l);
      return;
    }
    const ini = performance.now();
    const dura = quieto ? 900 : 1800;
    l.boton.classList.toggle("gm-baila", !quieto);
    const paso = (t) => {
      const ms = t - ini;
      if (ms >= dura) {
        l.mono.pose("quieto");
        l.boton.classList.remove("gm-baila");
        l.baila = 0;
        return;
      }
      // brazos arriba y abajo al ritmo: alterna «gana» y «festeja»; sin movimiento, solo «gana» quieto
      if (quieto) l.mono.pose("gana", 0);
      else l.mono.pose(Math.floor(ms / 225) % 2 ? "festeja" : "gana", ms / 90);
      l.baila = requestAnimationFrame(paso);
    };
    l.baila = requestAnimationFrame(paso);
    petFesteja(l);
  };
  const enViaje = (ui().viajes_grupo || []).find((x) => x.grupo_id === (g.grupo || {}).id);
  const aMonito = `#monito${enViaje && enViaje.zona ? `/${enViaje.zona}` : ""}`;
  // tu monito abre un menú chico (Ver mi monito · Bailar); los de los demás bailan directo
  lugares.forEach((l) => l.boton.addEventListener("click", () => {
    if (!(l.q.yo && hayViaje())) { bailar(l); return; }
    const mas = l.boton.querySelector(".gm-mas");
    if (mas) mas.classList.remove("gm-pulso");
    try { localStorage.setItem("monito-menu-visto", "1"); } catch (e) { /* sin almacenamiento */ }
    DS.menuChico(l.boton, [
      { texto: T("sitio.monito.menu_ver"), alElegir: () => { location.hash = aMonito; } },
      { texto: T("sitio.monito.menu_bailar"), alElegir: () => bailar(l) },
    ], { etiqueta: T("sitio.monito.menu_etq") });
  }));
  // listo: corredor.js ya está; llego: ya corrieron a su lugar (una vez)
  let listo = false;
  let llego = false;
  let cuantos = null;
  let bailaron = false;
  // llegan corriendo desde la izquierda, uno tras otro, y se quedan parados (solo los que se ven)
  const llegar = () => {
    llego = true;
    const ini = performance.now();
    const sale = (l) => -(l.boton.offsetLeft + l.boton.offsetWidth + 8);
    const ven = lugares.filter((l) => l.visible && l.mono);
    ven.forEach((l) => { l.llega = true; l.desde = sale(l); });
    const paso = (t) => {
      let falta = false;
      ven.forEach((l, i) => {
        if (!l.llega) return;
        if (!l.visible) { l.llega = false; l.svg.style.transform = ""; return; }   // se escondió corriendo
        const k = Math.min(1, Math.max(0, (t - ini - i * 130) / 750));
        const x = l.desde * Math.pow(1 - k, 2);
        l.svg.style.transform = k < 1 ? `translateX(${x.toFixed(1)}px)` : "";
        if (k < 1) {
          l.mono.pose("corre", (t - ini) / 70);
          if (l.pet) l.pet.paso(t, "corre");
          falta = true;
        } else {
          l.mono.pose("quieto");
          if (l.pet) l.pet.paso(t, "quieto");
          l.llega = false;
        }
      });
      if (falta) requestAnimationFrame(paso);
      // al llegar el último, todos bailan una vez a la vez (no escalonados)
      else if (!bailaron) { bailaron = true; ven.forEach(bailar); }
    };
    requestAnimationFrame(paso);
  };
  const ponMono = (l) => {   // el monito de un lugar que se ve (sin cargar ni animar los escondidos)
    if (l.mono || !listo) return;
    const color = "var(--" + "viaje-g" + l.q.color + ")";
    l.mono = CORREDOR.monito(l.svg, { foto: l.q.foto, reloj: l.q.reloj, viste: l.q.viste, color });
    l.mono.pose("quieto");
    // The pet fits only in front, at the feet (the box is as wide as the monito): small, same box, nothing changes size
    if (typeof MASCOTAS !== "undefined" && l.q.mascota && MASCOTAS.LISTA[l.q.mascota]) {
      l.pet = MASCOTAS.dibujar(l.svg, l.q.mascota, { x: 11, y: 3, k: 0.4 });
      l.pet.paso(0, "quieto");
    }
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
      if (!l.visible && l.petRaf) { cancelAnimationFrame(l.petRaf); l.petRaf = 0; }
      if (!l.visible && l.baila) {
        if (l.cancela) { l.cancela(); l.cancela = null; }
        else cancelAnimationFrame(l.baila);
        l.baila = 0;
        l.boton.classList.remove("gm-baila");
        if (l.mono) l.mono.pose("quieto");
      }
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
  const liga = document.getElementById("dif-corredor-js");
  const cosas = document.getElementById("dif-vestuario-js");
  const bailesLiga = document.getElementById("dif-bailes-js");
  // el vestuario va antes que el corredor
  const pideCosas = () => (typeof CORREDOR === "undefined" && cosas && typeof VESTUARIO === "undefined"
    ? pedirGuion(cosas).catch(() => null) : null);
  // los bailes son un extra
  const pideBailes = () => {
    const falta = typeof CORREDOR !== "undefined" && typeof BAILES === "undefined" && bailesLiga && lista.some((q) => q.baile);
    return falta ? pedirGuion(bailesLiga).catch(() => null) : null;
  };
  const cargar = () => Promise.resolve(pideCosas())
    .then(() => (typeof CORREDOR === "undefined" && liga ? pedirGuion(liga) : null))
    .then(pideBailes)
    // the pets are an extra
    .then(() => (typeof cargarMascotas === "function" ? cargarMascotas(lista.some((q) => q.mascota)) : null))
    .then(() => {
    if (typeof CORREDOR === "undefined") return;
    listo = true;
    if (!todos && fila.clientWidth > 0) {
      cuantos = null;
      mostrar(monitosCaben(lista.length, fila.clientWidth, hueco()));
    }
    lugares.forEach(ponMono);
    if (quieto) return;
    if (!window.IntersectionObserver) return llegar();
    const ojo = new IntersectionObserver((vistas) => {
      if (vistas.some((v) => v.isIntersecting)) { ojo.disconnect(); llegar(); }
    }, { threshold: 0.5 });
    ojo.observe(fila);
  }).catch(() => {});
  if (todos) {
    let pedido = false;
    fila.abrir = () => { if (!pedido) { pedido = true; cargar(); } };
    return fila;
  }
  cargar();
  return DS.tarjeta({ titulo: T("sitio.gr.monitos"), clase: "ancha" }, fila);
}

/** La tarjeta de una persona del grupo (`g` = /api/grupos/<id>, `m` = uno de `g.miembros`);
 *  la usan la página del grupo y la tarjeta de Viajes. */
function grupoTarjetaMiembro(g, m) {
  const catEmoji = (c) => (g.emoji_cat || {})[c] || (g.emoji_cat || {}).otra || "🤸";
  const t = m.tarjeta;
  const clave = `${g.grupo.id}:${m.usuario_id}`;
  const pausa = t.estado === "pausa";
  const ins = g.insignias.filter((i) => i.usuario_ids.includes(m.usuario_id)).map((i) => T(`sitio.gr.ins.${i.clave}`));
  const partes = [];
  if (t.semana) {
    const s = t.semana;
    if (s.km > 0 || s.minutos > 0) partes.push(`🏃 ${T("sitio.gr.corrida", { km: fmt(U.dist(s.km, 1), 1), min: fmt(s.minutos, 0) })}`);
    for (const [c, n] of Object.entries(s.otras || {})) partes.push(`${catEmoji(c)} ${n}`);
  }
  const sp = t.sem_plan;
  const letras = [0, 1, 2, 3, 4, 5, 6].map((i) => T(`sitio.gr.c.d${i}`));
  const semana = DS.semanaPlanTarjeta(pausa || !sp ? {} : {
    minutos: sp.objetivo
      ? T("sitio.gr.p.min_de", { hechos: fmt(sp.minutos, 0), meta: fmt(sp.objetivo, 0) })
      : T("sitio.gr.p.min_solo", { hechos: fmt(sp.minutos, 0) }),
    faltan: !sp.objetivo ? "" : sp.faltan.length ? T("sitio.gr.p.faltan", { lista: personaFaltan(sp.faltan) }) : T("sitio.gr.c.completa"),
    completa: !!sp.objetivo && !sp.faltan.length });
  const emojiDia = (d) => (d.cats.length ? (d.cats[0] === "run" ? "🏃" : catEmoji(d.cats[0])) : null);
  const cal = !pausa && t.cal && t.cal.length === 7 ? DS.miniSemana({
    letras,
    etiqueta: T("sitio.gr.c.dias_aria", { n: t.dias_hechos || 0 }),
    celdas: t.cal.map((d) => ({ hecha: d.hecha, hoy: d.hoy, emoji: emojiDia(d) })),
  }) : DS.miniSemana({ letras });
  const detalle = [];
  if (t.plan && t.plan.n) {
    const p = t.progreso;
    const semanaTexto = () => T("sitio.gr.semana_n", { n: t.plan.n, total: t.plan.total });
    detalle.push(h("p", {}, t.plan.total ? semanaTexto() : T("sitio.gr.semana_sola", { n: t.plan.n })));
    if (t.plan.total) detalle.push(DS.barraFina({ pct: t.plan.pct || 0, etiqueta: semanaTexto() }));
    if (p && !t.semana) detalle.push(h("p", {}, T("sitio.gr.progreso_aria", { hechas: p.hechas, total: p.total })));
  }
  if (t.adherencia !== null && t.adherencia !== undefined) {
    detalle.push(h("p", {}, T("sitio.gr.adherencia", { pct: fmt(t.adherencia, 0) })));
  }
  if (t.carrera) {
    const texto = t.meta || t.carrera.nombre
      ? T("sitio.gr.carrera", { nombre: t.carrera.nombre || t.meta, dias: t.carrera.dias })
      : T("sitio.gr.carrera_sola", { dias: t.carrera.dias });
    detalle.push(h("p", {}, texto));
  }
  const racha = t.racha || 0;
  if (racha > 0) detalle.push(h("p", {}, `🔥 ${Tn("sitio.gr.racha", racha)}`));
  if (t.ultima) detalle.push(h("p", {}, T("sitio.gr.ultima", { fecha: fechaCorta(t.ultima) })));
  const enlacePersona = personaEnlace(m.usuario_id, m.nombre, m.yo);
  const iniciales = m.nombre.split(/\s+/).filter(Boolean).slice(0, 2).map((x) => x[0].toUpperCase()).join("") || "?";
  return DS.tarjetaMiembro({ nombre: m.nombre, foto: m.foto, iniciales, color: m.usuario_id, insignias: ins,
    pct: !pausa && t.progreso && t.progreso.total ? t.progreso.pct : null,
    etiquetaAnillo: t.progreso ? T("sitio.gr.progreso_aria", { hechas: t.progreso.hechas, total: t.progreso.total }) : null,
    pausa: pausa ? T("sitio.gr.pausa") : null,
    linea: partes.length ? partes.join(" · ") : T(t.semana ? "sitio.gr.sin_actividad" : "sitio.gr.sin_datos"),
    dias: t.dias || [], etiquetaDias: T("sitio.gr.dias_aria", { n: t.dias_n || 0 }),
    inicialesDias: T("sitio.gr.dias_ini").split(" "), hoyDia: (t.cal || []).findIndex((c) => c.hoy),
    semana, calendario: cal,
    detalle: [...detalle, enlacePersona], alPersona: () => { location.hash = `#juntos/persona/${m.usuario_id}`; },
    abierto: !!grupoAbiertos()[clave], etiquetaAbrir: T("sitio.gr.detalle", { nombre: m.nombre }),
    onAlternar: (on) => grupoGuardarAbierto(clave, on) });
}

function pintarGrupo(g) {
  const M = grupoMontar(g.grupo.id);
  const huella = JSON.stringify([g, ui().viajes_grupo || null]);
  if (M.huella === huella) return;   // nada cambió: no se reconstruye (las animaciones y lo abierto siguen como están)
  M.huella = huella;
  M.titulo.textContent = g.grupo.nombre;
  M.adm.href = g.admin_url;
  M.adm.hidden = true;
  const tarjeta = (m) => grupoTarjetaMiembro(g, m);

  const total = h("p", { class: "grupo-total ancha" }, grupoTotalTexto(g));
  // Viajes (V4): monitos, chat chiquito, mapa, «Esta semana», corridas y, al pie, los ajustes;
  // las novedades ya salen en el chat como avisos
  const chico = sencilloChatChico(g.grupo.id);
  const pie = () => h("div", { class: "ancha grupo-pie" },
    DS.boton(T("sitio.gr.ajustes_invitar"), { variante: "sec", href: g.admin_url }));
  M.panelGrupo.replaceChildren(...[tarjetaMonitosGrupo(g), chico, tarjetaViajeGrupo(g),
    h("h3", { class: "grupo-sec ancha" }, T("sitio.gr.esta_semana")), total, ...g.miembros.map(tarjeta), tarjetaCorridasGrupo(g),
    g.admin_url ? pie() : null].filter(Boolean));
  chico.llenar();
}

/** #juntos/<id>/viaje: Tu viaje del grupo. Todo lo arma el servidor;
 *  aquí se pide viaje.js (el mismo `cargarViaje` de Progreso) y se pinta. */
async function cargarViajeGrupo(id) {
  const turno = ++grupoTurno;
  const raiz = $("vista-grupo");
  if (!(nGrupos() > 0)) { pintarSinGrupos(); return; }
  const nombreConocido = () => {
    const g = grupoCache.grupos[id];
    const l = (grupoCache.lista || []).find((x) => String(x.id) === String(id));
    return g ? g.grupo.nombre : l ? l.nombre : null;
  };
  const csrf = ($("app") && $("app").dataset.csrf) || "";
  const pintar = async (mensaje) => {
    raiz.replaceChildren(DS.esqueletoPagina("tarjeta", T("sitio.viaje.cargando"), { pagina: true }));
    try {
      await cargarViaje();
      const pedidos = [grupoGet(`/api/grupos/${encodeURIComponent(id)}/viaje`)];
      if (!nombreConocido()) pedidos.push(grupoBajar(id));
      const [d] = await Promise.all(pedidos);
      if (turno !== grupoTurno) return;
      const hayPeloton = (x) => x.vista && x.vista.peloton && hayMascota(null, x.vista.peloton.corredores);
      await cargarMascotas((d.rutas || []).some(hayPeloton));
      if (turno !== grupoTurno) return;
      const nombre = nombreConocido() || T("sitio.tab.grupo");
      const caja = h("div", { class: "ancha", id: "grupo-viaje" });
      DS.conFundido(raiz, () => raiz.replaceChildren(
        h("div", { class: "grupo-cab ancha" }, h("h2", {}, T("sitio.viaje.g_titulo", { grupo: nombre }))),
        h("div", { class: "ancha" },
          DS.boton(`← ${nombre}`, { variante: "texto", chico: true, onclick: () => { location.hash = grupoRuta(id); } })),
        caja));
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
  const turno = ++grupoTurno;
  const raiz = $("vista-grupo");
  if (!(nGrupos() > 0)) { pintarSinGrupos(); return; }
  raiz.replaceChildren(h("div", { class: "ancha", role: "status", "aria-label": T("sitio.gr.cargando") }, esqueletoCorridas()));
  const url = (antes) => {
    const desde = antes ? `&antes=${encodeURIComponent(antes)}` : "";
    return `/api/juntos/feed?grupo=${encodeURIComponent(id)}&solo=run_walk${desde}`;
  };
  try {
    const nombreConocido = () => {
      const g = grupoCache.grupos[id];
      const l = (grupoCache.lista || []).find((x) => String(x.id) === String(id));
      return g ? g.grupo.nombre : l ? l.nombre : null;
    };
    const pedirLista = () => grupoGet("/api/grupos").then((l) => { grupoCache.lista = l; }).catch(() => {});
    const [r] = await Promise.all([grupoGet(url()), nombreConocido() ? null : pedirLista()]);
    const nombre = nombreConocido() || T("sitio.tab.grupo");
    if (turno !== grupoTurno) return;
    if (!feedCache.emojis.length) feedCache.emojis = r.emojis || [];
    const lista = h("div", { class: "pers-acts" });
    const aviso = h("div", { "aria-live": "polite" });
    const mas = h("div", { class: "feed-mas" });
    let siguiente = r.siguiente;
    const cargarMas = async (e) => {
      e.currentTarget.disabled = true;
      try {
        const m = await grupoGet(url(siguiente));
        lista.append(...m.items.map((it) => feedFila(it, aviso)));
        siguiente = m.siguiente;
      } catch (err) { /* el botón se reactiva abajo */ }
      pintarMas();
    };
    const pintarMas = () => mas.replaceChildren(
      ...(siguiente ? [DS.boton(T("sitio.gr.feed_mas"), { variante: "sec", chico: true, onclick: cargarMas })] : []));
    lista.append(aviso, ...r.items.map((it) => feedFila(it, aviso)));
    if (!r.items.length) lista.append(h("p", { class: "pers-oculto" }, T("sitio.gr.corr_vacio")));
    pintarMas();
    raiz.replaceChildren(
      h("div", { class: "grupo-cab ancha" }, h("h2", {}, T("sitio.gr.corr_t"))),
      h("div", { class: "ancha" },
        DS.boton(`← ${nombre}`, { variante: "texto", chico: true, onclick: () => { location.hash = grupoRuta(id); } })),
      h("section", { class: "juntos-feed ancha", "aria-label": T("sitio.gr.corr_t") }, lista, mas));
    DS.animar.unaVez();
  } catch (e) {
    if (turno !== grupoTurno) return;
    const fuera = e && /: 404$/.test(e.message || "");
    raiz.replaceChildren(DS.errorCarga(fuera
      ? { titulo: T("sitio.viaje.g_fuera_t"), texto: T("sitio.viaje.g_fuera_x"), onReintentar: () => { location.hash = "#juntos"; } }
      : { titulo: T("sitio.gr.err_t"), texto: T("sitio.gr.err"), detalle: e && e.message ? e.message : String(e),
        onReintentar: () => cargarCorridasGrupo(id) }));
  }
}

// ---- La página del grupo: encabezado fijo y dos paneles (Grupo | Chat) montados una sola vez;
// cambiar de pestaña solo alterna `hidden` ----
let grupoMontado = null;   // {id, cab, titulo, adm, seg, panelGrupo, panelChat, panel, huella, S}
const grupoMontadoVivo = (id) => !!grupoMontado && String(grupoMontado.id) === String(id)
  && grupoMontado.cab.isConnected && $("vista-grupo").contains(grupoMontado.cab);
/** El panel que pide la ruta: «#juntos/<id>/chat» es Chat (menos para el coach, que no tiene chat); todo lo demás, Grupo. */
const grupoPanelDeHash = () => (!deCoach() && /^#juntos\/\d+\/chat$/.test(location.hash.split("?")[0]) ? "chat" : "grupo");

function grupoNombreConocido(id) {
  const g = grupoCache.grupos[id];
  const l = (grupoCache.lista || []).find((x) => String(x.id) === String(id));
  return g ? g.grupo.nombre : l ? l.nombre : "";
}

let chatVolver = "#viaje";   // de dónde se abrió el chat completo (lo fija mostrarVista): Viajes o el grupo
/** El renglón «←» de arriba: «← Viajes» en el grupo y «← <grupo>» (o «← Viajes») en el chat completo. */
function grupoPonerAtras(M, panel) {
  const alGrupo = panel === "chat" && chatVolver === `#viaje/g/${M.id}`;
  const texto = `← ${alGrupo ? grupoNombreConocido(M.id) || T("sitio.tab.grupo") : T("sitio.viajes.volver")}`;
  const destino = panel === "chat" ? chatVolver : "#viaje";
  M.atras.replaceChildren(DS.boton(texto, { variante: "texto", chico: true, onclick: () => { location.hash = destino; } }));
}

/** Monta (o devuelve, si ya está a la vista) la página de ese grupo: encabezado, «Todos», pestañas y los dos paneles;
 *  pide el chat en segundo plano. */
function grupoMontar(id) {
  if (grupoMontadoVivo(id)) return grupoMontado;
  const raiz = $("vista-grupo");
  chatParar();
  const M = { id, panel: "grupo", huella: "", S: null };
  M.titulo = h("h2", {}, grupoNombreConocido(id));
  M.adm = h("a", { href: "#juntos" }, T("sitio.gr.administrar"));
  M.cab = h("div", { class: "grupo-cab grupo-cab-fija ancha" }, M.titulo, M.adm);
  M.panelGrupo = h("div", { class: "grupo-panel" });
  M.panelChat = deCoach() ? null : h("div", { class: "grupo-panel chat", hidden: "" });
  M.atras = h("div", { class: "ancha grupo-todos" });
  grupoPonerAtras(M, "grupo");
  raiz.replaceChildren(...[M.cab, M.atras, M.panelGrupo, M.panelChat].filter(Boolean));
  grupoMontado = M;
  if (M.panelChat) { M.S = chatCrear(M); chatPrevia(M.S); }
  return M;
}

/** Muestra un panel (sin pedir ni reconstruir nada): alterna `hidden`, marca la pestaña y arranca o detiene el sondeo del chat. */
function grupoVerPanel(M, panel) {
  if (!M.panelChat) panel = "grupo";
  const S = M.S;
  // se recuerda dónde iba
  if (S && M.panel === "chat" && panel !== "chat") {
    S.alFondo = chatCerca(S);
    S.top = S.lista ? S.lista.scrollTop : 0;
    clearTimeout(S.timer);
    chatFuera(S);
  }
  M.panel = panel;
  M.panelGrupo.hidden = panel !== "grupo";
  if (M.panelChat) M.panelChat.hidden = panel !== "chat";
  M.adm.hidden = true;
  grupoPonerAtras(M, panel);
  if (S && S.silenciar) S.silenciar.hidden = panel !== "chat";
  if (S && panel === "chat") chatMostrar(S);
  if (panel === "chat" && window.usoPantalla) window.usoPantalla("chat");
}

// Caché en memoria de la pestaña Juntos: se precarga al abrir la app y se refresca en silencio al entrar.
const grupoCache = { lista: null, grupos: {}, vuelo: null };

/** Baja la lista (y el grupo si es único, o el pedido) y la deja en la caché. Devuelve { lista, g, gid }. */
async function grupoBajar(id) {
  let gid = id;
  let lista = grupoCache.lista;
  if (!gid) {
    lista = await grupoGet("/api/grupos");
    grupoCache.lista = lista;
    return { lista, g: null, gid: null };   // el inicio de Juntos muestra siempre los botones, también con un solo grupo
  }
  const g = await grupoGet(`/api/grupos/${encodeURIComponent(gid)}`);
  grupoCache.grupos[gid] = g;
  return { lista, g, gid };
}

/** Precarga en segundo plano (tras data.json, con al menos un grupo). Los errores se ignoran: al entrar se reintenta. */
function precargarGrupo() {
  if (!(nGrupos() > 0) || grupoCache.vuelo) return;
  grupoCache.vuelo = grupoBajar(null).then(async (r) => {
    pintarPuntoViajes();   // y cada grupo, para que al tocarlo salga al instante
    await Promise.all(r.lista.slice(0, 8).map((x) => grupoBajar(x.id).catch(() => null)));
  }).catch(() => null).finally(() => { grupoCache.vuelo = null; });
}

/** Sin ningún grupo: solo el estado vacío. */
function pintarSinGrupos() {
  const v = (ui().vacios || {}).grupos || {};
  $("vista-grupo").replaceChildren(DS.tarjeta({ clase: "ancha" }, DS.estadoVacio({
    arte: ARTE.personas({ libres: true }),
    titulo: T("sitio.gr.sin_t"),
    texto: T("sitio.gr.sin_x"),
    unaVez: "grupos",
    accion: { texto: T("sitio.gr.sin_acc"), href: v.crear || "/grupos/nuevo" },
  })));
}

/** Entrar a la página de un grupo (#juntos/<id>, #juntos/<id>/chat). Con 0 grupos no se pide nada. */
async function cargarGrupo(id) {
  const turno = ++grupoTurno;
  if (!(nGrupos() > 0)) { pintarSinGrupos(); return; }
  if (id) await cargarGrupoUno(id, turno);
}

/** La página de un grupo (#juntos/<id> y #juntos/<id>/chat): si ya está montada solo cambia de panel; si no, la monta (con el chat
 *  pedido en segundo plano) y pinta el panel Grupo desde la caché al instante, refrescando en silencio.
 *  Ningún «cargando» tapa la página entera. */
async function cargarGrupoUno(id, turno) {
  grupoGet("/api/grupos").then((l) => {
    grupoCache.lista = l;
    chatPonerGlobitos();
    document.querySelectorAll("#vista-grupo .chat-chico").forEach((el) => el.llenar && el.llenar());
  }).catch(() => {});
  const M = grupoMontar(id);
  grupoVerPanel(M, grupoPanelDeHash());
  const g0 = grupoCache.grupos[id];
  try {
    if (g0) pintarGrupo(g0);
    else {
      if (!M.huella) M.panelGrupo.replaceChildren(DS.esqueletoPagina("grupo", T("sitio.gr.cargando"), { pagina: true }));
      if (grupoCache.vuelo) {
        await grupoCache.vuelo;
        if (turno !== grupoTurno) return;
        if (grupoCache.grupos[id]) DS.conFundido(M.panelGrupo, () => pintarGrupo(grupoCache.grupos[id]));
      }
    }
    const r = await grupoBajar(id);
    if (turno !== grupoTurno) return;
    if (r.g) DS.conFundido(M.panelGrupo, () => pintarGrupo(r.g));
  } catch (e) {
    if (turno !== grupoTurno || M.huella) return;   // con algo ya pintado, un fallo del refresco no tumba la vista
    const fuera = e && /: 404$/.test(e.message || "");
    M.panelGrupo.replaceChildren(DS.errorCarga(fuera
      ? { titulo: T("sitio.viaje.g_fuera_t"), texto: T("sitio.viaje.g_fuera_x"), onReintentar: () => { location.hash = "#juntos"; } }
      : { titulo: T("sitio.gr.err_t"), texto: T("sitio.gr.err"), detalle: e && e.message ? e.message : String(e),
        onReintentar: () => cargarGrupo(id) }));
  }
}

