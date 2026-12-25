// --- semanas navegables: selector, esta semana, calendario ---

let semIdx = null;           // índice en d.semanas_hoy de la semana elegida
let semInicial = 0;          // desplazamiento pedido por #hoy?sem=+1 (solo se lee al arrancar)

function leerSemanaInicial() {
  const m = location.hash.match(/[?&]sem=([+-]?\d+)/);
  semInicial = m ? parseInt(m[1], 10) : 0;
  if (/[?&]carrera\b/.test(location.hash)) abrirCarrera = true;   // para capturas: #progreso?carrera abre la carrera más nueva
}

const semanasHoy = (d) => d.semanas_hoy || [];

function rangoSemana(s) {
  const a = parseFecha(s.inicio), b = parseFecha(s.fin);
  return a.getMonth() === b.getMonth()
    ? `${a.getDate()}–${b.getDate()} ${MESES[b.getMonth()]}`
    : `${a.getDate()} ${MESES[a.getMonth()]}–${b.getDate()} ${MESES[b.getMonth()]}`;
}

function etiquetaSelector(d, s) {
  if (s.antes_plan) return T("sitio.sel.antes", { r: rangoSemana(s) });
  const total = (d.plan || {}).largo || 0;
  return s.n !== null && s.n !== undefined
    ? (total ? T("sitio.sel.semana_de", { n: s.n, t: total, r: rangoSemana(s) }) : T("sitio.sel.semana", { n: s.n, r: rangoSemana(s) })) + (s.kind ? ` · ${tipoSemana(s.kind)}` : "")
    : T("sitio.sel.del", { r: rangoSemana(s) });
}

function selectorSemana(d) {
  const sems = semanasHoy(d), s = sems[semIdx];
  const mover = (delta) => () => { semIdx = Math.min(Math.max(semIdx + delta, 0), sems.length - 1); pintarSemana(d); };
  const hoyIdx = d.semana_hoy_idx ?? 0;
  return h("div", { class: "selector ancha" },
    DS.selectorSemana({ texto: etiquetaSelector(d, s), sinAnterior: semIdx <= 0, sinSiguiente: semIdx >= sems.length - 1, onAnterior: mover(-1), onSiguiente: mover(1) }),
    s.antes_plan ? h("p", { class: "nota" }, T("sitio.sel.antes_x")) : null,   // what the week before the plan is for, in one line
    semIdx !== hoyIdx ? DS.boton(T("sitio.sel.volver"), { variante: "texto", chico: true, onclick: () => { semIdx = hoyIdx; pintarSemana(d); } }) : null);
}

function tituloSemana(d, s) {
  if (s.estado === "actual") return T("sitio.tit.actual");
  return s.estado === "pasada" && s.inicio === (d.hoy.semana_pasada || {}).inicio ? T("sitio.tit.pasada") : T("sitio.tit.esa");
}

function comparacion(s) {
  const a = s.anterior, st = s.stats;
  if (!a || s.estado === "futura") return null;
  // nothing to compare: «sin corridas» about ANOTHER week reads as a contradiction next to this week's list
  if (!a.minutos && !a.km) return null;
  const previa = T(s.estado === "actual" ? "sitio.cmp.pasada" : "sitio.cmp.anterior");
  const total = T("sitio.cmp.total", { p: previa, m: fmt(a.minutos, 0), k: fmt(U.dist(a.km)) });
  // Solo se compara cuando esta semana ya la superó; a media semana una flecha ▼ asusta sin razón.
  if ((st.minutos || 0) < a.minutos) return total;
  const dm = Math.round(st.minutos - a.minutos), dk = Math.round((U.dist(st.km || 0) - U.dist(a.km)) * 10) / 10;
  return T("sitio.cmp.supero", { t: total, a: flecha(dm, T("sitio.min_n", { n: Math.abs(dm) })), b: flecha(dk, Tm("sitio.km_n", { n: fmt(Math.abs(dk)) })) });
}

const flecha = (delta, texto) => `${delta > 0 ? "▲" : delta < 0 ? "▼" : "="} ${texto}`;

/** El anillo de minutos de una semana contra el plan (Hoy, y Plan recién guardado). */
function anilloSemanaPlan(s) {
  const p = s.plan, min = (s.stats || {}).minutos || 0, pct = p.min_pct != null ? p.min_pct : 0;
  return DS.anilloPlan({ pct, titulo: `${fmt(min, 0)} / ${fmt(p.plan_min, 0)} min · ${pct} %`,
    texto: T("sitio.plan.hechas", { h: p.hechas, t: p.total, inc: p.incompletas ? ` · ${Tn("sitio.incompleta", p.incompletas)}` : "" }),
    etiqueta: T("sitio.plan.min_de", { a: fmt(min, 0), b: fmt(p.plan_min, 0) }) });
}

