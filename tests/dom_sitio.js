// Un «navegador» mínimo en node para correr el sitio entero (site/index.html) sin librerías: DOM con selectores, hash, fetch servido
// con respuestas ya capturadas, localStorage y scripts diferidos. Lo usa tests/test_pantallas_node.py.
//   node tests/dom_sitio.js < entrada.json     (entrada: {respuestas, rutas, antes?})   ->   una línea JSON con el resultado
// Los scripts clásicos se corren con vm.runInThisContext: igual que en el navegador, sus const/let son globales y se comparten.
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const SITE = path.join(__dirname, "..", "site");
const errores = [];     // console.error, excepciones y promesas rotas: todo lo que no debe pasar
const pendientes = new Set();
const faltan = [];
const posts = new Set();   // POST que el sitio mandó por su cuenta al pintar      // GET que el sitio pidió y no estaban capturados

// ---------- DOM ----------
const A_ATRIBUTO = { id: "id", href: "href", src: "src", type: "type", rel: "rel", name: "name", title: "title", placeholder: "placeholder", role: "role" };
const BOOLEANOS = ["hidden", "disabled", "open", "checked", "selected", "required", "readOnly"];

class Texto {
  constructor(t) { this.nodeType = 3; this.texto = t; this.parent = null; }
  get textContent() { return this.texto; }
  set textContent(v) { this.texto = String(v); }
  get data() { return this.texto; }
  remove() { if (this.parent) this.parent.hijos.splice(this.parent.hijos.indexOf(this), 1); this.parent = null; }
}

function claseDe(n) { return (n.attrs.class || "").split(/\s+/).filter(Boolean); }

