// `DS`, navigation and floating pieces: header, menus, tabs, selectors, loading blocks, small menu, city bubble and replay button.
// Loads after componentes.js (needs `DS` and `dsShared`).
(() => {
  const { uid, fragmento, conBrillo } = dsShared;
  const { ico, marca, avatar, boton, botonIco } = DS;

  // ---------- navegación ----------

  /** Encabezado. Recibe { nombre, actualizado (texto o nodos), tema: "oscuro"|"claro", conAyuda, conMenu, menuAbierto, onAyuda,
   *  onTema, onMenu }. */
  const encabezado = ({
    nombre, actualizado, tema = "oscuro", conAyuda = true, conMenu = false, menuAbierto = false, onAyuda, onTema, onMenu,
  } = {}) =>
    h("header", { class: "encabezado" },
      h("div", { class: "encabezado-fila" }, marca(nombre),
        conAyuda ? botonIco("ayuda", T("sitio.ds.ayuda"), { onclick: onAyuda }) : null,
        onTema ? botonIco(tema === "oscuro" ? "sol" : "luna", T(tema === "oscuro" ? "sitio.ds.tema_claro" : "sitio.ds.tema_oscuro"),
          { onclick: onTema }) : null,
        conMenu ? botonIco("menu", T("sitio.ds.menu"), { expandido: menuAbierto, onclick: onMenu }) : null),
      actualizado ? h("p", { class: "act" }, actualizado) : null);

  /** Menú del ☰. Recibe { quien, items:[{texto, icono, href, actual, onclick} | {separador:true} | {titulo}] } (sin href = botón). */
  const menu = ({ quien, items = [] } = {}) =>
    h("nav", { class: "menu", "aria-label": T("sitio.ds.cuenta") }, quien ? h("p", { class: "menu-quien" }, quien) : null,
      items.map((it) => {
        if (it.separador) return h("hr");
        if (it.titulo) return h("p", { class: "menu-grupo" }, it.titulo);
        const hijos = [it.icono ? ico(it.icono) : null, it.texto];
        return it.href !== undefined
          ? h("a", { href: it.href, "aria-current": it.actual ? "page" : null, onclick: it.onclick }, ...hijos)
          : h("button", { type: "button", onclick: it.onclick }, ...hijos);
      }));

  /** Avance del onboarding. Recibe { pasos:[nombres], actual (índice desde 0), texto }. Devuelve la lista y su texto. */
  const pasos = ({ pasos: nombres = [], actual = 0, texto } = {}) => fragmento(
    h("ol", { class: "pasos", "aria-label": T("sitio.ds.avance") }, nombres.map((n, i) =>
      h("li", { class: i < actual ? "hecho" : i === actual ? "actual" : null, "aria-current": i === actual ? "step" : null }, n))),
    texto ? h("p", { class: "pasos-t" }, texto) : null);

  /** Pestañas secundarias. Recibe { etiqueta, opciones:[{id, texto}], activo, modo: "tabs"|"grupo", onCambio(id), id, clase }.
   *  En modo tabs: una sola pestaña en el orden de tabulación y flechas izquierda/derecha para moverse. */
  const segmento = ({ etiqueta, opciones: ops = [], activo, modo = "tabs", onCambio, id, clase } = {}) => {
    const tabs = modo === "tabs";
    const caja = h("div", { class: `segmento${clase ? ` ${clase}` : ""}`, id, role: tabs ? "tablist" : "group", "aria-label": etiqueta });
    const botones = () => [...caja.querySelectorAll("button")];
    const marcar = (cual) => botones().forEach((b) => {
      const on = b.dataset.id === String(cual);
      b.setAttribute(tabs ? "aria-selected" : "aria-pressed", String(on));
      if (tabs) b.tabIndex = on ? 0 : -1;
    });
    const elegir = (op, foco) => {
      marcar(op.id);
      if (foco) botones().find((b) => b.dataset.id === String(op.id)).focus();
      if (onCambio) onCambio(op.id);
    };
    caja.append(...ops.map((o, i) => h("button", {
      type: "button",
      role: tabs ? "tab" : null,
      "data-id": o.id,
      onclick: () => elegir(o, false),
      onkeydown: tabs ? (ev) => {
        const step = { ArrowRight: 1, ArrowLeft: -1 }[ev.key];
        if (step) {
          ev.preventDefault();
          elegir(ops[(i + step + ops.length) % ops.length], true);
        }
      } : null,
    }, o.texto)));
    marcar(activo);
    return caja;
  };

  /** Selector min / km de las gráficas y del bloque del plan: un segmento de dos botones que no cambia de tamaño al elegir.
   *  Recibe { etiqueta, activo ("min" o "km"), textos { min, km }, onCambio(id) }. */
  const selectorUnidad = ({ etiqueta, activo = "min", textos = { min: "min", km: "km" }, onCambio } = {}) =>
    segmento({
      etiqueta, modo: "grupo", clase: "unidad", activo,
      opciones: [{ id: "min", texto: textos.min }, { id: "km", texto: textos.km }], onCambio,
    });

  /** Abrir más detalle. Recibe { titulo (texto o nodos), sub, abierto, liga (estilo «Ver pasos»), clase } y los hijos. */
  const desplegable = ({ titulo, sub, abierto, liga, clase } = {}, ...hijos) =>
    h("details", { class: `desplegable${liga ? " liga-d" : ""}${clase ? ` ${clase}` : ""}`, open: !!abierto },
      h("summary", {}, titulo, sub ? " " : null, sub ? h("small", {}, `· ${sub}`) : null, ico("flecha-abajo")), ...hijos);

  /** Un solo botón que despliega varias acciones debajo (Enter o espacio abren y cierran; Esc cierra y regresa al botón). Recibe
   *  { texto, abierto, clase, onAlternar(abierto) } y las acciones (botones o ligas). */
  const botonDespliega = ({ texto, abierto = false, clase, onAlternar } = {}, ...acciones) => {
    const id = uid("bd");
    const interior = h("div", { class: "bd-panel-i" }, ...acciones);
    const panel = h("div", { class: `bd-panel${abierto ? " bd-abierto" : ""}`, id, inert: !abierto }, interior);
    const poner = (on) => {
      cab.setAttribute("aria-expanded", String(on));
      if (on) panel.classList.add("bd-abierto");
      else panel.classList.remove("bd-abierto");
      panel.inert = !on;
      if (onAlternar) onAlternar(on);
    };
    const cab = boton(texto, {
      variante: "sec", "aria-expanded": String(!!abierto), "aria-controls": id,
      onclick: () => poner(cab.getAttribute("aria-expanded") !== "true"),
    });
    cab.append(ico("flecha-abajo"));
    const onKeydown = (e) => {
      if (e.key === "Escape" && panel.classList.contains("bd-abierto")) {
        poner(false);
        cab.focus();
      }
    };
    return h("div", { class: `despliega${clase ? ` ${clase}` : ""}`, onkeydown: onKeydown }, cab, panel);
  };

  /** Barra de navegación inferior. Recibe { items:[{id, texto, icono, href, punto, nuevo}], actual (id) }.
   *  `punto`: la pestaña reserva su puntito de «nuevo» (fuera del flujo: no mueve nada); `nuevo` lo enciende (también con
   *  data-nuevo="true"). */
  const tabs = ({ items = [], actual } = {}) =>
    h("nav", { class: "tabs", "aria-label": T("sitio.ds.secciones") }, items.map((it) =>
      h("a", {
        href: it.href, "data-tab": it.id, "data-nuevo": it.punto ? String(!!it.nuevo) : null,
        "aria-current": it.id === actual ? "page" : null,
      }, ico(it.icono), it.texto, it.punto ? h("span", { class: "tab-punto", "aria-hidden": "true" }) : null)));

  /** Bloque de espera suave (shimmer): una forma gris donde algo todavía está cargando. `forma`: "linea" | "circulo" | "bloque";
   *  `ancho` y `alto` (CSS, opcionales). Vive dentro del espacio ya reservado (nunca cambia alturas) y es decorativo (aria-hidden).
   *  Con movimiento reducido queda quieto. */
  const esqueleto = ({ forma = "bloque", ancho = "", alto = "" } = {}) => {
    const shape = forma === "linea" ? "esq-linea" : forma === "circulo" ? "esq-circulo" : "esq-bloque";
    const node = h("span", { class: ["esq", shape].join(" "), "aria-hidden": "true" });
    if (ancho) node.style.width = ancho;
    if (alto) node.style.height = alto;
    return node;
  };
  /** The loading placeholder of a whole screen or box: skeleton pieces in the shape and space of what will come, so nothing jumps when
   *  the content arrives (it enters with the short fade of `sustituye` / `conFundido`). `forma`: "filas" (a list: avatar + two lines
   *  each), "tarjeta" (a card with a figure and lines), "grupo" (title, a row of faces, a card and rows), "persona" (face, name,
   *  a card and rows), "monito" (the big figure and a line), "chat" (bubbles and the writing box). `etiqueta` is the status text for
   *  screen readers (`role=status`, `aria-busy`). `pagina`: the screen's own width, centered. */
  const esqueletoPagina = (forma = "filas", etiqueta = "", { pagina = false } = {}) => {
    const linea = (ancho) => esqueleto({ forma: "linea", ancho: `${ancho}%` });
    const circulo = (lado) => esqueleto({ forma: "circulo", ancho: lado, alto: lado });
    const fila = (ancho) => h("div", { class: "esq-fila" }, circulo("2.25em"),
      h("div", { class: "esq-fila-txt" }, linea(ancho), linea(ancho - 22)));
    const filas = (anchos) => h("div", { class: "esq-filas" }, ...anchos.map(fila));
    const figura = (alto) => h("div", { class: "esq-figura" }, esqueleto({ forma: "bloque", alto }));
    const lineas = (...anchos) => h("div", { class: "esq-lineas" }, ...anchos.map(linea));
    const burbuja = (yo, ancho) => h("div", { class: `esq-burbuja${yo ? " yo" : ""}` },
      yo ? null : circulo("2em"), esqueleto({ forma: "bloque", ancho: `${ancho}%`, alto: "2.6em" }));
    const caras = h("div", { class: "esq-caras" }, ...[0, 1, 2].map(() => circulo("4em")));
    const filaChat = h("div", { class: "esq-chat" },
      burbuja(false, 58), burbuja(false, 40), burbuja(true, 46), burbuja(false, 64), burbuja(true, 34));
    const partes = {
      filas: () => [lineas(34), filas([70, 62, 76, 58, 68, 64])],
      tarjeta: () => [figura("14rem"), lineas(56, 38)],
      grupo: () => [lineas(46), caras, figura("9rem"), filas([66, 58, 72])],
      persona: () => [h("div", { class: "esq-persona" }, circulo("4.5em"), lineas(52, 30)), figura("8rem"), filas([64, 72, 56])],
      monito: () => [h("div", { class: "esq-monito" }, circulo("9em"), lineas(40))],
      chat: () => [filaChat, esqueleto({ forma: "bloque", alto: "2.75rem" })],
    }[forma] || (() => []);
    return h("div", { class: `esq-pagina${pagina ? " ancha" : ""}`, role: "status", "aria-busy": "true" },
      h("span", { class: "solo-lector" }, etiqueta), ...partes());
  };
  /** Cambia el contenido de `caja`; si lo que había eran esqueletos, lo nuevo aparece con un fundido corto (~150 ms). */
  const sustituye = (caja, ...nodos) => {
    const eraEsq = !!caja.querySelector(".esq");
    caja.replaceChildren(...nodos);
    if (eraEsq) nodos.forEach((n) => { if (n && n.classList) n.classList.add("esq-entra"); });
  };
  /** Runs `pinta()` (sync or a promise) that paints into `caja`; when `caja` held a loader (`.cargando`) or skeletons, the new
   *  content fades in (the same short fade as `sustituye`) instead of popping. Returns what `pinta` returns. */
  const conFundido = (caja, pinta) => {
    const eraCarga = !!caja.querySelector(".cargando, .esq");
    const fundir = () => { if (eraCarga) [...caja.children].forEach((n) => n.classList.add("esq-entra")); };
    const resultado = pinta();
    if (!(resultado && typeof resultado.then === "function")) {
      fundir();
      return resultado;
    }
    return resultado.then((valor) => { fundir(); return valor; });
  };

  /** Las caritas chicas apiladas de un grupo (hasta 3) y «+N»: `{caras:[{foto, color, iniciales}], mas, textoMas(n)}` -> arreglo de
   *  nodos (el selector de Viajes y la cabecera de la tarjeta). */
  const carasGrupo = ({ caras = [], mas = 0, textoMas = (n) => `+${n}` } = {}) => [
    ...caras.slice(0, 3).map((c) => {
      const colorClass = ["av-0", "av-1", "av-2", "av-3", "av-4", "av-5"][(Number(c.color) || 0) % 6];
      const caja = h("span", { class: `avatar ${colorClass} sg-cara` });
      const content = c.foto
        ? conBrillo(caja, h("img", { src: c.foto, alt: "", onerror: (ev) => ev.target.remove() }))
        : c.iniciales || "?";
      caja.append(content);
      return caja;
    }),
    mas > 0 ? h("span", { class: "sg-mas" }, textoMas(mas)) : null].filter(Boolean);

  /** Selector de grupos de Viajes: una fila que desliza a los lados de tarjetitas (una por grupo y «Tu viaje» al final); se elige una
   *  a la vez. Recibe { items:[{id, titulo, linea, caras:[{foto, color, iniciales}], mas, globo, nuevo}], actual (id), etiqueta,
   *  textoMas(n), onCambio(id), nuevo: {texto, alElegir} }. `nuevo` pone al final la ficha «+ Nuevo viaje» (no es una de las elegibles;
   *  mide lo mismo que las tarjetitas).
   *  Tres renglones de una línea (nombre, destino y %, caritas con «+N») con altura reservada: la elegida
   *  solo cambia borde y fondo, nunca tamaño ni grosor. `globo` pone el ícono de globo en vez de caritas. `caja.llenar(items)` cambia
   *  lo de cada tarjetita sin repintar; `caja.poner(id, inline)` cambia la elegida (`inline`: «center» al pintar, «nearest» al tocar). */
  const selectorGrupos = ({ items = [], actual, etiqueta, textoMas = (n) => `+${n}`, onCambio, nuevo } = {}) => {
    const caja = h("div", { class: "selector-grupos", role: "tablist", "aria-label": etiqueta });
    const tarjetas = items.map((it) => {
      const caras = h("span", { class: "sg-caras", "aria-hidden": "true" });
      const titleNode = h("span", { class: "sg-t" });
      const lineNode = h("span", { class: "sg-l" });
      const choose = () => {
        if (it.id !== caja.dataset.actual) {
          caja.poner(it.id, "nearest");   // a tap never recentres the strip: the cards stay where they are unless the chosen one is cut off
          if (onCambio) onCambio(it.id);
        }
      };
      const card = h("button", { type: "button", role: "tab", class: "sg-tarjeta", "data-id": it.id, onclick: choose },
        titleNode, lineNode, caras, h("span", { class: "tab-punto", "aria-hidden": "true" }));
      card.llenar = (x) => {
        titleNode.textContent = x.titulo || "";
        lineNode.textContent = x.linea || "";
        card.dataset.nuevo = String(!!x.nuevo);
        const quienes = x.caras || [], visibles = quienes.slice(0, 2);   // two side by side + «+N» (the third face on becomes part of N)
        const mas = (x.mas || 0) + quienes.length - visibles.length;
        caras.replaceChildren(...(x.globo ? [ico("globo")] : carasGrupo({ caras: visibles, mas, textoMas })));
      };
      card.llenar(it);
      return card;
    });
    caja.llenar = (xs) => {
      for (const x of xs) {
        const card = tarjetas.find((y) => y.dataset.id === x.id);
        if (card) card.llenar(x);
      }
    };
    // «center» is computed by hand: the strip's own scrollLeft, so it works the same after a repaint, on any phone and before fonts settle.
    // It only scrolls as far as the chosen card needs to be whole in view (never to the middle): the cards before it stay on screen
    // as long as they fit, so the group tab does not vanish when «Tu viaje», the last one, is chosen.
    const mostrarTarjeta = (card, inline) => {
      if (inline === "center" && caja.clientWidth > 0) {
        const margen = 16;
        const hastaElFinal = card.offsetLeft + card.offsetWidth + margen - caja.clientWidth;
        caja.scrollLeft = Math.max(0, Math.min(hastaElFinal, caja.scrollWidth - caja.clientWidth));
      } else if (card.scrollIntoView) {
        card.scrollIntoView({ inline, block: "nearest" });
      }
    };
    caja.poner = (id, inline = "center") => {
      caja.dataset.actual = id;
      for (const card of tarjetas) {
        const on = card.dataset.id === id;
        card.setAttribute("aria-selected", String(on));
        card.tabIndex = on ? 0 : -1;
        if (on) mostrarTarjeta(card, inline);
      }
      caja.actualizarBordes();
    };
    caja.actualizarBordes = () => {   // which edge hides cards: the CSS fades that edge so the person knows there is more
      const margen = 4;
      caja.dataset.masIzq = String(caja.scrollLeft > margen);
      caja.dataset.masDer = String(caja.scrollLeft + caja.clientWidth < caja.scrollWidth - margen);
    };
    caja.addEventListener("scroll", caja.actualizarBordes, { passive: true });
    caja.append(...tarjetas);
    if (nuevo) {
      caja.append(h("button", { type: "button", class: "sg-tarjeta sg-nuevo", onclick: nuevo.alElegir },
        h("span", { class: "sg-mas-ico", "aria-hidden": "true" }, "+"), h("span", { class: "sg-t" }, nuevo.texto)));
    }
    caja.poner(actual);
    return caja;
  };

  /** Selector de semana. Recibe { texto, onAnterior, onSiguiente, sinAnterior, sinSiguiente }. */
  const selectorSemana = ({ texto, onAnterior, onSiguiente, sinAnterior, sinSiguiente } = {}) =>
    h("div", { class: "sel" },
      h("button", { type: "button", "aria-label": T("sitio.ds.sem_ant"), disabled: !!sinAnterior, onclick: onAnterior }, "‹"),
      h("span", { "aria-live": "polite" }, texto),
      h("button", { type: "button", "aria-label": T("sitio.ds.sem_sig"), disabled: !!sinSiguiente, onclick: onSiguiente }, "›"));

  // ---------- flotantes ----------

  /** Menú chico flotante, como el de iPhone al mantener o tocar algo: sale pegado a `ancla` (un nodo HTML o SVG), encima de todo y sin
   *  empujar nada (position: fixed, siempre dentro de la pantalla; abajo del ancla o, si no cabe, arriba). `opciones`:
   *  [{texto, alElegir()}]. El foco va a la primera opción; flechas/Inicio/Fin se mueven, Escape cierra y devuelve el foco al ancla;
   *  tocar fuera, hacer scroll, cambiar de pantalla o Tab lo cierran. Tocar otra vez el ancla con el menú abierto lo cierra (devuelve
   *  null). Devuelve {cerrar}. `etiqueta`: nombre del menú para lectores de pantalla. */
  let menuChicoAbierto = null;
  const menuChico = (ancla, opciones = [], { etiqueta = "", alCerrar, sinFoco = false } = {}) => {
    if (menuChicoAbierto) {
      const mismo = menuChicoAbierto.ancla === ancla;
      menuChicoAbierto.cerrar(false);
      if (mismo) return null;
    }
    const botones = opciones.map((o) => {
      const onClick = (ev) => {
        cerrar(ev.detail === 0);
        if (o.alElegir) o.alElegir();
      };
      const face = sinFoco && o.foto !== undefined
        ? avatar({ iniciales: (o.texto || "?").slice(0, 1).toUpperCase(), color: 0, foto: o.foto })
        : null;
      return h("button", { type: "button", role: "menuitem", class: "mchico-op", tabindex: sinFoco ? "-1" : null, onclick: onClick },
        face, o.texto);
    });
    if (sinFoco) {
      botones.forEach((b) => {
        if (b.firstChild && b.firstChild.classList && b.firstChild.classList.contains("avatar")) b.firstChild.classList.add("xs");
      });
    }
    const caja = h("div", { class: "mchico", role: "menu", "aria-label": etiqueta || null }, botones);
    const fuera = (ev) => { if (!caja.contains(ev.target) && !ancla.contains(ev.target)) cerrar(false); };
    // sin foco: el scroll de la propia caja al escribir no lo cierra
    const openedAt = window.scrollY;
    const sola = (ev) => {
      // the zoomed map moves the page 1 px and back while touched (holdGesture): that is not the person scrolling
      if (ev && ev.type === "scroll" && ev.target === document && Math.abs(window.scrollY - openedAt) <= 1) return;
      if (sinFoco && ev && ev.target && ev.target.nodeType === 1 && ancla.contains(ev.target)) return;
      cerrar(false);
    };
    const teclas = (ev) => {
      const i = botones.indexOf(document.activeElement);
      if (ev.key === "Escape") {
        ev.preventDefault();
        cerrar(true);
      } else if (ev.key === "Tab") {
        cerrar(false);
      } else if (ev.key === "ArrowDown") {
        ev.preventDefault();
        botones[(i + 1) % botones.length].focus();
      } else if (ev.key === "ArrowUp") {
        ev.preventDefault();
        botones[(i <= 0 ? botones.length : i) - 1].focus();
      } else if (ev.key === "Home") {
        ev.preventDefault();
        botones[0].focus();
      } else if (ev.key === "End") {
        ev.preventDefault();
        botones[botones.length - 1].focus();
      }
    };
    function cerrar(devuelveFoco) {
      if (menuChicoAbierto && menuChicoAbierto.caja === caja) menuChicoAbierto = null;
      document.removeEventListener("pointerdown", fuera, true);
      document.removeEventListener("keydown", teclas, true);
      window.removeEventListener("scroll", sola, true);
      window.removeEventListener("resize", sola);
      window.removeEventListener("hashchange", sola);
      caja.remove();
      if (devuelveFoco && !sinFoco && ancla.focus) ancla.focus({ preventScroll: true });
      if (alCerrar) alCerrar();
    }
    document.body.append(caja);
    // lugar: centrado bajo el ancla (o arriba si abajo no cabe), sin salirse de la pantalla
    const anchorRect = ancla.getBoundingClientRect();
    const menuRect = caja.getBoundingClientRect();
    const viewportWidth = document.documentElement.clientWidth;
    const viewportHeight = window.innerHeight;
    const margin = 8;
    const below = anchorRect.bottom + 4 + menuRect.height <= viewportHeight - margin || anchorRect.top - 4 - menuRect.height < margin;
    const top = below ? anchorRect.bottom + 4 : anchorRect.top - 4 - menuRect.height;
    const centered = anchorRect.left + anchorRect.width / 2 - menuRect.width / 2;
    caja.style.top = Math.max(margin, Math.min(top, viewportHeight - menuRect.height - margin)) + "px";
    caja.style.left = Math.max(margin, Math.min(centered, viewportWidth - menuRect.width - margin)) + "px";
    document.addEventListener("pointerdown", fuera, true);
    if (!sinFoco) document.addEventListener("keydown", teclas, true);
    window.addEventListener("scroll", sola, true);
    window.addEventListener("resize", sola);
    window.addEventListener("hashchange", sola);
    // tocar una opción no le quita el foco a la caja de texto
    if (sinFoco) caja.addEventListener("mousedown", (ev) => ev.preventDefault());
    else if (botones[0]) botones[0].focus({ preventScroll: true });
    menuChicoAbierto = { ancla, caja, cerrar };
    const activar = (i) => botones.forEach((b, j) => {
      b.classList.toggle("activo", i === j);
      b.setAttribute("aria-selected", String(i === j));
    });
    return { cerrar: () => cerrar(true), activar };
  };

  // Globito de una ciudad (Hoy y mapa de Tu viaje): uno a la vez, encima del contenedor (nunca cambia su altura) y sin irse solo: se
  // cierra al tocarlo, al tocar fuera o con Escape. Estilos `.vr-globo` + `.vr-globo-lugar` (componentes.css).
  let globoAbierto = null;
  /** Deja `g` (ya dentro de su contenedor) como el único globito abierto; devuelve `cierra()`; `alCerrar` (opcional) se llama al
   *  cerrarse. */
  const globoUno = (g, alCerrar) => {
    if (globoAbierto) globoAbierto();
    let hecho = false;
    const fuera = (e) => {   // a tap on the same drawing only closes it (does not follow the card link)
      if (g.contains(e.target)) return;
      if (g.parentNode && g.parentNode.contains(e.target)) e.preventDefault();
      cierra();
    };
    const tecla = (e) => { if (e.key === "Escape") cierra(); };
    function cierra() {
      if (hecho) return;
      hecho = true;
      if (globoAbierto === cierra) globoAbierto = null;
      document.removeEventListener("click", fuera, true);
      document.removeEventListener("keydown", tecla, true);
      g.classList.add("vr-globo-fuera");
      setTimeout(() => g.remove(), 300);
      if (alCerrar) alCerrar();
    }
    // closing it never follows the card link it sits in (the trip cards are links); its own «Verla en grande ›» link still works
    g.addEventListener("click", (e) => {
      if (!e.target.closest || !e.target.closest("a")) {
        e.preventDefault();
        e.stopPropagation();
        cierra();
      }
    });
    setTimeout(() => {
      if (hecho) return;
      document.addEventListener("click", fuera, true);
      document.addEventListener("keydown", tecla, true);
    }, 0);
    globoAbierto = cierra;
    return cierra;
  };
  /** El globito de una ciudad: su nombre, su dato y su nota ({nombre, dato?, nota?}, ya escritos por Python), junto a `ancla` (el punto
   *  de la ciudad) y dentro de `host` (position: relative). Sin dato ni nota no sale nada. */
  const globoLugar = (host, ancla, { nombre, dato, nota }) => {
    if (!host || !ancla || (!dato && !nota)) return null;
    host.querySelectorAll(".vr-globo-lugar").forEach((x) => x.remove());
    const hostRect = host.getBoundingClientRect();
    const anchorRect = ancla.getBoundingClientRect();
    const hostWidth = hostRect.width;
    const hostHeight = hostRect.height;
    const anchorTop = anchorRect.top - hostRect.top;
    const anchorBottom = anchorRect.bottom - hostRect.top;
    const centerX = anchorRect.left - hostRect.left + anchorRect.width / 2;
    const width = Math.min(210, Math.max(hostWidth - 8, 80));
    const above = anchorTop > hostHeight / 2;
    const g = document.createElement("div");
    g.className = "vr-globo vr-globo-lugar";
    g.setAttribute("role", "dialog");
    g.setAttribute("aria-label", nombre || "");
    g.style.width = width + "px";
    g.style.left = Math.min(Math.max(4, centerX - width / 2), Math.max(4, hostWidth - width - 4)) + "px";
    if (above) {
      g.style.top = "auto";
      g.style.bottom = Math.max(2, hostHeight - anchorTop + 8) + "px";
      g.style.maxHeight = Math.max(40, anchorTop - 12) + "px";
    } else {
      g.style.top = Math.max(2, anchorBottom + 8) + "px";
      g.style.maxHeight = Math.max(40, hostHeight - anchorBottom - 12) + "px";
    }
    const title = document.createElement("b");
    title.textContent = nombre || "";
    g.append(title);
    if (dato) g.append(document.createElement("br"), dato);
    if (nota) {
      const note = document.createElement("i");
      note.className = "vr-globo-nota";
      note.textContent = nota;
      g.append(document.createElement("br"), note);
    }
    host.appendChild(g);
    globoUno(g);
    return g;
  };

  /** El ↻ «repetir la carrera de los monitos» (la tarjeta de Tu viaje, la de un grupo y el mapa grande: el mismo botón). `kmAntes` y
   *  `km` = lo que trae Python; sin km nuevos que repetir, o con «reducir movimiento», devuelve null (no hay botón). Tocarlo nunca abre
   *  la liga que lo envuelve. `alTocar(kmAntes)` corre la carrera; el tamaño y el lugar los pone el CSS de quien lo recibe (`.vr-rep`). */
  const repetirViaje = (kmAntes, km, alTocar) => {
    const quieto = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
    const hasNewKm = typeof kmAntes === "number" && typeof km === "number" && kmAntes >= 0 && kmAntes < km;
    if (!hasNewKm || quieto || typeof requestAnimationFrame !== "function") return null;
    const b = document.createElement("span");
    b.className = "vr-rep";
    b.setAttribute("role", "button");
    b.setAttribute("tabindex", "0");
    b.setAttribute("aria-label", T("sitio.viaje.repetir"));
    if (typeof icono === "function") b.appendChild(icono("repetir", 18));
    const va = (e) => {
      e.preventDefault();
      e.stopPropagation();
      alTocar(kmAntes);
    };
    b.addEventListener("click", va);
    b.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") va(e); });
    return b;
  };

  Object.assign(DS, {
    encabezado, menu, pasos, segmento, selectorUnidad, desplegable, botonDespliega, tabs, esqueleto, sustituye, conFundido,
    esqueletoPagina, carasGrupo,
    selectorGrupos, selectorSemana, menuChico, globoUno, globoLugar, repetirViaje,
  });
})();