function tarjetaEstaSemana(d, s) {
  const st = s.stats || {};
  const c = DS.tarjeta({ titulo: tituloSemana(d, s), clase: "ancha" }, lineaSemana(st, s.estado === "futura" ? T("sitio.aun_no") : textoSinActividad()), intensidadCompacta(s));
  if (s.plan_empieza) {   // antes del plan: la semana de hoy liga a la semana 1
    const e = s.plan_empieza;
    c.append(h("p", { class: "nota" }, `${e.texto} · `, DS.boton(T("sitio.sel.ver_s1"), { variante: "texto", chico: true, onclick: () => { semIdx = e.idx; pintarSemana(d); } })));
  }
  const p = s.plan;
  if (p) {
    if (p.faltan) c.append(h("p", { class: "nota" }, p.faltan));
    if (p.faltaron) c.append(h("p", { class: "nota" }, p.faltaron));
    if (p.aviso_carga) c.append(h("p", { class: "nota" }, p.aviso_carga));
    if (s.estado === "futura") c.append(h("p", { class: "nota" }, T("sitio.plan.futura", { t: p.total, m: fmt(p.plan_min, 0) })));
    else c.append(anilloSemanaPlan(s));
  }
  const comp = comparacion(s);
  if (comp) c.append(h("p", { class: "nota" }, comp));
  c.append(calendarioSemana(d, s));
  c.append(glosarioSemana());
  return c;
}

/** One collapsed «¿Qué significa?» at the bottom of the Semana card: the plan words a beginner meets.
 *  Closed by default, so nothing changes height until it is opened. */
function glosarioSemana() {
  const conFc = ui().tiene_fc !== false;   // Python: false when no activity has heart rate (the zone and lpm lines would mean nothing)
  // without heart rate «Z2» still names every easy session: it is explained by feel, and only the lpm line goes
  const terminos = [conFc ? "z2" : "z2_sin", "calidad", "descarga", "lpm", "carga"].filter((t) => conFc || t !== "lpm");
  const lineas = terminos.map((t) => h("p", { class: "nota" }, T(`sitio.glos.${t}`)));
  return DS.desplegable({ titulo: T("sitio.glos.titulo"), liga: true }, ...lineas);
}

const diaTexto = (x) => {
  const partes = [];
  if (x.corrida && x.corrida.estado === "pausa") {
    partes.push(T("sitio.dia.de_pausa", { k: T("sitio.dia.corrida"), m: fmt(x.corrida.minutos, 0) }));
  } else if (x.corrida) partes.push(T("sitio.dia.de", { k: T(x.corrida.carrera ? "sitio.dia.carrera" : "sitio.dia.corrida"), m: fmt(x.corrida.minutos, 0), s: x.corrida.sesion_nombre, e: ["hecha", "incompleta", "extra"].includes(x.corrida.estado) ? T(`sitio.dia.${x.corrida.estado}`) : x.corrida.estado }));
  if (x.corridas_n > 1) partes.push(T("sitio.dia.corridas", { n: x.corridas_n }));
  for (const cf of x.otras || []) {
    partes.push(`${categoria(cf.cat).nombre}${cf.minutos ? ` ${T("sitio.min_n", { n: fmt(cf.minutos, 0) })}` : ""}${cf.esfuerzo != null ? T("sitio.dia.esfuerzo", { v: fmt(cf.esfuerzo, 1) }) : ""}${cf.rpe != null ? T("sitio.dia.rpe", { v: fmt(cf.rpe, 0) }) : ""}`);
  }
  return `${fechaCorta(x.fecha)}: ${partes.length ? partes.join("; ") : T("sitio.dia.sin")}`;
};

/** Varias sesiones en un día: una fila reservada de íconos chicos (máx. 3) y «+n» si hay más; el alto de la celda no cambia. */
const MAX_MARCAS_DIA = 3;
function marcasVarias(marcas) {
  if (marcas.length < 2) return marcas;
  const extra = marcas.length - MAX_MARCAS_DIA;
  return [h("span", { class: "cf-varias" }, ...marcas.slice(0, MAX_MARCAS_DIA), extra > 0 ? h("span", { class: "cf-mas" }, `+${extra}`) : null)];
}

