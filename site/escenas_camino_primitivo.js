// Los fondos propios de las escenas del Camino Primitivo (ver `registrar` en escenas.js): Oviedo, Salas, Pola de Allande, Grandas de Salime,
// Lugo, Santiago de Compostela y Fisterra (salida = de mañana; llegada = de tarde o de noche), acomodados a las zonas que el reproductor necesita
// libres. Aquí no van corredores, letrero, cuenta, sello ni confeti. Todo sale de pinta(ms): sin relojes propios. Colores solo con las variables
// `--viaje-esc-*` de tokens.css. Se pide con Tu viaje, después de escenas.js; si no llega, salen las escenas genéricas.
(() => {
  const { el, pon, tramo, suave } = ESCENAS.util;
  const col = (f) => "var(--" + "viaje-esc-" + f + ")";

  /** El cielo en degradado, de arriba abajo. */
  function cielo(svg, id, colores) {
    const g = el("linearGradient", { id, x1: 0, y1: 0, x2: 0, y2: 1 }, el("defs", {}, svg));
    colores.forEach((c, i) => el("stop", { offset: i / (colores.length - 1), "stop-color": col(c) }, g));
    el("rect", { width: 400, height: 390, fill: `url(#${id})` }, svg);
  }

  const caja = (x, y, w, h, color, p, extra = {}) => el("rect", { x, y, width: w, height: h, fill: col(color), ...extra }, p);
  const forma = (d, color, p, extra = {}) => el("path", { d, fill: col(color), ...extra }, p);
  const AMANECER = ["alba1", "alba2", "alba3", "alba4"], ATARDECER = ["tarde1", "tarde2", "tarde3", "tarde4"], NOCHE = ["noche1", "noche2", "noche3", "tarde2"];

  /** El camino de piedra donde pisan los corredores. */
  function calle(svg) {
    caja(0, 346, 400, 44, "calle", svg); caja(0, 346, 400, 5, "piedra5", svg);
    for (let x = 8; x < 400; x += 40) caja(x, 376, 22, 4, "crema", svg, { rx: 2 });
    for (let x = 0; x < 400; x += 26) caja(x + ((x / 26) % 2) * 9, 360, 14, 3, "junta", svg, { rx: 1.5, opacity: 0.5 });
  }

  /** Montes en capas: cada capa es [y, alto de las olas, color, opacidad]; desfase para que no se repitan. */
  function montes(svg, capas) {
    capas.forEach(([y, a, color, op], i) => {
      let d = `M0 ${y}`;
      for (let x = 0; x <= 400; x += 50) d += `Q${x + 25} ${y - a * (i % 2 ? 1 : -0.4) - ((x / 50 + i * 3) % 3) * a * 0.4} ${x + 50} ${y - ((x / 50 + i) % 2) * a * 0.3}`;
      forma(d + "V346H0Z", color, svg, { opacity: op });
    });
  }

  /** Un pájaro que bate las alas en [x, y]; devuelve el nodo (se mueve con translate y se «bate» con `bate`). */
  function pajaro(p, color = "oscuro2", k = 1) {
    const g = el("g", { class: "v-esc-pajaro" }, p);
    const ala = el("path", { fill: "none", stroke: col(color), "stroke-width": 2 * k, "stroke-linecap": "round" }, g);
    return { g, bate: (t) => pon(ala, { d: `M${-7 * k} ${(-2 - 4 * Math.sin(t)) * k}Q${-3 * k} ${-1 * k} 0 0Q${3 * k} ${-1 * k} ${7 * k} ${(-2 - 4 * Math.sin(t)) * k}` }) };
  }

  /** Una nube achatada. */
  function nube(p, x, y, k, color = "blanco", op = 0.8) {
    const g = el("g", { transform: `translate(${x} ${y}) scale(${k})`, opacity: op }, p);
    [[-18, 4, 18, 9], [3, -3, 22, 13], [26, 5, 15, 8]].forEach(([cx, cy, rx, ry]) => el("ellipse", { cx, cy, rx, ry, fill: col(color) }, g));
    return g;
  }

  /** Estrellas fijas que titilan; devuelve su pinta(ms). */
  function estrellas(p, lista) {
    const e = lista.map(([cx, cy], i) => el("circle", { cx, cy, r: 1.5 + (i % 3) * 0.4, fill: col("blanco") }, p));
    return (ms) => e.forEach((s, i) => pon(s, { opacity: 0.35 + 0.55 * Math.abs(Math.sin(ms / 520 + i * 1.7)) }));
  }
  const ESTRELLAS = [[24, 40], [88, 66], [150, 34], [214, 74], [262, 38], [326, 70], [378, 30], [56, 92], [300, 96]];

  /** Un árbol redondo con tronco, base en [x, y]. */
  function arbol(p, x, y, k, color = "hoja") {
    const g = el("g", { transform: `translate(${x} ${y}) scale(${k})` }, p);
    caja(-3, -22, 6, 22, "madera", g);
    [[0, -34, 17], [-12, -24, 12], [12, -24, 12]].forEach(([cx, cy, r]) => el("circle", { cx, cy, r, fill: col(color) }, g));
  }

  /** Un hórreo asturiano sobre sus pegollos, base en [x, y]. */
  function horreo(p, x, y, k) {
    const g = el("g", { transform: `translate(${x} ${y}) scale(${k})` }, p);
    [-13, 13].forEach((px) => { caja(px - 3, -12, 6, 12, "piedra3", g); caja(px - 6, -14, 12, 3, "piedra4", g); });
    caja(-20, -34, 40, 20, "madera", g);
    for (let i = -16; i <= 16; i += 8) caja(i, -34, 1.6, 20, "oscuro", g, { opacity: 0.6 });
    forma("M-25 -34L0 -52L25 -34Z", "rojo2", g); caja(-0.8, -62, 1.6, 12, "oscuro2", g);
    forma("M-6 -62H6M0 -68V-56", "oscuro2", g, { fill: "none", stroke: col("oscuro2"), "stroke-width": 1.6 });
  }

  /** Una ventana de arco que se enciende: devuelve su nodo de luz (cambia `opacity`). */
  function ventanaArco(p, x, y, w, h) {
    forma(`M${x} ${y + h}V${y + w / 2}A${w / 2} ${w / 2} 0 0 1 ${x + w} ${y + w / 2}V${y + h}Z`, "vino", p);
    return forma(`M${x + 1.5} ${y + h}V${y + w / 2}A${w / 2 - 1.5} ${w / 2 - 1.5} 0 0 1 ${x + w - 1.5} ${y + w / 2}V${y + h}Z`, "oro", p, { opacity: 0 });
  }

  /** La catedral de San Salvador de Oviedo: la torre gótica de la izquierda con su aguja y el pórtico; base en y = 250. */
  function catedralOviedo(p, luces) {
    caja(172, 150, 150, 100, "piedra2", p); caja(172, 150, 150, 5, "piedra4", p);
    forma("M172 150L247 108L322 150Z", "piedra3", p, { stroke: col("piedra5"), "stroke-width": 2, "stroke-linejoin": "round" });
    caja(60, 104, 56, 146, "piedra", p); caja(56, 102, 64, 6, "piedra4", p);
    forma("M62 102L88 40L114 102Z", "piedra3", p, { stroke: col("piedra5"), "stroke-width": 2, "stroke-linejoin": "round" });
    caja(87.2, 24, 1.6, 18, "piedra5", p); caja(82, 29, 12, 1.6, "piedra5", p);
    [[72, 122], [98, 122], [72, 172], [98, 172]].forEach(([x, y]) => luces.push(ventanaArco(p, x, y, 12, 28)));
    caja(116, 130, 56, 120, "piedra2", p);
    forma("M122 250V196A22 22 0 0 1 166 196V250Z", "oscuro2", p, { stroke: col("piedra5"), "stroke-width": 3 });
    forma("M130 250V198A14 14 0 0 1 158 198V250Z", "oscuro", p);
    [[184, 168], [212, 168], [240, 168], [268, 168], [296, 168]].forEach(([x, y]) => luces.push(ventanaArco(p, x, y, 14, 30)));
    caja(172, 214, 150, 5, "piedra4", p);
    for (let x = 180; x < 320; x += 22) caja(x, 222, 4, 28, "piedra4", p);
  }

  // ── Oviedo ──────────────────────────────────────────────────────────────────

  /** Salida: amanece sobre la catedral de San Salvador; el sol sube tras la aguja y las palomas cruzan la plaza. */
  function oviedoSalida(svg) {
    cielo(svg, "v-esc-cielo-oviedo", AMANECER);
    const sol = el("circle", { cx: 330, cy: 240, r: 27, fill: col("sol") }, svg);
    const nubes = [nube(svg, 180, 130, 1, "alba4", 0.7), nube(svg, 322, 118, 0.8, "alba4", 0.6)];
    montes(svg, [[262, 24, "selva", 0.55], [290, 18, "selva2", 0.7]]);
    forma("M-10 250H410V346H-10Z", "plaza2", svg);
    catedralOviedo(svg, []);
    caja(0, 250, 400, 96, "plaza", svg); caja(0, 250, 400, 4, "plaza2", svg);
    for (let x = 0; x < 400; x += 32) for (let y = 262; y < 346; y += 18) caja(x + ((y / 18) % 2) * 16, y, 28, 2, "junta", svg, { opacity: 0.55 });
    [[30, 262], [370, 262]].forEach(([x, y]) => arbol(svg, x, y + 30, 1.2, "selva2"));
    calle(svg);
    const aves = [0, 1, 2, 3, 4].map((i) => pajaro(svg, "pluma2", 1.2));
    return (ms) => {
      pon(sol, { cy: 240 - 120 * suave(tramo(ms, 0, 3400)) });
      nubes.forEach((n, i) => pon(n, { transform: `translate(${(i ? 322 : 180) + ms * 0.006} ${i ? 118 : 130}) scale(${i ? 0.8 : 1})` }));
      aves.forEach((a, i) => {
        const t = tramo(ms, 500 + i * 380, 4200);
        pon(a.g, { transform: `translate(${-20 + 440 * t} ${150 + i * 14 - 40 * Math.sin(t * Math.PI)})`, opacity: t > 0 && t < 1 ? 1 : 0 });
        a.bate(ms / 90 + i);
      });
    };
  }

  /** Llegada: anochece en la plaza de la catedral; sus ventanas se encienden, los faroles también, y el cielo se llena de estrellas. */
  function oviedoLlegada(svg) {
    cielo(svg, "v-esc-cielo-oviedo-tarde", ATARDECER);
    const brilla = estrellas(svg, ESTRELLAS.slice(0, 7));
    const luna = el("circle", { cx: 332, cy: 126, r: 17, fill: col("sol") }, svg);
    montes(svg, [[262, 24, "selva", 0.6]]);
    const luces = [];
    catedralOviedo(svg, luces);
    caja(0, 250, 400, 96, "plaza", svg); caja(0, 250, 400, 4, "plaza2", svg);
    const faroles = [34, 366].map((x) => {
      caja(x - 2, 232, 4, 62, "oscuro2", svg); caja(x - 8, 224, 16, 12, "vino", svg);
      return { foco: caja(x - 5, 226, 10, 8, "oro", svg, { opacity: 0.2 }), brillo: el("circle", { cx: x, cy: 230, r: 30, fill: col("oro"), opacity: 0 }, svg) };
    });
    // un escanciador: la botella arriba, el vaso abajo, y el chorro de sidra entre los dos
    calle(svg);
    const sidra = el("path", { fill: "none", stroke: col("amarillo"), "stroke-width": 2.4, "stroke-linecap": "round" }, svg);
    const botella = forma("M-4 0V-20Q-4 -26 -2 -30V-42H2V-30Q4 -26 4 -20V0Z", "selva2", svg);
    const vaso = forma("M-6 0L-4 -16H4L6 0Z", "crema", svg, { opacity: 0.85 });
    return (ms) => {
      brilla(ms);
      pon(luna, { cy: 126 - 4 * suave(tramo(ms, 0, 4000)) });
      luces.forEach((l, i) => pon(l, { opacity: 0.9 * tramo(ms, 500 + ((i * 5) % luces.length) * 260, 500) }));
      faroles.forEach((f, i) => {
        const luz = tramo(ms, 900 + i * 500, 600);
        pon(f.foco, { opacity: 0.2 + 0.8 * luz }); pon(f.brillo, { opacity: luz * (0.22 + 0.04 * Math.sin(ms / 200 + i)) });
      });
      const baja = tramo(ms, 1500, 1400), llena = tramo(ms, 2600, 2200);
      pon(botella, { transform: `translate(318 ${300 - 36 * baja + 4 * Math.sin(ms / 400)}) rotate(${150 * baja * (1 - 0.3 * llena)})` });
      pon(vaso, { transform: "translate(338 342)" });
      pon(sidra, { d: baja > 0.9 && llena < 1 ? `M326 266Q332 300 338 ${338 - 18 * llena}` : "M0 0", opacity: llena < 1 ? 0.9 : 0 });
    };
  }

  // ── Salas ───────────────────────────────────────────────────────────────────

  /** La torre medieval de Salas (con almenas y bandera) a la izquierda y la colegiata detrás; base en y = 300. */
  function torreSalas(svg, luces) {
    caja(206, 226, 120, 74, "piedra", svg); forma("M200 226L266 188L332 226Z", "rojo2", svg, { stroke: col("ocre"), "stroke-width": 2, "stroke-linejoin": "round" });
    caja(222, 210, 22, 16, "piedra2", svg); forma("M218 211L233 192L248 211Z", "oscuro2", svg);
    luces.push(ventanaArco(svg, 254, 244, 14, 30), ventanaArco(svg, 290, 244, 14, 30));
    caja(86, 160, 62, 140, "piedra2", svg); caja(86, 160, 62, 4, "piedra5", svg);
    for (let x = 86; x < 148; x += 16) caja(x, 150, 10, 10, "piedra2", svg);
    forma("M110 300V270A8 8 0 0 1 126 270V300Z", "oscuro2", svg);
    luces.push(ventanaArco(svg, 110, 190, 16, 34), ventanaArco(svg, 110, 232, 16, 24));
    caja(116.2, 112, 1.8, 38, "oscuro2", svg);
  }

  /** Salida: amanece entre montes verdes; la niebla del valle se desliza y la bandera de la torre ondea. */
  function salasSalida(svg) {
    cielo(svg, "v-esc-cielo-salas", AMANECER);
    const sol = el("circle", { cx: 60, cy: 250, r: 26, fill: col("sol") }, svg);
    montes(svg, [[240, 28, "selva", 0.5], [270, 24, "selva2", 0.75], [304, 18, "hoja", 0.85]]);
    const nieblas = [[0, 240, 260], [180, 262, 240]].map(([x, y, w], i) => el("rect", { x, y, width: w, height: 14, rx: 7, fill: col("blanco"), opacity: 0.38 + i * 0.1 }, svg));
    caja(0, 300, 400, 46, "selva2", svg);
    torreSalas(svg, []);
    const bandera = forma("M118 112H146L138 120L146 128H118Z", "rojo", svg);
    arbol(svg, 40, 330, 1.3); horreo(svg, 352, 336, 0.9);
    calle(svg);
    return (ms) => {
      pon(sol, { cy: 250 - 112 * suave(tramo(ms, 0, 3400)) });
      nieblas.forEach((n, i) => pon(n, { x: (i ? 180 : 0) + 40 * Math.sin(ms / 1300 + i * 2) + ms * 0.01 }));
      pon(bandera, { d: `M118 112Q${130 + Math.sin(ms / 160) * 3} ${109 + Math.sin(ms / 190)} 146 ${112 + Math.sin(ms / 140)}L138 120L146 128Q${130 + Math.sin(ms / 170) * 3} ${131} 118 128Z` });
    };
  }

  /** Llegada: atardece sobre Salas; las ventanas se encienden y las golondrinas dan vueltas alrededor de la torre. */
  function salasLlegada(svg) {
    cielo(svg, "v-esc-cielo-salas-tarde", ATARDECER);
    const sol = el("circle", { cx: 330, cy: 170, r: 28, fill: col("sol") }, svg);
    montes(svg, [[240, 28, "selva", 0.7], [270, 24, "selva2", 0.85]]);
    caja(0, 300, 400, 46, "selva2", svg);
    const luces = [];
    torreSalas(svg, luces);
    forma("M118 112H146L138 120L146 128H118Z", "rojo", svg);
    horreo(svg, 350, 336, 0.9); arbol(svg, 40, 330, 1.3);
    calle(svg);
    const aves = [0, 1, 2, 3].map(() => pajaro(svg, "oscuro2", 1.1));
    return (ms) => {
      pon(sol, { cy: 170 + 62 * suave(tramo(ms, 0, 6000)) });
      luces.forEach((l, i) => pon(l, { opacity: 0.9 * tramo(ms, 900 + i * 450, 600) }));
      aves.forEach((a, i) => {
        const u = ms / 900 + i * 1.6;
        pon(a.g, { transform: `translate(${118 + Math.cos(u) * (60 + i * 8)} ${118 + Math.sin(u * 1.2) * 22 + i * 6})` });
        a.bate(ms / 80 + i * 2);
      });
    };
  }

  // ── Pola de Allande ─────────────────────────────────────────────────────────

  /** Salida: amanece en el valle; capas de niebla entre los montes y un rayo de sol que se abre paso. */
  function polaSalida(svg) {
    cielo(svg, "v-esc-cielo-pola", AMANECER);
    const sol = el("circle", { cx: 300, cy: 236, r: 30, fill: col("sol") }, svg);
    const rayos = [0, 1, 2].map((i) => forma(`M${290 + i * 22} 190L${260 + i * 50} 346H${290 + i * 50}Z`, "sol", svg, { opacity: 0 }));
    montes(svg, [[220, 34, "noche3", 0.6], [252, 30, "selva", 0.75], [288, 26, "selva2", 0.9]]);
    const nieblas = [[0, 236], [200, 258], [60, 282]].map(([x, y], i) => el("ellipse", { cx: x + 100, cy: y, rx: 130, ry: 11, fill: col("blanco"), opacity: 0.42 }, svg));
    caja(0, 300, 400, 46, "hoja", svg);
    // la iglesia del pueblo y casas de pizarra
    caja(64, 262, 44, 38, "piedra2", svg); forma("M58 262L86 236L114 262Z", "oscuro", svg); caja(78, 276, 16, 24, "oscuro2", svg, { rx: 8 });
    caja(112, 250, 14, 50, "piedra", svg); forma("M110 250L119 232L128 250Z", "oscuro", svg);
    [[250, 276], [298, 282], [340, 272]].forEach(([x, y]) => { caja(x, y, 34, 24, "piedra2", svg); forma(`M${x - 4} ${y}L${x + 17} ${y - 16}L${x + 38} ${y}Z`, "oscuro", svg); caja(x + 12, y + 10, 9, 14, "vino", svg); });
    arbol(svg, 190, 330, 1.2, "selva2");
    calle(svg);
    return (ms) => {
      pon(sol, { cy: 236 - 100 * suave(tramo(ms, 0, 3600)) });
      rayos.forEach((r, i) => pon(r, { opacity: 0.22 * tramo(ms, 1400 + i * 400, 1400) }));
      nieblas.forEach((n, i) => pon(n, { transform: `translate(${(Math.sin(ms / 1500 + i * 2.1) * 36) - ms * 0.008 * (i % 2 ? -1 : 1)} 0)`, opacity: 0.42 - 0.25 * tramo(ms, 2200, 3600) * (i === 1 ? 1 : 0.5) }));
    };
  }

  /** Llegada: anochece en Pola de Allande; humo de chimeneas, ventanas que se encienden y las estrellas. */
  function polaLlegada(svg) {
    cielo(svg, "v-esc-cielo-pola-tarde", NOCHE);
    const brilla = estrellas(svg, ESTRELLAS);
    montes(svg, [[230, 34, "noche2", 0.8], [262, 30, "selva", 0.9], [292, 26, "selva2", 0.95]]);
    caja(0, 300, 400, 46, "selva2", svg);
    const luces = [];
    caja(64, 262, 44, 38, "piedra", svg); forma("M58 262L86 236L114 262Z", "oscuro", svg); luces.push(ventanaArco(svg, 78, 270, 16, 30));
    caja(112, 250, 14, 50, "piedra3", svg); forma("M110 250L119 232L128 250Z", "oscuro", svg);
    const humos = [];
    [[250, 276], [298, 282], [340, 272]].forEach(([x, y], i) => {
      caja(x, y, 34, 24, "piedra3", svg); forma(`M${x - 4} ${y}L${x + 17} ${y - 16}L${x + 38} ${y}Z`, "oscuro", svg);
      caja(x + 26, y - 20, 5, 10, "oscuro2", svg); luces.push(ventanaArco(svg, x + 11, y + 9, 10, 15));
      humos.push(Array.from({ length: 3 }, (_, j) => ({ n: el("circle", { r: 4, fill: col("pluma2"), opacity: 0 }, svg), x: x + 28, y: y - 22, t0: j / 3 + i * 0.2 })));
    });
    arbol(svg, 190, 330, 1.2, "selva");
    calle(svg);
    return (ms) => {
      brilla(ms);
      luces.forEach((l, i) => pon(l, { opacity: 0.95 * tramo(ms, 500 + i * 420, 500) }));
      humos.flat().forEach((h) => {
        const t = (ms / 2600 + h.t0) % 1;
        pon(h.n, { cx: h.x + Math.sin(t * 6 + h.t0 * 9) * 5 + t * 14, cy: h.y - 36 * t, r: 3 + 6 * t, opacity: 0.55 * (1 - t) * tramo(ms, 600, 800) });
      });
    };
  }

  // ── Grandas de Salime ───────────────────────────────────────────────────────

  /** La presa de Salime contra el cerro, con el embalse delante; devuelve las franjas del aliviadero. */
  function presa(svg) {
    forma("M-10 346V210Q60 150 130 190L250 172Q330 150 410 200V346Z", "selva", svg);
    forma("M250 176L346 172V312H250Z", "piedra5", svg);
    caja(250, 172, 96, 8, "piedra6", svg);
    for (let x = 258; x < 346; x += 17) caja(x, 190, 3, 120, "ocre", svg, { opacity: 0.5 });
    caja(0, 296, 250, 50, "mar2", svg); caja(0, 296, 250, 5, "mar1", svg);
    caja(346, 300, 54, 46, "mar2", svg);
    return [270, 290, 312, 332].map((x, i) => forma(`M${x} 196V308`, "blanco", svg, { fill: "none", stroke: col("blanco"), "stroke-width": 3.4, "stroke-dasharray": "10 8", opacity: 0, "stroke-linecap": "round" }));
  }

  /** Salida: amanece sobre el embalse; el sol sube tras los cerros, el agua brilla y un buitre da vueltas. */
  function grandasSalida(svg) {
    cielo(svg, "v-esc-cielo-grandas", AMANECER);
    const sol = el("circle", { cx: 90, cy: 240, r: 26, fill: col("sol") }, svg);
    nube(svg, 220, 112, 1, "alba4", 0.7);
    const aliviadero = presa(svg);
    const brillos = [[30, 312, 60], [80, 326, 48], [150, 308, 70], [190, 332, 40], [110, 318, 36]].map(([x, y, w], i) => caja(x, y, w, 2.6, i % 2 ? "alba4" : "sol", svg, { rx: 1.3, opacity: 0.6 }));
    arbol(svg, 360, 340, 1.1, "selva2"); arbol(svg, 22, 342, 1, "selva2");
    calle(svg);
    const buitre = pajaro(svg, "oscuro2", 1.6);
    return (ms) => {
      pon(sol, { cy: 240 - 118 * suave(tramo(ms, 0, 3400)) });
      aliviadero.forEach((a, i) => pon(a, { opacity: 0.55 * tramo(ms, 1500, 900), "stroke-dashoffset": -(ms / 24 + i * 5) % 18 }));
      brillos.forEach((b, i) => pon(b, { transform: `translate(${Math.sin(ms / 600 + i * 1.7) * 7} 0)` }));
      pon(buitre.g, { transform: `translate(${150 + Math.cos(ms / 1500) * 80} ${120 + Math.sin(ms / 1500) * 14})` });
      buitre.bate(Math.sin(ms / 700) * 0.9 + 1);
    };
  }

  /** Llegada: de noche, la presa con su luz encendida y la luna sobre el embalse; el aliviadero sigue cayendo. */
  function grandasLlegada(svg) {
    cielo(svg, "v-esc-cielo-grandas-tarde", NOCHE);
    const brilla = estrellas(svg, ESTRELLAS);
    const luna = el("circle", { cx: 100, cy: 160, r: 18, fill: col("sol") }, svg);
    const aliviadero = presa(svg);
    const focos = [262, 290, 318, 340].map((x) => ({ n: caja(x - 2.5, 183, 5, 5, "oro", svg, { opacity: 0, rx: 2.5 }), b: el("circle", { cx: x, cy: 186, r: 14, fill: col("oro"), opacity: 0 }, svg) }));
    const estela = caja(86, 304, 28, 2.8, "sol", svg, { rx: 1.4, opacity: 0.5 }), estela2 = caja(90, 316, 20, 2.8, "sol", svg, { rx: 1.4, opacity: 0.4 });
    arbol(svg, 360, 340, 1.1, "selva"); arbol(svg, 22, 342, 1, "selva");
    calle(svg);
    return (ms) => {
      brilla(ms);
      pon(luna, { cy: 160 - 24 * suave(tramo(ms, 0, 5000)) });
      aliviadero.forEach((a, i) => pon(a, { opacity: 0.5, "stroke-dashoffset": -(ms / 24 + i * 5) % 18 }));
      focos.forEach((f, i) => { const l = tramo(ms, 800 + i * 450, 500); pon(f.n, { opacity: l }); pon(f.b, { opacity: 0.28 * l }); });
      pon(estela, { transform: `translate(${Math.sin(ms / 500) * 5} 0)` }); pon(estela2, { transform: `translate(${Math.sin(ms / 430 + 2) * 5} 0)` });
    };
  }

  // ── Lugo ────────────────────────────────────────────────────────────────────

  /** La muralla romana de Lugo con sus torres redondas y una puerta; devuelve los focos de sus almenas. */
  function muralla(svg, color) {
    caja(-10, 196, 420, 70, color, svg); caja(-10, 196, 420, 5, "piedra4", svg);
    for (let x = -4; x < 410; x += 24) caja(x, 186, 14, 12, color, svg);
    for (let x = 6; x < 410; x += 48) { forma(`M${x} 266V250A6 6 0 0 1 ${x + 12} 250V266Z`, "oscuro", svg, { opacity: 0.5 }); }
    const focos = [];
    [70, 190, 330].forEach((x) => {
      caja(x - 22, 138, 44, 128, "piedra", svg); caja(x - 26, 134, 52, 8, "piedra3", svg);
      for (let i = -24; i < 24; i += 14) caja(x + i, 124, 10, 12, "piedra", svg);
      forma(`M${x - 6} 200V190A6 6 0 0 1 ${x + 6} 190V200Z`, "oscuro2", svg);
      focos.push(el("circle", { cx: x, cy: 166, r: 4, fill: col("oro"), opacity: 0 }, svg), el("circle", { cx: x, cy: 166, r: 22, fill: col("oro"), opacity: 0 }, svg));
    });
    // la puerta: el arco por donde pasa el camino
    forma("M240 266V232A26 26 0 0 1 292 232V266Z", "oscuro2", svg, { stroke: col("piedra4"), "stroke-width": 4 });
    return focos;
  }

  /** Salida: amanece tras la muralla romana de Lugo; el sol sube entre sus torres y una bandera ondea en la más alta. */
  function lugoSalida(svg) {
    cielo(svg, "v-esc-cielo-lugo", AMANECER);
    const sol = el("circle", { cx: 130, cy: 232, r: 28, fill: col("sol") }, svg);
    const n1 = nube(svg, 70, 130, 1, "alba4", 0.7), n2 = nube(svg, 300, 112, 0.8, "alba4", 0.6);
    montes(svg, [[196, 18, "selva", 0.5]]);
    muralla(svg, "piedra2");
    caja(189.2, 92, 1.8, 32, "oscuro2", svg);
    const bandera = forma("M191 94H214V108H191Z", "rojo", svg);
    caja(0, 266, 400, 80, "selva2", svg); caja(0, 266, 400, 5, "hoja", svg);
    arbol(svg, 36, 330, 1.3); arbol(svg, 372, 332, 1.2);
    calle(svg);
    const palomas = [0, 1, 2].map(() => pajaro(svg, "pluma2", 1.2));
    return (ms) => {
      pon(sol, { cy: 232 - 112 * suave(tramo(ms, 0, 3400)) });
      pon(n1, { transform: `translate(${70 + ms * 0.007} 130)` }); pon(n2, { transform: `translate(${300 + ms * 0.005} 112) scale(0.8)` });
      pon(bandera, { d: `M191 94Q${202 + Math.sin(ms / 160) * 3} ${91 + Math.sin(ms / 200) * 2} 214 94L208 101L214 108Q${202 + Math.sin(ms / 170) * 3} ${111} 191 108Z` });
      palomas.forEach((a, i) => {
        const t = tramo(ms, 700 + i * 600, 4200);
        pon(a.g, { transform: `translate(${420 - 440 * t} ${120 + i * 16 + 30 * Math.sin(t * Math.PI)})`, opacity: t > 0 && t < 1 ? 1 : 0 });
        a.bate(ms / 85 + i);
      });
    };
  }

  /** Llegada: de noche, la muralla iluminada; las antorchas de sus torres se encienden y titilan. */
  function lugoLlegada(svg) {
    cielo(svg, "v-esc-cielo-lugo-tarde", ATARDECER);
    const brilla = estrellas(svg, ESTRELLAS.slice(0, 6));
    const sol = el("circle", { cx: 300, cy: 214, r: 26, fill: col("sol") }, svg);
    montes(svg, [[196, 18, "selva", 0.7]]);
    const focos = muralla(svg, "piedra3");
    caja(0, 266, 400, 80, "selva2", svg); caja(0, 266, 400, 5, "hoja", svg);
    // dos faroles junto a la puerta
    const faroles = [226, 306].map((x) => { caja(x - 1.5, 232, 3, 38, "oscuro2", svg); return caja(x - 5, 224, 10, 10, "oro", svg, { opacity: 0.2 }); });
    arbol(svg, 36, 330, 1.3, "selva2"); arbol(svg, 372, 332, 1.2, "selva2");
    calle(svg);
    return (ms) => {
      brilla(ms);
      pon(sol, { cy: 214 + 40 * suave(tramo(ms, 0, 6000)) });
      focos.forEach((f, i) => {
        const l = tramo(ms, 700 + Math.floor(i / 2) * 650, 600), parpadeo = 1 + 0.12 * Math.sin(ms / 130 + i * 3);
        pon(f, i % 2 ? { opacity: 0.3 * l * parpadeo } : { opacity: l });
      });
      faroles.forEach((f, i) => pon(f, { opacity: 0.2 + 0.8 * tramo(ms, 2600 + i * 500, 500) }));
    };
  }

  // ── Santiago de Compostela ──────────────────────────────────────────────────

  /** La fachada del Obradoiro: las dos torres barrocas, la escalinata y el cuerpo central; devuelve las ventanas. */
  function obradoiro(svg, piedra) {
    const luces = [];
    caja(104, 130, 192, 138, piedra, svg);
    [[104, 54], [242, 54]].forEach(([x, w]) => {
      caja(x, 76, w, 192, piedra, svg); caja(x - 4, 72, w + 8, 6, "piedra4", svg);
      forma(`M${x + 4} 72Q${x + 4} 40 ${x + w / 2} 28Q${x + w - 4} 40 ${x + w - 4} 72Z`, "piedra3", svg, { stroke: col("piedra5"), "stroke-width": 2 });
      caja(x + w / 2 - 1, 14, 2, 16, "piedra5", svg); caja(x + w / 2 - 6, 19, 12, 2, "piedra5", svg);
      [92, 144, 196].forEach((y) => luces.push(ventanaArco(svg, x + w / 2 - 7, y, 14, 32)));
    });
    forma("M158 130L200 84L242 130Z", "piedra3", svg, { stroke: col("piedra5"), "stroke-width": 2, "stroke-linejoin": "round" });
    forma("M192 134A8 8 0 0 1 208 134Z", "oro", svg);
    [[164, 150], [184, 150], [204, 150], [224, 150]].forEach(([x, y]) => luces.push(ventanaArco(svg, x, y, 10, 24)));
    forma("M170 268V224A30 30 0 0 1 230 224V268Z", "oscuro2", svg, { stroke: col("piedra4"), "stroke-width": 3 });
    caja(120, 220, 40, 3, "piedra4", svg); caja(240, 220, 40, 3, "piedra4", svg);
    for (let i = 0; i < 4; i++) caja(96 - i * 6, 268 + i * 4, 208 + i * 12, 4, i % 2 ? "piedra3" : "piedra4", svg);
    return luces;
  }

  /** Salida: amanece en la plaza del Obradoiro; el sol sube tras las torres, las campanas se mecen y las palomas cruzan la plaza. */
  function santiagoSalida(svg) {
    cielo(svg, "v-esc-cielo-santiago", AMANECER);
    const sol = el("circle", { cx: 340, cy: 230, r: 26, fill: col("sol") }, svg);
    nube(svg, 70, 130, 1, "alba4", 0.7);
    caja(0, 280, 400, 66, "plaza", svg); caja(0, 280, 400, 4, "plaza2", svg);
    obradoiro(svg, "piedra2");
    caja(0, 290, 400, 56, "plaza", svg);
    for (let x = 0; x < 400; x += 32) for (let y = 296; y < 346; y += 16) caja(x + ((y / 16) % 2) * 16, y, 28, 2, "junta", svg, { opacity: 0.55 });
    const campanas = [131, 269].map((x) => ({ x, n: forma("M-5 0Q-5 -9 0 -11Q5 -9 5 0Z", "oro", svg) }));
    calle(svg);
    const aves = [0, 1, 2, 3].map(() => pajaro(svg, "pluma2", 1.2));
    return (ms) => {
      pon(sol, { cy: 230 - 112 * suave(tramo(ms, 0, 3400)) });
      campanas.forEach((c, i) => pon(c.n, { transform: `translate(${c.x} 66) rotate(${Math.sin(ms / 210 + i * 2) * 24 * tramo(ms, 600, 800)})` }));
      aves.forEach((a, i) => {
        const t = tramo(ms, 500 + i * 420, 4300);
        pon(a.g, { transform: `translate(${-20 + 440 * t} ${110 + i * 12 + 24 * Math.sin(t * Math.PI * 2)})`, opacity: t > 0 && t < 1 ? 1 : 0 });
        a.bate(ms / 85 + i);
      });
    };
  }

  /** Llegada: anochece en la catedral; sus ventanas se encienden y el botafumeiro cruza la nave, con su humo. */
  function santiagoLlegada(svg) {
    cielo(svg, "v-esc-cielo-santiago-tarde", ATARDECER);
    const brilla = estrellas(svg, ESTRELLAS.slice(0, 6));
    caja(0, 280, 400, 66, "plaza", svg); caja(0, 280, 400, 4, "plaza2", svg);
    const luces = obradoiro(svg, "piedra3");
    // el resplandor del portón y el hilo del que cuelga el botafumeiro
    const resplandor = el("ellipse", { cx: 200, cy: 250, rx: 70, ry: 40, fill: col("oro"), opacity: 0 }, svg);
    caja(0, 290, 400, 56, "plaza", svg);
    const humos = Array.from({ length: 9 }, (_, i) => ({ n: el("circle", { r: 3, fill: col("pluma2"), opacity: 0 }, svg), i }));
    const pendulo = el("g", {}, svg);
    el("path", { d: "M0 0V92", stroke: col("oscuro"), "stroke-width": 1.6 }, pendulo);
    const incensario = el("g", { transform: "translate(0 92)" }, pendulo);
    forma("M-9 0Q-10 -8 0 -12Q10 -8 9 0Q9 12 0 14Q-9 12 -9 0Z", "oro", incensario);
    caja(-9, -2, 18, 2, "ocre", incensario);
    calle(svg);
    return (ms) => {
      brilla(ms);
      luces.forEach((l, i) => pon(l, { opacity: 0.9 * tramo(ms, 400 + ((i * 3) % luces.length) * 250, 500) }));
      pon(resplandor, { opacity: 0.25 * tramo(ms, 700, 1400) });
      const fuerza = 0.15 + 0.85 * tramo(ms, 1000, 2600), ang = Math.sin(ms / 520) * 44 * fuerza;
      pon(pendulo, { transform: `translate(200 140) rotate(${ang})` });
      const rad = (ang * Math.PI) / 180, bx = 200 + Math.sin(rad) * 106, by = 140 + Math.cos(rad) * 106;
      humos.forEach((h) => {
        const t = (ms / 1800 + h.i / 9) % 1;
        pon(h.n, { cx: bx + Math.sin(t * 7 + h.i) * 4 - (ang > 0 ? 1 : -1) * t * 8, cy: by - 8 - 30 * t, r: 2.5 + 5 * t, opacity: 0.6 * (1 - t) * tramo(ms, 1400, 800) });
      });
    };
  }

  // ── Fisterra ────────────────────────────────────────────────────────────────

  /** El cabo: el acantilado a la izquierda con el faro encima y el mar al fondo; devuelve la luz del faro. */
  function cabo(svg, cuerpo) {
    forma("M-10 346V232Q40 214 96 226L150 246Q170 262 160 346Z", "piedra6", svg);
    forma("M-10 346V250Q30 238 80 250Q110 270 100 346Z", "piedra5", svg, { opacity: 0.6 });
    forma("M-10 232Q40 214 96 226L120 236Q60 230 -10 246Z", "selva2", svg);
    // el faro
    forma("M52 226L58 130H80L86 226Z", cuerpo, svg, { stroke: col("piedra5"), "stroke-width": 1.6 });
    caja(55, 160, 28, 8, "rojo2", svg); caja(53, 190, 32, 8, "rojo2", svg);
    caja(54, 124, 30, 6, "oscuro2", svg);
    forma("M56 124H82V108H56Z", "vino", svg); forma("M52 108L69 92L86 108Z", "rojo2", svg);
    return el("circle", { cx: 69, cy: 116, r: 7, fill: col("oro"), opacity: 0.4 }, svg);
  }

  /** Olas: franjas de espuma que suben y bajan sobre el mar. */
  function olas(svg, y0, n, color = "blanco") {
    return Array.from({ length: n }, (_, i) => ({ y: y0 + i * 12, n: el("path", { d: "M-30 0Q0 -5 30 0T90 0T150 0T210 0T270 0T330 0T390 0T450 0", fill: "none", stroke: col(color), "stroke-width": 2.4, "stroke-linecap": "round", opacity: 0.5 }, svg) }));
  }
  const muevenOlas = (lista, ms) => lista.forEach((o, i) => pon(o.n, { transform: `translate(${((ms / 30 + i * 22) % 60) - 30} ${o.y + Math.sin(ms / 700 + i * 1.3) * 2})` }));

  /** Salida: amanece en el fin del mundo; el sol sale del mar, el faro vigila el cabo y las gaviotas vuelan. */
  function fisterraSalida(svg) {
    cielo(svg, "v-esc-cielo-fisterra", AMANECER);
    const sol = el("circle", { cx: 300, cy: 238, r: 28, fill: col("sol") }, svg);
    caja(0, 232, 400, 114, "mar1", svg); caja(0, 232, 400, 3, "alba4", svg);
    const camino = [[270, 24], [292, 36], [314, 28], [286, 56]].map(([x, w], i) => caja(x - w / 2, 244 + i * 10, w, 2.6, "sol", svg, { rx: 1.3, opacity: 0.6 }));
    const lista = olas(svg, 262, 5);
    cabo(svg, "pluma");
    calle(svg);
    const aves = [0, 1, 2].map(() => pajaro(svg, "pluma2", 1.3));
    return (ms) => {
      pon(sol, { cy: 238 - 106 * suave(tramo(ms, 0, 3600)) });
      camino.forEach((c, i) => pon(c, { transform: `translate(${Math.sin(ms / 500 + i * 1.6) * 8} 0)`, opacity: 0.6 * tramo(ms, 600, 1500) }));
      muevenOlas(lista, ms);
      aves.forEach((a, i) => {
        const u = ms / 1200 + i * 2.1;
        pon(a.g, { transform: `translate(${190 + Math.cos(u) * (70 + i * 14)} ${130 + i * 18 + Math.sin(u * 1.3) * 16})` });
        a.bate(ms / 75 + i * 2);
      });
    };
  }

  /** Llegada: el kilómetro cero. El sol se hunde en el mar, el faro enciende su haz y una concha dorada brilla sobre el mojón. */
  function fisterraLlegada(svg) {
    cielo(svg, "v-esc-cielo-fisterra-tarde", ATARDECER);
    const sol = el("circle", { cx: 290, cy: 188, r: 30, fill: col("sol") }, svg);
    caja(0, 232, 400, 114, "mar3", svg);
    caja(0, 232, 400, 3, "tarde3", svg);
    const reflejos = [[290, 52], [292, 40], [288, 30], [290, 22]].map(([x, w], i) => caja(x - w / 2, 244 + i * 11, w, 3, "oro", svg, { rx: 1.5, opacity: 0.6 }));
    const lista = olas(svg, 262, 5, "tarde4");
    const luz = cabo(svg, "pluma2");
    const haz = forma("M69 116L420 60V172Z", "oro", svg, { opacity: 0 });
    // el mojón del kilómetro cero con su concha
    caja(318, 292, 34, 54, "piedra3", svg); caja(314, 288, 42, 8, "piedra4", svg);
    caja(325, 304, 20, 4, "oscuro2", svg, { opacity: 0.6 }); caja(325, 314, 20, 4, "oscuro2", svg, { opacity: 0.6 });
    const resplandor = el("circle", { cx: 335, cy: 266, r: 34, fill: col("oro"), opacity: 0 }, svg);
    const concha = el("g", { transform: "translate(335 268)" }, svg);
    forma("M0 14Q-22 8 -20 -8Q-12 -18 0 -20Q12 -18 20 -8Q22 8 0 14Z", "oro", concha, { stroke: col("ocre"), "stroke-width": 1.4 });
    [-14, -7, 0, 7, 14].forEach((x) => el("path", { d: `M0 14L${x} -14`, stroke: col("ocre"), "stroke-width": 1, opacity: 0.8 }, concha));
    calle(svg);
    const pinta = (ms) => {
      const baja = suave(tramo(ms, 0, 5200));
      pon(sol, { cy: 188 + 62 * baja });
      pon(sol, { r: 30 - 4 * baja });
      reflejos.forEach((r, i) => pon(r, { transform: `translate(${Math.sin(ms / 500 + i * 1.6) * 6} 0)`, opacity: 0.6 * tramo(ms, 600, 1500) * (1 - 0.5 * baja) }));
      muevenOlas(lista, ms);
      const enciende = tramo(ms, 2200, 1200);
      pon(luz, { opacity: 0.4 + 0.6 * enciende });
      pon(haz, { opacity: 0.2 * enciende * (0.6 + 0.4 * Math.sin(ms / 900)), transform: `rotate(${Math.sin(ms / 1400) * 9} 69 116)` });
      pon(resplandor, { opacity: 0.35 * tramo(ms, 3000, 1500) * (0.8 + 0.2 * Math.sin(ms / 300)) });
      pon(concha, { transform: `translate(335 ${268 - 2 * Math.sin(ms / 600)}) scale(${1 + 0.06 * Math.sin(ms / 300) * tramo(ms, 3000, 800)})` });
    };
    pinta.deja = [310, 360];   // el mojón con su concha se ve
    return pinta;
  }

  ESCENAS.registrar("salida-oviedo", oviedoSalida);
  ESCENAS.registrar("llegada-oviedo", oviedoLlegada);
  ESCENAS.registrar("salida-salas", salasSalida);
  ESCENAS.registrar("llegada-salas", salasLlegada);
  ESCENAS.registrar("salida-pola_allande", polaSalida);
  ESCENAS.registrar("llegada-pola_allande", polaLlegada);
  ESCENAS.registrar("salida-grandas", grandasSalida);
  ESCENAS.registrar("llegada-grandas", grandasLlegada);
  ESCENAS.registrar("salida-lugo", lugoSalida);
  ESCENAS.registrar("llegada-lugo", lugoLlegada);
  ESCENAS.registrar("salida-santiago", santiagoSalida);
  ESCENAS.registrar("llegada-santiago", santiagoLlegada);
  ESCENAS.registrar("salida-fisterra", fisterraSalida);
  ESCENAS.registrar("llegada-fisterra", fisterraLlegada);
})();
