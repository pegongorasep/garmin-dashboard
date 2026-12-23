// «Sleep and recovery»: the card on Entreno › Semana and its detail screen (#sueno). Python sends `sleep_card`; this file only paints it.

/** What is kept across repaints: the card open or closed, and the period of the detail screen. */
const SLEEP_VIEW = { open: false, days: 30 };
const SLEEP_SUMMARY = ["sleep", "hrv", "resting_hr"];   // the values of the card, in this order
const SLEEP_STAGES = ["deep", "light", "rem", "awake"];
const SLEEP_METRICS = ["sleep", "deep", "rem", "awake", "resting_hr", "hrv"];   // the chart cards of the detail screen, in this order
const SLEEP_IN_HOURS = ["sleep", "deep", "rem"];        // the chart draws these in hours, so its axis has round numbers
const SLEEP_PERIODS = [30, 120];                        // days; dots are drawn only on the shortest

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
  return { tone, text: T(`sitio.sueno.estado_${row.state}`) };
}

/** «Your normal: X to Y», or how many nights are still missing; null when there is nothing to say. */
function sleepNormal(row) {
  if (!row) return null;
  if (row.low != null && row.high != null) {
    return conNegritas(T("sitio.sueno.normal", { a: sleepValue(row.id, row.low), b: sleepValue(row.id, row.high) }));
  }
  const missing = row.missing_nights;
  return missing ? T(missing === 1 ? "sitio.sueno.falta_1" : "sitio.sueno.faltan", { n: missing }) : null;
}

/** A row of the expanded card: name, value, chip, the three-zone bar and the normal range. */
function sleepRowProps(row) {
  const name = T(`sitio.sueno.m.${row.id}`);
  const value = sleepValue(row.id, row.value);
  const state = sleepState(row);
  const bar = state && row.pos != null ? { pos: row.pos, tone: state.tone, label: `${name}: ${value}, ${state.text}` } : null;
  return { id: row.id, name, value, state, bar, normal: sleepNormal(row) };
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
    values: shown.map(sleepLineValue),
    stages,
    rows: shown.map(sleepRowProps),
    detail: { text: T("sitio.sueno.ver_detalle"), href: "#sueno" },
  });
}

// --- the detail screen (#sueno) ---

/** The chart of one metric and period: the person's normal range of that metric behind, and gaps where there is no data. */
function sleepChart(card, metric, days) {
  const { end } = card.history;
  const points = card.history.days[metric].slice(-days);
  const inHours = SLEEP_IN_HOURS.includes(metric);
  const scaled = (value) => (value == null || !inHours ? value : value / 60);
  const serie = points.map((value, i) => ({ fecha: sleepDaysBefore(end, points.length - 1 - i), y: scaled(value), raw: value }));
  const row = card.rows.find((r) => r.id === metric);
  const ranged = !!row && row.low != null && row.high != null;
  return {
    serie,
    alto: 130,
    banda: ranged ? serie.map(() => ({ lo: scaled(row.low), hi: scaled(row.high) })) : null,
    marcadores: days <= SLEEP_PERIODS[0],
    etiqueta: T(`sitio.sueno.m.${metric}`),
    fmtY: (v) => (inHours ? T("sitio.sueno.eje_h", { n: fmt(v, 1) }) : fmt(v, 0)),
    texto: (p) => `${fechaLarga(p.fecha)} · ${sleepValue(metric, p.raw)}`,
  };
}

/** The nights of the period, newest first; a day without sleep says so. */
function sleepNightRows(history, count) {
  const days = history.days;
  const at = (metric, i) => {
    const series = days[metric];
    return series ? series[series.length - 1 - i] : null;
  };
  return Array.from({ length: count }, (_, i) => {
    const sleep = at("sleep", i);
    const resting = at("resting_hr", i);
    const hrv = at("hrv", i);
    const stages = at("deep", i) == null ? null : SLEEP_STAGES.map((id) => ({ id, minutes: at(id, i) || 0 }));
    return {
      date: fechaLarga(sleepDaysBefore(history.end, i)),
      empty: sleep == null && resting == null && hrv == null,
      sleep: sleep == null ? T("sitio.sueno.sin_dato") : sleepShort(sleep),
      stages,
      resting: resting == null ? "" : String(resting),
      hrv: hrv == null ? "" : String(hrv),
    };
  });
}

/** The chart cards and the list of nights of the chosen period. */
function sleepPeriodCards(card, days) {
  const byId = Object.fromEntries(card.rows.map((row) => [row.id, row]));
  const metrics = SLEEP_METRICS.filter((id) => card.history.days[id]);
  const charts = metrics.map((id) => {
    const row = byId[id];
    const head = DS.sleepRow({ name: T(`sitio.sueno.m.${id}`), value: row ? sleepValue(id, row.value) : "",
      state: sleepState(row), normal: sleepNormal(row) });
    return DS.tarjeta({ clase: "ancha sl" }, head, h("div", { class: "sl-chart" }, DS.graficaLinea(sleepChart(card, id, days))));
  });
  const nights = DS.sleepNights({ rows: sleepNightRows(card.history, days), withHrv: !!card.history.days.hrv });
  return [...charts, DS.tarjeta({ clase: "ancha sl" }, h("h3", { class: "sl-label" }, T("sitio.sueno.noches")), nights)];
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
    opciones: SLEEP_PERIODS.map((days) => ({ id: days, texto: T("sitio.sueno.dias", { n: days }) })),
    onCambio: (days) => {
      SLEEP_VIEW.days = days;
      paint();
    } });
  paint();
  $("vista-sueno").replaceChildren(header, periods, h("p", { class: "nota sl-note ancha" }, T("sitio.sueno.nota")), body);
}
