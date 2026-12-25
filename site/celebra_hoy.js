// Celebraciones en Hoy, en Progreso > Cuerpo y en Viajes: qué hay de nuevo para ESTE teléfono (localStorage `celebrado-<llave>` = { hoy: {id: fecha},
// cuerpo: "fecha de la última medición InBody vista", viajes: {cosa: 1}, viajes_dia: "AAAA-MM-DD" (el día local en que la tarjeta de Viajes jugó su animación) }), qué dice la tarjeta y cuándo sale. Python decide qué se celebra
// (`datos.celebraciones.hoy` y `.cuerpo`); aquí solo se compara con lo ya visto. Sin llave (coach, build local) o sin almacenamiento no hay
// nada. La lógica pura (`podar`, `nuevas`, `contenido`, `contenidoCuerpo`) va aparte del DOM (`pintar`, `pintarCuerpo`, `revisar`).
const CELEBRA_HOY = (() => {
  const DIAS_VISTOS = 21;
  const ESPERA_MS = 1000;

  // ---------- lógica pura ----------

  /** Quita de `vistos` ({id: fecha}) lo de hace más de 21 días respecto a `hoy` (AAAA-MM-DD). */
  const podar = (vistos, hoy) => {
    const limite = new Date(Date.parse(`${hoy}T00:00:00Z`) - DIAS_VISTOS * 86400000).toISOString().slice(0, 10);
    return Object.fromEntries(Object.entries(vistos).filter(([, fecha]) => String(fecha) >= limite));
  };

  /** {id: fecha} de todo lo de la lista, con las sesiones que cubre cada semana (con la fecha de la semana). */
  const marcas = (lista) => {
    const m = {};
    for (const x of lista) {
      m[x.id] = x.fecha;
      for (const id of x.cubre || []) m[id] = x.fecha;
    }
    return m;
  };

  /** Lo de la lista que este teléfono no ha visto (el id de una semana vista no hace falta: sus sesiones van en `cubre`). */
  const nuevas = (lista, vistos) => lista.filter((x) => !(x.id in vistos));

  /** Lo que dice la tarjeta: { escena, titulo, lineas, marcas, datos } o null si no hay nada. `nuevas` ya viene en orden de prioridad
   *  (plan > carrera > semana > récord > sesión): la escena es la del mayor (con varios récords, el primero: el de la distancia más
   *  larga) y los demás van como líneas. Las sesiones que cubre una semana nueva no se repiten; las de otra semana sí. */
  const contenido = (nuevas_) => {
    const cubiertas = new Set(nuevas_.filter((x) => x.tipo === "semana").flatMap((x) => x.cubre || []));
    const lista = nuevas_.filter((x) => !(x.tipo === "sesion" && cubiertas.has(x.id)));   // las cubiertas igual se anotan (marcas)
    if (!lista.length) return null;
    const tituloSemana = (x) => T(x.pasada ? "sitio.celebra.t_semana_pasada" : "sitio.celebra.t_semana");
    const tituloRecord = (x) => T("sitio.celebra.t_record", { dist: x.nombre });
    const detalle = {   // las líneas de la escena del mayor
      plan: (x) => [T("sitio.celebra.l_plan", { semanas: x.semanas, hechas: x.hechas, total: x.total })],
      carrera: (x) => [T("sitio.celebra.l_carrera", { km: fmt(U.dist(x.km, 2), 2), tiempo: CELEBRA.reloj(x.tiempo_s) })],
      semana: (x) => [T(x.sesiones === 1 ? "sitio.celebra.l_cumpliste_uno" : "sitio.celebra.l_cumpliste", { n: x.sesiones })],
      record: (x) => [T("sitio.celebra.l_tiempo", { tiempo: CELEBRA.reloj(x.ahora_s) }), T("sitio.celebra.l_antes", { tiempo: CELEBRA.reloj(x.antes_s) })],
      sesion: (x) => {
        const hecha = T("sitio.celebra.l_hecha", { nombre: x.nombre, min: x.minutos });
        return x.mas_larga ? [hecha, textoMasLarga(x.mas_larga)] : [hecha];
      },
    };
    const resumen = {   // una línea por logro que no es el mayor
      plan: () => T("sitio.celebra.t_plan"), carrera: (x) => detalle.carrera(x)[0], semana: tituloSemana, record: tituloRecord,
      sesion: (x) => detalle.sesion(x)[0],
    };
    const [mayor, ...otros] = lista;
    const titulo = {
      plan: () => T("sitio.celebra.t_plan"), carrera: () => T("sitio.celebra.t_carrera"), semana: () => tituloSemana(mayor),
      record: () => tituloRecord(mayor),
      sesion: () => (lista.length === 1 ? T("sitio.celebra.t_sesion") : T("sitio.celebra.t_sesiones", { n: lista.length })),
    }[mayor.tipo]();
    return { escena: mayor.tipo, titulo, lineas: [...detalle[mayor.tipo](mayor), ...otros.map((x) => resumen[x.tipo](x))],
      marcas: marcas(nuevas_), datos: mayor };
  };

  /** Lo que dice la tarjeta de InBody (ya sabemos que es nueva): { escena, titulo, lineas, marcas } o null sin mejora.
   *  Prime > mejora: con prime, la mejora de grasa o músculo va como línea. */
  const contenidoCuerpo = (c) => {
    if (!c || !c.tipo) return null;
    const x = c.datos || {}, f1 = (n) => Number(n).toFixed(1), prime = c.tipo === "prime";
    const lineas = [];
    if (prime) lineas.push(T("sitio.celebra.l_prime", { ahora: f1(x.pgc) }), T("sitio.celebra.l_prime_antes", { antes: f1(x.prime_pgc) }));
    if (["grasa", "ambas"].includes(x.mejora)) lineas.push(T("sitio.celebra.l_grasa", { antes: f1(x.pgc_antes), ahora: f1(x.pgc) }));
    if (["musculo", "ambas"].includes(x.mejora)) lineas.push(T("sitio.celebra.l_musculo", { antes: f1(x.mme_antes), ahora: f1(x.mme) }));
    const titulo = { grasa: "sitio.celebra.t_grasa", musculo: "sitio.celebra.t_musculo", ambas: "sitio.celebra.t_ambas",
      prime: c.superado ? "sitio.celebra.t_prime" : "sitio.celebra.t_prime_alcanzado" }[c.tipo];
    return titulo ? { escena: c.tipo, titulo: T(titulo), lineas, marcas: { [c.id]: c.fecha } } : null;
  };

  /** Lo que se ganó en Viajes: `items` = [{ paso, grupo?, zona, fuente: {viste, foto, reloj} }] (un paso por viaje; `paso.nuevo` = lo cruzaste esta semana) y
   *  `llegadas` = [{ llegada, grupo?, fuente }] (`ui.viaje.llegada` y la de cada `ui.viajes_grupo`, ya elegidas por Python). Solo los `nuevo`, uno por `cosa` y sin los ya
   *  vistos en este teléfono (`vistos` = {cosa o id de llegada: 1}). Una sola tarjeta: la llegada primero («¡Llegaste a <ruta>!» o, si repites, «¡Ganaste otra vez el sello de <ruta>! ×N»),
   *  y una fila por cosa ganada con su botón «Ver»: el sello (con su dibujo) → pasaporte, lo demás → Mi monito.
   *  -> { escena: "cosa", titulo, lineas (the dato, only with one thing and no arrival), filas [{id, texto, href, ver, sello?}], marcas, datos } o null. */
  const contenidoViajes = (items, vistos = {}, llegadas = []) => {
    const lista = [], hay = new Set();
    for (const x of items) {
      const p = x && x.paso;
      if (!p || !p.nuevo || !p.cosa || hay.has(p.cosa) || p.cosa in vistos) continue;
      hay.add(p.cosa);
      lista.push(x);
    }
    const nuevas = (llegadas || []).filter((x) => x && x.llegada && x.llegada.id && !(x.llegada.id in vistos));
    if (!lista.length && !nuevas.length) return null;
    const nombreDe = (x) => x.paso.titulo || x.paso.nombre || "";
    const verMonito = (zona) => (zona ? `#monito/${zona}` : "#monito");
    // one row per thing: «{name} · {place} · {group}» (a personal thing has no group; a prize has its title and no place)
    const filasLlegada = [], premiosLlegada = [];
    for (const x of nuevas) {
      const ll = x.llegada;
      filasLlegada.push({ id: `sello:${ll.id}`, texto: [T("sitio.celebra.l_sello", { ruta: ll.ruta }), x.grupo || T("sitio.celebra.tu_viaje")].join(" · "), sello: ll.sello, href: ll.href_pasaporte, ver: T("sitio.celebra.ver_pasaporte") });
      for (const q of ll.premios || []) {
        const id = `premio_${String(q.href).replace("#monito/", "")}_${q.clave}`;
        if (hay.has(id) || premiosLlegada.some((r) => r.id === id)) continue;   // the same prize as a «new thing» row: one row only
        const deGrupo = x.grupo && String(q.href).startsWith("#juntos");   // «Desbloquearon: …» of two groups reads the same: say whose
        premiosLlegada.push({ id, texto: deGrupo ? `${q.titulo} · ${x.grupo}` : q.titulo, href: q.href, ver: T("sitio.celebra.ver") });
      }
    }
    // a long absence: ONE summary item with a list
    const unico = !nuevas.length && lista.length === 1 ? lista[0].paso : null;
    const resumen = unico && unico.cosa === "resumen_nuevas" ? unico : null;
    // «Faja · el 15 de enero»: the day it was earned is said when it was not today
    const textoDe = (x) => {
      const lugar = x.paso.titulo ? "" : x.paso.lugar;
      return [nombreDe(x), lugar, x.grupo, x.paso.cuando].filter(Boolean).join(" · ");
    };
    const filaCosa = (x) => ({
      id: resumen ? resumen.cosas[0] : x.paso.cosa,
      texto: resumen ? T("sitio.celebra.todo_monito") : textoDe(x),
      href: verMonito(x.paso.zona || x.zona),
      ver: T("sitio.celebra.ver"),
    });
    const filasCosas = lista.map(filaCosa);
    const filas = [...filasLlegada, ...premiosLlegada, ...filasCosas];
    const lineas = resumen ? resumen.lista : !nuevas.length && lista.length === 1 && lista[0].paso.dato ? [lista[0].paso.dato] : [];
    const primera = lista[0] || nuevas[0], fuente = primera.fuente || {};
    const deResumen = resumen ? resumen.cosas.map((id, i) => ({ id, nombre: resumen.lista[i] || "" })) : null;
    const cosasLista = deResumen || lista.map((x) => ({ id: x.paso.cosa, nombre: nombreDe(x) }));
    const cosas = [...premiosLlegada.map((r) => ({ id: r.id, nombre: r.texto })), ...cosasLista];
    let titulo;
    // several arrivals: no single group's name over another group's stamp
    if (nuevas.length > 1) titulo = T("sitio.celebra.t_llegadas", { n: nuevas.length });
    else if (nuevas.length) {
      const ll = nuevas[0].llegada, grupo = nuevas[0].grupo || "", otra = ll.veces >= 2;   // a group arrival says whose it is
      if (ll.meta && !otra) titulo = T(grupo ? "sitio.celebra.g_t_meta" : "sitio.celebra.t_meta", { ruta: ll.ruta, grupo });
      else if (grupo && otra) titulo = T("sitio.celebra.g_t_otra_vez", { ruta: ll.ruta, n: ll.veces, grupo });
      else if (grupo) titulo = T("sitio.celebra.g_t_llegaste", { ruta: ll.ruta, grupo });
      else titulo = otra ? T("sitio.celebra.t_otra_vez", { ruta: ll.ruta, n: ll.veces }) : T("sitio.celebra.t_llegaste", { ruta: ll.ruta });
    } else if (resumen) titulo = resumen.nombre;
    else if (lista.length === 1) titulo = T("sitio.celebra.t_cosa", { nombre: nombreDe(primera) });
    else titulo = T("sitio.celebra.t_cosas", { n: filas.length });   // the number is the rows listed below
    // the arrival at a goal is the big festejo and leads to the two choices, which wait at the top of the trip page
    const alMeta = nuevas.length === 1 && nuevas[0].llegada.meta ? nuevas[0].llegada : null;
    const lineaMeta = alMeta && T(alMeta.fin ? "sitio.celebra.fin_linea" : "sitio.celebra.meta_linea");   // the last goal has no next one
    return {
      escena: "cosa", titulo, filas, lineas: alMeta ? [...lineas, lineaMeta] : lineas,
      liga: alMeta ? { texto: T("sitio.celebra.meta_liga"), href: alMeta.href_viaje } : undefined,
      marcas: Object.fromEntries([...nuevas.map((x) => x.llegada.id), ...cosas.map((c) => c.id)].map((id) => [id, 1])),
      datos: { nuevas: cosas.map((c) => c.id), nombres: cosas.map((c) => c.nombre), viste: fuente.viste || [], foto: fuente.foto || null, reloj: !!fuente.reloj },
    };
  };

  /** Los pasos de Viajes en `u` (= `ui()`): el de tu viaje y el de cada viaje de grupo, con el monito de quien mira. */
  const pasosViajes = (u) => {
    const items = [], v = (u || {}).viaje;
    const mira = (x) => ({ viste: x.viste, foto: x.foto, reloj: x.reloj });
    // the card's own «new thing» does not know the day it was earned: the novedades entry of the same thing does
    const cuandoDe = (cosa) => ((((u || {}).novedades || []).find((n) => n && n.cosa === cosa)) || {}).cuando;
    if (v && v.paso) items.push({ paso: { ...v.paso, cuando: cuandoDe(v.paso.cosa) }, zona: v.paso.zona || v.zona, fuente: mira(v) });
    for (const g of (u || {}).viajes_grupo || []) {
      if (!g || !g.paso) continue;
      // the Viajes card's corredores carry no `yo`: Python sends the viewer first (web/viaje_grupo._corredores_hoy)
      const cs = g.corredores || [], yo = cs.find((c) => c.yo) || cs[0] || {};
      items.push({ paso: g.paso, grupo: typeof g.grupo === "string" ? g.grupo : "", zona: g.paso.zona || g.zona, fuente: mira(yo) });
    }
    // everything won while away (Python: `ui.novedades`, prizes then garments): one item each, the viewer's own monito
    const yo = v || {};
    for (const n of (u || {}).novedades || []) {
      if (n && n.cosa) items.push({ paso: { ...n, nuevo: true }, zona: n.zona, fuente: mira(yo) });
    }
    return items;
  };

  /** Las llegadas nuevas de Viajes en `u` (= `ui()`): la de tu viaje y la de cada viaje de grupo (cada quien ve la suya), con el monito de quien mira. */
  const llegadasViajes = (u) => {
    const salida = [], v = (u || {}).viaje;
    const mira = (x) => ({ viste: x.viste, foto: x.foto, reloj: x.reloj });
    if (v && v.llegada) salida.push({ llegada: v.llegada, fuente: mira(v) });
    for (const g of (u || {}).viajes_grupo || []) {
      if (!g || !g.llegada) continue;
      const cs = g.corredores || [], yo = cs.find((c) => c.yo) || cs[0] || {};
      salida.push({ llegada: g.llegada, grupo: typeof g.grupo === "string" ? g.grupo : "", fuente: mira(yo) });
    }
    return salida;
  };

  // ---------- memoria del teléfono ----------

  const llaveDe = () => {
    const l = ((((typeof ui === "function" ? ui() : {}).primer_inicio || {}).barras) || {}).llave;
    return l === undefined || l === null ? null : `celebrado-${l}`;
  };
  /** { hoy?: {id: fecha}, cuerpo?: "fecha", viajes?: {cosa: 1} } | null (primera vez: sin registro, o roto) | undefined (el teléfono no deja leer).
   *  Un registro de antes sin `cuerpo` es primera vez para cuerpo; uno sin `hoy` (lo creó Cuerpo), primera vez para Hoy. */
  const leer = (llave) => {
    let texto;
    try { texto = localStorage.getItem(llave); } catch (e) { return undefined; }
    try {
      const v = JSON.parse(texto);
      const objeto = (x) => !!x && typeof x === "object" && !Array.isArray(x);
      const conocido = objeto(v) && (objeto(v.hoy) || typeof v.cuerpo === "string" || objeto(v.viajes) || typeof v.viajes_dia === "string");
      return conocido || (objeto(v) && objeto(v.viajes_primera)) ? v : null;
    } catch (e) { return null; }
  };
  const guardar = (llave, v) => { try { localStorage.setItem(llave, JSON.stringify(v)); return true; } catch (e) { return false; } };
  /** Mezcla en el registro lo que devuelve `parche(registro)`. */
  const actualizar = (llave, parche) => {
    const reg = leer(llave);
    if (reg !== undefined) guardar(llave, { ...(reg || {}), ...parche(reg || {}) });
  };
  /** Quita las llaves de la animación anterior (semana-vista-*). */
  const limpiarViejas = () => {
    try {
      for (const k of Object.keys(localStorage).filter((x) => x.startsWith("semana-vista-"))) localStorage.removeItem(k);
    } catch (e) { /* sin almacenamiento: nada que limpiar */ }
  };
  const hoyIso = (d) => ((d && d.generado) || "").slice(0, 10) || new Date().toISOString().slice(0, 10);
  const anotar = (llave, nuevasMarcas, hoy) => actualizar(llave, (r) => ({ hoy: podar({ ...(r.hoy || {}), ...nuevasMarcas }, hoy) }));
  const anotarCuerpo = (llave, fecha) => actualizar(llave, () => ({ cuerpo: fecha }));
  const anotarViajes = (llave, nuevasMarcas) => actualizar(llave, (r) => ({ viajes: { ...(r.viajes || {}), ...nuevasMarcas } }));
  /** The local day each thing first showed in Viajes: a card nobody closed is dropped on a later day (it was seen; ✕ is not required). */
  const anotarPrimera = (llave, marcasNuevas, dia) => actualizar(llave, (r) => {
    const primera = { ...(r.viajes_primera || {}) };
    for (const id of Object.keys(marcasNuevas)) if (!(id in primera)) primera[id] = dia;
    return { viajes_primera: primera };
  });
  /** The phone's local date (YYYY-MM-DD): the Viajes card plays its animation the first time each local day. */
  const diaLocal = () => { const d = new Date(), p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; };
  /** True (and remembers it) the first time today that the Viajes card is about to play; false if it already played today. */
  const juegaHoyViajes = (llave) => {
    const reg = leer(llave), dia = diaLocal();
    if (reg === undefined || (reg && reg.viajes_dia === dia)) return false;
    actualizar(llave, () => ({ viajes_dia: dia }));
    return true;
  };
  /** The map scene of an arrival was seen: the Hoy card of that same arrival is seen too
   *  (`id` = `<p|g<id>>-<route>-<direction>-<times>`, the same as `ui.*.llegada.id`). */
  const marcarLlegada = (id) => {
    const llave = llaveDe();
    if (llave) anotarViajes(llave, { [id]: 1 });
  };
  /** True if this phone has not celebrated `llegada` (`ui.viaje.llegada`, id per arrival) yet; false without a key or storage (nothing to remember with). */
  const llegadaSinVer = (llegada) => {
    const llave = llegada && llegada.id ? llaveDe() : null, reg = llave ? leer(llave) : undefined;
    return reg !== undefined && !((reg || {}).viajes || {})[llegada.id];
  };
  /** Fecha de la última medición InBody que trae el data.json ("" si no hay: cualquier medición futura será nueva). */
  const fechaCuerpo = (d) => ((d.celebraciones || {}).cuerpo || {}).fecha || "";

  // ---------- DOM ----------

  const enApp = () => { const app = $("app"); return !(app && app.hidden) && !document.hidden; };
  /** Dónde sale una tarjeta: `donde()` es el nodo que la recibe arriba, `visible()` si se ve, `actual` la tarjeta en pantalla
   *  { ids, nodo, mostrada, cerrada }, `pendiente` lo que falta mostrar { contenido, anota, opciones } y `espera` el temporizador.
   *  `opciones`: { soloCerrar } (terminar la animación no anota, solo la ✕) y { juega() } (si false, la tarjeta entra animada pero con la escena ya en su cuadro final). */
  const LUGARES = {
    hoy: { donde: () => $("vista-hoy"), visible: () => { const v = $("vista-hoy"); return !!v && !v.hidden && enApp(); } },
    viajes: { donde: () => $("vista-viaje"), visible: () => { const v = $("vista-viaje"); return !!v && !v.hidden && enApp(); } },
    cuerpo: { donde: () => $("prog-cuerpo"), visible: () => { const c = $("prog-cuerpo"), p = $("vista-progreso"); return !!c && !c.hidden && !!p && !p.hidden && enApp(); } },
  };
  for (const l of Object.values(LUGARES)) Object.assign(l, { actual: null, pendiente: null, espera: 0 });
  let limpias = false;
  let abierta = null;   // the place whose card opened first in this page load: only one card opens by itself per load, the others wait
  /** How many cards wait behind the open one (the card says «N más»); they come on the next page load. */
  const esperando = () => Object.values(LUGARES).filter((l) => l.pendiente && l !== abierta).length;
  const contarMas = () => { if (abierta && abierta.actual && abierta.actual.mas) abierta.actual.mas(esperando()); };

  /** True while a celebration card is on screen (or about to open) where the person is looking: it says what a bubble would. */
  const hayTarjeta = () => Object.values(LUGARES).some((l) => l.visible() && (!!l.pendiente
    || (!!l.actual && l.actual.mostrada && !l.actual.cerrada && !!l.actual.nodo && l.actual.nodo.isConnected)));

  function disparar(l) {
    l.espera = 0;
    if (!l.pendiente || !l.visible()) return;
    if (abierta && abierta !== l) { contarMas(); return; }
    document.querySelectorAll(".vr-globo").forEach((globo) => globo.remove());   // one notice at a time: the card says the same
    const { contenido: c, anota, opciones: o = {} } = l.pendiente;
    l.pendiente = null;
    const nueva = { ids: Object.keys(c.marcas), mostrada: true, cerrada: false, nodo: null };
    const t = CELEBRA.tarjeta({ titulo: c.titulo, lineas: c.lineas, filas: c.filas, escena: CELEBRA.escena(c.escena, c.datos), liga: c.liga,
      onFin: anota, onCerrar: () => { nueva.cerrada = true; anota(); } });
    nueva.nodo = t.nodo;
    nueva.mas = t.mas;
    abierta = l;
    const vieja = l.actual;
    l.actual = nueva;
    if (vieja && vieja.nodo && vieja.nodo.isConnected && !vieja.cerrada) vieja.nodo.replaceWith(t.nodo);
    else l.donde().prepend(t.nodo);
    const jugar = !o.juega || o.juega();
    if (jugar) vibrarApp("festejo");
    t.abrir({ jugar });
    if (!jugar && !t.paginada) anota();   // it opens already played today: it was seen (a series is seen on its last page)
    l.tabTarjeta = l.tabActual;
    contarMas();
  }

  /** Arma o cancela la espera de cada lugar según se vea. Se llama al pintar, al cambiar de vista y al volver a la app. */
  function revisar() {
    for (const l of Object.values(LUGARES)) {
      if (!l.pendiente) continue;
      if (abierta && abierta !== l) { contarMas(); continue; }
      if (l.visible()) { if (!l.espera) l.espera = setTimeout(() => disparar(l), ESPERA_MS); }
      else { clearTimeout(l.espera); l.espera = 0; }
    }
  }

  /** Deja listo el lugar tras pintar: la tarjeta que ya estaba vuelve en su lugar (mismo nodo, sin animar) y `c` (contenido nuevo o
   *  null) queda pendiente si no es lo que ya se mostró. `anota` lo da por visto. */
  function preparar(l, c, anota, opciones = {}) {
    if (l.actual && l.actual.mostrada && !l.actual.cerrada && l.donde()) l.donde().prepend(l.actual.nodo);
    const yaMostrado = !!c && !!l.actual && Object.keys(c.marcas).every((id) => l.actual.ids.includes(id));
    l.pendiente = c && !yaMostrado ? { contenido: c, anota, opciones } : null;
    clearTimeout(l.espera);
    l.espera = 0;
    revisar();
  }

  /** Al pintar Hoy (con `datos` ya listos y la vista recién armada). */
  function pintar(d) {
    const l = LUGARES.hoy;
    if (!limpias) { limpias = true; limpiarViejas(); }
    const llave = llaveDe();
    if (!llave || !d.celebraciones) { l.pendiente = null; return; }
    const lista = d.celebraciones.hoy || [], hoy = hoyIso(d), reg = leer(llave);
    if (reg === undefined) { l.pendiente = null; return; }
    if (!reg || reg.cuerpo === undefined) anotarCuerpo(llave, fechaCuerpo(d));   // la primera visita a la app ya anota InBody
    if (!reg || !reg.hoy) {   // primera vez en este teléfono: solo anota
      anotar(llave, marcas(lista), hoy);
      l.pendiente = null;
      return;
    }
    const nuevo = nuevas(lista, reg.hoy), c = contenido(nuevo);
    if (nuevo.length && !c) anotar(llave, marcas(nuevo), hoy);   // solo había sesiones que ya cubre otra semana
    preparar(l, c, () => anotar(llave, c.marcas, hoy));
  }

  /** Al pintar Progreso > Cuerpo. Solo celebra una medición más nueva que la última vista. */
  function pintarCuerpo(d) {
    const l = LUGARES.cuerpo;
    const llave = llaveDe(), reg = llave && d.celebraciones ? leer(llave) : undefined;
    if (reg === undefined) { l.pendiente = null; return; }
    const cuerpo = d.celebraciones.cuerpo, fecha = fechaCuerpo(d);
    if (!reg || reg.cuerpo === undefined) {   // primera vez para InBody en este teléfono: solo anota
      anotarCuerpo(llave, fecha);
      l.pendiente = null;
      return;
    }
    const c = fecha > reg.cuerpo ? contenidoCuerpo(cuerpo) : null;
    if (fecha > reg.cuerpo && !c) anotarCuerpo(llave, fecha);   // medición nueva sin mejora
    preparar(l, c, () => anotarCuerpo(llave, fecha));
  }

  let turnoViajes = 0;
  /** Al pintar Viajes (#viaje): la tarjeta «¡Ganaste!» arriba: se da por vista al terminar su animación (o al abrir ya jugada hoy) y sigue en esta página hasta la ✕, pero no vuelve en la siguiente carga; la animación juega la primera vez de cada día. Espera a que carguen corredor.js y vestuario.js. */
  function pintarViajes(tab) {
    const l = LUGARES.viajes, turno = ++turnoViajes;
    l.tabActual = tab;
    // the card belongs to the tab where it opened: going to another group's tab never brings it along
    if (l.actual && l.tabTarjeta !== undefined && l.tabTarjeta !== tab) { l.actual = null; clearTimeout(l.espera); l.espera = 0; }
    const llave = llaveDe(), reg = llave ? leer(llave) : undefined;
    if (reg === undefined) { l.pendiente = null; return; }
    const u = typeof ui === "function" ? ui() : {}, llegadas = llegadasViajes(u), dia = diaLocal();
    const primeras = Object.entries((reg || {}).viajes_primera || {});
    const caducadas = Object.fromEntries(primeras.filter(([, primera]) => primera < dia).map(([id]) => [id, 1]));
    const c = contenidoViajes(pasosViajes(u), { ...((reg || {}).viajes || {}), ...caducadas }, llegadas);
    if (c && reg !== undefined) anotarPrimera(llave, c.marcas, dia);
    const listo = () => preparar(l, c, () => anotarViajes(llave, c.marcas), { juega: () => juegaHoyViajes(llave) });
    if (!c || typeof CORREDOR !== "undefined" || typeof cargarViajeHoy !== "function") { listo(); return; }
    l.pendiente = null;
    // the stamp is drawn by viaje.js (VIAJE): with an arrival, wait for it too (if it does not load, the row simply has no drawing)
    const sello = llegadas.length && typeof cargarViaje === "function" ? cargarViaje().catch(() => {}) : null;
    Promise.all([cargarViajeHoy(), sello]).then(() => { if (turno === turnoViajes) listo(); }).catch(() => {});
  }
  /** Al salir de Viajes por otra pantalla que repinta #vista-viaje (el mapa de tu viaje): nada pendiente. */
  function quitarViajes() { turnoViajes++; LUGARES.viajes.pendiente = null; clearTimeout(LUGARES.viajes.espera); LUGARES.viajes.espera = 0; }

  return {
    hayTarjeta, podar, marcas, nuevas, contenido, contenidoCuerpo, contenidoViajes, pasosViajes, llegadasViajes, llegadaSinVer, marcarLlegada, pintar, pintarCuerpo, pintarViajes, quitarViajes, revisar };
})();
