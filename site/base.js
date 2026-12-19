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
  return vars ? t.replace(/\{(\w+)\}/g, (m, k) => (vars[k] === undefined ? m : vars[k])) : t;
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
    paceLabel: () => `/${unit()}`,
    speedLabel: () => (mi() ? "mph" : "km/h"),
  };
})();

function parseFecha(iso) {
  // "YYYY-MM-DD" como fecha local, sin saltos por zona horaria
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d);
}
