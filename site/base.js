// Utilidades compartidas (sitio, catálogo de diseño y gráficas). Se carga antes que todo lo demás.
/* Idioma: los textos viven en i18n/<idioma>.json (los escribe el build desde i18n/*.yaml). T("<clave>", {var}) los pinta (claves sitio.*). */
const IDIOMAS = ["es", "en"];
let IDIOMA = "es";
let TEXTOS = {};
const MESES = [];      // se llenan en cargarIdioma (T("sitio.meses"))
const DIAS_LARGO = []; // idem (T("sitio.dias"))

/* Lo mínimo para la pantalla de error cuando no hay ningún catálogo (sin él se verían las claves). Igual que en i18n/*.yaml (lo vigila una prueba). */
const TEXTOS_ERROR = {
  es: { "sitio.ds.error_t": "No pudimos cargar tus datos", "sitio.ds.reintentar": "Volver a intentar", "sitio.ds.detalle": "Detalle" },
  en: { "sitio.ds.error_t": "We couldn't load your data", "sitio.ds.reintentar": "Try again", "sitio.ds.detalle": "Details" },
};

function T(clave, vars) {
  let t = TEXTOS[clave];
  if (t === undefined) t = clave;
  if (t.includes("{u}") && !(vars && vars.u !== undefined)) t = t.replace(/\{u\}/g, U.label());   // a distance text: the person's unit
  return vars ? t.replace(/\{(\w+)\}/g, (m, k) => (vars[k] === undefined ? m : vars[k])) : t;
}
/* ---- Acciones que hablan con el servidor: espera visible, un solo toque a la vez y un resultado claro ----
   fetchRed(url, opts): fetch con tiempo límite (~15 s); si no hay respuesta lanza un Error con `tipo` ("offline" | "timeout" | "red") y el texto ya traducido.
   textoFallo(tipo, status, mensaje): el texto para la persona (offline, timeout, server error o el mensaje del servidor).
   accion(boton, hacer, {exito, clave, alFallar}): pone el botón en espera, bloquea toques repetidos, y avisa el éxito o el motivo del fallo. */