class Nodo {
  constructor(tag, ns) {
    this.nodeType = 1; this.tag = tag.toLowerCase(); this.tagName = ns ? tag : tag.toUpperCase(); this.attrs = {}; this.hijos = []; this.parent = null;
    this.escuchas = {}; this._style = {}; this._html = null; this.ns = ns || null;
    const nodo = this;
    this.dataset = new Proxy({}, {
      get: (_, k) => nodo.attrs["data-" + String(k).replace(/[A-Z]/g, (c) => "-" + c.toLowerCase())],
      set: (_, k, v) => { nodo.attrs["data-" + String(k).replace(/[A-Z]/g, (c) => "-" + c.toLowerCase())] = String(v); return true; },
      deleteProperty: (_, k) => { delete nodo.attrs["data-" + String(k).replace(/[A-Z]/g, (c) => "-" + c.toLowerCase())]; return true; },
      has: (_, k) => ("data-" + String(k).replace(/[A-Z]/g, (c) => "-" + c.toLowerCase())) in nodo.attrs,
    });
    this.classList = {
      add: (...cs) => { this.attrs.class = [...new Set([...claseDe(this), ...cs])].join(" "); },
      remove: (...cs) => { this.attrs.class = claseDe(this).filter((x) => !cs.includes(x)).join(" "); },
      contains: (c) => claseDe(this).includes(c),
      toggle: (c, si) => { const hay = claseDe(this).includes(c), quiere = si === undefined ? !hay : !!si; this.classList[quiere ? "add" : "remove"](c); return quiere; },
      replace: (a, b) => { this.classList.remove(a); this.classList.add(b); },
      get length() { return claseDe(nodo).length; },
    };
    this.style = new Proxy(this._style, { get: (t, k) => (k === "setProperty" ? (a, v) => { t[a] = v; } : k === "removeProperty" ? (a) => { delete t[a]; } : k === "getPropertyValue" ? (a) => t[a] || "" : t[k]),
      set: (t, k, v) => { t[k] = v; return true; } });
  }
  get className() { return this.attrs.class || ""; }
  set className(v) { this.attrs.class = String(v); }
  get id() { return this.attrs.id || ""; }
  set id(v) { this.attrs.id = String(v); }
  get hidden() { return "hidden" in this.attrs; }
  set hidden(v) { if (v) this.attrs.hidden = ""; else delete this.attrs.hidden; }
  get children() { return this.hijos.filter((n) => n.nodeType === 1); }
  get childNodes() { return this.hijos; }
  get firstChild() { return this.hijos[0] || null; }
  get lastChild() { return this.hijos.at(-1) || null; }
  get firstElementChild() { return this.children[0] || null; }
  get parentNode() { return this.parent; }
  get parentElement() { return this.parent && this.parent.nodeType === 1 ? this.parent : null; }
  get nextSibling() { return this.parent ? this.parent.hijos[this.parent.hijos.indexOf(this) + 1] || null : null; }
  get previousSibling() { return this.parent ? this.parent.hijos[this.parent.hijos.indexOf(this) - 1] || null : null; }
  get isConnected() { let n = this; while (n.parent) n = n.parent; return n === documento; }
  get textContent() { return this.hijos.map((n) => n.textContent).join(""); }
  set textContent(v) { this.hijos.forEach((n) => { n.parent = null; }); this.hijos = []; this._html = null; if (v !== "" && v != null) this.append(String(v)); }
  get innerText() { return this.textContent; }
  set innerText(v) { this.textContent = v; }
  get innerHTML() { return this._html !== null ? this._html : this.hijos.map(serializar).join(""); }
  set innerHTML(v) { this.hijos.forEach((n) => { n.parent = null; }); this.hijos = []; this._html = String(v); }
  get outerHTML() { return serializar(this); }
  get open() { return "open" in this.attrs; }
  set open(v) { if (v) this.attrs.open = ""; else delete this.attrs.open; }
  get disabled() { return "disabled" in this.attrs; }
  set disabled(v) { if (v) this.attrs.disabled = ""; else delete this.attrs.disabled; }
  get checked() { return this._checked !== undefined ? this._checked : "checked" in this.attrs; }
  set checked(v) { this._checked = !!v; }
  get value() { return this._value !== undefined ? this._value : this.attrs.value || ""; }
  set value(v) { this._value = String(v); }
  get href() { return this.attrs.href || ""; }
  set href(v) { this.attrs.href = String(v); }
  get src() { return this.attrs.src || ""; }
  set src(v) { this.attrs.src = String(v); }
  get type() { return this.attrs.type || ""; }
  set type(v) { this.attrs.type = String(v); }
  get name() { return this.attrs.name || ""; }
  set name(v) { this.attrs.name = String(v); }
  get title() { return this.attrs.title || ""; }
  set title(v) { this.attrs.title = String(v); }
  get rel() { return this.attrs.rel || ""; }
  set rel(v) { this.attrs.rel = String(v); }
  get content() { return this.attrs.content || ""; }
  set content(v) { this.attrs.content = String(v); }
  get tabIndex() { return Number(this.attrs.tabindex || 0); }
  set tabIndex(v) { this.attrs.tabindex = String(v); }
  get clientWidth() { return 360; }
  get clientHeight() { return 600; }
  get offsetWidth() { return 360; }
  get offsetHeight() { return 100; }
  get scrollHeight() { return 100; }
  get scrollWidth() { return 360; }
  get scrollTop() { return this._scrollTop || 0; }
  set scrollTop(v) { this._scrollTop = v; }
  get complete() { return true; }
  get naturalWidth() { return 100; }
  get ownerDocument() { return documento; }
  get viewBox() { return { baseVal: { x: 0, y: 0, width: 100, height: 100 } }; }

