// «Sleep and recovery»: the card on Entreno › Semana and its detail screen (#sueno). Python sends `sleep_card`; this file only paints it.

/** What is kept across repaints: the card open or closed, the window of the detail screen and where its charts are scrolled to. */
const SLEEP_VIEW = { open: false, days: 30, scroll: null };
const SLEEP_SUMMARY = ["sleep", "resting_hr", "hrv"];   // the values of the card, in this order
const SLEEP_STAGES = ["deep", "light", "rem", "awake"];
const SLEEP_METRICS = ["sleep", "deep", "rem", "awake", "resting_hr", "hrv"];   // the chart cards of the detail screen, in this order
const SLEEP_IN_HOURS = ["sleep", "deep", "rem"];        // the chart draws these in hours, so its axis has round numbers
const SLEEP_REACH = { 7: 60, 30: 120, 120: 365 };       // days seen at once -> days the charts scroll back
const SLEEP_DOTS_UP_TO = 30;                            // longer windows are a line only

const sleepDuration = (minutes) => (minutes < 60 ? T("sitio.min_n", { n: minutes }) : horasMin(minutes / 60));

/** Hours and minutes without the last «min», for the narrow places (the closed card and the list of nights). */
const sleepShort = (minutes) => (minutes < 60 ? String(minutes)
  : T("sitio.sueno.hm_corto", { h: Math.floor(minutes / 60), m: String(minutes % 60).padStart(2, "0") }));

function sleepValue(id, value) {
  if (id === "resting_hr") return `${value} ${T("sitio.lpm")}`;
  if (id === "hrv") return `${value} ms`;
  return sleepDuration(value);
}

