// Componentes del sistema de diseño «Ahí la Llevas». Cada función arma el HTML con EXACTAMENTE las clases de su
// preview (componentes.css) y devuelve un nodo (o un fragmento). Solo pinta: lo que se muestra lo decide Python.
// Van colgadas de `DS` para no chocar con los nombres de app.js / vistas.js (aviso, badge, silueta…).
// Necesita base.js (h, sv, fmt), iconos.js (icono) y charts.js (lineChart, barChart, silueta…) cargados antes.
const DS = (() => {
  let _id = 0;
  const uid = (pre) => `${pre}-${++_id}`;

  /** Ícono del sistema (clase `ico`, el tamaño lo da el CSS). Recibe el nombre de iconos.js. */
  const ico = (nombre) => {
    const s = icono(nombre, 20);
    s.setAttribute("class", "ico");
    s.removeAttribute("width");
    s.removeAttribute("height");
    return s;
  };

  const ZONA_VAR = { Z1: "var(--z1)", Z2: "var(--z2)", Z3: "var(--z3)", Z4: "var(--z4)", Z5: "var(--z5)" };
  const BARRAS_LOGO = [[6, 38, 16, "var(--z1)"], [17, 30, 24, "var(--z2)"], [28, 22, 32, "var(--z3)"], [39, 15, 39, "var(--z4)"], [50, 8, 46, "var(--z5)"]];
  /** Logo de 5 barras con los colores de zona (--z1…--z5). Recibe una clase opcional para el SVG. */
  const logo = (clase) => sv("svg", { viewBox: "0 0 64 64", "aria-hidden": "true", class: clase || null },
    BARRAS_LOGO.map(([x, y, alto, fill]) => sv("rect", { x, y, width: 8, height: alto, rx: 4, fill })));

  /** Las 5 barras del logo como primeros pasos. `hechos` van encendidas, de izquierda a derecha, sobre las apagadas; las que van de
   *  `desde` en adelante son nuevas y suben. `sigue`: la que falta se asoma. `brinca`: brincan todas. `espera`: se arman las 5 sin parar. */
  const barrasPasos = ({ hechos = 0, desde = hechos, sigue = false, brinca = false, espera = false, etiqueta } = {}) =>
    sv("svg", { class: "pi-barras", viewBox: "0 0 64 60", role: "img", "aria-label": etiqueta }, BARRAS_LOGO.map(([x, y, alto, color], i) => {
      const barra = (clase, fill = color) => sv("rect", { class: clase, x, y, width: 8, height: alto, rx: 4, fill });
      if (espera) return sv("g", {}, barra("a-arma"));
      return sv("g", { class: brinca ? "a-brinca" : null }, barra(null, "var(--grid)"),
        i < hechos ? barra(i >= desde ? `a-sube a-d${i + 1}` : null) : sigue && i === hechos ? barra("a-asoma") : null);
    }));

  const fragmento = (...hijos) => {
    const f = document.createDocumentFragment();
    f.append(...hijos.flat().filter((n) => n !== null && n !== undefined && n !== false));
    return f;
  };

  // ---------- marca y contenedores ----------

  /** Marca: logo + nombre. Recibe el nombre (por defecto «ahí la llevas»). */
  const marca = (nombre = "ahí la llevas") => h("span", { class: "marca" }, logo(), h("span", { class: "nombre" }, nombre));

  /** Tarjeta. Recibe { titulo, clase, tag, accion } y los hijos; el título va en <h3 class="card-t">. `accion` = { href, etiqueta } pone un «+» en el
   *  encabezado (liga de 44 px de toque que no cambia la altura de la tarjeta; `etiqueta` es su aria-label) y solo se pinta si hay título. */
  const tarjeta = ({ titulo, clase, tag = "section", accion = null } = {}, ...hijos) =>
    h(tag, { class: `card${clase ? ` ${clase}` : ""}` },
      titulo && accion && accion.href ? h("div", { class: "card-cab" }, h("h3", { class: "card-t" }, titulo),
        h("a", { class: "card-mas", href: accion.href, "aria-label": accion.etiqueta, title: accion.etiqueta }, "+"))
        : titulo ? h("h3", { class: "card-t" }, titulo) : null, ...hijos);

  /** Pie de página. Recibe { aviso, fuente, enlace: {texto, href}, idiomas: [{ id, texto }], actual } (idiomas: selector nativo con globo; el JS de actualizar.js envía el formulario al cambiar). */
  const pie = ({ idiomas = null, actual = "", aviso = T("sitio.ds.pie_aviso"), fuente = T("sitio.ds.pie_fuente"), enlace = { texto: T("sitio.ds.pie_privacidad"), href: "/privacidad" } } = {}) =>
    h("footer", { class: "pie" }, h("p", {}, aviso), h("div", { class: "pie-fila" },
      idiomas ? h("form", { class: "pie-idioma", method: "post", action: "/idioma" },
        h("label", { for: "pie-idioma-sel", class: "sr" }, T("sitio.ds.pie_idioma")), ico("globo", 16),
        h("select", { id: "pie-idioma-sel", name: "idioma" }, ...idiomas.map((l) => h("option", { value: l.id, lang: l.id, selected: l.id === actual }, l.texto)))) : null,
      h("p", {}, fuente, enlace ? " · " : null, enlace ? h("a", { href: enlace.href }, enlace.texto) : null)));

  /** Pantalla de carga: el logo se arma. Recibe la frase que va debajo. */
  const cargando = (frase = T("sitio.ds.cargando"), { pagina = false } = {}) => h("div", { class: pagina ? "cargando pagina" : "cargando", role: "status" }, logo(), h("p", { class: "frase" }, frase));

  /** Error de carga. Recibe { titulo, texto, detalle, onReintentar }. */
  const errorCarga = ({ titulo = T("sitio.ds.error_t"), texto = "", detalle = "", onReintentar } = {}) =>
    h("div", { class: "error-carga", role: "alert" }, logo("logo-quieto"), h("p", { class: "ec-t" }, titulo), h("p", { class: "ec-x" }, texto),
      h("button", { class: "boton", type: "button", onclick: onReintentar }, T("sitio.ds.reintentar")),
      detalle ? h("details", {}, h("summary", {}, T("sitio.ds.detalle")), h("code", {}, detalle)) : null);

  /** Estado vacío. Recibe { icono (null = sin ícono), titulo, texto, accion: {texto, href} | {texto, deshabilitado}, secundaria (liga debajo del botón:
   *  {texto, href} o {texto, onclick}), arte (dibujo de ARTE: va en lugar del ícono y reserva la ranura de la liga), espera (lo animado se repite hasta que
   *  llegan los datos), unaVez (nombre de la pantalla: DS.animar.unaVez lo anima una vez por apertura) }; se pone dentro de una tarjeta. */
  const estadoVacio = ({ icono: nombre, titulo, texto, accion, secundaria, arte, espera = false, unaVez } = {}) =>
    h("div", { class: `vacio${arte ? " con-arte" : ""}${espera ? " espera" : ""}`, "data-una-vez": unaVez },
      arte || (nombre === null ? null : ico(nombre || "punto")), h("p", { class: "vc-t" }, titulo), texto ? h("p", { class: "vc-x" }, texto) : null,
      accion ? (accion.deshabilitado ? h("button", { class: "boton", type: "button", disabled: true }, accion.texto) : h("a", { class: "boton", href: accion.href }, accion.texto)) : null,
      arte || secundaria ? h("div", { class: "vc-sec" }, secundaria ? boton(secundaria.texto, { variante: "texto", href: secundaria.href, onclick: secundaria.onclick }) : null) : null);

  /** Los pasos que faltan, como lista de ligas. Recibe [{ texto, href }]. */
  const listaPasos = (items = []) => h("div", { class: "pi-lista" },
    items.map((p) => h("a", { class: "pi-paso", href: p.href }, p.texto, h("span", { "aria-hidden": "true" }, "\u203a"))));

  /** Primeros pasos con barras. Recibe { vista: "garmin" | "reloj" | "historial" (grandes y centradas) | "compacta" | "completa" (altura fija:
   *  barras chicas, una línea y la fila del botón), barras (lo de barrasPasos), cuenta (línea chica bajo las barras), titulo (en las
   *  chicas, la línea), texto, acciones: [nodos], nota (nodo con su ranura), mientras (rótulo de la lista), lista: [{ texto, href }] }.
   *  Se anima cuando el nodo o uno de arriba tiene `anim`. */
  const primerosPasos = ({ vista = "compacta", barras = {}, cuenta, titulo, texto, acciones = [], nota, mientras, lista = [] } = {}) => {
    const dibujo = barrasPasos({ ...barras, espera: vista === "historial", brinca: vista === "completa" });
    if (!["garmin", "reloj", "historial"].includes(vista)) return tarjeta({ clase: "pi-tarjeta pi-compacta" },
      h("div", { class: "pi-fila" }, dibujo, h("p", { class: "pi-linea" }, titulo)), h("div", { class: "pi-acciones" }, acciones));
    return tarjeta({ clase: `pi-tarjeta pi-grande${vista === "historial" ? " pi-espera" : ""}` }, dibujo,
      cuenta ? h("p", { class: "pi-cuenta" }, cuenta) : null,
      h("h3", { class: "pi-t a-aparece a-d2" }, titulo), h("p", { class: "pi-x a-aparece a-d3" }, texto),
      acciones.length ? h("div", { class: "pi-botones a-aparece a-d4" }, acciones) : null, nota || null,
      lista.length && mientras ? h("p", { class: "pi-mientras" }, mientras) : null, lista.length ? listaPasos(lista) : null);
  };

  /** Cuenta regresiva de la carrera en Hoy (toda la pieza es una liga al Plan). Recibe { modo: "renglon"|"tarjeta", titulo («Faltan 12 días»),
   *  nombre (texto de la persona: va como texto, nunca HTML), fecha, linea (frase de abajo, solo en tarjeta), href }. */
  const cuentaRegresiva = ({ modo = "renglon", titulo, nombre, fecha, linea, href = "/plan" } = {}) => modo === "tarjeta"
    ? h("a", { class: "card cuenta cuenta-tarjeta ancha", href },
      h("span", { class: "cuenta-t" }, ico("medalla"), h("span", {}, titulo)),
      h("span", { class: "cuenta-n" }, nombre, h("span", { class: "cuenta-f" }, ` · ${fecha}`)),
      linea ? h("span", { class: "cuenta-l" }, linea) : null)
    : h("a", { class: "card cuenta cuenta-renglon ancha", href },
      ico("medalla"), h("span", { class: "cuenta-n" }, nombre), h("span", { class: "cuenta-d" }, titulo), h("span", { class: "cuenta-f" }, fecha));

  /** Avatar: foto (`foto` = url) o iniciales con color estable. Recibe { iniciales, color (0..5), foto, grande }. */
  /** Pone el brillo de espera (`.av-cargando`) en `caja` hasta que `img` carga (o falla); la caja ya tiene su tamaño, así que nada cambia de altura. */
  const conBrillo = (caja, img) => {
    if (img.complete && img.naturalWidth) return img;
    caja.classList.add("av-cargando");
    const quitar = () => caja.classList.remove("av-cargando");
    img.addEventListener("load", quitar); img.addEventListener("error", quitar);
    return img;
  };
  const avatar = ({ iniciales = "?", color = 0, foto, grande = false } = {}) => {
    const caja = h("span", { class: `avatar ${["av-0", "av-1", "av-2", "av-3", "av-4", "av-5"][color % 6]}${grande ? " g" : ""}`, "aria-hidden": "true" });
    caja.append(foto ? conBrillo(caja, h("img", { src: foto, alt: "", width: 256, height: 256, loading: "lazy", decoding: "async" })) : iniciales);
    return caja;
  };

  /** Aviso con fondo. Recibe { clase: "warn"|"ok"|"bad", simbolo (insignia al inicio: el color no va solo), titulo, texto, onEntendido (agrega el botón «Entendido»), textoEntendido (otro texto para ese botón), accion {texto, onclick} (botón al lado) }. */
  const aviso = ({ clase = "warn", simbolo, titulo, texto, extra, onEntendido, accion, textoEntendido } = {}) =>
    h("div", { class: `aviso-fondo ${clase}${extra ? ` ${extra}` : ""}`, role: "status" }, titulo ? h("div", { class: "b-t" }, titulo) : null,
      simbolo ? h("div", { class: "estado" }, insignia(clase, simbolo), h("span", {}, texto)) : texto,
      onEntendido || accion ? h("div", { class: "aviso-acc" }, accion ? boton(accion.texto, { variante: "sec", chico: true, onclick: accion.onclick }) : null,
        onEntendido ? boton(textoEntendido || T("sitio.aviso.entendido"), { variante: "texto", chico: true, onclick: onEntendido }) : null) : null);

  /** Aviso del coach (cuando ves a otra persona). Recibe el nombre. */
  /** Diálogo «Hay una versión nueva» (el real lo arma actualizar.js con el mismo marcado). Devuelve el <dialog>; se abre con .showModal(). */
  const dialogoVersion = ({ alActualizar = () => {}, alCerrar = () => {} } = {}) => {
    const d = h("dialog", { class: "dialogo dialogo-version", "aria-labelledby": "dv-demo-t" },
      h("h3", { class: "dl-t", id: "dv-demo-t" }, T("sitio.version_nueva")), h("p", { class: "dv-cuerpo" }, T("sitio.version_cuerpo")),
      h("div", { class: "dv-botones" }, h("button", { type: "button", class: "boton texto", onclick: () => { d.close(); alCerrar(); } }, T("sitio.version_luego")),
        h("button", { type: "button", class: "boton", onclick: () => { d.close(); alActualizar(); } }, T("sitio.version_actualizar"))));
    return d;
  };
  const avisoCoach = ({ nombre, volver = "/coach" } = {}) => h("div", { class: "barra-coach", role: "status" }, h("span", {}, T("sitio.coach.barra", { nombre })), h("a", { href: volver }, T("sitio.coach.volver")));

  /** Confirmación antes de borrar o perder datos. Recibe { titulo, texto, lista:[], nota, confirmar, cancelar, onConfirmar, onCancelar }. */
  const confirmacion = ({ titulo, texto, lista = [], nota, confirmar = T("sitio.ds.si"), cancelar = T("sitio.ds.cancelar"), onConfirmar, onCancelar } = {}) => {
    const id = uid("cf");
    return h("div", { class: "confirmacion", role: "alertdialog", "aria-labelledby": id },
      h("p", { class: "cf-t", id }, insignia("bad", "!"), titulo),
      texto ? h("p", {}, texto) : null,
      lista.length ? h("ul", {}, lista.map((t) => h("li", {}, t))) : null,
      nota ? h("p", { class: "mu" }, nota) : null,
      h("div", { class: "botones" }, boton(confirmar, { variante: "peligro", onclick: onConfirmar }), boton(cancelar, { variante: "sec", onclick: onCancelar })));
  };

  /** Banner «alguien más cambió tu plan». Recibe { quien, texto, cuando, verHref, verTexto, onDeshacer, onCerrar } (sin onDeshacer no hay botón;
   *  con onCerrar hay una ✕ «Entendido» que recibe el banner para colapsarlo). */
  const bannerCambio = ({ quien, texto, cuando, verHref = "#", verTexto = T("sitio.ds.ver"), onDeshacer, onCerrar } = {}) => {
    const caja = h("div", { class: "banner-cambio", role: "status" },
      h("span", { class: "bc-t" }, quien ? h("b", {}, quien) : null, `${quien ? " " : ""}${texto}${cuando ? ` · ${cuando}` : ""}`),
      h("span", { class: "bc-acc" }, h("a", { class: "boton texto chico", href: verHref }, verTexto),
        onDeshacer ? boton(T("sitio.ds.deshacer"), { variante: "sec", chico: true, ico: "deshacer", onclick: onDeshacer }) : null,
        onCerrar ? h("button", { class: "boton-ico bc-x", type: "button", "aria-label": T("sitio.ds.entendido"), onclick: () => onCerrar(caja) }, "✕") : null));
    return caja;
  };

  /** Lista de cambios del plan. Recibe [{ quien, cuando, origen, texto, nuevo, deshecho, onDeshacer }]. */
  const filaHistorial = (items = []) => h("ul", { class: "historial" }, items.map((it) =>
    h("li", { class: `${it.nuevo ? "nuevo" : ""}${it.deshecho ? " deshecho" : ""}`.trim() || null },
      h("p", { class: "fh-q" }, h("b", {}, it.quien), ` · ${it.cuando}`, it.origen ? " · " : null, it.origen ? chip(it.origen, "neutro") : null),
      h("p", { class: "fh-d" }, it.texto),
      it.deshecho ? null : boton(T("sitio.ds.deshacer"), { variante: "sec", chico: true, ico: "deshacer", onclick: it.onDeshacer }))));

  // ---------- controles ----------

  /** Botón o liga con aspecto de botón. Recibe el texto y { variante: "sec"|"texto"|"peligro", chico, ico, cargando, deshabilitado, href, tipo, onclick }. */
  const boton = (texto, { variante, chico, ico: nombreIco, cargando: carg, deshabilitado, href, tipo = "button", onclick, ...resto } = {}) => {
    const clase = ["boton", variante, chico ? "chico" : null, carg ? "cargando" : null].filter(Boolean).join(" ");
    const hijos = [nombreIco ? ico(nombreIco) : null, texto];
    return href
      ? h("a", { class: clase, href, onclick, ...resto }, ...hijos)
      : h("button", { class: clase, type: tipo, disabled: !!deshabilitado, "aria-busy": carg ? "true" : null, onclick, ...resto }, ...hijos);
  };

  /** Botón flotante de acción (solo dentro de la app nativa: «Empezar»). Recibe el texto y { ico, onclick }. Con tabs: círculo con solo el ícono al centro de la barra
   *  (`.en-barra`); sin tabs: pastilla abajo a la derecha. El texto va siempre en `aria-label`. */
  const flotante = (texto, { ico: nombreIco, onclick } = {}) =>
    h("button", { class: "flotante", type: "button", "aria-label": texto, onclick }, nombreIco ? ico(nombreIco) : null, h("span", { class: "flotante-texto" }, texto));

  /** Botón redondo de solo ícono. Recibe el nombre del ícono, su etiqueta accesible y { onclick, expandido }. */
  const botonIco = (nombre, etiqueta, { onclick, expandido } = {}) =>
    h("button", { class: "boton-ico", type: "button", "aria-label": etiqueta, "aria-expanded": expandido === undefined ? null : String(expandido), onclick }, ico(nombre));

  /** Diálogo nativo (<dialog>): se abre con `.showModal()`, cierra con Esc, con el botón o tocando afuera. Recibe { titulo, cuerpo, cerrar }. */
  const dialogo = ({ titulo, cuerpo = [], cerrar = T("sitio.ds.cerrar") } = {}) => {
    const id = uid("dl");
    const d = h("dialog", { class: "dialogo", "aria-labelledby": id },
      h("div", { class: "dl-cab" }, h("h3", { class: "dl-t", id }, titulo), botonIco("cerrar", cerrar, { onclick: () => d.close() })),
      h("div", { class: "dl-cuerpo" }, cuerpo));
    d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
    return d;
  };

  /** Fila de ayuda con su muestra visual a la izquierda (mini cuadrito, ícono o marca) y el texto a la derecha. `muestras` son nodos ya armados. */
  const filaMuestra = (muestras, texto) =>
    h("div", { class: "fila-muestra" }, h("span", { class: "fm-muestra", "aria-hidden": "true" }, muestras), h("p", {}, texto));

  /** Burbuja de texto al pasar o enfocar con teclado (no cambia el layout: va absoluta). Recibe el elemento y el texto; devuelve el elemento con
   *  tabindex y aria-describedby. Necesita un ancestro con position: relative (el propio elemento lo es). */
  const burbuja = (el, texto) => {
    const id = uid("bu");
    el.classList.add("con-burbuja");
    el.setAttribute("tabindex", "0");
    el.setAttribute("aria-describedby", id);
    const b = h("span", { class: "burbuja", role: "tooltip", id }, texto);
    el.append(b);
    const ajustar = () => {   // recorta al viewport: se corre lo que se salga por los lados
      b.style.setProperty("--bu-dx", "0px");
      const r = b.getBoundingClientRect(), m = 6, ancho = document.documentElement.clientWidth;
      b.style.setProperty("--bu-dx", `${r.left < m ? m - r.left : r.right > ancho - m ? ancho - m - r.right : 0}px`);
    };
    el.addEventListener("mouseenter", ajustar);
    el.addEventListener("focus", ajustar);
    return el;
  };

  /** Campo con etiqueta. Recibe { etiqueta, opcional, tipo, valor, opciones:[{valor,texto}|texto], ayuda, error, corto, deshabilitado, nombre, attrs }. */
  const campo = ({ etiqueta, opcional, tipo = "text", valor, opciones, ayuda, error, corto, deshabilitado, nombre, attrs = {} } = {}) => {
    const idErr = error ? uid("err") : null;
    const comunes = { name: nombre, disabled: !!deshabilitado, "aria-invalid": error ? "true" : null, "aria-describedby": idErr, ...attrs };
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

  /** Casillas o radios. Recibe { titulo, pista, tipo: "checkbox"|"radio", nombre, items:[{texto, nota, marcado, deshabilitado, valor}] }. */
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
    const btn = h("button", { type: "button", class: copiado ? "listo" : null, "aria-label": copiado ? null : etiquetaBoton, "aria-live": copiado ? "polite" : null });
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
      secciones.map((s) => h("fieldset", { class: s.opciones ? "opciones" : null }, s.leyenda ? h("legend", {}, s.leyenda) : null, ...s.hijos)),
      botones.length ? h("div", { class: "botones" }, ...botones) : null);

  /** Dos o más campos en una fila (se acomodan solos). Recibe los campos. */
  const filaCampos = (...campos) => h("div", { class: "fila-campos" }, ...campos);

  // ---------- estado ----------

  /** Insignia redonda de estado. Recibe la clase ("ok"|"warn"|"bad"|"nd"), el símbolo y, si va sola, su etiqueta accesible. */
  const insignia = (clase, simbolo, etiqueta) =>
    h("span", { class: `badge ${clase}`, role: etiqueta ? "img" : null, "aria-label": etiqueta || null }, simbolo);

  /** Punto de color de 8 px (semáforo de recuperación): clase "ok"|"warn"|"bad"|"nd" y su texto solo para lectores de pantalla. */
  const punto = (clase, etiqueta) => h("span", { class: `punto-luz ${clase}` }, h("span", { class: "solo-lector" }, etiqueta));

  /** Línea de estado: insignia + texto. Recibe la clase, el símbolo, el texto y, si hace falta, la etiqueta accesible de la insignia. */
  const estado = (clase, simbolo, texto, etiqueta) => h("p", { class: "estado" }, insignia(clase, simbolo, etiqueta), texto);

  // ---------- navegación ----------

  /** Encabezado. Recibe { nombre, actualizado (texto o nodos), tema: "oscuro"|"claro", conAyuda, conMenu, menuAbierto, onAyuda, onTema, onMenu }. */
  const encabezado = ({ nombre, actualizado, tema = "oscuro", conAyuda = true, conMenu = false, menuAbierto = false, onAyuda, onTema, onMenu } = {}) =>
    h("header", { class: "encabezado" },
      h("div", { class: "encabezado-fila" }, marca(nombre),
        conAyuda ? botonIco("ayuda", T("sitio.ds.ayuda"), { onclick: onAyuda }) : null,
        botonIco(tema === "oscuro" ? "sol" : "luna", T(tema === "oscuro" ? "sitio.ds.tema_claro" : "sitio.ds.tema_oscuro"), { onclick: onTema }),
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
    const elegir = (op, foco) => { marcar(op.id); if (foco) botones().find((b) => b.dataset.id === String(op.id)).focus(); if (onCambio) onCambio(op.id); };
    caja.append(...ops.map((o, i) => h("button", { type: "button", role: tabs ? "tab" : null, "data-id": o.id,
      onclick: () => elegir(o, false),
      onkeydown: tabs ? (ev) => {
        const k = { ArrowRight: 1, ArrowLeft: -1 }[ev.key];
        if (k) { ev.preventDefault(); elegir(ops[(i + k + ops.length) % ops.length], true); }
      } : null }, o.texto)));
    marcar(activo);
    return caja;
  };

  /** Abrir más detalle. Recibe { titulo (texto o nodos), sub, abierto, liga (estilo «Ver pasos»), clase } y los hijos. */
  const desplegable = ({ titulo, sub, abierto, liga, clase } = {}, ...hijos) =>
    h("details", { class: `desplegable${liga ? " liga-d" : ""}${clase ? ` ${clase}` : ""}`, open: !!abierto },
      h("summary", {}, titulo, sub ? " " : null, sub ? h("small", {}, `· ${sub}`) : null, ico("flecha-abajo")), ...hijos);

  /** Un solo botón que despliega varias acciones debajo (Enter o espacio abren y cierran; Esc cierra y regresa al botón). Recibe
   *  { texto, abierto, clase, onAlternar(abierto) } y las acciones (botones o ligas). */
  const botonDespliega = ({ texto, abierto = false, clase, onAlternar } = {}, ...acciones) => {
    const id = uid("bd");
    const panel = h("div", { class: "bd-panel", id, hidden: !abierto }, ...acciones);
    const poner = (on) => { cab.setAttribute("aria-expanded", String(on)); panel.hidden = !on; if (onAlternar) onAlternar(on); };
    const cab = boton(texto, { variante: "sec", "aria-expanded": String(!!abierto), "aria-controls": id, onclick: () => poner(cab.getAttribute("aria-expanded") !== "true") });
    cab.append(ico("flecha-abajo"));
    return h("div", { class: `despliega${clase ? ` ${clase}` : ""}`, onkeydown: (e) => { if (e.key === "Escape" && !panel.hidden) { poner(false); cab.focus(); } } }, cab, panel);
  };

  /** Barra de navegación inferior. Recibe { items:[{id, texto, icono, href, punto, nuevo}], actual (id) }.
   *  `punto`: la pestaña reserva su puntito de «nuevo» (fuera del flujo: no mueve nada); `nuevo` lo enciende (también con data-nuevo="true"). */
  const tabs = ({ items = [], actual } = {}) =>
    h("nav", { class: "tabs", "aria-label": T("sitio.ds.secciones") }, items.map((it) =>
      h("a", { href: it.href, "data-tab": it.id, "data-nuevo": it.punto ? String(!!it.nuevo) : null, "aria-current": it.id === actual ? "page" : null },
        ico(it.icono), it.texto, it.punto ? h("span", { class: "tab-punto", "aria-hidden": "true" }) : null)));

  /** Bloque de espera suave (shimmer): una forma gris donde algo todavía está cargando. `forma`: "linea" | "circulo" | "bloque"; `ancho` y `alto` (CSS, opcionales).
   *  Vive dentro del espacio ya reservado (nunca cambia alturas) y es decorativo (aria-hidden). Con movimiento reducido queda quieto. */
  const esqueleto = ({ forma = "bloque", ancho = "", alto = "" } = {}) => {
    const n = h("span", { class: ["esq", forma === "linea" ? "esq-linea" : forma === "circulo" ? "esq-circulo" : "esq-bloque"].join(" "), "aria-hidden": "true" });
    if (ancho) n.style.width = ancho;
    if (alto) n.style.height = alto;
    return n;
  };
  /** Cambia el contenido de `caja`; si lo que había eran esqueletos, lo nuevo aparece con un fundido corto (~150 ms). */
  const sustituye = (caja, ...nodos) => {
    const eraEsq = !!caja.querySelector(".esq");
    caja.replaceChildren(...nodos);
    if (eraEsq) nodos.forEach((n) => { if (n && n.classList) n.classList.add("esq-entra"); });
  };

  /** Las caritas chicas apiladas de un grupo (hasta 3) y «+N»: `{caras:[{foto, color, iniciales}], mas, textoMas(n)}` -> arreglo de nodos (el selector de Viajes y la cabecera de la tarjeta). */
  const carasGrupo = ({ caras = [], mas = 0, textoMas = (n) => `+${n}` } = {}) => [
    ...caras.slice(0, 3).map((c) => {
      const caja = h("span", { class: `avatar ${["av-0", "av-1", "av-2", "av-3", "av-4", "av-5"][(Number(c.color) || 0) % 6]} sg-cara` });
      caja.append(c.foto ? conBrillo(caja, h("img", { src: c.foto, alt: "", onerror: (ev) => ev.target.remove() })) : c.iniciales || "?");
      return caja;
    }),
    mas > 0 ? h("span", { class: "sg-mas" }, textoMas(mas)) : null].filter(Boolean);

  /** Selector de grupos de Viajes: una fila que desliza a los lados de tarjetitas (una por grupo y «Tu viaje» al final); se elige una a la vez.
   *  Recibe { items:[{id, titulo, linea, caras:[{foto, color, iniciales}], mas, globo, nuevo}], actual (id), etiqueta, textoMas(n), onCambio(id) }.
   *  Tres renglones de una línea (nombre, destino y %, caritas con «+N») con altura reservada: la elegida solo cambia borde y fondo, nunca tamaño ni grosor.
   *  `globo` pone el ícono de globo en vez de caritas. `caja.llenar(items)` cambia lo de cada tarjetita sin repintar; `caja.poner(id)` cambia la elegida. */
  const selectorGrupos = ({ items = [], actual, etiqueta, textoMas = (n) => `+${n}`, onCambio } = {}) => {
    const caja = h("div", { class: "selector-grupos", role: "tablist", "aria-label": etiqueta });
    const tarjetas = items.map((it) => {
      const caras = h("span", { class: "sg-caras", "aria-hidden": "true" });
      const t = h("span", { class: "sg-t" }), l = h("span", { class: "sg-l" });
      const b = h("button", { type: "button", role: "tab", class: "sg-tarjeta", "data-id": it.id, onclick: () => { if (it.id !== caja.dataset.actual) { caja.poner(it.id); if (onCambio) onCambio(it.id); } } },
        t, l, caras, h("span", { class: "tab-punto", "aria-hidden": "true" }));
      b.llenar = (x) => {
        t.textContent = x.titulo || ""; l.textContent = x.linea || "";
        b.dataset.nuevo = String(!!x.nuevo);
        caras.replaceChildren(...(x.globo ? [ico("globo")] : carasGrupo({ caras: x.caras, mas: x.mas, textoMas })));
      };
      b.llenar(it);
      return b;
    });
    caja.llenar = (xs) => { for (const x of xs) { const b = tarjetas.find((y) => y.dataset.id === x.id); if (b) b.llenar(x); } };
    caja.poner = (id) => {
      caja.dataset.actual = id;
      for (const b of tarjetas) { const on = b.dataset.id === id; b.setAttribute("aria-selected", String(on)); b.tabIndex = on ? 0 : -1; if (on && b.scrollIntoView) b.scrollIntoView({ inline: "center", block: "nearest" }); }
    };
    caja.append(...tarjetas);
    caja.poner(actual);
    return caja;
  };

  /** Selector de semana. Recibe { texto, onAnterior, onSiguiente, sinAnterior, sinSiguiente }. */
  const selectorSemana = ({ texto, onAnterior, onSiguiente, sinAnterior, sinSiguiente } = {}) =>
    h("div", { class: "sel" },
      h("button", { type: "button", "aria-label": T("sitio.ds.sem_ant"), disabled: !!sinAnterior, onclick: onAnterior }, "‹"),
      h("span", { "aria-live": "polite" }, texto),
      h("button", { type: "button", "aria-label": T("sitio.ds.sem_sig"), disabled: !!sinSiguiente, onclick: onSiguiente }, "›"));

  /** Anillo de avance del plan. Recibe { pct (0–100), titulo, texto, etiqueta (aria-label del anillo) }. */
  const anilloPlan = ({ pct = 0, titulo, texto, etiqueta } = {}) => {
    const C = 2 * Math.PI * 30, p = Math.min(Math.max(pct, 0), 100);
    return h("div", { class: "plan" },
      sv("svg", { viewBox: "0 0 72 72", role: "img", "aria-label": etiqueta || `${Math.round(pct)} %` },
        sv("circle", { class: "f", cx: 36, cy: 36, r: 30 }),
        sv("circle", { class: "l", cx: 36, cy: 36, r: 30, "stroke-dasharray": C.toFixed(2), "stroke-dashoffset": (C * (1 - p / 100)).toFixed(2) }),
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
      ? h("button", { type: "button", class: clase, title: titulo, "aria-label": titulo, "aria-pressed": String(!!seleccionado), onclick: alTocar }, ...partes)
      : h("div", { class: clase, role: "group", title: titulo, "aria-label": titulo }, ...partes);
  };

  /**
   * Curva de frecuencia cardiaca de una actividad. Recibe { seg (duración total en segundos), fc:[lpm] (≤120 puntos, ya
   * bajados en Python) }. Línea simple en SVG, con rejilla y los minutos en el eje x.
   */
  const curvaFc = ({ seg, fc } = {}) => {
    const v = (fc || []).filter((x) => x != null);
    if (v.length < 2 || !seg) return null;
    const lo0 = Math.min(...v), hi0 = Math.max(...v);
    const ticks = ticksNice(lo0 - 2, hi0 + 2, 3);
    const lo = Math.min(lo0 - 2, ticks[0]), hi = Math.max(hi0 + 2, ticks[ticks.length - 1]);
    // Alto fijo (CSS) a cualquier ancho: el trazo va en un SVG que se estira (sin escalar el grosor) y los textos son HTML de 11 px reales.
    const X = (i) => (i / (fc.length - 1)) * 100, Y = (f) => 4 + ((hi - f) / (hi - lo)) * 92;
    const svg = sv("svg", { viewBox: "0 0 100 100", preserveAspectRatio: "none", "aria-hidden": "true" });
    for (const t of ticks) svg.append(sv("line", { class: "rej", x1: 0, x2: 100, y1: Y(t), y2: Y(t) }));
    svg.append(sv("polyline", { class: "ln", points: fc.map((f, i) => (f == null ? null : `${X(i).toFixed(2)},${Y(f).toFixed(2)}`)).filter(Boolean).join(" ") }));
    return h("div", { class: "graf curva-fc", role: "img", "aria-label": T("sitio.act.curva", { a: Math.round(lo0), b: Math.round(hi0) }) },
      h("div", { class: "cf-y" }, ...ticks.map((t) => h("span", { style: `top:${Y(t)}%` }, fmt(t, 0)))),
      h("div", { class: "cf-plot" }, svg),
      h("div", { class: "cf-x" }, ...[0, 0.5, 1].map((f) => h("span", {}, T("sitio.min_n", { n: fmt((seg * f) / 60, 0) })))));
  };

  /** Calendario de 7 días. Recibe los días (DS.diaCal). */
  const calendario = (...dias) => h("div", { class: "cal" }, ...dias.flat());

  /** Cuadro de número: { k (rótulo), valor, unidad, delta, deltaClase: "mal"|"neutro"|"" (o deltas:[[texto, clase]] para varias líneas) }. */
  const tile = ({ k, valor, unidad, delta, deltaClase, deltas } = {}) =>
    h("div", { class: "tile" }, h("span", { class: "k" }, k),
      h("span", { class: "big" }, valor, unidad ? h("small", {}, ` ${unidad}`) : null),
      (deltas || (delta ? [[delta, deltaClase]] : [])).map(([t, c]) => h("span", { class: `delta${c ? ` ${c}` : ""}` }, t)));

  /** Rejilla de cuadros de número. Recibe { etiqueta, clase } y los cuadros (DS.tile). */
  const tiles = ({ etiqueta, clase } = {}, ...cuadros) =>
    h("div", { class: `tiles${clase ? ` ${clase}` : ""}`, role: "group", "aria-label": etiqueta }, ...cuadros);

  /**
   * Barra de minutos por zona (Z1–Z5) con la marca de 80 %. dist = { minutos:{Z1…Z5}, bajo, limbo, alto }.
   * opts: { sinMeta (sin la marca de 80 %: la meta es semanal), leyenda (leyenda fija con % bajo la barra), compacta (delgada, sin corchetes), etiquetas (zona y % dentro de cada tramo, con leyenda en pantalla chica) }.
   */
  const barraZonas = (dist, { compacta = false, etiquetas = false, sinMeta = false, leyenda = false } = {}) => {
    const z = ["Z1", "Z2", "Z3", "Z4", "Z5"];
    const total = z.reduce((a, k) => a + dist.minutos[k], 0);
    if (total <= 0) return null;
    const pct = (k) => (dist.minutos[k] / total) * 100;
    const wrap = h("div", { class: `zbar-w${compacta ? " compacta" : ""}${etiquetas ? " con-etiquetas" : ""}` });
    const barra = h("div", { class: "zbar", role: "img", "aria-label": T("sitio.zb.aria", { b: fmt(dist.bajo, 0), l: fmt(dist.limbo, 0), a: fmt(dist.alto, 0) }) });
    const tip = h("div", { class: "tip zb-tip", hidden: true, role: "status" });
    const mostrar = (seg, k) => {
      tip.replaceChildren(h("b", {}, T("sitio.zb.tip", { k, m: fmt(dist.minutos[k]), p: fmt(pct(k), 0) })));
      tip.hidden = false;
      const r = seg.getBoundingClientRect(), w = wrap.getBoundingClientRect();
      tip.style.left = `${Math.min(Math.max(r.left - w.left + r.width / 2, 60), w.width - 60)}px`;
    };
    for (const k of z) {
      if (dist.minutos[k] <= 0) continue;   // un tramo vacío no se pinta: así el primero y el último con datos llevan las esquinas redondas
      const seg = h("div", { style: `flex:${dist.minutos[k]} 1 0;background:${ZONA_VAR[k]}`, tabindex: "0",
        "aria-label": T("sitio.zb.seg", { k, m: fmt(dist.minutos[k]), p: fmt(pct(k), 0) }) });
      if (etiquetas) seg.append(h("span", { class: "zb-t", "aria-hidden": "true" }, h("span", { class: "zb-z" }, k), h("span", {}, `${fmt(pct(k), 0)} %`)));
      seg.addEventListener("pointerenter", () => mostrar(seg, k));
      seg.addEventListener("pointerdown", () => mostrar(seg, k));
      seg.addEventListener("focus", () => mostrar(seg, k));
      seg.addEventListener("pointerleave", () => (tip.hidden = true));
      seg.addEventListener("blur", () => (tip.hidden = true));
      barra.append(seg);
    }
    wrap.append(tip, barra);
    if (!compacta && !sinMeta) {
      wrap.append(h("div", { class: "brackets", "aria-hidden": "true" }, [["Z1", "Z2"], ["Z3"], ["Z4", "Z5"]].map((g) => {
        const m = g.reduce((a, k) => a + dist.minutos[k], 0);
        return h("div", { style: `flex:${m} 1 0;${m <= 0 ? "display:none" : ""}` });
      })));
    }
    if (!sinMeta) wrap.append(h("div", { class: "meta80", "aria-hidden": "true" }, compacta ? null : h("i", {}, T("sitio.zb.meta"))));
    if (leyenda) {
      wrap.append(h("div", { class: "leyenda zb-ley fija" }, z.filter((k) => dist.minutos[k] > 0).map((k) =>
        h("span", {}, h("i", { style: `background:${ZONA_VAR[k]}`, "aria-hidden": "true" }), `${k} ${fmt(pct(k), 0)} %`))));
    } else if (etiquetas) {
      wrap.append(h("div", { class: "leyenda zb-ley" }, z.filter((k) => dist.minutos[k] > 0).map((k) =>
        h("span", {}, h("i", { style: `background:${ZONA_VAR[k]}`, "aria-hidden": "true" }), k))));
    }
    return wrap;
  };

  // ---------- datos ----------

  /** Señales de recuperación. Recibe { estado:{clase,simbolo,titulo,texto}, senales:[{clase,simbolo,nombre,texto}], nota }. */
  const senales = ({ estado: est, senales: lista = [], nota } = {}) => fragmento(
    est ? h("p", { class: "estado" }, insignia(est.clase, est.simbolo), h("span", {}, h("b", {}, est.titulo), " ", est.texto ? h("span", { class: "mu" }, `· ${est.texto}`) : null)) : null,
    h("ul", { class: "senales" }, lista.map((s) => h("li", {}, insignia(s.clase, s.simbolo), h("div", {}, h("div", { class: "sn-n" }, s.nombre), h("div", { class: "sn-t" }, s.texto))))),
    nota ? h("p", { class: "nota" }, nota) : null);

  /** Tabla con scroll lateral. Recibe { etiqueta, columnas:[{texto, num}], filas:[{celdas:[texto | {t, clase}], destacada}] }. */
  const tabla = ({ etiqueta, columnas = [], filas = [] } = {}) =>
    h("div", { class: "tabla-scroll", tabindex: "0", role: "region", "aria-label": etiqueta },
      h("table", { class: "tabla" },
        h("thead", {}, h("tr", {}, columnas.map((c) => h("th", { class: c.num ? "num" : null }, c.texto)))),
        h("tbody", {}, filas.map((f) => h("tr", { class: f.destacada ? "destacada" : null }, f.celdas.map((c, i) => {
          const celda = c !== null && typeof c === "object" && !c.nodeType ? c : { t: c };
          return h("td", { class: [columnas[i] && columnas[i].num ? "num" : null, celda.clase].filter(Boolean).join(" ") || null }, celda.t);
        }))))));

  /** Mejores marcas y carreras. Recibe { marcas:[{icono, nombre, valor, fecha, nueva, etiqueta}], carreras:[{fecha, icono, resumen, filas:[[k, v]], cuerpo:[nodos], abierta, id}] }. */
  const ranking = ({ marcas = [], carreras = [] } = {}) => fragmento(
    h("div", { class: "marcas" }, marcas.map((m) =>
      h("div", { class: "marca-t", role: "group", "aria-label": m.etiqueta || `${m.nombre}: ${m.valor}, ${m.fecha}` },
        h("span", { class: "mt-n" }, ico(m.icono || "medalla"), m.nombre, m.nueva ? chip(T("sitio.ds.nuevo")) : null),
        h("span", { class: "mt-v" }, m.valor), h("span", { class: "mt-f" }, m.fecha)))),
    carreras.length ? h("div", { class: "carreras" }, carreras.map((c) =>
      h("details", { class: "desplegable", open: !!c.abierta },
        h("summary", {}, ico(c.icono || "medalla"), c.fecha, h("span", { class: "cr-v" }, c.resumen), ico("flecha-abajo")),
        h("div", {}, (c.filas || []).map(([k, v]) => h("div", { class: "kv" }, h("span", {}, k), h("span", {}, v))), ...(c.cuerpo || []))))) : null);

  /** Grupo de barras de la hoja InBody. Recibe { titulo, franja:[{texto, pct, normal}], filas:[{nombre, unidad, zona, zonaColor, textoZona, aria, normal:[izq, ancho], colores:[bajo, normal, alto] (aviso|bien|mal|fuerte; van en la tira de arriba de la barra; sin ellos queda vacía), normalTxt, barra, valor, dentro, ticks:[[izq, texto]]}] }. */
  const ibGrupo = ({ titulo, franja = [], filas = [] } = {}) =>
    h("div", { class: "ib-grupo" },
      titulo ? h("h3", {}, titulo) : null,
      franja.length ? h("div", { class: "ib-franja", "aria-hidden": "true" }, franja.map((f) => h("span", { class: f.normal ? "normal" : null, style: `width:${f.pct}%` }, f.texto))) : null,
      filas.map((f) => h("div", { class: "ib-fila", role: "img", "aria-label": f.aria },
        h("div", { class: "ib-nombre" }, h("b", {}, f.nombre), h("small", {}, f.unidad), h("span", { class: ["ib-zona", f.zona, f.zonaColor ? "c-" + f.zonaColor : ""].filter(Boolean).join(" "), "aria-hidden": "true" }, f.textoZona)),
        h("div", { class: "ib-tira", "aria-hidden": "true" },   // zonas de color: bajo, normal y alto (cada color lo manda Python); el lugar se reserva siempre
          f.colores && f.normal[1] > 0
            ? [[0, f.normal[0], f.colores[0]], [f.normal[0], f.normal[1], f.colores[1]], [f.normal[0] + f.normal[1], 100 - f.normal[0] - f.normal[1], f.colores[2]]]
              .map(([izq, ancho, c]) => h("i", { class: ["ib-z", "z-" + c].join(" "), style: `left:${izq}%;width:${ancho}%` }))
            : null),
        h("div", { class: "ib-pista" }, h("i", { class: "ib-normal", style: `left:${f.normal[0]}%;width:${f.normal[1]}%` }),
          h("i", { class: "ib-barra", style: `width:${f.barra}%` }),
          h("span", { class: `ib-valor${f.dentro ? " dentro" : ""}`, style: `left:${f.barra}%` }, f.valor)),
        h("div", { class: "ib-ticks", "aria-hidden": "true" }, f.ticks.map(([izq, t]) => h("span", { style: `left:${izq}%` }, t))),
        h("div", { class: "ib-normal-txt" }, f.normalTxt || ""))));   // el renglón siempre ocupa su lugar (altura fija)

  /** Puntuación InBody y grasa visceral en dos cuadros. Recibe { puntuacion:{valor, delta, deltaClase}, visceral:{valor, rango, clase, simbolo, texto} } (cualquiera puede faltar). */
  const ibPuntuacion = ({ puntuacion, visceral } = {}) =>
    h("div", { class: "ib-punt" },
      puntuacion ? h("div", { class: "tile" }, h("span", { class: "k" }, T("sitio.ds.ib_punt")),
        h("span", { class: "big" }, puntuacion.valor, h("small", {}, "/100")),
        puntuacion.delta ? h("span", { class: `delta${puntuacion.deltaClase ? ` ${puntuacion.deltaClase}` : ""}` }, puntuacion.delta) : null) : null,
      visceral ? h("div", { class: "tile" }, h("span", { class: "k" }, T("sitio.ds.visceral")),
        h("span", { class: "big" }, visceral.valor, h("small", {}, T("sitio.ds.rango", { r: visceral.rango }))), estado(visceral.clase, visceral.simbolo, visceral.texto)) : null);

  /** Hoja InBody: un grupo de barras y, debajo, la puntuación. Recibe lo de ibGrupo más { puntuacion, visceral }. */
  const hojaInBody = ({ franja = [], filas = [], puntuacion, visceral } = {}) => fragmento(
    ibGrupo({ franja, filas }), puntuacion || visceral ? ibPuntuacion({ puntuacion, visceral }) : null);

  /**
   * Sesión del plan, cerrada y que se abre. Recibe { nombre, minutos (o sub: texto en lugar de «N min»), hoy, abierta, estado:{clase,simbolo,texto},
   * silueta (nodo, p. ej. DS.silueta(...)), titulo (de la silueta), cuerpo:[nodos] (lo que se ve al abrir) }.
   */
  const filaSesion = ({ nombre, minutos, sub, hoy, abierta, estado: est, silueta: sil, titulo, cuerpo = [], id } = {}) =>
    h("details", { class: `fila-ses${hoy ? " hoy" : ""}`, open: !!abierta, id },
      h("summary", {},
        h("span", { class: "fs-n" }, hoy ? chip(T("sitio.ds.hoy")) : null, nombre, sub || minutos != null ? " " : null,
          sub || minutos != null ? h("small", {}, `· ${sub || T("sitio.min_n", { n: minutos })}`) : null),
        est ? h("span", { class: "estado" }, insignia(est.clase, est.simbolo), est.texto) : null,
        sil ? h("span", { class: "fs-sil" }, titulo ? h("span", { class: "titulo-sil" }, titulo) : null, sil) : null),
      cuerpo.length ? h("div", { class: "fs-cuerpo" }, ...cuerpo) : null);

  /** Barra de minutos trotando contra caminando. Recibe { trote, caminata, nota } en minutos. */
  const barraTroteCaminata = ({ trote = 0, caminata = 0, nota } = {}) => fragmento(
    h("div", { class: "barra-rw", role: "img", "aria-label": T("sitio.rw.aria", { t: trote, c: caminata }) },
      h("i", { class: "trote", style: `flex:${trote} 1 0` }), h("i", { class: "camina", style: `flex:${caminata} 1 0` })),
    h("div", { class: "leyenda" }, h("span", {}, h("i", { class: "trote", "aria-hidden": "true" }), T("sitio.rw.trote", { t: trote })),
      h("span", {}, h("i", { class: "camina", "aria-hidden": "true" }), T("sitio.rw.camina", { c: caminata }))),
    nota ? h("p", { class: "nota" }, nota) : null);

  // ---------- gráficas ----------

  /** Leyenda. Recibe [[color o clase, texto o nodos]]: "var(--serie-1)" pinta el cuadrito de ese color; otro texto es la clase de la marca (raya, pto…). */
  const leyenda = (items = []) => h("div", { class: "leyenda" }, items.map(([c, texto]) =>
    h("span", {}, h("i", { style: c.includes("var(") ? `background:${c}` : null, class: c.includes("var(") ? null : c, "aria-hidden": "true" }), texto)));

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

  /** Animaciones (todas se apagan con prefers-reduced-motion). `tema(aplicar, boton)`: cambio de tema con un círculo que
   *  nace en el botón (sin la API, cambia al instante). `entrada()`: la primera vez que se pinta Hoy, anillo y barras se
   *  llenan (clase en <html> que se quita sola); las repintadas posteriores no animan. `unaVez()`: lo que lleva `data-una-vez="<pantalla>"`
   *  se anima (clase `anim`) la primera vez que está a la vista en esta apertura de la app (y entonces se llama su `alVerse()`, si lo trae); al volver a la pestaña o repintar sale quieto.
   *  Con `data-en-pantalla` espera además a que entre en la pantalla (IntersectionObserver; sin él, igual que los demás).
   *  Con la app en segundo plano nada cuenta como visto. Se llama al cambiar de vista, al volver a la app y al pintar algo que llega tarde. */
  const animar = (() => {
    const sinMov = () => window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
    let hecha = false;
    const yaAnimadas = new Set();
    const mostrar = (el) => { yaAnimadas.add(el.dataset.unaVez); el.classList.add("anim"); if (el.alVerse) el.alVerse(); };
    return {
      tema(aplicar, boton) {
        if (!document.startViewTransition || sinMov()) return aplicar();
        const r = boton ? boton.getBoundingClientRect() : { left: innerWidth, top: 0, width: 0, height: 0 };
        const x = r.left + r.width / 2, y = r.top + r.height / 2;
        const fin = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
        const t = document.startViewTransition(aplicar);
        t.ready.then(() => document.documentElement.animate(
          { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${fin}px at ${x}px ${y}px)`] },
          { duration: 450, easing: "ease-out", pseudoElement: "::view-transition-new(root)" })).catch(() => {});
      },
      entrada() {
        if (hecha) return;
        hecha = true;
        if (sinMov()) return;
        const raiz = document.documentElement, quitar = () => {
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
            if (el.dataset.enPantalla !== undefined && window.IntersectionObserver) {   // espera a estar dentro de la pantalla
              if (el.mirando) el.mirando.disconnect();   // uno nuevo vuelve a avisar si ya está a la vista (p. ej. al volver a la app)
              el.mirando = new IntersectionObserver((vistas, o) => {
                if (!vistas.some((v) => v.isIntersecting) || document.hidden || el.closest("[hidden]")) return;
                o.disconnect();
                el.mirando = null;
                if (!yaAnimadas.has(el.dataset.unaVez)) mostrar(el);
              }, { threshold: 0.6 });
              el.mirando.observe(el);
            } else mostrar(el);
          }
        }
      },
    };
  })();

  // ---------- Grupo ----------

  /** Anillo chico de avance (hechas/total). Recibe { pct (0–100), etiqueta (aria-label) }. */
  const anilloMini = ({ pct = 0, etiqueta } = {}) => {
    const C = 2 * Math.PI * 40, p = Math.min(Math.max(pct, 0), 100);
    return sv("svg", { class: "anillo-mini", viewBox: "0 0 100 100", role: "img", "aria-label": etiqueta || `${Math.round(p)} %` },
      sv("circle", { class: "f", cx: 50, cy: 50, r: 40 }),
      sv("circle", { class: "l", cx: 50, cy: 50, r: 40, "stroke-dasharray": C.toFixed(2), "stroke-dashoffset": (C * (1 - p / 100)).toFixed(2) }),
      sv("text", { x: 50, y: 58 }, `${Math.round(p)}`));
  };

  /** Barra fina de avance. Recibe { pct (0–100), etiqueta }. */
  const barraFina = ({ pct = 0, etiqueta } = {}) =>
    h("div", { class: "barra-fina", role: "img", "aria-label": etiqueta || `${Math.round(pct)} %` }, h("div", { style: `width:${Math.min(Math.max(pct, 0), 100)}%` }));

  /** Puntos de la semana. Recibe { dias: ["hecha"|"libre"|"futuro"], etiqueta }. */
  const puntosSemana = ({ dias = [], etiqueta } = {}) =>
    h("div", { class: "puntos-sem", role: "img", "aria-label": etiqueta }, dias.map((d) => h("span", { class: `pt ${d}` })));

  /** Mini calendario de la semana (lun-dom) de una tarjeta: 7 celdas de tamaño fijo con la letra del día y, si se hizo algo, el emoji de su categoría
   *  (o un punto lleno si no se conoce) ; la de hoy lleva marco. Sin `celdas` (en pausa o sin datos) reserva el mismo espacio, invisible.
   *  Recibe { celdas:[{ hecha, hoy, emoji, etiqueta }], letras:[7 textos], etiqueta }. */
  const miniSemana = ({ celdas = [], letras = [], etiqueta } = {}) =>
    h("div", Object.assign({ class: `mini-semana${celdas.length ? "" : " vacia"}` }, celdas.length ? { role: "img", "aria-label": etiqueta } : { "aria-hidden": "true" }),
      letras.map((l, i) => { const c = celdas[i] || {};
        return h("span", { class: "ms-col" }, h("span", { class: "ms-d" }, l),
          h("span", { class: `ms-c${c.hecha ? " hecha" : ""}${c.hoy ? " hoy" : ""}`, title: c.etiqueta || null }, c.hecha && c.emoji ? c.emoji : null)); }));

  /** Reacción recibida. Recibe { emoji, n, mia, etiqueta, nueva, onclick }; la cuenta solo se ve con n > 1. */
  const chipReaccion = ({ emoji, n = 1, mia = false, etiqueta, nueva = false, onclick } = {}) =>
    h("button", { type: "button", class: `reac${mia ? " mia" : ""}${nueva ? " nueva" : ""}`, "aria-label": etiqueta, "aria-pressed": String(!!mia), onclick },
      h("span", { class: "em", "aria-hidden": "true" }, emoji), n > 1 ? h("span", {}, String(n)) : null);

  /** Botón «＋ Reacción». Recibe { texto, etiqueta, onclick }. */
  const botonReaccion = ({ texto = T("sitio.gr.reaccion"), etiqueta, onclick } = {}) =>
    h("button", { type: "button", class: "reac-mas", "aria-label": etiqueta, onclick }, h("span", { "aria-hidden": "true" }, "＋"), texto);

  /** Selector de reacciones: los emojis en una cuadrícula. Recibe { emojis, onElegir(emoji) }. */
  const selectorReaccion = ({ emojis = [], onElegir } = {}) =>
    h("div", { class: "reac-pick", role: "group", "aria-label": T("sitio.gr.elegir") },
      emojis.map((e) => h("button", { type: "button", class: "reac-op", onclick: () => onElegir && onElegir(e) }, e)));

  /** Tocar el avatar o el nombre dentro de una cabecera desplegable abre el perfil (captura el toque antes de que despliegue). */
  const abrirPersona = (cab, alPersona) => {
    if (!alPersona) return;
    cab.classList.add("con-perfil");
    cab.addEventListener("click", (ev) => {
      if (ev.target.closest(".avatar, .mi-nombre, .act-nombre")) { ev.stopPropagation(); alPersona(); }
    }, true);
  };

  /** Tarjeta de una persona del grupo, cerrada por defecto. Recibe { nombre, foto, iniciales, color, pct, etiquetaAnillo, insignias:[texto],
   *  linea (texto), pausa (texto), dias, etiquetaDias, semana (nodo de miniSemana-plan: DS.semanaPlanTarjeta), calendario (nodo de DS.miniSemana), reacciones (nodos), detalle (nodos), abierto, etiquetaAbrir, onAlternar(abierto),
   *  alPersona (tocar el avatar o el nombre abre su perfil en vez de desplegar) }. */
  const tarjetaMiembro = ({ nombre, foto, iniciales, color = 0, pct = null, etiquetaAnillo, insignias = [], linea, pausa, dias = [], etiquetaDias, semana = null, calendario = null, reacciones = null,
    detalle = [], abierto = false, etiquetaAbrir, onAlternar, alPersona } = {}) => {
    const cuerpo = h("div", { class: "mi-detalle", hidden: !abierto }, detalle);
    const cab = h("button", { type: "button", class: "mi-cab", "aria-expanded": String(!!abierto), "aria-label": etiquetaAbrir, onclick: () => {
      const on = cab.getAttribute("aria-expanded") !== "true";
      cab.setAttribute("aria-expanded", String(on));
      cuerpo.hidden = !on;
      if (onAlternar) onAlternar(on);
    } },
      avatar({ iniciales, color, foto }),
      h("span", { class: "mi-quien" }, h("span", { class: "mi-nombre" }, nombre),
        insignias.length ? h("span", { class: "mi-ins" }, insignias.map((t) => chip(t, "suave"))) : null),
      pct === null ? null : anilloMini({ pct, etiqueta: etiquetaAnillo }), ico("flecha-abajo"));
    abrirPersona(cab, alPersona);
    return h("article", { class: "card miembro" }, cab,
      pausa ? h("p", { class: "mi-linea muted" }, pausa) : [h("p", { class: "mi-linea" }, linea), dias.length && !calendario ? puntosSemana({ dias, etiqueta: etiquetaDias }) : null],
      semana, calendario, reacciones, pausa ? null : cuerpo);
  };

  /** Semana contra el plan de una tarjeta: dos líneas de ranura fija (minutos y «le faltan…» / «semana completa ✓»); vacías si no hay texto. */
  const semanaPlanTarjeta = ({ minutos = "", faltan = "", completa = false } = {}) =>
    h("div", { class: "mi-semplan" }, h("p", { class: "mi-sp-min" }, minutos), h("p", { class: `mi-sp-falta${completa ? " completa" : ""}` }, faltan));

  /** Botón de comentarios de una actividad (💬 y la cuenta si hay). Recibe { n, etiqueta, onclick }. */
  const botonComentarios = ({ n = 0, etiqueta, onclick } = {}) =>
    h("button", { type: "button", class: "reac-com", "aria-label": etiqueta, onclick },
      h("span", { "aria-hidden": "true" }, "💬"), n > 0 ? h("span", {}, String(n)) : null);

  /** Comentarios de una actividad: lista, caja con contador y la línea de quién los ve. Solo texto plano (todo entra con nodos de texto,
   *  nunca como HTML). Recibe { max, ayuda, etiquetaCaja, placeholder, enviarTxt, borrarTxt, vacio, onEnviar(texto) → Promise, onBorrar(item) → Promise }.
   *  Devuelve el nodo; `nodo.pintar({ cargando, error, items:[{id, nombre, cuando, texto, puede_borrar}] })` lo llena. */
  const panelComentarios = ({ max = 280, ayuda, etiquetaCaja, placeholder, enviarTxt, borrarTxt, vacio, cargandoTxt, onEnviar, onBorrar, reportarTxt, onReportar } = {}) => {
    const lista = h("ul", { class: "coments-lista", "aria-live": "polite" });
    const caja = h("textarea", { class: "coments-caja", rows: "2", maxlength: String(max), "aria-label": etiquetaCaja, placeholder });
    const cuenta = h("span", { class: "coments-cuenta" }, `0/${max}`);
    const enviar = h("button", { type: "submit", class: "boton chico coments-enviar", disabled: true }, enviarTxt);
    const error = h("p", { class: "coments-error", role: "alert" });
    const form = h("form", { class: "coments-form" }, caja, h("div", { class: "coments-pie" }, cuenta, enviar), error);
    const largo = () => caja.value.trim().length;
    caja.addEventListener("input", () => { cuenta.textContent = `${caja.value.length}/${max}`; enviar.disabled = !largo(); });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!largo() || enviar.disabled) return;
      enviar.disabled = true; enviar.classList.add("en-espera");
      try { await onEnviar(caja.value.trim()); caja.value = ""; cuenta.textContent = `0/${max}`; } catch (err) { error.textContent = err && err.message ? err.message : ""; enviar.disabled = !largo(); }
      enviar.classList.remove("en-espera");
    });
    const nodo = h("div", { class: "coments" }, lista, form, h("p", { class: "coments-ayuda" }, ayuda));
    nodo.pintar = ({ cargando = false, error: fallo = "", items = [] } = {}) => {
      error.textContent = fallo;
      lista.replaceChildren(...(cargando ? [h("li", { class: "coments-aviso" }, cargandoTxt)]
        : items.length ? items.map((c) => h("li", { class: "coment" },
          h("div", { class: "coment-cab" }, h("span", { class: "coment-nombre" }, c.nombre), h("span", { class: "coment-cuando" }, c.cuando),
            c.puede_borrar ? h("button", { type: "button", class: "coment-borrar", "aria-label": `${borrarTxt}: ${c.nombre}`, onclick: () => onBorrar(c) }, borrarTxt) : null,
            c.puede_reportar && onReportar ? h("button", { type: "button", class: "coment-borrar", "aria-label": `${reportarTxt}: ${c.nombre}`, onclick: () => onReportar(c) }, reportarTxt) : null),
          h("p", { class: "coment-texto" }, c.texto)))
          : [h("li", { class: "coments-aviso" }, vacio)]));
    };
    return nodo;
  };

  /** Fila de una actividad del feed, cerrada por defecto (al abrirla solo se muestra el detalle; la altura de lo cerrado es fija).
   *  Recibe { nombre, foto, iniciales, color, cuando (texto), emoji, tipo, resumen (km · min), esfuerzo (texto), sesion (texto con ✓),
   *  detalle (nodos), reacciones (nodo), comentarios (nodo, va al final del detalle), abierto, etiquetaAbrir, onAlternar(abierto),
   *  alPersona (tocar el avatar o el nombre abre su perfil en vez de desplegar) }. */
  const filaActividad = ({ nombre, foto, iniciales, color = 0, cuando, emoji, tipo, resumen, esfuerzo, sesion, detalle = [], reacciones = null, comentarios = null,
    abierto = false, etiquetaAbrir, onAlternar, alPersona } = {}) => {
    const cuerpo = h("div", { class: "act-detalle", hidden: !abierto }, detalle, comentarios);
    const cab = h("button", { type: "button", class: "act-cab", "aria-expanded": String(!!abierto), "aria-label": etiquetaAbrir, onclick: () => {
      const on = cab.getAttribute("aria-expanded") !== "true";
      cab.setAttribute("aria-expanded", String(on));
      cuerpo.hidden = !on;
      if (onAlternar) onAlternar(on);
    } },
      avatar({ iniciales, color, foto }),
      h("span", { class: "act-quien" },
        h("span", { class: "act-l1" }, h("span", { class: "act-nombre" }, nombre), h("span", { class: "act-cuando" }, cuando)),
        h("span", { class: "act-l2" }, h("span", { "aria-hidden": "true" }, emoji), ` ${tipo}${resumen ? ` · ${resumen}` : ""}`),
        h("span", { class: "act-l3" }, [esfuerzo, sesion].filter(Boolean).join(" · "))),
      ico("flecha-abajo"));
    abrirPersona(cab, alPersona);
    return h("article", { class: "card act-fila" }, cab, reacciones, cuerpo);
  };


  /** Cabecera del perfil de una persona. Recibe { nombre, foto, iniciales, color, nivel (texto o null), grupos (texto) }. Alto fijo: nombre, nivel y grupos
   *  tienen su ranura aunque falten. */
  const cabeceraPersona = ({ nombre, foto, iniciales, color = 0, nivel = null, grupos = "", usuario = null } = {}) =>
    h("div", { class: "pers-cab" }, avatar({ iniciales, color, foto, grande: true }),
      h("div", { class: "pers-quien" }, h("h2", { class: "pers-nombre" }, nombre),
        usuario ? h("p", { class: "pers-usuario" }, `@${usuario}`) : null,
        h("p", { class: "pers-nivel" }, nivel ? chip(nivel, "suave") : null), h("p", { class: "pers-grupos" }, grupos)));

  /** Globito de «sin leer»: un círculo con el número (más de 9: «9+»). Su lugar está siempre reservado: con 0 queda invisible y no mueve nada.
   *  Recibe { n, etiqueta (texto para lectores, p. ej. «3 mensajes sin leer»), grupo (id, para encontrarlo al actualizar) }; `globito.poner(nodo, n, etiqueta)` lo cambia. */
  const globito = ({ n = 0, etiqueta, grupo } = {}) => {
    const nodo = h("span", { class: "globito", "data-grupo": grupo === undefined ? null : String(grupo) });
    globito.poner(nodo, n, etiqueta);
    return nodo;
  };
  globito.poner = (nodo, n, etiqueta) => {
    nodo.dataset.n = String(n > 0 ? n : 0);
    nodo.textContent = n > 9 ? "9+" : n > 0 ? String(n) : "";
    if (n > 0 && etiqueta) { nodo.setAttribute("role", "img"); nodo.setAttribute("aria-label", etiqueta); nodo.removeAttribute("aria-hidden"); }
    else { nodo.removeAttribute("role"); nodo.removeAttribute("aria-label"); nodo.setAttribute("aria-hidden", "true"); }
  };

  /** Separador de día del chat («Hoy», «Ayer», «lun 7 dic»). */
  const chatDia = (texto) => h("div", { class: "cb-dia" }, h("span", {}, texto));

  /** Aviso automático del chat: un renglón gris centrado; con `href` se puede tocar (lleva a la actividad o al viaje). */
  const chatAuto = ({ texto, href } = {}) => (href
    ? h("a", { class: "cb-auto", href }, texto)
    : h("div", { class: "cb-auto" }, texto));

  /** La foto de una burbuja: un botón con el espacio reservado por ancho/alto (aspect-ratio; no salta al cargar), el esqueleto detrás hasta que carga;
   *  al tocarlo abre el visor en grande (si `puede()`). */
  const fotoBurbuja = ({ url, ancho, alto }, alt, puede) => {
    const esq = esqueleto({});
    esq.classList.add("cb-foto-esq");
    const img = h("img", { class: "cb-foto-img", src: url, alt, loading: "lazy", decoding: "async" });
    const quitar = () => { esq.remove(); };
    img.addEventListener("load", quitar); img.addEventListener("error", quitar);
    const b = h("button", { type: "button", class: "cb-foto", "aria-label": alt, onclick: () => { if (puede()) visorFoto({ url, alt }); } }, esq, img);
    if (ancho > 0 && alto > 0) b.style.aspectRatio = `${ancho} / ${alto}`;
    return b;
  };

  /** Visor de foto en grande: capa oscura, imagen completa (contain), botón de cerrar de 44px (también Esc y tocar el fondo). El foco se queda en el botón,
   *  el scroll de la página se bloquea y al cerrar el foco vuelve a donde estaba. Recibe { url, alt, cerrar (aria-label) }. */
  const visorFoto = ({ url, alt = "", cerrar = "" } = {}) => {
    const antes = document.activeElement;
    const overflow = document.body.style.overflow;
    const img = h("img", { class: "vf-img", src: url, alt, decoding: "async" });
    const x = h("button", { type: "button", class: "vf-cerrar", "aria-label": cerrar || T("sitio.chat.cerrar_foto") }, ico("cerrar"));
    const capa = h("div", { class: "vf", role: "dialog", "aria-modal": "true", "aria-label": alt }, img, x);
    const cierra = () => {
      document.removeEventListener("keydown", tecla, true);
      document.body.style.overflow = overflow;
      capa.remove();
      if (antes && antes.focus && antes.isConnected) antes.focus();
    };
    const tecla = (e) => {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); cierra(); }
      else if (e.key === "Tab") { e.preventDefault(); x.focus(); }   // el foco no sale del botón
    };
    x.addEventListener("click", cierra);
    capa.addEventListener("click", (e) => { if (e.target !== img) cierra(); });
    document.addEventListener("keydown", tecla, true);
    document.body.style.overflow = "hidden";
    document.body.appendChild(capa);
    x.focus();
    return capa;
  };

  /** Achica una foto elegida en el teléfono antes de subirla: respeta la orientación, lado largo ≤ 1600 px, JPEG 0.85.
   *  Devuelve { blob, vista } (vista = miniatura data: de ~96 px para la previa). Si el navegador no puede abrirla (p. ej. HEIC) manda la original sin vista. */
  const achicarFoto = async (archivo) => {
    try {
      const bmp = await createImageBitmap(archivo, { imageOrientation: "from-image" });
      const dibuja = (lado) => {
        const k = Math.min(1, lado / Math.max(bmp.width, bmp.height));
        const c = document.createElement("canvas");
        c.width = Math.max(1, Math.round(bmp.width * k)); c.height = Math.max(1, Math.round(bmp.height * k));
        const g = c.getContext("2d");
        g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height);   // los PNG con transparencia quedan sobre blanco
        g.drawImage(bmp, 0, 0, c.width, c.height);
        return c;
      };
      const grande = dibuja(1600);
      const blob = await new Promise((ok) => grande.toBlob(ok, "image/jpeg", 0.85));
      const vista = dibuja(96).toDataURL("image/jpeg", 0.7);
      if (bmp.close) bmp.close();
      if (blob) return { blob, vista };
    } catch (e) { /* sin canvas o formato que el navegador no abre */ }
    return { blob: archivo, vista: "" };
  };

  /** Un mensaje del chat. Recibe { imagen {url, ancho, alto} (foto del mensaje; va sobre el texto), altImagen, yo, borrado, textoBorrado, nombre, foto, iniciales, color, mostrarAutor (nombre y foto; los consecutivos del mismo
   *  autor los omiten pero conservan el lugar y quedan más juntos), autor (clave del autor, se guarda en data-autor; sin ella no se agrupa), texto, menciones [[inicio, fin, esTu]] (tramos de `texto` que se resaltan), hora, reacciones [{emoji, n, mia}], etiquetaChip(r), etiquetaMenu, onChip(emoji), onMenu() }.
   *  Mantener presionado (o clic derecho) y el botón ⋯ llaman a onMenu: el menú lo arma quien llama. */
  /** Parte `texto` en nodos: lo normal como texto y cada tramo [inicio, fin, esTu] de `menciones` (índices de String.slice) en un span `.chat-mencion` (`-tu` si te mencionan a ti). Solo textContent. */
  const textoConMenciones = (texto, menciones) => {
    const tramos = (menciones || []).filter((m) => Array.isArray(m) && m[0] >= 0 && m[1] > m[0] && m[1] <= texto.length).sort((a, b) => a[0] - b[0]);
    const out = [];
    let i = 0;
    for (const [ini, fin, tu] of tramos) {
      if (ini < i) continue;
      if (ini > i) out.push(texto.slice(i, ini));
      const arroba = texto[ini] === "@" ? 1 : 0;   // like WhatsApp: the @ in normal text, only the name colored
      if (arroba) out.push("@");
      out.push(h("span", { class: `chat-mencion${tu ? " chat-mencion-tu" : ""}` }, texto.slice(ini + arroba, fin)));
      i = fin;
    }
    if (i < texto.length) out.push(texto.slice(i));
    return out;
  };

  const burbujaChat = ({ yo = false, borrado = false, textoBorrado = "", nombre = "", foto, iniciales = "?", color = 0, mostrarAutor = true, autor = "", texto = "", hora = "",
    imagen = null, altImagen = "", menciones = null, reacciones = [], etiquetaChip, etiquetaMenu = "", onChip, onMenu } = {}) => {
    const lado = yo ? null : h("span", { class: "cb-lado", "aria-hidden": "true" }, mostrarAutor && !borrado ? avatar({ iniciales, color, foto }) : null);
    if (lado && lado.firstChild) lado.firstChild.classList.add("xs");
    let menuAbierto = false;   // un toque largo abre el menú: al soltar no debe abrirse también la foto
    const verFoto = !borrado && imagen && imagen.url ? fotoBurbuja(imagen, altImagen, () => !menuAbierto) : null;
    const cuerpo = h("div", { class: "cb-burbuja" }, borrado ? h("span", { class: "cb-borrado" }, textoBorrado) : verFoto,
      borrado ? null : (texto || !verFoto ? h("span", { class: "cb-texto" }, ...textoConMenciones(texto, menciones)) : null),
      !borrado && hora ? h("time", { class: "cb-hora" }, hora) : null);
    const conMenu = !borrado && onMenu;
    let reloj = 0, x0 = 0, y0 = 0;
    const soltar = () => { clearTimeout(reloj); reloj = 0; };
    if (conMenu) {
      cuerpo.addEventListener("pointerdown", (e) => { if (e.pointerType === "mouse") { menuAbierto = false; return; } x0 = e.clientX; y0 = e.clientY; soltar(); menuAbierto = false; reloj = setTimeout(() => { reloj = 0; menuAbierto = true; onMenu(); }, 500); });
      cuerpo.addEventListener("pointermove", (e) => { if (reloj && Math.hypot(e.clientX - x0, e.clientY - y0) > 10) soltar(); });
      ["pointerup", "pointercancel", "pointerleave"].forEach((ev) => cuerpo.addEventListener(ev, soltar));
      cuerpo.addEventListener("contextmenu", (e) => { e.preventDefault(); if (menuAbierto) return; soltar(); menuAbierto = true; onMenu(); });   // Android fires contextmenu on the same long press: open one menu, not two
    }
    const mas = h("button", { type: "button", class: "cb-mas", "aria-label": etiquetaMenu, hidden: !conMenu, onclick: () => onMenu && onMenu() }, "⋯");
    const chips = reacciones.length ? h("div", { class: "cb-reacs" }, reacciones.map((r) =>
      chipReaccion({ emoji: r.emoji, n: r.n, mia: r.mia, etiqueta: etiquetaChip ? etiquetaChip(r) : r.emoji, onclick: () => onChip && onChip(r.emoji) }))) : null;
    const nodoCb = h("div", { class: `cb${yo ? " yo" : ""}${borrado ? " borrado" : ""}${mostrarAutor ? "" : " sigue"}` }, lado,
      h("div", { class: "cb-col" }, mostrarAutor && !yo && !borrado ? h("span", { class: "cb-nombre" }, nombre) : null,
        h("div", { class: "cb-fila" }, yo ? mas : null, cuerpo, yo ? null : mas), chips));
    if (!borrado) nodoCb.dataset.autor = yo ? "yo" : String(autor);   // la clave de quien escribió: chatChico agrupa por ella
    return nodoCb;
  };

  /** Caja para escribir en el chat, siempre abajo: un campo que crece hasta 4 líneas, el contador «n/max» (solo cerca del límite; su lugar está
   *  reservado), el aviso de error y el botón. Recibe { max, etiqueta, placeholder, enviarTxt, onEnviar(texto) -> promesa (si falla, el texto se queda) }.
   *  Enter envía con ratón y teclado; Mayús+Enter hace un salto de línea; en pantallas táctiles Enter hace salto. El nodo trae `error(texto)`, `foco()`, `valor()`. */
  const chatCaja = ({ max = 500, etiqueta, placeholder, enviarTxt, onEnviar, foto = null, miembros = null, etiquetaMenciones = "" } = {}) => {
    const campo = h("textarea", { class: "cc-campo", rows: "1", maxlength: String(max), "aria-label": etiqueta, placeholder });
    const cuenta = h("span", { class: "cc-cuenta", "aria-hidden": "true" });
    const enviar = h("button", { type: "submit", class: "cc-enviar", "aria-label": enviarTxt, title: enviarTxt, disabled: true }, ico("enviar"));
    const error = h("p", { class: "cc-error", role: "alert" });
    const cerca = max - 100;   // la cuenta solo se ve cuando ya falta poco
    let adjunto = null, enviando = false;   // adjunto: { blob, vista }
    const ajustar = () => {
      campo.style.height = "auto";
      campo.style.height = `${Math.min(campo.scrollHeight, 4 * 20 + 18)}px`;   // 4 líneas de 20 px más el relleno
      cuenta.textContent = campo.value.length >= cerca ? `${campo.value.length}/${max}` : "";
      enviar.disabled = (!campo.value.trim() && !adjunto) || enviando;
    };
    // foto: { adjuntar, quitar, subiendo (aria-labels/textos), aceptar }
    let previa = null, archivo = null, adjuntar = null;
    const pintarPrevia = () => {
      if (!previa) return;
      previa.hidden = !adjunto;
      previa.replaceChildren(...(adjunto ? [
        adjunto.vista ? h("img", { class: "cc-mini", src: adjunto.vista, alt: "" }) : h("span", { class: "cc-mini cc-mini-ico" }, ico("foto")),
        h("button", { type: "button", class: "cc-quitar", "aria-label": foto.quitar, disabled: enviando, onclick: () => { adjunto = null; pintarPrevia(); ajustar(); } }, ico("cerrar"))] : []));
    };
    if (foto) {
      archivo = h("input", { type: "file", class: "cc-archivo", hidden: "", tabindex: "-1", "aria-hidden": "true", accept: "image/jpeg,image/png,image/webp,image/heic,image/heif" });
      adjuntar = h("button", { type: "button", class: "cc-adjuntar", "aria-label": foto.adjuntar, onclick: () => { if (!enviando) archivo.click(); } }, ico("foto"));
      previa = h("div", { class: "cc-previa", hidden: "" });
      archivo.addEventListener("change", async () => {
        const f = archivo.files && archivo.files[0];
        archivo.value = "";
        if (!f) return;
        error.textContent = "";
        adjunto = await achicarFoto(f);
        pintarPrevia(); ajustar();
      });
    }
    const mandar = async () => {
      const texto = campo.value.trim();
      if ((!texto && !adjunto) || enviando) return;
      enviando = true; enviar.disabled = true; enviar.classList.add("en-espera"); error.textContent = "";
      const aEnviar = fichasMenciones(texto);
      if (adjunto) { enviar.title = enviar.ariaLabel = foto.subiendo; if (adjuntar) adjuntar.disabled = true; pintarPrevia(); }
      try { await onEnviar(aEnviar, adjunto ? adjunto.blob : null); campo.value = ""; recordados.clear(); cierraMenu(); adjunto = null; } catch (err) { error.textContent = err && err.message ? err.message : ""; }
      enviando = false; enviar.classList.remove("en-espera"); enviar.title = enviar.ariaLabel = enviarTxt; if (adjuntar) adjuntar.disabled = false; pintarPrevia(); ajustar(); campo.focus();
    };
    // Menciones: `miembros` ([{id, nombre, foto}] o función que los da) abre el menú al teclear «@» (al inicio o tras un espacio). Se recuerda {nombre -> id}; al enviar, cada «@Nombre» intacto pasa a «@{id}».
    const recordados = new Map();
    let menu = null, abierto = false, coinc = [], activo = 0, desde = -1;
    const sinAcento = (t) => String(t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const lista = () => (typeof miembros === "function" ? miembros() : miembros) || [];
    function cierraMenu() { abierto = false; if (menu) { const m = menu; menu = null; m.cerrar(); } }
    const pintaActivo = () => { if (menu) menu.activar(activo); };
    const elegir = (m) => {
      const fin = campo.selectionStart;
      campo.value = `${campo.value.slice(0, desde)}@${m.nombre} ${campo.value.slice(fin)}`;
      recordados.set(m.nombre, m.id);
      const pos = desde + m.nombre.length + 2;
      cierraMenu();
      campo.focus(); campo.setSelectionRange(pos, pos);
      ajustar();
    };
    const revisaMenu = () => {
      if (!miembros) return;
      const pos = campo.selectionStart, antes = campo.value.slice(0, pos), a = antes.lastIndexOf("@");
      const q = a >= 0 && (a === 0 || /\s/.test(antes[a - 1])) ? antes.slice(a + 1) : null;
      if (q === null || /\n/.test(q)) return cierraMenu();
      const f = sinAcento(q);
      const c = lista().filter((m) => sinAcento(m.nombre).startsWith(f) || sinAcento(m.nombre).split(/\s+/).some((w) => w.startsWith(f)));
      if (!c.length) return cierraMenu();
      const igual = menu && c.length === coinc.length && c.every((m, i) => m === coinc[i]);
      desde = a; coinc = c;
      if (igual) return;
      activo = 0;
      if (menu) { const m = menu; menu = null; m.cerrar(); }
      menu = menuChico(form, c.slice(0, 6).map((m) => ({ texto: m.nombre, foto: m.foto, alElegir: () => elegir(m) })), { etiqueta: etiquetaMenciones, sinFoco: true, alCerrar: () => { abierto = false; menu = null; } });
      abierto = !!menu;
      pintaActivo();
    };
    const fichasMenciones = (texto) => [...recordados.entries()].sort((x, y) => y[0].length - x[0].length).reduce((t, [nombre, id]) => {
      const re = new RegExp(`(^|\\s)@${nombre.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![^\\s.,;:!?\\u00bf\\u00a1)])`, "g");
      return t.replace(re, (_, esp) => `${esp}@{${id}}`);
    }, texto);
    campo.addEventListener("keydown", (e) => {
      if (!abierto || !menu) return;
      const n = Math.min(coinc.length, 6);
      if (e.key === "ArrowDown") { e.preventDefault(); activo = (activo + 1) % n; pintaActivo(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); activo = (activo + n - 1) % n; pintaActivo(); }
      else if ((e.key === "Enter" || e.key === "Tab") && !e.isComposing) { e.preventDefault(); e.stopImmediatePropagation(); elegir(coinc[activo]); }
      else if (e.key === "Escape") { e.preventDefault(); cierraMenu(); }
    }, true);
    campo.addEventListener("input", revisaMenu);
    campo.addEventListener("click", revisaMenu);
    campo.addEventListener("blur", () => setTimeout(() => { if (!form.contains(document.activeElement)) cierraMenu(); }, 150));
    const toque = !!(window.matchMedia && matchMedia("(pointer: coarse)").matches);
    campo.addEventListener("input", () => { error.textContent = ""; ajustar(); });
    campo.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !toque) { e.preventDefault(); mandar(); } });
    const form = h("form", { class: "cc", onsubmit: (e) => { e.preventDefault(); mandar(); } },
      previa, h("div", { class: "cc-fila" }, h("div", { class: "cc-pastilla" }, campo, adjuntar), enviar, archivo), h("div", { class: "cc-pie" }, error, cuenta));
    form.error = (t) => { error.textContent = t || ""; };
    form.foco = () => campo.focus();
    form.valor = () => campo.value;
    return form;
  };

  /** Chat chiquito de las tarjetas de Viajes: mide lo mismo siempre. Cerrado, una caja de altura fija con los últimos cinco mensajes pegados abajo (los renglones miden lo que su contenido: los avisos automáticos menos que los de persona); abierto, una altura fija mayor
   *  con su propio scroll vertical, los últimos veinte mensajes y pegado al final. Solo expandir/colapsar cambia la altura, nunca elegir ni escribir.
   *  Es una caja con fondo y aro de acento. Su encabezado (44px) trae `titulo`, el globito redondo con el número de nuevos, el botón de ícono «Abrir chat»
   *  (`abrir` es su aria-label) y la flecha que expande/colapsa (aria-expanded, gira al abrir; `verMas`/`verMenos` son su aria-label); abajo, la caja para escribir.
   *  Los mensajes son burbujas: de otros a la izquierda con su carita y nombre; los tuyos a la derecha con el acento.
   *  Agrupa como WhatsApp: en una racha de burbujas con el mismo `data-autor` (el `autor` de burbujaChat; los tuyos son «yo») solo la primera visible lleva nombre y foto; las demás son renglones `.chc-sigue`
   *  (solo la burbuja, más cortos). Un aviso automático, un borrado u otra persona cortan la racha.
   *  Recibe { mensajes (nodos ya armados con burbujaChat/chatAuto; null = aún sin datos), vacio (texto tenue con 0 mensajes), titulo, abrir (texto del botón),
   *  etiqueta, alAbrir() (el botón «Abrir chat»: el chat completo), caja (las opciones de chatCaja), verMas / verMenos (textos del botón), etiquetaLista,
   *  expandido (arranca abierto), alExpandir(abierto) (se llama al cambiar; quien lo usa trae los 20 mensajes) }. Only the arrow button expands or collapses; the messages react like in the full chat.
   *  El nodo trae `poner(mensajes, nuevos)` (guarda hasta 20; cerrado muestra los últimos cinco (lo que no cabe se corta arriba con desvanecido); abierto, todos y baja al final; `undefined` = no tocar los mensajes;
   *  `nuevos` = texto de «N nuevos», "" lo quita, `undefined` no lo toca), `expandir(abierto)`, `expandido`, `ocupado(si)` (aria-busy), `caja`. */
  const chatChico = ({ mensajes = null, vacio = "", titulo = "", abrir = "", etiqueta = "", alAbrir, caja = {}, verMas = "", verMenos = "", expandido = false, alExpandir } = {}) => {
    let abierto = false, todos = null;
    const lista = h("div", { class: "chc-lista", role: "region", "aria-label": etiqueta });   // the messages work as in the full chat; only the arrow expands
    const cajaNodo = chatCaja(caja);
    const nuevos = h("span", { class: "chc-nuevos", hidden: true });
    const btnAbrir = h("button", { type: "button", class: "chc-btn chc-abrir", "aria-label": abrir, onclick: () => alAbrir && alAbrir() }, ico("expandir"));
    const btnVer = h("button", { type: "button", class: "chc-btn chc-ver", "aria-label": verMas, "aria-expanded": "false", onclick: () => nodo.expandir(!abierto) }, ico("flecha-abajo"));
    const cab = h("div", { class: "chc-cab" }, h("span", { class: "chc-titulo" }, titulo), nuevos, btnAbrir, btnVer);
    const nodo = h("div", { class: "chat-chico" }, cab, lista, cajaNodo);
    nodo.caja = cajaNodo;
    lista.addEventListener("transitionend", () => { if (abierto) lista.scrollTop = lista.scrollHeight; });   // al terminar de abrir, sigue pegada al final
    const pinta = () => {
      const msgs = todos;
      if (msgs == null) { lista.replaceChildren(...[0, 1, 2].map((i) => h("div", { class: "chc-fila chc-esq" }, esqueleto({ forma: "circulo", ancho: "2em", alto: "2em" }), esqueleto({ forma: "linea", ancho: `${[62, 44, 54][i]}%` })))); return; }
      const eraEsq = !!lista.querySelector(".esq");
      const ver = abierto ? msgs.slice(-20) : msgs.slice(-5);
      lista.replaceChildren(...(ver.length ? ver.map((n, i) => {
        const clave = n.dataset && n.dataset.autor, ant = i ? ver[i - 1].dataset && ver[i - 1].dataset.autor : "";   // se agrupa sobre lo que se ve: el primero visible siempre trae nombre y foto
        const tipo = n.classList && n.classList.contains("cb-auto") ? " chc-aviso" : (clave && clave === ant ? " chc-sigue" : "");
        return h("div", { class: `chc-fila${tipo}${n.querySelector && n.querySelector(".cb-foto") ? " chc-foto" : ""}` }, n);
      }) : [h("p", { class: "chc-vacio" }, vacio)]));
      if (eraEsq) [...lista.children].forEach((n) => n.classList.add("esq-entra"));
      if (abierto) lista.scrollTop = lista.scrollHeight;
    };
    nodo.poner = (msgs, textoNuevos) => {
      if (textoNuevos != null) {   // `textoNuevos` = «N nuevos»: el globito lleva solo el número y el texto completo va en aria-label
        const n = (String(textoNuevos).match(/\d+/) || [""])[0];
        nuevos.textContent = n;
        nuevos.hidden = !n;
        if (n) { nuevos.setAttribute("role", "img"); nuevos.setAttribute("aria-label", textoNuevos); } else { nuevos.removeAttribute("role"); nuevos.removeAttribute("aria-label"); }
      }
      if (msgs !== undefined) { todos = msgs; pinta(); }
    };
    nodo.expandir = (si, sinAviso) => {
      si = !!si;
      if (si === abierto) return;
      abierto = si;
      nodo.expandido = si;
      nodo.classList.toggle("chc-abierto", si);
      btnVer.setAttribute("aria-expanded", String(si));
      btnVer.setAttribute("aria-label", si ? verMenos : verMas);
      pinta();
      if (alExpandir && !sinAviso) alExpandir(si);
    };
    nodo.ocupado = (si) => { if (si) lista.setAttribute("aria-busy", "true"); else lista.removeAttribute("aria-busy"); };
    nodo.expandido = false;
    nodo.poner(mensajes);
    if (expandido) nodo.expandir(true, true);
    return nodo;
  };

  /** Menú chico flotante, como el de iPhone al mantener o tocar algo: sale pegado a `ancla` (un nodo HTML o SVG), encima de todo y sin empujar nada
   *  (position: fixed, siempre dentro de la pantalla; abajo del ancla o, si no cabe, arriba). `opciones`: [{texto, alElegir()}]. El foco va a la primera
   *  opción; flechas/Inicio/Fin se mueven, Escape cierra y devuelve el foco al ancla; tocar fuera, hacer scroll, cambiar de pantalla o Tab lo cierran.
   *  Tocar otra vez el ancla con el menú abierto lo cierra (devuelve null). Devuelve {cerrar}. `etiqueta`: nombre del menú para lectores de pantalla. */
  let menuChicoAbierto = null;
  const menuChico = (ancla, opciones = [], { etiqueta = "", alCerrar, sinFoco = false } = {}) => {
    if (menuChicoAbierto) { const mismo = menuChicoAbierto.ancla === ancla; menuChicoAbierto.cerrar(false); if (mismo) return null; }
    const botones = opciones.map((o) => h("button", { type: "button", role: "menuitem", class: "mchico-op", tabindex: sinFoco ? "-1" : null, onclick: (ev) => { cerrar(ev.detail === 0); if (o.alElegir) o.alElegir(); } },
      sinFoco && o.foto !== undefined ? avatar({ iniciales: (o.texto || "?").slice(0, 1).toUpperCase(), color: 0, foto: o.foto }) : null, o.texto));
    if (sinFoco) botones.forEach((b) => { if (b.firstChild && b.firstChild.classList && b.firstChild.classList.contains("avatar")) b.firstChild.classList.add("xs"); });
    const caja = h("div", { class: "mchico", role: "menu", "aria-label": etiqueta || null }, botones);
    const fuera = (ev) => { if (!caja.contains(ev.target) && !ancla.contains(ev.target)) cerrar(false); };
    const sola = (ev) => { if (sinFoco && ev && ev.target && ev.target.nodeType === 1 && ancla.contains(ev.target)) return; cerrar(false); };   // sin foco: el scroll de la propia caja al escribir no lo cierra
    const teclas = (ev) => {
      const i = botones.indexOf(document.activeElement);
      if (ev.key === "Escape") { ev.preventDefault(); cerrar(true); }
      else if (ev.key === "Tab") cerrar(false);
      else if (ev.key === "ArrowDown") { ev.preventDefault(); botones[(i + 1) % botones.length].focus(); }
      else if (ev.key === "ArrowUp") { ev.preventDefault(); botones[(i <= 0 ? botones.length : i) - 1].focus(); }
      else if (ev.key === "Home") { ev.preventDefault(); botones[0].focus(); }
      else if (ev.key === "End") { ev.preventDefault(); botones[botones.length - 1].focus(); }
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
    const a = ancla.getBoundingClientRect(), c = caja.getBoundingClientRect(), vw = document.documentElement.clientWidth, vh = window.innerHeight, m = 8;
    const abajo = a.bottom + 4 + c.height <= vh - m || a.top - 4 - c.height < m;
    caja.style.top = Math.max(m, Math.min(abajo ? a.bottom + 4 : a.top - 4 - c.height, vh - c.height - m)) + "px";
    caja.style.left = Math.max(m, Math.min(a.left + a.width / 2 - c.width / 2, vw - c.width - m)) + "px";
    document.addEventListener("pointerdown", fuera, true);
    if (!sinFoco) document.addEventListener("keydown", teclas, true);
    window.addEventListener("scroll", sola, true);
    window.addEventListener("resize", sola);
    window.addEventListener("hashchange", sola);
    if (sinFoco) caja.addEventListener("mousedown", (ev) => ev.preventDefault());   // tocar una opción no le quita el foco a la caja de texto
    else if (botones[0]) botones[0].focus({ preventScroll: true });
    menuChicoAbierto = { ancla, caja, cerrar };
    return { cerrar: () => cerrar(true), activar: (i) => botones.forEach((b, j) => { b.classList.toggle("activo", i === j); b.setAttribute("aria-selected", String(i === j)); }) };
  };

  // Globito de una ciudad (Hoy y mapa de Tu viaje): uno a la vez, encima del contenedor (nunca cambia su altura) y sin irse solo: se cierra al tocarlo,
  // al tocar fuera o con Escape. Estilos `.vr-globo` + `.vr-globo-lugar` (componentes.css).
  let globoAbierto = null;
  /** Deja `g` (ya dentro de su contenedor) como el único globito abierto; devuelve `cierra()`; `alCerrar` (opcional) se llama al cerrarse. */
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
    g.addEventListener("click", (e) => { if (!e.target.closest || !e.target.closest("a")) { e.preventDefault(); e.stopPropagation(); cierra(); } });
    setTimeout(() => { if (hecho) return; document.addEventListener("click", fuera, true); document.addEventListener("keydown", tecla, true); }, 0);
    globoAbierto = cierra;
    return cierra;
  };
  /** El globito de una ciudad: su nombre, su dato y su nota ({nombre, dato?, nota?}, ya escritos por Python), junto a `ancla` (el punto de la ciudad)
   *  y dentro de `host` (position: relative). Sin dato ni nota no sale nada. */
  const globoLugar = (host, ancla, { nombre, dato, nota }) => {
    if (!host || !ancla || (!dato && !nota)) return null;
    host.querySelectorAll(".vr-globo-lugar").forEach((x) => x.remove());
    const hr = host.getBoundingClientRect(), ar = ancla.getBoundingClientRect(), W = hr.width, H = hr.height;
    const cx = ar.left - hr.left + ar.width / 2, ancho = Math.min(210, Math.max(W - 8, 80)), arriba = ar.top - hr.top > H / 2;
    const g = document.createElement("div");
    g.className = "vr-globo vr-globo-lugar";
    g.setAttribute("role", "dialog");
    g.setAttribute("aria-label", nombre || "");
    g.style.width = ancho + "px";
    g.style.left = Math.min(Math.max(4, cx - ancho / 2), Math.max(4, W - ancho - 4)) + "px";
    if (arriba) { g.style.top = "auto"; g.style.bottom = Math.max(2, H - (ar.top - hr.top) + 8) + "px"; g.style.maxHeight = Math.max(40, ar.top - hr.top - 12) + "px"; }
    else { g.style.top = Math.max(2, ar.bottom - hr.top + 8) + "px"; g.style.maxHeight = Math.max(40, H - (ar.bottom - hr.top) - 12) + "px"; }
    const b = document.createElement("b");
    b.textContent = nombre || "";
    g.append(b);
    if (dato) g.append(document.createElement("br"), dato);
    if (nota) { const i = document.createElement("i"); i.className = "vr-globo-nota"; i.textContent = nota; g.append(document.createElement("br"), i); }
    host.appendChild(g);
    globoUno(g);
    return g;
  };

  /** Selector min / km de las gráficas y del bloque del plan: un segmento de dos botones que no cambia de tamaño al elegir.
   *  Recibe { etiqueta, activo ("min" o "km"), textos { min, km }, onCambio(id) }. */
  const selectorUnidad = ({ etiqueta, activo = "min", textos = { min: "min", km: "km" }, onCambio } = {}) =>
    segmento({ etiqueta, modo: "grupo", clase: "unidad", activo, opciones: [{ id: "min", texto: textos.min }, { id: "km", texto: textos.km }], onCambio });

  /** El ↻ «repetir la carrera de los monitos» (la tarjeta de Tu viaje, la de un grupo y el mapa grande: el mismo botón). `kmAntes` y `km` = lo que
   *  trae Python; sin km nuevos que repetir, o con «reducir movimiento», devuelve null (no hay botón). Tocarlo nunca abre la liga que lo envuelve.
   *  `alTocar(kmAntes)` corre la carrera; el tamaño y el lugar los pone el CSS de quien lo recibe (`.vr-rep`). */
  const repetirViaje = (kmAntes, km, alTocar) => {
    const quieto = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (typeof kmAntes !== "number" || typeof km !== "number" || !(kmAntes >= 0 && kmAntes < km) || quieto || typeof requestAnimationFrame !== "function") return null;
    const b = document.createElement("span");
    b.className = "vr-rep";
    b.setAttribute("role", "button");
    b.setAttribute("tabindex", "0");
    b.setAttribute("aria-label", T("sitio.viaje.repetir"));
    if (typeof icono === "function") b.appendChild(icono("repetir", 18));
    const va = (e) => { e.preventDefault(); e.stopPropagation(); alTocar(kmAntes); };
    b.addEventListener("click", va);
    b.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") va(e); });
    return b;
  };

  return {
    repetirViaje, animar, barrasPasos, listaPasos, primerosPasos, cuentaRegresiva, ico, logo, marca, avatar, tarjeta, pie, cargando, errorCarga, estadoVacio, aviso, dialogoVersion, avisoCoach, confirmacion, bannerCambio, filaHistorial,
    selectorGrupos, boton, flotante, botonIco, dialogo, filaMuestra, burbuja, campo, opciones, chip, copiar, formulario, filaCampos, insignia, punto, estado,
    encabezado, menu, pasos, segmento, desplegable, botonDespliega, senales, tabla, ranking, hojaInBody, filaSesion, barraTroteCaminata,
    leyenda, graficaLinea, graficaBarras, tabs, selectorSemana, anilloPlan, diaCal, calendario, curvaFc, tile, tiles, barraZonas, ibGrupo, ibPuntuacion,
    anilloMini, barraFina, puntosSemana, miniSemana, semanaPlanTarjeta, chipReaccion, botonReaccion, selectorReaccion, tarjetaMiembro, filaActividad, botonComentarios, panelComentarios, cabeceraPersona, selectorUnidad,
    esqueleto, sustituye, carasGrupo, globito, chatDia, chatAuto, burbujaChat, visorFoto, achicarFoto, chatCaja, chatChico, menuChico, globoUno, globoLugar,
    /** Silueta de sesión (envoltorio de siluetaSesion): [[min, zona, opcional?]], rachas con lpm, y { alto, conTip, con_calentamiento… }. */
    silueta: (tramos, { alto = 44, conTip = true, rachas = null, ...rampas } = {}) => siluetaSesion(tramos, alto, conTip, rachas, rampas),
  };
})();