  setAttribute(k, v) { this.attrs[k] = String(v); }
  setAttributeNS(_, k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  getAttributeNS(_, k) { return this.getAttribute(k); }
  hasAttribute(k) { return k in this.attrs; }
  removeAttribute(k) { delete this.attrs[k]; }
  toggleAttribute(k, si) { const quiere = si === undefined ? !(k in this.attrs) : !!si; if (quiere) this.attrs[k] = ""; else delete this.attrs[k]; return quiere; }
  addEventListener(t, f) { (this.escuchas[t] ||= []).push(f); }
  removeEventListener(t, f) { this.escuchas[t] = (this.escuchas[t] || []).filter((x) => x !== f); }
  dispatchEvent(ev) { ev.target ||= this; ev.currentTarget = this; for (const f of [...(this.escuchas[ev.type] || [])]) f.call(this, ev); return !ev.defaultPrevented; }
  toca(t, ev = {}) { return this.dispatchEvent({ type: t, target: this, preventDefault() { this.defaultPrevented = true; }, stopPropagation() {}, ...ev }); }
  click() { this.toca("click"); }
  adoptar(x) { const n = typeof x === "object" && x !== null && x.nodeType ? x : new Texto(String(x)); if (n.parent) n.remove(); n.parent = this; return n; }
  append(...xs) { this._html = null; for (const x of xs.flat()) { if (x === null || x === undefined || x === false) continue; if (x.nodeType === 11) { this.append(...x.hijos); continue; } this.hijos.push(this.adoptar(x)); if (x.tag === "script" || x.tag === "link") cargado(x); } }
  appendChild(x) { this.append(x); return x; }
  prepend(...xs) { this._html = null; this.hijos.unshift(...xs.flat().filter((x) => x !== null && x !== undefined && x !== false).map((x) => this.adoptar(x))); }
  insertBefore(x, ref) { this._html = null; const n = this.adoptar(x); const i = ref ? this.hijos.indexOf(ref) : -1; if (i < 0) this.hijos.push(n); else this.hijos.splice(i, 0, n); return x; }
  replaceChildren(...xs) { this.hijos.forEach((n) => { n.parent = null; }); this.hijos = []; this._html = null; this.append(...xs); }
  removeChild(n) { n.remove(); return n; }
  remove() { if (this.parent) this.parent.hijos.splice(this.parent.hijos.indexOf(this), 1); this.parent = null; }
  replaceWith(x) { const p = this.parent; if (!p) return; const i = p.hijos.indexOf(this); this.remove(); p.insertBefore(x, p.hijos[i] || null); }
  before(x) { if (this.parent) this.parent.insertBefore(x, this); }
  after(x) { if (this.parent) this.parent.insertBefore(x, this.nextSibling); }
  contains(n) { while (n) { if (n === this) return true; n = n.parent; } return false; }
  cloneNode(profundo) { const c = new Nodo(this.tag, this.ns); c.attrs = { ...this.attrs }; if (profundo) for (const x of this.hijos) c.append(x.nodeType === 3 ? new Texto(x.texto) : x.cloneNode(true)); return c; }
  closest(s) { for (let n = this; n && n.nodeType === 1; n = n.parent) if (coincide(n, s)) return n; return null; }
  matches(s) { return coincide(this, s); }
  querySelectorAll(s) { return descendientes(this).filter((n) => coincide(n, s)); }
  querySelector(s) { return this.querySelectorAll(s)[0] || null; }
  getElementsByTagName(t) { return descendientes(this).filter((n) => t === "*" || n.tag === t.toLowerCase()); }
  getElementsByClassName(c) { return descendientes(this).filter((n) => n.classList.contains(c)); }
  getBoundingClientRect() { return { x: 0, y: 0, left: 0, top: 0, right: 360, bottom: 100, width: 360, height: 100 }; }
  getBBox() { return { x: 0, y: 0, width: 50, height: 12 }; }
  getTotalLength() { return 100; }
  getPointAtLength(l) { return { x: l, y: 0 }; }
  getComputedTextLength() { return 50; }
  getScreenCTM() { return { a: 1, b: 0, c: 0, d: 1, e: 0, f: 0, inverse() { return this; } }; }
  createSVGPoint() { return { x: 0, y: 0, matrixTransform() { return { x: 0, y: 0 }; } }; }
  scrollIntoView() {}
  scrollTo() {}
  focus() { documento.activeElement = this; }
  blur() {}
  select() {}
  animate() { return { finished: Promise.resolve(), cancel() {}, onfinish: null, addEventListener() {} }; }
  showModal() { this.attrs.open = ""; }
  show() { this.attrs.open = ""; }
  close() { delete this.attrs.open; this.toca("close"); }
  requestSubmit() {}
  setPointerCapture() {}
  releasePointerCapture() {}
  decode() { return Promise.resolve(); }
  getContext() { return null; }
  play() { return Promise.resolve(); }
  pause() {}
}

function descendientes(n) { return n.hijos.flatMap((x) => (x.nodeType === 1 ? [x, ...descendientes(x)] : [])); }
function esc(t) { return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); }
function serializar(n) {
  if (n.nodeType === 3) return esc(n.texto);
  const at = Object.entries(n.attrs).map(([k, v]) => ` ${k}="${esc(v).replace(/"/g, "&quot;")}"`).join("");
  return `<${n.tag}${at}>${n.innerHTML}</${n.tag}>`;
}