function diaCalendario(x, hoyIso, seleccionado, alTocar) {
  const varias = ui().categorias.length > 1;   // con una sola categoría no hace falta distinguir por color
  const marcaCat = (cat, cfTxt) => {
    const c = categoria(cat);
    return h("span", { class: `cf${varias ? ` cat ${c.clase}` : ""}`, title: c.nombre }, DS.ico(c.icono), cfTxt ? h("span", {}, cfTxt) : null);
  };
  let marca = [];
  if (x.corrida) {
    const cls = x.corrida.estado === "hecha" ? "" : x.corrida.estado === "incompleta" ? " incompleta" : " extra";
    marca = [h("span", { class: `circ${cls}${x.corrida.carrera ? " carrera" : ""}`, "aria-hidden": "true" }, parseFecha(x.fecha).getDate()),
      h("span", { class: "sn" }, DS.ico(x.corrida.icono || (x.corrida.carrera ? "medalla" : "correr")), h("span", {}, `${fmt(x.corrida.minutos, 0)}' ${x.corrida.sesion_nombre}` + (x.corridas_n > 1 ? ` +${x.corridas_n - 1}` : ""))),
      x.corrida.carrera ? h("span", { class: "sn-carrera" }, T("sitio.dia.carrera")) : null];
  }
  const otras = x.otras || [];
  const cfMarca = otras.length === 1 ? [marcaCat(otras[0].cat, otras[0].esfuerzo != null ? fmt(otras[0].esfuerzo, 1) : null)] : marcasVarias(otras.map((cf) => marcaCat(cf.cat, null)));
  return DS.diaCal({ nombre: x.dia_semana, numero: parseFecha(x.fecha).getDate(), hoy: x.fecha === hoyIso, titulo: diaTexto(x), numeroEnMarca: marca.length > 0, hijos: [...marca, ...cfMarca], seleccionado, alTocar });
}

/** ⋯ al fondo del detalle de una corrida: «Marcar / Quitar como carrera». Solo si Python mandó `ref` (la corrida) y `ui.carrera_url`
 *  (puede editar). Se llama con la fecha de la corrida: su nombre accesible dice cuál es; marcarla (cambia el plan y el chat)
 *  pregunta una vez, quitarla no. Al guardar se recarga para que todo (Progreso, calendario) se repinte con lo nuevo. */
function menuCarrera(a, fecha) {
  const url = ui().carrera_url, csrf = $("app").dataset.csrf;
  if (!url || !csrf || !a.ref) return null;
  const cuanto = a.km != null ? `${fmt(U.dist(a.km))} ${U.label()}` : `${fmt(a.minutos, 0)} min`;
  const cual = { fecha: fecha ? fechaCorta(fecha) : "", km: cuanto };
  const mandar = async () => {
    const res = await accion(boton, () => fetchRed(url, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ csrf, ref: a.ref, valor: a.carrera ? "no" : "si" }) }));
    if (res.ok) location.reload();
  };
  const preguntar = () => {
    const si = DS.boton(T("sitio.act.marcar_carrera"), { onclick: () => { dialogo.close(); mandar(); } });
    const no = DS.boton(T("sitio.ds.cancelar"), { variante: "sec", onclick: () => dialogo.close() });
    const cuerpo = [h("p", {}, T("sitio.act.carrera_confirma_x")), h("div", { class: "botones" }, si, no)];
    const dialogo = grupoDialogo(T("sitio.act.carrera_confirma", cual), cuerpo);
  };
  const boton = DS.boton(T(a.carrera ? "sitio.act.quitar_carrera" : "sitio.act.marcar_carrera"), {
    variante: "sec",
    chico: true,
    "aria-label": T(a.carrera ? "sitio.act.quitar_carrera_de" : "sitio.act.marcar_carrera_de", cual),
    onclick: () => (a.carrera ? mandar() : preguntar()),
  });
  return h("details", { class: "act-mas" }, h("summary", { "aria-label": T("sitio.act.mas_de", cual) }, "⋯"), boton);
}

