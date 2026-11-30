// Los fondos propios de las escenas de Holanda (ver `registrar` en escenas.js): La Haya y Keukenhof (salida = de mañana; llegada = de
// tarde), acomodados a las zonas que el reproductor necesita libres. Aquí no van corredores, letrero, cuenta, sello ni confeti. Todo sale
// de pinta(ms): sin relojes propios. Colores solo con las variables `--viaje-esc-*` de tokens.css. Se pide con Tu viaje, después de
// escenas.js; si no llega, salen las escenas genéricas.
(() => {
  const { el, pon, entre, tramo, suave } = ESCENAS.util;
  const col = (f) => "var(--" + "viaje-esc-" + f + ")";

  /** El cielo en degradado, de arriba abajo. */
  function cielo(svg, id, colores) {
    const g = el("linearGradient", { id, x1: 0, y1: 0, x2: 0, y2: 1 }, el("defs", {}, svg));
    colores.forEach((c, i) => el("stop", { offset: i / (colores.length - 1), "stop-color": col(c) }, g));
    el("rect", { width: 400, height: 390, fill: `url(#${id})` }, svg);
  }

  const caja = (x, y, w, h, color, p, extra = {}) => el("rect", { x, y, width: w, height: h, fill: col(color), ...extra }, p);

  /** La calle donde pisan los corredores. */
  function calle(svg) {
    caja(0, 346, 400, 44, "calle", svg); caja(0, 346, 400, 5, "piedra4", svg);
    for (let x = 8; x < 400; x += 40) caja(x, 376, 22, 4, "crema", svg, { rx: 2 });
  }

  /** Un molino quieto, con la base en [x, base] y de tamaño `k`. */
  function molino(p, x, base, k, cuerpo, aspas) {
    const g = el("g", { transform: `translate(${x} ${base}) scale(${k})` }, p);
    el("path", { d: "M-22 0L-13 -62H13L22 0Z", fill: col(cuerpo) }, g);
    el("path", { d: "M-16 -60Q0 -84 16 -60Z", fill: col(aspas) }, g);
    el("path", { d: "M-6 0V-13A6 6 0 0 1 6 -13V0Z", fill: col(aspas) }, g);
    [45, 135, 225, 315].forEach((a) => {
      const aspa = el("g", { transform: `translate(0 -64) rotate(${a})` }, g);
      el("path", { d: "M0 0H54", stroke: col(aspas), "stroke-width": 3, "stroke-linecap": "round" }, aspa);
      el("path", { d: "M16 2H52V13H16ZM28 2V13M40 2V13", fill: "none", stroke: col(aspas), "stroke-width": 1.6 }, aspa);
    });
    el("circle", { cy: -64, r: 4, fill: col(aspas) }, g);
  }

  /** Un tulipán grande con la base del tallo en [x, base]; devuelve su pinta(ms), que lo mece. */
  function tulipan(p, x, base, alto, color, i) {
    const g = el("g", { class: "v-esc-tulipan" }, p);
    el("path", { d: `M0 0V${-alto}`, stroke: col("selva2"), "stroke-width": 3.5, "stroke-linecap": "round" }, g);
    el("path", { d: "M0 -3Q-18 -12 -15 -30Q-3 -20 0 -3Z", fill: col("hoja") }, g);
    el("path", { d: `M-10 ${-alto - 17}Q-13 ${-alto + 3} 0 ${-alto + 3}Q13 ${-alto + 3} 10 ${-alto - 17}L5 ${-alto - 10}L0 ${-alto - 20}L-5 ${-alto - 10}Z`, fill: col(color) }, g);
    return (ms) => pon(g, { transform: `translate(${x} ${base}) rotate(${Math.sin(ms / 480 + i * 1.4) * 5})` });
  }

  /** Salida: amanece en La Haya; el Binnenhof junto a su estanque, y la fuente despierta. */
  function binnenhof(svg) {
    cielo(svg, "v-esc-cielo-la_haya", ["alba1", "alba2", "alba3", "alba4"]);
    const sol = el("circle", { cx: 340, cy: 222, r: 26, fill: col("sol") }, svg);
    const ventanas = (x0, x1, y, paso) => { for (let x = x0; x <= x1; x += paso) { caja(x, y, 8, 13, "crema", svg); caja(x + 2, y + 2, 4, 11, "vino", svg); } };
    // las alas, con sus techos
    el("path", { d: "M-8 192L6 170H88L102 192Z", fill: col("oscuro2") }, svg);
    caja(-8, 190, 112, 56, "ocre", svg); ventanas(2, 90, 200, 18); ventanas(2, 90, 224, 18);
    el("path", { d: "M194 198L206 178H396L408 198Z", fill: col("oscuro2") }, svg);
    caja(194, 196, 214, 50, "ocre", svg); ventanas(206, 386, 206, 18); ventanas(206, 386, 228, 18);
    [226, 286, 346].forEach((x) => { el("path", { d: `M${x} 197V176L${x + 13} 160L${x + 26} 176V197Z`, fill: col("piedra5"), stroke: col("crema"), "stroke-width": 2.4, "stroke-linejoin": "round" }, svg); caja(x + 9, 176, 8, 13, "vino", svg); });
    // la torrecita
    caja(36, 158, 26, 40, "piedra", svg); caja(33, 156, 32, 5, "crema", svg); caja(45, 170, 8, 14, "vino", svg);
    el("path", { d: "M34 157Q34 140 49 134Q64 140 64 157Z", fill: col("selva") }, svg);
    el("path", { d: "M49 135V122", stroke: col("oro"), "stroke-width": 2.6, "stroke-linecap": "round" }, svg);
    // la Sala de los Caballeros: dos torres delgadas y el frente en punta
    [106, 178].forEach((x) => {
      caja(x, 150, 16, 96, "piedra5", svg); caja(x - 2, 148, 20, 5, "crema", svg);
      el("path", { d: `M${x - 1} 149L${x + 8} 110L${x + 17} 149Z`, fill: col("oscuro2") }, svg);
      [162, 188, 214].forEach((y) => caja(x + 5, y, 6, 14, "vino", svg, { rx: 3 }));
    });
    el("path", { d: "M120 246V168L150 128L180 168V246Z", fill: col("caliza"), stroke: col("crema"), "stroke-width": 3, "stroke-linejoin": "round" }, svg);
    el("path", { d: "M150 129V116", stroke: col("oro"), "stroke-width": 2.6, "stroke-linecap": "round" }, svg);
    el("circle", { cx: 150, cy: 172, r: 14, fill: col("vino"), stroke: col("crema"), "stroke-width": 3 }, svg);
    el("path", { d: "M136 172H164M150 158V186M140 162L160 182M140 182L160 162", stroke: col("crema"), "stroke-width": 1.4 }, svg);
    [128, 145, 162].forEach((x) => el("path", { d: `M${x} 226V204A5 8 0 0 1 ${x + 10} 204V226Z`, fill: col("vino") }, svg));
    // el estanque
    caja(0, 244, 400, 80, "mar1", svg); caja(0, 244, 400, 5, "piedra2", svg);
    const reflejos = [[42, 258, 70], [150, 256, 62], [296, 262, 90], [60, 280, 44], [236, 290, 52], [330, 306, 40], [40, 310, 36], [150, 316, 70]]
      .map(([x, y, w], i) => caja(x - w / 2, y, w, 3, i % 2 ? "alba4" : "ocre", svg, { rx: 1.5, opacity: 0.55 }));
    // la fuente: el chorro de en medio y gotas que caen a los lados
    el("ellipse", { cx: 150, cy: 298, rx: 30, ry: 5, fill: col("blanco"), opacity: 0.55 }, svg);
    const chorro = el("path", { class: "v-esc-chorro", fill: col("blanco"), opacity: 0.85 }, svg);
    const gotas = Array.from({ length: 24 }, (_, i) => ({ n: el("circle", { class: "v-esc-gota", r: 2.6 - (i % 3) * 0.4, fill: col(i % 4 ? "blanco" : "caribe1") }, svg),
      lado: i % 2 ? 1 : -1, abre: 18 + (i % 4) * 9, t0: i / 24 }));
    // árboles, orilla y calle
    [[16, 258], [262, 262]].forEach(([x, y]) => { caja(x - 3, y + 24, 6, 44, "madera", svg); [[0, y + 8, 18], [-13, y + 24, 13], [13, y + 24, 13]].forEach(([dx, cy, r]) => el("circle", { cx: x + dx, cy, r, fill: col("hoja") }, svg)); });
    caja(0, 322, 400, 24, "plaza", svg); caja(0, 322, 400, 5, "piedra2", svg);
    calle(svg);
    return (ms) => {
      pon(sol, { cy: 222 - 92 * suave(tramo(ms, 0, 3200)) });
      reflejos.forEach((r, i) => pon(r, { transform: `translate(${Math.sin(ms / 540 + i * 1.5) * 6} 0)` }));
      const sube = 0.15 + 0.85 * suave(tramo(ms, 500, 2200)), alto = sube * (94 + Math.sin(ms / 170) * 4);
      pon(chorro, { d: `M144 298Q148 ${298 - alto * 0.6} 150 ${298 - alto}Q152 ${298 - alto * 0.6} 156 298Z` });
      gotas.forEach((g) => {
        const t = (ms / 1100 + g.t0) % 1;
        pon(g.n, { cx: 150 + g.lado * g.abre * t * sube, cy: 298 - alto * (1 + 0.9 * t - 1.9 * t * t) });
      });
    };
  }

  /** Llegada: atardece en la playa de Scheveningen; el muelle se mete al mar y su rueda de la fortuna gira y se enciende. */
  function rueda(svg) {
    cielo(svg, "v-esc-cielo-la_haya-tarde", ["tarde1", "tarde2", "tarde3", "tarde4"]);
    [[24, 112], [92, 126], [262, 106], [330, 122], [380, 108]].forEach(([cx, cy]) => el("circle", { cx, cy, r: 1.6, fill: col("blanco"), opacity: 0.8 }, svg));
    const sol = el("circle", { cx: 52, cy: 212, r: 27, fill: col("sol") }, svg);
    caja(0, 236, 400, 100, "mar3", svg);
    const brillos = [[244, 62], [255, 40], [268, 50], [284, 28], [300, 42]].map(([y, w]) => caja(52 - w / 2, y, w, 2.8, "oro", svg, { rx: 1.4 }));
    // el pabellón del muelle
    el("path", { d: "M268 240V214Q322 178 376 214V240Z", fill: col("vino") }, svg);
    for (let x = 280; x < 366; x += 17) el("path", { d: `M${x} 236V224A5 5 0 0 1 ${x + 10} 224V236Z`, fill: col("oro") }, svg);
    // la rueda
    const cx = 160, cy = 168, R = 58;
    el("path", { d: `M128 242L${cx} ${cy}L192 242`, fill: "none", stroke: col("pluma2"), "stroke-width": 5, "stroke-linejoin": "round" }, svg);
    const giro = el("g", { class: "v-esc-rueda" }, svg);
    [R, R - 13].forEach((r) => el("circle", { r, fill: "none", stroke: col("crema"), "stroke-width": r === R ? 3 : 1.4 }, giro));
    const focos = Array.from({ length: 16 }, (_, i) => {
      const a = (i * Math.PI) / 8, c = Math.cos(a) * R, s = Math.sin(a) * R;
      el("path", { d: `M0 0L${c} ${s}`, stroke: col("crema"), "stroke-width": 1.2 }, giro);
      return el("circle", { class: "v-esc-foco", cx: c, cy: s, r: 3.4, fill: col(["oro", "rosa2", "caribe2", "coral"][i % 4]) }, giro);
    });
    const cabinas = Array.from({ length: 8 }, (_, i) => {
      const g = el("g", { class: "v-esc-cabina" }, svg);
      el("path", { d: "M0 0V4", stroke: col("crema"), "stroke-width": 1.6 }, g);
      el("path", { d: "M-8 6Q0 0 8 6V13Q8 15 6 15H-6Q-8 15 -8 13Z", fill: col(["rojo", "amarillo", "turquesa", "rosa2"][i % 4]) }, g);
      caja(-5, 7, 10, 4, "sol", g);
      return g;
    });
    el("circle", { cx, cy, r: 8, fill: col("rojo"), stroke: col("crema"), "stroke-width": 2.4 }, svg);
    // el muelle: tablas, barandal y pilotes
    for (let x = 84; x < 400; x += 34) { caja(x, 246, 6, 50, "oscuro2", svg); caja(x, 298, 6, 14, "oscuro2", svg, { opacity: 0.35 }); }
    el("path", { d: "M74 232H400", stroke: col("pluma2"), "stroke-width": 1.4 }, svg);
    for (let x = 76; x < 400; x += 16) el("path", { d: `M${x} 232V240`, stroke: col("pluma2"), "stroke-width": 1.2 }, svg);
    caja(70, 240, 330, 9, "madera", svg);
    // la playa
    const espuma = el("path", { class: "v-esc-ola", d: "M-20 314Q40 306 100 312T220 314T340 310T440 312", fill: "none", stroke: col("blanco"), "stroke-width": 4, "stroke-linecap": "round" }, svg);
    const orilla = "M0 318Q100 306 200 320T400 312V390H0Z";
    el("path", { d: orilla, fill: col("arena") }, svg); el("path", { d: orilla, fill: col("sombra"), opacity: 0.24 }, svg);
    calle(svg);
    return (ms) => {
      pon(sol, { cy: 212 + 32 * tramo(ms, 0, 6000) });
      brillos.forEach((b, i) => pon(b, { opacity: 0.45 + 0.4 * Math.sin(ms / 270 + i * 1.8), transform: `translate(${Math.sin(ms / 520 + i * 1.3) * 7} 0)` }));
      pon(espuma, { transform: `translate(${Math.sin(ms / 750) * 11} ${Math.sin(ms / 480) * 3})` });
      const a = ms / 1700;
      pon(giro, { transform: `translate(${cx} ${cy}) rotate(${a * (180 / Math.PI)})` });
      focos.forEach((f, i) => pon(f, { opacity: 0.25 + 0.75 * tramo(ms, 900 + i * 200, 300) * (0.8 + 0.2 * Math.sin(ms / 200 + i * 2)) }));
      // las cabinas cuelgan derechas
      cabinas.forEach((g, i) => { const b = a + (i * Math.PI) / 4; pon(g, { transform: `translate(${cx + Math.cos(b) * R} ${cy + Math.sin(b) * R})` }); });
    };
  }

  /** Salida: de mañana en Keukenhof; las franjas de tulipanes llegan hasta el horizonte y las mariposas levantan el vuelo. */
  function franjas(svg) {
    cielo(svg, "v-esc-cielo-keukenhof", ["manana1", "manana2", "manana3"]);
    const sol = el("circle", { cx: 228, cy: 214, r: 25, fill: col("sol") }, svg);
    molino(svg, 62, 214, 0.85, "piedra5", "oscuro");
    [[-6, 18], [20, 13], [112, 12], [132, 19], [160, 14], [262, 15], [286, 21], [316, 14], [344, 18], [376, 22], [402, 16]]
      .forEach(([cx, r]) => el("circle", { cx, cy: 210, r, fill: col("selva2") }, svg));
    // el campo en perspectiva: surcos verdes entre franjas de color
    caja(0, 212, 400, 134, "hoja", svg);
    const arriba = (i) => 160 + i * 34, abajo = (i) => 160 + i * 118;
    ["morado", "rosa2", "rojo", "amarillo", "naranja", "rosa", "coral", "morado"].forEach((color, j) => {
      const i = j - 4;
      el("path", { d: `M${arriba(i + 0.08)} 212H${arriba(i + 0.82)}L${abajo(i + 0.82)} 346H${abajo(i + 0.08)}Z`, fill: col(color) }, svg);
      [0.2, 0.42, 0.66, 0.9].forEach((u, n) => {
        const x = arriba(i + 0.45) + (abajo(i + 0.45) - arriba(i + 0.45)) * u;
        [-1, 1].forEach((lado) => el("circle", { cx: x + lado * (4 + 18 * u), cy: 212 + 134 * u + (n % 2) * 3, r: 1.5 + 4 * u, fill: col("crema"), opacity: 0.35 }, svg));
      });
    });
    const mecen = [[16, 346, 34, "rojo"], [42, 348, 22, "amarillo"], [240, 347, 28, "rosa2"], [262, 349, 42, "morado"], [388, 348, 30, "naranja"], [364, 350, 18, "rojo"]]
      .map(([x, base, alto, color], i) => tulipan(svg, x, base, alto, color, i));
    calle(svg);
    const mariposas = [[30, 296, 44, 168, "amarillo"], [72, 262, 100, 128, "rosa2"], [118, 306, 150, 182, "naranja"], [190, 270, 178, 126, "morado"], [236, 300, 236, 160, "rojo"], [150, 240, 66, 224, "blanco"], [210, 234, 196, 222, "amarillo"]]
      .map(([x0, y0, x1, y1, color], i) => {
        const g = el("g", { class: "v-esc-mariposa" }, svg);
        const alas = el("g", {}, g);
        [1, -1].forEach((lado) => {
          el("path", { d: "M0 -1Q9 -16 15 -9Q17 -2 0 1Z", fill: col(color), stroke: col("oscuro2"), "stroke-width": 1, transform: `scale(${lado} 1)` }, alas);
          el("path", { d: "M0 0Q14 1 10 8Q4 11 0 2Z", fill: col(color), stroke: col("oscuro2"), "stroke-width": 1, transform: `scale(${lado} 1)` }, alas);
        });
        el("path", { d: "M0 -5V7M0 -5L-3 -10M0 -5L3 -10", stroke: col("oscuro2"), "stroke-width": 1.8, fill: "none", "stroke-linecap": "round" }, g);
        return { g, alas, x0, y0, x1, y1, i };
      });
    return (ms) => {
      pon(sol, { cy: 214 - 84 * suave(tramo(ms, 0, 3200)) });
      mecen.forEach((m) => m(ms));
      mariposas.forEach((m) => {
        const t = tramo(ms, 900 + m.i * 220, 2800), s = suave(t);
        pon(m.g, { transform: `translate(${m.x0 + (m.x1 - m.x0) * s + Math.sin(ms / 430 + m.i * 2) * 12 * s} ${m.y0 + (m.y1 - m.y0) * s + Math.sin(ms / 260 + m.i) * 7 * s})` });
        pon(m.alas, { transform: `scale(${t > 0 ? 0.25 + 0.75 * Math.abs(Math.cos(ms / 90 + m.i * 1.3)) : 0.4} 1)` });
      });
    };
  }

  /** Llegada: atardece en Keukenhof; el sol baja detrás de los tulipanes y los pétalos vuelan con el viento. */
  function petalos(svg) {
    cielo(svg, "v-esc-cielo-keukenhof-tarde", ["noche2", "tarde2", "tarde3", "tarde4"]);
    const sol = el("circle", { cx: 186, cy: 196, r: 42, fill: col("sol") }, svg);
    molino(svg, 78, 242, 1.25, "oscuro2", "oscuro2");
    // las franjas, ahora de lado a lado y cada vez más anchas
    caja(0, 236, 400, 110, "selva", svg);
    [[240, 7, "morado"], [251, 9, "rosa2"], [265, 11, "naranja"], [281, 13, "rojo"], [299, 16, "amarillo"], [321, 19, "rosa"]].forEach(([y, alto, color], i) => {
      const o = i % 2 ? 4 : -4;
      el("path", { d: `M0 ${y}Q100 ${y + o} 200 ${y}T400 ${y}V${y + alto}Q300 ${y + alto - o} 200 ${y + alto}T0 ${y + alto}Z`, fill: col(color) }, svg);
    });
    caja(0, 236, 400, 110, "tarde1", svg, { opacity: 0.24 });
    const mecen = [[14, 346, 52, "rojo2"], [36, 350, 32, "morado"], [60, 348, 18, "rosa2"], [250, 349, 24, "naranja"], [274, 347, 46, "rojo"], [356, 350, 28, "amarillo"], [382, 346, 56, "rosa2"]]
      .map(([x, base, alto, color], i) => tulipan(svg, x, base, alto, color, i));
    calle(svg);
    const vuelan = Array.from({ length: 30 }, (_, i) => ({ n: el("path", { class: "v-esc-petalo", d: "M0 -7Q7 -3 4 4Q0 9 -4 4Q-7 -3 0 -7Z", fill: col(["rosa2", "rojo", "amarillo", "rosa", "crema", "coral"][i % 6]), opacity: 0 }, svg),
      x: (i * 137) % 400, y: (i * 71) % 200, vx: 0.022 + (i % 5) * 0.006, vy: 0.018 + (i % 4) * 0.007, i }));
    return (ms) => {
      pon(sol, { cy: 196 + 40 * tramo(ms, 0, 6000) });
      mecen.forEach((m) => m(ms));
      vuelan.forEach((p) => {
        // cruzan el cielo de izquierda a derecha, girando, y vuelven a entrar
        const x = (p.x + ms * p.vx) % 400, y = 108 + ((p.y + ms * p.vy) % 200), borde = entre(Math.min(x, 400 - x) / 24) * entre(Math.min(y - 108, 308 - y) / 18);
        pon(p.n, { opacity: tramo(ms, 500 + p.i * 90, 400) * borde, transform: `translate(${x + Math.sin(ms / 380 + p.i) * 6} ${y}) rotate(${ms / 9 + p.i * 49}) scale(${0.45 + 0.55 * Math.abs(Math.cos(ms / 240 + p.i))} 1)` });
      });
    };
  }

  ESCENAS.registrar("salida-la_haya", binnenhof);
  ESCENAS.registrar("llegada-la_haya", rueda);
  ESCENAS.registrar("salida-keukenhof", franjas);
  ESCENAS.registrar("llegada-keukenhof", petalos);
})();