// Selectores: lista con comas, combinadores " " y ">", y por pieza tag, #id, .clase, [attr], [attr=v], [attr^=v], :not(...), :first-child.
function partirSelector(s) {
  const grupos = []; let nivel = 0, ini = 0, ent = "";
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (c === '"' || c === "'") ent = ent === c ? "" : ent || c;
    if (ent) continue;
    if (c === "(" || c === "[") nivel++;
    if (c === ")" || c === "]") nivel--;
    if (c === "," && !nivel) { grupos.push(s.slice(ini, i).trim()); ini = i + 1; }
  }
  grupos.push(s.slice(ini).trim());
  return grupos.filter(Boolean);
}
function piezas(g) {
  const out = []; let actual = "", comb = " ", nivel = 0, ent = "";
  const cierra = () => { if (actual) { out.push({ comb, texto: actual }); comb = " "; } actual = ""; };
  for (const c of g) {
    if (c === '"' || c === "'") ent = ent === c ? "" : ent || c;
    if (!ent) {
      if (c === "(" || c === "[") nivel++;
      if (c === ")" || c === "]") nivel--;
      if (!nivel && (c === " " || c === ">")) { cierra(); if (c === ">") comb = ">"; continue; }
    }
    actual += c;
  }
  cierra();
  return out;
}
function pieza(n, t) {
  if (n.nodeType !== 1) return false;
  const re = /^(\*|[\w-]+)|#([\w-]+)|\.([\w-]+)|\[([\w:-]+)(?:([~^$*|]?=)(?:"([^"]*)"|'([^']*)'|([^\]]*)))?\]|:not\(([^)]*)\)|:(first-child|last-child|checked|disabled|empty)|(\S)/y;
  let m; re.lastIndex = 0;
  while (re.lastIndex < t.length && (m = re.exec(t))) {
    if (m[1] !== undefined) { if (m[1] !== "*" && n.tag !== m[1].toLowerCase()) return false; }
    else if (m[2] !== undefined) { if (n.attrs.id !== m[2]) return false; }
    else if (m[3] !== undefined) { if (!n.classList.contains(m[3])) return false; }
    else if (m[4] !== undefined) {
      const v = n.attrs[m[4]], q = m[6] ?? m[7] ?? m[8];
      if (v === undefined) return false;
      if (m[5] === "=" && v !== q) return false;
      if (m[5] === "^=" && !v.startsWith(q)) return false;
      if (m[5] === "$=" && !v.endsWith(q)) return false;
      if (m[5] === "*=" && !v.includes(q)) return false;
    }
    else if (m[9] !== undefined) { if (partirSelector(m[9]).some((g) => pieza(n, g))) return false; }
    else if (m[10] !== undefined) {
      if (m[10] === "first-child" && !(n.parent && n.parent.children[0] === n)) return false;
      if (m[10] === "last-child" && !(n.parent && n.parent.children.at(-1) === n)) return false;
      if (m[10] === "checked" && !n.checked) return false;
      if (m[10] === "disabled" && !n.disabled) return false;
      if (m[10] === "empty" && n.hijos.length) return false;
    }
    else return false;   // pseudo-clase o sintaxis que el shim no conoce: no coincide
  }
  return true;
}
function coincide(n, s) {
  return partirSelector(s).some((g) => {
    const ps = piezas(g);
    const sube = (nodo, i) => {
      if (!pieza(nodo, ps[i].texto)) return false;
      if (i === 0) return true;
      if (ps[i].comb === ">") return !!nodo.parent && nodo.parent.nodeType === 1 && sube(nodo.parent, i - 1);
      for (let p = nodo.parent; p && p.nodeType === 1; p = p.parent) if (sube(p, i - 1)) return true;
      return false;
    };
    return ps.length > 0 && sube(n, ps.length - 1);
  });
}

// ---------- el documento: sale de site/index.html (solo ids, clases y las ligas x-diferido; lo demás lo pinta el sitio) ----------
const documento = new Nodo("#document");
documento.createElement = (t) => new Nodo(t);
documento.createElementNS = (ns, t) => new Nodo(t, ns);
documento.createTextNode = (t) => new Texto(String(t));
documento.createDocumentFragment = () => { const f = new Nodo("#fragment"); f.nodeType = 11; return f; };
documento.getElementById = (id) => descendientes(documento).find((n) => n.attrs.id === id) || null;
documento.hidden = false;
documento.visibilityState = "visible";
documento.cookie = "";
documento.readyState = "complete";
documento.fonts = { ready: Promise.resolve(), load: () => Promise.resolve() };
documento.activeElement = null;
documento.startViewTransition = undefined;