/** El detalle de una actividad (todo viene calculado de Python; lo que falta no se pinta). */
function detalleActividad(dt, a, fecha) {
  const tile = (k, valor, unidad) => (valor == null ? null : DS.tile({ k: T(`sitio.act.${k}`), valor, unidad }));
  const nado = dt.ritmo_unidad === "100 m";   // swimming pace is per 100 m: not converted
  const ritmo = dt.ritmo_s != null ? (nado ? tile("ritmo", mmss(dt.ritmo_s), `/${dt.ritmo_unidad}`) : tile("ritmo", mmss(U.pace(dt.ritmo_s)), U.paceLabel())) : tile("vel", dt.vel_kmh != null ? fmt(U.speed(dt.vel_kmh), 1) : null, U.speedLabel());
  const tiles = [tile("duracion", fmt(dt.duracion_min, 0), T("sitio.sl.min")), tile("dist", dt.km != null ? fmt(U.dist(dt.km)) : null, U.label()), ritmo,
    tile("fc", dt.fc_prom != null ? fmt(dt.fc_prom, 0) : null, T("sitio.lpm")), tile("fcmax", dt.fc_max != null ? fmt(dt.fc_max, 0) : null, T("sitio.lpm")),
    tile("kcal", dt.kcal != null ? fmt(dt.kcal, 0) : null, "kcal"), tile("desnivel", dt.desnivel_m != null ? fmt(dt.desnivel_m, 0) : null, "m"),
    tile("cadencia", dt.cadencia != null ? fmt(dt.cadencia, 0) : null, T("sitio.act.ppm"))].filter(Boolean);
  const te = dt.te_aerobico != null || dt.te_anaerobico != null
    ? h("p", {}, T("sitio.act.te", { a: dt.te_aerobico != null ? fmt(dt.te_aerobico, 1) : "—", n: dt.te_anaerobico != null ? fmt(dt.te_anaerobico, 1) : "—" }) + (dt.te_etiqueta ? ` · ${dt.te_etiqueta}` : "")) : null;
  const pulso = dt.pulso ? h("p", { class: "nota" }, T("sitio.act.pulso", { p: T(dt.pulso === "banda" ? "sitio.act.pulso_banda" : "sitio.act.pulso_muneca") })
    + (dt.pulso === "muñeca" && dt.ritmo_s != null ? ` · ${T("sitio.act.sin_deriva")}` : "")) : null;
  const partes = (a.partes || []).length > 1 ? h("p", { class: "nota" }, T("sitio.act.partes", { n: a.partes.length, l: a.partes.map((p) => `${p.nombre} ${fmt(p.minutos, 0)}′`).join(" · ") })) : null;
  return h("div", { class: "act-cuerpo" }, partes, DS.tiles({ etiqueta: a.nombre, clase: "act-tiles" }, ...tiles), pulso,
    dt.zonas ? h("div", {}, h("p", { class: "nota" }, T("sitio.act.zonas")), DS.barraZonas(dt.zonas, { compacta: true, sinMeta: true, leyenda: true })) : null, te,
    dt.ritmos_km ? h("p", { class: "nota" }, `${T("sitio.act.por_km")}: ${dt.ritmos_km.map(mmss).join(" · ")}`) : null,
    dt.curva_fc ? h("div", {}, h("p", { class: "nota" }, T("sitio.act.curva_t")), DS.curvaFc(dt.curva_fc)) : null,
    a.cat === "run" ? menuCarrera(a, fecha) : null);
}

/** Una actividad del día: tipo, minutos, km y FC prom.; en corridas, la sesión del plan y si se hizo. Al tocarla se abre su detalle. */
function filaActividad(a, fecha) {
  const detalle = a.detalle || {};
  // the average pace, without opening the day
  const conRitmo = a.cat === "run" && detalle.ritmo_s != null && detalle.ritmo_unidad === "km";
  const datos = [T("sitio.min_n", { n: fmt(a.minutos, 0) }), a.km != null ? Tm("sitio.km_n", { n: fmt(U.dist(a.km)) }) : null,
    conRitmo ? `${mmss(U.pace(detalle.ritmo_s))} ${U.paceLabel()}` : null,
    a.fc_prom != null ? `${fmt(a.fc_prom, 0)} ${T("sitio.lpm")}` : null,
    a.manual && a.rpe != null ? T("sitio.dia.esfuerzo_n", { v: fmt(a.rpe, 0) }) : null].filter(Boolean).join(" · ");
  const ses = a.sesion ? `${a.sesion.nombre} · ${["hecha", "incompleta", "extra", "no_hecha", "pendiente"].includes(a.sesion.estado) ? T(`sitio.dia.${a.sesion.estado}`) : a.sesion.estado}` : null;
  // a mano: la marca y «Editar» (Python manda `manual` y, solo si puede editar, la ruta en ui.editar_manual); van en la misma línea del título, sin cambiar la altura
  const ruta = a.manual ? (ui().editar_manual || {})[a.id] : null;
  const marca = a.manual ? [a.desde_app ? null : h("span", { class: "act-mano" }, T("sitio.dia.a_mano")),
    ruta ? h("a", { class: "act-editar", href: ruta, onclick: (e) => e.stopPropagation() }, T("sitio.dia.editar")) : null] : [];
  const cabeza = [h("span", { class: "act-t" }, DS.ico(a.icono || "punto"), a.nombre, ...marca), h("span", {}, [ses, datos].filter(Boolean).join(" · "))];
  if (!a.detalle) return h("div", { class: "act-fila" }, ...cabeza);
  const det = DS.desplegable({ titulo: h("span", { class: "act-fila" }, ...cabeza), clase: "act-det", abierto: detalleAbierto() }, detalleActividad(a.detalle, a, fecha));
  det.addEventListener("toggle", () => guardarDetalleAbierto(det.open));
  return det;
}

