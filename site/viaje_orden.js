// Tu viaje en orden (Baja California; docs/PLAN_VIAJES_EN_ORDEN.md, B3): el mapa grande de todo el viaje, el mapa del pedazo en que vas,
// la lista de etapas en orden y la acción de la etapa que se toca (hacer, repetir o terminar la anterior). Python decide todo
// (`orden.viajes[]` de GET /api/viaje y /api/grupos/<id>/viaje); aquí solo se dibuja. Se pide con Tu viaje, tras viaje_pasaporte.js.
// Cada etapa se cuenta por su forma además de su color: hecha (palomita), en curso (anillo con punto), abierta (círculo vacío),
// cerrada (cuadrito).
const VIAJE_ORDEN = (() => {
  const ANCHO = 360;
  const HIT = 24;   // half the side of the tappable area of a stage: 48 px, more than the 44 px of a finger
  const ALTO_GRANDE = 440;
  const ALTO_PIEZA = 280;
  const TRAZOS = ["var(--viaje-camino)", "var(--viaje-g2)", "var(--viaje-g5)", "var(--viaje-rosa)"];
  const DIRECCIONES = [[1, 0], [-1, 0], [0, -1], [0, 1], [0.7, -0.8], [-0.7, -0.8], [0.7, 0.8], [-0.7, 0.8]];
  const km = (n) => U.cuanto(n);
  const ultimo = (lista) => lista[lista.length - 1];
  const nombreMeta = (e) => ultimo(e.pueblos).nombre;

  /** lon/lat -> x/y del mapa: la misma escala en los dos ejes (la longitud se encoge con la latitud), el dibujo centrado. */
  function proyeccion(puntos, ancho, alto, margenX, margenY) {
    const latMedia = puntos.reduce((suma, p) => suma + p[1], 0) / puntos.length;
    const coseno = Math.cos((latMedia * Math.PI) / 180);
    const xs = puntos.map((p) => p[0] * coseno);
    const ys = puntos.map((p) => -p[1]);
    const [x0, x1] = [Math.min(...xs), Math.max(...xs)];
    const [y0, y1] = [Math.min(...ys), Math.max(...ys)];
    const escala = Math.min((ancho - 2 * margenX) / Math.max(x1 - x0, 1e-6), (alto - 2 * margenY) / Math.max(y1 - y0, 1e-6));
    return (lon, lat) => [ancho / 2 + (lon * coseno - (x0 + x1) / 2) * escala, alto / 2 + (-lat - (y0 + y1) / 2) * escala];
  }
  const trazo = (puntos) => "M" + puntos.map((p) => `${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join("L");

  /** La línea de una etapa como [lon, lat, km]: su salida y sus pueblos. */
  const lineaDe = (e) => [[e.salida.lon, e.salida.lat, 0], ...e.pueblos.map((p) => [p.lon, p.lat, p.km])];

  /** La línea de la etapa hasta `kms` km (el punto exacto al final), para pintar lo recorrido. */
  function hastaKm(linea, kms) {
    const salida = [linea[0]];
    for (let i = 1; i < linea.length; i++) {
      const [a, b] = [linea[i - 1], linea[i]];
      if (kms >= b[2]) {
        salida.push(b);
        continue;
      }
      const u = Math.max(0, (kms - a[2]) / Math.max(b[2] - a[2], 1e-6));
      salida.push([a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, kms]);
      break;
    }
    return salida;
  }

  /** Letreros sin encimarse: para cada punto prueba posiciones alrededor y se queda con la más barata (fuera del mapa, sobre otro letrero,
   *  sobre un punto o sobre la línea cuestan; lejos cuesta un poco). */
  function colocarLetreros(svg, puntos, lineas, ancho, alto, tam, estorbos = []) {
    const ocupado = [...puntos.map((p) => [p.x - p.r - 2, p.y - p.r - 2, p.x + p.r + 2, p.y + p.r + 2]), ...estorbos];
    const cruce = (a, b, i) => Math.max(0, Math.min(a[i + 2], b[i + 2]) - Math.max(a[i], b[i]));
    const traslape = (a, b) => cruce(a, b, 0) * cruce(a, b, 1);
    const muestrasDe = (linea) => linea.slice(1).flatMap((q, i) => Array.from({ length: 24 }, (_, k) =>
      [linea[i][0] + (q[0] - linea[i][0]) * (k / 24), linea[i][1] + (q[1] - linea[i][1]) * (k / 24)]));
    const muestras = lineas.flatMap(muestrasDe);
    const conTexto = puntos.filter((p) => p.texto).sort((a, b) => b.r - a.r);
    conTexto.forEach((p) => {
      const largo = p.texto.length * tam * 0.66;
      let mejor = null;
      [0, 9, 20, 32].forEach((lejos) => DIRECCIONES.forEach(([dx, dy], n) => {
        const d = p.r + 5 + lejos;
        const cx = p.x + dx * d + (dx > 0 ? largo / 2 : dx < 0 ? -largo / 2 : 0);
        const cy = p.y + dy * (d + tam / 2);
        const caja = [cx - largo / 2, cy - tam * 0.55, cx + largo / 2, cy + tam * 0.55];
        const fueraX = Math.max(0, 4 - caja[0]) + Math.max(0, caja[2] - ancho + 4);
        const fuera = fueraX + Math.max(0, 4 - caja[1]) + Math.max(0, caja[3] - alto + 4);
        const sobreLinea = muestras.filter((m) => m[0] > caja[0] && m[0] < caja[2] && m[1] > caja[1] && m[1] < caja[3]).length;
        const costo = fuera * 400 + ocupado.reduce((suma, o) => suma + traslape(caja, o) * 40, 0) + lejos * 5 + n * 0.4 + sobreLinea * 5;
        if (!mejor || costo < mejor.costo) mejor = { costo, caja, cx, cy, lejos };
      }));
      ocupado.push(mejor.caja);
      if (mejor.lejos > 9) {
        const [a, b] = [Math.max(mejor.caja[0], Math.min(mejor.caja[2], p.x)), Math.max(mejor.caja[1], Math.min(mejor.caja[3], p.y))];
        svg.append(sv("path", { d: trazo([[p.x, p.y], [a, b]]), stroke: "var(--ink)", "stroke-width": 1, opacity: 0.6 }));
      }
      svg.append(sv("text", {
        x: mejor.cx, y: mejor.cy + tam * 0.35, "text-anchor": "middle", "font-size": tam, "font-weight": p.fuerte ? 700 : 400,
        fill: "var(--ink)", stroke: "var(--page)", "stroke-width": 3, "paint-order": "stroke", "stroke-linejoin": "round",
        "aria-hidden": "true",
      }, p.texto));
    });
  }

  /** El dibujito del final de una etapa, según su estado: hecha, en curso, abierta, a medias o cerrada; la meta lleva un anillo dorado. */
  function glifoDe(e, r) {
    const partes = [];
    if (e.meta) partes.push(sv("circle", { r: r + 3.5, fill: "none", stroke: "var(--festejo)", "stroke-width": 2.5 }));
    if (e.estado === "cerrada") {
      partes.push(sv("rect", { x: -r, y: -r, width: 2 * r, height: 2 * r, rx: 3, fill: "var(--grid)",
        stroke: "var(--muted)", "stroke-width": 2 }));
      partes.push(sv("path", { d: `M${-r * 0.5} 0H${r * 0.5}`, stroke: "var(--muted)", "stroke-width": 2, "stroke-linecap": "round" }));
    } else if (e.estado === "hecha") {
      partes.push(sv("circle", { r, fill: "var(--accent)", stroke: "var(--ink)", "stroke-width": 1.5 }));
      partes.push(sv("path", { d: `M${-r * 0.45} ${r * 0.05}L${-r * 0.1} ${r * 0.4}L${r * 0.5} ${-r * 0.35}`, fill: "none",
        stroke: "var(--on-accent)", "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round" }));
    } else if (e.estado === "en_curso") {
      partes.push(sv("circle", { r, fill: "var(--surface)", stroke: "var(--accent)", "stroke-width": 3.5 }));
      partes.push(sv("circle", { r: r * 0.35, fill: "var(--accent)" }));
    } else {
      partes.push(sv("circle", { r, fill: "var(--surface)", stroke: "var(--ink)", "stroke-width": 2 }));
      if (e.estado === "a_medias") partes.push(sv("path", { d: `M${-r} 0A${r} ${r} 0 0 1 ${r} 0Z`, fill: "var(--accent)", opacity: 0.55 }));
    }
    return partes;
  }

  const estadoTexto = (e) => T(`sitio.viaje.orden.estado_${e.estado}`);
  const etiquetaEtapa = (e) => `${e.nombre}, ${estadoTexto(e)}${e.meta ? `, ${T("sitio.viaje.orden.es_meta")}` : ""}`;

  /** El mapa de todo el viaje (`pieza` null) o de un pedazo. Devuelve {svg}; tocar una etapa llama `ops.tocar(id)`. Los botones de las
   *  etapas van al final (encima de todo: nada los tapa) y el resto no recibe toques. */
  function mapa(trip, pieza, ops) {
    const alto = pieza === null ? ALTO_GRANDE : ALTO_PIEZA;
    const etapas = pieza === null ? trip.etapas : trip.etapas.filter((e) => e.pieza === pieza);
    const lineas = etapas.map(lineaDe);
    const geo = [[etapas[0].salida.lon, etapas[0].salida.lat], ...lineas.flatMap((l) => l.map((p) => [p[0], p[1]]))];
    const xy = proyeccion(geo, ANCHO, alto, pieza === null ? 64 : 58, 34);
    const aXY = (p) => xy(p[0], p[1]);
    const rotulo = pieza === null ? T("sitio.viaje.orden.mapa_todo", { viaje: trip.nombre })
      : T("sitio.viaje.orden.mapa_pieza", { n: pieza + 1 });
    const svg = sv("svg", { viewBox: `0 0 ${ANCHO} ${alto}`, role: "group", "aria-label": rotulo, class: "vo-mapa" });
    svg.append(sv("rect", { width: ANCHO, height: alto, fill: "var(--viaje-mar)" }));
    svg.append(sv("path", { d: trazo(trip.mapa.costa.map(([lon, lat]) => xy(lon, lat))) + "Z", fill: "var(--viaje-tierra)",
      stroke: "var(--viaje-orilla)", "stroke-width": 1.5, "stroke-linejoin": "round" }));
    const puntosXY = lineas.map((l) => l.map(aXY));
    etapas.forEach((e, i) => {
      const color = TRAZOS[e.pieza % TRAZOS.length];
      svg.append(sv("path", { d: trazo(puntosXY[i]), fill: "none", stroke: color, "stroke-width": 3, "stroke-linecap": "round",
        "stroke-dasharray": "0.1 7", opacity: 0.9 }));
      const recorrido = e.estado === "hecha" ? e.km : e.estado === "cerrada" ? 0 : e.km_hechos;
      if (recorrido <= 0) return;
      svg.append(sv("path", { d: trazo(hastaKm(lineas[i], recorrido).map(aXY)), fill: "none", stroke: color, "stroke-width": 4.5,
        "stroke-linecap": "round", "stroke-linejoin": "round" }));
    });
    const puntos = [];
    const radioPueblo = pieza === null ? 2.5 : 4;
    etapas.forEach((e) => e.pueblos.slice(0, -1).forEach((p) => {
      const [x, y] = xy(p.lon, p.lat);
      const relleno = p.pasado ? "var(--accent)" : "var(--surface)";   // a town already passed looks passed
      svg.append(sv("circle", { cx: x, cy: y, r: radioPueblo, fill: relleno, stroke: "var(--ink)", "stroke-width": 1.5 }));
      puntos.push({ x, y, r: radioPueblo + 1, texto: pieza === null ? "" : p.nombre, fuerte: false });
    }));
    const [sx, sy] = xy(etapas[0].salida.lon, etapas[0].salida.lat);
    svg.append(sv("circle", { cx: sx, cy: sy, r: 5, fill: "var(--surface)", stroke: "var(--ink)", "stroke-width": 2 }));
    puntos.push({ x: sx, y: sy, r: 6, texto: etapas[0].salida.nombre, fuerte: true });
    const botones = [];
    etapas.forEach((e) => {
      const fin = ultimo(e.pueblos);
      const [x, y] = xy(fin.lon, fin.lat);
      const r = e.meta ? 9 : 7;
      const marca = e.id === ops.estado.sel ? sv("circle", { r: r + 8, fill: "none", stroke: "var(--focus)", "stroke-width": 2.5 }) : null;
      const foco = sv("circle", { r: r + 8, fill: "none", class: "vo-foco" });   // round, and only for the keyboard (CSS: :focus-visible)
      const boton = sv("g", { transform: `translate(${x.toFixed(1)} ${y.toFixed(1)})`, role: "button", tabindex: "0", class: "vo-nodo",
        "data-etapa": e.id, "aria-label": etiquetaEtapa(e), "aria-pressed": String(e.id === ops.estado.sel) },
      sv("circle", { r: HIT, fill: "transparent" }), marca, foco, ...glifoDe(e, r));
      boton.addEventListener("click", () => ops.tocar(e.id, false, ".vo-nodo"));
      boton.addEventListener("keydown", (ev) => {
        if (ev.key !== "Enter" && ev.key !== " ") return;
        ev.preventDefault();
        ops.tocar(e.id, false, ".vo-nodo");
      });
      botones.push(boton);
      puntos.push({ x, y, r: r + 4, texto: fin.nombre, fuerte: true });
    });
    const aqui = etapas.find((e) => e.id === trip.ruta_actual);
    const donde = aqui ? aXY(ultimo(hastaKm(lineaDe(aqui), Math.min(aqui.km_hechos, aqui.km)))) : null;
    const estorbos = donde ? [[donde[0] - 14, donde[1] - 42, donde[0] + 14, donde[1] + 4]] : [];   // the monito never covers a name
    colocarLetreros(svg, puntos, puntosXY, ANCHO, alto, pieza === null ? 13 : 12.5, estorbos);
    if (donde && typeof CORREDOR !== "undefined") {
      const mono = CORREDOR.monito(svg, ops.corredor || {});
      mono.coloca(donde[0], donde[1] - 3, pieza === null ? 0.4 : 0.5, 1);
      mono.pose("quieto", 0);
    }
    svg.append(...botones);
    return { svg };
  }

  /** La leyenda de formas del mapa: cada estado con su dibujito. */
  function leyenda() {
    const forma = (estado, meta) => {
      const caja = sv("svg", { viewBox: "-14 -14 28 28", "aria-hidden": "true", class: "vo-forma" });
      caja.append(...glifoDe({ estado, meta }, 7));
      return caja;
    };
    const fila = ["hecha", "en_curso", "abierta", "cerrada"].map((estado) =>
      h("li", {}, forma(estado, false), T(`sitio.viaje.orden.estado_${estado}`)));
    fila.push(h("li", {}, forma("abierta", true), T("sitio.viaje.orden.es_meta")));
    return h("ul", { class: "vo-leyenda", "aria-label": T("sitio.viaje.orden.leyenda") }, fila);
  }

  /** Lo que se hace con la etapa tocada: una sola acción. {texto, que: "hacer"|"repetir"|"cerrada"|"aqui", etapa?} */
  function accionDe(trip, e) {
    if (e.id === trip.ruta_actual) return { que: "aqui", texto: T("sitio.viaje.orden.aqui") };
    if (e.accion === "locked") return { que: "cerrada", texto: T("sitio.viaje.orden.cerrada", { etapa: e.terminar_primero.nombre }) };
    if (e.accion === "repeat") return { que: "repetir", texto: T("sitio.viaje.orden.repetir") };
    return { que: "hacer", texto: T("sitio.viaje.orden.hacer") };
  }

  /** El largo de la etapa en la versión elegida: el suyo si ya va en esa versión; si no, el de empezarla hoy en esa. */
  const largoEn = (e, version) => (e.version_etapa === version ? e.km : e.largos[version]);

  /** La línea de largo: «Entre todos: 109 km» (grupo) o «Solo: 36 km». */
  const lineaLargo = (grupo, largo) => T(grupo ? "sitio.viaje.orden.entre_todos" : "sitio.viaje.orden.solo", { km: km(largo) });

  /** The same line saying what the length is of: «Primera etapa, solo: 36 km» (`etapa` null) or «Loreto, solo: 33 km». */
  function lineaLargoDe(grupo, etapa, largo) {
    const clave = `sitio.viaje.orden.largo_${etapa ? "etapa" : "primera"}_${grupo ? "todos" : "solo"}`;
    return T(clave, { etapa: etapa ? etapa.nombre : "", km: km(largo) });
  }

  /** The arrival scene of a stage that is done (`e.escena`): the place and the stamp (bigger, with a gold edge, when the stage is a goal).
   *  false if it cannot open. */
  function abrirLlegada(trip, e, volver) {
    if (typeof ESCENAS === "undefined" || !e.escena) return false;
    const lugar = ultimo(e.pueblos);
    const dibujo = DIBUJOS.dib(lugar.dibujo);
    const llegada = { tipo: "llegada", id: e.escena, nombre: lugar.nombre, km: e.km, arte: dibujo, sello: dibujo };
    llegada.meta = !!e.meta;
    llegada.grupo = false;
    const alVer = () => anotarLlegada(trip, e);
    return !!ESCENAS.abrir({ salida: null, llegada, desde: "llegada", destino: lugar.nombre, falta_km: null, volver, onVisto: alVer });
  }

  /** What this phone has already seen of the arrivals of a trip: stage id plus times done, so a repeat plays again. */
  const llaveLlegadas = (trip) => `viaje-orden-llegadas-${trip.pais}`;
  function llegadasVistas(trip) {
    try {
      const guardado = JSON.parse(localStorage.getItem(llaveLlegadas(trip)));
      return Array.isArray(guardado) ? guardado : [];
    } catch (e) {
      return null;
    }
  }
  const marcaLlegada = (e) => `${e.id}-${e.veces}`;
  function anotarLlegada(trip, e) {
    const vistas = llegadasVistas(trip);
    if (vistas === null || vistas.includes(marcaLlegada(e))) return;
    try {
      localStorage.setItem(llaveLlegadas(trip), JSON.stringify([...vistas, marcaLlegada(e)]));
    } catch (error) {
      return;
    }
  }
  /** The arrival that just happened plays by itself once per phone (never on a phone that cannot remember: it would play every time). */
  function llegadaSola(trip) {
    const llego = trip.ultima_llegada;
    const e = llego ? trip.etapas.find((x) => x.id === llego.id) : null;
    const vistas = llegadasVistas(trip);
    if (!e || vistas === null || vistas.includes(marcaLlegada(e))) return;
    abrirLlegada(trip, e, null);
  }

  /** Quien no puede elegir ve quién sí (un grupo: quien administra; la primera semana de una etapa, cualquiera). */
  const quienElige = (ops) => h("p", { class: "vo-quien" }, ops.adminNombre
    ? T("sitio.viaje.orden.pide_a", { nombre: ops.adminNombre }) : T("sitio.viaje.orden.pide_admin"));

  /** The goal card (inline, at the top of the page, only as tall as it needs): the arrival at a goal and its two choices; at the end of the
   *  whole trip it says so, offers the other trips and tells that another lap goes on by itself. */
  function llegadaNodo(trip, ops) {
    const sigue = trip.siguiente_meta;
    const fin = trip.completo;
    const aqui = trip.etapas.find((e) => e.id === trip.ruta_actual);
    const titulo = fin ? T(ops.grupo ? "sitio.viaje.orden.terminaron" : "sitio.viaje.orden.terminaste", { viaje: trip.nombre })
      : T(ops.grupo ? "sitio.viaje.orden.llegaron" : "sitio.viaje.orden.llegaste", { meta: trip.ultima_llegada.nombre });
    const claveX = ops.grupo ? "sitio.viaje.orden.terminaron_x" : "sitio.viaje.orden.terminaste_x";
    const texto = fin ? T(claveX, { n: trip.etapas.length, etapa: aqui ? aqui.nombre : "" })
      : sigue ? T("sitio.viaje.orden.siguiente_meta", { meta: sigue.nombre, n: km(sigue.faltan) }) : "";
    const seguir = fin ? T("sitio.viaje.orden.otra_vuelta") : T("sitio.viaje.orden.seguir_a", { meta: sigue ? sigue.nombre : "" });
    const otro = DS.boton(T("sitio.viaje.orden.otro_viaje"), { id: "vo-otro", variante: fin ? undefined : "sec",
      onclick: () => ops.otroViaje() });
    const sigueBoton = DS.boton(seguir, { id: "vo-seguir", variante: fin ? "sec" : undefined,
      onclick: () => ops.elegir(trip.ruta_actual, trip.version) });
    const orden = fin ? [otro, sigueBoton] : [sigueBoton, otro];
    const botones = ops.puedeElegir ? h("div", { class: "vo-botones" }, ...orden) : quienElige(ops);
    return h("div", { class: "vo-llego", role: "status" }, h("h3", {}, titulo), texto ? h("p", {}, texto) : null, botones);
  }

  /** The stage under way in the page: name, state and the length it has (the sheet and the list say the rest). */
  function textoRepite(trip, ops) {
    const r = trip.repite;
    const clave = ops.grupo ? "sitio.viaje.orden.g_repite" : "sitio.viaje.orden.repite";
    return T(clave, { etapa: r.nombre, n: km(r.km_hechos), total: km(r.km) });
  }
  const textoTeEspera = (trip, ops) => T(ops.grupo ? "sitio.viaje.orden.g_te_espera" : "sitio.viaje.orden.te_espera",
    { meta: trip.siguiente_meta.nombre, n: km(trip.hoy.km), total: km(trip.hoy.total) });
  const textoIbas = (trip, ops) => {
    const r = trip.retoma;
    if (!(r.km_hechos > 0)) return T("sitio.viaje.orden.sigue_etapa", { etapa: r.nombre, total: km(r.km) });
    return T(ops.grupo ? "sitio.viaje.orden.g_ibas" : "sitio.viaje.orden.ibas", { etapa: r.nombre, n: km(r.km_hechos), total: km(r.km) });
  };

  /** Correr | Caminar de la etapa que se va a hacer (siempre el mismo segmento: no cambia el alto). */
  function versionNodo(trip, ops, alCambiar) {
    return DS.segmento({
      id: "vo-version", etiqueta: T("sitio.viaje.version_etq"), activo: ops.estado.version || trip.version, clase: "vo-version",
      modo: "grupo",
      opciones: [{ id: "correr", texto: T("sitio.viaje.version_correr") }, { id: "caminar", texto: T("sitio.viaje.version_caminar") }],
      onCambio: (id) => {
        ops.estado.version = id;
        alCambiar("vo-version");
      },
    });
  }

  /** La lista de etapas: cada fila es un botón que toca la etapa (lo mismo que tocarla en el mapa). `desde` = su lugar en el viaje. */
  function lista(trip, etapas, ops, etiqueta) {
    const filas = etapas.map((e) => {
      const dibujo = h("span", { class: "vo-dib", "aria-hidden": "true" });
      dibujo.innerHTML = `<svg viewBox="-30 -52 60 60" focusable="false">${DIBUJOS.dib(ultimo(e.pueblos).dibujo)}</svg>`;
      const linea2 = [km(e.km) + " " + U.label(), T(`sitio.viaje.orden.estado_${e.estado}`), e.meta ? T("sitio.viaje.orden.es_meta") : ""];
      const boton = h("button", {
        type: "button", class: `vo-fila vo-${e.estado}${e.meta ? " vo-es-meta" : ""}`, "data-etapa": e.id,
        "aria-pressed": String(e.id === ops.estado.sel), "aria-label": etiquetaEtapa(e), onclick: () => ops.tocar(e.id, false, ".vo-fila"),
      }, h("i", { class: "vo-num" }, String(trip.etapas.indexOf(e) + 1)), dibujo,
      h("span", { class: "vo-nom" }, h("b", {}, e.nombre), h("small", {}, linea2.filter(Boolean).join(" · "))),
      h("span", { class: "vo-glifo", "aria-hidden": "true" }, glifoSvg(e)));
      return h("li", {}, boton);
    });
    return h("ol", { class: "vo-etapas", "aria-label": etiqueta }, filas);
  }
  function glifoSvg(e) {
    const caja = sv("svg", { viewBox: "-14 -14 28 28", class: "vo-forma" });
    caja.append(...glifoDe(e, 7));
    return caja;
  }

  /** El arranque (todavía no va en este viaje): lo que dejó (o el largo de la primera etapa), la versión y un solo botón. */
  function arrancarNodo(trip, ops) {
    const reanuda = trip.retoma ? trip.etapas.find((e) => e.id === trip.retoma.id) : null;
    const primera = reanuda || trip.etapas[0];
    const version = ops.estado.version || trip.version;
    const clave = trip.retoma ? "sitio.viaje.orden.seguir_viaje" : "sitio.viaje.orden.empezar";
    const texto = T(ops.grupo ? `${clave}_g` : clave);
    const largo = h("p", { class: "vo-detalle" }, lineaLargoDe(ops.grupo, reanuda, largoEn(primera, version)));
    if (!ops.puedeElegir) return h("div", { class: "vo-et" }, largo, quienElige(ops));
    return h("div", { class: "vo-et" }, largo,
      h("div", { class: "vo-botones" }, DS.boton(texto, { id: "vo-empezar", onclick: () => ops.elegir("", version) }),
        versionNodo(trip, ops, (foco) => ops.dibujar(foco))));
  }

  /** Pinta el viaje en orden `trip` (un elemento de `d.orden.viajes`) en `raiz`.
   *  `ops`: { grupo, csrf, url, puedeElegir, adminNombre, personas, pedir(url, csrf, campos), confirmar(...), repintar(json), otroViaje(),
   *  selector(), nivel()?, pasaporte()? (Mapa | Pasaporte), viajes() (los viajes que se pueden elegir), irAViaje(id), corredor?,
   *  estado (persiste entre pintadas: {sel, version, todas, nivel}), alElegir(json), mensaje, entraste } */
  function pintar(raiz, trip, ops) {
    document.querySelectorAll("dialog.vo-hoja").forEach((viejo) => {
      viejo.dataset.muerta = "1";
      viejo.close();
      viejo.remove();
    });
    const aviso = h("p", { class: ops.mensaje ? "v-aviso v-ok" : "v-aviso", role: "alert" }, ops.mensaje || "");
    const estado = ops.estado;
    estado.sel = null;
    let enviando = false;
    const hoja = h("dialog", { class: "dialogo vo-hoja", "aria-label": trip.nombre });
    const enfocar = (selector) => {
      const meta = selector ? document.querySelector(selector) : null;
      if (meta) meta.focus({ preventScroll: true });
    };
    const dibujar = (foco) => {
      raiz.replaceChildren(contenido());
      enfocar(foco ? `#${foco}, ${foco}` : null);
    };
    async function mandar(ruta, version) {
      if (enviando) return;
      enviando = true;
      aviso.textContent = "";
      raiz.classList.add("ocupado");
      try {
        const nuevo = await ops.pedir(ops.url, ops.csrf, { pais: trip.pais, ruta, version });
        enviando = false;
        raiz.classList.remove("ocupado");
        estado.sel = null;
        estado.version = null;
        ops.alElegir(nuevo);
        ops.repintar(nuevo);
      } catch (e) {
        enviando = false;
        raiz.classList.remove("ocupado");
        aviso.textContent = e && e.status === 400 ? T("sitio.viaje.no_se_puede") : textoError(e, "sitio.viaje.fallo");
        if (hoja.open) hoja.close();
      }
    }

    // ---- the sheet: the stage tapped (name, length, fact, state, the one action) or the list of trips ----
    const cerrarHoja = () => {
      if (hoja.open) hoja.close();
    };
    function cuerpoEtapa(e) {
      const acc = accionDe(trip, e);
      const version = estado.version || trip.version;
      const detalle = [T(`sitio.viaje.orden.estado_${e.estado}`), lineaLargo(ops.grupo, largoEn(e, version))];
      if (e.veces > 1) detalle.push(T("sitio.viaje.orden.veces", { n: e.veces }));
      const etiquetaVer = T("sitio.viaje.orden.ver_llegada", { lugar: nombreMeta(e) });
      const ver = e.escena && typeof ESCENAS !== "undefined"
        ? h("button", { type: "button", class: "vo-quitar vo-ver", "aria-label": etiquetaVer,
          onclick: (ev) => abrirLlegada(trip, e, ev.currentTarget) }, `▶ ${etiquetaVer}`) : null;
      return [h("p", { class: "vo-detalle" }, detalle.join(" · ")), h("p", { class: "vo-dato" }, e.dato), ver,
        accionBoton(e, acc)].filter(Boolean);
    }
    function accionBoton(e, acc) {
      if (acc.que === "aqui") return h("p", { class: "vo-aqui" }, acc.texto);
      if (!ops.puedeElegir) return quienElige(ops);
      if (acc.que === "cerrada") {
        const cerrada = DS.boton(acc.texto, { id: "vo-accion", variante: "sec", "aria-disabled": "true",
          onclick: () => opsPantalla.tocar(e.terminar_primero.id, true) });
        return h("div", { class: "vo-botones" }, cerrada);
      }
      const hacer = DS.boton(acc.texto, { id: "vo-accion", onclick: () => cambiar(e) });
      return h("div", { class: "vo-botones" }, hacer, versionNodo(trip, ops, () => llenarHoja()));
    }
    function cuerpoViajes() {
      const filas = ops.viajes().map((x) => h("li", {}, h("button", { type: "button", class: "vo-viaje", "data-viaje": x.id,
        "aria-current": x.aqui ? "true" : null, onclick: () => { hoja.dataset.muerta = "1"; hoja.close(); ops.irAViaje(x.id); } },
      h("b", {}, x.nombre), h("small", {}, x.linea || ""))));
      return [h("ul", { class: "vo-viajes" }, filas)];
    }
    function llenarHoja() {
      const e = trip.etapas.find((x) => x.id === estado.sel);
      const lista = estado.hoja === "viajes";
      const titulo = lista ? T("sitio.viaje.orden.otro_t") : e ? e.nombre : "";
      const cerrar = h("button", { type: "button", class: "vo-quitar", "aria-label": T("sitio.viaje.orden.hoja_cerrar"),
        onclick: cerrarHoja }, "×");
      hoja.setAttribute("aria-label", titulo);
      hoja.replaceChildren(h("div", { class: "vo-et" }, h("div", { class: "vo-et-cab" }, h("h3", {}, titulo), cerrar),
        ...(lista ? cuerpoViajes() : e ? cuerpoEtapa(e) : [])));
    }
    function abrirHoja() {
      llenarHoja();
      if (!hoja.open) hoja.showModal();
    }
    hoja.addEventListener("click", (ev) => { if (ev.target === hoja) cerrarHoja(); });
    hoja.addEventListener("close", () => {
      if (hoja.dataset.muerta) return;
      const origen = estado.origen;
      const eraViajes = estado.hoja === "viajes";
      estado.sel = null;
      estado.hoja = null;
      dibujar(null);
      enfocar(eraViajes ? "#vo-otro" : origen);
    });
    window.addEventListener("hashchange", () => {
      hoja.dataset.muerta = "1";
      cerrarHoja();
    }, { once: true });
    document.body.append(hoja);

    const opsPantalla = {
      ...ops,
      dibujar,
      tocar: (id, soloVer, desde = ".vo-nodo") => {
        if (!trip.activo) return;   // before starting there is nothing to do with a stage: the start block is the only action
        const mismo = estado.sel === id && hoja.open;
        estado.sel = mismo && !soloVer ? null : id;
        estado.hoja = null;
        if (!soloVer) estado.origen = `${desde}[data-etapa="${id}"]`;
        if (estado.sel === null) {
          cerrarHoja();
          return;
        }
        dibujar(null);
        abrirHoja();
      },
      elegir: (id, version) => mandar(id, version),
      otroViaje: () => {
        estado.hoja = "viajes";
        estado.sel = null;
        abrirHoja();
      },
    };
    function cambiar(e) {
      const version = estado.version || trip.version;
      const quien = trip.etapas.find((x) => x.id === trip.ruta_actual);
      if (!ops.grupo || !quien || !ops.personas || ops.personas < 2) return mandar(e.id, version);
      const llevan = quien.km_hechos >= 0.1 ? km(quien.km_hechos) : null;
      const sigue = e.km_hechos >= 0.1 && e.estado === "a_medias";
      const guarda = llevan ? "sitio.viaje.orden.confirma_guarda" : "sitio.viaje.orden.confirma_nada";
      const sigueClave = `sitio.viaje.orden.confirma_sigue${llevan ? "" : "_nada"}`;
      const claves = trip.mueve ? "sitio.viaje.orden.confirma_mueve" : sigue ? sigueClave : guarda;
      const texto = T(claves, { km: llevan, de: quien.nombre, a: e.nombre, n: ops.personas, km_a: km(e.km_hechos) });
      let confirmado = false;
      ops.confirmar(T("sitio.viaje.orden.confirma_t"), texto, T("sitio.viaje.orden.confirma_si"), T("sitio.viaje.abandonar_no"),
        () => { confirmado = true; mandar(e.id, version); }, () => { if (!confirmado) enfocar("#vo-accion"); });
    }

    // ---- the page: the title and the goal, the goal card, the piece map, its stages, the whole trip ----
    function metaNodos() {
      const aqui = trip.etapas.find((e) => e.id === trip.ruta_actual);
      const meta = trip.siguiente_meta;
      const textoMeta = (m) => T("sitio.viaje.orden.meta_faltan", { lugar: m.nombre, n: km(m.faltan) });
      const textoEntraste = (x) => T("sitio.viaje.orden.entraste", { n: x.etapa, de: x.de, destino: x.destino });
      const textoEtapa = (e) => T("sitio.viaje.orden.etapa_n", { n: trip.etapas.indexOf(e) + 1, de: trip.etapas.length, nombre: e.nombre });
      if (trip.activo && aqui && trip.repite) {
        return [h("p", { class: "vo-meta", id: "vo-meta" }, textoRepite(trip, ops)),
          h("p", { class: "vo-sub" }, textoTeEspera(trip, ops))];
      }
      if (trip.activo && aqui) {
        return [h("p", { class: "vo-meta", id: "vo-meta" }, meta ? textoMeta(meta) : ""),
          h("p", { class: "vo-sub" }, ops.entraste ? textoEntraste(ops.entraste) : textoEtapa(aqui))];
      }
      if (trip.retoma) return [h("p", { class: "vo-meta" }, textoIbas(trip, ops))];
      const version = estado.version || trip.version;
      const total = trip.etapas.reduce((suma, e) => suma + largoEn(e, version), 0);
      return [h("p", { class: "vo-meta" }, T("sitio.viaje.orden.resumen", { n: trip.etapas.length, km: U.total(total) })),
        h("p", { class: "vo-sub" }, T(ops.grupo ? "sitio.viaje.orden.sin_empezar_g" : "sitio.viaje.orden.sin_empezar"))];
    }
    function etapasNodos() {
      const pieza = trip.pieza_actual;
      const deLaPieza = trip.etapas.filter((e) => e.pieza === pieza);
      const resto = trip.etapas.filter((e) => e.pieza !== pieza);
      const abierta = !!estado.todas;
      const boton = h("button", { type: "button", class: "vo-ver-todas", id: "vo-todas", "aria-expanded": String(abierta),
        "aria-controls": "vo-resto", onclick: () => {
          estado.todas = !estado.todas;
          dibujar("vo-todas");
        } }, T("sitio.viaje.orden.ver_todas", { n: trip.etapas.length }));
      const otras = h("div", { id: "vo-resto", hidden: abierta ? null : "hidden" },
        h("h4", { class: "vo-h" }, T("sitio.viaje.orden.otras_etapas")), lista(trip, resto, opsPantalla, T("sitio.viaje.orden.lista")));
      return [lista(trip, deLaPieza, opsPantalla, T("sitio.viaje.orden.lista")), resto.length ? boton : null, resto.length ? otras : null];
    }
    function contenido() {
      if (ops.nivel && ops.pasaporte && estado.nivel === "pasaporte") {
        return h("div", { class: "v-raiz vo-raiz" }, ops.nivel(), ops.pasaporte());
      }
      const pieza = trip.pieza_actual;
      const grande = mapa(trip, null, opsPantalla);
      const chico = mapa(trip, pieza, opsPantalla);
      const piezaMeta = trip.piezas[pieza].meta.nombre;
      const llego = trip.activo && trip.llego_meta ? llegadaNodo(trip, opsPantalla) : null;
      return h("div", { class: "v-raiz vo-raiz" },
        ops.nivel ? ops.nivel() : null,
        ops.selector(),
        h("section", { class: "v-card vo-card" },
          h("h2", { class: "vo-t" }, trip.nombre),
          ...metaNodos(),
          llego,
          trip.activo ? null : arrancarNodo(trip, opsPantalla),
          h("h3", { class: "vo-h" }, T("sitio.viaje.orden.pieza_t", { n: pieza + 1, de: trip.piezas.length, meta: piezaMeta })),
          chico.svg, leyenda(),
          ...etapasNodos(),
          h("h3", { class: "vo-h" }, T("sitio.viaje.orden.mapa_grande_t", { n: trip.piezas.length })),
          grande.svg, aviso));
    }
    dibujar(null);
    llegadaSola(trip);
  }

  return { pintar, mapa, proyeccion, hastaKm, colocarLetreros, glifoDe, textoIbas };
})();