function armarPagina() {
  const html = new Nodo("html"), head = new Nodo("head"), body = new Nodo("body");
  html.append(head, body); documento.append(html);
  documento.documentElement = html; documento.head = head; documento.body = body;
  const fuente = fs.readFileSync(path.join(SITE, "index.html"), "utf8");
  head.append(Object.assign(new Nodo("meta"), { attrs: { name: "color-scheme", content: "dark light" } }));
  for (const m of fuente.matchAll(/<link rel="x-diferido" id="([^"]+)" href="([^"]+)">/g)) { const l = new Nodo("link"); l.attrs = { rel: "x-diferido", id: m[1], href: m[2] }; head.append(l); }
  body.attrs.class = "cargando-app";
  const cuerpo = fuente.slice(fuente.indexOf("<body"));
  const pila = [body];
  for (const m of cuerpo.matchAll(/<(\/?)(div|header|main|section|span|svg)\b([^>]*)>/g)) {
    if (m[1]) { if (pila.length > 1) pila.pop(); continue; }
    const n = new Nodo(m[2]);
    for (const a of m[3].matchAll(/([\w-]+)="([^"]*)"/g)) n.attrs[a[1]] = a[2];
    if (/\shidden(\s|$)/.test(m[3])) n.attrs.hidden = "";
    pila.at(-1).append(n);
    if (!/\/\s*$/.test(m[3])) pila.push(n);
  }
}

