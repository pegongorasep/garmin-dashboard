// `DS`, chat: day and automatic lines, photo and viewer, message bubble, writing box and the small chat of the trip cards.
// Loads after componentes.js, componentes_nav.js and componentes_grupo.js (needs `DS`).
(() => {
  const { ico, avatar, esqueleto, menuChico, chipReaccion } = DS;

  /** Separador de día del chat («Hoy», «Ayer», «lun 7 dic»). */
  const chatDia = (texto) => h("div", { class: "cb-dia" }, h("span", {}, texto));

  /** Aviso automático del chat: un renglón gris centrado; con `href` se puede tocar (lleva a la actividad o al viaje). */
  const chatAuto = ({ texto, href, detalle } = {}) => {
    // several walks or runs of one day joined in one line (Python): tap to see each one
    if (Array.isArray(detalle) && detalle.length) {
      return h("details", { class: "cb-auto cb-juntos" }, h("summary", {}, texto),
        h("ul", {}, detalle.map((linea) => h("li", {}, linea))));
    }
    return href ? h("a", { class: "cb-auto", href }, texto) : h("div", { class: "cb-auto" }, texto);
  };

  /** La foto de una burbuja: un botón con el espacio reservado por ancho/alto (aspect-ratio; no salta al cargar), el esqueleto detrás
   *  hasta que carga; al tocarlo abre el visor en grande (si `puede()`). */
  const fotoBurbuja = ({ url, ancho, alto }, alt, puede) => {
    const esq = esqueleto({});
    esq.classList.add("cb-foto-esq");
    const img = h("img", { class: "cb-foto-img", src: url, alt, loading: "lazy", decoding: "async" });
    const quitar = () => { esq.remove(); };
    img.addEventListener("load", quitar);
    img.addEventListener("error", quitar);
    const onClick = () => { if (puede()) visorFoto({ url, alt }); };
    const button = h("button", { type: "button", class: "cb-foto", "aria-label": alt, onclick: onClick }, esq, img);
    if (ancho > 0 && alto > 0) button.style.aspectRatio = `${ancho} / ${alto}`;
    return button;
  };

  /** Visor de foto en grande: capa oscura, imagen completa (contain), botón de cerrar de 44px (también Esc y tocar el fondo). El foco se
   *  queda en el botón, el scroll de la página se bloquea y al cerrar el foco vuelve a donde estaba. Recibe { url, alt, cerrar
   *  (aria-label) }. */
  const visorFoto = ({ url, alt = "", cerrar = "" } = {}) => {
    const antes = document.activeElement;
    const overflow = document.body.style.overflow;
    const img = h("img", { class: "vf-img", src: url, alt, decoding: "async" });
    const closeButton = h("button", { type: "button", class: "vf-cerrar", "aria-label": cerrar || T("sitio.chat.cerrar_foto") },
      ico("cerrar"));
    const capa = h("div", { class: "vf", role: "dialog", "aria-modal": "true", "aria-label": alt }, img, closeButton);
    const cierra = () => {
      document.removeEventListener("keydown", tecla, true);
      document.body.style.overflow = overflow;
      capa.remove();
      if (antes && antes.focus && antes.isConnected) antes.focus();
    };
    const tecla = (e) => {
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        cierra();
      } else if (e.key === "Tab") {
        e.preventDefault();
        closeButton.focus();   // el foco no sale del botón
      }
    };
    closeButton.addEventListener("click", cierra);
    capa.addEventListener("click", (e) => { if (e.target !== img) cierra(); });
    document.addEventListener("keydown", tecla, true);
    document.body.style.overflow = "hidden";
    document.body.appendChild(capa);
    closeButton.focus();
    return capa;
  };

  /** Achica una foto elegida en el teléfono antes de subirla: respeta la orientación, lado largo ≤ 1600 px, JPEG 0.85.
   *  Devuelve { blob, vista } (vista = miniatura data: de ~96 px para la previa). Si el navegador no puede abrirla (p. ej. HEIC) manda
   *  la original sin vista. */
  const achicarFoto = async (archivo) => {
    try {
      const bitmap = await createImageBitmap(archivo, { imageOrientation: "from-image" });
      const dibuja = (lado) => {
        const scale = Math.min(1, lado / Math.max(bitmap.width, bitmap.height));
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(1, Math.round(bitmap.width * scale));
        canvas.height = Math.max(1, Math.round(bitmap.height * scale));
        const context = canvas.getContext("2d");
        context.fillStyle = "#fff";   // los PNG con transparencia quedan sobre blanco
        context.fillRect(0, 0, canvas.width, canvas.height);
        context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
        return canvas;
      };
      const grande = dibuja(1600);
      const blob = await new Promise((ok) => grande.toBlob(ok, "image/jpeg", 0.85));
      const vista = dibuja(96).toDataURL("image/jpeg", 0.7);
      if (bitmap.close) bitmap.close();
      if (blob) return { blob, vista };
    } catch (e) { /* sin canvas o formato que el navegador no abre */ }
    return { blob: archivo, vista: "" };
  };

  /** Parte `texto` en nodos: lo normal como texto y cada tramo [inicio, fin, esTu] de `menciones` (índices de String.slice) en un span
   *  `.chat-mencion` (`-tu` si te mencionan a ti). Solo textContent. */
  const textoConMenciones = (texto, menciones) => {
    const isSpan = (m) => Array.isArray(m) && m[0] >= 0 && m[1] > m[0] && m[1] <= texto.length;
    const tramos = (menciones || []).filter(isSpan).sort((a, b) => a[0] - b[0]);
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

  /** Un mensaje del chat. Recibe { imagen {url, ancho, alto} (foto del mensaje; va sobre el texto), altImagen, yo, borrado,
   *  textoBorrado, nombre, foto, iniciales, color, mostrarAutor (nombre y foto; los consecutivos del mismo autor los omiten pero
   *  conservan el lugar y quedan más juntos), autor (clave del autor, se guarda en data-autor; sin ella no se agrupa), texto, menciones
   *  [[inicio, fin, esTu]] (tramos de `texto` que se resaltan), hora, reacciones [{emoji, n, mia}], etiquetaChip(r), etiquetaMenu,
   *  onChip(emoji), onMenu() }. Mantener presionado (o clic derecho) y el botón ⋯ llaman a onMenu: el menú lo arma quien llama. */
  const burbujaChat = ({
    yo = false, borrado = false, textoBorrado = "", nombre = "", foto, iniciales = "?", color = 0, mostrarAutor = true, autor = "",
    texto = "", hora = "", imagen = null, altImagen = "", menciones = null, reacciones = [], etiquetaChip, etiquetaMenu = "", onChip,
    onMenu,
  } = {}) => {
    const lado = yo ? null : h("span", { class: "cb-lado", "aria-hidden": "true" },
      mostrarAutor && !borrado ? avatar({ iniciales, color, foto }) : null);
    if (lado && lado.firstChild) lado.firstChild.classList.add("xs");
    let menuAbierto = false;   // un toque largo abre el menú: al soltar no debe abrirse también la foto
    const verFoto = !borrado && imagen && imagen.url ? fotoBurbuja(imagen, altImagen, () => !menuAbierto) : null;
    const cuerpo = h("div", { class: "cb-burbuja" }, borrado ? h("span", { class: "cb-borrado" }, textoBorrado) : verFoto,
      borrado ? null : (texto || !verFoto ? h("span", { class: "cb-texto" }, ...textoConMenciones(texto, menciones)) : null),
      !borrado && hora ? h("time", { class: "cb-hora" }, hora) : null);
    const conMenu = !borrado && onMenu;
    let reloj = 0;
    let x0 = 0;
    let y0 = 0;
    const soltar = () => {
      clearTimeout(reloj);
      reloj = 0;
    };
    const onLongPress = () => {
      reloj = 0;
      menuAbierto = true;
      onMenu();
    };
    if (conMenu) {
      cuerpo.addEventListener("pointerdown", (e) => {
        if (e.pointerType === "mouse") {
          menuAbierto = false;
          return;
        }
        x0 = e.clientX;
        y0 = e.clientY;
        soltar();
        menuAbierto = false;
        reloj = setTimeout(onLongPress, 500);
      });
      cuerpo.addEventListener("pointermove", (e) => { if (reloj && Math.hypot(e.clientX - x0, e.clientY - y0) > 10) soltar(); });
      ["pointerup", "pointercancel", "pointerleave"].forEach((ev) => cuerpo.addEventListener(ev, soltar));
      // Android fires contextmenu on the same long press: open one menu, not two
      cuerpo.addEventListener("contextmenu", (e) => { e.preventDefault(); if (menuAbierto) return;
        soltar();
        menuAbierto = true;
        onMenu();
      });
    }
    const mas = h("button", {
      type: "button", class: "cb-mas", "aria-label": etiquetaMenu, hidden: !conMenu, onclick: () => onMenu && onMenu(),
    }, "⋯");
    const reactionChip = (r) => chipReaccion({
      emoji: r.emoji, n: r.n, mia: r.mia, etiqueta: etiquetaChip ? etiquetaChip(r) : r.emoji,
      onclick: () => onChip && onChip(r.emoji),
    });
    const chips = reacciones.length ? h("div", { class: "cb-reacs" }, reacciones.map(reactionChip)) : null;
    const nodoCb = h("div", { class: `cb${yo ? " yo" : ""}${borrado ? " borrado" : ""}${mostrarAutor ? "" : " sigue"}` }, lado,
      h("div", { class: "cb-col" }, mostrarAutor && !yo && !borrado ? h("span", { class: "cb-nombre" }, nombre) : null,
        h("div", { class: "cb-fila" }, yo ? mas : null, cuerpo, yo ? null : mas), chips));
    if (!borrado) nodoCb.dataset.autor = yo ? "yo" : String(autor);   // la clave de quien escribió: chatChico agrupa por ella
    return nodoCb;
  };

  /** Caja para escribir en el chat, siempre abajo: un campo que crece hasta 4 líneas, el contador «n/max» (solo cerca del límite; su
   *  lugar está reservado), el aviso de error y el botón. Recibe { max, etiqueta, placeholder, enviarTxt, onEnviar(texto) -> promesa
   *  (si falla, el texto se queda) }; con `optimista: true` la caja se vacía al enviar, `onEnviar(texto, blob, vista)` no se espera
   *  y quien llama muestra el mensaje y se encarga del fallo. Enter envía con ratón y teclado; Mayús+Enter hace un salto de línea;
   *  en pantallas táctiles Enter hace salto. El nodo trae `error(texto)`, `foco()`, `valor()`. */
  const chatCaja = ({
    max = 500, etiqueta, placeholder, enviarTxt, onEnviar, foto = null, miembros = null, etiquetaMenciones = "", optimista = false,
  } = {}) => {
    const campo = h("textarea", { class: "cc-campo", rows: "1", maxlength: String(max), "aria-label": etiqueta, placeholder });
    const cuenta = h("span", { class: "cc-cuenta", "aria-hidden": "true" });
    const enviar = h("button", { type: "submit", class: "cc-enviar", "aria-label": enviarTxt, title: enviarTxt, disabled: true },
      ico("enviar"));
    const error = h("p", { class: "cc-error", role: "alert" });
    const decir = (t) => { error.textContent = t || ""; error.classList.remove("cc-ok"); };
    const cerca = max - 100;   // la cuenta solo se ve cuando ya falta poco
    let adjunto = null;   // adjunto: { blob, vista }
    let enviando = false;
    const ajustar = () => {
      campo.style.height = "auto";
      campo.style.height = `${Math.min(campo.scrollHeight, 4 * 20 + 18)}px`;   // 4 líneas de 20 px más el relleno
      cuenta.textContent = campo.value.length >= cerca ? `${campo.value.length}/${max}` : "";
      enviar.disabled = (!campo.value.trim() && !adjunto) || enviando;
    };
    // foto: { adjuntar, quitar, subiendo (aria-labels/textos), aceptar }
    let previa = null;
    let archivo = null;
    let adjuntar = null;
    const quitarAdjunto = () => {
      adjunto = null;
      pintarPrevia();
      ajustar();
    };
    const pintarPrevia = () => {
      if (!previa) return;
      previa.hidden = !adjunto;
      let content = [];
      if (adjunto) {
        const thumbnail = adjunto.vista
          ? h("img", { class: "cc-mini", src: adjunto.vista, alt: "" })
          : h("span", { class: "cc-mini cc-mini-ico" }, ico("foto"));
        const remove = h("button", {
          type: "button", class: "cc-quitar", "aria-label": foto.quitar, disabled: enviando, onclick: quitarAdjunto,
        }, ico("cerrar"));
        const aviso = foto.aviso ? [h("span", { class: "cc-previa-aviso" }, foto.aviso)] : [];   // who sees the photo and how long it stays
        content = [thumbnail, ...aviso, remove];
      }
      previa.replaceChildren(...content);
    };
    if (foto) {
      archivo = h("input", {
        type: "file", class: "cc-archivo", hidden: "", tabindex: "-1", "aria-hidden": "true",
        accept: "image/jpeg,image/png,image/webp,image/heic,image/heif",
      });
      adjuntar = h("button", {
        type: "button", class: "cc-adjuntar", "aria-label": foto.adjuntar, onclick: () => { if (!enviando) archivo.click(); },
      }, ico("foto"));
      previa = h("div", { class: "cc-previa", hidden: "" });
      archivo.addEventListener("change", async () => {
        const file = archivo.files && archivo.files[0];
        archivo.value = "";
        if (!file) return;
        decir("");
        adjunto = await achicarFoto(file);
        pintarPrevia();
        ajustar();
      });
    }
    const mandar = async () => {
      const texto = campo.value.trim();
      if ((!texto && !adjunto) || enviando) return;
      if (optimista) {
        // the message goes out on its own (the caller shows it at once and handles a failure): the box clears and keeps the focus
        const aMandar = fichasMenciones(texto);
        const blob = adjunto ? adjunto.blob : null;
        const vista = adjunto ? adjunto.vista : "";
        campo.value = "";
        recordados.clear();
        cierraMenu();
        adjunto = null;
        decir("");
        pintarPrevia();
        ajustar();
        campo.focus();
        try { onEnviar(aMandar, blob, vista); } catch (err) { decir(err && err.message ? err.message : ""); }
        return;
      }
      enviando = true;
      enviar.disabled = true;
      enviar.classList.add("en-espera");
      decir("");
      const aEnviar = fichasMenciones(texto);
      if (adjunto) {
        enviar.title = enviar.ariaLabel = foto.subiendo;
        if (adjuntar) adjuntar.disabled = true;
        pintarPrevia();
      }
      try {
        await onEnviar(aEnviar, adjunto ? adjunto.blob : null);
        campo.value = "";
        recordados.clear();
        cierraMenu();
        adjunto = null;
      } catch (err) {
        decir(err && err.message ? err.message : "");
      }
      enviando = false;
      enviar.classList.remove("en-espera");
      enviar.title = enviar.ariaLabel = enviarTxt;
      if (adjuntar) adjuntar.disabled = false;
      pintarPrevia();
      ajustar();
      campo.focus();
    };
    // Menciones: `miembros` ([{id, nombre, foto}] o función que los da) abre el menú al teclear «@» (al inicio o tras un espacio).
    // Se recuerda {nombre -> id}; al enviar, cada «@Nombre» intacto pasa a «@{id}».
    const recordados = new Map();
    let menu = null;
    let abierto = false;
    let coinc = [];
    let activo = 0;
    let desde = -1;
    const sinAcento = (t) => String(t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const lista = () => (typeof miembros === "function" ? miembros() : miembros) || [];
    function cierraMenu() {
      abierto = false;
      if (menu) {
        const open = menu;
        menu = null;
        open.cerrar();
      }
    }
    const pintaActivo = () => { if (menu) menu.activar(activo); };
    const elegir = (m) => {
      const fin = campo.selectionStart;
      campo.value = `${campo.value.slice(0, desde)}@${m.nombre} ${campo.value.slice(fin)}`;
      recordados.set(m.nombre, m.id);
      const pos = desde + m.nombre.length + 2;
      cierraMenu();
      campo.focus();
      campo.setSelectionRange(pos, pos);
      ajustar();
    };
    const revisaMenu = () => {
      if (!miembros) return;
      const pos = campo.selectionStart;
      const antes = campo.value.slice(0, pos);
      const at = antes.lastIndexOf("@");
      const query = at >= 0 && (at === 0 || /\s/.test(antes[at - 1])) ? antes.slice(at + 1) : null;
      if (query === null || /\n/.test(query)) return cierraMenu();
      const needle = sinAcento(query);
      const matches = lista().filter((m) =>
        sinAcento(m.nombre).startsWith(needle) || sinAcento(m.nombre).split(/\s+/).some((w) => w.startsWith(needle)));
      if (!matches.length) return cierraMenu();
      const igual = menu && matches.length === coinc.length && matches.every((m, i) => m === coinc[i]);
      desde = at;
      coinc = matches;
      if (igual) return;
      activo = 0;
      if (menu) {
        const open = menu;
        menu = null;
        open.cerrar();
      }
      const options = matches.slice(0, 6).map((m) => ({ texto: m.nombre, foto: m.foto, alElegir: () => elegir(m) }));
      const onClose = () => {
        abierto = false;
        menu = null;
      };
      menu = menuChico(form, options, { etiqueta: etiquetaMenciones, sinFoco: true, alCerrar: onClose });
      abierto = !!menu;
      pintaActivo();
    };
    const fichasMenciones = (texto) => [...recordados.entries()]
      .sort((x, y) => y[0].length - x[0].length)
      .reduce((result, [nombre, id]) => {
        const escaped = nombre.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
        const re = new RegExp(`(^|\\s)@${escaped}(?![^\\s.,;:!?\\u00bf\\u00a1)])`, "g");
        return result.replace(re, (_, esp) => `${esp}@{${id}}`);
      }, texto);
    campo.addEventListener("keydown", (e) => {
      if (!abierto || !menu) return;
      const count = Math.min(coinc.length, 6);
      if (e.key === "ArrowDown") {
        e.preventDefault();
        activo = (activo + 1) % count;
        pintaActivo();
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        activo = (activo + count - 1) % count;
        pintaActivo();
      } else if ((e.key === "Enter" || e.key === "Tab") && !e.isComposing) {
        e.preventDefault();
        e.stopImmediatePropagation();
        elegir(coinc[activo]);
      } else if (e.key === "Escape") {
        e.preventDefault();
        cierraMenu();
      }
    }, true);
    campo.addEventListener("input", revisaMenu);
    campo.addEventListener("click", revisaMenu);
    campo.addEventListener("blur", () => setTimeout(() => { if (!form.contains(document.activeElement)) cierraMenu(); }, 150));
    const toque = !!(window.matchMedia && matchMedia("(pointer: coarse)").matches);
    campo.addEventListener("input", () => {
      decir("");
      ajustar();
    });
    campo.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !toque) {
        e.preventDefault();
        mandar();
      }
    });
    const onSubmit = (e) => {
      e.preventDefault();
      mandar();
    };
    const form = h("form", { class: "cc", onsubmit: onSubmit },
      previa, h("div", { class: "cc-fila" }, h("div", { class: "cc-pastilla" }, campo, adjuntar), enviar, archivo),
      h("div", { class: "cc-pie" }, error, cuenta));
    form.error = (t) => decir(t);
    // a calm note in the error slot: it floats over the end of the list (never pushes the layout) and goes away by itself
    let apaga = 0;
    form.aviso = (t) => {
      decir(t);
      error.classList.add("cc-ok");
      clearTimeout(apaga);
      apaga = setTimeout(() => { if (error.classList.contains("cc-ok")) decir(""); }, 6000);
    };
    form.foco = () => campo.focus();
    form.valor = () => campo.value;
    return form;
  };

  /** Chat chiquito de las tarjetas de Viajes: mide lo mismo siempre. Cerrado, una caja de altura fija con los últimos cinco mensajes
   *  pegados abajo (los renglones miden lo que su contenido: los avisos automáticos menos que los de persona); abierto, una altura fija
   *  mayor con su propio scroll vertical, los últimos veinte mensajes y pegado al final. Solo expandir/colapsar cambia la altura, nunca
   *  elegir ni escribir. Es una caja con fondo y aro de acento. Su encabezado (44px) trae `titulo`, el globito redondo con el número de
   *  nuevos, el botón de ícono «Abrir chat» (`abrir` es su aria-label) y la flecha que expande/colapsa (aria-expanded, gira al abrir;
   *  `verMas`/`verMenos` son su aria-label); abajo, la caja para escribir. Los mensajes son burbujas: de otros a la izquierda con su
   *  carita y nombre; los tuyos a la derecha con el acento.
   *  Agrupa como WhatsApp: en una racha de burbujas con el mismo `data-autor` (el `autor` de burbujaChat; los tuyos son «yo») solo la
   *  primera visible lleva nombre y foto; las demás son renglones `.chc-sigue` (solo la burbuja, más cortos). Un aviso automático, un
   *  borrado u otra persona cortan la racha.
   *  Recibe { mensajes (nodos ya armados con burbujaChat/chatAuto; null = aún sin datos), vacio (texto tenue con 0 mensajes), titulo,
   *  abrir (texto del botón), etiqueta, alAbrir() (el botón «Abrir chat»: el chat completo), caja (las opciones de chatCaja), verMas /
   *  verMenos (textos del botón), etiquetaLista, expandido (arranca abierto), alExpandir(abierto) (se llama al cambiar; quien lo usa
   *  trae los 20 mensajes) }. Only the arrow button expands or collapses; the messages react like in the full chat.
   *  El nodo trae `poner(mensajes, nuevos)` (guarda hasta 20; cerrado muestra los últimos cinco (lo que no cabe se corta arriba con
   *  desvanecido); abierto, todos y baja al final; `undefined` = no tocar los mensajes; `nuevos` = texto de «N nuevos», "" lo quita,
   *  `undefined` no lo toca), `expandir(abierto)`, `expandido`, `ocupado(si)` (aria-busy), `caja`.
   *  «Ver anteriores» (`anteriores` = su texto, `hayAnteriores()` = si hay más, `alAnteriores()` = pide la página y vuelve a `poner`):
   *  sale arriba de la lista abierta; con `nodo.verTodos = true` la lista abierta muestra todo lo que tiene (no solo los últimos 20). */
  const chatChico = ({
    mensajes = null, vacio = "", titulo = "", abrir = "", etiqueta = "", alAbrir, caja = {}, verMas = "", verMenos = "",
    expandido = false, alExpandir, compacto = false, anteriores = "", hayAnteriores, alAnteriores,
  } = {}) => {
    let abierto = false;
    let todos = null;
    // the messages work as in the full chat; only the arrow expands
    const lista = h("div", { class: "chc-lista", role: "region", "aria-label": etiqueta });
    const botonAnteriores = !anteriores ? null : h("button", { type: "button", class: "boton sec chico", onclick: async (ev) => {
      const boton = ev.currentTarget;
      boton.disabled = true;
      try { if (alAnteriores) await alAnteriores(); } finally { boton.disabled = false; }
    } }, anteriores);
    const cajaNodo = chatCaja(caja);
    const nuevos = h("span", { class: "chc-nuevos", hidden: true });
    const btnAbrir = h("button", { type: "button", class: "chc-btn chc-abrir", "aria-label": abrir, onclick: () => alAbrir && alAbrir() },
      ico("expandir"));
    const onToggle = () => nodo.expandir(!abierto);
    const btnVer = h("button", { type: "button", class: "chc-btn chc-ver", "aria-label": verMas, "aria-expanded": "false",
      onclick: onToggle }, ico("flecha-abajo"));
    const cab = h("div", { class: "chc-cab" }, h("span", { class: "chc-titulo" }, titulo), nuevos, btnAbrir, btnVer);
    // compacto: closed, only the last message on one line (a button that expands); the list and the box appear when expanded
    const resumen = compacto ? h("button", { type: "button", class: "chc-resumen", "aria-expanded": "false", onclick: onToggle }) : null;
    const nodo = h("div", { class: compacto ? "chat-chico chc-compacto" : "chat-chico" }, cab, resumen, lista, cajaNodo);
    nodo.caja = cajaNodo;
    nodo.resumir = (texto, espera) => {   // `espera`: neutral text while the data has not arrived (instead of «no messages»)
      if (!resumen) return;
      resumen.textContent = texto || espera || vacio;
      resumen.classList.toggle("chc-resumen-vacio", !texto);
    };
    // al terminar de abrir, sigue pegada al final
    lista.addEventListener("transitionend", () => { if (abierto) lista.scrollTop = lista.scrollHeight; });
    const skeletonRow = (i) => h("div", { class: "chc-fila chc-esq" },
      esqueleto({ forma: "circulo", ancho: "2em", alto: "2em" }), esqueleto({ forma: "linea", ancho: `${[62, 44, 54][i]}%` }));
    const pinta = (conservar = false) => {
      const msgs = todos;
      if (msgs == null) {
        lista.replaceChildren(...[0, 1, 2].map(skeletonRow));
        return;
      }
      const eraEsq = !!lista.querySelector(".esq");
      const ver = abierto ? (nodo.verTodos ? msgs : msgs.slice(-20)) : msgs.slice(-5);
      const hayMas = abierto && botonAnteriores && hayAnteriores && hayAnteriores();
      const filaAnteriores = hayMas ? [h("div", { class: "chc-ant" }, botonAnteriores)] : [];
      const row = (n, i) => {
        // se agrupa sobre lo que se ve: el primero visible siempre trae nombre y foto
        const clave = n.dataset && n.dataset.autor;
        const ant = i ? ver[i - 1].dataset && ver[i - 1].dataset.autor : "";
        const isAuto = n.classList && n.classList.contains("cb-auto");
        const tipo = isAuto ? " chc-aviso" : (clave && clave === ant ? " chc-sigue" : "");
        return h("div", { class: `chc-fila${tipo}${n.querySelector && n.querySelector(".cb-foto") ? " chc-foto" : ""}` }, n);
      };
      const alto = lista.scrollHeight, arriba = lista.scrollTop;
      lista.replaceChildren(...filaAnteriores, ...(ver.length ? ver.map(row) : [h("p", { class: "chc-vacio" }, vacio)]));
      if (eraEsq) [...lista.children].forEach((n) => n.classList.add("esq-entra"));
      // older messages were added on top: the view does not jump
      if (abierto && conservar) lista.scrollTop = arriba + (lista.scrollHeight - alto);
      else if (abierto) lista.scrollTop = lista.scrollHeight;
    };
    nodo.poner = (msgs, textoNuevos, conservar = false) => {
      if (textoNuevos != null) {   // `textoNuevos` = «N nuevos»: el globito lleva solo el número y el texto completo va en aria-label
        const count = (String(textoNuevos).match(/\d+/) || [""])[0];
        nuevos.textContent = count;
        nuevos.hidden = !count;
        if (count) {
          nuevos.setAttribute("role", "img");
          nuevos.setAttribute("aria-label", textoNuevos);
        } else {
          nuevos.removeAttribute("role");
          nuevos.removeAttribute("aria-label");
        }
      }
      if (msgs !== undefined) {
        todos = msgs;
        pinta(conservar);
      }
    };
    nodo.expandir = (si, sinAviso) => {
      si = !!si;
      if (si === abierto) return;
      abierto = si;
      nodo.expandido = si;
      nodo.classList.toggle("chc-abierto", si);
      btnVer.setAttribute("aria-expanded", String(si));
      btnVer.setAttribute("aria-label", si ? verMenos : verMas);
      if (resumen) resumen.setAttribute("aria-expanded", String(si));
      pinta();
      if (!sinAviso) vibrarApp("toque");
      if (alExpandir && !sinAviso) alExpandir(si);
    };
    nodo.ocupado = (si) => {
      if (si) lista.setAttribute("aria-busy", "true");
      else lista.removeAttribute("aria-busy");
    };
    nodo.expandido = false;
    nodo.verTodos = false;
    nodo.poner(mensajes);
    if (expandido) nodo.expandir(true, true);
    return nodo;
  };

  Object.assign(DS, { chatDia, chatAuto, burbujaChat, visorFoto, achicarFoto, chatCaja, chatChico });
})();
