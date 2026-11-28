// Celebraciones en Hoy y en Progreso > Cuerpo: qué hay de nuevo para ESTE teléfono (localStorage `celebrado-<llave>` = { hoy: {id: fecha},
// cuerpo: "fecha de la última medición InBody vista" }), qué dice la tarjeta y cuándo sale. Python decide qué se celebra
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
      carrera: (x) => [T("sitio.celebra.l_carrera", { km: fmt(x.km, 2), tiempo: CELEBRA.reloj(x.tiempo_s) })],
      semana: (x) => [T(x.sesiones === 1 ? "sitio.celebra.l_cumpliste_uno" : "sitio.celebra.l_cumpliste", { n: x.sesiones })],
      record: (x) => [T("sitio.celebra.l_tiempo", { tiempo: CELEBRA.reloj(x.ahora_s) }), T("sitio.celebra.l_antes", { tiempo: CELEBRA.reloj(x.antes_s) })],
      sesion: (x) => [T("sitio.celebra.l_hecha", { nombre: x.nombre, min: x.minutos })],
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

  // ---------- memoria del teléfono ----------

  const llaveDe = () => {
    const l = ((((typeof ui === "function" ? ui() : {}).primer_inicio || {}).barras) || {}).llave;
    return l === undefined || l === null ? null : `celebrado-${l}`;
  };
  /** { hoy?: {id: fecha}, cuerpo?: "fecha" } | null (primera vez: sin registro, o roto) | undefined (el teléfono no deja leer).
   *  Un registro de antes sin `cuerpo` es primera vez para cuerpo; uno sin `hoy` (lo creó Cuerpo), primera vez para Hoy. */
  const leer = (llave) => {
    let texto;
    try { texto = localStorage.getItem(llave); } catch (e) { return undefined; }
    try {
      const v = JSON.parse(texto);
      const objeto = (x) => !!x && typeof x === "object" && !Array.isArray(x);
      return objeto(v) && (objeto(v.hoy) || typeof v.cuerpo === "string") ? v : null;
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
  /** Fecha de la última medición InBody que trae el data.json ("" si no hay: cualquier medición futura será nueva). */
  const fechaCuerpo = (d) => ((d.celebraciones || {}).cuerpo || {}).fecha || "";

  // ---------- DOM ----------

  const enApp = () => { const app = $("app"); return !(app && app.hidden) && !document.hidden; };
  /** Dónde sale una tarjeta: `donde()` es el nodo que la recibe arriba, `visible()` si se ve, `actual` la tarjeta en pantalla
   *  { ids, nodo, mostrada, cerrada }, `pendiente` lo que falta mostrar { contenido, anota } y `espera` el temporizador. */
  const LUGARES = {
    hoy: { donde: () => $("vista-hoy"), visible: () => { const v = $("vista-hoy"); return !!v && !v.hidden && enApp(); } },
    cuerpo: { donde: () => $("prog-cuerpo"), visible: () => { const c = $("prog-cuerpo"), p = $("vista-progreso"); return !!c && !c.hidden && !!p && !p.hidden && enApp(); } },
  };
  for (const l of Object.values(LUGARES)) Object.assign(l, { actual: null, pendiente: null, espera: 0 });
  let limpias = false;

  function disparar(l) {
    l.espera = 0;
    if (!l.pendiente || !l.visible()) return;
    const { contenido: c, anota } = l.pendiente;
    l.pendiente = null;
    const nueva = { ids: Object.keys(c.marcas), mostrada: true, cerrada: false, nodo: null };
    const t = CELEBRA.tarjeta({ titulo: c.titulo, lineas: c.lineas, escena: CELEBRA.escena(c.escena, c.datos),
      onFin: anota, onCerrar: () => { nueva.cerrada = true; anota(); } });
    nueva.nodo = t.nodo;
    const vieja = l.actual;
    l.actual = nueva;
    if (vieja && vieja.nodo && vieja.nodo.isConnected && !vieja.cerrada) vieja.nodo.replaceWith(t.nodo);
    else l.donde().prepend(t.nodo);
    t.abrir();
  }

  /** Arma o cancela la espera de cada lugar según se vea. Se llama al pintar, al cambiar de vista y al volver a la app. */
  function revisar() {
    for (const l of Object.values(LUGARES)) {
      if (!l.pendiente) continue;
      if (l.visible()) { if (!l.espera) l.espera = setTimeout(() => disparar(l), ESPERA_MS); }
      else { clearTimeout(l.espera); l.espera = 0; }
    }
  }

  /** Deja listo el lugar tras pintar: la tarjeta que ya estaba vuelve en su lugar (mismo nodo, sin animar) y `c` (contenido nuevo o
   *  null) queda pendiente si no es lo que ya se mostró. `anota` lo da por visto. */
  function preparar(l, c, anota) {
    if (l.actual && l.actual.mostrada && !l.actual.cerrada && l.donde()) l.donde().prepend(l.actual.nodo);
    const yaMostrado = !!c && !!l.actual && Object.keys(c.marcas).every((id) => l.actual.ids.includes(id));
    l.pendiente = c && !yaMostrado ? { contenido: c, anota } : null;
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

  return { podar, marcas, nuevas, contenido, contenidoCuerpo, pintar, pintarCuerpo, revisar };
})();
