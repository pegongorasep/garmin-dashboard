// Las escenas de Tu viaje (salida y llegada), sin mapa: un diálogo a pantalla con el fondo de un lugar, los corredores (corredor.js) y lo
// propio de cada tipo (en la salida, letrero y cuenta regresiva; en la llegada, sello y confeti). Aquí solo se dibuja: qué escena toca lo
// decide viaje.js con lo que Python desbloquea (`rutas[].escenas`). Se pide solo al abrir Tu viaje (vista_progreso.js). Colores solo con
// variables de tokens.css. Ritmo y forma de la muestra aprobada (docs/muestras/viaje2_pagina.html).
const ESCENAS = (() => {
  const ANCHO = 400, ALTO = 390, PISO = 372;   // el cuadro y dónde pisan los corredores
  const DURA = { salida: 6400, llegada: 7400 }, LETRERO = { salida: 4100, llegada: 2000 };   // ms: cuánto dura y cuándo sale el texto
  const col = (f) => "var(--" + "viaje-" + f + ")";
  const el = (tag, at = {}, padre) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const k in at) n.setAttribute(k, at[k]);
    if (padre) padre.append(n);
    return n;
  };
  const pon = (n, at) => { for (const k in at) n.setAttribute(k, at[k]); };
  const entre = (v) => Math.min(1, Math.max(0, v));
  const tramo = (ms, ini, dur) => entre((ms - ini) / dur);
  const suave = (t) => 1 - Math.pow(1 - t, 3);
  const vaiven = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

  // ── fondos ──
  // Un fondo es `(svg, o) => pinta(ms)`: llena el cuadro de 400 × 390, con piso donde pisan los corredores (y = 372), y devuelve cómo se
  // mueve (pinta(ms), de 0 a 6400 en la salida y a 7400 en la llegada). Se registra por el id de la escena (`salida-<lugar>`,
  // `llegada-<lugar>`); un id sin fondo propio usa el genérico de su tipo. Lo demás (corredores, letrero, cuenta, sello, confeti) va encima
  // solo. Dejar libre arriba (y < 100: ahí va el texto); en la salida, a la derecha (x > 270, y de 190 a 260) va el letrero del destino.
  // En una llegada, si el fondo tiene abajo algo que no se debe tapar, `pinta.deja = [x0, x1]`: los corredores paran antes de x0 si caben a su
  // tamaño (y el sello cae abajo); si no, de x1 a la derecha, más chicos si hace falta (y el sello cae arriba).
  // Los fondos de cada país van en su archivo (escenas_yucatan.js, escenas_holanda.js, escenas_camino_primitivo.js), con las piezas de `ESCENAS.util`.
  function suelo(svg) {
    el("path", { d: "M0 300Q62 232 132 292Q196 252 266 294Q334 238 400 282V390H0Z", fill: col("mata") }, svg);
    el("path", { d: "M0 318Q86 284 176 312Q282 288 400 310V390H0Z", fill: col("tierra") }, svg);
    [[18, 340, 11], [34, 344, 8], [250, 338, 7], [378, 340, 12], [362, 345, 8]].forEach(([cx, cy, r]) => el("circle", { cx, cy, r, fill: col("mata2") }, svg));
    el("rect", { x: 0, y: 350, width: ANCHO, height: 40, fill: col("i2") }, svg);
    el("rect", { x: 0, y: 350, width: ANCHO, height: 4, fill: col("orilla") }, svg);
    for (let x = 8; x < ANCHO; x += 40) el("rect", { x, y: 382, width: 22, height: 4, rx: 2, fill: col("camino") }, svg);
  }
  const FONDOS = {
    // Salida: amanece en el camino
    salida(svg) {
      el("rect", { width: ANCHO, height: ALTO, fill: col("mar") }, svg);
      const sol = el("circle", { cx: 74, cy: 236, r: 30, fill: col("i3") }, svg);
      const nubes = [[150, 122, 1], [292, 108, 0.7], [46, 150, 0.8]].map(([x, y, k], i) => {
        const g = el("g", { transform: `translate(${x} ${y}) scale(${k})` }, svg);
        [[-18, 4, 18, 10], [4, -4, 22, 15], [26, 5, 16, 9]].forEach(([cx, cy, rx, ry]) => el("ellipse", { cx, cy, rx, ry, fill: col("i6") }, g));
        return { g, x, y, k, v: 0.004 + i * 0.002 };
      });
      suelo(svg);
      return (ms) => {
        pon(sol, { cy: 236 - 120 * suave(tramo(ms, 0, 3000)) });
        nubes.forEach((n) => pon(n.g, { transform: `translate(${n.x + ms * n.v} ${n.y}) scale(${n.k})` }));
      };
    },
    // Llegada: el lugar (su dibujo, en grande) con banderines y luces que se van encendiendo
    llegada(svg, o) {
      el("rect", { width: ANCHO, height: ALTO, fill: col("mar") }, svg);
      const resplandor = el("circle", { cx: 200, cy: 304, r: 120, fill: col("rosa"), opacity: 0 }, svg);
      const luces = [[34, 160], [92, 134], [60, 214], [318, 128], [366, 176], [338, 232], [116, 188]].map(([cx, cy]) => el("circle", { cx, cy, r: 3.5, fill: col("i3"), opacity: 0 }, svg));
      suelo(svg);
      el("ellipse", { cx: 200, cy: 322, rx: 96, ry: 9, fill: col("mata2") }, svg);
      el("g", { transform: "translate(200 322) scale(3.3)" }, svg).innerHTML = o.arte || "";
      el("path", { d: "M-6 92Q200 128 406 92", fill: "none", stroke: col("i8"), "stroke-width": 1.5 }, svg);
      const banderas = Array.from({ length: 13 }, (_, i) => {
        const t = (i + 0.5) / 13, x = -6 + 412 * t, y = 92 + 72 * t * (1 - t);
        const g = el("g", { transform: `translate(${x} ${y})` }, svg);
        el("path", { d: "M-9 0H9L0 17Z", fill: col(["i4", "i3", "i7", "rosa", "i5"][i % 5]) }, g);
        return { g, x, y, i };
      });
      return (ms) => {
        pon(resplandor, { r: 110 + 70 * suave(tramo(ms, 1800, 3600)), opacity: 0.34 * tramo(ms, 1800, 2400) });
        luces.forEach((l, i) => pon(l, { opacity: tramo(ms, 2600 + i * 330, 500) * (0.7 + 0.3 * Math.sin(ms / 260 + i)) }));
        banderas.forEach((b) => pon(b.g, { transform: `translate(${b.x} ${b.y}) rotate(${Math.sin(ms / 330 + b.i * 0.8) * 10})` }));
      };
    },
  };
  /** Pone (o cambia) el fondo propio de un lugar: `registrar("llegada-chichen_itza", (svg, o) => pinta)`. */
  const registrar = (id, fondo) => { FONDOS[id] = fondo; };
  /** Los ids con fondo propio (sin los dos genéricos): lo usa el catálogo (/diseno). */
  const propias = () => Object.keys(FONDOS).filter((id) => id !== "salida" && id !== "llegada");
  const fondoDe = (id, tipo) => (Object.prototype.hasOwnProperty.call(FONDOS, id) ? FONDOS[id] : FONDOS[tipo]);

  // ── lo común de cada tipo ──
  const losDe = (o) => (o.corredores && o.corredores.length ? o.corredores : [{}]);
  /** Lo ancho que ocupan los corredores de la escena a escala 1. */
  const anchoDe = (o) => { const c = CORREDOR.caja(losDe(o).length, o.resto || 0, 1); return c.x1 - c.x0; };

  /** Los corredores de la escena (uno, o el pelotón con su «+N»), a un tamaño que cabe en `ancho`. */
  function equipo(svg, o, grande, ancho = 372) {
    const lista = losDe(o), resto = o.resto || 0;
    const k = Math.min(grande, ancho / anchoDe(o)), c = CORREDOR.caja(lista.length, resto, k);
    const quienes = CORREDOR.peloton(svg, lista, resto);
    return { quienes, k, c, medio: -(c.x0 + c.x1) / 2, solo: lista.length === 1 && !resto };
  }

  /** El nombre del destino en dos renglones como mucho. */
  function renglones(texto) {
    const l = [""];
    String(texto).split(" ").forEach((w) => {
      const junto = (l[l.length - 1] + " " + w).trim();
      if (junto.length > 13 && l[l.length - 1] && l.length < 2) l.push(w); else l[l.length - 1] = junto;
    });
    return l;
  }

  function salida(svg, o) {
    const nombre = renglones(o.nombre), km = T("sitio.viaje.km_ruta", { km: U.dist(o.km, 1) });
    const poste = el("g", {}, svg), arriba = 255 - (nombre.length + 1) * 15 - 12;
    el("rect", { x: 333, y: 250, width: 7, height: 102, fill: col("i8") }, poste);
    el("path", { d: `M278 ${arriba}H382L397 ${(arriba + 255) / 2}L382 255H278Z`, fill: col("mono-halo"), stroke: col("i7"), "stroke-width": 3, "stroke-linejoin": "round" }, poste);
    [...nombre, km].forEach((t, i) => {
      const texto = el("text", { x: 332, y: arriba + 19 + i * 15, "text-anchor": "middle", "font-size": 13, "font-weight": 700, "font-family": "var(--font-sans)", fill: col("mono-ropa") }, poste);
      if (t.length > 13) pon(texto, { textLength: 96, lengthAdjust: "spacingAndGlyphs" });
      texto.textContent = t;
    });
    const polvo = [0, 1, 2, 3].map(() => el("circle", { r: 0, fill: col("i1"), opacity: 0 }, svg));
    const { quienes, k, c, medio } = equipo(svg, o, 1.6);
    const afuera = -c.x1 - 12, parado = Math.max(6 - c.x0, Math.min(165 + medio, 394 - c.x1)), fin = Math.max(parado, Math.min(parado + 90, 394 - c.x1));
    const cuenta = el("g", { opacity: 0 }, svg);
    el("circle", { r: 25, fill: col("mono-halo") }, cuenta);
    const num = el("text", { y: 10, "text-anchor": "middle", "font-size": 28, "font-weight": 700, "font-family": "var(--font-sans)", fill: col("mono-ropa") }, cuenta);
    return (ms) => {
      const entra = tramo(ms, 700, 1700), sale = tramo(ms, 3950, 1500);
      const x = afuera + (parado - afuera) * suave(entra) + (fin - parado) * vaiven(sale), corre = (entra > 0 && entra < 1) || sale > 0;
      quienes.coloca(x, PISO - (corre ? Math.abs(Math.sin(ms / 100)) * 4 : 0), k, 1);
      quienes.pose(corre ? "corre" : "quieto", ms / 100);
      polvo.forEach((p, i) => {
        const t = tramo(ms, 3950 + i * 130, 700);
        pon(p, { cx: parado + c.x0 + 14 + i * 14 - t * 30, cy: PISO - 4 - t * 12, r: 4 + 9 * t, opacity: t > 0 && t < 1 ? 0.85 * (1 - t) : 0 });
      });
      const n = ms >= 2500 && ms < 3950 ? 3 - Math.floor((ms - 2500) / 484) : 0, dentro = ((ms - 2500) % 484) / 484;
      num.textContent = n > 0 ? String(n) : "";
      pon(cuenta, { opacity: n > 0 ? 1 : 0, transform: `translate(${parado - medio} ${PISO + c.y0 - 30}) scale(${n > 0 ? 1 + 0.35 * (1 - suave(entre(dentro * 2.5))) : 1})` });
      pon(poste, { transform: `translate(337 350) rotate(${Math.sin(tramo(ms, 4300, 800) * Math.PI * 3) * 4}) translate(-337 -350)` });
    };
  }

  function confeti(svg) {
    const trozos = Array.from({ length: 44 }, (_, i) => ({ n: el("rect", { x: -3, y: -5, width: 6, height: 10, rx: 1.5, fill: col(["i3", "i4", "i5", "rosa", "mono-halo"][i % 5]), opacity: 0 }, svg),
      x: (i * 97) % ANCHO, v: 0.09 + ((i * 13) % 10) / 120, r: (i * 41) % 700 }));
    return (ms) => trozos.forEach((t, i) => pon(t.n, { opacity: ms > t.r ? 1 : 0,
      transform: `translate(${t.x + Math.sin(ms / 300 + i) * 14} ${-14 + Math.max(0, ms - t.r) * t.v}) rotate(${ms / 5 + i * 47}) scale(${Math.cos(ms / 170 + i) * 0.5 + 0.6} 1)` }));
  }

  function llegada(svg, o, deja) {
    const antes = !!deja && anchoDe(o) * 1.5 <= deja[0] - 6;   // `deja`: lo que el fondo pide no tapar
    const { quienes, k, c, medio } = equipo(svg, o, 1.5, deja && !antes ? 394 - deja[1] : 372);
    const abajo = deja ? antes : c.x1 - c.x0 <= 220;   // caben a la izquierda del sello; si no, van al centro (o a la derecha) y el sello cae arriba
    const parado = deja ? medio + (antes ? 6 + deja[0] : deja[1] + 394) / 2 : abajo ? Math.max(6 - c.x0, 112 + medio) : 200 + medio, afuera = -c.x1 - 12;
    const [sx, sy] = abajo ? [318, 300] : [312, 194];
    const papel = confeti(svg), tinta = o.grupo ? "var(--morado)" : "var(--accent)";
    const onda = el("circle", { cx: sx, cy: sy, r: 58, fill: "none", stroke: col("mono-halo"), "stroke-width": 4, opacity: 0 }, svg);
    const sello = el("g", { class: "v-esc-sello", opacity: 0 }, svg);
    el("circle", { r: 56, fill: "var(--surface)", stroke: tinta, "stroke-width": 5 }, sello);
    el("circle", { r: 48, fill: "none", stroke: tinta, "stroke-width": 1.5 }, sello);
    if (o.meta) {   // the goal of a piece of an ordered trip: a larger stamp with a double gold edge
      el("circle", { r: 62, fill: "none", stroke: "var(--viaje-esc-oro)", "stroke-width": 4 }, sello);
      el("circle", { r: 66.5, fill: "none", stroke: "var(--viaje-esc-oro)", "stroke-width": 1.2 }, sello);
    }
    const dibujo = el("g", { transform: "translate(0 26) scale(1.15)", style: [28, 55, 42, 75, 62, 14, 50, 88].map((p, i) => `--viaje-i${i + 1}:color-mix(in srgb,${tinta} ${p}%,transparent)`).join(";") }, sello);
    dibujo.innerHTML = o.sello || o.arte || "";
    return (ms) => {
      const u = tramo(ms, 300, 1500), salta = ms > 1900 && ms < 3300 ? Math.abs(Math.sin(((ms - 1900) / 700) * Math.PI)) * 16 : 0;
      quienes.coloca(afuera + (parado - afuera) * suave(u), PISO - salta - (u < 1 ? Math.abs(Math.sin(ms / 100)) * 4 : 0), k, 1);
      quienes.pose(u < 1 ? "corre" : ms > 1880 ? "festeja" : "quieto", ms / 100);
      const cae = tramo(ms, 5600, 520), p = suave(cae), v = tramo(ms, 6080, 750);
      const tamano = (2.7 - 1.7 * p) * (o.meta ? 1.18 : 1);   // a goal's stamp is a little larger
      pon(sello, { transform: `translate(${sx} ${sy}) rotate(${-8 + (1 - p) * 26}) scale(${tamano})`, opacity: entre(cae * 2.2) });
      pon(onda, { r: 58 + 55 * v, opacity: v > 0 && v < 1 ? 0.8 * (1 - v) : 0 });
      papel(ms - 5900);
    };
  }

  /** La escena sin el diálogo: {svg, dura, cruzo (ms en que sale el texto), pinta(ms)}. `o`: { tipo ("salida" | "llegada"), id, nombre, km,
   *  arte (dibujo de la ruta, SVG interior), sello (el del sello; sin él, `arte`), corredores: [{foto, color, reloj}], resto («+N»), grupo }. */
  function armar(o) {
    const tipo = o.tipo === "llegada" ? "llegada" : "salida";
    const svg = el("svg", { viewBox: `0 0 ${ANCHO} ${ALTO}`, class: "v-esc-svg", "aria-hidden": "true", focusable: "false" });
    const fondo = fondoDe(o.id, tipo)(svg, o), encima = (tipo === "salida" ? salida : llegada)(svg, o, fondo.deja);
    return { svg, dura: DURA[tipo], cruzo: LETRERO[tipo], pinta(ms) { fondo(ms); encima(ms); } };
  }

  // ── el reproductor ──
  let actual = null;   // el diálogo abierto: nunca hay dos
  const sinMovimiento = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

  const PARTES = ["salida", "llegada", "sello"];
  const AUTO_MS = 8000;   // lo que dura «¡Ya saliste!» antes de cerrarse solo, la primera vez
  const SELLO_EN = 5400;   // ms de la llegada donde empieza «Sello»: los corredores ya están y el sello está por caer

  /** Abre el video de una ruta a pantalla. Tiene tres partes (Salida, Llegada, Sello) y un botón por cada una: desde la que se elija
   *  sigue hasta el final. `o`: { salida, llegada (los datos de cada escena, como los de `armar`; la que falta sale apagada y «Sello» va
   *  con la llegada), desde (la parte donde empieza; "salida"), hasta ("salida": al terminar la salida no sigue a la llegada), volver (a
   *  dónde regresa el foco), onVisto() (una vez: al terminar la parte con la que se abrió, o al cerrar), onCerrar(), alParte(parte),
   *  arriba, abajo (nodos extra junto a la ✕ y bajo los botones), destino (el lugar al que se llega; sin él, el nombre de la salida) y
   *  falta_km (km que faltan; sin él, el renglón de ayuda no los dice), auto (true: salió sola la primera vez; al terminar la salida la
   *  tarjeta «¡Ya saliste!» trae una barrita de 8 s y el diálogo se cierra solo; otro botón del reproductor lo cancela) }.
   *  Llegada y Sello sin desbloquear llevan candado y aria-disabled (se pueden tocar: solo cambian el renglón de ayuda, de altura fija).
   *  Con «reducir movimiento»: el cuadro final de la parte, quieto.
   *  Devuelve false si ya hay uno abierto; si no, { poner(o) } para cambiar de ruta en el mismo diálogo ({salida, llegada, desde}). */
  function abrir(o) {
    if (actual) return false;
    const quieto = sinMovimiento(), antes = o.volver || document.activeElement;
    const tipoDe = (parte) => (parte === "salida" ? "salida" : "llegada");
    // the departure that opens by itself (`auto`) is the trip starting: its title says so; a repeat by hand keeps «¡Arrancas!»
    const textoDe = (q) => (datos.auto && q.tipo === "salida" ? T(`sitio.viaje.esc_empezo${q.grupo ? "_g" : ""}`, { ruta: q.nombre })
      : T(`sitio.viaje.esc_${q.tipo}${q.grupo ? "_g" : ""}`, { ruta: q.nombre, km: U.dist(q.km, 1) }));
    const tituloDe = (q) => T(`sitio.viaje.esc_${q.tipo}_t`, { ruta: q.nombre });
    let datos = o, e = null, ahora = null, texto = "";   // las dos escenas de la ruta; la armada, sus datos y su letrero
    const dicho = h("span", {});
    const letrero = h("p", { class: "v-esc-letrero", id: "v-esc-letrero", role: "status" }, dicho);
    const candado = () => {   // el mismo candado del pasaporte
      const s = el("svg", { viewBox: "0 0 24 24", class: "v-esc-candado", "aria-hidden": "true", focusable: "false" });
      el("path", { d: "M8 11V8a4 4 0 0 1 8 0v3", fill: "none", stroke: "currentColor", "stroke-width": "2.2", "stroke-linecap": "round" }, s);
      el("rect", { x: "5", y: "11", width: "14", height: "9", rx: "2.5", fill: "currentColor" }, s);
      return s;
    };
    const candados = PARTES.map(() => candado());
    const botones = PARTES.map((p, i) => h("button", { type: "button", class: "v-esc-b", id: "v-esc-" + p, "aria-pressed": "false", "aria-disabled": "false",
      onclick: () => jugar(p, true) }, candados[i], T("sitio.viaje.esc_corto_" + p)));
    const ayuda = h("p", { class: "v-esc-ayuda", id: "v-esc-ayuda", role: "status" });   // siempre ahí: su altura está reservada
    const x = DS.botonIco("cerrar", T("sitio.ds.cerrar"), { onclick: () => cerrar() });
    const barra = h("i", { class: "v-esc-barra" });
    const verMapa = h("button", { type: "button", class: "v-esc-gran", id: "v-esc-ver-mapa", onclick: () => cerrar() }, barra, h("span", {}, T("sitio.viaje.esc_ver_mapa")));
    const finT = h("h4", {}), finX = h("p", {});
    const tarjetaFin = h("div", { class: "v-esc-fin", id: "v-esc-fin", hidden: true },
      h("div", { class: "v-esc-fin-c" }, finT, finX, verMapa));
    const cuadroEsc = h("div", { class: "v-esc-cuadro" }, letrero, tarjetaFin);
    const dl = h("dialog", { class: "v-esc", "aria-describedby": "v-esc-letrero" },
      h("div", { class: "v-esc-caja" + (o.abajo ? " con-abajo" : "") }, h("div", { class: "v-esc-cab" }, o.arriba || null, x), cuadroEsc,
        h("div", { class: "v-esc-pie" }, botones), ayuda, o.abajo || null));
    const primera = o.desde || "salida";
    let cuadro = 0, visto = false, cerrada = false, marcada = null;
    let cierre = 0;   // el cierre solo de «¡Ya saliste!»
    const sinCierre = () => { if (cierre) clearTimeout(cierre); cierre = 0; barra.classList.remove("corre"); };
    const lugar = () => datos.destino || (datos.salida && datos.salida.nombre) || "";
    const ayudaBase = () => T("sitio.viaje.esc_ayuda", { lugar: lugar() });
    const ayudaToque = () => (datos.falta_km > 0 ? T("sitio.viaje.esc_ayuda_toque", { lugar: lugar(), km: U.total(datos.falta_km) }) : T("sitio.viaje.esc_ayuda_toque_sin", { lugar: lugar() }));
    const hayCandado = () => !datos.llegada;
    const ponerAyuda = (t) => { if (ayuda.textContent !== t) ayuda.textContent = t; };
    function mostrarFin(si) {
      tarjetaFin.hidden = !si;
      if (!si) return;
      finT.textContent = datos.auto && datos.salida ? textoDe(datos.salida) : T("sitio.viaje.esc_ya_t");
      finX.textContent = T("sitio.viaje.esc_ya_x", { lugar: lugar() });
      if (datos.auto && !cierre) {
        if (!quieto) barra.classList.add("corre");
        cierre = setTimeout(() => { cierre = 0; cerrar(); }, AUTO_MS);
      }
    }
    const anotar = () => { if (!visto) { visto = true; if (o.onVisto) o.onVisto(); } };
    const parar = () => { if (cuadro) cancelAnimationFrame(cuadro); cuadro = 0; };
    const decir = (t) => { if (dicho.textContent !== t) dicho.textContent = t; };
    function marcar(parte) {
      if (marcada === parte) return;
      marcada = parte;
      botones.forEach((b, i) => b.setAttribute("aria-pressed", String(PARTES[i] === parte)));
      if (o.alParte) o.alParte(parte);
    }
    function poner(tipo) {   // la escena que toca; la misma no se vuelve a armar
      if (ahora === datos[tipo]) return;
      ahora = datos[tipo];
      e = armar(ahora); texto = textoDe(ahora);
      cuadroEsc.replaceChildren(e.svg, letrero, tarjetaFin);
      dl.setAttribute("aria-label", tituloDe(ahora));
    }
    function final(parte) {
      const tipo = tipoDe(parte);
      e.pinta(e.dura); decir(texto); marcar(parte);
      mostrarFin(parte === "salida" && (!datos.llegada || datos.hasta === "salida"));
      if (tipo === tipoDe(primera)) anotar();
    }
    function jugar(parte, delUsuario) {
      const tipo = tipoDe(parte);
      if (delUsuario) sinCierre();   // tocó algo: ya no se cierra solo
      if (!datos[tipo]) { if (delUsuario) ponerAyuda(ayudaToque()); return; }
      parar(); mostrarFin(false); sinCierre();
      if (hayCandado()) ponerAyuda(ayudaBase());
      poner(tipo);
      if (quieto) { final(parte); return; }
      let ms = parte === "sello" ? SELLO_EN : 0, ultimo = null;
      const paso = (t) => {
        cuadro = 0;
        if (dl.isConnected === false) { terminar(); return; }
        ms = Math.min(ms + (ultimo === null ? 0 : Math.min(t - ultimo, 64)), e.dura);   // tras una pausa sigue donde iba
        ultimo = t;
        if (ms >= e.dura) {
          if (tipo === "salida" && datos.llegada && datos.hasta !== "salida") { final("salida"); jugar("llegada"); }
          else final(tipo === "salida" ? "salida" : "sello");
          return;
        }
        e.pinta(ms);
        if (ms >= e.cruzo) decir(texto);
        if (tipo === "llegada") marcar(ms >= SELLO_EN ? "sello" : "llegada");
        cuadro = requestAnimationFrame(paso);
      };
      e.pinta(ms);
      decir(ms >= e.cruzo ? texto : "");
      marcar(parte);
      cuadro = requestAnimationFrame(paso);
    }
    /** Pone la ruta `datos` y la reproduce desde `desde`. */
    function empezar(desde) {
      botones.forEach((b, i) => {
        const apagado = !datos[tipoDe(PARTES[i])];
        b.setAttribute("aria-disabled", String(apagado)); candados[i].classList[apagado ? "add" : "remove"]("on");
      });
      ponerAyuda(hayCandado() ? ayudaBase() : "");
      ahora = null; marcada = null;
      jugar(desde);
    }
    function terminar() {   // una sola vez, se cierre como se cierre (botón, Escape, atrás o cambiar de pantalla)
      if (cerrada) return;
      cerrada = true;
      parar(); sinCierre();
      window.removeEventListener("hashchange", cerrar);
      actual = null;
      anotar();
      dl.remove();
      if (antes && antes.focus && antes.isConnected !== false) antes.focus({ preventScroll: true });
      if (o.onCerrar) o.onCerrar();
    }
    function cerrar() { parar(); if (dl.open !== false) dl.close(); terminar(); }
    dl.addEventListener("close", terminar);
    window.addEventListener("hashchange", cerrar);
    actual = dl;
    document.body.append(dl);
    dl.showModal();
    empezar(primera);
    x.focus();
    return { poner(nuevo) { if (cerrada) return; parar(); sinCierre(); mostrarFin(false); datos = nuevo; empezar(nuevo.desde || "salida"); } };
  }

  return { abrir, armar, registrar, propias, abierta: () => !!actual, util: { el, pon, entre, tramo, suave } };
})();
