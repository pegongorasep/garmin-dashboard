// Tu viaje en orden (Baja California; docs/PLAN_VIAJES_EN_ORDEN.md, B3): el mapa grande de todo el viaje, el mapa del pedazo en que vas,
// la lista de etapas en orden y la acción de la etapa que se toca (hacer, repetir o terminar la anterior). Python decide todo
// (`orden.viajes[]` de GET /api/viaje y /api/grupos/<id>/viaje); aquí solo se dibuja. Se pide con Tu viaje, después de viaje_pasaporte.js.
// Cada etapa se cuenta por su forma además de su color: hecha (palomita), en curso (anillo con punto), abierta (círculo vacío),
// cerrada (cuadrito).
const VIAJE_ORDEN = (() => {
  const ANCHO = 360;
  const ALTO_GRANDE = 440;
  const ALTO_PIEZA = 280;
  const TRAZOS = ["var(--viaje-camino)", "var(--viaje-g2)", "var(--viaje-g5)", "var(--viaje-rosa)"];
  const DIRECCIONES = [[1, 0], [-1, 0], [0, -1], [0, 1], [0.7, -0.8], [-0.7, -0.8], [0.7, 0.8], [-0.7, 0.8]];
  const num = (n) => {
    const r = Math.round(n * 10) / 10;
    return fmt(r, r % 1 ? 1 : 0);
  };
  const km = (n) => num(U.dist(n, 1));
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
  function colocarLetreros(svg, puntos, lineas, ancho, alto, tam) {
    const ocupado = puntos.map((p) => [p.x - p.r - 2, p.y - p.r - 2, p.x + p.r + 2, p.y + p.r + 2]);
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

  /** El mapa de todo el viaje (`pieza` null) o de un pedazo. Devuelve {svg}; tocar una etapa llama `ops.tocar(id)`. */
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
      svg.append(sv("circle", { cx: x, cy: y, r: radioPueblo, fill: "var(--surface)", stroke: "var(--ink)", "stroke-width": 1.5 }));
      puntos.push({ x, y, r: radioPueblo + 1, texto: pieza === null ? "" : p.nombre, fuerte: false });
    }));
    const [sx, sy] = xy(etapas[0].salida.lon, etapas[0].salida.lat);
    svg.append(sv("circle", { cx: sx, cy: sy, r: 5, fill: "var(--surface)", stroke: "var(--ink)", "stroke-width": 2 }));
    puntos.push({ x: sx, y: sy, r: 6, texto: etapas[0].salida.nombre, fuerte: true });
    etapas.forEach((e) => {
      const fin = ultimo(e.pueblos);
      const [x, y] = xy(fin.lon, fin.lat);
      const r = e.meta ? 9 : 7;
      const marca = e.id === ops.estado.sel ? sv("circle", { r: r + 8, fill: "none", stroke: "var(--focus)", "stroke-width": 2.5 }) : null;
      const boton = sv("g", { transform: `translate(${x.toFixed(1)} ${y.toFixed(1)})`, role: "button", tabindex: "0", class: "vo-nodo",
        "data-etapa": e.id, "aria-label": etiquetaEtapa(e), "aria-pressed": String(e.id === ops.estado.sel) },
      sv("circle", { r: 26, fill: "transparent" }), marca, ...glifoDe(e, r));
      boton.addEventListener("click", () => ops.tocar(e.id));
      boton.addEventListener("keydown", (ev) => {
        if (ev.key !== "Enter" && ev.key !== " ") return;
        ev.preventDefault();
        ops.tocar(e.id);
      });
      svg.append(boton);
      puntos.push({ x, y, r: r + 4, texto: fin.nombre, fuerte: true });
    });
    colocarLetreros(svg, puntos, puntosXY, ANCHO, alto, pieza === null ? 13 : 12.5);
    const aqui = etapas.find((e) => e.id === trip.ruta_actual);
    if (aqui && typeof CORREDOR !== "undefined") {
      const [x, y] = aXY(ultimo(hastaKm(lineaDe(aqui), Math.min(aqui.km_hechos, aqui.km))));
      const mono = CORREDOR.monito(svg, ops.corredor || {});
      mono.coloca(x, y - 3, pieza === null ? 0.4 : 0.5, 1);
      mono.pose("quieto", 0);
    }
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
  const lineaLargo = (grupo, largo) => T(grupo ? "sitio.viaje.orden.entre_todos" : "sitio.viaje.orden.solo", { km: U.total(largo) });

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

  /** Los dos botones de la llegada a una meta (siempre ya hay otra etapa en marcha: nada se bloquea). */
  function llegadaNodo(trip, ops) {
    const sigue = trip.siguiente_meta;
    const botones = ops.puedeElegir ? h("div", { class: "vo-botones" },
      DS.boton(T("sitio.viaje.orden.seguir_a", { meta: sigue.nombre }), { id: "vo-seguir",
        onclick: () => ops.elegir(trip.ruta_actual, trip.version) }),
      DS.boton(T("sitio.viaje.orden.otro_viaje"), { id: "vo-otro", variante: "sec", onclick: () => ops.otroViaje() })) : quienElige(ops);
    return h("div", { class: "vo-llego", role: "status" },
      h("h3", {}, T("sitio.viaje.orden.llegaste", { meta: trip.ultima_llegada.nombre })),
      h("p", {}, T("sitio.viaje.orden.siguiente_meta", { meta: sigue.nombre, n: num(U.dist(sigue.faltan, 1)) })),
      botones);
  }

  /** Quien no puede elegir ve quién sí (un grupo: quien administra; la primera semana de una etapa, cualquiera). */
  const quienElige = (ops) => h("p", { class: "vo-quien" }, ops.adminNombre
    ? T("sitio.viaje.orden.pide_a", { nombre: ops.adminNombre }) : T("sitio.viaje.orden.pide_admin"));

  /** El hueco de abajo del mapa (altura fija): la etapa tocada con su acción, la llegada a una meta, o la pista. */
  function accionNodo(trip, ops) {
    const e = trip.etapas.find((x) => x.id === ops.estado.sel);
    if (!e) {
      if (trip.llego_meta) return llegadaNodo(trip, ops);
      return h("p", { class: "vo-pista" }, T("sitio.viaje.orden.pista"));
    }
    const acc = accionDe(trip, e);
    const version = ops.estado.version || trip.version;
    const detalle = [T(`sitio.viaje.orden.estado_${e.estado}`), lineaLargo(ops.grupo, largoEn(e, version))];
    if (e.veces > 1) detalle.push(T("sitio.viaje.orden.veces", { n: e.veces }));
    const quitar = h("button", { type: "button", class: "vo-quitar", "aria-label": T("sitio.viaje.orden.quitar"),
      onclick: () => ops.tocar(e.id, false, ".vo-fila") }, "×");
    const etiquetaVer = T("sitio.viaje.orden.ver_llegada", { lugar: nombreMeta(e) });
    const ver = e.escena && typeof ESCENAS !== "undefined"
      ? h("button", { type: "button", class: "vo-quitar vo-ver", "aria-label": etiquetaVer,
        onclick: (ev) => abrirLlegada(trip, e, ev.currentTarget) }, "▶")
      : null;
    const titulo = h("div", { class: "vo-et-cab" }, h("h3", {}, e.nombre), ver, quitar);
    const dato = h("p", { class: "vo-dato" }, e.dato);
    const accion = accionBoton(trip, e, acc, ops);
    return h("div", { class: "vo-et" }, titulo, h("p", { class: "vo-detalle" }, detalle.join(" · ")), dato, accion);
  }

  function accionBoton(trip, e, acc, ops) {
    if (acc.que === "aqui") return h("p", { class: "vo-aqui" }, acc.texto);
    if (!ops.puedeElegir) return quienElige(ops);
    if (acc.que === "cerrada") {
      const cerrada = DS.boton(acc.texto, { id: "vo-accion", variante: "sec", "aria-disabled": "true",
        onclick: () => ops.tocar(e.terminar_primero.id, true, ".vo-fila") });
      return h("div", { class: "vo-botones" }, cerrada);
    }
    const hacer = DS.boton(acc.texto, { id: "vo-accion", onclick: () => ops.cambiarEtapa(trip, e) });
    return h("div", { class: "vo-botones" }, hacer, versionNodo(trip, ops));
  }

  /** Correr | Caminar de la etapa que se va a hacer (siempre el mismo segmento: no cambia el alto). */
  function versionNodo(trip, ops) {
    return DS.segmento({
      id: "vo-version", etiqueta: T("sitio.viaje.version_etq"), activo: ops.estado.version || trip.version, clase: "vo-version",
      modo: "grupo",
      opciones: [{ id: "correr", texto: T("sitio.viaje.version_correr") }, { id: "caminar", texto: T("sitio.viaje.version_caminar") }],
      onCambio: (id) => {
        ops.estado.version = id;
        ops.dibujar("vo-version");
      },
    });
  }

  /** La lista de etapas en orden: cada fila es un botón que toca la etapa (lo mismo que tocarla en el mapa). */
  function lista(trip, ops) {
    const filas = trip.etapas.map((e, i) => {
      const dibujo = h("span", { class: "vo-dib", "aria-hidden": "true" });
      dibujo.innerHTML = `<svg viewBox="-30 -52 60 60" focusable="false">${DIBUJOS.dib(ultimo(e.pueblos).dibujo)}</svg>`;
      const linea2 = [km(e.km) + " " + U.label(), T(`sitio.viaje.orden.estado_${e.estado}`), e.meta ? T("sitio.viaje.orden.es_meta") : ""];
      const boton = h("button", {
        type: "button", class: `vo-fila vo-${e.estado}${e.meta ? " vo-es-meta" : ""}`, "data-etapa": e.id,
        "aria-pressed": String(e.id === ops.estado.sel), "aria-label": etiquetaEtapa(e), onclick: () => ops.tocar(e.id, false, ".vo-fila"),
      }, h("i", { class: "vo-num" }, String(i + 1)), dibujo,
      h("span", { class: "vo-nom" }, h("b", {}, e.nombre), h("small", {}, linea2.filter(Boolean).join(" · "))),
      h("span", { class: "vo-glifo", "aria-hidden": "true" }, glifoSvg(e)));
      return h("li", {}, boton);
    });
    return h("ol", { class: "vo-etapas", "aria-label": T("sitio.viaje.orden.lista") }, filas);
  }
  function glifoSvg(e) {
    const caja = sv("svg", { viewBox: "-14 -14 28 28", class: "vo-forma" });
    caja.append(...glifoDe(e, 7));
    return caja;
  }

  /** El arranque (todavía no va en este viaje): la versión, el largo de la primera etapa y un solo botón. */
  function arrancarNodo(trip, ops) {
    const primera = trip.etapas.find((e) => e.id === trip.ruta_actual) || trip.etapas[0];
    const version = ops.estado.version || trip.version;
    const empezado = trip.etapas.some((e) => e.hecha || e.km_hechos > 0);
    const clave = empezado ? "sitio.viaje.orden.seguir_viaje" : "sitio.viaje.orden.empezar";
    const largo = h("p", { class: "vo-detalle" }, lineaLargo(ops.grupo, largoEn(primera, version)));
    if (!ops.puedeElegir) return h("div", { class: "vo-et" }, largo, quienElige(ops));
    return h("div", { class: "vo-et" }, largo,
      h("div", { class: "vo-botones" },
        DS.boton(T(clave), { id: "vo-empezar", onclick: () => ops.elegir("", version) }), versionNodo(trip, ops)));
  }

  /** Pinta el viaje en orden `trip` (un elemento de `d.orden.viajes`) en `raiz`.
   *  `ops`: { grupo, csrf, url, puedeElegir, adminNombre, personas, pedir(url, csrf, campos), confirmar(...), repintar(json), otroViaje(),
   *  selector(), corredor?, estado (persiste entre pintadas: {sel, version}), alElegir(json), mensaje, entraste } */
  function pintar(raiz, trip, ops) {
    const puedeElegir = ops.puedeElegir;
    const aviso = h("p", { class: ops.mensaje ? "v-aviso v-ok" : "v-aviso", role: "alert" }, ops.mensaje || "");
    let enviando = false;
    const dibujar = (foco) => {
      raiz.replaceChildren(contenido());
      const meta = foco ? raiz.querySelector(foco) : null;
      if (meta) meta.focus({ preventScroll: true });
    };
    async function mandar(ruta, version, boton) {
      if (enviando) return;
      enviando = true;
      aviso.textContent = "";
      raiz.classList.add("ocupado");
      try {
        const nuevo = await ops.pedir(ops.url, ops.csrf, { pais: trip.pais, ruta, version });
        enviando = false;
        raiz.classList.remove("ocupado");
        ops.estado.sel = null;
        ops.estado.version = null;
        ops.alElegir(nuevo);
        ops.repintar(nuevo);
      } catch (e) {
        enviando = false;
        raiz.classList.remove("ocupado");
        aviso.textContent = e && e.status === 400 ? T("sitio.viaje.no_se_puede") : textoError(e, "sitio.viaje.fallo");
        if (boton) boton.focus();
      }
    }
    const opsPantalla = {
      ...ops,
      puedeElegir,
      dibujar,
      tocar: (id, soloVer, desde = ".vo-nodo") => {
        if (!trip.activo) return;   // before starting there is nothing to do with a stage: the start panel is the only action
        ops.estado.sel = !soloVer && ops.estado.sel === id ? null : id;
        dibujar(`${desde}[data-etapa="${id}"]`);
      },
      elegir: (id, version) => mandar(id, version, null),
      cambiarEtapa: (t, e) => cambiar(t, e),
    };
    const enfocar = (selector) => {
      const meta = raiz.querySelector(selector);
      if (meta) meta.focus({ preventScroll: true });
    };
    function cambiar(t, e) {
      const version = ops.estado.version || t.version;
      const quien = t.etapas.find((x) => x.id === t.ruta_actual);
      if (!ops.grupo || !quien || !ops.personas || ops.personas < 2) return mandar(e.id, version, null);
      const llevan = quien.km_hechos >= 0.1 ? km(quien.km_hechos) : null;
      const guarda = llevan ? "sitio.viaje.orden.confirma_guarda" : "sitio.viaje.orden.confirma_nada";
      const claves = t.mueve ? "sitio.viaje.orden.confirma_mueve" : guarda;
      const texto = T(claves, { km: llevan, de: quien.nombre, a: e.nombre, n: ops.personas });
      let confirmado = false;
      ops.confirmar(T("sitio.viaje.orden.confirma_t"), texto, T("sitio.viaje.orden.confirma_si"), T("sitio.viaje.abandonar_no"),
        () => { confirmado = true; mandar(e.id, version, null); }, () => { if (!confirmado) enfocar("#vo-accion"); });
    }
    function contenido() {
      const aqui = trip.etapas.find((e) => e.id === trip.ruta_actual);
      const pieza = trip.pieza_actual;
      const grande = mapa(trip, null, opsPantalla);
      const chico = mapa(trip, pieza, opsPantalla);
      const total = trip.etapas.reduce((suma, e) => suma + e.km, 0);
      const meta = trip.siguiente_meta;
      const textoMeta = (m) => T("sitio.viaje.orden.meta_faltan", { lugar: m.nombre, n: num(U.dist(m.faltan, 1)) });
      const textoEntraste = (x) => T("sitio.viaje.orden.entraste", { n: x.etapa, de: x.de, destino: x.destino });
      const textoEtapa = (e) => T("sitio.viaje.orden.etapa_n", { n: trip.etapas.indexOf(e) + 1, de: trip.etapas.length, nombre: e.nombre });
      const lineas = trip.activo && aqui ? [
        h("p", { class: "vo-meta", id: "vo-meta" }, meta ? textoMeta(meta) : ""),
        h("p", { class: "vo-sub" }, ops.entraste ? textoEntraste(ops.entraste) : textoEtapa(aqui))] : [
        h("p", { class: "vo-meta" }, T("sitio.viaje.orden.resumen", { n: trip.etapas.length, km: U.total(total) })),
        h("p", { class: "vo-sub" }, T("sitio.viaje.orden.sin_empezar"))];
      const hueco = h("div", { class: "vo-hueco" }, trip.activo ? accionNodo(trip, opsPantalla) : arrancarNodo(trip, opsPantalla));
      const piezaMeta = trip.piezas[pieza].meta.nombre;
      return h("div", { class: "v-raiz vo-raiz" },
        ops.selector(),
        h("section", { class: "v-card vo-card" },
          h("h2", { class: "vo-t" }, trip.nombre),
          ...lineas,
          h("h3", { class: "vo-h" }, T("sitio.viaje.orden.mapa_grande_t", { n: trip.piezas.length })),
          grande.svg, leyenda(), hueco, aviso,
          h("h3", { class: "vo-h" }, T("sitio.viaje.orden.pieza_t", { n: pieza + 1, de: trip.piezas.length, meta: piezaMeta })),
          chico.svg,
          h("h3", { class: "vo-h" }, T("sitio.viaje.orden.lista_t")),
          lista(trip, opsPantalla)));
    }
    ops.estado.sel = ops.estado.sel || null;
    dibujar(null);
    llegadaSola(trip);
  }

  return { pintar, mapa, proyeccion, hastaKm, colocarLetreros, glifoDe };
})();