/* Si el detalle de la actividad está abierto: se recuerda al cambiar de día (en memoria y en localStorage). Por defecto cerrado.
 * EXCEPCIÓN A LA ALTURA FIJA, acordada con Pedro: con el detalle abierto la tarjeta puede cambiar de alto entre días; cerrado, el alto sigue fijo. */
let _detAbierto = null;
function detalleAbierto() {
  if (_detAbierto === null) { try { _detAbierto = localStorage.getItem("detalle_dia_abierto") === "1"; } catch (e) { _detAbierto = false; } }
  return _detAbierto;
}
function guardarDetalleAbierto(v) {
  _detAbierto = !!v;
  try { localStorage.setItem("detalle_dia_abierto", v ? "1" : "0"); } catch (e) { /* sin almacenamiento: queda en memoria */ }
}

/** Día sin actividad: el plan es un orden de sesiones, no días fijos, así que el día solo dice que no hubo actividad (lo pendiente va en «Te faltan»). */
function vacioDia() {
  return [T("sitio.dia.sin_act"), null];
}

/** Tarjeta del día tocado, de alto fijo: cabecera (fecha + «+N más» a la derecha) y una sola ranura (`.dia-ranura`) para el caso normal:
 *  1 actividad, día planeado o descanso. Con 2 o más, se ve la primera y «+N más» abre todas (crecer ahí es explícito). */
function tarjetaDia(x, hoyIso) {
  const acts = x.actividades || [];
  const ranura = (...hijos) => h("div", { class: "dia-ranura" }, ...hijos);
  const caja = h("div", { class: "dia-filas" });
  const cab = h("div", { class: "dia-cab" }, h("p", { class: "prog-t" }, fechaCorta(x.fecha)));
  if (!acts.length) {
    const [t, sub] = vacioDia();
    caja.append(ranura(h("div", { class: "act-fila" }, h("span", { class: "act-t" }, t), sub ? h("span", { class: "nota" }, sub) : null)));
  } else if (acts.length === 1) caja.append(ranura(filaActividad(acts[0], x.fecha)));
  else {
    caja.append(ranura(filaActividad(acts[0], x.fecha)));
    const mas = h("button", { type: "button", class: "dia-mas", onclick: () => { caja.replaceChildren(...acts.map((a) => ranura(filaActividad(a, x.fecha)))); mas.remove(); } },
      T("sitio.dia.mas", { n: acts.length - 1 }));
    cab.append(mas);
  }
  return h("div", { class: "dia-det", "aria-live": "polite" }, cab, caja);
}

/** Calendario de 7 días tocables + la tarjeta del día elegido (hoy; en otra semana, el último con actividad). `mk(x, sel, alTocar)` pinta cada día. */
function calendarioTocable(dias, hoyIso, mk) {
  if (!dias.length) return [];
  const inicial = dias.find((x) => x.fecha === hoyIso) || [...dias].reverse().find((x) => (x.actividades || []).length) || dias[0];
  const det = h("div", {}), botones = [];
  const elegir = (x) => {
    for (const [b, f] of botones) { b.classList.toggle("dia-sel", f === x.fecha); b.setAttribute("aria-pressed", String(f === x.fecha)); }
    det.replaceChildren(tarjetaDia(x, hoyIso));
  };
  const cal = DS.calendario(dias.map((x) => { const b = mk(x, x.fecha === inicial.fecha, () => elegir(x)); botones.push([b, x.fecha]); return b; }));
  elegir(inicial);
  return [cal, det];
}