/** ISO date `days` before `iso`. */
function sleepDaysBefore(iso, days) {
  const date = parseFecha(iso);
  date.setDate(date.getDate() - days);
  const two = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())}`;
}

/** The chip of a row: Python decides state, warn and good. Null without a range. */
function sleepState(row) {
  if (!row || !row.state) return null;
  const tone = row.warn ? "warn" : row.good ? "good" : "ok";
  const word = row.warn ? "atencion" : row.good ? "bien" : "normal";   // good or not, not only «alto»/«bajo»
  return { tone, text: T(`sitio.sueno.estado_${word}`) };
}

/** «Your normal: X to Y», or how many nights are still missing; null when there is nothing to say. */
function sleepNormal(row) {
  if (!row) return null;
  if (row.low != null && row.high != null) {
    return conNegritas(T("sitio.sueno.normal", { a: sleepValue(row.id, row.low), b: sleepValue(row.id, row.high) }));
  }
  const missing = row.show_missing === false ? 0 : row.missing_nights;   // Python: the same sentence is said once
  return missing ? T(missing === 1 ? "sitio.sueno.falta_1" : "sitio.sueno.faltan", { n: missing }) : null;
}

/** The «?» text of the short names (HRV, resting heart rate); null for the rest. */
function sleepInfo(id, name) {
  if (id !== "hrv" && id !== "resting_hr") return null;
  return { text: T(`sitio.sueno.info.${id}`), label: T("sitio.sueno.info_de", { nombre: name }) };
}

/** A row of the expanded card: name, value, chip, the three-zone bar and the normal range. */
function sleepRowProps(row) {
  const name = T(`sitio.sueno.m.${row.id}`);
  const value = sleepValue(row.id, row.value);
  const state = sleepState(row);
  const bar = state && row.pos != null ? { pos: row.pos, tone: state.tone, label: `${name}: ${value}, ${state.text}` } : null;
  return { id: row.id, name, value, state, bar, normal: sleepNormal(row), info: sleepInfo(row.id, name) };
}

/** A value of the one-line card: short text and the state dot. */
function sleepLineValue(row) {
  const state = sleepState(row);
  const label = row.id === "hrv" ? T("sitio.sueno.m.hrv") : row.id === "resting_hr" ? T("sitio.sueno.col_fc") : null;
  const value = row.id === "sleep" ? sleepShort(row.value) : String(row.value);
  return { id: row.id, label, value, tone: state ? state.tone : "", state: state ? state.text : null };
}

/** «Sleep and recovery», the first card of Entreno › Semana. Null = no card. */
function buildSleepCard(d) {
  const card = d.sleep_card;
  if (!card) return null;
  const title = T("sitio.sueno.t");
  if (card.missing) {
    // Only the native app can open the permissions; in a browser there is nothing to offer, so no card.
    const open = abrirReloj();
    if (!open) return null;
    const stopped = card.missing === "parado";
    return DS.sleepCard({ title, missing: {
      text: stopped ? T("sitio.sueno.parado", { n: card.nights }) : T("sitio.sueno.permiso"),
      button: DS.boton(T(stopped ? "sitio.reloj.revisar" : "sitio.sueno.permiso_b"), { variante: "sec", onclick: open }) } });
  }
  const byId = Object.fromEntries(card.rows.map((row) => [row.id, row]));
  const shown = SLEEP_SUMMARY.filter((id) => byId[id]).map((id) => byId[id]);
  const stages = card.stages ? SLEEP_STAGES.map((id) => ({ id, minutes: card.stages[id], name: T(`sitio.sueno.m.${id}`),
    value: sleepDuration(card.stages[id]) })) : null;
  return DS.sleepCard({
    title,
    view: SLEEP_VIEW,
    when: card.back ? fechaLarga(card.date) : T("sitio.sueno.anoche"),
    verdict: card.verdict ? T(`sitio.sueno.v.${card.verdict}`) : null,
    older: card.back ? T("sitio.sueno.ultima", { fecha: fechaLarga(card.date) }) : null,
    values: shown.map(sleepLineValue),
    stages,
    rows: shown.map(sleepRowProps),
    detail: { text: T("sitio.sueno.ver_detalle"), href: "#sueno" },
  });
}

// --- the detail screen (#sueno) ---

/** The chart of one metric and window: the person's normal range of that metric behind, and gaps where there is no data. */
function sleepChart(card, metric, days, group) {
  const { end } = card.history;
  const points = card.history.days[metric].slice(-SLEEP_REACH[days]);
  const inHours = SLEEP_IN_HOURS.includes(metric);
  const scaled = (value) => (value == null || !inHours ? value : value / 60);
  const serie = points.map((value, i) => ({ fecha: sleepDaysBefore(end, points.length - 1 - i), y: scaled(value), raw: value }));
  const row = card.rows.find((r) => r.id === metric);
  const ranged = !!row && row.low != null && row.high != null;
  return {
    serie,
    alto: 130,
    banda: ranged ? serie.map(() => ({ lo: scaled(row.low), hi: scaled(row.high) })) : null,
    marcadores: days <= SLEEP_DOTS_UP_TO,
    scroll: { factor: points.length / days, step: Math.round(days / 3), group },
    etiqueta: T(`sitio.sueno.m.${metric}`),
    fmtY: (v) => (inHours ? T("sitio.sueno.eje_h", { n: fmt(v, 1) }) : fmt(v, 0)),
    texto: (p) => `${fechaLarga(p.fecha)} · ${sleepValue(metric, p.raw)}`,
  };
}

/** The chart cards of the chosen window; their charts scroll together. */
function sleepPeriodCards(card, days) {
  const byId = Object.fromEntries(card.rows.map((row) => [row.id, row]));
  const metrics = SLEEP_METRICS.filter((id) => card.history.days[id]);
  SLEEP_VIEW.scroll = SLEEP_VIEW.scroll || scrollGroup();
  const charts = metrics.map((id) => {
    const row = byId[id];
    const head = DS.sleepRow({ name: T(`sitio.sueno.m.${id}`), value: row ? sleepValue(id, row.value) : "",
      state: sleepState(row), normal: sleepNormal(row), info: sleepInfo(id, T(`sitio.sueno.m.${id}`)) });
    const chart = DS.graficaLinea(sleepChart(card, id, days, SLEEP_VIEW.scroll));
    return DS.tarjeta({ clase: "ancha sl" }, head, h("div", { class: "sl-chart" }, chart));
  });
  return charts;
}

/** Builds #sueno. */
function renderSleepDetail(d) {
  const card = d.sleep_card;
  const header = h("div", { class: "ma-cab ancha" },
    h("a", { href: "#hoy" }, T("sitio.ma.volver")),
    h("h2", {}, T("sitio.sueno.t")));
  if (!card || card.missing) {
    $("vista-sueno").replaceChildren(header,
      DS.tarjeta({ clase: "ancha" }, DS.estadoVacio({ icono: null, titulo: T("sitio.sueno.vacio") })));
    return;
  }
  const body = h("div", { class: "sl-detail-body ancha" });
  const paint = () => body.replaceChildren(...sleepPeriodCards(card, SLEEP_VIEW.days));
  const periods = DS.segmento({ etiqueta: T("sitio.sueno.periodo"), modo: "grupo", clase: "sl-pills ancha", activo: SLEEP_VIEW.days,
    opciones: Object.keys(SLEEP_REACH).map((key) => ({ id: Number(key), texto: T("sitio.sueno.dias", { n: key }) })),
    onCambio: (days) => {
      SLEEP_VIEW.days = days;
      SLEEP_VIEW.scroll = null;   // another window starts at today again
      paint();
    } });
  paint();
  $("vista-sueno").replaceChildren(header, periods, h("p", { class: "nota sl-note ancha" }, T("sitio.sueno.nota")), body);
}
