// Tu viaje (Progreso › Tu viaje): el mapa, la ruta, el corredor (dibujado en corredor.js), la fila de rutas y cuándo salen las escenas
// (que se dibujan en escenas.js). Se pide solo al abrir el segmento (vista_progreso.js).
// (el mapa está en viaje_mapa.js y el pasaporte con las escenas en viaje_pasaporte.js; se piden antes que este).
// Python decide el estado y los textos (GET /api/viaje); aquí solo se dibuja. Sin librerías. Colores solo con variables de tokens.css.
const VIAJE = (() => {
  const { col, r, p, c, linea, dib } = DIBUJOS;   // viaje_dibujos.js, que se pide antes que este
  const { W, zoomDe, ponerVB, rutaAlReves, piesDe, cuerpoDe, lugarLibre, mapaSVG, desdeDe, llaveKm, suave, ponerCorredor, toqueNombre,
    arrastre, holdGesture, recenter, soltarCorredor } = VIAJE_MAPA;   // viaje_mapa.js
  // viaje_pasaporte.js
  const {
    selloSVG, giroDe, pasaporteNodo, nuevos, lado, llegadaPendiente, verEscena, solaPersonal, solaGrupo, cuandoSeVea, botonesRepetir,
  } = VIAJE_PASAPORTE;
  // ── pantalla ──
  const svgDib = (nombre) => {
    const icon = h("span", { class: "v-dib", "aria-hidden": "true" });
    icon.innerHTML = `<svg viewBox="-30 -52 60 60" focusable="false">${dib(nombre)}</svg>`;
    return icon;
  };
  const enlazar = (cb) => (ev) => { ev.preventDefault(); cb(); };

  /** Lo que comparten Tu viaje y el del grupo. */
  // POST de «elegir» o «abandonar»; devuelve la respuesta nueva o lanza Error("<estado>")
  async function pedirViaje(url, csrf, campos) {
    const resp = await fetchRed(url, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
      body: new URLSearchParams({ csrf: csrf || "", ...campos }),
    });
    if (!resp.ok) throw await falloHttp(resp);
    return resp.json();
  }
  function dialogoConfirma(titulo, texto, si, no, alSi, alCerrar) {
    const dialog = DS.dialogo({ titulo, cuerpo: [
      h("p", {}, texto),
      h("div", { class: "botones" },
        DS.boton(si, { onclick: () => { dialog.close(); alSi(); } }),
        DS.boton(no, { variante: "sec", onclick: () => dialog.close() }))] });
    // salir de la pantalla (atrás, otra pestaña) no deja la pregunta encima de otra cosa
    const onLeave = () => dialog.close();
    window.addEventListener("hashchange", onLeave);
    dialog.addEventListener("close", () => {
      window.removeEventListener("hashchange", onLeave);
      dialog.remove();
      alCerrar();
    });
    document.body.append(dialog);
    dialog.showModal();
  }
  /** El ⋯ discreto al pie de la tarjeta: su menú flota encima (no empuja nada) y trae una sola opción. Lo cierran Escape,
   *  salir con Tab, tocar fuera y salir de la pantalla. `alElegir(boton)` recibe el ⋯, que ya tiene el foco. */
  function menuRuta(etiqueta, texto, alElegir) {
    const boton = h("button", {
      type: "button", class: "v-mas", id: "v-mas", "aria-label": etiqueta, "aria-haspopup": "menu", "aria-expanded": "false",
      "aria-controls": "v-menu",
    }, h("span", { "aria-hidden": "true" }, "⋯"));
    const opcion = h("button", { type: "button", role: "menuitem", id: "v-abandonar" }, texto);
    const lista = h("div", { class: "v-menu", id: "v-menu", role: "menu", "aria-label": etiqueta, hidden: true }, opcion);
    const caja = h("div", { class: "v-pie" }, boton, lista);
    const onOutsideTap = (ev) => { if (!caja.contains(ev.target)) poner(false); };
    const onLeave = () => poner(false);
    function poner(abierto) {
      lista.hidden = !abierto;
      boton.setAttribute("aria-expanded", String(abierto));
      const listen = abierto ? "addEventListener" : "removeEventListener";
      document[listen]("pointerdown", onOutsideTap, true);
      window[listen]("hashchange", onLeave);
      if (abierto) opcion.focus();
    }
    boton.addEventListener("click", () => poner(lista.hidden));
    boton.addEventListener("keydown", (ev) => {
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        ev.preventDefault();
        poner(true);
      }
    });
    caja.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && !lista.hidden) {
        ev.preventDefault();
        poner(false);
        boton.focus();
      }
    });
    caja.addEventListener("focusout", (ev) => { if (ev.relatedTarget && !caja.contains(ev.relatedTarget)) poner(false); });
    opcion.addEventListener("click", () => { poner(false); boton.focus(); alElegir(boton); });
    return caja;
  }
  const kmEnEstaRuta = (d) => ((d.rutas || []).find((x) => d.ruta && x.id === d.ruta.id) || {}).avance_km || 0;
  /** The abandon confirm. For a group with km on this route it also says plainly that they stay on it and do not pass to the next one
   *  (Python: a route chosen after abandoning starts from zero; the old km wait on the old route). `km`: km of the group on this route. */
  function textoAbandonar(g, km) {
    const t = (k) => T("sitio.viaje." + k);
    const base = t(g ? "g_abandonar_x" : "abandonar_x");
    if (!g || !(km >= 0.1)) return base;
    const shown = U.dist(km, 1);
    return base + " " + T("sitio.viaje.g_abandonar_no_pasa", { km: fmt(shown, shown % 1 ? 1 : 0) });
  }
  /** El ⋯ con «Abandonar ruta» (con una ruta en curso): pide confirmar y llama `alSi(boton)`; al cancelar, el foco vuelve
   *  al ⋯. `g`: grupo. */
  function menuAbandonar(g, alSi, km) {
    const t = (k) => T("sitio.viaje." + k);
    return menuRuta(t("menu"), t("abandonar"), (button) => {
      let confirmed = false;
      dialogoConfirma(t("abandonar_t"), textoAbandonar(g, km), t("abandonar_si"), t("abandonar_no"),
        () => { confirmed = true; alSi(button); },
        () => { if (!confirmed) button.focus(); });
    });
  }
  /** First week of a route the group chose: a visible «Cambiar de ruta» for who may change it (same permission as the ⋯ menu action),
   *  and one line saying who can for the rest. Same confirm as the menu; the card height does not depend on who looks (the line and the
   *  button take the same slot). */
  function cambiarVisible(puede, alSi, adminNombre, km) {
    const t = (k) => T("sitio.viaje." + k);
    if (!puede) {
      const linea = adminNombre ? T("sitio.viaje.g_cambiar_quien_con", { nombre: adminNombre }) : t("g_cambiar_quien");
      return h("p", { class: "v-mini v-cambiar", id: "v-cambiar" }, linea);
    }
    const boton = DS.boton(t("abandonar"), { variante: "sec", id: "v-cambiar", onclick: () => {
      let confirmed = false;
      dialogoConfirma(t("g_cambiar_t"), textoAbandonar(true, km), t("g_cambiar_si"), t("abandonar_no"),
        () => { confirmed = true; alSi(boton); },
        () => { if (!confirmed) boton.focus(); });
    } });
    return h("div", { class: "v-cambiar" }, boton);
  }
  const LOCK_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" focusable="false">'
    + '<rect x="5" y="11" width="14" height="9" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>';
  /** A route whose level is not open: the lock and why (short text from Python), inside the card itself. */
  function insigniaCerrada(motivo) {
    const candado = h("span", { class: "v-cand", "aria-hidden": "true" });
    candado.innerHTML = LOCK_SVG;
    return h("em", { class: "v-ins cerrada" }, candado, motivo);
  }
  /** Saved km as text: whole km, tenths of a mile. */
  const enteros = (km) => (U.mi() ? U.dist(km, 1) : Math.floor(km));
  function insignia(x) {
    if (x.locked) return insigniaCerrada(x.motivo || "");
    // un regreso a medias (abandonado): sus km siguen guardados
    if (x.puede_regreso && x.regreso_km >= 1 && x.regreso_km < x.km)
      return h("em", { class: "v-ins suave" }, T("sitio.viaje.guardado_regreso", { km: enteros(x.regreso_km) }));
    // change mode: Python wrote what the route would start with (and «casi terminada» past half)
    // the recommended route says so even when it would start with km already done (one badge per card)
    if (x.recomendada && !x.hecha) return h("em", { class: "v-ins" }, T("sitio.viaje.recomendada"));
    if (x.llevaria) return h("em", { class: x.llevaria.casi ? "v-ins" : "v-ins suave" }, x.llevaria.texto);
    if (x.hecha) return h("em", { class: "v-ins ok" }, T("sitio.viaje.hecha"));
    if (x.avance_km > 0) return h("em", { class: "v-ins suave" }, T("sitio.viaje.guardado", { km: enteros(x.avance_km) }));
    return null;
  }
  /** El botón para una ruta con el viaje sin ruta (tras abandonar): dice si se sigue, se repite o se empieza. */
  const textoSinRuta = (x) =>
    T(x.avance_km > 0 ? "sitio.viaje.seguir_esta" : x.hecha ? "sitio.viaje.otra_vez" : "sitio.viaje.empezar_esta");
  /** Lo que se manda al elegir una ruta: su id base y, con selector a la vista, la versión elegida (Python arma el id). */
  const camposElegir = (d, est, id, sentido) => {
    const x = d.rutas.find((r) => r.id === id) || {};
    const version = d.puede_version ? { version: est.version || d.version || "correr" } : {};
    return { pais: d.pais.id, ruta: d.puede_version && x.base ? x.base : id, ...version, ...(sentido ? { sentido } : {}) };
  };
  /** Tras elegir: el foco va al botón de esa ruta en la fila o, si ya solo se ve ella, a sus datos. */
  const enfocarElegida = (raiz, id) => {
    const target = raiz.querySelector("#v-fila-" + id) || raiz.querySelector("#v-datos");
    if (target) target.focus({ preventScroll: true });
  };
  /** La ruta que se ve al abrir: la del viaje en curso; recién llegado o sin viaje, la recomendada (la siguiente, no la ya hecha). */
  const rutaInicial = (d) => {
    const recomendada = d.rutas.find((x) => x.id === d.recomendada) || d.rutas.find((x) => x.recomendada);
    const primera = d.estado === "llego" && recomendada ? recomendada : d.ruta || recomendada || d.rutas[0];
    return primera.id;
  };
  /** Deja a la vista el botón de la ruta mostrada moviendo solo la fila (nunca la página). */
  function aLaVista(fila, b) {
    if (!fila.clientWidth || !b) return;
    const rowRect = fila.getBoundingClientRect();
    const buttonRect = b.getBoundingClientRect();
    const margin = 16;
    if (buttonRect.left < rowRect.left + margin) fila.scrollLeft -= rowRect.left + margin - buttonRect.left;
    else if (buttonRect.right > rowRect.right - margin) fila.scrollLeft += buttonRect.right - rowRect.right + margin;
  }
  /** La tarjeta del mapa con la fila de rutas debajo, igual para Tu viaje y el del grupo. Tocar una ruta solo la muestra: cambian el mapa,
   *  la etiqueta y los datos, sin guardar nada ni reconstruir la tarjeta. Los datos de todas las rutas van encimados en la misma casilla,
   *  así la tarjeta mide siempre lo de la más alta. Con una ruta en curso solo está esa: sin fila y sin botón, pero sí el de «Ver zona»
   *  (el mapa de todas las rutas, con la tuya resaltada).
   *  `mira` ({id, todo}) = lo que se está viendo; `est.fila` guarda el desplazamiento entre repintados.
   *  Una ruta con `puede_regreso` tiene dos botones («Hacer la ida» y «Hacer el regreso») en el lugar del de siempre.
   *  `o`: { tramos(x), leyenda(x), llegada() (tapa el mapa en la ruta recién terminada), boton(x, sentido) -> {texto, alTocar(boton)},
   *  menu() (el ⋯ de la ruta en curso; sin él no hay), corredores(x) -> {lista: [{foto, color}], resto, k} (quién va en el mapa),
   *  quien ("p" | "g<id>", para recordar lo visto), kmAntes(x) (los km antes de lo último que se sumó: da el ↻ de repetir la carrera;
   *  undefined = sin botón), paso (clave del letrero al pasar por un lugar), repetir(tipo, x, boton) (los botones junto al mapa; `llegada`
   *  los recibe para ponerlos en su pantalla), sola (la escena que sale sola, ver `escenaSola`), titulo, sub, aviso }; todo menos `sub` y
   *  `aviso` puede faltar. Devuelve {nodo, montar(), cierraSola()}: `montar` va ya puesta en la página; `cierraSola`,
   *  al cerrarse `sola`. */
  // crosshair: back to where the zoomed map opens
  const CENTER_ICON = '<svg viewBox="0 0 24 24" focusable="false" aria-hidden="true" fill="none" stroke="currentColor"'
    + ' stroke-width="1.75" stroke-linecap="round"><circle cx="12" cy="12" r="6.5"/><path d="M12 2.5v4M12 17.5v4M2.5 12h4M17.5 12h4"/>'
    + '<circle cx="12" cy="12" r="1.6" fill="currentColor" stroke="none"/></svg>';
  /** «Mi monito ›»: la liga de la derecha del renglón bajo el mapa (el mismo lugar en el personal y en el de grupo; el renglón ya
   *  existe, no suma altura). Abre #monito/<zona> con el país que se mira. Solo con una ruta en curso o recién terminada; nada en el
   *  sitio del coach. */
  const puedeMonito = (d) =>
    ["en_camino", "llego"].includes(d.estado) && !!d.pais && !!d.pais.id && !(typeof deCoach === "function" && deCoach());
  function monitoLiga(d) {
    if (!puedeMonito(d)) return null;
    return h("a", { class: "v-monito", id: "v-monito", href: `#monito/${d.pais.id}` }, T("sitio.viaje.hoy_monito"));
  }
  /** Los km antes de lo último que se sumó, de la tarjeta de Hoy de esa misma ruta y sentido (`ui.viaje` o una de `ui.viajes_grupo`);
   *  undefined si no hay nada que repetir. */
  const kmAntesDe = (c, x) => (c && c.estado === "en_camino" && c.ruta_id === x.id && c.sentido === x.sentido
    && typeof c.km_antes === "number" ? c.km_antes : undefined);
  const kmAntesPersonal = (x) => kmAntesDe(typeof ui === "function" ? ui().viaje : null, x);
  const kmAntesGrupo = (quien) => (x) =>
    kmAntesDe(typeof ui === "function" ? (ui().viajes_grupo || []).find((y) => "g" + y.grupo_id === quien) : null, x);
  function tarjetaViaje(d, mira, est, o) {
    const solo = d.estado === "en_camino";
    const elegida = () => d.rutas.find((x) => x.id === mira.id);
    const vistas = solo ? [elegida()] : d.rutas;   // las rutas que tiene la tarjeta
    const mapa = h("div", { class: "v-mapa" });
    holdGesture(mapa);
    const tira = typeof MAPA_VIDA !== "undefined" ? MAPA_VIDA.strip(d) : null;   // the «found N of M» strip, fixed height
    // the version the person looks at (running | walking): the km and the lines change, never any height; Python wrote both of each route
    const ver = () => est.version || d.version || "correr";
    const deVersion = (x) => (!solo && x.versiones && x.version !== ver() ? x.versiones[ver()] || null : null);
    const kmDe = (x) => (deVersion(x) || x).km;
    // the row the MAP draws: the picked version's own stops, km and view when Python sent them (the base row otherwise)
    const filaMapa = (x) => {
      const alt = deVersion(x);
      return alt && alt.fila ? { ...x, ...alt.fila, id: x.id, base: x.base, version: x.version, versiones: x.versiones } : x;
    };
    const nombreDe = (x) => (x.sentido === "regreso" ? x.vista.titulo : x.nombre);   // en el regreso manda el texto de Python
    // «Nivel 3 · 50 km» in the zones with a ladder, «313 km» in the others
    const kmTexto = (x) => {
      const km = U.dist(kmDe(x), 1);
      return x.nivel ? T("sitio.viaje.nivel_km", { n: x.nivel, km }) : T("sitio.viaje.km_ruta", { km });
    };
    const chicos = solo ? [] : d.rutas.map((x) => h("small", {}, kmTexto(x)));
    const botones = solo ? [] : d.rutas.map((x, j) => h("button", {
      type: "button", class: x.locked ? "v-ruta bloqueada" : "v-ruta", id: "v-fila-" + x.id, "aria-pressed": "false",
      onclick: () => { mira.id = x.id; mira.todo = false; o.aviso.textContent = ""; mostrar(); },
    }, svgDib(x.dibujo), h("span", { class: "v-rn" }, x.nombre), chicos[j], h("span", { class: "v-slot" }, insignia(x))));
    const fila = solo ? null : h("div", { class: "v-fila-rutas", role: "group", "aria-label": T("sitio.viaje.rutas_t") }, botones);
    const refs = [];   // the lines the version selector swaps, per panel
    // looking at other routes there is no version selector (`puede_version` false): the version line reserves nothing
    const sinSelector = d.puede_version === false;
    const hayVersion = !sinSelector || vistas.some((x) => x.vista.version);
    const paneles = vistas.map((x) => {
      const num = h("div", { class: "v-num" }, x.vista.resumen);
      const barra = barraNodo(x.vista.pct, nombreDe(x));
      const etq = h("p", { class: "v-version", hidden: !hayVersion }, x.vista.version || "");
      const sec = h("p", { class: "v-sec" }, x.vista.linea);
      const mini = h("p", { class: "v-mini" }, x.vista.mini);
      refs.push({ num, barra, etq, sec, mini });
      return h("div", { class: "v-panel", "data-ruta": x.id },
        num, barra, o.leyenda ? o.leyenda(x) : null, etq, sec, mini);
    });
    // the selector swaps the km and the lines Python wrote for the other version
    function ponerVersion() {
      vistas.forEach((x, j) => {
        const alt = deVersion(x);
        const nodes = refs[j];
        const own = x.vista;
        nodes.num.textContent = alt ? alt.resumen : own.resumen;
        nodes.barra.firstChild.style.width = (alt ? alt.pct : own.pct) + "%";
        nodes.etq.textContent = alt ? alt.etiqueta : own.version || "";
        nodes.sec.textContent = alt ? alt.linea : own.linea;
        nodes.mini.textContent = alt ? alt.mini : own.mini;
      });
      chicos.forEach((c, j) => { c.textContent = kmTexto(d.rutas[j]); });
    }
    const selector = o.boton && !solo && d.puede_version ? DS.segmento({
      id: "v-version", etiqueta: T("sitio.viaje.version_etq"), activo: ver(), clase: "ancha", modo: "grupo",
      onCambio: (id) => { est.version = id; ponerVersion(); pintarMapa(); },
      opciones: ["correr", "caminar"].map((id) => ({ id, texto: T("sitio.viaje.version_" + id) })),
    }) : null;
    const accion = o.boton && !solo ? DS.boton("", { id: "v-accion", onclick: () => o.boton(elegida()).alTocar(accion) }) : null;
    // change window: the same buttons say it is a change of route
    const textoHacer = (sentido, x) => T((d.cambio ? "sitio.viaje.cambiar_hacer_" : "sitio.viaje.hacer_") + sentido, { ruta: x.nombre });
    const dos = accion && d.rutas.some((x) => x.puede_regreso) ? ["ida", "regreso"].map((s) => {
      const texto = textoHacer(s, elegida());
      const b = DS.boton(texto, { id: "v-hacer-" + s, onclick: () => o.boton(elegida(), s).alTocar(b) });
      return b;
    }) : [];

    // big map with many towns: Python says how wide the close view is; here the factor is applied (1 = the whole map)
    function closeView(x) {
      const near = x.vista.cerca && !mira.todo ? x.vista.cerca : null;
      const factor = near ? zoomDe(d, x, near.ancho_km) : 1;
      const offered = !!near && factor > 1.2;
      const active = offered && !mira.lejos;
      return { near, offered, active, scale: active ? factor : 1 };
    }
    // «Ver zona» (all the routes) and back to the one looked at
    function zoomButton(x) {
      const key = !mira.todo ? "sitio.viaje.ver_todo" : d.ruta && x.id === d.ruta.id ? "sitio.viaje.ver_ruta" : "sitio.viaje.ver_una";
      const toggle = () => {
        mira.todo = !mira.todo;
        pintarMapa();
        mapa.querySelector("#v-zoom").focus({ preventScroll: true });
      };
      return h("button", { type: "button", id: "v-zoom", onclick: toggle }, T(key));
    }
    // only on the routes that open close up: «Ver todo» / «Acercar» (same place and size)
    function closeButton(active) {
      const toggle = () => {
        mira.lejos = active;
        pintarMapa();
        mapa.querySelector("#v-cerca").focus({ preventScroll: true });
      };
      const text = T(active ? "sitio.viaje.cerca_todo" : "sitio.viaje.cerca_acercar");
      return h("button", { type: "button", id: "v-cerca", class: "v-cerca", onclick: toggle }, text);
    }
    // only in the zoomed view, above the pill: back to the runner (or the group, or the start of a route with no progress)
    function centerButton(x, geo) {
      const group = String(o.quien).startsWith("g");
      const key = !x.vista.km ? "sitio.viaje.center_start" : group ? "sitio.viaje.center_group" : "sitio.viaje.center_me";
      const center = () => {
        if (typeof MAPA_VIDA !== "undefined") MAPA_VIDA.close();
        recenter(mapa.querySelector("svg"), geo);
      };
      const label = T(key);
      const button = h("button", { type: "button", id: "v-center", class: "v-center", "aria-label": label, title: label, onclick: center });
      button.innerHTML = CENTER_ICON;
      return button;
    }
    function pintarMapa() {
      const x = filaMapa(elegida());
      const v = x.vista;
      const reg = !mira.todo && x.sentido === "regreso";
      const side = lado(x, x.sentido, d.mapa.inicio);
      const sola = o.sola && !o.sola.listo && o.sola.x.id === x.id && o.sola.x.sentido === side.sentido ? o.sola : null;
      // recién terminada: antes corre hasta la meta, sin la pantalla de «llegaste» encima
      const corre = !!sola && !!sola.enMapa;
      const tapa = !!o.llegada && !!d.ruta && x.id === d.ruta.id && !mira.todo && !corre;
      if (mapa.parar) mapa.parar();
      if (tira) MAPA_VIDA.close();
      mapa.parar = null;
      mapa.repetir = null;
      const van = !mira.todo && o.corredores && typeof CORREDOR !== "undefined" ? o.corredores(x) : null;
      // Python says which places carry a name and whether it opens close up; here it only zooms (viewBox) or shows it all
      const view = closeView(x);
      const zk = view.scale;
      const geo = van && van.lista.length ? { cuerpo: cuerpoDe(van.lista.length, van.resto, van.k / zk) } : {};
      Object.assign(geo, {
        z: zk,
        lejos: !!view.near && !view.active,
        nombres: !mira.todo && v.nombres ? v.nombres : null,
        sin: view.offered ? "ad" : null,
        franja: view.active ? 58 / (mapa.clientWidth || 288) : 0,   // 58 px: the chips (8 + 44) and some air
      });
      const tramos = !mira.todo && o.tramos ? o.tramos(x) : null;
      const reps = o.repetir && !mira.todo ? botonesRepetir(side, (t, b) => o.repetir(t, side, b)) : [];
      if (reps.length && !tapa && !solo) geo.rep = { n: reps.length, k: W / (mapa.clientWidth || 288) / zk };
      geo.reg = reg;
      geo.ancho = mapa.clientWidth || 360;
      geo.datos = !mira.todo && v.datos ? v.datos : null;
      const rs = mira.todo ? d.rutas : [x];
      const alt = mira.todo ? d.textos.mapa_alt : v.mapa_alt;
      mapa.innerHTML = mapaSVG({ d, rs, ruta: x, km: v.km, todo: mira.todo, alt, tramos, geo });
      const svg = mapa.querySelector ? mapa.querySelector("svg") : null;
      if (mapa.setAttribute) mapa.setAttribute("class", "v-mapa" + (geo.vb ? " v-pan" : ""));
      if (svg && svg.addEventListener) {
        const vida = typeof MAPA_VIDA !== "undefined" && !mira.todo;
        toqueNombre(svg, mira.todo ? null : v.datos, mapa, vida ? { d, strip: tira } : null);
        if (vida) MAPA_VIDA.wire(mapa, svg, tira, d);
        if (geo.vb) {
          arrastre(svg, geo);
          geo.sigue = (P) => {
            geo.at = P;
            if (!geo.movido) ponerVB(svg, geo.vb, P[0], P[1]);
          };
        }
      }
      const zoomToggle = zoomButton(x);
      // el ↻ de la carrera del monito: otra pastilla de la fila de arriba, la última (solo con la ruta en curso y sus corredores en
      // el mapa)
      const runAgain = (k) => { if (mapa.repetir) mapa.repetir(k); };
      const withRepeat = solo && !mira.todo && !tapa && geo.cuerpo && o.kmAntes;
      const repetir = withRepeat ? DS.repetirViaje(o.kmAntes(x), v.km, runAgain) : null;
      // the chip says only the destination («Campeche»): «Mérida → Campeche» got cut next to the other chips; the full route is the tooltip
      const route = x.nombre;
      const etq = h("span", { class: "v-etq", title: T("sitio.viaje.de_a", { inicio: d.mapa.inicio.nombre, ruta: x.nombre }) },
        mira.todo ? d.pais.nombre : reg ? v.titulo : route);
      // con una ruta en curso los botones de repetir ocupan la izquierda: «Ver zona» va a la derecha (al ver la zona ya no hay de
      // esos botones)
      let chips;
      if (tapa) chips = [h("span", {}), etq];
      else if (!solo || mira.todo) chips = [zoomToggle, etq];
      else chips = [reps.length ? h("div", { class: "v-rep" }, reps) : h("span", {}), etq, zoomToggle, repetir];
      mapa.append(h("div", { class: "v-chips" }, ...chips));
      if (view.offered) mapa.append(closeButton(view.active));
      if (geo.vb) mapa.append(centerButton(x, geo));
      if (geo.esquina) mapa.append(h("div", { class: "v-rep en-" + geo.esquina }, reps));
      if (tapa) mapa.append(o.llegada(reps));
      // solo corre (y recuerda) el mapa de la ruta en curso o recién terminada; mientras sale la escena de salida, espera quieto
      const recuerda = (corre || (solo && !(sola && sola.tipo === "salida"))) && d.ruta && x.id === d.ruta.id;
      const alMeta = corre ? () => sola.lanzar(cierraSola) : null;
      // en el regreso el camino y los lugares van al revés: el corredor sale del destino y mira hacia donde avanza sobre la curva
      if (geo.cuerpo) ponerCorredor(mapa, {
        ...van, k: van.k / zk, u: 1 / zk, sigue: geo.sigue, vb: geo.vb, C: geo.C, muestras: geo.muestras, rep: geo.rep, cam: geo.cam,
        cuerpo: geo.cuerpo, mio: puedeMonito(d) ? d.pais.id : null, ruta: reg ? rutaAlReves(x, d.mapa.inicio) : x, km: v.km, tramos,
        paso: o.paso, llave: recuerda ? llaveKm(o.quien, x.id, x.sentido) : null, alMeta,
      });
      else if (corre) mapa.parar = cuandoSeVea(mapa, alMeta);
    }
    // se repinta el mapa: queda la pantalla de «llegaste» o el corredor sale desde lo último visto
    function cierraSola() {
      if (mapa.isConnected === false) return;
      pintarMapa();
      const t = o.sola && o.sola.enMapa ? mapa.querySelector("#v-llego-t") : null;
      if (t) t.focus({ preventScroll: true });
    }
    function mostrar() {
      const x = elegida();
      const i = d.rutas.indexOf(x);
      pintarMapa();
      botones.forEach((b, j) => b.setAttribute("aria-pressed", String(i === j)));
      paneles.forEach((p, j) => p.classList.toggle("on", vistas[j] === x));
      if (accion) {
        accion.textContent = o.boton(x).texto;
        accion.hidden = !!x.puede_regreso;
        accion.disabled = !!x.locked || !!o.boton(x).quieta;   // a closed level can be looked at (its line says why), never chosen
        dos.forEach((b, k) => {
          b.hidden = !x.puede_regreso;
          b.textContent = textoHacer(["ida", "regreso"][k], x);
        });
      }
      ponerVersion();
      if (fila) aLaVista(fila, botones[i]);
    }
    // al ponerse en la página (y si la fila cambia de ancho): el desplazamiento de antes y la ruta mostrada a la vista
    function montar() {
      if (!fila) return;
      const acomodar = () => {
        if (!fila.clientWidth) return;
        if (est.fila && est.fila.pais === d.pais.id) fila.scrollLeft = est.fila.x;
        aLaVista(fila, botones[d.rutas.indexOf(elegida())]);
      };
      acomodar();
      const remember = () => { if (fila.clientWidth) est.fila = { pais: d.pais.id, x: fila.scrollLeft }; };
      fila.addEventListener("scroll", remember, { passive: true });
      if (typeof ResizeObserver !== "undefined") new ResizeObserver(acomodar).observe(fila);
    }
    mostrar();
    const datos = h("div", {
      class: "v-paneles", id: solo ? "v-datos" : null, tabindex: solo ? "-1" : null, role: solo ? "group" : null,
      "aria-label": solo ? nombreDe(elegida()) : null,
    }, paneles);
    const variante = h("p", { class: "v-variante" }, h("span", {}, d.pais.variante || ""), monitoLiga(d));
    const cuerpo = h("div", { class: "v-cuerpo" },
      o.titulo && !solo ? h("h2", {}, o.titulo) : null,
      datos,
      o.aviso,
      solo ? null : h("p", { class: "v-mini" }, o.sub),
      solo && o.cambiar ? o.cambiar() : null,
      solo && o.menu ? o.menu() : null);
    // the action row is the card's last child (not inside the body): it sticks above the bottom bars for the whole card
    const notaVersion = selector ? h("p", { class: "v-version-nota" }, T("sitio.viaje.version_nota")) : null;
    const acciones = accion ? h("div", { class: "v-acciones" }, selector, accion, dos) : null;
    // the note stays OUTSIDE the sticky block (28 px less pinned over the route cards), right above it
    const nodo = h("section", { class: "v-card" }, mapa, tira, variante, fila, cuerpo, acciones ? notaVersion : null, acciones);
    return { nodo, montar, cierraSola };
  }
  /** El país (Yucatán | Holanda): solo con el viaje sin ruta (sin empezar, abandonada o recién terminada) y si hay más de uno. Mide
   *  siempre lo mismo (un segmento). Elegir pide `GET <urlVer>?pais=<id>` y repinta con la respuesta (`previa`: se ven las rutas de ese
   *  país antes de elegir). Con el interruptor de los viajes en orden, sus viajes salen también aquí (`alOrden(id)` los abre, sin
   *  pedir nada) y el segmento sale con cualquier estado. */
  function paisNodo(d, urlVer, repintar, falla, alOrden = null) {
    const ordenados = alOrden && typeof VIAJE_ORDEN !== "undefined" ? ((d.orden || {}).viajes || []) : [];
    const sinRuta = ["sin_empezar", "sin_ruta", "llego"].includes(d.estado);
    if (!ordenados.length && (!(d.paises || []).length || d.paises.length < 2 || !sinRuta)) return null;
    const opciones = [...(d.paises || []).map((x) => ({ id: x.id, texto: x.corto })),
      ...ordenados.map((x) => ({ id: x.pais, texto: x.nombre }))];
    const caja = DS.segmento({
      id: "v-pais", etiqueta: T("sitio.viaje.pais_etq"), activo: d.pais.id, clase: "ancha", modo: "grupo", opciones,
      onCambio: async (id) => {
        if (id === d.pais.id) return;
        if (ordenados.some((x) => x.pais === id)) {
          alOrden(id);
          return;
        }
        try {
          const resp = await fetch(`${urlVer}?pais=${encodeURIComponent(id)}`,
            { credentials: "same-origin", headers: { Accept: "application/json" } });
          if (!resp.ok) throw new Error(String(resp.status));
          repintar(await resp.json(), "v-pais-" + id);
        } catch (e) {
          falla();
          caja.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.id === d.pais.id)));
        }
      },
    });
    caja.querySelectorAll("button").forEach((b) => { b.id = "v-pais-" + b.dataset.id; });
    return caja;
  }
  /** El viaje en orden que se está mirando (Baja California, con el interruptor prendido): el que va en curso mientras nadie elija
   *  otra cosa (`est.zona`: undefined = decide el viaje; null = un viaje de siempre; un id = ese viaje en orden).
   *  null = la pantalla de siempre. */
  function viajeEnOrden(d, est) {
    const viajes = (d.orden || {}).viajes || [];
    if (!viajes.length || typeof VIAJE_ORDEN === "undefined") return null;
    if (est.zona === undefined) est.zona = (viajes.find((x) => x.activo) || {}).pais || null;
    return viajes.find((x) => x.pais === est.zona) || null;
  }
  /** Pinta un viaje en orden (personal o de grupo) con lo de aquí: pedir, confirmar, el selector de viajes y el regreso a lo demás. */
  function pintarOrden(raiz, d, trip, ops, est, grupo) {
    const urlVer = (ops.url || "/api/viaje/elegir").replace(/\/elegir$/, "");
    const pintarDe = grupo ? pintarGrupo : pintar;
    const repintar = (nuevo) => pintarDe(raiz, nuevo, { ...ops, estado: est, mensaje: "" });
    const aPais = async (id) => {
      const url = `${urlVer}?pais=${encodeURIComponent(id)}`;
      const resp = await fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } });
      if (!resp.ok) throw new Error(String(resp.status));
      est.zona = null;
      pintarDe(raiz, await resp.json(), { ...ops, estado: est, mensaje: "" }, "v-pais-" + id);
    };
    const selector = () => {
      const opciones = [...(d.paises || []).map((x) => ({ id: x.id, texto: x.corto })),
        ...d.orden.viajes.map((x) => ({ id: x.pais, texto: x.nombre }))];
      const marcar = (b) => b.setAttribute("aria-pressed", String(b.dataset.id === trip.pais));
      const volver = () => caja.querySelectorAll("button").forEach(marcar);
      const caja = DS.segmento({
        id: "v-pais", etiqueta: T("sitio.viaje.pais_etq"), activo: trip.pais, clase: "ancha", modo: "grupo", opciones,
        onCambio: (id) => {
          if (id === trip.pais) return;
          if (d.orden.viajes.some((x) => x.pais === id)) {
            est.zona = id;
            repintar(d);
            return;
          }
          aPais(id).catch(volver);
        },
      });
      caja.querySelectorAll("button").forEach((b) => { b.id = "v-pais-" + b.dataset.id; });
      Promise.resolve().then(() => {   // with four chips the active one may be off the screen: bring it in view
        const activo = caja.querySelector('[aria-pressed="true"]');
        if (activo && activo.scrollIntoView) activo.scrollIntoView({ block: "nearest", inline: "center" });
      });
      return caja;
    };
    const avisa = (nuevo) => {
      if (grupo) {
        if (ops.alElegir) ops.alElegir();
        return;
      }
      window.dispatchEvent(new CustomEvent("viaje:cambio", { detail: { llegada: !!nuevo.llegada_ahora } }));
    };
    if (!est.nivel) est.nivel = "mapa";
    const quienes = () => (grupo ? { lista: [{}], resto: 0 }
      : { lista: [{ foto: d.foto, reloj: d.reloj, viste: d.viste, mascota: d.mascota }], resto: 0 });
    /** Mapa | Pasaporte, the same two tabs as the other zones (only when there is a passport). */
    const nivel = () => {
      const caja = DS.segmento({
        id: "v-nivel", etiqueta: T("sitio.viaje.nivel_etq"), activo: est.nivel, clase: "ancha",
        opciones: [{ id: "mapa", texto: T("sitio.viaje.nivel_mapa") }, { id: "pasaporte", texto: T("sitio.viaje.nivel_pas") }],
        onCambio: (id) => {
          est.nivel = id;
          if (id === "pasaporte" && window.usoPantalla) window.usoPantalla("pasaporte");
          repintar(d);
        },
      });
      caja.querySelectorAll("button").forEach((b) => { b.id = "v-nivel-" + (b.dataset.id === "mapa" ? "mapa" : "pas"); });
      return caja;
    };
    const pasaporte = () => pasaporteNodo(d.pasaporte, est, {
      quien: quienes().lista[0],
      repetir: (t, q, x, volver) => verEscena(t, x, { quien: grupo ? q.id.split("/")[2] : "p", grupo: !!q.grupo, ...quienes(), volver }),
    });
    /** The trips this person (or group) can pick, with where they left each one: Python decided every line. */
    const viajes = () => {
      const clave = (x) => `sitio.viaje.orden.otro${grupo ? "_g" : ""}_${x}`;
      const dondeOrden = (x) => (x.activo ? T(clave("aqui")) : x.completo ? T(clave("listo"))
        : x.retoma ? VIAJE_ORDEN.textoIbas(x, { grupo }) : T(clave("sin_empezar")));
      return [...(d.paises || []).map((x) => ({ id: x.id, nombre: x.corto, aqui: false, linea: T("sitio.viaje.orden.otro_clasico") })),
        ...d.orden.viajes.map((x) => ({ id: x.pais, nombre: x.nombre, aqui: !!x.activo, linea: dondeOrden(x) }))];
    };
    const irAViaje = (id) => {
      if (d.orden.viajes.some((x) => x.pais === id)) {
        est.zona = id;
        repintar(d);
        return;
      }
      aPais(id).catch(() => {});
    };
    VIAJE_ORDEN.pintar(raiz, trip, {
      grupo, csrf: ops.csrf, url: ops.url || "/api/viaje/elegir", puedeElegir: grupo ? !!trip.puede_elegir : true,
      adminNombre: d.admin_nombre, personas: d.n_personas, entraste: trip.entraste, mensaje: ops.mensaje,
      corredor: grupo ? {} : { foto: d.foto, reloj: d.reloj, viste: d.viste, mascota: d.mascota },
      pedir: pedirViaje, confirmar: dialogoConfirma, repintar, selector, alElegir: avisa,
      nivel: d.pasaporte ? nivel : null, pasaporte: d.pasaporte ? pasaporte : null, viajes, irAViaje,
      estado: Object.assign(est.orden || (est.orden = {}), { nivel: est.nivel }),
    });
  }
  /** From the Hoy notice's «Cambiar mi viaje» (`window.VIAJE_CAMBIAR` = tap time, valid 15 s): opens the picker at once. */
  function abrirCambioPedido(raiz, d) {
    const pedido = window.VIAJE_CAMBIAR;
    window.VIAJE_CAMBIAR = 0;
    const reciente = pedido && Date.now() - pedido < 15000;
    const mirando = !!(d.textos && d.textos.mirando);
    const boton = reciente && d.cambio && !mirando ? raiz.querySelector("#v-mirar") : null;
    if (boton) boton.click();
  }
  /** «Ver otras rutas» (viaje en camino) y «Volver a mi ruta» (ya mirando): un solo renglón de botón en el mismo lugar, así abrir y
   *  cerrar no cambian la altura. Pide `GET <urlVer>[?pais=<id>]`; Python manda `textos.mirando` solo al mirar. Nada se guarda. */
  function mirarNodo(d, urlVer, repintar, falla, grupo = false) {
    const mirando = !!(d.textos && d.textos.mirando);
    if (!mirando && d.estado !== "en_camino") return null;
    const onTap = async () => {
      try {
        const url = mirando ? urlVer : `${urlVer}?pais=${encodeURIComponent(d.pais.id)}`;
        const resp = await fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } });
        if (!resp.ok) throw new Error(String(resp.status));
        repintar(await resp.json(), "v-mirar");
      } catch (e) { falla(); }
    };
    // auto-started route: looking IS the change; the label says whose trip it is (the group's tab or «Tu viaje»)
    const verOtras = d.cambio
      ? (grupo ? "sitio.viaje.cambiar_grupo" : "sitio.viaje.cambiar_mio")
      : (grupo ? "sitio.viaje.ver_otras_grupo" : "sitio.viaje.ver_otras_mio");
    const label = T(mirando ? "sitio.viaje.volver_ruta" : verOtras);
    const b = DS.boton(label, { id: "v-mirar", variante: "sec", onclick: onTap });
    return h("div", { class: "v-mirar" }, b);
  }
  function barraNodo(pct, etiqueta) {
    const barra = h("div", {
      class: "v-barra", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(Math.round(pct)),
      "aria-label": etiqueta,
    }, h("i", {}));
    barra.firstChild.style.width = pct + "%";
    return barra;
  }

  /** Pinta Tu viaje en `raiz` con la respuesta de /api/viaje. `ops`: { csrf, url } para elegir ruta. */
  function pintar(raiz, d, ops = {}, foco0 = null) {
    const url = ops.url || "/api/viaje/elegir";
    const mira = { id: rutaInicial(d), todo: false };
    let enviando = false;
    const est = ops.estado || (ops.estado = { nivel: "mapa" });
    const enOrden = viajeEnOrden(d, est);
    if (enOrden) {
      pintarOrden(raiz, d, enOrden, ops, est, false);
      return;
    }
    const ruta = d.ruta;
    const llego = d.estado === "llego";
    const vacio = d.estado === "sin_empezar";
    const suelto = d.estado === "sin_ruta";
    const previa = !!d.previa;
    const urlVer = url.replace(/\/elegir$/, "");
    const aviso = h("p", { class: ops.mensaje ? "v-aviso v-ok" : "v-aviso", role: "alert" }, ops.mensaje || "");
    const quienes = () => ({ lista: [{ foto: d.foto, reloj: d.reloj, viste: d.viste, mascota: d.mascota }], resto: 0 });
    const sola = solaPersonal(d, quienes);

    async function guardar(destino, campos, boton, enfocar) {
      if (enviando) return;
      enviando = true;
      aviso.textContent = "";
      aviso.classList.remove("v-ok");
      raiz.classList.add("ocupado");
      try {
        const nuevo = await pedirViaje(destino, ops.csrf, campos);
        // Hoy se pone al día (línea de Tu viaje)
        // leftover km may have finished the route on the spot: Hoy celebrates that arrival
        window.dispatchEvent(new CustomEvent("viaje:cambio", { detail: { llegada: !!nuevo.llegada_ahora } }));
        enviando = false;
        raiz.classList.remove("ocupado");
        const empezo = vacio && !previa && nuevo.estado === "en_camino" && nuevo.ruta;
        const datosEmpezo = empezo ? { ruta: nuevo.ruta.nombre, total: fmt(nuevo.ruta.km, 0) } : null;   // confirms the start
        const mensaje = empezo ? T("sitio.viaje.empezo", datosEmpezo) : "";
        pintar(raiz, nuevo, { ...ops, estado: est, mensaje });
        enfocar(nuevo);
      } catch (e) {
        enviando = false;
        raiz.classList.remove("ocupado");
        aviso.textContent = e && e.status === 400 ? T("sitio.viaje.no_se_puede") : textoError(e, "sitio.viaje.fallo");
        if (aviso.scrollIntoView) aviso.scrollIntoView({ block: "nearest" });
        if (boton) boton.focus();
      }
    }
    const enviar = (id, boton, sentido) => guardar(url, camposElegir(d, est, id, sentido), boton, () => enfocarElegida(raiz, id));
    const abandonar = (boton) =>
      guardar(urlVer + "/abandonar", { ruta: ruta.id }, boton, (nuevo) => enfocarElegida(raiz, rutaInicial(nuevo)));
    // `previa` (otro país tras llegar) se comporta como «llegó»
    const elige = vacio && !previa;
    // el botón aparte, para la ruta que se está viendo
    function accion(x, sentido) {
      const actual = !!d.ruta && x.id === d.ruta.id;
      // the route already open: choosing it keeps it (the auto-start becomes a chosen trip)
      const keyOrChange = T(actual ? "sitio.viaje.quedarme_con_esta" : "sitio.viaje.cambiar_a_esta");
      const texto = d.cambio ? keyOrChange : elige ? T("sitio.viaje.empezar_este")
        : suelto ? textoSinRuta(x) : T(x.hecha ? "sitio.viaje.otra_vez" : "sitio.viaje.elegir_esta");
      return { texto, alTocar: (b) => enviar(x.id, b, sentido) };
    }
    function llegada(reps) {
      const verPas = d.pasaporte ? DS.boton(T("sitio.viaje.ver_pas"), { onclick: () => {
        est.nivel = "pasaporte";
        if (window.usoPantalla) window.usoPantalla("pasaporte");
        dibujar("v-nivel-pas");
        // el recién ganado va al final
        const lista = raiz.querySelector(".p-sellos");
        if (lista) lista.scrollTop = lista.scrollHeight;
      } }) : null;
      return pantallaLlego(d, reps, verPas);
    }

    // Mapa | Pasaporte, only when there is a passport
    function nivelNodo() {
      const nivel = d.pasaporte ? DS.segmento({
        id: "v-nivel", etiqueta: T("sitio.viaje.nivel_etq"), activo: est.nivel, clase: "ancha",
        opciones: [{ id: "mapa", texto: T("sitio.viaje.nivel_mapa") }, { id: "pasaporte", texto: T("sitio.viaje.nivel_pas") }],
        onCambio: (id) => {
          est.nivel = id;
          if (id === "pasaporte" && window.usoPantalla) window.usoPantalla("pasaporte");
          dibujar("v-nivel-" + (id === "mapa" ? "mapa" : "pas"));
        },
      }) : null;
      if (nivel) nivel.querySelectorAll("button").forEach((b) => { b.id = "v-nivel-" + (b.dataset.id === "mapa" ? "mapa" : "pas"); });
      return nivel;
    }

    function dibujar(foco) {
      soltarCorredor(raiz);
      soltarEspera(raiz);
      const nivel = nivelNodo();
      const pasaporte = d.pasaporte && est.nivel === "pasaporte";
      const mirando = !!(d.textos && d.textos.mirando);
      const corredores = () => {
        const q = quienes();
        return { ...q, lista: q.lista.map((c) => ({ ...c, yo: true })), k: 0.95 };
      };
      const tituloKey = mirando ? "sitio.viaje.mirando_t" : llego || previa ? "sitio.viaje.siguiente_t"
        : suelto ? "sitio.viaje.sin_ruta_t" : "sitio.viaje.empezar_t";
      const subKey = llego || previa ? "sitio.viaje.siguiente_x" : suelto ? "sitio.viaje.sin_ruta_x" : "sitio.viaje.rutas_x";
      const tarjeta = pasaporte ? null : tarjetaViaje(d, mira, est, {
        llegada: llego ? llegada : null, boton: mirando && !d.cambio ? null : accion, aviso, menu: () => menuAbandonar(false, abandonar),
        corredores, quien: "p", kmAntes: kmAntesPersonal, paso: "sitio.viaje.paso", sola,
        repetir: (t, x, volver) => verEscena(t, x, { quien: "p", ...quienes(), volver }),
        titulo: T(tituloKey),
        sub: mirando ? d.textos.mirando : T(subKey),
      });
      const repintar = (nuevo, foco) => pintar(raiz, nuevo, { ...ops, estado: est, mensaje: "" }, foco);
      const falla = () => { aviso.textContent = T("sitio.viaje.fallo"); };
      const alOrden = (id) => { est.zona = id; pintar(raiz, d, { ...ops, estado: est, mensaje: "" }); };
      const pais = pasaporte ? null : paisNodo(d, urlVer, repintar, falla, alOrden);
      const mirar = pasaporte ? null : mirarNodo(d, urlVer, repintar, falla);
      const libreta = pasaporte ? pasaporteNodo(d.pasaporte, est, {
        quien: quienes().lista[0],
        repetir: (t, q, x, volver) => verEscena(t, x, { quien: q.id.split("/")[2], grupo: !!q.grupo, ...quienes(), volver }),
      }) : null;
      // changing an auto-started trip: the button goes above the card, where nobody has to scroll past the bars to find it
      const arriba = d.cambio && mirar && !(d.textos && d.textos.mirando);
      const cuerpo = () => [pais, arriba ? mirar : null, tarjeta.nodo, arriba ? null : mirar];   // not built for the passport (no card)
      raiz.replaceChildren(h("div", { class: "v-raiz" }, nivel, libreta || cuerpo()));
      if (tarjeta) tarjeta.montar();
      if (foco) {
        const target = raiz.querySelector("#" + foco);
        if (target) target.focus({ preventScroll: true });
      }
      if (!pasaporte) esperarSola(raiz, sola, tarjeta);   // the scene waits for the map: the passport is what was asked for
    }
    dibujar(foco0);
    abrirCambioPedido(raiz, d);
  }

  /** La pantalla de «llegaste» sobre el mapa; los botones de repetir van a los lados del dibujo (no le suman alto). */
  function pantallaLlego(d, reps = [], extra = null) {
    const de = (t) => reps.find((b) => b.dataset.tipo === t) || h("span", {});
    const meta = d.ruta.sentido === "regreso" ? d.mapa.inicio.dibujo : d.ruta.dibujo;
    const fila = h("div", { class: "v-llego-fila" }, reps.length ? de("salida") : null, svgDib(meta), reps.length ? de("llegada") : null);
    return h("div", { class: "v-llego" }, fila,
      h("h2", { id: "v-llego-t", tabindex: "-1" }, d.textos.llego_t), h("p", {}, d.textos.llego_x), extra);
  }
  /** La escena pendiente sale al verse la pantalla; si antes toca correr en el mapa, la tarjeta del mapa la lanza al llegar. */
  function esperarSola(raiz, sola, tarjeta) {
    if (sola && !sola.lanzada && !(sola.enMapa && tarjeta))
      raiz.espera = cuandoSeVea(raiz, () => sola.lanzar(tarjeta ? tarjeta.cierraSola : null));
  }
  const soltarEspera = (raiz) => { if (raiz.espera) raiz.espera(); raiz.espera = null; };

  /** Tu viaje de grupo (#juntos/<id>/viaje) con la respuesta de /api/grupos/<id>/viaje.
   *  `ops`: { csrf, url (POST), alElegir(), recargar(mensaje), mensaje, estado }.
   *  Con `pasaporte` (el de quien mira) lleva el mismo Mapa | Pasaporte que el viaje personal. Quien no administra puede tocar y mirar las
   *  rutas, sin el botón de elegir; las escenas las ve igual, una vez cada quien. */
  function pintarGrupo(raiz, d, ops = {}, foco0 = null) {
    const url = ops.url || "";
    const vacio = d.estado === "sin_empezar";
    const llego = d.estado === "llego";
    const suelto = d.estado === "sin_ruta";
    const puede = !!d.puede_elegir;
    const previa = !!d.previa;
    const urlVer = url.replace(/\/elegir$/, "");
    const mira = { id: rutaInicial(d), todo: false };
    const est = ops.estado || (ops.estado = {});
    if (!est.nivel) est.nivel = "mapa";
    const enOrden = viajeEnOrden(d, est);
    if (enOrden) {
      pintarOrden(raiz, d, enOrden, ops, est, true);
      return;
    }
    let enviando = false;
    const arranca = (d.textos && d.textos.arranca) || "";   // «The trip starts with 6.2 km»: decided in Python
    const avisoTexto = ops.mensaje || arranca;
    const aviso = h("p", { class: avisoTexto ? "v-aviso v-ok" : "v-aviso", role: "alert" }, avisoTexto);

    async function guardar(destino, campos, boton, enfocar) {
      if (enviando) return;
      enviando = true;
      aviso.textContent = "";
      aviso.classList.remove("v-ok");
      raiz.classList.add("ocupado");
      try {
        const nuevo = await pedirViaje(destino, ops.csrf, campos);
        enviando = false;
        raiz.classList.remove("ocupado");
        // la tarjeta de la página del grupo se pone al día (no es la línea de Hoy)
        if (ops.alElegir) ops.alElegir();
        const empezo = vacio && !previa && nuevo.estado === "en_camino" && nuevo.ruta;
        const mensaje = empezo ? T("sitio.viaje.g_empezo", { ruta: nuevo.ruta.nombre, total: fmt(nuevo.ruta.km, 0) }) : "";
        pintarGrupo(raiz, nuevo, { ...ops, mensaje });
        enfocar(nuevo);
      } catch (e) {
        enviando = false;
        raiz.classList.remove("ocupado");
        if (e && e.status === 403 && ops.recargar) {
          aviso.textContent = T("sitio.viaje.g_sin_permiso");
          ops.recargar(T("sitio.viaje.g_sin_permiso"));
          return;
        }
        aviso.textContent = e && e.status === 400 ? T("sitio.viaje.no_se_puede") : textoError(e, "sitio.viaje.fallo");
        if (aviso.scrollIntoView) aviso.scrollIntoView({ block: "nearest" });
        if (boton) boton.focus();
      }
    }
    const enviar = (id, boton, sentido) => guardar(url, camposElegir(d, est, id, sentido), boton, () => enfocarElegida(raiz, id));
    // choosing a route starts or changes the trip of EVERYONE: ask first (a group of one has nobody else to ask about)
    function confirmarElegir(x, boton, sentido) {
      const people = d.n_personas || 0;
      if (people < 2) return enviar(x.id, boton, sentido);
      const alt = est.version && x.versiones && x.version !== est.version ? x.versiones[est.version] : null;
      const longitud = T("sitio.viaje.km_ruta", { km: U.dist((alt || x).km, 1) });
      const carried = x.llevaria && x.llevaria.km >= 0.1 ? U.dist(x.llevaria.km, 1) : 0;   // km already done: they move to the new route
      const lleva = d.cambio && carried ? " " + T("sitio.viaje.g_elegir_lleva", { km: fmt(carried, carried % 1 ? 1 : 0) }) : "";
      const texto = T("sitio.viaje.g_elegir_x", { ruta: x.nombre, km: longitud, n: people }) + lleva;
      let confirmed = false;
      dialogoConfirma(T("sitio.viaje.g_elegir_t"), texto, T("sitio.viaje.g_elegir_si"), T("sitio.viaje.abandonar_no"),
        () => { confirmed = true; enviar(x.id, boton, sentido); },
        () => { if (!confirmed && boton) boton.focus(); });
    }
    const abandonar = (boton) =>
      guardar(urlVer + "/abandonar", { ruta: d.ruta.id }, boton, (nuevo) => enfocarElegida(raiz, rutaInicial(nuevo)));
    // `previa` (otro país tras llegar) se comporta como «llegaron»
    const elige = vacio && !previa;
    function accion(x, sentido) {
      // change mode on the route they are already on: nothing to change, so the button says so and cannot be pressed
      const actual = !!d.cambio && !!d.ruta && x.id === d.ruta.id;
      const texto = actual ? T("sitio.viaje.g_van_en_esta")
        : d.cambio ? T("sitio.viaje.cambiar_a_esta") : elige ? T("sitio.viaje.g_empezar")
        : suelto ? textoSinRuta(x) : T(x.hecha ? "sitio.viaje.otra_vez" : "sitio.viaje.elegir_esta");
      return { texto, quieta: actual, alTocar: (b) => confirmarElegir(x, b, sentido) };
    }
    const tramos = (x) => [
      ...x.vista.personas.map((p) => ({ km: p.km, color: "g" + p.color })),
      ...(x.vista.otros.km > 0 ? [{ km: x.vista.otros.km, color: "g0" }] : []),
    ];

    // a quiénes y cuántos más lo decide Python (`peloton`)
    function corredores(x) {
      const pel = x.vista.peloton;
      if (!pel) return null;
      const lista = pel.corredores.filter((q) => q.mapa).map((q) =>
        ({ foto: q.foto, reloj: q.reloj, viste: q.viste, mascota: q.mascota, color: col("g" + q.color), yo: !!q.yo }));
      return { lista, resto: pel.mas_mapa, k: 0.8 };
    }
    const quien = "g" + ((url.match(/grupos\/([^/]+)\//) || [])[1] || "");
    // en las escenas salen hasta seis, y «+N» por el resto
    function enEscena(x) {
      const pel = x.vista.peloton || {};
      const lista = (pel.corredores || []).map((q) => ({ foto: q.foto, reloj: q.reloj, color: col("g" + q.color), yo: !!q.yo }));
      return { lista, resto: pel.mas || 0 };
    }
    const sola = solaGrupo(d, quien, enEscena);

    function leyenda(x) {
      const { personas, otros } = x.vista;
      const ranking = [...personas].sort((a, b) => (a.puesto || 0) - (b.puesto || 0));   // most km first (Python gives the position)
      const filas = ranking.map((p) =>
        ({ clase: "v-c" + p.color, nombre: p.yo ? T("sitio.viaje.g_tu") : p.nombre, km: p.km, foto: p.foto, color: p.color }));
      if (otros.km > 0) filas.push({ clase: "v-c0", nombre: T("sitio.viaje.g_otros"), km: otros.km });
      const cara = (f) => {
        if (f.color === undefined) return h("span", {});
        return DS.avatar({ iniciales: f.nombre.slice(0, 1).toUpperCase(), color: f.color, foto: f.foto });
      };
      const item = (f) => {
        const kmTexto = fmt(U.dist(f.km, 1), U.dist(f.km, 1) % 1 ? 1 : 0);
        const cifras = T("sitio.viaje.g_km_de", { km: kmTexto, total: U.total(x.km) });
        return h("li", {}, h("span", { class: "v-muestra " + f.clase, "aria-hidden": "true" }), cara(f),
          h("span", { class: "v-ln" }, f.nombre), h("span", { class: "v-lk" }, cifras));
      };
      return h("div", { class: "v-leyenda-caja" },
        h("ul", { class: "v-leyenda", "aria-label": T("sitio.viaje.g_leyenda") }, filas.map(item)),
        d.mi_tarde ? h("p", { class: "v-nota-parte" }, T("sitio.viaje.parte_desde_entrada")) : null);
    }

    // las escenas del pasaporte son de quien mira: sale solo él (su foto y su reloj, si salen en el pelotón)
    function solo() {
      const yo = d.rutas.flatMap((x) => (x.vista && x.vista.peloton ? x.vista.peloton.corredores : [])).find((q) => q.yo) || {};
      return { lista: [{ foto: yo.foto, reloj: yo.reloj }], resto: 0 };
    }
    function llegada(reps) {
      const verPas = d.pasaporte ? DS.boton(T("sitio.viaje.ver_pas"), { onclick: () => {
        est.nivel = "pasaporte";
        if (window.usoPantalla) window.usoPantalla("pasaporte");
        dibujar("v-nivel-pas");
        const lista = raiz.querySelector(".p-sellos");
        if (lista) lista.scrollTop = lista.scrollHeight;
      } }) : null;
      return pantallaLlego(d, reps, verPas);
    }

    // Mapa | Pasaporte, only when there is a passport
    function nivelNodo() {
      const nivel = d.pasaporte ? DS.segmento({
        id: "v-nivel", etiqueta: T("sitio.viaje.nivel_etq"), activo: est.nivel, clase: "ancha",
        opciones: [{ id: "mapa", texto: T("sitio.viaje.nivel_mapa") }, { id: "pasaporte", texto: T("sitio.viaje.nivel_pas") }],
        onCambio: (id) => {
          est.nivel = id;
          if (id === "pasaporte" && window.usoPantalla) window.usoPantalla("pasaporte");
          dibujar("v-nivel-" + (id === "mapa" ? "mapa" : "pas"));
        },
      }) : null;
      if (nivel) nivel.querySelectorAll("button").forEach((b) => { b.id = "v-nivel-" + (b.dataset.id === "mapa" ? "mapa" : "pas"); });
      return nivel;
    }

    function focusId(foco) {
      if (!foco) return;
      const target = raiz.querySelector("#" + foco);
      if (target) target.focus({ preventScroll: true });
    }

    function dibujar(foco) {
      soltarCorredor(raiz);
      soltarEspera(raiz);
      const nivel = nivelNodo();
      if (d.pasaporte && est.nivel === "pasaporte") {
        const libreta = pasaporteNodo(d.pasaporte, est, {
          quien: solo().lista[0],
          repetir: (t, q, x, volver) => verEscena(t, x, { quien: q.id.split("/")[2], grupo: !!q.grupo, ...solo(), volver }),
        });
        raiz.replaceChildren(h("div", { class: "v-raiz" }, nivel, libreta));
        focusId(foco);
        return;
      }
      const mirando = !!(d.textos && d.textos.mirando);
      const tituloKey = mirando ? "sitio.viaje.mirando_t" : previa || llego ? "sitio.viaje.g_siguiente_t"
        : suelto ? "sitio.viaje.g_sin_ruta_t" : "sitio.viaje.g_empezar_t";
      // what the line under the routes says when not just looking: members who cannot choose get their own texts
      const subKey = () => (!puede ? (suelto ? "sitio.viaje.g_sin_ruta_miembro" : "sitio.viaje.g_rutas_miembro")
        : llego || previa ? "sitio.viaje.g_siguiente_x" : suelto ? "sitio.viaje.g_sin_ruta_x" : "sitio.viaje.g_rutas_x");
      const tarjeta = tarjetaViaje(d, mira, est, {
        tramos: vacio ? null : tramos, leyenda: vacio ? null : leyenda, boton: puede && (!mirando || d.cambio) ? accion : null, aviso,
        corredores, quien, kmAntes: kmAntesGrupo(quien), paso: "sitio.viaje.g_paso", sola,
        repetir: (t, x, volver) => verEscena(t, x, { quien, grupo: true, ...enEscena(x), volver }),
        menu: puede && d.es_admin !== false ? () => menuAbandonar(true, abandonar, kmEnEstaRuta(d)) : null,
        cambiar: d.cambiar_semana
          ? () => cambiarVisible(puede && d.es_admin !== false, abandonar, d.admin_nombre, kmEnEstaRuta(d))
          : null,
        llegada: llego ? llegada : null,
        titulo: T(tituloKey),
        sub: mirando ? d.textos.mirando : T(subKey()),
      });
      const repintar = (nuevo, f) => pintarGrupo(raiz, nuevo, { ...ops, mensaje: "" }, f);
      const falla = () => { aviso.textContent = T("sitio.viaje.fallo"); };
      const alOrden = (id) => { est.zona = id; pintarGrupo(raiz, d, { ...ops, estado: est, mensaje: "" }); };
      const pais = paisNodo(d, urlVer, repintar, falla, alOrden);
      const mirar = mirarNodo(d, urlVer, repintar, falla, true);
      const arriba = d.cambio && mirar && !(d.textos && d.textos.mirando);   // see the personal page
      raiz.replaceChildren(h("div", { class: "v-raiz" }, nivel, pais, arriba ? mirar : null, tarjeta.nodo, arriba ? null : mirar));
      tarjeta.montar();
      focusId(foco);
      esperarSola(raiz, sola, tarjeta);
    }
    dibujar(foco0);
    abrirCambioPedido(raiz, d);
  }

  // `dib` y `sello`: también el catálogo (/diseno)
  return {
    pintar, pintarGrupo, nuevos, llegadaPendiente, desdeDe, piesDe, cuerpoDe, lugarLibre, dib, sello: selloSVG, giro: giroDe,
  };
})();
