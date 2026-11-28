// Celebraciones en Hoy: qué hay de nuevo para ESTE teléfono (localStorage `celebrado-<llave>`), qué dice la tarjeta y cuándo sale.
// Python decide qué se celebra (`datos.celebraciones.hoy`); aquí solo se compara con lo ya visto. Sin llave (coach, build local) o sin
// almacenamiento no hay nada. La lógica pura (`podar`, `nuevas`, `contenido`) va aparte del DOM (`pintar`, `revisar`).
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

  /** Lo que dice la tarjeta: { escena, titulo, lineas, marcas } o null si no hay nada. `nuevas` ya viene en orden de prioridad.
   *  Semana > sesiones. Las sesiones que cubre una semana nueva no se repiten como líneas; las de otra semana sí. */
  const contenido = (nuevas_) => {
    if (!nuevas_.length) return null;
    const semanas = nuevas_.filter((x) => x.tipo === "semana");
    const cubiertas = new Set(semanas.flatMap((x) => x.cubre || []));
    const sesiones = nuevas_.filter((x) => x.tipo === "sesion" && !cubiertas.has(x.id));
    const linea = (s) => T("sitio.celebra.l_hecha", { nombre: s.nombre, min: s.minutos });
    const tituloSemana = (x) => T(x.pasada ? "sitio.celebra.t_semana_pasada" : "sitio.celebra.t_semana");
    let titulo, lineas, escena = "sesion";
    if (semanas.length) {
      const [mayor, ...otras] = semanas;
      escena = "semana";
      titulo = tituloSemana(mayor);
      lineas = [T(mayor.sesiones === 1 ? "sitio.celebra.l_cumpliste_uno" : "sitio.celebra.l_cumpliste", { n: mayor.sesiones }),
        ...otras.map(tituloSemana), ...sesiones.map(linea)];
    } else if (sesiones.length) {
      titulo = sesiones.length === 1 ? T("sitio.celebra.t_sesion") : T("sitio.celebra.t_sesiones", { n: sesiones.length });
      lineas = sesiones.map(linea);
    } else {
      return null;   // solo había sesiones ya cubiertas: nada que decir (se anotan igual al pintar)
    }
    return { escena, titulo, lineas, marcas: marcas(nuevas_) };
  };

  // ---------- memoria del teléfono ----------

  const llaveDe = () => {
    const l = ((((typeof ui === "function" ? ui() : {}).primer_inicio || {}).barras) || {}).llave;
    return l === undefined || l === null ? null : `celebrado-${l}`;
  };
  /** { hoy: {id: fecha} } | null (primera vez: sin registro, o roto) | undefined (el teléfono no deja leer). */
  const leer = (llave) => {
    let texto;
    try { texto = localStorage.getItem(llave); } catch (e) { return undefined; }
    try {
      const v = JSON.parse(texto);
      return v && typeof v.hoy === "object" && v.hoy && !Array.isArray(v.hoy) ? v : null;
    } catch (e) { return null; }
  };
  const guardar = (llave, v) => { try { localStorage.setItem(llave, JSON.stringify(v)); return true; } catch (e) { return false; } };
  /** Quita las llaves de la animación anterior (semana-vista-*). */
  const limpiarViejas = () => {
    try {
      for (const k of Object.keys(localStorage).filter((x) => x.startsWith("semana-vista-"))) localStorage.removeItem(k);
    } catch (e) { /* sin almacenamiento: nada que limpiar */ }
  };
  const hoyIso = (d) => ((d && d.generado) || "").slice(0, 10) || new Date().toISOString().slice(0, 10);
  const anotar = (llave, nuevasMarcas, hoy) => {
    const reg = leer(llave);
    if (reg === undefined) return;
    guardar(llave, { ...(reg || {}), hoy: podar({ ...((reg || {}).hoy || {}), ...nuevasMarcas }, hoy) });
  };

  // ---------- DOM ----------

  let actual = null;      // la tarjeta en pantalla: { ids, marcas, nodo, mostrada, cerrada }
  let pendiente = null;   // lo que falta mostrar: { contenido, llave, hoy }
  let espera = 0;
  let limpias = false;

  const vista = () => $("vista-hoy");
  const visible = () => {
    const v = vista(), app = $("app");
    return !!v && !v.hidden && !(app && app.hidden) && !document.hidden;
  };

  function disparar() {
    espera = 0;
    if (!pendiente || !visible()) return;
    const { contenido: c, llave, hoy } = pendiente;
    pendiente = null;
    const ids = Object.keys(c.marcas);
    const lista = { ids, marcas: c.marcas, mostrada: true, cerrada: false, nodo: null };
    const visto = () => anotar(llave, c.marcas, hoy);
    const t = CELEBRA.tarjeta({ titulo: c.titulo, lineas: c.lineas, escena: CELEBRA.escena(c.escena),
      onFin: visto, onCerrar: () => { lista.cerrada = true; visto(); } });
    lista.nodo = t.nodo;
    const vieja = actual;
    actual = lista;
    if (vieja && vieja.nodo && vieja.nodo.isConnected && !vieja.cerrada) vieja.nodo.replaceWith(t.nodo);
    else vista().prepend(t.nodo);
    t.abrir();
  }

  /** Arma o cancela la espera según se vea Hoy. Se llama al pintar Hoy, al cambiar de vista y al volver a la app. */
  function revisar() {
    if (!pendiente) return;
    if (visible()) { if (!espera) espera = setTimeout(disparar, ESPERA_MS); }
    else { clearTimeout(espera); espera = 0; }
  }

  /** Al pintar Hoy (con `datos` ya listos y la vista recién armada). */
  function pintar(d) {
    if (!limpias) { limpias = true; limpiarViejas(); }
    const llave = llaveDe();
    if (!llave || !d.celebraciones) { pendiente = null; return; }
    const lista = d.celebraciones.hoy || [], hoy = hoyIso(d), reg = leer(llave);
    if (reg === undefined) { pendiente = null; return; }
    if (reg === null) {   // primera vez en este teléfono: solo anota
      guardar(llave, { hoy: podar(marcas(lista), hoy) });
      pendiente = null;
      return;
    }
    const nuevo = nuevas(lista, reg.hoy), c = contenido(nuevo);
    if (nuevo.length && !c) anotar(llave, marcas(nuevo), hoy);   // solo había sesiones que ya cubre otra semana
    // la tarjeta que ya estaba vuelve en su lugar, con el mismo nodo y sin animar
    if (actual && actual.mostrada && !actual.cerrada && vista()) vista().prepend(actual.nodo);
    const yaMostrado = actual && Object.keys(c ? c.marcas : {}).every((id) => actual.ids.includes(id));
    pendiente = c && !yaMostrado ? { contenido: c, llave, hoy } : null;
    clearTimeout(espera);
    espera = 0;
    revisar();
  }

  return { podar, marcas, nuevas, contenido, pintar, revisar };
})();
