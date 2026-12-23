// `DS`, data and charts: plan progress, calendar, tiles, zone bar, recovery, tables, InBody sheet, sessions, charts and animations.
// Loads after componentes.js (needs `DS` and `dsShared`).
(() => {
  const { fragmento } = dsShared;
  const { ico, insignia, estado, chip } = DS;

  const ZONA_VAR = { Z1: "var(--z1)", Z2: "var(--z2)", Z3: "var(--z3)", Z4: "var(--z4)", Z5: "var(--z5)" };

  /** Anillo de avance del plan. Recibe { pct (0–100), titulo, texto, etiqueta (aria-label del anillo) }. */
  const anilloPlan = ({ pct = 0, titulo, texto, etiqueta } = {}) => {
    const circumference = 2 * Math.PI * 30;
    const progress = Math.min(Math.max(pct, 0), 100);
    return h("div", { class: "plan" },
      sv("svg", { viewBox: "0 0 72 72", role: "img", "aria-label": etiqueta || `${Math.round(pct)} %` },
        sv("circle", { class: "f", cx: 36, cy: 36, r: 30 }),
        sv("circle", {
          class: "l", cx: 36, cy: 36, r: 30, "stroke-dasharray": circumference.toFixed(2),
          "stroke-dashoffset": (circumference * (1 - progress / 100)).toFixed(2),
        }),
        sv("text", { x: 36, y: 41 }, `${Math.round(pct)} %`)),
      h("div", {}, titulo ? h("p", { class: "prog-t" }, titulo) : null, texto ? h("p", { class: "nota" }, texto) : null));
  };

  /** Un día del calendario de la semana. Recibe { nombre (lun…), numero, hoy, titulo (tooltip y lectores), hijos:[nodos],
   numeroEnMarca, alTocar (función: el día pasa a ser un botón), seleccionado }. Con numeroEnMarca el número del día va
   dentro del círculo (hijos) y no se repite arriba. */
  const diaCal = ({ nombre, numero, hoy, titulo, hijos = [], numeroEnMarca = false, alTocar, seleccionado = false } = {}) => {
    const partes = [h("span", { class: "dn" }, nombre), numeroEnMarca ? null : h("span", { class: "df" }, numero), ...hijos];
    const clase = `dia${hoy ? " hoy" : ""}${alTocar && seleccionado ? " dia-sel" : ""}`;
    return alTocar
      ? h("button", {
        type: "button", class: clase, title: titulo, "aria-label": titulo, "aria-pressed": String(!!seleccionado), onclick: alTocar,
      }, ...partes)
      : h("div", { class: clase, role: "group", title: titulo, "aria-label": titulo }, ...partes);
  };

  /**
   * Curva de frecuencia cardiaca de una actividad. Recibe { seg (duración total en segundos), fc:[lpm] (≤120 puntos, ya
   * bajados en Python) }. Línea simple en SVG, con rejilla y los minutos en el eje x.
   */
  const curvaFc = ({ seg, fc } = {}) => {
    const values = (fc || []).filter((x) => x != null);
    if (values.length < 2 || !seg) return null;
    const lowest = Math.min(...values);
    const highest = Math.max(...values);
    const ticks = ticksNice(lowest - 2, highest + 2, 3);
    const low = Math.min(lowest - 2, ticks[0]);
    const high = Math.max(highest + 2, ticks[ticks.length - 1]);
    // Alto fijo (CSS) a cualquier ancho: el trazo va en un SVG que se estira (sin escalar el grosor) y los textos son HTML de 11 px reales.
    const toX = (i) => (i / (fc.length - 1)) * 100;
    const toY = (bpm) => 4 + ((high - bpm) / (high - low)) * 92;
    const svg = sv("svg", { viewBox: "0 0 100 100", preserveAspectRatio: "none", "aria-hidden": "true" });
    for (const t of ticks) svg.append(sv("line", { class: "rej", x1: 0, x2: 100, y1: toY(t), y2: toY(t) }));
    const points = fc.map((bpm, i) => (bpm == null ? null : `${toX(i).toFixed(2)},${toY(bpm).toFixed(2)}`)).filter(Boolean).join(" ");
    svg.append(sv("polyline", { class: "ln", points }));
    const label = T("sitio.act.curva", { a: Math.round(lowest), b: Math.round(highest) });
    return h("div", { class: "graf curva-fc", role: "img", "aria-label": label },
      h("div", { class: "cf-y" }, ...ticks.map((t) => h("span", { style: `top:${toY(t)}%` }, fmt(t, 0)))),
      h("div", { class: "cf-plot" }, svg),
      h("div", { class: "cf-x" }, ...[0, 0.5, 1].map((f) => h("span", {}, T("sitio.min_n", { n: fmt((seg * f) / 60, 0) })))));
  };

  /** Calendario de 7 días. Recibe los días (DS.diaCal). */
  const calendario = (...dias) => h("div", { class: "cal" }, ...dias.flat());

  /** Cuadro de número: { k (rótulo), valor, unidad, delta, deltaClase: "mal"|"neutro"|"" (o deltas:[[texto, clase]] para varias
   *  líneas) }. */
  const tile = ({ k, valor, unidad, delta, deltaClase, deltas } = {}) =>
    h("div", { class: "tile" }, h("span", { class: "k" }, k),
      h("span", { class: "big" }, valor, unidad ? h("small", {}, ` ${unidad}`) : null),
      (deltas || (delta ? [[delta, deltaClase]] : [])).map(([t, c]) => h("span", { class: `delta${c ? ` ${c}` : ""}` }, t)));

  /** Rejilla de cuadros de número. Recibe { etiqueta, clase } y los cuadros (DS.tile). */
  const tiles = ({ etiqueta, clase } = {}, ...cuadros) =>
    h("div", { class: `tiles${clase ? ` ${clase}` : ""}`, role: "group", "aria-label": etiqueta }, ...cuadros);

  /**
   * Barra de minutos por zona (Z1–Z5) con la marca de 80 %. dist = { minutos:{Z1…Z5}, bajo, limbo, alto }.
   * opts: { sinMeta (sin la marca de 80 %: la meta es semanal), leyenda (leyenda fija con % bajo la barra), compacta (delgada, sin
   * corchetes), etiquetas (zona y % dentro de cada tramo, con leyenda en pantalla chica) }.
   */
  const barraZonas = (dist, { compacta = false, etiquetas = false, sinMeta = false, leyenda = false } = {}) => {
    const zones = ["Z1", "Z2", "Z3", "Z4", "Z5"];
    const total = zones.reduce((sum, k) => sum + dist.minutos[k], 0);
    if (total <= 0) return null;
    const pct = (k) => (dist.minutos[k] / total) * 100;
    const wrap = h("div", { class: `zbar-w${compacta ? " compacta" : ""}${etiquetas ? " con-etiquetas" : ""}` });
    const ariaLabel = T("sitio.zb.aria", { b: fmt(dist.bajo, 0), l: fmt(dist.limbo, 0), a: fmt(dist.alto, 0) });
    const barra = h("div", { class: "zbar", role: "img", "aria-label": ariaLabel });
    const tip = h("div", { class: "tip zb-tip", hidden: true, role: "status" });
    const mostrar = (seg, k) => {
      tip.replaceChildren(h("b", {}, T("sitio.zb.tip", { k, m: fmt(dist.minutos[k]), p: fmt(pct(k), 0) })));
      tip.hidden = false;
      const segmentRect = seg.getBoundingClientRect();
      const wrapRect = wrap.getBoundingClientRect();
      const center = segmentRect.left - wrapRect.left + segmentRect.width / 2;
      tip.style.left = `${Math.min(Math.max(center, 60), wrapRect.width - 60)}px`;
    };
    for (const k of zones) {
      if (dist.minutos[k] <= 0) continue;   // un tramo vacío no se pinta: así el primero y el último con datos llevan las esquinas redondas
      const seg = h("div", {
        style: `flex:${dist.minutos[k]} 1 0;background:${ZONA_VAR[k]}`, tabindex: "0",
        "aria-label": T("sitio.zb.seg", { k, m: fmt(dist.minutos[k]), p: fmt(pct(k), 0) }),
      });
      if (etiquetas) {
        seg.append(h("span", { class: "zb-t", "aria-hidden": "true" },
          h("span", { class: "zb-z" }, k), h("span", {}, `${fmt(pct(k), 0)} %`)));
      }
      seg.addEventListener("pointerenter", () => mostrar(seg, k));
      seg.addEventListener("pointerdown", () => mostrar(seg, k));
      seg.addEventListener("focus", () => mostrar(seg, k));
      seg.addEventListener("pointerleave", () => (tip.hidden = true));
      seg.addEventListener("blur", () => (tip.hidden = true));
      barra.append(seg);
    }
    wrap.append(tip, barra);
    if (!compacta && !sinMeta) {
      wrap.append(h("div", { class: "brackets", "aria-hidden": "true" }, [["Z1", "Z2"], ["Z3"], ["Z4", "Z5"]].map((group) => {
        const minutes = group.reduce((sum, k) => sum + dist.minutos[k], 0);
        return h("div", { style: `flex:${minutes} 1 0;${minutes <= 0 ? "display:none" : ""}` });
      })));
    }
    if (!sinMeta) {
      wrap.append(h("div", { class: "meta80", "aria-hidden": "true" }, compacta ? null : h("i", {}, T("sitio.zb.meta"))));
    }
    const dot = (k) => h("i", { style: `background:${ZONA_VAR[k]}`, "aria-hidden": "true" });
    const present = () => zones.filter((k) => dist.minutos[k] > 0);
    if (leyenda) {
      wrap.append(h("div", { class: "leyenda zb-ley fija" }, present().map((k) =>
        h("span", {}, dot(k), `${k} ${fmt(pct(k), 0)} %`))));
    } else if (etiquetas) {
      wrap.append(h("div", { class: "leyenda zb-ley" }, present().map((k) => h("span", {}, dot(k), k))));
    }
    return wrap;
  };

  // ---------- datos ----------

  /** Señales de recuperación. Recibe { estado:{clase,simbolo,titulo,texto}, senales:[{clase,simbolo,nombre,texto}], nota }. */
  const senales = ({ estado: est, senales: lista = [], nota } = {}) => {
    let header = null;
    if (est) {
      const detail = est.texto ? h("span", { class: "mu" }, `· ${est.texto}`) : null;
      header = h("p", { class: "estado" }, insignia(est.clase, est.simbolo), h("span", {}, h("b", {}, est.titulo), " ", detail));
    }
    return fragmento(
      header,
      h("ul", { class: "senales" }, lista.map((s) => h("li", {}, insignia(s.clase, s.simbolo),
        h("div", {}, h("div", { class: "sn-n" }, s.nombre), h("div", { class: "sn-t" }, s.texto))))),
      nota ? h("p", { class: "nota" }, nota) : null);
  };

  /** Tabla con scroll lateral. Recibe { etiqueta, columnas:[{texto, num}], filas:[{celdas:[texto | {t, clase}], destacada}] }. */
  const tabla = ({ etiqueta, columnas = [], filas = [] } = {}) =>
    h("div", { class: "tabla-scroll", tabindex: "0", role: "region", "aria-label": etiqueta },
      h("table", { class: "tabla" },
        h("thead", {}, h("tr", {}, columnas.map((c) => h("th", { class: c.num ? "num" : null }, c.texto)))),
        h("tbody", {}, filas.map((f) => h("tr", { class: f.destacada ? "destacada" : null }, f.celdas.map((c, i) => {
          const celda = c !== null && typeof c === "object" && !c.nodeType ? c : { t: c };
          const clase = [columnas[i] && columnas[i].num ? "num" : null, celda.clase].filter(Boolean).join(" ") || null;
          return h("td", { class: clase }, celda.t);
        }))))));

  /** Mejores marcas y carreras. Recibe { marcas:[{icono, nombre, valor, fecha, nueva, etiqueta}], carreras:[{fecha, icono, resumen,
   *  filas:[[k, v]], cuerpo:[nodos], abierta, id}] }. */
  const ranking = ({ marcas = [], carreras = [] } = {}) => fragmento(
    h("div", { class: "marcas" }, marcas.map((m) =>
      h("div", { class: "marca-t", role: "group", "aria-label": m.etiqueta || `${m.nombre}: ${m.valor}, ${m.fecha}` },
        h("span", { class: "mt-n" }, ico(m.icono || "medalla"), m.nombre, m.nueva ? chip(T("sitio.ds.nuevo")) : null),
        h("span", { class: "mt-v" }, m.valor), h("span", { class: "mt-f" }, m.fecha)))),
    carreras.length ? h("div", { class: "carreras" }, carreras.map((c) =>
      h("details", { class: "desplegable", open: !!c.abierta },
        h("summary", {}, ico(c.icono || "medalla"), c.fecha, h("span", { class: "cr-v" }, c.resumen), ico("flecha-abajo")),
        h("div", {}, (c.filas || []).map(([k, v]) => h("div", { class: "kv" }, h("span", {}, k), h("span", {}, v))),
          ...(c.cuerpo || []))))) : null);

  /** Color strip of one InBody bar: low, normal and high zones (Python sends each color); its place is always reserved. */
  const ibStrip = (fila) => {
    let zones = null;
    if (fila.colores && fila.normal[1] > 0) {
      const [left, width] = fila.normal;
      zones = [
        [0, left, fila.colores[0]],
        [left, width, fila.colores[1]],
        [left + width, 100 - left - width, fila.colores[2]],
      ].map(([izq, ancho, c]) => h("i", { class: ["ib-z", "z-" + c].join(" "), style: `left:${izq}%;width:${ancho}%` }));
    }
    return h("div", { class: "ib-tira", "aria-hidden": "true" }, zones);
  };

  const ibRow = (f) => {
    const zoneClass = ["ib-zona", f.zona, f.zonaColor ? "c-" + f.zonaColor : ""].filter(Boolean).join(" ");
    return h("div", { class: "ib-fila", role: "img", "aria-label": f.aria },
      h("div", { class: "ib-nombre" }, h("b", {}, f.nombre), h("small", {}, f.unidad),
        h("span", { class: zoneClass, "aria-hidden": "true" }, f.textoZona)),
      ibStrip(f),
      h("div", { class: "ib-pista" }, h("i", { class: "ib-normal", style: `left:${f.normal[0]}%;width:${f.normal[1]}%` }),
        h("i", { class: "ib-barra", style: `width:${f.barra}%` }),
        h("span", { class: `ib-valor${f.dentro ? " dentro" : ""}`, style: `left:${f.barra}%` }, f.valor)),
      h("div", { class: "ib-ticks", "aria-hidden": "true" }, f.ticks.map(([izq, t]) => h("span", { style: `left:${izq}%` }, t))),
      h("div", { class: "ib-normal-txt" }, f.normalTxt || ""));   // el renglón siempre ocupa su lugar (altura fija)
  };

  /** Grupo de barras de la hoja InBody. Recibe { titulo, franja:[{texto, pct, normal}], filas:[{nombre, unidad, zona, zonaColor,
   *  textoZona, aria, normal:[izq, ancho], colores:[bajo, normal, alto] (aviso|bien|mal|fuerte; van en la tira de arriba de la barra;
   *  sin ellos queda vacía), normalTxt, barra, valor, dentro, ticks:[[izq, texto]]}] }. */
  const ibGrupo = ({ titulo, franja = [], filas = [] } = {}) =>
    h("div", { class: "ib-grupo" },
      titulo ? h("h3", {}, titulo) : null,
      franja.length ? h("div", { class: "ib-franja", "aria-hidden": "true" },
        franja.map((f) => h("span", { class: f.normal ? "normal" : null, style: `width:${f.pct}%` }, f.texto))) : null,
      filas.map(ibRow));

  /** Puntuación InBody y grasa visceral en dos cuadros. Recibe { puntuacion:{valor, delta, deltaClase}, visceral:{valor, rango, clase,
   *  simbolo, texto} } (cualquiera puede faltar). */
  const ibPuntuacion = ({ puntuacion, visceral } = {}) => {
    let score = null;
    if (puntuacion) {
      const deltaClass = `delta${puntuacion.deltaClase ? ` ${puntuacion.deltaClase}` : ""}`;
      score = h("div", { class: "tile" }, h("span", { class: "k" }, T("sitio.ds.ib_punt")),
        h("span", { class: "big" }, puntuacion.valor, h("small", {}, "/100")),
        puntuacion.delta ? h("span", { class: deltaClass }, puntuacion.delta) : null);
    }
    let fat = null;
    if (visceral) {
      fat = h("div", { class: "tile" }, h("span", { class: "k" }, T("sitio.ds.visceral")),
        h("span", { class: "big" }, visceral.valor, h("small", {}, T("sitio.ds.rango", { r: visceral.rango }))),
        estado(visceral.clase, visceral.simbolo, visceral.texto));
    }
    return h("div", { class: "ib-punt" }, score, fat);
  };

  /** Hoja InBody: un grupo de barras y, debajo, la puntuación. Recibe lo de ibGrupo más { puntuacion, visceral }. */
  const hojaInBody = ({ franja = [], filas = [], puntuacion, visceral } = {}) => fragmento(
    ibGrupo({ franja, filas }), puntuacion || visceral ? ibPuntuacion({ puntuacion, visceral }) : null);

  /**
   * Sesión del plan, cerrada y que se abre. Recibe { nombre, minutos (o sub: texto en lugar de «N min»), hoy, abierta,
   * estado:{clase,simbolo,texto}, silueta (nodo, p. ej. DS.silueta(...)), titulo (de la silueta), cuerpo:[nodos] (lo que se ve al
   * abrir) }.
   */
  const filaSesion = ({ nombre, minutos, sub, hoy, abierta, estado: est, silueta: sil, titulo, cuerpo = [], id } = {}) => {
    const hasSubtitle = sub || minutos != null;
    return h("details", { class: `fila-ses${hoy ? " hoy" : ""}`, open: !!abierta, id },
      h("summary", {},
        h("span", { class: "fs-n" }, hoy ? chip(T("sitio.ds.hoy")) : null, nombre, hasSubtitle ? " " : null,
          hasSubtitle ? h("small", {}, `· ${sub || T("sitio.min_n", { n: minutos })}`) : null),
        est ? h("span", { class: "estado" }, insignia(est.clase, est.simbolo), est.texto) : null,
        sil ? h("span", { class: "fs-sil" }, titulo ? h("span", { class: "titulo-sil" }, titulo) : null, sil) : null),
      cuerpo.length ? h("div", { class: "fs-cuerpo" }, ...cuerpo) : null);
  };

  /** Barra de minutos trotando contra caminando. Recibe { trote, caminata, nota } en minutos. */
  const barraTroteCaminata = ({ trote = 0, caminata = 0, nota } = {}) => fragmento(
    h("div", { class: "barra-rw", role: "img", "aria-label": T("sitio.rw.aria", { t: trote, c: caminata }) },
      h("i", { class: "trote", style: `flex:${trote} 1 0` }), h("i", { class: "camina", style: `flex:${caminata} 1 0` })),
    h("div", { class: "leyenda" }, h("span", {}, h("i", { class: "trote", "aria-hidden": "true" }), T("sitio.rw.trote", { t: trote })),
      h("span", {}, h("i", { class: "camina", "aria-hidden": "true" }), T("sitio.rw.camina", { c: caminata }))),
    nota ? h("p", { class: "nota" }, nota) : null);

  // ---------- gráficas ----------

  /** Leyenda. Recibe [[color o clase, texto o nodos]]: "var(--serie-1)" pinta el cuadrito de ese color; otro texto es la clase de la
   *  marca (raya, pto…). */
  const leyenda = (items = []) => h("div", { class: "leyenda" }, items.map(([c, texto]) => {
    const isColor = c.includes("var(");
    return h("span", {}, h("i", { style: isColor ? `background:${c}` : null, class: isColor ? null : c, "aria-hidden": "true" }), texto);
  }));

  /** Contenedor que mide su ancho y vuelve a dibujar la gráfica al cambiarlo. `dibujar(ancho)` devuelve el nodo. */
  const conAncho = (dibujar) => {
    const cont = h("div", { class: "graf-w" });
    alAncho(cont, (w) => cont.replaceChildren(dibujar(w)));
    return cont;
  };

  /** Gráfica de línea con cruz y tooltip (envoltorio de lineChart). Recibe el cfg de lineChart sin `ancho`. */
  const graficaLinea = (cfg) => conAncho((ancho) => lineChart({ ...cfg, ancho }));

  /** Barras apiladas por semana (envoltorio de barChart). Recibe el cfg de barChart sin `ancho`. */
  const graficaBarras = (cfg) => conAncho((ancho) => barChart({ ...cfg, ancho }));

  /** Silueta de sesión (envoltorio de siluetaSesion): [[min, zona, opcional?]], rachas con lpm, y { alto, conTip,
   *  con_calentamiento… }. */
  const silueta = (tramos, { alto = 44, conTip = true, rachas = null, ...rampas } = {}) =>
    siluetaSesion(tramos, alto, conTip, rachas, rampas);

  /** Animaciones (todas se apagan con prefers-reduced-motion). `tema(aplicar, boton)`: cambio de tema con un círculo que
   *  nace en el botón (sin la API, cambia al instante). `entrada()`: la primera vez que se pinta Hoy, anillo y barras se
   *  llenan (clase en <html> que se quita sola); las repintadas posteriores no animan. `unaVez()`: lo que lleva
   *  `data-una-vez="<pantalla>"` se anima (clase `anim`) la primera vez que está a la vista en esta apertura de la app (y entonces se
   *  llama su `alVerse()`, si lo trae); al volver a la pestaña o repintar sale quieto.
   *  Con `data-en-pantalla` espera además a que entre en la pantalla (IntersectionObserver; sin él, igual que los demás).
   *  Con la app en segundo plano nada cuenta como visto. Se llama al cambiar de vista, al volver a la app y al pintar algo que llega
   *  tarde. */
  const animar = (() => {
    const sinMov = () => window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
    let hecha = false;
    const yaAnimadas = new Set();
    const mostrar = (el) => {
      yaAnimadas.add(el.dataset.unaVez);
      el.classList.add("anim");
      if (el.alVerse) el.alVerse();
    };
    /** Waits for the element to be on screen before animating it. */
    const watch = (el) => {
      if (el.mirando) el.mirando.disconnect();   // uno nuevo vuelve a avisar si ya está a la vista (p. ej. al volver a la app)
      el.mirando = new IntersectionObserver((vistas, o) => {
        if (!vistas.some((v) => v.isIntersecting) || document.hidden || el.closest("[hidden]")) return;
        o.disconnect();
        el.mirando = null;
        if (!yaAnimadas.has(el.dataset.unaVez)) mostrar(el);
      }, { threshold: 0.6 });
      el.mirando.observe(el);
    };
    return {
      tema(aplicar, boton) {
        if (!document.startViewTransition || sinMov()) return aplicar();
        const rect = boton ? boton.getBoundingClientRect() : { left: innerWidth, top: 0, width: 0, height: 0 };
        const x = rect.left + rect.width / 2;
        const y = rect.top + rect.height / 2;
        const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
        const transition = document.startViewTransition(aplicar);
        transition.ready.then(() => document.documentElement.animate(
          { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
          { duration: 450, easing: "ease-out", pseudoElement: "::view-transition-new(root)" })).catch(() => {});
      },
      entrada() {
        if (hecha) return;
        hecha = true;
        if (sinMov()) return;
        const raiz = document.documentElement;
        const quitar = () => {
          raiz.classList.remove("anim-entrada");
          removeEventListener("pointerdown", quitar, true);
          removeEventListener("keydown", quitar, true);
        };
        raiz.classList.add("anim-entrada");
        addEventListener("pointerdown", quitar, true);
        addEventListener("keydown", quitar, true);
        setTimeout(quitar, 1400);
      },
      unaVez() {
        for (const el of document.querySelectorAll("[data-una-vez]")) {
          if (el.closest("[hidden]")) el.classList.remove("anim");   // al esconderse la pierde: si no, el CSS la repetiría al volver
          else if (!document.hidden && !yaAnimadas.has(el.dataset.unaVez)) {
            // espera a estar dentro de la pantalla
            if (el.dataset.enPantalla !== undefined && window.IntersectionObserver) watch(el);
            else mostrar(el);
          }
        }
      },
    };
  })();

  /** One of the person's own activities, closed by default. Receives { icono, nombre, fecha, valor, sub, detalle() → nodes }.
   *  The whole row is the button; the detail is built the first time it opens. */
  const filaActividadPropia = ({ icono, nombre, fecha, valor, sub, detalle } = {}) => {
    const caja = h("div", { class: "ma-d", hidden: true });
    const boton = h("button", { type: "button", class: "ma-b", "aria-expanded": "false", onclick: () => {
      if (!caja.firstChild && detalle) caja.append(...detalle());
      caja.hidden = !caja.hidden;
      boton.setAttribute("aria-expanded", String(!caja.hidden));
    } },
      h("span", { class: "ma-i" }, ico(icono)),
      h("span", { class: "ma-t" }, h("span", { class: "ma-n" }, nombre), h("span", { class: "ma-f" }, fecha)),
      h("span", { class: "ma-v" }, valor, h("small", {}, sub || "\u00a0")),
      ico("flecha-abajo"));
    return h("div", { class: "ma" }, boton, caja);
  };

  /** Which side of the normal range is the worrying one, to tint the zones (presentation only: Python decides `state`, `warn`, `good`). */
  const SLEEP_WARN_SIDE = { awake: "high", resting_hr: "high" };

  /** Three equal zones (low, normal, high) with a vertical marker; `scale` adds the zone words and the two numbers of the range. */
  const sleepZoneBar = (id, { pos, tone, label, scale }) => {
    const warnSide = SLEEP_WARN_SIDE[id] || "low";
    const zone = (side) => h("i", { class: side === warnSide ? "sl-warn" : "sl-good" });
    const left = Math.min(Math.max(pos, 0.03), 0.97) * 100;
    const bar = h("div", { class: "sl-bar", role: "img", "aria-label": label },
      zone("low"),
      h("i", { class: "sl-normal" }),
      zone("high"),
      h("em", { class: tone, style: `left:${left}%` }));
    if (!scale) return [bar];
    const words = ["low", "normal", "high"].map((word) => h("span", {}, T(`sitio.sueno.estado_${word}`)));
    return [bar, h("div", { class: "sl-scale", "aria-hidden": "true" },
      ...words,
      h("b", { style: "left:33.33%" }, scale.low),
      h("b", { style: "left:66.67%" }, scale.high))];
  };

  /** One metric: name, value, state chip, its bar (when there is a range) and the «nights missing» line. */
  const sleepRow = ({ id, name, value, state, bar, note }) => h("div", { class: "sl-item" },
    h("div", { class: "sl-row" },
      h("span", { class: "sl-metric" }, name),
      h("span", { class: "sl-value" }, value),
      h("span", { class: `sl-chip ${state ? state.tone : ""}` }, state ? state.text : "—")),
    ...(bar ? sleepZoneBar(id, bar) : []),
    note ? h("p", { class: "nota" }, note) : null);

  const sleepStages = (stages) => h("div", { class: "sl-stages", "aria-hidden": "true" },
    stages.map((stage) => h("i", { class: stage.id, style: `flex:${stage.minutes}` })));

  /** History: metric pills, a fixed-height chart and its note, period pills. Choosing repaints only the chart and the note. */
  const sleepHistory = ({ metrics, periods, chart }, view) => {
    if (!metrics.some((metric) => metric.id === view.metric)) view.metric = metrics[0].id;
    const box = h("div", { class: "sl-chart" });
    const note = h("p", { class: "nota sl-note" });
    const paint = () => {
      const data = chart(view.metric, view.days);
      box.replaceChildren(DS.graficaLinea(data.cfg));
      note.textContent = data.note;
    };
    const pills = (label, options, active, choose) => DS.segmento({ etiqueta: label, modo: "grupo", clase: "sl-pills", activo: active,
      opciones: options.map((option) => ({ id: option.id, texto: option.name })),
      onCambio: (id) => {
        choose(id);
        paint();
      } });
    paint();
    return [
      pills(T("sitio.sueno.historial"), metrics, view.metric, (id) => { view.metric = id; }),
      box,
      note,
      pills(T("sitio.sueno.periodo"), periods, view.days, (id) => { view.days = Number(id); }),
    ];
  };

  /** Night by night: the last 7 nights; the button expands to all of them (28). */
  const sleepNights = ({ rows, withHrv }, view) => {
    const line = (night) => h("div", { class: night.empty ? "sl-night sl-empty" : "sl-night" },
      h("span", { class: "sl-date" }, night.date),
      h("span", { class: "sl-hours" }, night.sleep),
      night.stages ? sleepStages(night.stages) : h("span", {}),
      h("span", { class: "sl-num" }, night.resting),
      h("span", { class: "sl-num" }, night.hrv));
    const list = h("div", { class: "sl-list" });
    const button = h("button", { type: "button", class: "sl-more" });
    const paint = () => {
      list.replaceChildren(...rows.slice(0, view.all ? rows.length : 7).map(line));
      button.textContent = T(view.all ? "sitio.sueno.ver_menos" : "sitio.sueno.ver_mas");
    };
    button.addEventListener("click", () => {
      view.all = !view.all;
      paint();
    });
    paint();
    const head = h("div", { class: "sl-night sl-empty" },
      h("span", {}, T("sitio.sueno.col_dia")),
      h("span", {}, T("sitio.sueno.m.sleep")),
      h("span", {}, T("sitio.sueno.col_etapas")),
      h("span", { class: "sl-num" }, T("sitio.sueno.col_fc")),
      h("span", { class: "sl-num" }, withHrv ? T("sitio.sueno.m.hrv") : ""));
    return [head, list, button];
  };

  /**
   * «Sleep and recovery» card, closed by default. Receives ready texts: { title, subtitle, missing: { text, button } | null,
   * view: { open, metric, days, all } (kept by the caller and changed here, so a repaint keeps it), summary: [row], hours,
   * stages: [{ id, minutes, name, value }] | null, rows: [row], history: { metrics, periods, chart(metric, days) → { cfg, note } },
   * nights: { rows, withHrv } }, with row = { id, name, value, state: { tone, text } | null, bar: { pos, tone, label, scale } | null,
   * note }.
   */
  const sleepCard = ({ title, subtitle, missing, view, summary, hours, stages, rows, history, nights } = {}) => {
    if (missing) return DS.tarjeta({ titulo: title, clase: "ancha sl" }, h("p", { class: "nota" }, missing.text), missing.button);
    const closedBody = h("div", { class: "sl-body", hidden: view.open }, summary.map(sleepRow));
    const section = (key) => [h("div", { class: "sl-sep" }), h("h4", { class: "sl-label" }, T(key))];
    const openBody = h("div", { class: "sl-body", hidden: !view.open },
      hours ? h("p", { class: "sl-big" }, hours) : null,
      stages ? sleepStages(stages) : null,
      stages ? h("div", { class: "sl-legend" }, stages.map((stage) => h("span", {},
        h("i", { class: stage.id, "aria-hidden": "true" }),
        stage.name,
        h("b", {}, stage.value)))) : null,
      ...section("sitio.sueno.contra"),
      h("div", { class: "sl-detail" }, rows.map(sleepRow)),
      ...section("sitio.sueno.historial"),
      ...sleepHistory(history, view),
      ...section("sitio.sueno.noches"),
      ...sleepNights(nights, view));
    const header = h("button", { type: "button", class: "sl-head", "aria-expanded": String(view.open) },
      h("span", {}, h("span", { class: "sl-title" }, title), h("span", { class: "nota" }, subtitle)),
      ico("flecha-abajo"));
    header.addEventListener("click", () => {
      view.open = !view.open;
      header.setAttribute("aria-expanded", String(view.open));
      closedBody.hidden = view.open;
      openBody.hidden = !view.open;
    });
    return DS.tarjeta({ clase: "ancha sl" }, h("h3", { class: "sl-h" }, header), closedBody, openBody);
  };

  Object.assign(DS, {
    sleepCard, filaActividadPropia, anilloPlan, diaCal, calendario, curvaFc, tile, tiles, barraZonas, senales, tabla, ranking, ibGrupo,
    ibPuntuacion, hojaInBody,
    filaSesion, barraTroteCaminata, leyenda, graficaLinea, graficaBarras, silueta, animar,
  });
})();
