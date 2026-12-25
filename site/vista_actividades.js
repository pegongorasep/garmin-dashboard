// My activities: the card on Entreno › Semana and the full list (#actividades). Python sends the rows; this file only paints them.

const ACTIVITY_FILTERS = ["todas", "correr", "caminar", "otras"];
let actividadesVolver = "#hoy";   // where «← Volver» goes: the screen the person came from
const misAct = { filtro: "todas", turno: 0, datos: null };

const tituloActividades = () => T(ui().coach ? "sitio.ma.titulo_coach" : "sitio.ma.titulo");
const mayuscula = (texto) => texto.charAt(0).toUpperCase() + texto.slice(1);
const hoyDeDatos = () => ((datos && datos.generado) || "").slice(0, 10);

/** «Hoy, mar 22», «Ayer, lun 21», «Sáb 19»; another year adds month and year.
 *  `conMes`: outside a month card, another month is named too. */
function fechaActividad(iso, conMes = false) {
  const fecha = parseFecha(iso);
  const hoy = parseFecha(hoyDeDatos() || iso);
  const ayer = new Date(hoy.getFullYear(), hoy.getMonth(), hoy.getDate() - 1);
  const dia = `${DIAS_LARGO[fecha.getDay()].slice(0, 3)} ${fecha.getDate()}`;
  if (hoyDeDatos() && fecha.getTime() === hoy.getTime()) return `${T("sitio.ma.hoy")}, ${dia}`;
  if (hoyDeDatos() && fecha.getTime() === ayer.getTime()) return `${T("sitio.ma.ayer")}, ${dia}`;
  if (fecha.getFullYear() !== hoy.getFullYear()) return `${mayuscula(dia)} ${MESES[fecha.getMonth()]} ${fecha.getFullYear()}`;
  if (conMes && fecha.getMonth() !== hoy.getMonth()) return `${mayuscula(dia)} ${MESES[fecha.getMonth()]}`;
  return mayuscula(dia);
}

/** A phone workout that arrived without heart rate (`ui.avisos_reloj.sin_pulso`, Python decides); null on the web. */
function lineaSinPulso(a) {
  const falta = (ui().avisos_reloj || {}).sin_pulso, abrir = abrirReloj();
  if (!abrir || !falta || !falta.ids.includes(a.id)) return null;
  const texto = T(falta.permiso ? "sitio.reloj.dar_permiso" : "sitio.reloj.revisar");
  const boton = DS.boton(texto, { variante: "texto", chico: true, onclick: abrir });
  return h("div", { class: "kv" }, h("span", {}, T("sitio.reloj.sin_pulso")), boton);
}

/** What opening a row shows: the plan session, the usual activity detail and, for manual ones, «Editar». */
function detallePropio(a) {
  const partes = [];
  if (a.sesion) {
    const estados = ["hecha", "incompleta", "extra", "no_hecha", "pendiente"];
    const estado = estados.includes(a.sesion.estado) ? T(`sitio.dia.${a.sesion.estado}`) : a.sesion.estado;
    partes.push(h("div", { class: "kv" }, h("span", {}, T(ui().coach ? "sitio.ma.plan_coach" : "sitio.ma.plan")),
      h("span", {}, `${a.sesion.nombre} · ${estado}`)));
  }
  if (a.detalle) partes.push(detalleActividad(a.detalle, a, a.fecha));
  const sinPulso = lineaSinPulso(a);
  if (sinPulso) partes.push(sinPulso);
  const ruta = a.manual ? (ui().editar_manual || {})[a.id] : null;
  if (ruta) partes.push(h("div", {}, DS.boton(T("sitio.dia.editar"), { variante: "sec", chico: true, ico: "editar", href: ruta })));
  return partes;
}

function filaPropia(a, conMes = false) {
  const minutos = T("sitio.min_n", { n: fmt(a.minutos, 0) });
  const distancia = a.km != null ? `${fmt(U.dist(a.km))} ${U.label()}` : null;
  const aMano = a.manual && !a.desde_app ? ` · ${T("sitio.dia.a_mano")}` : "";
  return DS.filaActividadPropia({
    icono: a.icono || "punto",
    nombre: a.nombre,
    fecha: `${fechaActividad(a.fecha, conMes)}${aMano}`,
    valor: distancia || minutos,
    sub: distancia ? minutos : null,
    detalle: () => detallePropio(a),
  });
}

/** The card of Entreno › Semana: the latest three rows and «Ver todas». Null without rows (or with an older data.json). */
function tarjetaActividades(d) {
  const filas = (d && d.actividades_recientes) || [];
  if (!filas.length) return null;
  const verTodas = ui().actividades_url
    ? h("div", { class: "acciones" }, DS.boton(T("sitio.ma.ver_todas"), { variante: "sec", href: "#actividades" }))
    : null;
  return DS.tarjeta({ titulo: tituloActividades(), clase: "ancha ma-card" },
    h("div", { class: "ma-l" }, ...filas.slice(0, 3).map((a) => filaPropia(a, true))), verTodas);
}

async function pedirActividades(filtro, antes) {
  const desde = antes ? `&antes=${encodeURIComponent(antes)}` : "";
  const respuesta = await fetchRed(`${ui().actividades_url}?tipo=${filtro}${desde}`,
    { headers: { Accept: "application/json" }, cache: "no-store" });
  if (!respuesta.ok) throw await falloHttp(respuesta);
  return respuesta.json();
}

