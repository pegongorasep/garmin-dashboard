// El corredor «cabezón» de Tu viaje: en el mapa (viaje.js) y en las escenas, y la figura grande de «Mi monito». SVG a mano, sin librerías; colores solo con
// variables de tokens.css. El origen está en los pies y mira a la derecha. Se pide solo al abrir Tu viaje (vista_progreso.js), después de vestuario.js.
// El dibujo es el de las muestras aprobadas (docs/muestras/viaje2_pagina.html, vestuario_*.html y mi_monito.html).
const CORREDOR = (() => {
  const HALO = "var(--viaje-mono-halo)", ROPA = "var(--viaje-mono-ropa)", ATRAS = "var(--viaje-mono-ropa2)", TENIS = "var(--viaje-mono-tenis)";
  const RELOJ = "var(--viaje-mono-reloj)", RELOJ_CARA = "var(--viaje-mono-reloj-cara)";
  const M = { cadera: -18, hombro: -29, inclina: 3, muslo: 9, brazo: 8, gana: 11, r: 15, cy: -47, cuello: 1.5, g: { torso: 12, muslo: 7, pierna: 5.5, tenis: 6.5, brazo: 5 } };
  // Lo que ocupa uno (con escala 1): a cada lado de los pies, hacia arriba y hacia abajo. En pelotón: entre uno y otro, y la insignia «+N».
  const MEDIO = 22, ALTO = 75, BAJO = 4, SEP = 33, SEP_MUCHOS = 22, MAS = 32;
  const el = (tag, at = {}, padre) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const k in at) n.setAttribute(k, at[k]);
    if (padre) padre.appendChild(n);
    return n;
  };

  // Lo que el monito lleva de la última ciudad que cruzó (`quien.paso` = {objeto, donde}, de ui.viaje.paso). «cabeza»: el dibujo tiene su origen en el
  // centro de la cabeza (mide 30) y se queda con el reloj puesto; «mano»: el origen es el centro del objeto, que cuelga de la mano derecha (sin reloj
  // mientras lo lleva). Colores: tokens --viaje-obj-*. Muestra aprobada: docs/muestras/monito_objeto.html.
  const C = {
    "banda": "var(--viaje-obj-banda)",
    "blanco": "var(--viaje-obj-blanco)",
    "cubo": "var(--viaje-obj-cubo)",
    "cubo-borde": "var(--viaje-obj-cubo-borde)",
    "delft": "var(--viaje-obj-delft)",
    "delft-borde": "var(--viaje-obj-delft-borde)",
    "flor-centro": "var(--viaje-obj-flor-centro)",
    "flor1": "var(--viaje-obj-flor1)",
    "flor2": "var(--viaje-obj-flor2)",
    "flor3": "var(--viaje-obj-flor3)",
    "gorra": "var(--viaje-obj-gorra)",
    "gorra-borde": "var(--viaje-obj-gorra-borde)",
    "gorra2": "var(--viaje-obj-gorra2)",
    "paja": "var(--viaje-obj-paja)",
    "paja-borde": "var(--viaje-obj-paja-borde)",
    "paja2": "var(--viaje-obj-paja2)",
    "pan": "var(--viaje-obj-pan)",
    "pan-borde": "var(--viaje-obj-pan-borde)",
    "semilla": "var(--viaje-obj-semilla)",
    "tallo": "var(--viaje-obj-tallo)",
    "tulipan": "var(--viaje-obj-tulipan)",
    "tulipan-borde": "var(--viaje-obj-tulipan-borde)",
    "vidrio": "var(--viaje-obj-vidrio)",
    "waffle": "var(--viaje-obj-waffle)",
    "waffle-borde": "var(--viaje-obj-waffle-borde)",
    "waffle-rejilla": "var(--viaje-obj-waffle-rejilla)",
  };
  const JIPI = `<ellipse cx="0" cy="-10" rx="21" ry="4.6" fill="${C["paja"]}" stroke="${C["paja-borde"]}" stroke-width="1.5"/><path d="M-11 -11q0-14 11-14t11 14z" fill="${C["paja2"]}" stroke="${C["paja-borde"]}" stroke-width="1.5" stroke-linejoin="round"/><path d="M-11 -13.2h22" stroke="${C["banda"]}" stroke-width="2.6"/>`;
  const OBJETOS = {
    jipi: JIPI + `<g transform="translate(-8,-15)"><circle r="3.2" fill="${C["flor1"]}"/><circle cx="4" cy="2" r="3" fill="${C["flor2"]}"/><circle cx="-3" cy="3" r="2.8" fill="${C["flor3"]}"/><circle cx="1" cy="1" r="1.2" fill="${C["flor-centro"]}"/></g>`,
    gorro: `<path d="M-14.5-9q0-14 14.5-14t14.5 14z" fill="${C["delft"]}" stroke="${C["delft-borde"]}" stroke-width="1.5" stroke-linejoin="round"/><path d="M-14.5-10.5h29" stroke="${C["blanco"]}" stroke-width="3"/><g stroke="${C["blanco"]}" stroke-width="1.5" fill="none"><circle cx="0" cy="-17" r="3.4"/><path d="M0-22.5v3M0-14.5v3M-5.5-17h3M2.5-17h3"/></g><circle cx="0" cy="-24.5" r="2.8" fill="${C["blanco"]}" stroke="${C["delft-borde"]}" stroke-width="1.1"/>`,
    gorra: `<path d="M-14.5-9q0-14 14.5-14t14.5 14z" fill="${C["gorra"]}" stroke="${C["gorra-borde"]}" stroke-width="1.5" stroke-linejoin="round"/><path d="M6-10.5q10-1 17 3.5q-8 1-17 .5z" fill="${C["gorra2"]}" stroke="${C["gorra-borde"]}" stroke-width="1.4" stroke-linejoin="round"/><g transform="translate(-6,-18) rotate(-12) scale(.85)"><path d="M0 11V0" stroke="${C["tallo"]}" stroke-width="2" stroke-linecap="round"/><path d="M-6-10c0 7 2.5 11 6 11s6-4 6-11l-3 2.5-3-4-3 4z" fill="${C["tulipan"]}" stroke="${C["tulipan-borde"]}" stroke-width="1.3" stroke-linejoin="round"/></g>`,
    torta: `<path d="M-10-3q10-12 20 0z" fill="${C["pan"]}" stroke="${C["pan-borde"]}" stroke-width="1.4" stroke-linejoin="round"/><path d="M-10-3h20v2.6h-20z" fill="${C["banda"]}"/><path d="M-10 .6q10 3 20 0v3.2q-10 4-20 0z" fill="${C["pan"]}" stroke="${C["pan-borde"]}" stroke-width="1.4" stroke-linejoin="round"/><circle cx="-4" cy="-6.5" r=".9" fill="${C["semilla"]}"/><circle cx="3" cy="-8" r=".9" fill="${C["semilla"]}"/>`,
    cubo: `<g transform="rotate(45)"><rect x="-8" y="-8" width="16" height="16" fill="${C["cubo"]}" stroke="${C["cubo-borde"]}" stroke-width="1.6"/><rect x="-3.6" y="-3.6" width="7.2" height="7.2" fill="${C["vidrio"]}" stroke="${C["cubo-borde"]}" stroke-width="1.2"/></g>`,
    muneca: `<circle cx="0" cy="-6.5" r="3.6" fill="${C["pan"]}" stroke="${C["pan-borde"]}" stroke-width="1.3"/><path d="M-3.2 -3.4h6.4l4.4 12h-15.2z" fill="${C["pan"]}" stroke="${C["pan-borde"]}" stroke-width="1.4" stroke-linejoin="round"/><path d="M-5.6 3.4h11.2" stroke="${C["banda"]}" stroke-width="2.2"/><circle cx="-1.3" cy="-6.8" r=".7" fill="${C["semilla"]}"/><circle cx="1.3" cy="-6.8" r=".7" fill="${C["semilla"]}"/>`,
    waffle: `<circle r="10" fill="${C["waffle"]}" stroke="${C["waffle-borde"]}" stroke-width="1.5"/><path d="M-6.5-6.5l13 13M-6.5 0l6.5 6.5M0-6.5l6.5 6.5M6.5-6.5l-13 13M0-6.5l-6.5 6.5M6.5 0l-6.5 6.5" stroke="${C["waffle-rejilla"]}" stroke-width=".95" fill="none"/>`,
  };
  // ══ Dos cuerpos y vestuario (docs/PLAN_VESTUARIO.md 6a–6d) ══
  // `monito` (el cabezón de siempre, Hoy/mapa/grupo) y `figura` (cabeza chica, cuello, brazos y piernas largos: «Mi monito»; 5 cabezas de alto).
  // Los dos comparten el catálogo de cosas de vestuario.js: cada cosa se dibuja una vez en el marco de su parte del cuerpo y cada cuerpo dice dónde está cada marco.
  // Sin vestuario.js (no llegó) el monito sale igual, sin cosas.
  const VEST = typeof VESTUARIO === "undefined" ? { COSAS: {}, REGIONES: {}, SIN_CONTAR: () => false, CAJAS: {}, CAPAS: ["atras", "brazo", "medio", "frente", "arriba"], ORDEN: [], MINI: new Set(), ranuraDe: () => null } : VESTUARIO;
  const { COSAS, REGIONES, SIN_CONTAR, CAJAS, CAPAS, ORDEN, MINI, ranuraDe } = VEST;
  const REDUCIDO = !!(typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches);   // sin movimiento secundario
  // Tres niveles de detalle: «grande» = la figura de «Mi monito» (las cosas con su capa `detalle`); «normal» = el monito con el dibujo simple de cada cosa
  // (Hoy, grupo, pasaporte); «mini» = solo lo que se lee de lejos (`MINI`: cabeza, espalda, hombros y torso), sin reloj y con el borde blanco más grueso.
  // Es mini cuando el monito se ve chico: de menos de `MINI_PX` de alto en pantalla (el monito mide `ALTO` = 75 unidades, o sea escala < 0.8) o, en un
  // pelotón, cuando son más de 3 (van achocados). `quien.nivel` lo fija a mano; si no, `quien.alto` (px) decide; sin ninguno, normal.
  const MINI_PX = 60;
  const nivelDe = (alto) => (alto > 0 && alto < MINI_PX ? "mini" : "normal");
  let recortes = 0;   // cada cara con su recorte: puede haber varios mapas en la página

  /** La cabeza: la foto recortada en círculo; sin foto (o si no carga), un color con banda. `color` = el aro de su tramo en el grupo. */
  function cabeza(padre, r, foto, color, E = 2.4) {
    const fuera = el("g", {}, padre), g = el("g", {}, fuera), tinta = color || "var(--accent)";
    el("circle", { r: r + E, fill: HALO }, g);
    el("circle", { r, fill: tinta }, g);
    el("path", { d: `M${-r * 0.93} ${-r * 0.3}Q0 ${-r * 0.75} ${r * 0.93} ${-r * 0.3}`, fill: "none", stroke: HALO, "stroke-width": r * 0.22 }, g);
    if (foto) {   // la foto va encima: mientras carga se ve la banda
      const id = "v-cara" + ++recortes;
      el("circle", { r }, el("clipPath", { id }, g));
      const img = el("image", { x: -r, y: -r, width: 2 * r, height: 2 * r, preserveAspectRatio: "xMidYMid slice", "clip-path": `url(#${id})` }, g);
      const aro = el("circle", { r, fill: "none", stroke: tinta, "stroke-width": color ? 3 : 2.2 }, g);
      img.addEventListener("error", () => { img.remove(); aro.remove(); });
      img.setAttribute("href", foto);
    }
    // la cara no se voltea cuando el corredor mira a la izquierda
    return { pon: (x, y) => fuera.setAttribute("transform", `translate(${x} ${y})`), mira: (lado) => g.setAttribute("transform", `scale(${lado} 1)`) };
  }

  const mas = (p, a, l) => [p[0] + Math.sin(a) * l, p[1] + Math.cos(a) * l];
  const pt = (p) => p[0].toFixed(1) + " " + p[1].toFixed(1);
  function huesos(M, modo, fase) {
    const corre = modo === "corre", cadera = [0, M.cadera], hombro = [corre ? M.inclina : 0, M.hombro];
    return { cadera, hombro, lados: [0, Math.PI].map((o, i) => {
      const pierna = corre ? Math.sin(fase + o) * 0.8 : (i ? -0.22 : 0.22), dobla = corre ? Math.max(0, Math.cos(fase + o)) * 1.25 + 0.1 : 0;   // la rodilla se dobla al llevar la pierna adelante
      const rodilla = mas(cadera, pierna, M.muslo), pie = mas(rodilla, pierna - dobla, M.muslo);
      const brazo = corre ? -Math.sin(fase + o) * 0.85 : modo === "festeja" ? (i ? -1 : 1) * 2.35 : (i ? -0.62 : 0.7);
      const codo = mas(hombro, brazo, M.brazo), mano = mas(codo, corre ? brazo + 1.45 : modo === "festeja" ? brazo + (i ? -0.35 : 0.35) : brazo, M.brazo);
      if (modo === "mira" && i) {   // el brazo de enfrente doblado hacia arriba: mira su reloj
        const c = mas(hombro, 0.2, M.brazo);   // el brazo baja pegado al cuerpo y el antebrazo sale hacia el frente, por debajo del pecho
        return { rodilla, pie, codo: c, mano: mas(c, 1.3, M.brazo) };
      }
      if (modo === "gana") {   // brazos largos y abiertos, por fuera de la cabeza (en «festeja» quedan detrás de ella)
        const s = i ? -1 : 1, alza = mas(hombro, s * (1.65 + 0.2 * Math.sin(fase)), M.gana);
        return { rodilla, pie, codo: alza, mano: mas(alza, s * (2.5 + 0.35 * Math.sin(fase)), M.gana) };
      }
      return { rodilla, pie, codo, mano };
    }) };
  }
  const trazo = (padre, color, ancho, cap = "round") => el("path", { fill: "none", stroke: color, "stroke-width": ancho, "stroke-linecap": cap, "stroke-linejoin": "round" }, padre);

  /** La silueta blanca de una cosa: el mismo dibujo con todo en blanco y los trazos más gruesos en `w` (= 2 x el borde). Las cosas no llevan halo propio:
   `cuerpo()` pinta UNA vez, debajo de todo, la silueta del cuerpo y de todas las cosas juntas, y así el borde blanco es uno solo y delgado. */
  function silueta(s, w) {
    const pila = [{ sw: 0, fill: true }];
    return s.replace(/<(\/?)(\w+)([^>]*?)(\/?)>/g, (m, cierra, tag, at, auto) => {
      if (cierra) { if (tag === "g") pila.pop(); return m; }
      const A = {}; (at.match(/[\w:-]+="[^"]*"/g) || []).forEach((p) => { const i = p.indexOf("="); A[p.slice(0, i)] = p.slice(i + 2, -1); });
      const her = pila[pila.length - 1], sw = A["stroke-width"] !== undefined ? parseFloat(A["stroke-width"]) : her.sw;
      const lleno = A.fill !== undefined ? A.fill !== "none" : her.fill;
      delete A.opacity;
      if (tag === "g") { if (A.fill !== undefined && lleno) A.fill = HALO; if (A.stroke !== undefined) A.stroke = HALO; if (A["stroke-width"] !== undefined) A["stroke-width"] = sw + w; if (!auto) pila.push({ sw, fill: lleno }); }
      else { A.fill = lleno ? HALO : "none"; A.stroke = HALO; A["stroke-width"] = +(sw + w).toFixed(2); A["stroke-linecap"] = "round"; A["stroke-linejoin"] = "round"; }
      return "<" + tag + Object.keys(A).map((k) => ` ${k}="${A[k]}"`).join("") + (auto ? "/" : "") + ">";
    });
  }
  // Los cuerpos. `M` = huesos (largos y dónde va la cabeza), `g` = grosores, `k` = escala de cada marco (1 = como se dibujaron las cosas), `L` = largo del tronco en su marco,
  // `suelo` = de la mano al piso en el marco de la mano. La figura: cabeza de radio 8 (1/5 del alto), cuello, tronco de 16 y piernas de 39; unas 5 cabezas de alto.
  const CUERPOS = {
    monito: { nombre: "monito", M, g: M.g, E: 1.5, k: { cabeza: 1, cuello: 1, tronco: 1, muneca: 1, mano: 1, pie: 1, reloj: 1 }, L: 11, suelo: 15.4 },
    figura: { nombre: "figura", M: { cadera: -39, hombro: -55, inclina: 5, muslo: 20, brazo: 13.3, gana: 15, r: 8, cy: -74, cuello: 1.2 },
      g: { torso: 14, muslo: 6.4, pierna: 4.8, tenis: 5.2, brazo: 3.8, cuello: 4.4 }, E: 1.4, cuello: true,
      k: { cabeza: 8 / 15, cuello: 0.7, tronco: 14 / 12, muneca: 0.8, mano: 1.5, pie: 0.8, reloj: 0.8 }, L: 16 / (14 / 12), suelo: 21.3 },
  };
  /** Dónde está cada marco en esta pose: {x, y, r (grados), k}. La cosa se pinta dentro de `translate rotate scale` de su marco. */
  function marcos(d, H) {
    const [hx, hy] = H.hombro, [cx, cy] = H.cadera, rad = 180 / Math.PI, a = H.lados[0];
    const lean = Math.atan2(hx - cx, cy - hy) * rad, dir = Math.atan2(a.mano[1] - a.codo[1], a.mano[0] - a.codo[0]) * rad;
    return {
      cabeza: { x: hx + d.M.cuello, y: d.M.cy, r: 0, k: d.k.cabeza },
      cuello: { x: hx, y: hy, r: lean, k: d.k.cuello },
      tronco: { x: hx, y: hy, r: lean, k: d.k.tronco },
      muneca: { x: a.codo[0] + 0.74 * (a.mano[0] - a.codo[0]), y: a.codo[1] + 0.74 * (a.mano[1] - a.codo[1]), r: dir, k: d.k.muneca },
      mano: { x: a.mano[0], y: a.mano[1], r: 0, k: d.k.mano },
      pie0: { x: H.lados[0].pie[0], y: H.lados[0].pie[1], r: 0, k: d.k.pie },
      pie1: { x: H.lados[1].pie[0], y: H.lados[1].pie[1], r: 0, k: d.k.pie },
    };
  }
  const tf = (m) => `translate(${m.x.toFixed(2)} ${m.y.toFixed(2)})` + (m.r ? ` rotate(${m.r.toFixed(2)})` : "") + (m.k !== 1 ? ` scale(${m.k.toFixed(4)})` : "");
  const dibujo = (x, d) => (typeof x.svg === "function" ? x.svg(d) : x.svg);

  /** El reloj (quien.reloj): en la muñeca del brazo de enfrente. La correa cruza el antebrazo al 74 % y la carátula va encima, sin girar. `k` = escala (la figura es más delgada). */
  function reloj(padre, k = 1, haloG, E = 1.5) {
    const hr = el("circle", { r: 4.4 * k + E, fill: HALO }, haloG), g = el("g", {}, padre), correa = trazo(g, RELOJ, 3.6 * k, "butt"), cara = el("g", {}, g), c = el("g", { transform: `scale(${k})` }, cara);
    el("circle", { r: 4.4, fill: RELOJ }, c);
    el("circle", { r: 3.3, fill: RELOJ_CARA }, c);
    el("path", { d: "M0 0L-1.6 -1.6M0 0L2.1 -1", fill: "none", stroke: RELOJ, "stroke-width": 0.8, "stroke-linecap": "round" }, c);
    return (codo, mano) => {
      const dx = mano[0] - codo[0], dy = mano[1] - codo[1], l = Math.hypot(dx, dy) || 1, nx = -dy / l, ny = dx / l, a = 3.2 * k;
      const p = [codo[0] + dx * 0.74, codo[1] + dy * 0.74];
      correa.setAttribute("d", `M${pt([p[0] - nx * a, p[1] - ny * a])}L${pt([p[0] + nx * a, p[1] + ny * a])}`);
      cara.setAttribute("transform", `translate(${pt(p)})`); hr.setAttribute("cx", p[0].toFixed(1)); hr.setAttribute("cy", p[1].toFixed(1));
    };
  }

  /** Un cuerpo (`d` de CUERPOS) dentro de `padre`. `quien`: {foto, color, reloj, paso, viste (ids de cosa; antes `piezas`), nivel: "mini", regiones}.
   `pose("quieto" | "mira" | "corre" | "festeja" | "gana", fase)` y `coloca(x, y, escala, lado)`. Al animar solo cambian `transform`: las cosas no se vuelven a dibujar. */
  function cuerpo(d, padre, quien = {}) {
    const gr = d.g, g = el("g", { class: "v-corredor" }, padre), grande = d.nombre === "figura", mini = (quien.nivel || (grande ? "grande" : nivelDe(quien.alto))) === "mini";
    const E = mini ? 3 : d.E, capaHalo = el("g", { class: "v-halo" }, g), tw = (w) => trazo(capaHalo, HALO, w + 2 * E);   // el borde blanco: uno solo, debajo de todo
    const haloT = tw(gr.torso), haloN = d.cuello ? tw(gr.cuello) : null;
    const lado = (frente) => {
      const c = el("g", {}, g), t = frente ? ROPA : ATRAS;
      return { c, muslo: trazo(c, t, gr.muslo), pierna: trazo(c, t, gr.pierna), tenis: trazo(c, TENIS, gr.tenis), brazo: trazo(c, t, gr.brazo),
        h: { muslo: tw(gr.muslo), pierna: tw(gr.pierna), tenis: tw(gr.tenis), brazo: tw(gr.brazo) } };
    };
    const viste = (quien.viste || quien.piezas || []).filter((p) => COSAS[p] && (!mini || MINI.has(ranuraDe(p))));   // con cosas manda lo que se suma, no un objeto suelto
    const capas = { halo: capaHalo, atras: el("g", {}, g), brazo: null, medio: null, frente: null, arriba: null, regiones: null }, partes = [];
    const atras = lado(false);
    capas.brazo = el("g", {}, g);   // sobre el brazo de atrás (pulsera), bajo el torso
    const torso = trazo(g, "var(--accent)", gr.torso), cuello = d.cuello ? trazo(g, ROPA, gr.cuello) : null;
    capas.medio = el("g", {}, g);
    const delante = lado(true);
    capas.frente = el("g", {}, g);
    const paso = !grande && !viste.length && quien.paso && OBJETOS[quien.paso.objeto] ? quien.paso : null, enMano = !!paso && paso.donde === "mano";
    const ponReloj = quien.reloj && !enMano && !mini ? reloj(delante.c, d.k.reloj, capaHalo, E) : null;   // con reloj Garmin: se ve en su muñeca y, quieta, lo mira
    const objM = el("g", { class: "v-objeto" }, g);   // encima del brazo, debajo de la cabeza
    const cara = cabeza(g, d.M.r, quien.foto, quien.color, E);   // el aro de color y la foto nunca se tapan: lo de la cabeza va encima del aro (y <= -13.4), no sobre la cara
    const objC = el("g", { class: "v-objeto" }, g);
    capas.arriba = el("g", {}, g);
    capas.regiones = el("g", { class: "v-regiones" }, g);
    viste.forEach((id) => COSAS[id].partes.forEach((x) => {
      if (x.detalle && !grande) return;   // la capa `detalle` solo se ve en la figura grande
      const s = dibujo(x, d), k = d.k[x.marco.replace(/\d$/, "")];
      [[capas[x.capa], s, "v-pieza"], [capaHalo, silueta(s, (2 * E) / k), "v-silueta"]].forEach(([capa, svg, clase]) => {   // la cosa y su silueta blanca (en la capa del borde)
        const w = el("g", {}, capa), m = x.mece ? el("g", {}, w) : null;   // w: el marco; m: el vaivén (capa, bufanda, borla, lo que cuelga)
        el("g", { class: clase, "data-pieza": id }, m || w).innerHTML = svg;
        partes.push({ marco: x.marco, w, m, mece: x.mece });
      });
    }));
    if (quien.regiones) Object.keys(REGIONES).forEach((r) => [].concat(REGIONES[r].marco).forEach((marco) => {   // «Ver regiones»: cada caja, punteada, en su marco
      const [x0, y0, x1, y1] = REGIONES[r].caja(d), w = el("g", {}, capas.regiones);
      el("rect", { x: x0, y: y0, width: x1 - x0, height: y1 - y0, fill: "none", stroke: "var(--accent)", "stroke-width": 0.9, "stroke-dasharray": "2.4 1.8" }, w);
      el("text", { x: x0 + 0.6, y: y0 + 2.6, "font-size": 2.8, fill: "var(--muted)", "font-family": "var(--font-sans)" }, w).textContent = r;
      partes.push({ marco, w, m: null });
    }));
    if (paso) (enMano ? objM : objC).innerHTML = OBJETOS[paso.objeto];
    function pose(modo, fase = 0) {
      if (enMano && modo === "festeja") modo = "gana";   // con algo en la mano los brazos van abiertos: así no se esconde detrás de la cabeza
      const H = huesos(d.M, ponReloj && modo === "quieto" ? "mira" : modo, fase);
      [atras, delante].forEach((p, i) => {
        const s = H.lados[i], dedo = [s.pie[0] + gr.tenis * 0.7, s.pie[1]];
        const ds = { muslo: `M${pt(H.cadera)}L${pt(s.rodilla)}`, pierna: `M${pt(s.rodilla)}L${pt(s.pie)}`, tenis: `M${pt(s.pie)}L${pt(dedo)}`, brazo: `M${pt(H.hombro)}L${pt(s.codo)}L${pt(s.mano)}` };
        Object.keys(ds).forEach((k) => { p[k].setAttribute("d", ds[k]); p.h[k].setAttribute("d", ds[k]); });
        if (i === 1 && ponReloj) ponReloj(s.codo, s.mano);
        if (i === 1 && enMano) {   // cuelga de la mano, apartado de la cabeza (radio 17.4 + la mitad del objeto)
          const cx = H.hombro[0] + d.M.cuello, dx = s.mano[0] - cx, dy = s.mano[1] - d.M.cy, dd = Math.hypot(dx, dy) || 1;
          const lejos = Math.max(dd + 8, 17.4 + 11);
          objM.setAttribute("transform", `translate(${(cx + (dx / dd) * lejos).toFixed(1)} ${(d.M.cy + (dy / dd) * lejos).toFixed(1)})`);
        }
      });
      const t = `M${pt(H.cadera)}L${pt(H.hombro)}`;
      haloT.setAttribute("d", t); torso.setAttribute("d", t);
      if (cuello) { const n = `M${pt(H.hombro)}L${pt([H.hombro[0] + d.M.cuello * 0.8, d.M.cy + d.M.r * 0.6])}`; cuello.setAttribute("d", n); haloN.setAttribute("d", n); }
      const F = marcos(d, H), bal = !REDUCIDO && modo === "corre";
      partes.forEach((x) => {
        x.w.setAttribute("transform", tf(F[x.marco]));
        if (x.m) x.m.setAttribute("transform", bal ? `rotate(${(x.mece[0] * Math.sin(fase - 1.3)).toFixed(2)} ${x.mece[1]} ${x.mece[2]})` : "");   // movimiento secundario: se mece al correr
      });
      cara.pon(H.hombro[0] + d.M.cuello, d.M.cy);
      if (paso && !enMano) objC.setAttribute("transform", `translate(${H.hombro[0] + d.M.cuello} ${d.M.cy})`);
    }
    const coloca = (x, y, k = 1, haciaDonde = 1) => {
      g.setAttribute("transform", `translate(${x} ${y}) scale(${k * haciaDonde} ${k})`);
      cara.mira(haciaDonde);
    };
    pose("quieto");
    return { g, pose, coloca, d };
  }
  const monito = (padre, quien) => cuerpo(CUERPOS.monito, padre, quien);
  const figura = (padre, quien) => cuerpo(CUERPOS.figura, padre, quien);

  /** La distancia entre corredores según cuántos son: con más de 3, más juntos (achocados). */
  const sepDe = (n) => (n <= 3 ? SEP : SEP_MUCHOS);

  /** Lo que ocupan `n` corredores juntos (más la insignia si `resto` > 0), respecto al punto donde van: {x0, x1, y0, y1}. `sep` = distancia entre ellos. */
  function caja(n, resto, k = 1, sep = null) {
    if (sep === null) sep = sepDe(n);
    const medio = ((n - 1) * sep) / 2 + MEDIO;
    return { x0: -medio * k, x1: (medio + (resto > 0 ? MAS : 0)) * k, y0: -ALTO * k, y1: BAJO * k };
  }

  /** Varios corredores juntos y parejos (uno solo también vale), en el orden de la lista; `resto` > 0 agrega «+N» a la derecha.
   `sep` = distancia entre ellos (sin ella, `sepDe(n)`; `alto` = cuántos px mide cada uno en pantalla, para el nivel de detalle; más chica, más encimados: la tarjeta de Hoy). Quien trae `yo` va en su lugar de la fila
   pero pintado encima de los demás. */
  function peloton(padre, lista, resto = 0, sep = null, alto = 0) {
    const g = el("g", { class: "v-peloton", "aria-hidden": "true" }, padre);
    const apretado = lista.length > 3;   // más de 3: van achocados, mini
    const todos = lista.map((q) => monito(g, apretado && !(q && q.nivel) ? { ...q, nivel: "mini" } : alto && !(q && (q.nivel || q.alto)) ? { ...q, alto } : q)), n = todos.length;
    if (sep === null) sep = sepDe(n);
    lista.forEach((q, i) => { if (q && q.yo) g.appendChild(todos[i].g); });   // encima: su nodo al final, `todos[i]` sigue siendo el lugar i
    let insignia = null;
    if (resto > 0) {
      insignia = el("g", { class: "v-mas-n" }, g);
      el("circle", { r: 14, fill: "var(--surface)", stroke: "var(--ink)", "stroke-width": 1.5 }, insignia);
      el("text", { y: 5, "text-anchor": "middle", "font-size": 14, "font-weight": 700, "font-family": "var(--font-sans)", fill: "var(--ink)" }, insignia).textContent = "+" + resto;
    }
    return {
      g,
      pose(modo, fase = 0) { todos.forEach((m, i) => m.pose(modo, fase + i * 1.9)); },
      coloca(x, y, k = 1, lado = 1) {
        todos.forEach((m, i) => m.coloca(x + (i - (n - 1) / 2) * sep * k, y, k, lado));
        if (insignia) insignia.setAttribute("transform", `translate(${x + (((n - 1) / 2) * sep + MEDIO + MAS / 2) * k} ${y + M.cy * k}) scale(${k})`);
      },
    };
  }

  /** El dibujo de un objeto suelto (la estampita del pasaporte): un `<svg>` con su recuadro según vaya en la cabeza o en la mano; "" si no existe. */
  const CAJA_OBJ = { cabeza: "-24 -30 48 24", mano: "-12 -12 24 24" };
  const estampa = (objeto, donde) => (OBJETOS[objeto] ? `<svg viewBox="${CAJA_OBJ[donde] || CAJA_OBJ.mano}" focusable="false" aria-hidden="true">${OBJETOS[objeto]}</svg>` : "");

  /** Una cosa suelta (la fila de «Mi monito», el pasaporte): un `<svg>` con su recuadro, dibujada como va en «quieto» en el monito; "" si no existe. */
  const CAJA_PIEZA = CAJAS;
  function pieza(nombre) {
    const p = COSAS[nombre];
    if (!p || !CAJA_PIEZA[nombre]) return "";
    const d = CUERPOS.monito, F = marcos(d, huesos(d.M, "quieto", 0));
    const dentro = CAPAS.map((c) => p.partes.filter((x) => x.capa === c && !x.detalle).map((x) => `<g transform="${tf(F[x.marco])}">${dibujo(x, d)}</g>`).join("")).join("");
    return `<svg viewBox="${CAJA_PIEZA[nombre]}" focusable="false" aria-hidden="true">${dentro}</svg>`;
  }

  // ── Revisiones de regiones (para la consola y la prueba) ──
  const mundo = (m, [x0, y0, x1, y1]) => {   // la caja de un marco, ya en el mundo (el cuadro que la contiene)
    const c = Math.cos((m.r * Math.PI) / 180), s = Math.sin((m.r * Math.PI) / 180);
    const ps = [[x0, y0], [x1, y0], [x0, y1], [x1, y1]].map(([x, y]) => [m.x + m.k * (c * x - s * y), m.y + m.k * (s * x + c * y)]);
    return [Math.min(...ps.map((p) => p[0])), Math.min(...ps.map((p) => p[1])), Math.max(...ps.map((p) => p[0])), Math.max(...ps.map((p) => p[1]))];
  };
  /** Pares de regiones que se enciman en «quieto» (sin contar las capas sobre el cuerpo ni mano/muñeca). [] = bien. */
  function regionesEncimadas(cual = "monito") {
    const d = CUERPOS[cual], F = marcos(d, huesos(d.M, "quieto", 0)), lista = [];
    Object.keys(REGIONES).forEach((r) => [].concat(REGIONES[r].marco).forEach((m) => lista.push([r, mundo(F[m], REGIONES[r].caja(d))])));
    const fuera = [];
    for (let i = 0; i < lista.length; i++) for (let j = i + 1; j < lista.length; j++) {
      const [a, A] = lista[i], [b, B] = lista[j];
      if (a === b || SIN_CONTAR(a, b)) continue;
      if (A[0] < B[2] - 0.01 && B[0] < A[2] - 0.01 && A[1] < B[3] - 0.01 && B[1] < A[3] - 0.01) fuera.push(a + " / " + b);
    }
    return fuera;
  }
  /** Revisa en el navegador (getBBox) que cada parte de cada cosa quede dentro de la región de su ranura (la de su base, si es mejora). Devuelve las que se salen. */
  function revisa(ids, cual = "monito", tolerancia = 1) {
    const d = CUERPOS[cual], fuera = [], svg = el("svg", { width: 0, height: 0, style: "position:absolute" }, document.body);
    ids.forEach((id) => {
      const r = REGIONES[ranuraDe(id)];
      if (!r) return;
      const [x0, y0, x1, y1] = r.caja(d);
      COSAS[id].partes.forEach((x) => {
        const g = el("g", {}, svg); g.innerHTML = dibujo(x, d);
        const b = g.getBBox();
        if (![].concat(r.marco).includes(x.marco)) fuera.push(`${id}: frame ${x.marco}, region frame ${r.marco}`);
        else if (b.x < x0 - tolerancia || b.y < y0 - tolerancia || b.x + b.width > x1 + tolerancia || b.y + b.height > y1 + tolerancia)
          fuera.push(`${id}${x.detalle ? " (detalle)" : ""}: [${b.x.toFixed(1)} ${b.y.toFixed(1)} ${(b.x + b.width).toFixed(1)} ${(b.y + b.height).toFixed(1)}] fuera de ${ranuraDe(id)} [${x0} ${y0} ${x1} ${y1}]`);
        g.remove();
      });
    });
    svg.remove();
    return fuera;
  }

  return { monito, figura, peloton, caja, sepDe, estampa, pieza, revisa, regionesEncimadas, ranuraDe, nivelDe, ORDEN, MINI_PX, datos: { COSAS, CUERPOS, REGIONES, huesos, marcos, tf, dibujo } };
})();