function calendarioSemana(d, s) {
  const hoyIso = (d.generado || "").slice(0, 10);
  return h("div", { class: "cal-caja" }, ...calendarioTocable(s.dias || [], hoyIso, (x, sel, tocar) => diaCalendario(x, hoyIso, sel, tocar)),
    ui().tiene_fc === false ? null : h("p", { class: "nota" }, T("sitio.cal.nota")));   // no heart-rate data: no «esfuerzo con tu FC»
}

/** Plan vs real por zona: "Z3 o más · 2 de 4 min · 50 %" con ✓/⚠; con una sola zona planeada, "Z2 · 19 de 20 min ✓". */
function lineasPlanVsReal(filas) {
  if (!filas || !filas.length) return null;
  const solo = filas.length === 1;
  return h("div", { class: "pvr" }, filas.map((f) => {
    const nombre = solo ? f.zona : f.zona === "Z5" ? "Z5" : T("sitio.pvr.o_mas", { z: f.zona });
    const v = { n: nombre, h: fmt(f.hecho_min, 0), p: fmt(f.plan_min, 0), pct: f.pct };
    const txt = T(solo ? "sitio.pvr.fila" : "sitio.pvr.fila_pct", v);
    return f.ok ? DS.estado("ok", "✓", `${txt} ✓`, T("sitio.pvr.cumplido")) : DS.estado("nd", "!", `${txt} ⚠`, T("sitio.pvr.debajo"));
  }), filas[0].mucho_arriba
    ? DS.estado("nd", "!", T("sitio.pvr.arriba", { m: fmt(filas[0].arriba_min, 0), z: filas[0].zona }), T("sitio.pvr.muy_arriba"))
    : null);
}

function lineaTecho(c) {
  const txt = T("sitio.techo.txt", { m: fmt(c.min_sobre_techo), t: fmt(c.tolerancia_min, 0) });
  return c.techo_ok ? DS.estado("ok", "✓", txt, T("sitio.techo.ok")) : DS.estado("nd", "!", txt, T("sitio.techo.no"));
}

function lineaDeriva(c) {
  const txt = T("sitio.deriva.txt", { v: fmt(c.deriva_pct, 1) });
  return c.deriva_ok ? DS.estado("ok", "✓", `${txt} ✓`, T("sitio.deriva.baja")) : DS.estado("nd", "!", T("sitio.deriva.buena", { t: txt }), T("sitio.deriva.alta"));
}

/** Fila de una corrida hecha o extra: estado + título, y al abrirla datos, techo y detalle de trote/caminata. */
function filaCorrida(estado, titulo, c, extra = {}) {
  c = c || {};
  const datos = [c.minutos != null ? `${fmt(c.minutos, 0)}'` : null, c.km != null ? Tm("sitio.km_n", { n: fmt(U.dist(c.km)) }) : null,
    c.pct_trote != null ? T("sitio.trote_pct", { v: fmt(c.pct_trote, 0) }) : null,
    c.ritmo_trote_s ? `${mmss(U.pace(c.ritmo_trote_s))} ${U.paceLabel()}${c.caminadora ? ` (${T("sitio.caminadora")})` : ""}` : null, textoEsfuerzo(c) || null].filter(Boolean);
  return DS.filaSesion({ nombre: titulo, estado, ...extra, cuerpo: [
    c.carrera ? DS.chip(T("sitio.carrera_chip"), "neutro") : null,
    datos.length ? h("p", {}, datos.join(" · ")) : null,
    c.plan_vs_real ? lineasPlanVsReal(c.plan_vs_real) : null,
    c.techo_ok !== undefined ? lineaTecho(c) : null,
    c.deriva_pct != null ? lineaDeriva(c) : null,
    DS.desplegable({ titulo: T("sitio.ver_detalle"), liga: true }, ...detalleTrote({ trote: c.trote_min != null ? c : null, caminadora: c.caminadora }),
      c.ritmo_ref_s ? h("p", {}, T("sitio.ritmo_fc", { fc: (datos.progreso || {}).fc_ref, r: mmss(U.pace(c.ritmo_ref_s)) })) : null)].filter(Boolean) });
}

/** The closed row of a done session says which activity filled it («5 km en 31 min»), so the list agrees with «¡Sesión cumplida!». */
function resumenHecha(c) {
  if (!c || c.minutos == null) return null;
  const dist = c.km != null ? Tm("sitio.km_n", { n: fmt(U.dist(c.km)) }) : "";
  return T(dist ? "sitio.hecha_sub" : "sitio.hecha_sub_min", { dist, min: fmt(c.minutos, 0) });
}

const filaHecha = (e) => filaCorrida(estadoSesion(e), `${e.name} · ${e.fecha ? fechaCorta(e.fecha) : ""}`, e.corrida,
  { sub: resumenHecha(e.corrida) });