// ---------- scripts ----------
function correrScript(archivo) {
  const ruta = path.join(SITE, archivo.replace(/\?.*$/, "").replace(/^\//, ""));
  vm.runInThisContext(fs.readFileSync(ruta, "utf8"), { filename: archivo });
}
function cargado(n) {   // un <script src> o <link rel=stylesheet> que entra al documento «llega» enseguida
  if (n.tag === "script" && n.attrs.src) {
    const t = setTimeoutReal(() => {
      try { correrScript(n.attrs.src); } catch (e) { errores.push(`script ${n.attrs.src}: ${e && e.stack || e}`); if (n.escuchas.error) n.toca("error"); return; }
      n.toca("load");
    }, 0);
    pendientes.add(t);
  } else if (n.tag === "link" && n.attrs.rel === "stylesheet") {
    setTimeoutReal(() => n.toca("load"), 0);
  }
}
Object.defineProperty(Nodo.prototype, "onload", { set(f) { this.addEventListener("load", f); } });
Object.defineProperty(Nodo.prototype, "onerror", { set(f) { this.addEventListener("error", f); } });
Object.defineProperty(Nodo.prototype, "onclick", { set(f) { this.addEventListener("click", f); } });
Object.defineProperty(Nodo.prototype, "oninput", { set(f) { this.addEventListener("input", f); } });
Object.defineProperty(Nodo.prototype, "onchange", { set(f) { this.addEventListener("change", f); } });

// ---------- el resto del navegador ----------
const setTimeoutReal = setTimeout, clearTimeoutReal = clearTimeout;
const ventanaEsc = {};
const guardado = new Map();
const almacen = { getItem: (k) => (guardado.has(k) ? guardado.get(k) : null), setItem: (k, v) => { guardado.set(k, String(v)); }, removeItem: (k) => { guardado.delete(k); }, clear: () => guardado.clear() };
const locacion = { hash: "", pathname: "/", search: "", origin: "https://ahilallevas.test", host: "ahilallevas.test", get href() { return this.origin + this.pathname + this.search + this.hash; },
  set href(v) { this.irA = v; }, reload() { this.recargas = (this.recargas || 0) + 1; }, assign(v) { this.irA = v; }, replace(v) { this.irA = v; } };
const evento = (tipo, extra) => ({ type: tipo, preventDefault() { this.defaultPrevented = true; }, stopPropagation() {}, ...extra });

function sembrarGlobales(entrada) {
  const G = globalThis;
  const ventana = G;
  ventana.window = G; ventana.self = G; ventana.document = documento; ventana.location = locacion;
  ventana.localStorage = almacen; ventana.sessionStorage = { ...almacen, getItem: () => null, setItem() {} };
  Object.defineProperty(G, "navigator", { configurable: true, value: { language: entrada.idioma || "es-MX", userAgent: "node", maxTouchPoints: 5, standalone: false, sendBeacon: () => true,
    serviceWorker: { register: () => new Promise(() => {}), ready: new Promise(() => {}), addEventListener() {}, controller: null }, clipboard: { writeText: () => Promise.resolve() }, onLine: true } });
  ventana.history = { replaceState(_, __, u) { if (typeof u === "string" && u.includes("#")) locacion.hash = u.slice(u.indexOf("#")); }, pushState(_, __, u) { this.replaceState(_, __, u); }, back() {} };
  ventana.addEventListener = (t, f) => { (ventanaEsc[t] ||= new Set()).add(f); };
  ventana.removeEventListener = (t, f) => { (ventanaEsc[t] || new Set()).delete(f); };
  ventana.dispatchEvent = (ev) => { for (const f of [...(ventanaEsc[ev.type] || [])]) f(ev); return !ev.defaultPrevented; };
  documento.addEventListener = (t, f) => { (documento.escuchas[t] ||= []).push(f); };
  ventana.scrollTo = () => {}; ventana.scrollBy = () => {}; ventana.scrollY = 0; ventana.scrollX = 0;
  ventana.innerWidth = 390; ventana.innerHeight = 800; ventana.devicePixelRatio = 2;
  ventana.matchMedia = (q) => ({ matches: /prefers-reduced-motion/.test(q), media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} });
  ventana.getComputedStyle = () => new Proxy({}, { get: (_, k) => (k === "getPropertyValue" ? () => "" : "") });
  ventana.requestAnimationFrame = () => 0; ventana.cancelAnimationFrame = () => {};
  ventana.requestIdleCallback = (f) => setTimeoutReal(f, 0);
  for (const nombre of ["IntersectionObserver", "ResizeObserver", "MutationObserver"]) ventana[nombre] = class { observe() {} unobserve() {} disconnect() {} takeRecords() { return []; } };
  ventana.CustomEvent = class { constructor(t, o = {}) { this.type = t; this.detail = o.detail; this.cancelable = !!o.cancelable; this.defaultPrevented = false; } preventDefault() { if (this.cancelable) this.defaultPrevented = true; } };
  ventana.Event = ventana.CustomEvent;
  ventana.Blob = class { constructor(p) { this.p = p; } };
  ventana.Image = class extends Nodo { constructor() { super("img"); } };
  ventana.FormData = class { constructor() { this.l = []; } append(k, v) { this.l.push([k, v]); } *[Symbol.iterator]() { yield* this.l; } };
  ventana.open = () => null;
  ventana.alert = () => {};
  ventana.confirm = () => true;
  ventana.PEDIDO_DATOS = null;
  // los timers de verdad solo para esperas cortas: lo que se repite cada segundos (sondeos, relojes) se queda quieto
  ventana.setTimeout = (f, ms = 0, ...a) => { if (ms >= 1000) return 0; const t = setTimeoutReal(() => { pendientes.delete(t); try { f(...a); } catch (e) { errores.push(`setTimeout: ${e && e.stack || e}`); } }, Math.min(ms, 5)); pendientes.add(t); return t; };
  ventana.clearTimeout = (t) => { pendientes.delete(t); clearTimeoutReal(t); };
  ventana.setInterval = () => 0; ventana.clearInterval = () => {};
  ventana.fetch = (url, o = {}) => buscar(String(url), o);
  console.error = (...a) => { errores.push("console.error: " + a.map((x) => (x && x.stack) || (typeof x === "object" ? JSON.stringify(x) : String(x))).join(" ")); };
  console.warn = () => {};
  console.info = () => {};
}

function buscar(url, o) {
  const p = new URL(url, "https://ahilallevas.test/").pathname + new URL(url, "https://ahilallevas.test/").search;
  const metodo = (o.method || "GET").toUpperCase();
  const r = metodo === "GET" ? (entradaActual.respuestas[p] ?? entradaActual.respuestas[p.split("?")[0]]) : undefined;
  const hecho = (cuerpo, ok = true, status = 200) => Promise.resolve({ ok, status, url, headers: { get: () => "application/json" }, json: async () => cuerpo, text: async () => JSON.stringify(cuerpo), clone() { return this; } });
  if (r !== undefined) return hecho(r);
  if (metodo === "GET" && p.startsWith("/i18n/")) return hecho(entradaActual.i18n[p.includes("/en") ? "en" : "es"]);
  if (metodo !== "GET") { posts.add(`${metodo} ${p.split("?")[0]}`); return hecho({}); }   // avisos que el sitio manda solo («visto», «leído»): se anotan
  faltan.push(p);
  return hecho({}, false, 404);
}

let entradaActual = null;
const pausa = () => new Promise((ok) => setTimeoutReal(ok, 0));
async function asentar(vueltas = 12) { for (let i = 0; i < vueltas; i++) await pausa(); }

async function main() {
  const entrada = JSON.parse(fs.readFileSync(0, "utf8"));
  entradaActual = entrada;
  armarPagina();
  sembrarGlobales(entrada);
  process.on("unhandledRejection", (e) => errores.push(`promesa rota: ${e && e.stack || e}`));
  process.on("uncaughtException", (e) => errores.push(`excepción: ${e && e.stack || e}`));
  locacion.hash = entrada.rutas[0] || "";
  for (const s of ["pronto.js", "tema.js", ...(fs.readFileSync(path.join(SITE, "index.html"), "utf8").match(/<script src="[^"]+"><\/script>/g) || [])
    .map((x) => x.match(/src="([^"]+)"/)[1]).filter((x) => !["pronto.js", "errores.js", "tema.js"].includes(x))]) {
    try { correrScript(s); } catch (e) { errores.push(`script ${s}: ${e && e.stack || e}`); }
  }
  await asentar(40);
  const pantallas = [];
  for (const ruta of entrada.rutas) {
    const antes = errores.length;
    locacion.hash = ruta;
    ventanaEsc.hashchange && [...ventanaEsc.hashchange].forEach((f) => { try { f(evento("hashchange")); } catch (e) { errores.push(`hashchange ${ruta}: ${e && e.stack || e}`); } });
    await asentar(40);
    const vistas = (documento.getElementById("app") || documento).children.filter((n) => n.tag === "section" && !n.hidden);
    pantallas.push({ ruta, visibles: vistas.map((v) => v.id), texto: vistas.map((v) => v.textContent.length), muestra: vistas.map((v) => v.textContent.slice(0, 160)), hay: Object.fromEntries(Object.entries((entrada.espera || {})[ruta] || {}).map(([k, sel]) => [k, vistas.some((v) => v.querySelector(sel) !== null)])), errores: errores.slice(antes),
      cuenta: Object.fromEntries(Object.entries((entrada.cuenta || {})[ruta] || {}).map(([k, sel]) => [k, documento.querySelectorAll(sel).length])),
      hayNo: Object.fromEntries(Object.entries((entrada.esperaNo || {})[ruta] || {}).map(([k, sel]) => [k, vistas.some((v) => v.querySelector(sel) !== null)])),
      hash: locacion.hash, barra: documento.querySelectorAll("#tabs [data-tab]").map((a) => a.dataset.tab),
      segmento: (() => { const c = documento.getElementById("entreno-seg"); return !c || c.hidden ? [] : c.querySelectorAll("button").map((b) => `${b.dataset.id}${b.getAttribute("aria-selected") === "true" ? "*" : ""}`); })() });
  }
  // `guion`: the body of an async function that taps around the painted site; what it returns comes back as `guion`
  let guion = null;
  if (entrada.guion) {
    globalThis.asentar = asentar;
    try { guion = await vm.runInThisContext(`(async () => {${entrada.guion}})()`); } catch (e) { errores.push(`guion: ${e && e.stack || e}`); }
  }
  const app = documento.getElementById("app");
  console.log(JSON.stringify({ guion, errores, faltan: [...new Set(faltan)], posts: [...posts], pantallas, appOculta: !!(app && app.hidden), irA: locacion.irA || null }));
  process.exit(0);
}
main().catch((e) => { console.log(JSON.stringify({ errores: [`main: ${e && e.stack || e}`], faltan: [], pantallas: [] })); process.exit(0); });