const ESPERA_RED_MS = 15000;
/** Classifies a failure. `err` = exception from fetch (or null), `status` = HTTP status (or 0), `enLinea` = navigator.onLine, `mensaje` = text the server sent. -> { tipo, texto } */
function clasificarFallo({ err = null, status = 0, enLinea = true, mensaje = "" } = {}) {
  if (err && err.tipo) return { tipo: err.tipo, texto: err.message };
  if (err) {
    const tipo = enLinea === false ? "offline" : err.name === "AbortError" || err.name === "TimeoutError" ? "timeout" : "red";
    return { tipo, texto: textoFallo(tipo, 0, "") };
  }
  const tipo = status >= 500 ? "servidor" : "mensaje";
  return { tipo, texto: textoFallo(tipo, status, mensaje) };
}
function textoFallo(tipo, status, mensaje) {
  if (tipo === "offline") return T("sitio.red.offline");
  if (tipo === "timeout") return T("sitio.red.timeout");
  if (tipo === "red") return T("sitio.red.red");
  if (tipo === "servidor") return T("sitio.red.servidor", { codigo: String(status || "") });
  return mensaje || T("sitio.red.fallo", { codigo: String(status || "") });
}
async function fetchRed(url, opts = {}, ms = ESPERA_RED_MS) {
  if (typeof navigator !== "undefined" && navigator.onLine === false) { const e = new Error(textoFallo("offline")); e.tipo = "offline"; throw e; }
  const ctl = typeof AbortController === "function" ? new AbortController() : null;
  const reloj = ctl ? setTimeout(() => ctl.abort(), ms) : null;
  try {
    return await fetch(url, ctl ? { ...opts, signal: ctl.signal } : opts);
  } catch (err) {
    const c = clasificarFallo({ err, enLinea: typeof navigator === "undefined" ? true : navigator.onLine });
    const e = new Error(c.texto); e.tipo = c.tipo; throw e;
  } finally { if (reloj) clearTimeout(reloj); }
}
/** The text the server sent in a failed response ({error|texto|mensaje}), "" if none. Reads a clone: the body stays available. */
async function mensajeDe(resp) {
  try { const j = await (typeof resp.clone === "function" ? resp.clone() : resp).json(); return String((j && (j.error || j.texto || j.mensaje)) || ""); } catch (e) { return ""; }
}
/** The Error to throw for a failed (not ok) response: `message` = what to tell the person (server text, or "server error"), plus `status` and `tipo`. */
async function falloHttp(resp) {
  const c = clasificarFallo({ status: resp.status, mensaje: await mensajeDe(resp) });
  const e = new Error(c.texto);
  e.status = resp.status; e.tipo = c.tipo;
  return e;
}
/** The text to show for a caught error: its own (offline, timeout, server) when it has a `tipo`, else the screen's generic text `clave`. */
const textoError = (e, clave) => (e && e.tipo && e.message ? e.message : T(clave));
/** Removes `el` after its leave animation (class `saliendo`); with no animation running (reduced motion, no CSS) it goes at once. */
function retirarSuave(el) {
  if (el.classList) el.classList.add("saliendo");
  const animaciones = typeof el.getAnimations === "function" ? el.getAnimations() : [];
  if (!animaciones.length) {
    el.remove();
    return;
  }
  Promise.allSettled(animaciones.map((a) => a.finished)).then(() => el.remove());
}
/** Short message at the bottom of the screen (role=alert for failures). Replaces the previous one. */
function avisarAccion(texto, malo) {
  if (typeof document === "undefined" || !document.body) return;
  const viejo = document.getElementById("toast-accion");
  if (viejo) {
    viejo.removeAttribute("id");
    retirarSuave(viejo);
  }
  const el = document.createElement("div");
  el.id = "toast-accion";
  el.className = `toast ${malo ? "malo" : "bien"}`;
  el.setAttribute("role", malo ? "alert" : "status");
  el.textContent = texto;
  document.body.append(el);
  if (!malo) vibrarApp("listo");
  setTimeout(() => retirarSuave(el), malo ? 6000 : 2500);
}
const ACCIONES_EN_VUELO = new Set();
/** Runs `hacer()` (returns a Response, or anything else = success) with the button busy and repeat taps ignored.
 *  Returns { ok, resp, json, tipo, texto } and never throws. Failures show a message unless `alFallar(res)` returns true (the caller shows its own).
 *  `exito` = text shown after success when nothing else visible changes. `clave` blocks repeats when there is no button. */
