// `DS`, group pieces: progress marks, reactions, member card, comments, feed row, profile header and unread badge.
// Loads after componentes.js (needs `DS`).
(() => {
  const { ico, avatar, chip } = DS;

  // ---------- Grupo ----------

  /** Anillo chico de avance (hechas/total). Recibe { pct (0–100), etiqueta (aria-label) }. */
  const anilloMini = ({ pct = 0, etiqueta } = {}) => {
    const circumference = 2 * Math.PI * 40;
    const progress = Math.min(Math.max(pct, 0), 100);
    return sv("svg", { class: "anillo-mini", viewBox: "0 0 100 100", role: "img", "aria-label": etiqueta || `${Math.round(progress)} %` },
      sv("circle", { class: "f", cx: 50, cy: 50, r: 40 }),
      sv("circle", {
        class: "l", cx: 50, cy: 50, r: 40, "stroke-dasharray": circumference.toFixed(2),
        "stroke-dashoffset": (circumference * (1 - progress / 100)).toFixed(2),
      }),
      sv("text", { x: 50, y: 58 }, `${Math.round(progress)}`));
  };

  /** Barra fina de avance. Recibe { pct (0–100), etiqueta }. */
  const barraFina = ({ pct = 0, etiqueta } = {}) =>
    h("div", { class: "barra-fina", role: "img", "aria-label": etiqueta || `${Math.round(pct)} %` },
      h("div", { style: `width:${Math.min(Math.max(pct, 0), 100)}%` }));

  /** Puntos de la semana. Recibe { dias: ["hecha"|"libre"|"futuro"], etiqueta, iniciales: [7 letters, Monday first], hoy: index of today }.
   *  With `iniciales` each dot carries its weekday letter below (a fixed line, so the height never changes) and today is marked. */
  const puntosSemana = ({ dias = [], etiqueta, iniciales = [], hoy = -1 } = {}) =>
    h("div", { class: "puntos-sem", role: "img", "aria-label": etiqueta }, dias.map((d, i) => {
      const punto = h("span", { class: `pt ${d}${i === hoy ? " pt-hoy" : ""}` });
      if (!iniciales.length) return punto;
      const letra = h("span", { class: "pt-letra", "aria-hidden": "true" }, iniciales[i] || "");
      return h("span", { class: `pt-col${i === hoy ? " pt-col-hoy" : ""}` }, punto, letra);
    }));

  /** Mini calendario de la semana (lun-dom) de una tarjeta: 7 celdas de tamaño fijo con la letra del día y, si se hizo algo, el emoji
   *  de su categoría (o un punto lleno si no se conoce) ; la de hoy lleva marco. Sin `celdas` (en pausa o sin datos) reserva el mismo
   *  espacio, invisible. Recibe { celdas:[{ hecha, hoy, emoji, etiqueta }], letras:[7 textos], etiqueta }. */
  const miniSemana = ({ celdas = [], letras = [], etiqueta } = {}) => {
    const attrs = Object.assign({ class: `mini-semana${celdas.length ? "" : " vacia"}` },
      celdas.length ? { role: "img", "aria-label": etiqueta } : { "aria-hidden": "true" });
    return h("div", attrs, letras.map((letter, i) => {
      const celda = celdas[i] || {};
      const clase = `ms-c${celda.hecha ? " hecha" : ""}${celda.hoy ? " hoy" : ""}`;
      return h("span", { class: "ms-col" }, h("span", { class: "ms-d" }, letter),
        h("span", { class: clase, title: celda.etiqueta || null }, celda.hecha && celda.emoji ? celda.emoji : null));
    }));
  };

  /** Reacción recibida. Recibe { emoji, n, mia, etiqueta, nueva, onclick }; la cuenta solo se ve con n > 1. */
  const chipReaccion = ({ emoji, n = 1, mia = false, etiqueta, nueva = false, onclick } = {}) =>
    h("button", {
      type: "button", class: `reac${mia ? " mia" : ""}${nueva ? " nueva" : ""}`, "aria-label": etiqueta,
      "aria-pressed": String(!!mia), onclick,
    }, h("span", { class: "em", "aria-hidden": "true" }, emoji), n > 1 ? h("span", {}, String(n)) : null);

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
      if (ev.target.closest(".avatar, .mi-nombre, .act-nombre")) {
        ev.stopPropagation();
        alPersona();
      }
    }, true);
  };

  /** Header button that expands and collapses `cuerpo`; `onAlternar(open)` is optional. */
  const toggleHeader = ({ clase, abierto, etiquetaAbrir, cuerpo, onAlternar }, ...children) => {
    const onClick = () => {
      const on = cab.getAttribute("aria-expanded") !== "true";
      cab.setAttribute("aria-expanded", String(on));
      cuerpo.hidden = !on;
      if (onAlternar) onAlternar(on);
    };
    const cab = h("button", {
      type: "button", class: clase, "aria-expanded": String(!!abierto), "aria-label": etiquetaAbrir, onclick: onClick,
    }, ...children);
    return cab;
  };

  /** Tarjeta de una persona del grupo, cerrada por defecto. Recibe { nombre, foto, iniciales, color, pct, etiquetaAnillo,
   *  insignias:[texto], linea (texto), pausa (texto), dias, etiquetaDias, semana (nodo de miniSemana-plan: DS.semanaPlanTarjeta),
   *  calendario (nodo de DS.miniSemana), reacciones (nodos), detalle (nodos), abierto, etiquetaAbrir, onAlternar(abierto),
   *  alPersona (tocar el avatar o el nombre abre su perfil en vez de desplegar) }. */
  const tarjetaMiembro = ({
    nombre, foto, iniciales, color = 0, pct = null, etiquetaAnillo, insignias = [], linea, pausa, dias = [], etiquetaDias,
    inicialesDias = [], hoyDia = -1,
    semana = null, calendario = null, reacciones = null, detalle = [], abierto = false, etiquetaAbrir, onAlternar, alPersona,
  } = {}) => {
    const cuerpo = h("div", { class: "mi-detalle", hidden: !abierto }, detalle);
    const cab = toggleHeader({ clase: "mi-cab", abierto, etiquetaAbrir, cuerpo, onAlternar },
      avatar({ iniciales, color, foto }),
      h("span", { class: "mi-quien" }, h("span", { class: "mi-nombre" }, nombre),
        insignias.length ? h("span", { class: "mi-ins" }, insignias.map((t) => chip(t, "suave"))) : null),
      pct === null ? null : anilloMini({ pct, etiqueta: etiquetaAnillo }), ico("flecha-abajo"));
    abrirPersona(cab, alPersona);
    const summary = pausa
      ? h("p", { class: "mi-linea muted" }, pausa)
      : [h("p", { class: "mi-linea" }, linea),
        dias.length && !calendario ? puntosSemana({ dias, etiqueta: etiquetaDias, iniciales: inicialesDias, hoy: hoyDia }) : null];
    return h("article", { class: "card miembro" }, cab, summary, semana, calendario, reacciones, pausa ? null : cuerpo);
  };

  /** Semana contra el plan de una tarjeta: dos líneas de ranura fija (minutos y «le faltan…» / «semana completa ✓»); vacías si no hay
   *  texto. */
  const semanaPlanTarjeta = ({ minutos = "", faltan = "", completa = false } = {}) =>
    h("div", { class: "mi-semplan" }, h("p", { class: "mi-sp-min" }, minutos),
      h("p", { class: `mi-sp-falta${completa ? " completa" : ""}` }, faltan));

  /** Botón de comentarios de una actividad (💬 y la cuenta si hay). Recibe { n, etiqueta, onclick }. */
  const botonComentarios = ({ n = 0, etiqueta, onclick } = {}) =>
    h("button", { type: "button", class: "reac-com", "aria-label": etiqueta, onclick },
      h("span", { "aria-hidden": "true" }, "💬"), n > 0 ? h("span", {}, String(n)) : null);

  /** Comentarios de una actividad: lista, caja con contador y la línea de quién los ve. Solo texto plano (todo entra con nodos de texto,
   *  nunca como HTML). Recibe { max, ayuda, etiquetaCaja, placeholder, enviarTxt, borrarTxt, vacio, onEnviar(texto) → Promise,
   *  onBorrar(item) → Promise }. Devuelve el nodo; `nodo.pintar({ cargando, error, items:[{id, nombre, cuando, texto, puede_borrar}] })`
   *  lo llena. */
  const panelComentarios = ({
    max = 280, ayuda, etiquetaCaja, placeholder, enviarTxt, borrarTxt, vacio, cargandoTxt, onEnviar, onBorrar, reportarTxt, onReportar,
  } = {}) => {
    const lista = h("ul", { class: "coments-lista", "aria-live": "polite" });
    const caja = h("textarea", { class: "coments-caja", rows: "2", maxlength: String(max), "aria-label": etiquetaCaja, placeholder });
    const cuenta = h("span", { class: "coments-cuenta" }, `0/${max}`);
    const enviar = h("button", { type: "submit", class: "boton chico coments-enviar", disabled: true }, enviarTxt);
    const error = h("p", { class: "coments-error", role: "alert" });
    const form = h("form", { class: "coments-form" }, caja, h("div", { class: "coments-pie" }, cuenta, enviar), error);
    const largo = () => caja.value.trim().length;
    caja.addEventListener("input", () => {
      cuenta.textContent = `${caja.value.length}/${max}`;
      enviar.disabled = !largo();
    });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!largo() || enviar.disabled) return;
      enviar.disabled = true;
      enviar.classList.add("en-espera");
      try {
        await onEnviar(caja.value.trim());
        caja.value = "";
        cuenta.textContent = `0/${max}`;
      } catch (err) {
        error.textContent = err && err.message ? err.message : "";
        enviar.disabled = !largo();
      }
      enviar.classList.remove("en-espera");
    });
    const nodo = h("div", { class: "coments" }, lista, form, h("p", { class: "coments-ayuda" }, ayuda));
    const actionButton = (text, comment, onClick) => h("button", {
      type: "button", class: "coment-borrar", "aria-label": `${text}: ${comment.nombre}`, onclick: () => onClick(comment),
    }, text);
    const commentRow = (c) => h("li", { class: "coment" },
      h("div", { class: "coment-cab" }, h("span", { class: "coment-nombre" }, c.nombre),
        h("span", { class: "coment-cuando" }, c.cuando),
        c.puede_borrar ? actionButton(borrarTxt, c, onBorrar) : null,
        c.puede_reportar && onReportar ? actionButton(reportarTxt, c, onReportar) : null),
      h("p", { class: "coment-texto" }, c.texto));
    nodo.pintar = ({ cargando = false, error: fallo = "", items = [] } = {}) => {
      error.textContent = fallo;
      let rows = null;
      if (cargando) rows = [h("li", { class: "coments-aviso" }, cargandoTxt)];
      else if (items.length) rows = items.map(commentRow);
      else rows = [h("li", { class: "coments-aviso" }, vacio)];
      lista.replaceChildren(...rows);
    };
    return nodo;
  };

  /** Fila de una actividad del feed, cerrada por defecto (al abrirla solo se muestra el detalle; la altura de lo cerrado es fija).
   *  Recibe { nombre, foto, iniciales, color, cuando (texto), emoji, tipo, resumen (km · min), esfuerzo (texto), sesion (texto con ✓),
   *  detalle (nodos), reacciones (nodo), comentarios (nodo, va al final del detalle), abierto, etiquetaAbrir, onAlternar(abierto),
   *  alPersona (tocar el avatar o el nombre abre su perfil en vez de desplegar) }. */
  const filaActividad = ({
    nombre, foto, iniciales, color = 0, cuando, emoji, tipo, resumen, esfuerzo, sesion, detalle = [], reacciones = null,
    comentarios = null, abierto = false, etiquetaAbrir, onAlternar, alPersona,
  } = {}) => {
    const cuerpo = h("div", { class: "act-detalle", hidden: !abierto }, detalle, comentarios);
    const cab = toggleHeader({ clase: "act-cab", abierto, etiquetaAbrir, cuerpo, onAlternar },
      avatar({ iniciales, color, foto }),
      h("span", { class: "act-quien" },
        h("span", { class: "act-l1" }, h("span", { class: "act-nombre" }, nombre), h("span", { class: "act-cuando" }, cuando)),
        h("span", { class: "act-l2" }, h("span", { "aria-hidden": "true" }, emoji), ` ${tipo}${resumen ? ` · ${resumen}` : ""}`),
        h("span", { class: "act-l3" }, [esfuerzo, sesion].filter(Boolean).join(" · "))),
      ico("flecha-abajo"));
    abrirPersona(cab, alPersona);
    return h("article", { class: "card act-fila" }, cab, reacciones, cuerpo);
  };

  /** Cabecera del perfil de una persona. Recibe { nombre, foto, iniciales, color, nivel (texto o null), grupos (texto) }. Alto fijo:
   *  nombre, nivel y grupos tienen su ranura aunque falten. */
  const cabeceraPersona = ({ nombre, foto, iniciales, color = 0, nivel = null, grupos = "", usuario = null } = {}) =>
    h("div", { class: "pers-cab" }, avatar({ iniciales, color, foto, grande: true }),
      h("div", { class: "pers-quien" }, h("h2", { class: "pers-nombre" }, nombre),
        usuario ? h("p", { class: "pers-usuario" }, `@${usuario}`) : null,
        h("p", { class: "pers-nivel" }, nivel ? chip(nivel, "suave") : null), h("p", { class: "pers-grupos" }, grupos)));

  /** Globito de «sin leer»: un círculo con el número (más de 9: «9+»). Su lugar está siempre reservado: con 0 queda invisible y no
   *  mueve nada. Recibe { n, etiqueta (texto para lectores, p. ej. «3 mensajes sin leer»), grupo (id, para encontrarlo al
   *  actualizar) }; `globito.poner(nodo, n, etiqueta)` lo cambia. */
  const globito = ({ n = 0, etiqueta, grupo } = {}) => {
    const nodo = h("span", { class: "globito", "data-grupo": grupo === undefined ? null : String(grupo) });
    globito.poner(nodo, n, etiqueta);
    return nodo;
  };
  globito.poner = (nodo, n, etiqueta) => {
    nodo.dataset.n = String(n > 0 ? n : 0);
    nodo.textContent = n > 9 ? "9+" : n > 0 ? String(n) : "";
    if (n > 0 && etiqueta) {
      nodo.setAttribute("role", "img");
      nodo.setAttribute("aria-label", etiqueta);
      nodo.removeAttribute("aria-hidden");
    } else {
      nodo.removeAttribute("role");
      nodo.removeAttribute("aria-label");
      nodo.setAttribute("aria-hidden", "true");
    }
  };

  Object.assign(DS, {
    anilloMini, barraFina, puntosSemana, miniSemana, semanaPlanTarjeta, chipReaccion, botonReaccion, selectorReaccion,
    tarjetaMiembro, filaActividad, botonComentarios, panelComentarios, cabeceraPersona, globito,
  });
})();
