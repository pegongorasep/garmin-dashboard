// Los fondos propios de las escenas de Holanda (ver `registrar` en escenas.js): La Haya, Keukenhof, Kinderdijk, Ámsterdam, Giethoorn,
// Maastricht y Groninga (salida = de mañana; llegada = de tarde o de noche), acomodados a las zonas que el reproductor necesita libres. Aquí no van
// corredores, letrero, cuenta, sello ni confeti. Todo sale de pinta(ms): sin relojes propios. Colores solo con las variables
// `--viaje-esc-*` de tokens.css. Se pide con Tu viaje, después de escenas.js; si no llega, salen las escenas genéricas.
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

  /** Un molino con la base en [x, base] y de tamaño `k`; devuelve su giro(grados), que mueve las aspas (sin llamarlo quedan quietas).
   *  `adorno(g)` dibuja sobre el cuerpo, debajo de las aspas. */
  function molino(p, x, base, k, cuerpo, aspas, adorno) {
    const g = el("g", { transform: `translate(${x} ${base}) scale(${k})` }, p);
    el("path", { d: "M-22 0L-13 -62H13L22 0Z", fill: col(cuerpo) }, g);
    el("path", { d: "M-16 -60Q0 -84 16 -60Z", fill: col(aspas) }, g);
    el("path", { d: "M-6 0V-13A6 6 0 0 1 6 -13V0Z", fill: col(aspas) }, g);
    if (adorno) adorno(g);
    const giro = el("g", { class: "v-esc-aspas", transform: "translate(0 -64)" }, g);
    [45, 135, 225, 315].forEach((a) => {
      const aspa = el("g", { transform: `rotate(${a})` }, giro);
      el("path", { d: "M0 0H54", stroke: col(aspas), "stroke-width": 3, "stroke-linecap": "round" }, aspa);
      el("path", { d: "M16 2H52V13H16ZM28 2V13M40 2V13", fill: "none", stroke: col(aspas), "stroke-width": 1.6 }, aspa);
    });
    el("circle", { cy: -64, r: 4, fill: col(aspas) }, g);
    return (grados) => pon(giro, { transform: `translate(0 -64) rotate(${grados})` });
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

  /** Salida: de mañana en Kinderdijk; los molinos junto al canal despiertan, sus aspas toman vuelo y la neblina se va abriendo. */
  function neblina(svg) {
    cielo(svg, "v-esc-cielo-kinderdijk", ["manana1", "manana2", "manana3", "alba4"]);
    const sol = el("circle", { cx: 160, cy: 232, r: 26, fill: col("sol") }, svg);
    [[-4, 16], [24, 11], [132, 12], [154, 17], [178, 11], [278, 13], [378, 15], [402, 20]].forEach(([cx, r]) => el("circle", { cx, cy: 244, r, fill: col("selva2"), opacity: 0.7 }, svg));
    const donde = [[80, 1.2], [232, 0.86], [330, 0.56]];
    caja(0, 246, 400, 76, "mar1", svg);
    const espejo = el("g", { transform: "translate(0 500) scale(1 -1)", opacity: 0.26 }, svg);
    const reflejados = donde.map(([x, k]) => molino(espejo, x, 250, k, "piedra5", "oscuro"));
    caja(0, 244, 400, 6, "hoja", svg);
    const molinos = donde.map(([x, k]) => molino(svg, x, 247, k, "piedra5", "oscuro"));
    const ondas = [[150, 262, 60], [300, 276, 76], [56, 292, 52], [196, 304, 44], [352, 300, 40]]
      .map(([x, y, w], i) => caja(x - w / 2, y, w, 2.6, i % 2 ? "blanco" : "manana2", svg, { rx: 1.3, opacity: 0.6 }));
    const bancos = [[56, 242, 108, 10], [262, 256, 130, 12], [178, 224, 92, 7], [372, 232, 84, 9], [96, 280, 116, 8], [300, 298, 100, 7]]
      .map(([x, y, rx, ry], i) => ({ n: el("ellipse", { class: "v-esc-neblina", cx: x, cy: y, rx, ry, fill: col("blanco") }, svg), i }));
    el("path", { d: "M0 318Q100 308 200 320T400 316V346H0Z", fill: col("hoja") }, svg);
    const juncos = [[12, 34], [24, 46], [36, 28], [252, 30], [264, 42], [372, 38], [386, 26]].map(([x, alto], i) => {
      const g = el("g", {}, svg);
      el("path", { d: `M0 0V${-alto}`, stroke: col("selva2"), "stroke-width": 2.6, "stroke-linecap": "round" }, g);
      caja(-3, -alto - 4, 6, 14, "madera", g, { rx: 3 });
      return (ms) => pon(g, { transform: `translate(${x} 332) rotate(${Math.sin(ms / 520 + i * 1.2) * 6})` });
    });
    calle(svg);
    return (ms) => {
      pon(sol, { cy: 232 - 94 * suave(tramo(ms, 0, 3600)) });
      // arrancan despacio y en 2 s ya van parejas
      const vuelta = ms < 2000 ? (ms * ms) / 80000 : 50 + (ms - 2000) / 20;
      molinos.forEach((m, i) => { m(vuelta + i * 31); reflejados[i](vuelta + i * 31); });
      ondas.forEach((o, i) => pon(o, { transform: `translate(${Math.sin(ms / 600 + i * 1.7) * 8} 0)` }));
      bancos.forEach((b) => pon(b.n, { opacity: 0.72 - 0.4 * tramo(ms, 600, 4800), transform: `translate(${(b.i % 2 ? -1 : 1) * (ms / 190 + Math.sin(ms / 900 + b.i) * 6)} 0)` }));
      juncos.forEach((j) => j(ms));
    };
  }

  /** Llegada: atardece en Kinderdijk; los molinos se recortan contra el cielo y en el agua, prenden sus ventanas y pasan los gansos. */
  function reflejo(svg) {
    cielo(svg, "v-esc-cielo-kinderdijk-tarde", ["tarde1", "tarde2", "tarde3", "tarde4"]);
    const sol = el("circle", { cx: 160, cy: 198, r: 40, fill: col("sol") }, svg);
    const donde = [[74, 1.15], [236, 0.9], [320, 0.62], [378, 0.46]];
    caja(0, 250, 400, 96, "mar3", svg);
    const espejo = el("g", { transform: "translate(0 500) scale(1 -1)", opacity: 0.5 }, svg);
    // dos ventanas por molino, y las mismas en el agua
    const ventanas = [], enAgua = [];
    const prende = (lista, extra) => (g) => [30, 48].forEach((alto) => lista.push(caja(-3.5, -alto, 7, 9, "oro", g, { rx: 1.5, opacity: 0, ...extra })));
    const reflejados = donde.map(([x, k]) => molino(espejo, x, 250, k, "oscuro2", "oscuro2", prende(enAgua, {})));
    const brillos = [[257, 78], [268, 54], [281, 66], [296, 38], [309, 50]].map(([y, w]) => caja(160 - w / 2, y, w, 2.8, "oro", svg, { rx: 1.4 }));
    caja(0, 247, 400, 5, "selva", svg);
    const molinos = donde.map(([x, k]) => molino(svg, x, 250, k, "oscuro2", "oscuro2", prende(ventanas, { class: "v-esc-ventana" })));
    const gansos = [[196, 116], [176, 108], [172, 128], [154, 102], [148, 138], [132, 110], [126, 146]]
      .map(([x, y], i) => ({ n: el("path", { class: "v-esc-ganso", fill: "none", stroke: col("oscuro2"), "stroke-width": 2.4, "stroke-linecap": "round", "stroke-linejoin": "round" }, svg), x, y, i }));
    el("path", { d: "M0 320Q100 310 200 322T400 318V346H0Z", fill: col("selva") }, svg);
    calle(svg);
    return (ms) => {
      pon(sol, { cy: 198 + 40 * tramo(ms, 0, 6000) });
      molinos.forEach((m, i) => { m(ms / 38 + i * 27); reflejados[i](ms / 38 + i * 27); });
      brillos.forEach((b, i) => pon(b, { opacity: 0.45 + 0.4 * Math.sin(ms / 290 + i * 1.8), transform: `translate(${Math.sin(ms / 560 + i * 1.3) * 7} 0)` }));
      ventanas.forEach((v, i) => { const luz = tramo(ms, 1100 + i * 420, 400); pon(v, { opacity: luz }); pon(enAgua[i], { opacity: luz }); });
      gansos.forEach((g) => {
        const s = suave(tramo(ms, 300 + g.i * 120, 4600)), ala = Math.sin(ms / 140 + g.i * 1.1) * 6;
        pon(g.n, { d: `M-8 ${-ala}Q-3 -3 0 0Q3 -3 8 ${-ala}`, transform: `translate(${g.x - 230 * (1 - s)} ${g.y + 24 * (1 - s) + Math.sin(ms / 400 + g.i) * 2})` });
      });
    };
  }

  /** Las casas angostas de Ámsterdam sobre la línea `base`; `alto` las achica y `muros` las pinta. Devuelve sus ventanas. */
  function casas(p, base, alto, muros, ventana) {
    const ventanas = [];
    [[-8, 50, 88], [42, 46, 106], [88, 52, 80], [140, 44, 110], [184, 50, 90], [234, 46, 102], [280, 52, 82], [332, 44, 108], [376, 42, 88]].forEach(([x, w, h], i) => {
      const y = base - h * alto, m = x + w / 2;
      const remate = [
        `M${x} ${y}L${m} ${y - 22}L${x + w} ${y}Z`,
        `M${x} ${y}V${y - 7}H${x + 8}V${y - 14}H${x + 15}V${y - 21}H${x + w - 15}V${y - 14}H${x + w - 8}V${y - 7}H${x + w}V${y}Z`,
        `M${x} ${y}C${x + w * 0.34} ${y} ${x + w * 0.12} ${y - 22} ${m} ${y - 22}C${x + w * 0.88} ${y - 22} ${x + w * 0.66} ${y} ${x + w} ${y}Z`,
      ][i % 3];
      const color = muros[i % muros.length];
      el("path", { d: remate, fill: col(color), stroke: col("crema"), "stroke-width": 2, "stroke-linejoin": "round" }, p);
      caja(x, y, w, base - y, color, p);
      caja(x, y, 1.5, base - y, "sombra", p, { opacity: 0.35 });
      caja(m - 2, y - 14, 4, 8, "oscuro2", p);
      for (let v = y + 7; v < base - 14; v += 21) [m - 15, m + 4].forEach((vx) => ventanas.push(caja(vx, v, 11, 14, ventana, p, { class: "v-esc-ventana", rx: 1 })));
    });
    return ventanas;
  }

  /** Salida: de mañana en Ámsterdam; sale el sol tras las casas angostas y las bicis cruzan el puente. */
  function bicis(svg) {
    cielo(svg, "v-esc-cielo-amsterdam", ["manana1", "manana2", "manana3"]);
    const sol = el("circle", { cx: 206, cy: 202, r: 24, fill: col("sol") }, svg);
    casas(svg, 248, 1, ["vino", "ocre", "rojo2", "caliza", "oscuro", "piedra5", "turquesa"], "manana2").forEach((v) => pon(v, { stroke: col("crema"), "stroke-width": 1.6 }));
    caja(0, 248, 400, 74, "mar2", svg);
    // el barandal va detrás de las bicis
    el("path", { d: "M0 247H400", stroke: col("oscuro2"), "stroke-width": 2.4 }, svg);
    for (let x = 6; x < 400; x += 14) el("path", { d: `M${x} 247V262`, stroke: col("oscuro2"), "stroke-width": 1.4 }, svg);
    // el puente de tres arcos
    el("path", { d: "M0 262H400V318H376A46 46 0 0 0 284 318H246A46 46 0 0 0 154 318H116A46 46 0 0 0 24 318H0Z", fill: col("rojo2"), stroke: col("crema"), "stroke-width": 3, "stroke-linejoin": "round" }, svg);
    caja(0, 260, 400, 7, "crema", svg);
    const ondas = [[70, 296, 46], [58, 308, 30], [200, 292, 52], [212, 306, 34], [330, 298, 44], [322, 311, 28]]
      .map(([x, y, w], i) => caja(x - w / 2, y, w, 2.6, i % 2 ? "manana2" : "blanco", svg, { rx: 1.3, opacity: 0.6 }));
    caja(0, 318, 400, 28, "plaza", svg); caja(0, 318, 400, 5, "piedra2", svg);
    // las bicis: [de dónde sale, dónde queda, color, cuándo arranca]
    const ruedan = [[-40, 216, "amarillo", 300], [-70, 50, "turquesa", 900], [440, 128, "morado", 600]].map(([x0, x1, color, ini]) => {
      const g = el("g", { class: "v-esc-bici" }, svg), lado = x1 > x0 ? 1 : -1;
      const rayos = [-16, 16].map((cx) => {
        el("circle", { cx, cy: -11, r: 11, fill: "none", stroke: col("oscuro2"), "stroke-width": 2.8 }, g);
        return { cx, n: el("path", { d: "M-10 0H10M0 -10V10", stroke: col("oscuro2"), "stroke-width": 1.1 }, g) };
      });
      const linea = (d, c, ancho) => el("path", { d, fill: "none", stroke: col(c), "stroke-width": ancho, "stroke-linecap": "round", "stroke-linejoin": "round" }, g);
      linea("M-16 -11L-6 -25H10L16 -11M-16 -11H1L-6 -25M1 -11L10 -25L8 -31H13M-10 -26H-2", color, 2.8);
      linea("M-6 -28L1 -14", "oscuro2", 4); linea("M-6 -28L2 -41L10 -31", "oscuro2", 5);
      el("circle", { cx: 5, cy: -47, r: 5.5, fill: col("crema"), stroke: col("oscuro2"), "stroke-width": 2 }, g);
      caja(13, -33, 10, 8, "madera", g, { rx: 2 });
      [[15, -35], [21, -36]].forEach(([cx, cy]) => el("circle", { cx, cy, r: 3, fill: col("rosa2") }, g));
      return (ms) => {
        const x = x0 + (x1 - x0) * suave(tramo(ms, ini, 4200));
        pon(g, { transform: `translate(${x} 262) scale(${lado} 1)` });
        rayos.forEach((r) => pon(r.n, { transform: `translate(${r.cx} -11) rotate(${(Math.abs(x - x0) / 11) * (180 / Math.PI)})` }));
      };
    });
    calle(svg);
    return (ms) => {
      pon(sol, { cy: 202 - 80 * suave(tramo(ms, 0, 3600)) });
      ondas.forEach((o, i) => pon(o, { transform: `translate(${Math.sin(ms / 560 + i * 1.6) * 6} 0)` }));
      ruedan.forEach((r) => r(ms));
    };
  }

  /** Llegada: de noche en Ámsterdam; las casas prenden sus ventanas, el puente enciende sus focos y una barca cruza el canal. */
  function barca(svg) {
    cielo(svg, "v-esc-cielo-amsterdam-tarde", ["noche1", "noche2", "noche3"]);
    [[22, 108], [66, 124], [128, 102], [222, 116], [262, 103], [352, 112], [388, 128]].forEach(([cx, cy]) => el("circle", { cx, cy, r: 1.6, fill: col("blanco"), opacity: 0.8 }, svg));
    const ventanas = casas(svg, 208, 0.76, ["oscuro2", "vino", "oscuro"], "oro");
    caja(0, 208, 400, 138, "mar3", svg);
    // los focos: la orilla del puente y la curva de cada arco, de izquierda a derecha
    const puntos = Array.from({ length: 17 }, (_, i) => [8 + i * 24, 207]);
    [66, 200, 334].forEach((c) => { for (let i = 0; i <= 8; i++) { const a = Math.PI * (1 + i / 8); puntos.push([c + Math.cos(a) * 41, 250 + Math.sin(a) * 38]); } });
    puntos.sort((a, b) => a[0] - b[0]);
    el("path", { d: "M0 206H400V250H370A36 34 0 0 0 298 250H236A36 34 0 0 0 164 250H102A36 34 0 0 0 30 250H0Z", fill: col("vino") }, svg);
    const focos = puntos.map(([x, y], i) => ({
      agua: el("ellipse", { cx: x, cy: 500 - y, rx: 3.4, ry: 1.5, fill: col("oro"), opacity: 0 }, svg),
      n: el("circle", { class: "v-esc-foco", cx: x, cy: y, r: 2.8, fill: col("oro"), opacity: 0.15 }, svg), i }));
    const estela = [0, 1, 2].map(() => caja(-9, -1, 18, 2.4, "blanco", svg, { rx: 1.2, opacity: 0 }));
    const lancha = el("g", { class: "v-esc-barca" }, svg);
    el("path", { d: "M-42 0H44L32 13H-34Z", fill: col("rojo2"), stroke: col("crema"), "stroke-width": 2, "stroke-linejoin": "round" }, lancha);
    el("path", { d: "M-30 0V-10Q-30 -16 -22 -16H16Q26 -16 28 0Z", fill: col("sol"), stroke: col("crema"), "stroke-width": 2.4, "stroke-linejoin": "round" }, lancha);
    el("path", { d: "M-18 -15V0M-5 -15V0M8 -15V0", stroke: col("madera"), "stroke-width": 2 }, lancha);
    el("path", { d: "M37 0V-12", stroke: col("crema"), "stroke-width": 1.6 }, lancha);
    el("circle", { cx: 37, cy: -14, r: 3.2, fill: col("oro") }, lancha);
    caja(0, 320, 400, 26, "oscuro2", svg); caja(0, 320, 400, 4, "piedra6", svg);
    calle(svg);
    return (ms) => {
      ventanas.forEach((v, i) => pon(v, { opacity: 0.12 + 0.88 * tramo(ms, 400 + ((i * 7) % ventanas.length) * 90, 400) * (i % 5 ? 1 : 0.25) }));
      focos.forEach((f) => {
        const luz = tramo(ms, 700 + f.i * 80, 350) * (0.85 + 0.15 * Math.sin(ms / 220 + f.i * 2));
        pon(f.n, { opacity: 0.15 + 0.85 * luz });
        pon(f.agua, { opacity: 0.45 * luz, transform: `translate(${Math.sin(ms / 340 + f.i) * 3} 0)` });
      });
      const t = tramo(ms, 500, 5400), x = -60 + 272 * suave(t), y = 256 + Math.sin(ms / 340) * 1.4;
      pon(lancha, { transform: `translate(${x} ${y})` });
      estela.forEach((e, i) => pon(e, { opacity: t > 0 ? (0.55 - i * 0.15) * (1 - 0.6 * t) : 0, transform: `translate(${x - 54 - i * 24 + Math.sin(ms / 200 + i) * 3} ${y + 13 + i * 3})` }));
    };
  }

  /** Una casa de Giethoorn con la base en [x, base]: muro bajo y un techo de paja grande que baja por los lados. Devuelve sus ventanas. */
  function paja(p, x, base, w, alto, muro, techo, ventana) {
    caja(x, base - 38, w, 38, muro, p);
    const borde = `M${x - 9} ${base - 22}Q${x + w * 0.12} ${base - alto + 6} ${x + w * 0.28} ${base - alto}H${x + w * 0.72}Q${x + w * 0.88} ${base - alto + 6} ${x + w + 9} ${base - 22}` +
      `Q${x + w * 0.74} ${base - 26} ${x + w * 0.66} ${base - 32}Q${x + w / 2} ${base - 50} ${x + w * 0.34} ${base - 32}Q${x + w * 0.26} ${base - 26} ${x - 9} ${base - 22}Z`;
    el("path", { d: borde, fill: col(techo), stroke: col("oscuro2"), "stroke-width": 1.6, "stroke-linejoin": "round" }, p);
    el("path", { d: `M${x + w * 0.28} ${base - alto}H${x + w * 0.72}`, stroke: col("oscuro"), "stroke-width": 7, "stroke-linecap": "round" }, p);
    caja(x + w * 0.68, base - alto - 12, 9, 12, "rojo2", p);
    return [[0.5, 34, 14, 18], [0.1, 18, 11, 12], [0.9, 18, 11, 12]].map(([u, y, vw, vh]) =>
      caja(x + w * u - vw / 2, base - y, vw, vh, ventana, p, { class: "v-esc-ventana", rx: 2, stroke: col("crema"), "stroke-width": 1.6 }));
  }

  /** Un puentecito de madera, arqueado, con barandal: de x0 a x1 sobre la línea `y`. */
  function puentecito(p, x0, x1, y, color, filo) {
    const m = (x0 + x1) / 2;
    el("path", { d: `M${x0} ${y}Q${m} ${y - 52} ${x1} ${y}H${x1 - 11}Q${m} ${y - 33} ${x0 + 11} ${y}Z`, fill: col(color), stroke: col(filo), "stroke-width": 1.8, "stroke-linejoin": "round" }, p);
    el("path", { d: `M${x0} ${y - 14}Q${m} ${y - 66} ${x1} ${y - 14}`, fill: "none", stroke: col(filo), "stroke-width": 2.6, "stroke-linecap": "round" }, p);
    [0, 0.2, 0.4, 0.6, 0.8, 1].forEach((u) => el("path", { d: `M${x0 + (x1 - x0) * u} ${y - 104 * u * (1 - u)}v-14`, stroke: col(filo), "stroke-width": 2, "stroke-linecap": "round" }, p));
  }

  /** Salida: de mañana en Giethoorn; las casas de paja junto a sus puentecitos y la pata sale a nadar con sus patitos. */
  function patos(svg) {
    cielo(svg, "v-esc-cielo-giethoorn", ["manana1", "manana2", "manana3"]);
    const sol = el("circle", { cx: 136, cy: 196, r: 24, fill: col("sol") }, svg);
    [[-6, 26], [24, 18], [126, 17], [250, 24], [274, 32], [402, 26]].forEach(([cx, r]) => el("circle", { cx, cy: 196, r, fill: col("selva2") }, svg));
    [[22, 218, 92, 84, "rojo2"], [150, 218, 72, 68, "caliza"], [292, 218, 90, 80, "rojo2"]].forEach(([x, base, w, alto, muro]) => paja(svg, x, base, w, alto, muro, "piedra6", "vino"));
    caja(0, 216, 400, 106, "mar1", svg); caja(0, 214, 400, 10, "hoja", svg);
    const ondas = [[150, 232, 46], [330, 244, 62], [40, 268, 50], [216, 284, 70], [352, 296, 44], [100, 304, 56]]
      .map(([x, y, w], i) => caja(x - w / 2, y, w, 2.6, i % 2 ? "manana2" : "blanco", svg, { rx: 1.3, opacity: 0.6 }));
    puentecito(svg, 4, 104, 236, "madera", "oscuro2");
    puentecito(svg, 196, 272, 232, "madera", "oscuro2");
    [[18, 292], [38, 300], [300, 266], [322, 276], [376, 306]].forEach(([cx, cy], i) => {
      el("ellipse", { cx, cy, rx: 10, ry: 3.6, fill: col("hoja") }, svg);
      if (i % 2) el("circle", { cx: cx + 3, cy: cy - 3, r: 3, fill: col("rosa2") }, svg);
    });
    // los patos: [de dónde salen, dónde quedan, y, tamaño, pluma, cuándo arrancan]
    const nadan = [[-24, 208, 256, 1.15, "pluma", 300], [-52, 168, 259, 0.7, "amarillo", 550], [-76, 140, 257, 0.7, "amarillo", 750], [-100, 112, 260, 0.7, "amarillo", 950]]
      .map(([x0, x1, y, k, color, ini], i) => {
        const estela = el("path", { d: "M-16 3L-34 -1M-16 6L-36 9", stroke: col("blanco"), "stroke-width": 2, "stroke-linecap": "round", opacity: 0 }, svg);
        const g = el("g", { class: "v-esc-pato" }, svg);
        el("path", { d: "M-15 -6Q-12 7 2 7Q15 6 14 -3Q5 -7 -3 -4Q-9 -3 -15 -6Z", fill: col(color), stroke: col("oscuro2"), "stroke-width": 1.4, "stroke-linejoin": "round" }, g);
        el("path", { d: "M-8 -1Q-1 5 7 0", fill: "none", stroke: col("oscuro"), "stroke-width": 1.4, "stroke-linecap": "round" }, g);
        const cabeza = el("g", {}, g);
        el("circle", { cx: 12, cy: -11, r: 6.5, fill: col(color), stroke: col("oscuro2"), "stroke-width": 1.4 }, cabeza);
        el("path", { d: "M17 -13L26 -10L17 -7Z", fill: col("naranja") }, cabeza);
        el("circle", { cx: 14, cy: -12.5, r: 1.3, fill: col("oscuro2") }, cabeza);
        return (ms) => {
          const t = tramo(ms, ini, 4400), x = x0 + (x1 - x0) * suave(t), meneo = Math.sin(ms / 230 + i * 1.7);
          pon(g, { transform: `translate(${x} ${y + meneo * 1.4}) scale(${k})` });
          pon(cabeza, { transform: `rotate(${meneo * 5} 8 -4)` });
          pon(estela, { transform: `translate(${x} ${y}) scale(${k})`, opacity: t > 0 && t < 1 ? 0.7 * (1 - t) : 0 });
        };
      });
    el("path", { d: "M0 318Q100 306 200 320T400 314V346H0Z", fill: col("hoja") }, svg);
    const mecen = [[12, 346, 24, "amarillo"], [30, 349, 16, "rosa2"], [246, 348, 20, "rojo"], [386, 347, 26, "morado"]].map(([x, base, alto, color], i) => tulipan(svg, x, base, alto, color, i));
    calle(svg);
    return (ms) => {
      pon(sol, { cy: 196 - 70 * suave(tramo(ms, 0, 3600)) });
      ondas.forEach((o, i) => pon(o, { transform: `translate(${Math.sin(ms / 580 + i * 1.6) * 7} 0)` }));
      nadan.forEach((n) => n(ms));
      mecen.forEach((m) => m(ms));
    };
  }

  /** Llegada: atardece en Giethoorn; las casas encienden sus faroles y una barca de remo largo se desliza por el canal. */
  function faroles(svg) {
    cielo(svg, "v-esc-cielo-giethoorn-tarde", ["tarde1", "tarde2", "tarde3", "tarde4"]);
    [[30, 110], [104, 126], [196, 104], [288, 118], [370, 106]].forEach(([cx, cy]) => el("circle", { cx, cy, r: 1.6, fill: col("blanco"), opacity: 0.8 }, svg));
    const sol = el("circle", { cx: 250, cy: 176, r: 32, fill: col("sol") }, svg);
    [[-6, 28], [128, 20], [150, 14], [272, 24], [402, 30]].forEach(([cx, r]) => el("circle", { cx, cy: 196, r, fill: col("selva") }, svg));
    const ventanas = [[24, 214, 94, 82], [160, 214, 68, 62], [288, 214, 92, 86]].flatMap(([x, base, w, alto]) => paja(svg, x, base, w, alto, "vino", "oscuro", "oro"));
    caja(0, 212, 400, 134, "mar3", svg); caja(0, 210, 400, 9, "selva", svg);
    puentecito(svg, 108, 180, 228, "oscuro2", "oscuro2");
    // los faroles, en su poste a la orilla, y su luz en el agua
    const luces = [14, 130, 144, 246, 276, 392].map((x, i) => {
      el("path", { d: `M${x} 218V190`, stroke: col("oscuro2"), "stroke-width": 3, "stroke-linecap": "round" }, svg);
      const brillo = el("circle", { cx: x, cy: 186, r: 14, fill: col("oro"), opacity: 0 }, svg);
      el("path", { d: `M${x - 7} 181L${x} 175L${x + 7} 181Z`, fill: col("oscuro2") }, svg);
      const farol = caja(x - 4.5, 180, 9, 12, "oro", svg, { class: "v-esc-farol", rx: 2, opacity: 0.15 });
      const agua = [0, 1, 2].map((j) => caja(x - 7 + j * 1.5, 226 + j * 11, 14 - j * 3, 2.6, "oro", svg, { rx: 1.3, opacity: 0 }));
      return (ms) => {
        const luz = tramo(ms, 800 + i * 380, 450), late = 0.9 + 0.1 * Math.sin(ms / 230 + i * 2);
        pon(farol, { opacity: 0.15 + 0.85 * luz });
        pon(brillo, { opacity: 0.26 * luz * late });
        agua.forEach((a, j) => pon(a, { opacity: (0.6 - j * 0.14) * luz * late, transform: `translate(${Math.sin(ms / 340 + i + j * 1.4) * 3} 0)` }));
      };
    });
    const estela = [0, 1, 2].map(() => caja(-10, -1, 20, 2.4, "blanco", svg, { rx: 1.2, opacity: 0 }));
    const barquita = el("g", { class: "v-esc-batea" }, svg);
    el("path", { d: "M-46 -4Q-40 10 -26 11H30Q42 9 50 -6Q30 0 0 0Q-28 0 -46 -4Z", fill: col("madera"), stroke: col("crema"), "stroke-width": 2, "stroke-linejoin": "round" }, barquita);
    // quien empuja con la pértiga
    const pertiga = el("path", { d: "M-34 -38L-12 12", stroke: col("pluma2"), "stroke-width": 2.4, "stroke-linecap": "round" }, barquita);
    el("path", { d: "M-24 0L-21 -16L-17 0M-21 -16V-27M-21 -24L-28 -20", fill: "none", stroke: col("oscuro2"), "stroke-width": 4.5, "stroke-linecap": "round", "stroke-linejoin": "round" }, barquita);
    el("circle", { cx: -20, cy: -33, r: 5.5, fill: col("crema"), stroke: col("oscuro2"), "stroke-width": 2 }, barquita);
    el("circle", { cx: 16, cy: -7, r: 5, fill: col("crema"), stroke: col("oscuro2"), "stroke-width": 2 }, barquita);
    el("path", { d: "M8 1Q16 -8 24 1Z", fill: col("rojo") }, barquita);
    el("path", { d: "M42 -3V-15", stroke: col("crema"), "stroke-width": 1.6 }, barquita);
    el("circle", { cx: 42, cy: -17, r: 4, fill: col("oro") }, barquita);
    el("path", { d: "M0 322Q100 312 200 324T400 320V346H0Z", fill: col("selva") }, svg);
    calle(svg);
    return (ms) => {
      pon(sol, { cy: 176 + 36 * tramo(ms, 0, 6000) });
      ventanas.forEach((v, i) => pon(v, { opacity: 0.2 + 0.8 * tramo(ms, 1400 + i * 300, 400) }));
      luces.forEach((l) => l(ms));
      const t = tramo(ms, 400, 5600), x = -64 + 250 * suave(t), y = 255 + Math.sin(ms / 360) * 1.4;
      pon(barquita, { transform: `translate(${x} ${y})` });
      pon(pertiga, { transform: `rotate(${t < 1 ? Math.sin(ms / 330) * 9 : 0} -24 -20)` });
      estela.forEach((e, i) => pon(e, { opacity: t > 0 ? (0.5 - i * 0.13) * (1 - 0.6 * t) : 0, transform: `translate(${x - 58 - i * 25 + Math.sin(ms / 210 + i) * 3} ${y + 11 + i * 3})` }));
    };
  }

  /** La ciudad de Maastricht tras el río, sobre la línea `base`: casas con techo de pizarra, la torre roja de San Juan y las dos de
   *  San Servacio. Devuelve sus ventanas. */
  function ciudad(p, base, muros, torre, techo, ventana) {
    const ventanas = [];
    const luz = (x, y, w, h) => ventanas.push(caja(x, y, w, h, ventana, p, { class: "v-esc-ventana", rx: 1 }));
    // San Servacio
    [[186, 62], [222, 62]].forEach(([x, h]) => {
      caja(x, base - h, 22, h, muros[1], p);
      el("path", { d: `M${x - 1} ${base - h}L${x + 11} ${base - h - 30}L${x + 23} ${base - h}Z`, fill: col(techo) }, p);
      luz(x + 7, base - h + 8, 8, 13);
    });
    caja(206, base - 46, 18, 46, muros[1], p);
    // la torre roja de San Juan
    caja(88, base - 70, 24, 70, torre, p); caja(85, base - 72, 30, 5, "crema", p);
    caja(92, base - 84, 16, 13, torre, p);
    el("path", { d: `M90 ${base - 83}L100 ${base - 98}L110 ${base - 83}Z`, fill: col(torre) }, p);
    [base - 60, base - 42].forEach((y) => luz(96, y, 8, 12));
    [[-6, 44, 34], [38, 50, 26], [118, 36, 38], [150, 40, 28], [244, 46, 40], [290, 40, 28], [330, 44, 36], [374, 34, 28]].forEach(([x, w, h], i) => {
      el("path", { d: `M${x - 2} ${base - h}L${x + 9} ${base - h - 17}H${x + w - 9}L${x + w + 2} ${base - h}Z`, fill: col(techo) }, p);
      caja(x, base - h, w, h, muros[i % muros.length], p);
      [x + w * 0.2, x + w * 0.62].forEach((vx) => luz(vx, base - h + 7, 8, 11));
    });
    return ventanas;
  }

  const ARCOS = [36, 101, 167, 233, 299, 364];   // el centro de cada arco del puente de San Servacio

  /** El hueco de un arco sobre el agua (`y`), de radios [rx, ry]. */
  const arco = (c, y, rx, ry) => `M${c - rx} ${y}A${rx} ${ry} 0 0 1 ${c + rx} ${y}Z`;

  /** El puente de piedra: la calzada en `arriba`, el agua en `y`, sus seis arcos abiertos y los tajamares. */
  function puentePiedra(p, arriba, y, color, filo) {
    const ry = y - arriba - 10, huecos = [...ARCOS].reverse().map((c) => `H${c + 26}A26 ${ry} 0 0 0 ${c - 26} ${y}`).join("");
    el("path", { d: `M0 ${arriba}H400V${y}${huecos}H0Z`, fill: col(color), stroke: col(filo), "stroke-width": 2.4, "stroke-linejoin": "round" }, p);
    caja(0, arriba - 3, 400, 6, filo, p);
    [4, 68.5, 134, 200, 266, 331.5, 396].forEach((x) => el("path", { d: `M${x - 8} ${y}L${x} ${y - 20}L${x + 8} ${y}Z`, fill: col(filo) }, p));
  }

  /** Salida: de mañana en Maastricht; el puente de piedra sobre el Mosa, una barcaza río abajo y las gaviotas. */
  function barcaza(svg) {
    cielo(svg, "v-esc-cielo-maastricht", ["manana1", "manana2", "manana3", "alba4"]);
    const sol = el("circle", { cx: 150, cy: 188, r: 24, fill: col("sol") }, svg);
    ciudad(svg, 206, ["caliza", "piedra5", "ocre"], "rojo2", "oscuro", "vino");
    caja(0, 206, 400, 116, "mar2", svg);
    ARCOS.forEach((c) => el("path", { d: arco(c, 242, 26, 26), fill: col("mar1") }, svg));
    puentePiedra(svg, 206, 242, "piedra3", "piedra6");
    const ondas = [[60, 270, 56], [190, 280, 40], [330, 262, 64], [120, 296, 72], [286, 302, 48], [38, 310, 36]]
      .map(([x, y, w], i) => caja(x - w / 2, y, w, 2.6, i % 2 ? "manana2" : "blanco", svg, { rx: 1.3, opacity: 0.6 }));
    const estela = el("path", { d: "M-76 11L-112 8M-74 15L-120 18", stroke: col("blanco"), "stroke-width": 2.4, "stroke-linecap": "round" }, svg);
    const lanchon = el("g", { class: "v-esc-barcaza" }, svg);
    el("path", { d: "M-72 0H76L64 15H-66Z", fill: col("oscuro2"), stroke: col("crema"), "stroke-width": 1.8, "stroke-linejoin": "round" }, lanchon);
    el("path", { d: "M-69 6H71", stroke: col("rojo"), "stroke-width": 3 }, lanchon);
    [-32, -4, 24].forEach((x) => el("path", { d: `M${x} 0L${x + 4} -8H${x + 20}L${x + 24} 0Z`, fill: col("selva2") }, lanchon));
    caja(-64, -17, 24, 17, "crema", lanchon, { rx: 2 }); caja(-60, -13, 16, 6, "vino", lanchon);
    el("path", { d: "M-68 0V-26", stroke: col("oscuro2"), "stroke-width": 1.8 }, lanchon);
    const bandera = el("path", { fill: col("rojo") }, lanchon);
    const gaviotas = [[-30, 62, 128], [-62, 132, 112], [-48, 40, 160], [-90, 170, 144], [-120, 246, 118]]
      .map(([x0, x1, y], i) => ({ n: el("path", { class: "v-esc-gaviota", fill: "none", stroke: col("blanco"), "stroke-width": 2.6, "stroke-linecap": "round", "stroke-linejoin": "round" }, svg), x0, x1, y, i }));
    caja(0, 322, 400, 24, "plaza", svg); caja(0, 322, 400, 5, "piedra2", svg);
    calle(svg);
    return (ms) => {
      pon(sol, { cy: 188 - 62 * suave(tramo(ms, 0, 3600)) });
      ondas.forEach((o, i) => pon(o, { transform: `translate(${(ms / 130 + Math.sin(ms / 620 + i) * 5) * (i % 2 ? 0.6 : 1)} 0)` }));
      const x = -90 + 244 * suave(tramo(ms, 300, 5200)), y = 250 + Math.sin(ms / 380) * 1.2;
      pon(lanchon, { transform: `translate(${x} ${y})` });
      pon(estela, { transform: `translate(${x} ${y})`, opacity: 0.75 - 0.5 * tramo(ms, 4200, 1500) });
      const onda = Math.sin(ms / 160) * 2.5;
      pon(bandera, { d: `M-68 -26Q-76 ${-27 + onda} -84 -25V-17Q-76 ${-19 + onda} -68 -18Z` });
      gaviotas.forEach((g) => {
        const s = suave(tramo(ms, 500 + g.i * 180, 3800)), ala = Math.sin(ms / 150 + g.i * 1.3) * 6;
        pon(g.n, { d: `M-9 ${-ala}Q-4 -4 0 0Q4 -4 9 ${-ala}`, transform: `translate(${g.x0 + (g.x1 - g.x0) * s} ${g.y + Math.sin(ms / 420 + g.i * 2) * 4})` });
      });
    };
  }

  /** Llegada: de noche en Maastricht; el puente se ilumina arco por arco y sus luces tiemblan en el Mosa. */
  function iluminado(svg) {
    cielo(svg, "v-esc-cielo-maastricht-tarde", ["noche1", "noche2", "noche3"]);
    [[20, 118], [54, 104], [150, 112], [262, 106], [300, 128], [388, 116]].forEach(([cx, cy]) => el("circle", { cx, cy, r: 1.6, fill: col("blanco"), opacity: 0.8 }, svg));
    el("circle", { cx: 330, cy: 112, r: 13, fill: col("crema") }, svg); el("circle", { cx: 336, cy: 108, r: 11, fill: col("noche1") }, svg);
    const ventanas = ciudad(svg, 200, ["oscuro2", "vino", "oscuro"], "rojo2", "oscuro2", "oro");
    caja(0, 200, 400, 146, "mar3", svg);
    const huecos = ARCOS.map((c) => el("path", { class: "v-esc-arco", d: arco(c, 244, 26, 34), fill: col("oro"), opacity: 0 }, svg));
    puentePiedra(svg, 200, 244, "ocre", "piedra5");
    // en el agua: el arco al revés y las rayas de luz de cada pilar
    const espejos = ARCOS.map((c) => el("path", { d: `M${c - 26} 247A26 20 0 0 0 ${c + 26} 247Z`, fill: col("oro"), opacity: 0 }, svg));
    const postes = [4, 68.5, 134, 200, 266, 331.5, 396].map((x, i) => {
      el("path", { d: `M${x} 197V180`, stroke: col("oscuro2"), "stroke-width": 2.6, "stroke-linecap": "round" }, svg);
      const brillo = el("circle", { cx: x, cy: 177, r: 11, fill: col("oro"), opacity: 0 }, svg);
      const foco = el("circle", { class: "v-esc-farol", cx: x, cy: 177, r: 4, fill: col("oro"), opacity: 0.15 }, svg);
      const rayas = Array.from({ length: 7 }, (_, j) => caja(x - 8 + j * 0.8, 250 + j * 10, 16 - j * 1.6, 3, j % 2 ? "sol" : "oro", svg, { class: "v-esc-reflejo", rx: 1.5, opacity: 0 }));
      return { brillo, foco, rayas, i };
    });
    caja(0, 322, 400, 24, "oscuro2", svg); caja(0, 322, 400, 4, "piedra6", svg);
    calle(svg);
    return (ms) => {
      ventanas.forEach((v, i) => pon(v, { opacity: 0.15 + 0.85 * tramo(ms, 300 + ((i * 7) % ventanas.length) * 80, 400) * (i % 4 ? 1 : 0.3) }));
      huecos.forEach((a, i) => {
        const luz = tramo(ms, 1200 + i * 450, 600);
        pon(a, { opacity: 0.8 * luz });
        pon(espejos[i], { opacity: luz * (0.34 + 0.08 * Math.sin(ms / 300 + i * 1.5)), transform: `translate(${Math.sin(ms / 460 + i * 1.7) * 3} 0)` });
      });
      postes.forEach((p) => {
        const luz = tramo(ms, 900 + p.i * 420, 450);
        pon(p.foco, { opacity: 0.15 + 0.85 * luz });
        pon(p.brillo, { opacity: luz * (0.24 + 0.05 * Math.sin(ms / 240 + p.i * 2)) });
        p.rayas.forEach((r, j) => pon(r, { opacity: (0.75 - j * 0.08) * luz, transform: `translate(${Math.sin(ms / 280 + j * 1.1 + p.i) * (1.5 + j)} 0)` }));
      });
    };
  }

  /** La torre Martini con su pie en [x, 250]: cuerpo, campanario de dos arcos (de `hueco`), cuerpo del reloj, cúpula y veleta (no pasa
   *  de y = 102). `adorno(g)` dibuja sobre los arcos. */
  function martini(p, x, [bajo, medio, alto, cupula, hueco], adorno) {
    const g = el("g", { transform: `translate(${x} 0)` }, p);
    const cornisa = (y, w) => caja(-w / 2, y, w, 4, "crema", g, { rx: 1 });
    caja(-31, 184, 62, 66, bajo, g);
    [-18, 0, 18].forEach((v) => el("path", { d: `M${v - 5} 224V200Q${v - 5} 193 ${v} 190Q${v + 5} 193 ${v + 5} 200V224Z`, fill: col(hueco) }, g));
    el("path", { d: "M-10 250V240A10 10 0 0 1 10 240V250Z", fill: col("oscuro2") }, g);
    caja(-27, 142, 54, 42, medio, g);
    [-13, 13].forEach((v) => el("path", { d: `M${v - 10} 180V157A10 10 0 0 1 ${v + 10} 157V180Z`, fill: col(hueco) }, g));
    if (adorno) adorno(g);
    cornisa(181, 68); cornisa(139, 60);
    caja(-16, 121, 32, 18, alto, g);
    [-27, 23].forEach((v) => el("path", { d: `M${v} 139L${v + 2} 128L${v + 4} 139Z`, fill: col(alto) }, g));
    cornisa(119, 38);
    el("path", { d: "M-14 119Q-14 110 -4 110V107H4V110Q14 110 14 119Z", fill: col(cupula) }, g);
    el("path", { d: "M0 108V102M0 103H8", stroke: col("oro"), "stroke-width": 2, "stroke-linecap": "round" }, g);
    el("circle", { cy: 130, r: 7.5, fill: col("crema"), stroke: col("oscuro2"), "stroke-width": 1.6 }, g);
    el("path", { d: "M0 125V130L4 132", fill: "none", stroke: col("oscuro2"), "stroke-width": 1.4, "stroke-linecap": "round" }, g);
  }

  /** La plaza mayor, de y = 236 hasta la calle, con sus juntas. */
  function plaza(p, piso, junta) {
    caja(0, 236, 400, 110, piso, p); caja(0, 236, 400, 5, junta, p);
    for (let i = -5; i <= 5; i++) el("path", { d: `M${150 + i * 34} 241L${150 + i * 74} 346`, stroke: col(junta), "stroke-width": 1.4 }, p);
    [262, 294, 326].forEach((y) => el("path", { d: `M0 ${y}H400`, stroke: col(junta), "stroke-width": 1.4 }, p));
  }

  /** Salida: de mañana en Groninga; la torre Martini en la plaza, los puestos del mercado y las palomas que levantan el vuelo. */
  function palomas(svg) {
    cielo(svg, "v-esc-cielo-groninga", ["manana1", "manana2", "manana3"]);
    const sol = el("circle", { cx: 66, cy: 192, r: 24, fill: col("sol") }, svg);
    casas(svg, 238, 0.62, ["rojo2", "caliza", "vino", "ocre", "piedra5"], "manana2").forEach((v) => pon(v, { stroke: col("crema"), "stroke-width": 1.4 }));
    plaza(svg, "plaza", "junta");
    martini(svg, 150, ["ocre", "caliza", "piedra", "selva", "vino"]);
    // los puestos del mercado, con su toldo a rayas
    [[10, "rojo"], [204, "turquesa"]].forEach(([x, color]) => {
      [x + 4, x + 58].forEach((v) => caja(v, 288, 4, 40, "madera", svg));
      caja(x + 2, 308, 62, 14, "madera", svg, { rx: 2 });
      [0, 1, 2, 3, 4, 5].forEach((i) => el("circle", { cx: x + 10 + i * 9.4, cy: 306, r: 4.5, fill: col(["amarillo", "naranja", "rosa2"][i % 3]) }, svg));
      [0, 1, 2, 3, 4, 5].forEach((i) => el("path", { d: `M${x + i * 11} 278H${x + (i + 1) * 11}V290Q${x + i * 11 + 5.5} 298 ${x + i * 11} 290Z`, fill: col(i % 2 ? "crema" : color) }, svg));
    });
    calle(svg);
    // las palomas: [dónde picotean, hasta dónde vuelan]
    const vuelan = [[96, 256, 34, 130], [118, 263, 74, 152], [134, 255, 100, 122], [172, 262, 204, 124], [192, 254, 246, 148], [214, 263, 222, 172], [76, 261, 40, 178]]
      .map(([x0, y0, x1, y1], i) => {
        const g = el("g", { class: "v-esc-pichon" }, svg), lado = x1 > x0 ? 1 : -1;
        const borde = { stroke: col("oscuro2"), "stroke-width": 1.2, "stroke-linejoin": "round" };
        el("path", { d: "M-7 -1L-15 -5L-13 3Z", fill: col("pluma2"), ...borde }, g);
        el("ellipse", { rx: 9, ry: 5.5, fill: col("pluma"), ...borde }, g);
        const cabeza = el("g", {}, g);
        el("circle", { cx: 8, cy: -5, r: 4, fill: col("pluma"), ...borde }, cabeza);
        el("path", { d: "M11.5 -6L16 -4L11.5 -3Z", fill: col("naranja") }, cabeza);
        el("circle", { cx: 9.5, cy: -6, r: 1, fill: col("oscuro2") }, cabeza);
        const ala = el("path", { d: "M-5 -1Q-2 -16 8 -14Q5 -5 3 -1Z", fill: col("pluma2"), ...borde }, g);
        return (ms) => {
          const t = tramo(ms, 900 + i * 170, 2800), s = suave(t), vuela = t > 0;
          pon(g, { transform: `translate(${x0 + (x1 - x0) * s + Math.sin(ms / 500 + i * 2) * 5 * s} ${y0 + (y1 - y0) * s + Math.sin(ms / 310 + i) * 3 * s}) scale(${lado} 1)` });
          pon(cabeza, { transform: `rotate(${vuela ? 0 : Math.abs(Math.sin(ms / 190 + i * 1.7)) * 34} 4 -2)` });
          pon(ala, { transform: vuela ? `scale(1 ${Math.cos(ms / 70 + i * 1.3)})` : "scale(.7 .3)" });
        };
      });
    return (ms) => {
      pon(sol, { cy: 192 - 66 * suave(tramo(ms, 0, 3600)) });
      vuelan.forEach((v) => v(ms));
    };
  }

  /** Llegada: de noche en Groninga; la torre se ilumina, sus campanas se mecen y las ondas de su sonido salen a los lados. */
  function campanas(svg) {
    cielo(svg, "v-esc-cielo-groninga-tarde", ["noche1", "noche2", "noche3"]);
    [[22, 112], [58, 136], [92, 104], [210, 106], [262, 122], [330, 104], [376, 132]].forEach(([cx, cy]) => el("circle", { cx, cy, r: 1.6, fill: col("blanco"), opacity: 0.8 }, svg));
    const ventanas = casas(svg, 238, 0.62, ["oscuro2", "vino", "oscuro"], "oro");
    plaza(svg, "vino", "oscuro2");
    const resplandor = el("ellipse", { cx: 150, cy: 250, rx: 70, ry: 12, fill: col("oro"), opacity: 0 }, svg);
    let encendidos = [], badajos = [];
    martini(svg, 150, ["ocre", "caliza", "caliza", "oscuro2", "oscuro2"], (g) => {
      [-13, 13].forEach((v) => {
        encendidos.push(el("path", { class: "v-esc-arco", d: `M${v - 10} 180V157A10 10 0 0 1 ${v + 10} 157V180Z`, fill: col("oro"), opacity: 0 }, g));
        const campana = el("g", { class: "v-esc-campana" }, g);
        el("path", { d: "M0 0V5M-8 23Q-5 21 -5 13Q-5 5 0 5Q5 5 5 13Q5 21 8 23Z", fill: col("oscuro2"), stroke: col("oscuro2"), "stroke-width": 1.6, "stroke-linejoin": "round" }, campana);
        const badajo = el("circle", { cy: 26, r: 2.4, fill: col("oscuro2") }, campana);
        badajos.push({ campana, badajo, v });
      });
    });
    // las ondas del sonido: arcos a los dos lados del campanario, sin llegar al texto (y = 100) ni al sello (x = 256)
    const ondas = [0, 1, 2].map(() => el("path", { class: "v-esc-onda", fill: "none", stroke: col("oro"), "stroke-width": 3, "stroke-linecap": "round", opacity: 0 }, svg));
    // los faroles de la plaza
    const faroles = [22, 82, 220, 372].map((x) => {
      el("path", { d: `M${x} 270V240`, stroke: col("oscuro2"), "stroke-width": 3, "stroke-linecap": "round" }, svg);
      const brillo = el("circle", { cx: x, cy: 236, r: 13, fill: col("oro"), opacity: 0 }, svg);
      const foco = el("circle", { class: "v-esc-farol", cx: x, cy: 236, r: 4.5, fill: col("oro"), opacity: 0.15 }, svg);
      return { brillo, foco };
    });
    calle(svg);
    return (ms) => {
      ventanas.forEach((v, i) => pon(v, { opacity: 0.12 + 0.88 * tramo(ms, 300 + ((i * 7) % ventanas.length) * 80, 400) * (i % 4 ? 1 : 0.25) }));
      const torre = tramo(ms, 500, 900);
      pon(resplandor, { opacity: 0.3 * torre });
      encendidos.forEach((a) => pon(a, { opacity: 0.85 * torre }));
      const fuerza = tramo(ms, 700, 700);
      badajos.forEach((b, i) => {
        const giro = Math.sin(ms / 240 + i * 2.4) * 18 * fuerza;
        pon(b.campana, { transform: `translate(${b.v} 152) rotate(${giro})` });
        pon(b.badajo, { cx: -giro / 5 });
      });
      ondas.forEach((o, i) => {
        const u = (Math.max(0, ms - 1000) / 1800 + i / 3) % 1, r = 40 + 58 * u, dx = r * 0.79, dy = r * 0.613;
        pon(o, { opacity: tramo(ms, 1000 + i * 600, 300) * (1 - 0.85 * u),
          d: `M${150 - dx} ${163 - dy}A${r} ${r} 0 0 0 ${150 - dx} ${163 + dy}M${150 + dx} ${163 - dy}A${r} ${r} 0 0 1 ${150 + dx} ${163 + dy}` });
      });
      faroles.forEach((f, i) => {
        const luz = tramo(ms, 900 + i * 400, 450);
        pon(f.foco, { opacity: 0.15 + 0.85 * luz });
        pon(f.brillo, { opacity: luz * (0.26 + 0.05 * Math.sin(ms / 240 + i * 2)) });
      });
    };
  }

  ESCENAS.registrar("salida-la_haya", binnenhof);
  ESCENAS.registrar("llegada-la_haya", rueda);
  ESCENAS.registrar("salida-keukenhof", franjas);
  ESCENAS.registrar("llegada-keukenhof", petalos);
  ESCENAS.registrar("salida-kinderdijk", neblina);
  ESCENAS.registrar("llegada-kinderdijk", reflejo);
  ESCENAS.registrar("salida-amsterdam", bicis);
  ESCENAS.registrar("llegada-amsterdam", barca);
  ESCENAS.registrar("salida-giethoorn", patos);
  ESCENAS.registrar("llegada-giethoorn", faroles);
  ESCENAS.registrar("salida-maastricht", barcaza);
  ESCENAS.registrar("llegada-maastricht", iluminado);
  ESCENAS.registrar("salida-groninga", palomas);
  ESCENAS.registrar("llegada-groninga", campanas);
})();