async function accion(boton, hacer, { exito = "", clave = null, alFallar = null } = {}) {
  const k = clave || boton;
  if (k && ACCIONES_EN_VUELO.has(k)) return { ok: false, tipo: "ocupado", texto: "" };
  if (k) ACCIONES_EN_VUELO.add(k);
  const antes = boton ? !!boton.disabled : false;
  if (boton) { boton.classList.add("en-espera"); boton.disabled = true; boton.setAttribute("aria-busy", "true"); }
  let res;
  try {
    const r = await hacer();
    if (r && typeof r === "object" && typeof r.ok === "boolean") {
      if (r.ok) {
        let json = null;
        try { json = await (typeof r.clone === "function" ? r.clone() : r).json(); } catch (e) { /* sin cuerpo JSON */ }
        res = { ok: true, resp: r, json };
      } else {
        const c = clasificarFallo({ status: r.status, mensaje: await mensajeDe(r) });
        res = { ok: false, resp: r, ...c };
      }
    } else res = { ok: true, resp: null, json: r };
  } catch (err) {
    res = { ok: false, resp: null, ...clasificarFallo({ err, enLinea: typeof navigator === "undefined" ? true : navigator.onLine }) };
  } finally {
    if (k) ACCIONES_EN_VUELO.delete(k);
    if (boton) { boton.classList.remove("en-espera"); boton.disabled = antes; boton.removeAttribute("aria-busy"); }
  }
  if (!res.ok) { if (!(alFallar && alFallar(res) === true)) avisarAccion(res.texto, true); }
  else if (exito) avisarAccion(exito, false);
  return res;
}
/** "en-US" → "en"; lo que no tengamos → "es". */
function idiomaDe(pref) {
  const b = String(pref || "").slice(0, 2).toLowerCase();
  return IDIOMAS.includes(b) ? b : "es";
}
/** Idioma a usar antes de tener data.json: el último que se vio en este equipo, o el del navegador. */
function idiomaInicial() {
  try { const g = localStorage.getItem("idioma"); if (g) return idiomaDe(g); } catch (e) {}
  return idiomaDe(navigator.language);   // solo antes de tener data.json (pantalla de carga)
}
const ESPERAS_TEXTOS = [0, 400, 1200];   // ms antes de cada intento
/** El catálogo de un idioma: de la red (con reintentos) o, si no llega, la última copia de este teléfono (no se borra al cambiar de versión). null si no hay. */
async function traerTextos(idioma) {
  const llave = `textos-${idioma}`;
  for (const ms of ESPERAS_TEXTOS) {
    if (ms) await new Promise((sigue) => setTimeout(sigue, ms));
    try {
      const r = await fetch(`${window.RUTA_I18N || ""}i18n/${idioma}.json`);   // RUTA_I18N = "/" en las páginas de la web que no cuelgan de la raíz
      if (!r.ok) continue;
      const textos = await r.json();
      try { localStorage.setItem(llave, JSON.stringify(textos)); } catch (e) {}
      return textos;
    } catch (e) {}
  }
  try { return JSON.parse(localStorage.getItem(llave)); } catch (e) { return null; }
}
/** Pone el idioma. Si no hay textos (ni copia) no cambia nada y devuelve false: quien llama no debe pintar claves. */
async function cargarIdioma(idioma) {
  idioma = idiomaDe(idioma);
  const textos = await traerTextos(idioma);
  if (!textos) return false;
  TEXTOS = textos;
  IDIOMA = idioma;
  document.documentElement.lang = idioma;
  MESES.splice(0, MESES.length, ...T("sitio.meses").split(","));
  DIAS_LARGO.splice(0, DIAS_LARGO.length, ...T("sitio.dias").split(","));
  try { localStorage.setItem("idioma", idioma); } catch (e) {}
  return true;
}
/** Inside the native app only: tells it the account's language (docs/CONTRATO_APP.md §2). No-op in plain Chrome/PWA. */
function avisarIdiomaApp(idioma) {
  try { if (window.AhiApp && window.AhiApp.idioma) window.AhiApp.idioma(idioma); } catch (e) {}
}
/** Inside the native app only: tells it the web's theme, "light" | "dark" (docs/CONTRATO_APP.md §2). No-op in plain Chrome/PWA. */
function avisarTemaApp(tema) {
  try { if (window.AhiApp && window.AhiApp.tema) window.AhiApp.tema(tema); } catch (e) {}
}
/** Inside the native app only: a short haptic pulse, kind "toque" | "listo" | "festejo" (docs/CONTRATO_APP.md §2).
 *  No-op in plain Chrome/PWA and in apps older than 1.1.0 (no `vibra`); never throws. */
function vibrarApp(tipo) {
  try { if (window.AhiApp && typeof window.AhiApp.vibra === "function") window.AhiApp.vibra(tipo); } catch (e) {}
}
/** Plural simple: Tn("sitio.corrida", 3) usa sitio.corrida_1 o sitio.corrida_n con {n}. */
const Tn = (base, n, vars) => T(`${base}_${n === 1 ? "1" : "n"}`, { n, ...(vars || {}) });
const LOCALES = { es: "es-MX", en: "en-US" };
const NS = "http://www.w3.org/2000/svg";