function filaExtra(x) {
  const texto = T(x.carrera ? "sitio.dia.carrera" : "sitio.extra");
  return filaCorrida({ clase: "nd", simbolo: "+", texto, etiqueta: T("sitio.extra_e") }, T("sitio.extra_f", { f: fechaCorta(x.fecha) }), x);
}

function filaNoHecha(e, s) {
  return DS.filaSesion({ nombre: e.name, sub: e.nota || (s ? T("sitio.min_n", { n: s.minutes }) : null), estado: { clase: "nd", simbolo: "✗", texto: T("sitio.nohecha"), etiqueta: T("sitio.nohecha_e") } });
}

/** Hoy con selector de versión (normal / suave / descanso). Solo pinta: Python manda `opciones` y `recomendada`.
 *  Todas las versiones viven en la misma celda (alto fijo); elegir solo cambia cuál se ve. No se guarda la elección. */
function filaHoyElegir(e, s, t, porque) {
  const rec = t.recomendada, ops = t.opciones;
  const sesDe = (v) => (v === "suave" ? s.easy : s);
  const cuerpoDe = (v) => (v === "descanso" ? [h("p", {}, T("sitio.descanso"))]
    : [bloqueSilueta(sesDe(v)), bloqueCalidad(sesDe(v)), detallePasos(sesDe(v))].filter(Boolean));
  const nombreDe = (v) => T(`sitio.hoy.n_${v}`, { n: e.name });
  const minDe = (v) => (v === "descanso" ? "" : `· ${T("sitio.min_n", { n: sesDe(v).minutes })}`);
  const textoPor = (v) => {
    if (v !== rec) return T("sitio.hoy.elegiste", { e: T(`sitio.hoy.l_${v}`), r: T(`sitio.hoy.l_${rec}`) });
    if (rec === "normal") return T("sitio.hoy.rec_normal");
    return t.motivo ? T(`sitio.hoy.rec_${rec}_m`, { m: t.motivo }) : T(`sitio.hoy.rec_${rec}`);
  };
  const nom = h("span", {}, nombreDe(rec)), mi = h("small", {}, minDe(rec));
  const por = h("p", { class: "nota hoy-por" }, textoPor(rec));   // ranura reservada de 2 líneas: elegir no cambia el alto
  // Todas las versiones en la misma celda: el alto es el de la más alta y no cambia al elegir; solo se ve la activa.
  const vers = Object.fromEntries(ops.map((v) => [v, h("div", { class: "hoy-ver", "aria-hidden": String(v !== rec) }, ...cuerpoDe(v))]));
  const mostrar = (v) => { for (const [k, el] of Object.entries(vers)) { el.classList.toggle("oculta", k !== v); el.setAttribute("aria-hidden", String(k !== v)); } };
  mostrar(rec);
  const cont = h("div", { class: "hoy-vers" }, ...Object.values(vers));
  const seg = DS.segmento({ etiqueta: T("sitio.hoy.aria"), modo: "botones", activo: rec,
    opciones: ops.map((v) => ({ id: v, texto: v === "descanso" ? T("sitio.hoy.v_descanso") : T(`sitio.hoy.v_${v}`, { min: sesDe(v).minutes }) })),
    onCambio: (v) => { nom.textContent = nombreDe(v); mi.textContent = minDe(v); por.textContent = textoPor(v); mostrar(v); } });
  return DS.filaSesion({ nombre: h("span", {}, nom, " ", mi), hoy: true,
    estado: { clase: "nd", simbolo: "—", texto: T("sitio.ses.pendiente"), etiqueta: T("sitio.ses.pendiente_e") }, cuerpo: [seg, por, cont, ligaPorque(porque)].filter(Boolean) });
}

function filaHoy(e, s, t, porque) {
  if (s && s.easy && Array.isArray(t.opciones) && t.opciones.length && t.opciones.includes(t.recomendada)) return filaHoyElegir(e, s, t, porque);
  const suave = t.version === "suave";
  const ses = s && suave ? s.easy : s;
  const cuerpo = [];
  if (t.motivo) cuerpo.push(h("p", { class: "nota" }, T("sitio.por", { m: t.motivo })));
  if (t.version === "descanso") cuerpo.push(h("p", {}, T("sitio.descanso")));
  else if (ses) cuerpo.push(...[bloqueSilueta(ses), bloqueCalidad(ses), detallePasos(ses), suave ? null : versionSuave(s), ligaPorque(porque)].filter(Boolean));
  return DS.filaSesion({ nombre: t.version === "descanso" ? e.name : `${e.name}${suave ? T("sitio.suave_par") : ""}`, minutos: t.version === "descanso" || !ses ? null : ses.minutes,
    hoy: true, estado: { clase: "nd", simbolo: "—", texto: T("sitio.ses.pendiente"), etiqueta: T("sitio.ses.pendiente_e") }, cuerpo });
}