function tituloMes(mes) {
  const fecha = parseFecha(`${mes}-01`);
  const nombre = mayuscula(fecha.toLocaleDateString(LOCALES[IDIOMA] || "es-MX", { month: "long" }));
  const esteAnio = (hoyDeDatos() || mes).slice(0, 4);
  return mes.slice(0, 4) === esteAnio ? nombre : `${nombre} ${mes.slice(0, 4)}`;
}

/** Adds the rows of a page to their month cards; a month that started in the previous page continues in the same card. */
function agregarFilas(pagina, caja, tarjetas) {
  const totales = new Map((pagina.meses || []).map((m) => [m.mes, m.n]));
  for (const a of pagina.items) {
    const mes = a.fecha.slice(0, 7);
    if (!tarjetas.has(mes)) {
      const lista = h("div", { class: "ma-l" });
      const n = totales.get(mes);
      caja.append(DS.tarjeta({ clase: "ancha" },
        h("div", { class: "ma-mes" }, h("h3", { class: "card-t" }, tituloMes(mes)), n ? h("small", {}, Tn("sitio.ma.n", n)) : null),
        lista));
      tarjetas.set(mes, lista);
    }
    tarjetas.get(mes).append(filaPropia(a));
  }
}

/** Nothing to list: no activities at all (with the connect / register links Python sends) or none of the chosen type. */
function actividadesVacias(filtro) {
  if (filtro !== "todas") {
    const vacio = DS.estadoVacio({ icono: null, titulo: T("sitio.ma.sin_tipo_t"), texto: T("sitio.ma.sin_tipo_x") });
    return DS.tarjeta({ clase: "ancha" }, vacio);
  }
  const v = (ui().vacios || {}).progreso || {};
  const conectar = v.conectar ? { texto: T("sitio.prog.conectar"), href: v.conectar } : null;
  const registrar = v.registrar ? { texto: T("sitio.prog.registrar"), href: v.registrar } : null;
  return DS.tarjeta({ clase: "ancha" }, DS.estadoVacio({
    titulo: T("sitio.ma.vacio_t"),
    texto: T(ui().coach ? "sitio.ma.vacio_coach_x" : "sitio.ma.vacio_x"),
    accion: conectar || registrar,
    secundaria: conectar ? registrar : null,
  }));
}

/** «Ver más»: a failure keeps the button and says what happened; a late answer of another filter is dropped. */
function botonMasActividades(siguiente, filtro, turno, caja, tarjetas) {
  const zona = h("div", { class: "ma-mas ancha" });
  const aviso = h("div", { "aria-live": "polite" });
  let antes = siguiente;
  const boton = DS.boton(T("sitio.ma.ver_mas"), { variante: "sec", onclick: async () => {
    if (boton.disabled) return;
    boton.disabled = true;
    aviso.replaceChildren();
    try {
      const pagina = await pedirActividades(filtro, antes);
      if (turno !== misAct.turno) return;
      agregarFilas(pagina, caja, tarjetas);
      antes = pagina.siguiente;
      if (!antes) zona.remove();
    } catch (e) {
      if (turno !== misAct.turno) return;
      aviso.replaceChildren(DS.aviso({ clase: "bad", simbolo: "!", texto: textoError(e, "sitio.ma.err_mas") }));
    }
    boton.disabled = false;
  } });
  zona.append(boton, aviso);
  return zona;
}

async function cargarActividades(cuerpo) {
  const turno = ++misAct.turno;
  const filtro = misAct.filtro;
  if (!ui().actividades_url) {
    cuerpo.replaceChildren(actividadesVacias(filtro));
    return;
  }
  cuerpo.replaceChildren(DS.esqueletoPagina("filas", T("sitio.ma.cargando")));
  const pinta = (...nodos) => DS.conFundido(cuerpo, () => cuerpo.replaceChildren(...nodos));
  try {
    const pagina = await pedirActividades(filtro, null);
    if (turno !== misAct.turno) return;
    if (!pagina.items.length) {
      pinta(actividadesVacias(filtro));
      return;
    }
    const caja = h("div", { class: "ma-meses ancha" });
    const tarjetas = new Map();
    agregarFilas(pagina, caja, tarjetas);
    const mas = pagina.siguiente ? botonMasActividades(pagina.siguiente, filtro, turno, caja, tarjetas) : null;
    pinta(...[caja, mas].filter(Boolean));
  } catch (e) {
    if (turno !== misAct.turno) return;
    cuerpo.replaceChildren(DS.errorCarga({ titulo: T("sitio.ma.err_t"), texto: textoError(e, "sitio.ma.err"),
      detalle: e && e.message ? e.message : String(e), onReintentar: () => cargarActividades(cuerpo) }));
  }
}

/** Builds #actividades and asks for the first page. */
function abrirActividades() {
  misAct.datos = datos;
  const cuerpo = h("div", { class: "ma-cuerpo ancha" });
  const filtros = DS.segmento({ etiqueta: T("sitio.ma.filtro"), activo: misAct.filtro, modo: "grupo", clase: "ancha",
    opciones: ACTIVITY_FILTERS.map((id) => ({ id, texto: T(`sitio.ma.f_${id}`) })),
    onCambio: (id) => {
      misAct.filtro = id;
      cargarActividades(cuerpo);
    } });
  $("vista-actividades").replaceChildren(
    h("div", { class: "ma-cab ancha" }, h("a", { href: actividadesVolver }, T("sitio.ma.volver")), h("h2", {}, tituloActividades())),
    filtros, cuerpo);
  cargarActividades(cuerpo);
}
