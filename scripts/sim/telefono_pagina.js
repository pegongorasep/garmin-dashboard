// Page-side half of the simulated phone (scripts/sim/telefono.js evaluates this file as an expression and calls it).
// One entry point: ({ accion: "ver" | "buscar", ... }). It only READS the page (and scrolls an element into view for "buscar").
// "ver": the screen as a person sees it (text in reading order with inline [tN ...] markers for everything tappable).
// "buscar": finds one tappable by id / visible text / field label and answers where to tap and whether it is covered.
(function (options) {
  const viewWidth = window.innerWidth;
  const viewHeight = window.innerHeight;
  const SKIP_TAGS = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "TEMPLATE", "HEAD", "META", "LINK", "TITLE"]);
  const ROLE_KINDS = {
    button: "botón", link: "enlace", tab: "pestaña", checkbox: "casilla", switch: "interruptor",
    menuitem: "opción de menú", option: "opción", radio: "opción", slider: "deslizador",
  };
  const BUTTON_INPUTS = new Set(["submit", "button", "reset", "image"]);
  const DATE_INPUTS = new Set(["date", "time", "datetime-local", "month", "week"]);
  const lines = [];
  const tappables = [];
  const targets = {};
  let current = { parts: [], top: Infinity, bottom: -Infinity, prefix: "" };
  let counter = 0;

  function normalize(text) {
    const plain = String(text || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    return plain.toLowerCase().replace(/\s+/g, " ").trim();
  }

  function clean(text) {
    return String(text || "").replace(/\s+/g, " ").trim();
  }

  function intersect(a, b) {
    return {
      left: Math.max(a.left, b.left), top: Math.max(a.top, b.top),
      right: Math.min(a.right, b.right), bottom: Math.min(a.bottom, b.bottom),
    };
  }

  function isEmptyBox(box) {
    return box.right - box.left < 1 || box.bottom - box.top < 1;
  }

  function flush() {
    const text = clean(current.parts.join(" "));
    if (text) {
      lines.push({ text: current.prefix + text, top: current.top, bottom: current.bottom });
    }
    current = { parts: [], top: Infinity, bottom: -Infinity, prefix: "" };
  }

  function addPart(text, rect) {
    current.parts.push(text);
    current.top = Math.min(current.top, rect.top);
    current.bottom = Math.max(current.bottom, rect.bottom);
  }

  function labelOf(el) {
    const aria = el.getAttribute("aria-label");
    if (aria) {
      return clean(aria);
    }
    const ids = el.getAttribute("aria-labelledby");
    if (ids) {
      const named = ids.split(/\s+/).map((id) => document.getElementById(id));
      return clean(named.map((n) => (n ? n.textContent : "")).join(" "));
    }
    if (el.labels && el.labels.length) {
      const firstLine = String(el.labels[0].innerText || el.labels[0].textContent).split("\n").find((x) => x.trim());
      return clean(firstLine);
    }
    return "";
  }

  function nameOf(el) {
    const label = labelOf(el);
    const tag = el.tagName;
    if (tag === "INPUT" && BUTTON_INPUTS.has(el.type)) {
      return label || clean(el.value) || el.type;
    }
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
      return label || clean(el.placeholder) || clean(el.getAttribute("title")) || clean(el.name);
    }
    const text = clean(el.innerText || el.textContent);
    if (label) {
      return label;
    }
    if (text) {
      return text;
    }
    const image = el.querySelector("img[alt], svg[aria-label], [title]");
    if (image) {
      return clean(image.getAttribute("alt") || image.getAttribute("aria-label") || image.getAttribute("title"));
    }
    return clean(el.getAttribute("title"));
  }

  function kindOf(el, style) {
    const tag = el.tagName;
    const role = el.getAttribute("role");
    if (tag === "A" && el.hasAttribute("href")) {
      return "enlace";
    }
    if (tag === "BUTTON") {
      return "botón";
    }
    if (tag === "SUMMARY") {
      return "resumen";
    }
    if (tag === "SELECT") {
      return "selector";
    }
    if (tag === "TEXTAREA") {
      return "campo";
    }
    if (tag === "INPUT") {
      return inputKind(el);
    }
    if (role && ROLE_KINDS[role]) {
      return ROLE_KINDS[role];
    }
    if (tag === "LABEL" && el.control && isControlHidden(el.control)) {
      return el.control.type === "radio" ? "opción" : "casilla";
    }
    if (el.hasAttribute("onclick") || el.hasAttribute("tabindex") && el.tabIndex >= 0) {
      return "tocable";
    }
    const parentCursor = el.parentElement ? getComputedStyle(el.parentElement).cursor : "";
    if (style.cursor === "pointer" && parentCursor !== "pointer") {
      return "tocable";
    }
    return null;
  }

  function inputKind(el) {
    const type = el.type;
    if (type === "hidden") {
      return null;
    }
    if (type === "checkbox") {
      return "casilla";
    }
    if (type === "radio") {
      return "opción";
    }
    if (type === "file") {
      return "archivo";
    }
    if (BUTTON_INPUTS.has(type)) {
      return "botón";
    }
    if (type === "range") {
      return "deslizador";
    }
    return "campo";
  }

  function isControlHidden(control) {
    const style = getComputedStyle(control);
    const rect = control.getBoundingClientRect();
    return style.display === "none" || style.opacity === "0" || rect.width < 2 || rect.height < 2;
  }

  function stateOf(el, kind) {
    const state = [];
    const control = el.tagName === "LABEL" ? el.control : el;
    if (el.disabled || (control && control.disabled) || el.getAttribute("aria-disabled") === "true") {
      state.push("desactivado");
    }
    if (control && (control.type === "checkbox" || control.type === "radio") && control.checked) {
      state.push("marcado");
    }
    const pressed = el.getAttribute("aria-pressed") || el.getAttribute("aria-checked") || el.getAttribute("aria-selected");
    if (pressed === "true") {
      state.push("activo");
    }
    if (el.getAttribute("aria-current") && el.getAttribute("aria-current") !== "false") {
      state.push("actual");
    }
    const expanded = el.getAttribute("aria-expanded");
    if (expanded) {
      state.push(expanded === "true" ? "abierto" : "cerrado");
    }
    if (el.tagName === "SUMMARY" && el.parentElement) {
      state.push(el.parentElement.open ? "abierto" : "cerrado");
    }
    if (kind === "campo" && control && control.readOnly) {
      state.push("solo lectura");
    }
    return state;
  }

  function valueOf(el) {
    if (el.tagName === "SELECT") {
      const option = el.options[el.selectedIndex];
      return option ? clean(option.textContent) : "";
    }
    if (el.tagName === "INPUT" && ["checkbox", "radio", "file", "submit", "button", "reset", "image"].includes(el.type)) {
      return null;
    }
    if (el.tagName === "INPUT" || el.tagName === "TEXTAREA") {
      return el.type === "password" ? "•".repeat(el.value.length) : el.value;
    }
    return null;
  }

  function register(el, kind, rect, clip, hiddenInput) {
    counter += 1;
    const id = "t" + counter;
    targets[id] = el;
    const name = nameOf(el).slice(0, 160);
    const value = valueOf(el);
    const entry = { id, tipo: kind, nombre: name, estado: stateOf(el, kind), rect, clip };
    if (value !== null) {
      entry.valor = value;
    }
    if (hiddenInput) {
      entry.estado.push("oculto");
    }
    tappables.push(entry);
    return entry;
  }

  function markerOf(entry) {
    const parts = [entry.id, entry.tipo];
    let text = "[" + parts.join(" ") + ' "' + entry.nombre + '"';
    if (entry.valor !== undefined) {
      text += ' = "' + entry.valor + '"';
    }
    if (entry.estado.length) {
      text += " (" + entry.estado.join(", ") + ")";
    }
    return text + "]";
  }

  function addText(node, parentStyle, clip) {
    const text = clean(node.nodeValue);
    if (!text || parentStyle.visibility !== "visible") {
      return;
    }
    const range = document.createRange();
    range.selectNodeContents(node);
    const rect = range.getBoundingClientRect();
    if (rect.width < 1 && rect.height < 1) {
      return;
    }
    if (isEmptyBox(intersect(clip, rect))) {
      return;
    }
    addPart(text, rect);
  }

  function addImage(el, rect, clip) {
    const alt = clean(el.getAttribute("alt") || el.getAttribute("aria-label") || (el.querySelector("title") || {}).textContent);
    if (alt && !isEmptyBox(intersect(clip, rect))) {
      addPart("[imagen: " + alt + "]", rect);
    }
  }

  function isInline(style) {
    return style.display.startsWith("inline") || style.display === "contents";
  }

  function walk(el, inheritedClip) {
    if (SKIP_TAGS.has(el.tagName) || el.hidden) {
      return;
    }
    const style = getComputedStyle(el);
    if (style.display === "none" || style.opacity === "0") {
      return;
    }
    const rect = el.getBoundingClientRect();
    const clipsContent = style.overflowX !== "visible" || style.overflowY !== "visible";
    let clip = inheritedClip;
    if (clipsContent && el !== document.body && el !== document.documentElement) {
      clip = intersect(inheritedClip, rect);
      if (isEmptyBox(clip)) {
        return;
      }
    }
    const block = !isInline(style);
    if (block) {
      flush();
    }
    if (/^H[1-6]$/.test(el.tagName)) {
      current.prefix = "#".repeat(Number(el.tagName[1])) + " ";
    }
    if (el.tagName === "IMG" || (el.tagName === "svg" && el.getAttribute("aria-label")) || el.getAttribute("role") === "img") {
      addImage(el, rect, clip);
    }
    let kind = style.visibility === "visible" ? kindOf(el, style) : null;
    if (kind === "tocable" && el.querySelector("input:not([type=hidden]), button, a[href], select, textarea, [role=button]")) {
      kind = null;   // a wrapper (label, card) around real controls: the controls are the targets
    }
    const visibleBox = !isEmptyBox(intersect(clip, rect)) && viewWidthOverlap(rect);
    if (kind && visibleBox) {
      const entry = register(el, kind, rect, clip, false);
      addPart(markerOf(entry), rect);
      const native = kind !== "tocable";
      const longText = clean(el.innerText).length > 160 && el.tagName !== "SELECT";
      if (native && !longText) {
        if (block) {
          flush();
        }
        return;
      }
    }
    for (const child of el.childNodes) {
      if (child.nodeType === Node.TEXT_NODE) {
        addText(child, style, clip);
      } else if (child.nodeType === Node.ELEMENT_NODE) {
        walk(child, clip);
      }
    }
    if (block) {
      flush();
    }
  }

  function viewWidthOverlap(rect) {
    return rect.right > 0 && rect.left < viewWidth;
  }

  function registerHiddenFiles() {
    for (const input of document.querySelectorAll("input[type=file]")) {
      const known = tappables.some((t) => t.id && targets[t.id] === input);
      if (!known) {
        register(input, "archivo", input.getBoundingClientRect(), null, true);
      }
    }
  }

  function dialogInfo() {
    const dialog = document.querySelector("dialog[open], [role=dialog], [role=alertdialog], [aria-modal=true]");
    if (!dialog) {
      return { abierto: false };
    }
    const style = getComputedStyle(dialog);
    const rect = dialog.getBoundingClientRect();
    if (style.display === "none" || style.visibility === "hidden" || rect.width < 2 || rect.height < 2) {
      return { abierto: false };
    }
    return { abierto: true, texto: clean(dialog.innerText).slice(0, 200) };
  }

  function describeHit(hit) {
    if (!hit) {
      return "nada";
    }
    const text = clean(hit.innerText || hit.textContent).slice(0, 60);
    return hit.tagName.toLowerCase() + (hit.id ? "#" + hit.id : "") + (text ? ' "' + text + '"' : "");
  }

  function tapPoint(el) {
    const rect = el.getBoundingClientRect();
    const box = intersect({ left: 0, top: 0, right: viewWidth, bottom: viewHeight }, rect);
    if (isEmptyBox(box)) {
      return null;
    }
    return { x: Math.round((box.left + box.right) / 2), y: Math.round((box.top + box.bottom) / 2) };
  }

  function coveredBy(el) {
    const point = tapPoint(el);
    if (!point) {
      return "fuera de la pantalla";
    }
    const hit = document.elementFromPoint(point.x, point.y);
    const related = hit && (el.contains(hit) || hit.contains(el) || (el.tagName === "LABEL" && el.control === hit));
    return related ? null : describeHit(hit);
  }

  function snapshot() {
    walk(document.body, { left: 0, top: -Infinity, right: viewWidth, bottom: Infinity });
    flush();
    registerHiddenFiles();
    window.__simTargets = targets;
    window.__simTappables = tappables.map((t) => ({ id: t.id, tipo: t.tipo, nombre: t.nombre }));
  }

  function inView(rect) {
    return rect.bottom > 0 && rect.top < viewHeight;
  }

  function ver() {
    snapshot();
    const scroller = document.scrollingElement || document.documentElement;
    const shown = [];
    let above = 0;
    let below = 0;
    for (const line of lines) {
      if (options.todo || inView(line)) {
        shown.push(line.text);
      } else if (line.bottom <= 0) {
        above += 1;
      } else {
        below += 1;
      }
    }
    const list = [];
    for (const t of tappables) {
      const el = targets[t.id];
      const visible = t.rect && inView(t.rect) && !t.estado.includes("oculto");
      if (!options.todo && !visible && !t.estado.includes("oculto")) {
        continue;
      }
      const covered = visible ? coveredBy(el) : null;
      const states = covered ? [...t.estado, "cubierto"] : t.estado;
      const extra = !visible && !t.estado.includes("oculto") ? [...states, "fuera de pantalla"] : states;
      const value = t.valor !== undefined ? ' = "' + t.valor + '"' : "";
      const flags = extra.length ? " (" + extra.join(", ") + ")" : "";
      const item = t.id + " " + t.tipo + " «" + t.nombre + "»" + value + flags;
      list.push(item);
    }
    return {
      url: location.pathname + location.search + location.hash,
      titulo: document.title,
      dialogo: dialogInfo(),
      scroll: { y: Math.round(scroller.scrollTop), max: Math.max(0, Math.round(scroller.scrollHeight - viewHeight)), alto: viewHeight },
      lineas_arriba: above,
      lineas_abajo: below,
      texto: shown,
      tocables: list,
    };
  }

  function findById(id) {
    if (!window.__simTargets || !window.__simTargets[id]) {
      return { error: "No conozco «" + id + "»: pide `ver` primero (los ids cambian con la pantalla)." };
    }
    const el = window.__simTargets[id];
    return el.isConnected ? { el } : { error: "«" + id + "» ya no está en la pantalla: pide `ver` otra vez." };
  }

  function findByText(query, onlyFields) {
    snapshot();
    const wanted = normalize(query);
    const fieldKinds = ["campo", "selector", "casilla", "opción", "archivo", "deslizador"];
    const pool = tappables.filter((t) => !onlyFields || fieldKinds.includes(t.tipo));
    const names = (t) => [normalize(t.nombre), normalize(targets[t.id].placeholder || ""), normalize(targets[t.id].name || "")];
    let found = pool.filter((t) => names(t).includes(wanted));
    if (!found.length) {
      found = pool.filter((t) => names(t).some((n) => n && n.includes(wanted)));
    }
    const seen = found.filter((t) => t.rect && inView(t.rect));
    if (seen.length >= 1 && found.length > 1) {
      found = seen;
    }
    if (found.length > 1) {
      const sample = found.slice(0, 6).map((t) => t.id + ' "' + t.nombre.slice(0, 50) + '"');
      return { error: "«" + query + "» coincide con varios: " + sample.join("; ") + ". Usa el id." };
    }
    if (found.length === 1) {
      return { el: targets[found[0].id], id: found[0].id };
    }
    return onlyFields ? { error: "No hay un campo «" + query + "» en esta pantalla." } : findPlainText(wanted, query);
  }

  function findPlainText(wanted, query) {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      const el = node.parentElement;
      if (!el || SKIP_TAGS.has(el.tagName) || !normalize(node.nodeValue).includes(wanted)) {
        continue;
      }
      const rect = el.getBoundingClientRect();
      if (rect.width >= 1 && rect.height >= 1 && getComputedStyle(el).visibility === "visible") {
        return { el, id: null };
      }
    }
    return { error: "No hay nada con el texto «" + query + "» en esta pantalla." };
  }

  function buscar() {
    const found = options.id ? findById(options.id) : findByText(options.texto, options.campo);
    if (found.error) {
      return { ok: false, error: found.error };
    }
    const el = found.el;
    const control = el.tagName === "LABEL" && el.control ? el.control : el;
    const result = { ok: true, id: options.id || found.id, nombre: nameOf(el).slice(0, 80), tipo: el.tagName.toLowerCase() };
    result.campo = { tag: control.tagName.toLowerCase(), type: control.type || "" };
    if (control.disabled || el.getAttribute("aria-disabled") === "true") {
      return { ...result, ok: false, error: "«" + result.nombre + "» está desactivado." };
    }
    const before = el.getBoundingClientRect();
    const fully = before.top >= 0 && before.bottom <= viewHeight && before.height > 0;
    if (!fully && !options.sinDesplazar) {
      el.scrollIntoView({ block: "center", inline: "center", behavior: "instant" });
      result.desplazado = true;
    }
    const point = tapPoint(el);
    if (!point) {
      return { ...result, ok: false, error: "«" + result.nombre + "» no se ve en la pantalla." };
    }
    const covered = coveredBy(el);
    if (covered) {
      return { ...result, ok: false, error: "«" + result.nombre + "» está tapado por " + covered + "." };
    }
    return { ...result, x: point.x, y: point.y };
  }

  return options.accion === "buscar" ? buscar() : ver();
})