function filaPendiente(e, s, porque) {
  const larga = e.tipo === "larga";
  return DS.filaSesion({ nombre: e.name, sub: `${s ? T("sitio.min_n", { n: s.minutes }) : ""}${larga ? `${s ? " · " : ""}${T("sitio.sab_dom")}` : ""}` || null,
    estado: { clase: "nd", simbolo: "—", texto: T("sitio.ses.pendiente"), etiqueta: T("sitio.ses.pendiente_e") },
    cuerpo: s ? [...cuerpoPlan(s), ligaPorque(porque)].filter(Boolean) : [] });
}

const sesionPendiente = (e) => e.estado !== "hecha" && e.estado !== "incompleta" && e.estado !== "no_hecha";

/** La sesión del plan (pasos, minutos, silueta) detrás de una sesión de la semana `s`. */
function sesionDelPlan(d, s, id) {
  const w = s.n != null ? ((d.plan || {}).semanas || []).find((x) => x.n === s.n) : null;
  return w ? (w.sessions || []).find((x) => x.id === id) : null;
}

/** La sesión que va arriba, a la vista: la elige Python (`hoy.tarjeta.arriba_id`) en la semana en curso. {s: semana, e: sesión} o null
 *  (semana completa, plan en pausa, antes de empezar o terminado). Navegar con las flechas no la cambia. */
function sesionArriba(d) {
  const s = semanasHoy(d)[d.semana_hoy_idx ?? 0], t = (d.hoy || {}).tarjeta || {};
  const id = "arriba_id" in t ? t.arriba_id : t.sesion_id || t.proxima_id;   // datos de antes de la clave
  if (!s || s.estado !== "actual" || !id) return null;
  const e = (s.sesiones || []).find((x) => x.id === id);
  return e && sesionPendiente(e) ? { s, e } : null;
}

/** «Lo que sigue»: la sesión de arriba, cerrada como todas. La de hoy trae adentro sus versiones y motivo, y su aviso queda a la
 *  vista debajo; si hoy ya corriste o hiciste algo intenso (lo dice el saludo), va la siguiente tal cual. */
function tarjetaSigue(d) {
  const a = sesionArriba(d);
  if (!a) return null;
  const t = d.hoy.tarjeta, ses = sesionDelPlan(d, a.s, a.e.id);
  const esHoy = t.tipo === "sesion" && t.sesion_id === a.e.id;
  const porque = porqueSesion(a.s.n, a.e.id);
  const fila = esHoy ? filaHoy(a.e, t.sesion || ses, t, porque) : filaPendiente(a.e, ses, porque);
  const aviso = esHoy && t.aviso ? avisoCerrable("hoy", { clase: "warn", simbolo: "!", texto: t.aviso, accion: accionRepetir(t) }) : null;
  return DS.tarjeta({ titulo: T("sitio.hoy.sigue_t"), clase: "filas ancha hoy-sigue" }, ...[fila, aviso].filter(Boolean));
}

/** Las corridas de la semana elegida, todas cerradas. En la semana en curso, sin la que ya va arriba («Otras corridas»; null si no
 *  queda ninguna); sin tarjeta arriba o en otra semana, todas. */
function tarjetaTusCorridas(d, s) {
  const a = sesionArriba(d), arriba = a && a.s === s ? a.e.id : null;
  const filas = (s.sesiones || []).filter((e) => e.id !== arriba).map((e) => {
    const ses = sesionDelPlan(d, s, e.id);
    if (e.estado === "hecha" || e.estado === "incompleta") return filaHecha(e);
    if (e.estado === "no_hecha") return filaNoHecha(e, ses);
    return filaPendiente(e, ses, porqueSesion(s.n, e.id));
  });
  filas.push(...(s.extras || []).map(filaExtra));
  if (arriba && !filas.length) return null;
  return DS.tarjeta({ titulo: T(arriba ? "sitio.otras_corridas" : "sitio.tus_corridas"), clase: "filas ancha" },
    ...(filas.length ? filas : [DS.estadoVacio({ icono: null, titulo: T("sitio.sin_corridas_sem") })]));
}