function h(tag, attrs, ...hijos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const hijo of hijos.flat()) {
    if (hijo === null || hijo === undefined || hijo === false) continue;
    el.append(hijo.nodeType ? hijo : document.createTextNode(String(hijo)));
  }
  return el;
}

/** Elemento SVG: sv("rect", {x: 1}, hijos…). Los atributos nulos se omiten. */
function sv(tag, attrs, ...hijos) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) if (v !== null && v !== undefined) el.setAttribute(k, v);
  for (const hijo of hijos.flat()) if (hijo) el.append(hijo.nodeType ? hijo : document.createTextNode(String(hijo)));
  return el;
}

const fmt = (n, d = 1) => (n === null || n === undefined ? "—" : Number(n).toLocaleString(LOCALES[IDIOMA] || "es-MX", { maximumFractionDigits: d }));

/** Joins sentences for a screen reader or a label: a sentence that already ends in «.», «!» or «?» gets no extra period («¡Llegaste!.»). */
const frases = (partes) => partes.filter(Boolean).map((p) => String(p).trim()).filter(Boolean)
  .map((p, i, todas) => (i === todas.length - 1 || /[.!?…]$/.test(p) ? p : `${p}.`)).join(" ");

/** Distance and pace units (km or miles). Python decides (`ui.distancia`); numbers in data.json stay metric and only get converted here
 *  to paint. With "km" every helper returns its input untouched, so km accounts see exactly what they always saw. */
const U = (() => {
  const KM_PER_MI = 1.609344;
  const unit = () => ((typeof datos !== "undefined" && datos && datos.ui && datos.ui.distancia) === "mi" ? "mi" : "km");   // `datos` (app.js) is not there in the design catalog
  const mi = () => unit() === "mi";
  return {
    unit, mi,
    /** Kilometers -> the person's unit; `dec` rounds only when converting. */
    dist: (km, dec) => (km === null || km === undefined || !mi() ? km : dec === undefined ? km / KM_PER_MI : Math.round((km / KM_PER_MI) * 10 ** dec) / 10 ** dec),
    /** Seconds per km -> seconds per unit. */
    pace: (s) => (s === null || s === undefined || !mi() ? s : s * KM_PER_MI),
    /** Km/h -> the person's unit per hour. */
    speed: (kmh) => (kmh === null || kmh === undefined || !mi() ? kmh : kmh / KM_PER_MI),
    label: () => unit(),
    /** A distance as text, the same everywhere: whole from 10 on (36), one decimal below (9.4); in the person's unit. */
    cuanto: (km) => {
      const valor = km === null || km === undefined || !mi() ? km : km / KM_PER_MI;
      const r = Math.abs(valor) >= 10 ? Math.round(valor) : Math.round(valor * 10) / 10;
      return fmt(r, r % 1 ? 1 : 0);
    },
    /** A trip total as text: whole km (50), a decimal in miles (31.1). */
    total: (km) => fmt(km === null || km === undefined || !mi() ? km : Math.round((km / KM_PER_MI) * 10) / 10, mi() ? 1 : 0),
    paceLabel: () => `/${unit()}`,
    speedLabel: () => (mi() ? "mph" : "km/h"),
  };
})();

/** Like T, for texts that carry a converted distance: with miles it reads the `<key>_mi` text (the label says «mi», not «km»). */
const Tm = (clave, vars) => T(U.mi() ? `${clave}_mi` : clave, vars);
/** «Tu corrida más larga hasta hoy: 8.2 km» from `{tipo, km}` (Python decided it is the longest ever). */
const textoMasLarga = (m) => {
  const clave = m.tipo === "caminata" ? "sitio.mas_larga.caminata" : "sitio.mas_larga.corrida";
  return Tm(clave, { km: fmt(U.dist(m.km)) });
};

function parseFecha(iso) {
  // "YYYY-MM-DD" como fecha local, sin saltos por zona horaria
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d);
}
