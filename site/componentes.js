// Componentes del sistema de diseño «Ahí la Llevas». Cada función arma el HTML con EXACTAMENTE las clases de su
// preview (componentes.css) y devuelve un nodo (o un fragmento). Solo pinta: lo que se muestra lo decide Python.
// Van colgadas de `DS` para no chocar con los nombres de app.js / vistas.js (aviso, badge, silueta…).
// Necesita base.js (h, sv, fmt), iconos.js (icono) y charts.js (lineChart, barChart, silueta…) cargados antes.
// `DS` is built by topic, loaded in this order: componentes.js (brand, containers, controls, status),
// componentes_nav.js (navigation and floating pieces), componentes_datos.js (data and charts),
// componentes_grupo.js (group, feed, profile) and componentes_chat.js.

// Private helpers that the other componentes_*.js files use too; they are not part of `DS`.
const dsShared = {};

const DS = (() => {
  let lastId = 0;
  const uid = (prefix) => `${prefix}-${++lastId}`;

  /** Ícono del sistema (clase `ico`, el tamaño lo da el CSS). Recibe el nombre de iconos.js. */
  const ico = (nombre) => {
    const svg = icono(nombre, 20);
    svg.setAttribute("class", "ico");
    svg.removeAttribute("width");
    svg.removeAttribute("height");
    return svg;
  };

  /** Logo: el monito suelto, sin cuadro (logo-suelto.svg, de scripts/iconos_pwa.py; se lee en claro y en oscuro).
   *  Con `animado`, la de la pantalla de carga. */
  const logo = (clase, animado = false) =>
    h("img", { src: animado ? "/logo-carga-suelto.svg" : "/logo-suelto.svg", alt: "", width: 96, height: 96, class: clase || null });

  // The five first steps are five passport stamps in a row (viewBox 100 x 38, one stamp per 20 units, each a little tilted).
  const STAMP_TILTS = [-8, 5, -4, 7, -6];
  const STAMP_RADIUS = 8.5;
  const STAMP_CHECK = "M-3 .4L-1 2.8L3.3 -2.4";
  const stampRing = (r, width, extra = {}) => sv("circle", { r, fill: "none", "stroke-width": width, ...extra });
  /** One inked stamp: double ring and a check, in the accent colour, tilted. `classes` carries the stamping animation. */
  const inkedStamp = (tilt, classes) =>
    sv("g", { class: classes }, sv("g", { transform: `rotate(${tilt})`, stroke: "var(--accent)", "stroke-linecap": "round" },
      stampRing(STAMP_RADIUS, 1.7), stampRing(STAMP_RADIUS - 2.1, 0.6),
      sv("path", { d: STAMP_CHECK, fill: "none", "stroke-width": 1.9, "stroke-linejoin": "round" })));
  /** The empty slot of a stamp: a dotted outline. */
  const emptyStamp = () => stampRing(STAMP_RADIUS, 1, { class: "ps-hueco", stroke: "var(--muted)", "stroke-dasharray": "2 2.6" });

  /** The five stamps of the first steps. The first `hechos` are inked (from left to right) over the dotted slots; the ones from
   *  `desde` on are new and get stamped. `sigue`: the next slot is outlined in the accent colour and peeks. `brinca`: all hop.
   *  `espera`: the five are stamped over and over while the history arrives. */
  const sellosPasos = ({ total = 5, hechos = 0, desde = hechos, sigue = false, brinca = false, espera = false, etiqueta } = {}) =>
    sv("svg", { class: "pi-sellos", viewBox: "0 0 100 38", role: "img", "aria-label": etiqueta },
      STAMP_TILTS.slice(0, total).map((tilt, i, shown) => {
        const slot = (...hijos) => sv("g", { transform: `translate(${50 + 20 * (i - (shown.length - 1) / 2)} 19)` }, ...hijos);
        if (espera) return slot(emptyStamp(), inkedStamp(tilt, "ps ps-arma"));
        const inked = i < hechos ? inkedStamp(tilt, i >= desde ? `ps a-sella a-d${i + 1}` : "ps") : null;
        const next = !inked && sigue && i === hechos
          ? stampRing(STAMP_RADIUS, 1.3, { class: "ps-sigue a-asoma", stroke: "var(--accent)", "stroke-dasharray": "2 2.6" })
          : null;
        return slot(sv("g", { class: brinca ? "ps a-brinca" : "ps" }, emptyStamp(), inked, next));
      }));

  const fragmento = (...hijos) => {
    const fragment = document.createDocumentFragment();
    fragment.append(...hijos.flat().filter((n) => n !== null && n !== undefined && n !== false));
    return fragment;
  };

  // ---------- marca y contenedores ----------

  /** Marca: logo + nombre. Recibe el nombre (por defecto «ahí la llevas»). */
  const marca = (nombre = "ahí la llevas") => h("span", { class: "marca" }, logo(), h("span", { class: "nombre" }, nombre));

  /** Tarjeta. Recibe { titulo, clase, tag, accion } y los hijos; el título va en <h3 class="card-t">. `accion` = { href, etiqueta }
   *  pone un «+» en el encabezado (liga de 44 px de toque que no cambia la altura de la tarjeta; `etiqueta` es su aria-label) y solo
   *  se pinta si hay título. */
  const tarjeta = ({ titulo, clase, tag = "section", accion = null } = {}, ...hijos) =>
    h(tag, { class: `card${clase ? ` ${clase}` : ""}` },
      titulo && accion && accion.href ? h("div", { class: "card-cab" }, h("h3", { class: "card-t" }, titulo),
        h("a", { class: "card-mas", href: accion.href, "aria-label": accion.etiqueta, title: accion.etiqueta }, "+"))
        : titulo ? h("h3", { class: "card-t" }, titulo) : null, ...hijos);

  /** Pie de página. Recibe { aviso, fuente, enlace: {texto, href}, idiomas: [{ id, texto }], actual } (idiomas: selector nativo con
   *  globo; el JS de actualizar.js envía el formulario al cambiar). */
  const pie = ({
    idiomas = null,
    actual = "",
    aviso = T("sitio.ds.pie_aviso"),
    fuente = null,
    enlace = { texto: T("sitio.ds.pie_privacidad"), href: "/privacidad" },
  } = {}) =>
    h("footer", { class: "pie" }, h("p", {}, aviso), h("div", { class: "pie-fila" },
      idiomas ? h("form", { class: "pie-idioma", method: "post", action: "/idioma" },
        h("label", { for: "pie-idioma-sel", class: "sr" }, T("sitio.ds.pie_idioma")), ico("globo", 16),
        h("select", { id: "pie-idioma-sel", name: "idioma" },
          ...idiomas.map((idioma) =>
            h("option", { value: idioma.id, lang: idioma.id, selected: idioma.id === actual }, idioma.texto)))) : null,
      h("p", {}, fuente, fuente && enlace ? " · " : null, enlace ? h("a", { href: enlace.href }, enlace.texto) : null)));

  /** Pantalla de carga: el monito aparece y saluda. Recibe la frase que va debajo. */
  const cargando = (frase = T("sitio.ds.cargando"), { pagina = false } = {}) =>
    h("div", { class: pagina ? "cargando pagina" : "cargando", role: "status" }, logo(null, true), h("p", { class: "frase" }, frase));

  /** Error de carga. Recibe { titulo, texto, detalle, onReintentar }. */
  const errorCarga = ({ titulo = T("sitio.ds.error_t"), texto = "", detalle = "", onReintentar } = {}) =>
    h("div", { class: "error-carga", role: "alert" }, logo("logo-quieto"),
      h("p", { class: "ec-t" }, titulo), h("p", { class: "ec-x" }, texto),
      h("button", { class: "boton", type: "button", onclick: onReintentar }, T("sitio.ds.reintentar")),
      detalle ? h("details", {}, h("summary", {}, T("sitio.ds.detalle")), h("code", {}, detalle)) : null);

  /** Estado vacío. Recibe { icono (null = sin ícono), titulo, texto, accion: {texto, href} | {texto, deshabilitado}, secundaria (liga
   *  debajo del botón: {texto, href} o {texto, onclick}), arte (dibujo de ARTE: va en lugar del ícono y reserva la ranura de la
   *  liga), espera (lo animado se repite hasta que llegan los datos), unaVez (nombre de la pantalla: DS.animar.unaVez lo anima una
   *  vez por apertura) }; se pone dentro de una tarjeta. */
  const estadoVacio = ({ icono: nombre, titulo, texto, accion, secundaria, arte, espera = false, unaVez } = {}) => {
    const dibujo = arte || (nombre === null ? null : ico(nombre || "punto"));
    const titleNode = h("p", { class: "vc-t" }, titulo);
    const textNode = texto ? h("p", { class: "vc-x" }, texto) : null;
    let actionNode = null;
    if (accion) {
      actionNode = accion.deshabilitado
        ? h("button", { class: "boton", type: "button", disabled: true }, accion.texto)
        : h("a", { class: "boton", href: accion.href }, accion.texto);
    }
    const secondaryNode = arte || secundaria
      ? h("div", { class: "vc-sec" },
        secundaria ? boton(secundaria.texto, { variante: "texto", href: secundaria.href, onclick: secundaria.onclick }) : null)
      : null;
    return h("div", { class: `vacio${arte ? " con-arte" : ""}${espera ? " espera" : ""}`, "data-una-vez": unaVez },
      dibujo, titleNode, textNode, actionNode, secondaryNode);
  };

  /** Los pasos que faltan, como lista de ligas. Recibe [{ texto, href }]. */
  const listaPasos = (items = []) => h("div", { class: "pi-lista" },
    items.map((p) => h("a", { class: "pi-paso", href: p.href }, p.texto, h("span", { "aria-hidden": "true" }, "\u203a"))));

  /** Primeros pasos con sellos. Recibe { vista: "garmin" | "reloj" | "historial" (grandes y centradas) | "compacta" | "completa"
   *  (altura fija: sellos chicos, una línea y la fila del botón), barras (lo de sellosPasos: los sellos),
   *  cuenta (línea chica bajo los sellos),
   *  titulo (en las chicas, la línea), texto, acciones: [nodos], nota (nodo con su ranura), mientras (rótulo de la lista),
   *  lista: [{ texto, href }] }. Se anima cuando el nodo o uno de arriba tiene `anim`. */
  const primerosPasos = ({ vista = "compacta", barras = {}, cuenta, titulo, texto, acciones = [], nota, mientras, lista = [] } = {}) => {
    const dibujo = sellosPasos({ ...barras, espera: vista === "historial", brinca: vista === "completa" });
    // the actions row exists only when there are actions: without them (the «n of 5» line) the card is only as tall as its content
    if (!["garmin", "reloj", "historial"].includes(vista)) {
      const clase = acciones.length ? "pi-tarjeta pi-compacta" : "pi-tarjeta pi-compacta pi-sin-acciones";
      const fila = h("div", { class: "pi-fila" }, dibujo, h("p", { class: "pi-linea" }, titulo));
      return tarjeta({ clase }, fila, acciones.length ? h("div", { class: "pi-acciones" }, acciones) : null);
    }
    return tarjeta({ clase: `pi-tarjeta pi-grande${vista === "historial" ? " pi-espera" : ""}` }, dibujo,
      cuenta ? h("p", { class: "pi-cuenta" }, cuenta) : null,
      h("h3", { class: "pi-t a-aparece a-d2" }, titulo), h("p", { class: "pi-x a-aparece a-d3" }, texto),
      acciones.length ? h("div", { class: "pi-botones a-aparece a-d4" }, acciones) : null, nota || null,
      lista.length && mientras ? h("p", { class: "pi-mientras" }, mientras) : null, lista.length ? listaPasos(lista) : null);
  };

  /** Cuenta regresiva de la carrera en Hoy (toda la pieza es una liga al Plan). Recibe { modo: "renglon"|"tarjeta", titulo («Faltan
   *  12 días»), nombre (texto de la persona: va como texto, nunca HTML), fecha, linea (frase de abajo, solo en tarjeta), href }. */
  const cuentaRegresiva = ({ modo = "renglon", titulo, nombre, fecha, linea, href = "/plan" } = {}) => modo === "tarjeta"
    ? h("a", { class: "card cuenta cuenta-tarjeta ancha", href },
      h("span", { class: "cuenta-t" }, ico("medalla"), h("span", {}, titulo)),
      h("span", { class: "cuenta-n" }, nombre, h("span", { class: "cuenta-f" }, ` · ${fecha}`)),
      linea ? h("span", { class: "cuenta-l" }, linea) : null)
    : h("a", { class: "card cuenta cuenta-renglon ancha", href },
      ico("medalla"), h("span", { class: "cuenta-n" }, nombre), h("span", { class: "cuenta-d" }, titulo),
      h("span", { class: "cuenta-f" }, fecha));

  /** Pone el brillo de espera (`.av-cargando`) en `caja` hasta que `img` carga (o falla); la caja ya tiene su tamaño, así que nada
   *  cambia de altura. */
  const conBrillo = (caja, img) => {
    if (img.complete && img.naturalWidth) return img;
    caja.classList.add("av-cargando");
    const quitar = () => caja.classList.remove("av-cargando");
    img.addEventListener("load", quitar);
    img.addEventListener("error", quitar);
    return img;
  };
  /** Avatar: foto (`foto` = url) o iniciales con color estable. Recibe { iniciales, color (0..5), foto, grande }. */
  const avatar = ({ iniciales = "?", color = 0, foto, grande = false } = {}) => {
    const colorClass = ["av-0", "av-1", "av-2", "av-3", "av-4", "av-5"][color % 6];
    const caja = h("span", { class: `avatar ${colorClass}${grande ? " g" : ""}`, "aria-hidden": "true" });
    const content = foto
      ? conBrillo(caja, h("img", { src: foto, alt: "", width: 256, height: 256, loading: "lazy", decoding: "async" }))
      : iniciales;
    caja.append(content);
    return caja;
  };

  /** Aviso con fondo. Recibe { clase: "warn"|"ok"|"bad"|"suave" (neutral),
   *  simbolo (insignia al inicio: el color no va solo), titulo, texto,
   *  onEntendido (agrega el botón «Entendido»), textoEntendido (otro texto para ese botón), accion {texto, onclick} (botón al lado) }. */
  const aviso = ({ clase = "warn", simbolo, titulo, texto, extra, onEntendido, accion, textoEntendido } = {}) => {
    const titleNode = titulo ? h("div", { class: "b-t" }, titulo) : null;
    const body = simbolo ? h("div", { class: "estado" }, insignia(clase, simbolo), h("span", {}, texto)) : texto;
    let buttons = null;
    if (onEntendido || accion) {
      buttons = h("div", { class: "aviso-acc" },
        accion ? boton(accion.texto, { variante: "sec", chico: true, onclick: accion.onclick }) : null,
        onEntendido
          ? boton(textoEntendido || T("sitio.aviso.entendido"), { variante: "texto", chico: true, onclick: onEntendido })
          : null);
    }
    return h("div", { class: `aviso-fondo ${clase}${extra ? ` ${extra}` : ""}`, role: "status" }, titleNode, body, buttons);
  };

  /** Diálogo «Hay una versión nueva» (el real lo arma actualizar.js con el mismo marcado). Devuelve el <dialog>; se abre con
   *  .showModal(). */
  const dialogoVersion = ({ alActualizar = () => {}, alCerrar = () => {} } = {}) => {
    const onLater = () => {
      dialog.close();
      alCerrar();
    };
    const onUpdate = () => {
      dialog.close();
      alActualizar();
    };
    const dialog = h("dialog", { class: "dialogo dialogo-version", "aria-labelledby": "dv-demo-t" },
      h("h3", { class: "dl-t", id: "dv-demo-t" }, T("sitio.version_nueva")),
      h("p", { class: "dv-cuerpo" }, T("sitio.version_cuerpo")),
      h("div", { class: "dv-botones" },
        h("button", { type: "button", class: "boton texto", onclick: onLater }, T("sitio.version_luego")),
        h("button", { type: "button", class: "boton", onclick: onUpdate }, T("sitio.version_actualizar"))));
    return dialog;
  };
  /** Aviso del coach (cuando ves a otra persona). Recibe el nombre. */
  const avisoCoach = ({ nombre, volver = "/coach" } = {}) => h("div", { class: "barra-coach", role: "status" },
    h("span", {}, T("sitio.coach.barra", { nombre })), h("a", { href: volver }, T("sitio.coach.volver")));

  /** Confirmación antes de borrar o perder datos. Recibe { titulo, texto, lista:[], nota, confirmar, cancelar, onConfirmar,
   *  onCancelar }. */
  const confirmacion = ({
    titulo,
    texto,
    lista = [],
    nota,
    confirmar = T("sitio.ds.si"),
    cancelar = T("sitio.ds.cancelar"),
    onConfirmar,
    onCancelar,
  } = {}) => {
    const id = uid("cf");
    return h("div", { class: "confirmacion", role: "alertdialog", "aria-labelledby": id },
      h("p", { class: "cf-t", id }, insignia("bad", "!"), titulo),
      texto ? h("p", {}, texto) : null,
      lista.length ? h("ul", {}, lista.map((t) => h("li", {}, t))) : null,
      nota ? h("p", { class: "mu" }, nota) : null,
      h("div", { class: "botones" },
        boton(confirmar, { variante: "peligro", onclick: onConfirmar }),
        boton(cancelar, { variante: "sec", onclick: onCancelar })));
  };

  /** Banner «alguien más cambió tu plan». Recibe { quien, texto, cuando, verHref, verTexto, onDeshacer, onCerrar } (sin onDeshacer no
   *  hay botón; con onCerrar hay una ✕ «Entendido» que recibe el banner para colapsarlo). */
  const bannerCambio = ({ quien, texto, cuando, verHref = "#", verTexto = T("sitio.ds.ver"), onDeshacer, onCerrar } = {}) => {
    const message = `${quien ? " " : ""}${texto}${cuando ? ` · ${cuando}` : ""}`;
    const caja = h("div", { class: "banner-cambio", role: "status" },
      h("span", { class: "bc-t" }, quien ? h("b", {}, quien) : null, message),
      h("span", { class: "bc-acc" }, h("a", { class: "boton texto chico", href: verHref }, verTexto),
        onDeshacer ? boton(T("sitio.ds.deshacer"), { variante: "sec", chico: true, ico: "deshacer", onclick: onDeshacer }) : null,
        onCerrar ? h("button", {
          class: "boton-ico bc-x", type: "button", "aria-label": T("sitio.ds.entendido"), onclick: () => onCerrar(caja),
        }, "✕") : null));
    return caja;
  };

  /** Lista de cambios del plan. Recibe [{ quien, cuando, origen, texto, nuevo, deshecho, onDeshacer }]. */
  const filaHistorial = (items = []) => h("ul", { class: "historial" }, items.map((it) =>
    h("li", { class: `${it.nuevo ? "nuevo" : ""}${it.deshecho ? " deshecho" : ""}`.trim() || null },
      h("p", { class: "fh-q" }, h("b", {}, it.quien), ` · ${it.cuando}`, it.origen ? " · " : null,
        it.origen ? chip(it.origen, "neutro") : null),
      h("p", { class: "fh-d" }, it.texto),
      it.deshecho ? null : boton(T("sitio.ds.deshacer"), { variante: "sec", chico: true, ico: "deshacer", onclick: it.onDeshacer }))));

  // ---------- controles ----------

  /** Botón o liga con aspecto de botón. Recibe el texto y { variante: "sec"|"texto"|"peligro", chico, ico, cargando, deshabilitado,
   *  href, tipo, onclick }. */
  const boton = (texto, {
    variante, chico, ico: nombreIco, cargando: carg, deshabilitado, href, tipo = "button", onclick, ...resto
  } = {}) => {
    const clase = ["boton", variante, chico ? "chico" : null, carg ? "cargando" : null].filter(Boolean).join(" ");
    const hijos = [nombreIco ? ico(nombreIco) : null, texto];
    return href
      ? h("a", { class: clase, href, onclick, ...resto }, ...hijos)
      : h("button", {
        class: clase, type: tipo, disabled: !!deshabilitado, "aria-busy": carg ? "true" : null, onclick, ...resto,
      }, ...hijos);
  };

  /** Botón flotante de acción (solo dentro de la app nativa: «Empezar»). Recibe el texto y { ico, onclick }. Con tabs: círculo con solo
   *  el ícono al centro de la barra (`.en-barra`); sin tabs: pastilla abajo a la derecha. El texto va siempre en `aria-label`. */
  const flotante = (texto, { ico: nombreIco, onclick } = {}) =>
    h("button", { class: "flotante", type: "button", "aria-label": texto, onclick },
      nombreIco ? ico(nombreIco) : null, h("span", { class: "flotante-texto" }, texto));

  /** Botón redondo de solo ícono. Recibe el nombre del ícono, su etiqueta accesible y { onclick, expandido }. */
  const botonIco = (nombre, etiqueta, { onclick, expandido } = {}) => {
    const expanded = expandido === undefined ? null : String(expandido);
    return h("button", { class: "boton-ico", type: "button", "aria-label": etiqueta, "aria-expanded": expanded, onclick }, ico(nombre));
  };

  /** Diálogo nativo (<dialog>): se abre con `.showModal()`, cierra con Esc, con el botón o tocando afuera. Recibe { titulo, cuerpo,
   *  cerrar }. */
  const dialogo = ({ titulo, cuerpo = [], cerrar = T("sitio.ds.cerrar") } = {}) => {
    const id = uid("dl");
    const dialog = h("dialog", { class: "dialogo", "aria-labelledby": id },
      h("div", { class: "dl-cab" }, h("h3", { class: "dl-t", id }, titulo), botonIco("cerrar", cerrar, { onclick: () => dialog.close() })),
      h("div", { class: "dl-cuerpo" }, cuerpo));
    dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); });
    return dialog;
  };

  /** Fila de ayuda con su muestra visual a la izquierda (mini cuadrito, ícono o marca) y el texto a la derecha. `muestras` son nodos ya
   *  armados. */
  const filaMuestra = (muestras, texto) =>
    h("div", { class: "fila-muestra" }, h("span", { class: "fm-muestra", "aria-hidden": "true" }, muestras), h("p", {}, texto));

  /** Burbuja de texto al pasar o enfocar con teclado (no cambia el layout: va absoluta). Recibe el elemento y el texto; devuelve el
   *  elemento con tabindex y aria-describedby. Necesita un ancestro con position: relative (el propio elemento lo es). */
  const burbuja = (el, texto) => {
    const id = uid("bu");
    el.classList.add("con-burbuja");
    el.setAttribute("tabindex", "0");
    el.setAttribute("aria-describedby", id);
    const bubble = h("span", { class: "burbuja", role: "tooltip", id }, texto);
    el.append(bubble);
    const ajustar = () => {   // recorta al viewport: se corre lo que se salga por los lados
      bubble.style.setProperty("--bu-dx", "0px");
      const rect = bubble.getBoundingClientRect();
      const margin = 6;
      const viewport = document.documentElement.clientWidth;
      let shift = 0;
      if (rect.left < margin) shift = margin - rect.left;
      else if (rect.right > viewport - margin) shift = viewport - margin - rect.right;
      bubble.style.setProperty("--bu-dx", `${shift}px`);
    };
    el.addEventListener("mouseenter", ajustar);
    el.addEventListener("focus", ajustar);
    return el;
  };

  /** Campo con etiqueta. Recibe { etiqueta, opcional, tipo, valor, opciones:[{valor,texto}|texto], ayuda, error, corto, deshabilitado,
   *  nombre, attrs }. */
  const campo = ({ etiqueta, opcional, tipo = "text", valor, opciones, ayuda, error, corto, deshabilitado, nombre, attrs = {} } = {}) => {
    const idErr = error ? uid("err") : null;
    const comunes = {
      name: nombre, disabled: !!deshabilitado, "aria-invalid": error ? "true" : null, "aria-describedby": idErr, ...attrs,
    };
    const control = opciones
      ? h("select", comunes, opciones.map((o) => {
        const op = typeof o === "object" ? o : { valor: o, texto: o };
        return h("option", { value: op.valor, selected: String(op.valor) === String(valor) }, op.texto);
      }))
      : h("input", { type: tipo, value: valor, ...comunes });
    return h("label", { class: `campo${error ? " error" : ""}${corto ? " corto" : ""}` },
      h("span", { class: "campo-t" }, etiqueta, opcional ? " " : null, opcional ? h("small", {}, `(${opcional})`) : null),
      control,
      error ? h("span", { class: "error-t", id: idErr, role: "alert" }, insignia("bad", "✕"), error) : null,
      ayuda ? h("span", { class: "ayuda" }, ayuda) : null);
  };

  /** Casillas o radios. Recibe { titulo, pista, tipo: "checkbox"|"radio", nombre, items:[{texto, nota, marcado, deshabilitado,
   *  valor}] }. */
  const opciones = ({ titulo, pista, tipo = "checkbox", nombre, items = [] } = {}) =>
    h("fieldset", { class: "opciones" },
      h("legend", { class: "campo-t" }, titulo, pista ? " " : null, pista ? h("small", {}, pista) : null),
      items.map((it) => h("label", { class: "opcion" },
        h("input", { type: tipo, name: nombre, value: it.valor, checked: !!it.marcado, disabled: !!it.deshabilitado }),
        h("span", {}, it.texto, it.nota ? h("small", {}, it.nota) : null))));

  /** Chip de mayúsculas cortas. Recibe el texto y la variante ("suave"|"neutro"|"borde"; sin ella, el principal). */
  const chip = (texto, variante) => h("span", { class: `chip${variante ? ` ${variante}` : ""}` }, texto);

  /** Texto que se copia con un toque. Recibe { texto, etiqueta, aviso, copiado } (`copiado` = pintarlo ya en «Copiado»). */
  const copiar = ({ texto, etiqueta, aviso: etiquetaBoton = T("sitio.ds.copiar_codigo"), copiado = false } = {}) => {
    const btn = h("button", {
      type: "button", class: copiado ? "listo" : null, "aria-label": copiado ? null : etiquetaBoton,
      "aria-live": copiado ? "polite" : null,
    });
    const pintar = (listo) => {
      btn.className = listo ? "listo" : "";
      if (listo) btn.setAttribute("aria-live", "polite");
      btn.replaceChildren(ico(listo ? "check" : "copiar"), listo ? T("sitio.ds.copiado") : T("sitio.ds.copiar"));
    };
    pintar(copiado);
    btn.addEventListener("click", () => {
      try { navigator.clipboard.writeText(texto).catch(() => {}); } catch (e) { /* sin portapapeles: igual avisa */ }
      pintar(true);
      setTimeout(() => pintar(false), 2000);
    });
    const caja = h("div", { class: "copiar" }, h("code", {}, texto), btn);
    return etiqueta ? h("label", { class: "campo" }, h("span", { class: "campo-t" }, etiqueta), caja) : caja;
  };

  /** Formulario en tarjeta. Recibe { secciones:[{leyenda, opciones:boolean, hijos:[]}], botones:[], onSubmit }. */
  const formulario = ({ secciones = [], botones = [], onSubmit } = {}) =>
    h("form", { class: "card formulario", onsubmit: onSubmit || ((ev) => ev.preventDefault()) },
      secciones.map((s) => h("fieldset", { class: s.opciones ? "opciones" : null },
        s.leyenda ? h("legend", {}, s.leyenda) : null, ...s.hijos)),
      botones.length ? h("div", { class: "botones" }, ...botones) : null);

  /** Dos o más campos en una fila (se acomodan solos). Recibe los campos. */
  const filaCampos = (...campos) => h("div", { class: "fila-campos" }, ...campos);

  // ---------- estado ----------

  /** Insignia redonda de estado. Recibe la clase ("ok"|"warn"|"bad"|"nd"), el símbolo y, si va sola, su etiqueta accesible. */
  // a «✕» badge is read as «problem» by screen readers (the glyph alone is read as a multiplication sign)
  const insignia = (clase, simbolo, etiqueta) => {
    const dicha = etiqueta || (simbolo === "✕" ? T("sitio.ds.problema") : null);
    return h("span", { class: `badge ${clase}`, role: dicha ? "img" : null, "aria-label": dicha }, simbolo);
  };

  /** Línea de estado: insignia + texto. Recibe la clase, el símbolo, el texto y, si hace falta, la etiqueta accesible de la insignia. */
  const estado = (clase, simbolo, texto, etiqueta) => h("p", { class: "estado" }, insignia(clase, simbolo, etiqueta), texto);

  Object.assign(dsShared, { uid, fragmento, conBrillo });

  return {
    sellosPasos, listaPasos, primerosPasos, cuentaRegresiva, ico, logo, marca, avatar, tarjeta, pie, cargando, errorCarga,
    estadoVacio, aviso, dialogoVersion, avisoCoach, confirmacion, bannerCambio, filaHistorial, boton, flotante, botonIco,
    dialogo, filaMuestra, burbuja, campo, opciones, chip, copiar, formulario, filaCampos, insignia, estado,
  };
})();
