// Los fondos propios de las escenas de Yucatán (ver `registrar` en escenas.js): Mérida, Progreso, Izamal, Chichén Itzá, Campeche,
// Cancún y Bacalar (salida = de mañana; llegada = de tarde o de noche), acomodados a las zonas que el reproductor necesita libres. Aquí no van corredores,
// letrero, cuenta, sello ni confeti. Todo sale de pinta(ms): sin relojes propios. Colores solo con las variables `--viaje-esc-*` de
// tokens.css. Se pide con Tu viaje, después de escenas.js; si no llega, salen las escenas genéricas.
(() => {
  const { el, pon, entre, tramo, suave } = ESCENAS.util;
  const col = (f) => "var(--" + "viaje-esc-" + f + ")";
  const brinco = (t) => (t <= 0 || t >= 1 ? 0 : Math.sin(Math.PI * t) * 0.45);

  /** El cielo en degradado, de arriba abajo. */
  function cielo(svg, id, colores) {
    const g = el("linearGradient", { id, x1: 0, y1: 0, x2: 0, y2: 1 }, el("defs", {}, svg));
    colores.forEach((c, i) => el("stop", { offset: i / (colores.length - 1), "stop-color": col(c) }, g));
    el("rect", { width: 400, height: 390, fill: `url(#${id})` }, svg);
  }

  const caja = (x, y, w, h, color, p, extra = {}) => el("rect", { x, y, width: w, height: h, fill: col(color), ...extra }, p);
  const arco = (x, base, w, h, color, p) => el("path", { d: `M${x} ${base}V${base - h + w / 2}A${w / 2} ${w / 2} 0 0 1 ${x + w} ${base - h + w / 2}V${base}Z`, fill: col(color) }, p);

  /** Cordones de papel picado ([alto en las orillas, alto en medio]) que se mecen; devuelve su pinta(ms). */
  function picado(svg, cordones) {
    const banderas = [];
    cordones.forEach(([borde, medio], j) => {
      el("path", { d: `M-10 ${borde}Q200 ${medio} 410 ${borde}`, fill: "none", stroke: col("oscuro"), "stroke-width": 1.3 }, svg);
      for (let i = 0; i < 14; i++) {
        const t = (i + 0.5 + j * 0.2) / 14.5, x = -10 + 420 * t, y = borde + 2 * t * (1 - t) * (medio - borde);
        const g = el("g", { class: "v-esc-bandera" }, svg);
        el("path", { d: "M-9 0H9V15L6 12L3 16L0 12L-3 16L-6 12L-9 15Z", fill: col(["rojo", "amarillo", "turquesa", "rosa2", "morado"][(i + j * 2) % 5]) }, g);
        el("path", { d: "M0 3L3 6L0 9L-3 6Z", fill: col("blanco"), opacity: 0.75 }, g);
        banderas.push({ g, x, y, i: i + j * 5 });
      }
    });
    return (ms) => banderas.forEach((b) => pon(b.g, { transform: `translate(${b.x} ${b.y}) rotate(${Math.sin(ms / 330 + b.i * 0.8) * 9}) skewX(${Math.sin(ms / 260 + b.i) * 7})` }));
  }

  /** La iglesia del convento de Izamal, con su espadaña (de y = 102 a 240). */
  function iglesia(p) {
    caja(128, 152, 124, 88, "amarillo", p);
    el("path", { d: "M142 153V134H160V122H174Q190 106 206 122H220V134H238V153Z", fill: col("amarillo"), stroke: col("crema"), "stroke-width": 3, "stroke-linejoin": "round" }, p);
    [[146, 150], [165, 142], [183, 138], [201, 142], [220, 150]].forEach(([x, y]) => arco(x, y, 14, 19, "oscuro", p));
    el("path", { d: "M190 114V102M185 106H195", stroke: col("oscuro"), "stroke-width": 2.4, "stroke-linecap": "round" }, p);
    caja(124, 153, 132, 5, "crema", p);
    el("circle", { cx: 190, cy: 179, r: 11, fill: col("madera"), stroke: col("crema"), "stroke-width": 3 }, p);
    arco(168, 232, 44, 36, "crema", p); arco(173, 232, 34, 30, "madera", p);
  }

  /** La pirámide de Chichén Itzá, con su templo y la escalinata (de y = 100 a 330, centrada en x = 200). */
  function piramide(svg) {
    const g = el("g", {}, svg);
    for (let i = 0; i < 9; i++) {
      const abajo = 330 - i * 20, medio = 150 - i * 12.5, arriba = medio - 7;
      el("path", { d: `M${200 - medio} ${abajo}L${200 - arriba} ${abajo - 20}H${200 + arriba}L${200 + medio} ${abajo}Z`, fill: col(i % 2 ? "caliza" : "piedra5") }, g);
      el("path", { d: `M200 ${abajo}V${abajo - 20}H${200 + arriba}L${200 + medio} ${abajo}Z`, fill: col("sombra"), opacity: 0.22 }, g);
    }
    el("path", { d: "M162 150V112H238V150Z", fill: col("caliza") }, g);
    el("path", { d: "M154 112H246L238 100H162Z", fill: col("ocre") }, g);
    el("path", { d: "M188 150V124H212V150Z", fill: col("oscuro2") }, g);
    el("path", { d: "M184 150H216L238 330H162Z", fill: col("caliza2") }, g);
    for (let y = 158; y < 330; y += 9) { const m = 16 + ((y - 150) / 180) * 22; el("path", { d: `M${200 - m} ${y}H${200 + m}`, stroke: col("ocre"), "stroke-width": 1.6 }, g); }
    return g;
  }

  /** Salida: amanece en la Plaza Grande de Mérida (catedral, casonas, flamboyán, papel picado y palomas que vuelan al arrancar). */
  function merida(svg) {
    cielo(svg, "v-esc-cielo-merida", ["alba1", "alba2", "alba3", "alba4"]);
    const sol = el("circle", { cx: 322, cy: 232, r: 34, fill: col("sol") }, svg);
    const ciudad = el("g", {}, svg);
    // casonas
    [[-8, 194, 64, "amarillo"], [54, 218, 70, "rosa"], [276, 212, 70, "turquesa"], [344, 188, 64, "naranja"]].forEach(([x, y, w, color]) => {
      caja(x, y, w, 300 - y, color, ciudad); caja(x - 2, y - 7, w + 4, 9, "crema", ciudad); caja(x, y + 40, w, 4, "crema", ciudad);
      [x + 10, x + w - 24].forEach((v) => {
        arco(v - 2, y + 36, 18, 28, "crema", ciudad); arco(v, y + 36, 14, 24, "vino", ciudad);
        arco(v - 3, 300, 20, 44, "crema", ciudad); arco(v, 300, 14, 40, "madera", ciudad);
      });
    });
    // catedral de San Ildefonso, un poco más baja que en la muestra: las cruces quedan debajo del texto
    const catedral = el("g", { transform: "translate(200 300) scale(.85) translate(-200 -300)" }, ciudad);
    [112, 252].forEach((x) => {
      caja(x, 106, 36, 194, "piedra", catedral); caja(x + 18, 106, 18, 194, "sombra", catedral, { opacity: 0.1 });
      [130, 168].forEach((y) => { arco(x + 8, y + 8, 8, 22, "oscuro", catedral); arco(x + 20, y + 8, 8, 22, "oscuro", catedral); caja(x - 3, y + 12, 42, 4, "piedra4", catedral); });
      caja(x - 3, 102, 42, 6, "piedra4", catedral); caja(x + 7, 88, 22, 14, "piedra", catedral);
      el("path", { d: `M${x + 5} 89Q${x + 18} 66 ${x + 31} 89Z`, fill: col("piedra5") }, catedral);
      el("path", { d: `M${x + 18} 77V62M${x + 13} 67H${x + 23}`, stroke: col("oscuro"), "stroke-width": 2.4, "stroke-linecap": "round" }, catedral);
    });
    caja(148, 152, 104, 148, "piedra2", catedral);
    el("path", { d: "M146 153Q172 150 182 136Q200 118 218 136Q228 150 254 153Z", fill: col("piedra2"), stroke: col("piedra4"), "stroke-width": 3 }, catedral);
    el("circle", { cx: 200, cy: 145, r: 8, fill: col("crema"), stroke: col("ocre"), "stroke-width": 2.5 }, catedral);
    el("path", { d: "M200 145V140M200 145H204", stroke: col("oscuro"), "stroke-width": 1.6 }, catedral);
    arco(162, 300, 76, 134, "piedra3", catedral); arco(180, 300, 40, 70, "piedra4", catedral); arco(185, 300, 30, 62, "madera", catedral);
    el("path", { d: "M200 300V244", stroke: col("piedra4"), "stroke-width": 2 }, catedral);
    [152, 241].forEach((x) => [206, 250].forEach((y) => arco(x, y, 7, 18, "piedra6", catedral)));
    el("circle", { cx: 200, cy: 196, r: 11, fill: col("piedra6") }, catedral); el("circle", { cx: 200, cy: 196, r: 6, fill: col("oscuro") }, catedral);
    // flamboyán
    const arbol = el("g", {}, svg);
    el("path", { d: "M30 306Q36 282 28 264M32 284Q42 274 50 268", stroke: col("madera"), "stroke-width": 7, fill: "none", "stroke-linecap": "round" }, arbol);
    [[8, 256, 22, "rojo2"], [34, 242, 25, "rojo"], [56, 262, 19, "rojo2"], [22, 268, 17, "coral"], [44, 254, 14, "coral"]].forEach(([cx, cy, r, f]) => el("circle", { cx, cy, r, fill: col(f) }, arbol));
    // plaza y calle
    caja(0, 300, 400, 90, "plaza", svg); caja(0, 300, 400, 6, "plaza2", svg);
    for (let i = -6; i <= 6; i++) el("path", { d: `M${200 + i * 24} 306L${200 + i * 52} 346`, stroke: col("junta"), "stroke-width": 1.4 }, svg);
    el("path", { d: "M0 324H400", stroke: col("junta"), "stroke-width": 1.4 }, svg);
    caja(0, 346, 400, 44, "calle", svg);
    for (let x = 8; x < 400; x += 40) caja(x, 376, 22, 4, "crema", svg, { rx: 2 });
    // papel picado: dos cordones, a la altura de las torres
    const ondea = picado(svg, [[118, 150], [92, 114]]);
    // palomas
    const palomas = [[96, 330], [118, 341], [178, 322], [206, 336], [232, 326], [64, 340], [254, 342]].map(([x, y], i) => {
      const g = el("g", { class: "v-esc-paloma" }, svg);
      el("ellipse", { rx: 9, ry: 5.5, fill: col("pluma") }, g); el("circle", { cx: 8, cy: -5, r: 3.6, fill: col("pluma") }, g);
      el("path", { d: "M11 -5L15 -3.5L11 -3Z", fill: col("naranja") }, g); el("path", { d: "M-8 0L-15 -3L-14 3Z", fill: col("pluma2") }, g);
      const ala = el("path", { d: "M-4 -1Q0 -17 8 -14Q5 -5 3 -1Z", fill: col("pluma2") }, g);
      return { g, ala, x, y, i };
    });
    return (ms) => {
      pon(sol, { cy: 232 - 98 * suave(tramo(ms, 0, 3000)) });
      ondea(ms);
      palomas.forEach((p) => {
        const t = Math.max(0, ms - 3900 - p.i * 60) / 1000, lado = p.x < 150 ? -1 : 1;
        pon(p.g, { transform: `translate(${p.x + lado * t * (60 + p.i * 12)} ${p.y - t * (150 + (p.i % 3) * 40)}) scale(${lado} 1)` });
        pon(p.ala, { transform: t > 0 ? `scale(1 ${Math.cos(ms / 60 + p.i)})` : "scale(.7 .35)" });
      });
    };
  }

  /** Llegada: de noche en el Paseo de Montejo (casonas con las ventanas encendidas, faroles que se prenden y fuegos artificiales). */
  function montejo(svg) {
    cielo(svg, "v-esc-cielo-merida-noche", ["noche1", "noche2", "noche3"]);
    [[30, 112], [118, 150], [254, 108], [372, 118], [138, 108]].forEach(([cx, cy]) => el("circle", { cx, cy, r: 1.6, fill: col("blanco"), opacity: 0.8 }, svg));
    const fuegos = [[72, 142, 36, "rosa2", 1500], [182, 130, 27, "amarillo", 2300], [312, 150, 42, "turquesa", 2900], [238, 160, 24, "coral", 3700]]
      .map(([x, y, r, color, ini]) => {
        const g = el("g", { class: "v-esc-fuego", opacity: 0 }, svg);
        for (let i = 0; i < 12; i++) {
          const a = (i * Math.PI) / 6, c = Math.cos(a), s = Math.sin(a);
          el("path", { d: `M${c * r * 0.35} ${s * r * 0.35}L${c * r * 0.75} ${s * r * 0.75}`, stroke: col(color), "stroke-width": 2.6, "stroke-linecap": "round" }, g);
          el("circle", { cx: c * r * 0.92, cy: s * r * 0.92, r: 2.4, fill: col(i % 2 ? color : "blanco") }, g);
        }
        return { g, x, y, ini };
      });
    // tres casonas con mansarda
    [[-8, 214, 122], [134, 196, 132], [286, 214, 122]].forEach(([x, y, w], j) => {
      el("path", { d: `M${x} ${y}L${x + 12} ${y - 24}H${x + w - 12}L${x + w} ${y}Z`, fill: col("oscuro") }, svg);
      caja(x, y, w, 300 - y, j === 1 ? "crema" : "piedra", svg); caja(x, y, w, 300 - y, "sombra", svg, { opacity: 0.28 });
      caja(x - 3, y - 3, w + 6, 6, "piedra4", svg); caja(x - 3, y + 42, w + 6, 5, "piedra4", svg);
      for (let i = 0; i < 4; i++) {
        const v = x + 12 + i * ((w - 40) / 3);
        arco(v, y + 36, 16, 26, "sol", svg); arco(v, 292, 16, 34, i % 2 ? "oro" : "sol", svg);
      }
    });
    el("path", { d: "M182 172Q200 138 218 172Z", fill: col("oscuro2") }, svg);
    el("circle", { cx: 200, cy: 162, r: 5, fill: col("sol") }, svg);
    // árboles, banqueta y avenida
    [124, 276].forEach((x) => { caja(x - 3, 270, 6, 34, "madera", svg); [[0, 258, 19], [-13, 272, 13], [13, 272, 13]].forEach(([dx, cy, r]) => el("circle", { cx: x + dx, cy, r, fill: col("selva2") }, svg)); });
    caja(0, 300, 400, 90, "piedra6", svg); caja(0, 300, 400, 90, "sombra", svg, { opacity: 0.3 });
    caja(0, 340, 400, 50, "calle", svg); caja(0, 340, 400, 4, "piedra4", svg);
    for (let x = 8; x < 400; x += 40) caja(x, 376, 22, 4, "crema", svg, { rx: 2 });
    const faroles = [22, 112, 288, 378].map((x) => {
      caja(x - 2, 252, 4, 76, "oscuro2", svg); caja(x - 7, 326, 14, 5, "oscuro2", svg);
      const luz = el("g", { class: "v-esc-farol" }, svg);
      el("circle", { cx: x, cy: 246, r: 21, fill: col("sol"), opacity: 0.28 }, luz);
      el("ellipse", { cx: x, cy: 331, rx: 24, ry: 6, fill: col("sol"), opacity: 0.22 }, luz);
      el("circle", { cx: x, cy: 246, r: 8, fill: col("sol") }, luz);
      el("path", { d: `M${x - 10} 238L${x} 230L${x + 10} 238Z`, fill: col("oscuro2") }, svg);
      return luz;
    });
    return (ms) => {
      faroles.forEach((f, i) => pon(f, { opacity: tramo(ms, 500 + i * 450, 350) }));
      fuegos.forEach((f, i) => {
        // revienta, cae un poco, se apaga y vuelve; el cuadro final los deja abiertos
        const p = ms >= 7400 ? 0.5 + i * 0.04 : ms < f.ini ? 0 : ((ms - f.ini) % 1900) / 1900;
        pon(f.g, { transform: `translate(${f.x} ${f.y + p * 6}) scale(${0.15 + 0.85 * suave(entre(p * 1.8))})`, opacity: p > 0 ? 1 - entre((p - 0.65) / 0.35) : 0 });
      });
    };
  }

  /** Salida: amanece en Progreso; el muelle largo se mete al mar y los pelícanos despegan. */
  function muelle(svg) {
    cielo(svg, "v-esc-cielo-progreso", ["alba1", "alba2", "alba3", "alba4"]);
    const sol = el("circle", { cx: 142, cy: 262, r: 30, fill: col("sol") }, svg);
    caja(0, 236, 400, 90, "mar1", svg); caja(0, 270, 400, 56, "mar2", svg);
    const brillos = [[142, 242, 44], [136, 253, 30], [150, 288, 40], [134, 303, 22]].map(([x, y, w]) => caja(x - w / 2, y, w, 2.5, "sol", svg, { rx: 1 }));
    // el muelle: de lejos (izquierda, delgado) a cerca (derecha), con sus pilotes
    const x = (u) => 30 + 380 * u;
    for (let i = 0; i < 16; i++) {
      const u = Math.pow((i + 0.4) / 16, 1.35), ancho = 2 + 8 * u, base = 238 + 33 * u;
      caja(x(u), base, ancho, 4 + 28 * u, "piedra4", svg);
      caja(x(u), base + 5 + 28 * u, ancho, 2 + 6 * u, "piedra4", svg, { opacity: 0.35 });
    }
    el("path", { d: "M30 234L410 253V273L30 238Z", fill: col("piedra") }, svg);
    el("path", { d: "M30 237L410 267V273L30 238Z", fill: col("piedra5") }, svg);
    el("path", { d: "M30 230L410 241", stroke: col("oscuro"), "stroke-width": 1.4 }, svg);
    caja(16, 222, 26, 14, "crema", svg); el("path", { d: "M13 223L29 213L45 223Z", fill: col("rojo") }, svg);
    // playa y malecón
    el("path", { d: "M0 318Q100 306 200 320T400 314V390H0Z", fill: col("arena") }, svg);
    const espuma = el("path", { d: "M-20 318Q40 310 100 316T220 318T340 314T440 316", fill: "none", stroke: col("blanco"), "stroke-width": 4, "stroke-linecap": "round" }, svg);
    caja(0, 346, 400, 44, "plaza", svg); caja(0, 346, 400, 5, "plaza2", svg);
    for (let v = 20; v < 400; v += 46) el("path", { d: `M${v} 351V390`, stroke: col("junta"), "stroke-width": 1.4 }, svg);
    // pelícanos: flotan y, antes de que arranque el corredor, levantan el vuelo
    const pelicanos = [[56, 296, 52, 156], [104, 310, 104, 122], [178, 294, 186, 172], [236, 308, 234, 130]].map(([x0, y0, x1, y1], i) => {
      const g = el("g", { class: "v-esc-pelicano" }, svg);
      el("ellipse", { rx: 15, ry: 8, fill: col("madera") }, g);
      el("path", { d: "M-13 -2L-23 -6L-20 3Z", fill: col("madera") }, g);
      el("path", { d: "M9 -3Q15 -7 13 -13", fill: "none", stroke: col("blanco"), "stroke-width": 5, "stroke-linecap": "round" }, g);
      el("circle", { cx: 14, cy: -14, r: 5, fill: col("blanco") }, g);
      el("path", { d: "M17 -16L34 -9Q24 -4 16 -10Z", fill: col("naranja") }, g);
      el("circle", { cx: 15, cy: -15, r: 1.2, fill: col("oscuro2") }, g);
      const ala = el("path", { d: "M-7 -2Q-6 -24 10 -22Q4 -9 6 -1Z", fill: col("oscuro"), stroke: col("pluma"), "stroke-width": 1.2 }, g);
      return { g, ala, x0, y0, x1, y1, i };
    });
    return (ms) => {
      pon(sol, { cy: 262 - 70 * suave(tramo(ms, 0, 3200)) });
      brillos.forEach((b, i) => pon(b, { opacity: 0.45 + 0.4 * Math.sin(ms / 240 + i * 1.7), transform: `translate(${Math.sin(ms / 520 + i) * 5} 0)` }));
      pon(espuma, { transform: `translate(${Math.sin(ms / 700) * 12} ${Math.sin(ms / 450) * 2.5})` });
      pelicanos.forEach((p) => {
        const t = tramo(ms, 3200 + p.i * 200, 2400), s = suave(t), flota = t > 0 ? 0 : Math.sin(ms / 300 + p.i) * 2;
        const aleteo = Math.sin(ms / 130 + p.i * 1.9);
        pon(p.g, { transform: `translate(${p.x0 + (p.x1 - p.x0) * s} ${p.y0 + (p.y1 - p.y0) * s + flota + (t > 0 ? aleteo * 2 : 0)})` });
        pon(p.ala, { transform: t > 0 ? `scale(1.25 ${aleteo * 1.15})` : "scale(.9 .3)" });
      });
    };
  }

  /** Llegada: atardece en Progreso; el faro se enciende y su haz gira sobre el mar. */
  function faro(svg) {
    cielo(svg, "v-esc-cielo-progreso-tarde", ["noche2", "tarde1", "tarde2", "tarde3"]);
    [[34, 112], [96, 134], [272, 106], [352, 128]].forEach(([cx, cy]) => el("circle", { cx, cy, r: 1.7, fill: col("blanco") }, svg));
    const sol = el("circle", { cx: 66, cy: 236, r: 26, fill: col("sol") }, svg);
    caja(0, 252, 400, 138, "mar3", svg);
    const olas = [[66, 258, 62], [66, 270, 40], [70, 284, 24], [300, 266, 46], [340, 292, 30], [274, 316, 38], [110, 322, 32]]
      .map(([x, y, w], i) => caja(x - w / 2, y, w, 2.5, i < 3 ? "oro" : "pluma2", svg, { rx: 1 }));
    const haz = el("g", { class: "v-esc-haz" }, svg);
    const lados = [1, -1].map((lado) => ({ lado, n: el("path", { d: "M0 -6L188 -34V34L0 6Z", fill: col("sol"), opacity: 0.42 }, haz) }));
    el("path", { d: "M128 322Q146 288 172 296Q190 280 216 294Q242 290 258 322Z", fill: col("oscuro") }, svg);
    el("path", { d: "M170 298L178 164H202L210 298Z", fill: col("crema") }, svg);
    [[188, 214], [238, 264]].forEach(([a, b]) => {
      const m = (y) => 12 + ((y - 164) / 134) * 8;
      el("path", { d: `M${190 - m(a)} ${a}H${190 + m(a)}L${190 + m(b)} ${b}H${190 - m(b)}Z`, fill: col("rojo") }, svg);
    });
    el("path", { d: "M190 164H202L210 298H190Z", fill: col("sombra"), opacity: 0.2 }, svg);
    arco(184, 298, 12, 24, "madera", svg);
    caja(172, 160, 36, 6, "oscuro2", svg);
    const brillo = el("circle", { cx: 190, cy: 150, r: 20, fill: col("sol"), opacity: 0 }, svg);
    caja(179, 140, 22, 20, "oscuro2", svg);
    const lampara = caja(182, 142, 16, 16, "sol", svg, { class: "v-esc-lampara" });
    el("path", { d: "M175 141Q190 118 205 141Z", fill: col("rojo2") }, svg);
    el("path", { d: "M190 130V120", stroke: col("oscuro2"), "stroke-width": 2.4, "stroke-linecap": "round" }, svg);
    caja(0, 346, 400, 44, "calle", svg); caja(0, 346, 400, 5, "piedra4", svg);
    for (let x = 8; x < 400; x += 40) caja(x, 376, 22, 4, "crema", svg, { rx: 2 });
    return (ms) => {
      const luz = tramo(ms, 1000, 700), c = Math.cos((ms - 7400) / 480);   // en el cuadro final el haz queda de lado a lado
      pon(sol, { cy: 236 + 36 * tramo(ms, 0, 6000) });
      pon(haz, { opacity: luz });
      lados.forEach((l) => pon(l.n, { transform: `translate(190 150) scale(${l.lado * c} ${1 - 0.35 * Math.abs(c)})` }));
      pon(brillo, { r: 16 + 14 * (1 - Math.abs(c)), opacity: luz * (0.3 + 0.35 * (1 - Math.abs(c))) });
      pon(lampara, { opacity: luz });
      olas.forEach((o, i) => pon(o, { opacity: 0.4 + 0.35 * Math.sin(ms / 280 + i * 1.9), transform: `translate(${Math.sin(ms / 600 + i) * 6} 0)` }));
    };
  }

  /** Salida: de mañana en Izamal, frente al convento amarillo; pasa una calesa. */
  function izamal(svg) {
    cielo(svg, "v-esc-cielo-izamal", ["manana1", "manana2", "manana3"]);
    const sol = el("circle", { cx: 56, cy: 220, r: 24, fill: col("sol") }, svg);
    // la iglesia y los arcos del atrio van altos: abajo pasa la calesa, por encima de las cabezas de los corredores
    iglesia(el("g", { transform: "translate(190 196) scale(.72) translate(-190 -232)" }, svg));
    const atrio = el("g", { transform: "translate(0 -36)" }, svg);
    caja(0, 232, 400, 68, "amarillo", atrio); caja(0, 228, 400, 7, "crema", atrio);
    for (let x = 6; x < 400; x += 22) el("path", { d: `M${x} 229L${x + 5} 218L${x + 10} 229Z`, fill: col("crema") }, atrio);
    for (let x = 4; x < 400; x += 36) { arco(x, 300, 28, 54, "crema", atrio); arco(x + 4, 300, 20, 49, "ocre", atrio); }
    caja(0, 300, 400, 10, "ocre", atrio);
    // la plaza y la calle
    caja(0, 274, 400, 116, "plaza", svg); caja(0, 274, 400, 4, "plaza2", svg);
    for (let i = -6; i <= 6; i++) el("path", { d: `M${200 + i * 28} 278L${200 + i * 52} 346`, stroke: col("junta"), "stroke-width": 1.4 }, svg);
    el("path", { d: "M0 296H400M0 322H400", stroke: col("junta"), "stroke-width": 1.4 }, svg);
    caja(0, 346, 400, 44, "calle", svg);
    for (let x = 8; x < 400; x += 40) caja(x, 376, 22, 4, "crema", svg, { rx: 2 });
    // la calesa
    const calesa = el("g", { class: "v-esc-calesa" }, svg);
    const patas = [-48, -41, -25, -18].map((x) => ({ x, n: el("path", { d: "M0 0V19", stroke: col("madera"), "stroke-width": 4.5, "stroke-linecap": "round" }, calesa) }));
    el("path", { d: "M-16 -29Q-6 -24 -9 -10", fill: "none", stroke: col("oscuro2"), "stroke-width": 4, "stroke-linecap": "round" }, calesa);
    el("ellipse", { cx: -33, cy: -25, rx: 19, ry: 10, fill: col("madera") }, calesa);
    el("path", { d: "M-49 -29L-56 -46L-48 -48L-38 -32Z", fill: col("madera") }, calesa);
    el("path", { d: "M-52 -49L-66 -40L-63 -34L-48 -41Z", fill: col("madera") }, calesa);
    el("path", { d: "M-51 -48L-49 -57L-45 -47Z", fill: col("madera") }, calesa);
    el("path", { d: "M-49 -49Q-42 -42 -38 -33", fill: "none", stroke: col("oscuro2"), "stroke-width": 3.5, "stroke-linecap": "round" }, calesa);
    el("circle", { cx: -55, cy: -44, r: 1.5, fill: col("blanco") }, calesa);
    el("path", { d: "M-34 -22L2 -20M-59 -39L0 -38", fill: "none", stroke: col("oscuro2"), "stroke-width": 1.6 }, calesa);
    el("circle", { cx: 6, cy: -45, r: 5, fill: col("madera") }, calesa); el("path", { d: "M-1 -48H13M2 -49L4 -54H9L11 -49", stroke: col("crema"), "stroke-width": 2.6, fill: "none", "stroke-linecap": "round" }, calesa);
    caja(0, -40, 12, 18, "turquesa", calesa, { rx: 4 });
    el("path", { d: "M17 -26V-56M44 -26V-56", stroke: col("oscuro2"), "stroke-width": 2 }, calesa);
    el("path", { d: "M9 -55Q30 -72 52 -55Z", fill: col("blanco"), stroke: col("rojo"), "stroke-width": 2.5, "stroke-linejoin": "round" }, calesa);
    el("path", { d: "M-2 -26H48Q46 -12 34 -12H8Q0 -14 -2 -26Z", fill: col("rojo") }, calesa);
    const ruedas = [[8, -11, 11], [38, -13, 13]].map(([x, y, r]) => {
      const g = el("g", {}, calesa);
      el("circle", { r, fill: "none", stroke: col("oscuro2"), "stroke-width": 3 }, g);
      el("path", { d: `M${-r} 0H${r}M0 ${-r}V${r}M${-r * 0.7} ${-r * 0.7}L${r * 0.7} ${r * 0.7}M${-r * 0.7} ${r * 0.7}L${r * 0.7} ${-r * 0.7}`, stroke: col("oscuro2"), "stroke-width": 1.4 }, g);
      el("circle", { r: 2.8, fill: col("oro") }, g);
      return { g, x, y, r };
    });
    return (ms) => {
      pon(sol, { cy: 220 - 90 * suave(tramo(ms, 0, 3200)) });
      const t = tramo(ms, 0, 6400), x = 342 - 250 * t, anda = t < 1 ? 1 : 0;
      pon(calesa, { transform: `translate(${x} ${264 - anda * Math.abs(Math.sin(ms / 130)) * 1.5})` });
      patas.forEach((p, i) => pon(p.n, { transform: `translate(${p.x} -19) rotate(${anda * Math.sin(ms / 130 + (i % 2) * Math.PI + (i > 1 ? 1 : 0)) * 22})` }));
      ruedas.forEach((r) => pon(r.g, { transform: `translate(${r.x} ${r.y}) rotate(${((x - 342) / r.r) * (180 / Math.PI)})` }));
    };
  }

  /** Llegada: de noche en Izamal; los faroles de los arcos del convento se prenden uno por uno y el papel picado se mece. */
  function arcos(svg) {
    cielo(svg, "v-esc-cielo-izamal-noche", ["noche1", "noche2", "noche3"]);
    [[28, 168], [74, 182], [112, 160], [284, 170], [374, 178]].forEach(([cx, cy]) => el("circle", { cx, cy, r: 1.6, fill: col("blanco"), opacity: 0.8 }, svg));
    el("circle", { cx: 346, cy: 168, r: 15, fill: col("crema") }, svg); el("circle", { cx: 339, cy: 163, r: 13, fill: col("noche2") }, svg);
    const templo = el("g", { transform: "translate(190 198) scale(.7) translate(-190 -232)" }, svg);
    iglesia(templo);
    el("path", { d: "M128 240V153H142V134H160V122H174Q190 106 206 122H220V134H238V153H252V240Z", fill: col("sombra"), opacity: 0.28 }, templo);
    caja(0, 196, 400, 104, "amarillo", svg); caja(0, 196, 400, 104, "sombra", svg, { opacity: 0.3 });
    caja(0, 192, 400, 7, "crema", svg);
    for (let x = 6; x < 400; x += 22) el("path", { d: `M${x} 193L${x + 5} 182L${x + 10} 193Z`, fill: col("crema") }, svg);
    const vanos = Array.from({ length: 7 }, (_, i) => {
      const x = 3 + i * 57;
      arco(x, 300, 52, 94, "crema", svg); arco(x + 5, 300, 42, 89, "oscuro", svg);
      const luz = arco(x + 5, 300, 42, 89, "oro", svg);
      const g = el("g", { class: "v-esc-farol" }, svg);
      const halo = el("circle", { cx: 0, cy: 27, r: 20, fill: col("sol"), opacity: 0.35 }, g);
      el("path", { d: "M0 0V17", stroke: col("oscuro2"), "stroke-width": 1.8 }, g);
      el("path", { d: "M-6 17H6L10 27L6 37H-6L-10 27Z", fill: col("sol"), stroke: col("rojo"), "stroke-width": 2.4, "stroke-linejoin": "round" }, g);
      el("path", { d: "M0 37V45", stroke: col("rojo"), "stroke-width": 2.6, "stroke-linecap": "round" }, g);
      return { g, halo, luz, x: x + 26, i };
    });
    caja(0, 300, 400, 10, "ocre", svg);
    caja(0, 310, 400, 80, "piedra6", svg); caja(0, 310, 400, 80, "sombra", svg, { opacity: 0.35 });
    caja(0, 346, 400, 44, "calle", svg); caja(0, 346, 400, 4, "piedra4", svg);
    for (let x = 8; x < 400; x += 40) caja(x, 376, 22, 4, "crema", svg, { rx: 2 });
    const ondea = picado(svg, [[104, 130], [134, 166]]);
    return (ms) => {
      ondea(ms);
      vanos.forEach((v) => {
        // se prenden del centro hacia las orillas
        const luz = tramo(ms, 900 + Math.abs(v.i - 3) * 650, 450);
        pon(v.g, { opacity: 0.35 + 0.65 * luz, transform: `translate(${v.x} 208) rotate(${Math.sin(ms / 420 + v.i * 1.3) * 6})` });
        pon(v.halo, { opacity: luz * (0.35 + 0.1 * Math.sin(ms / 190 + v.i)) });
        pon(v.luz, { opacity: 0.4 * luz });
      });
    };
  }

  /** Salida: amanece en Chichén Itzá; la neblina se mueve y los pájaros salen volando de la pirámide. */
  function pajaros(svg) {
    cielo(svg, "v-esc-cielo-chichen-alba", ["alba1", "alba2", "alba3", "alba4"]);
    const sol = el("circle", { cx: 52, cy: 262, r: 30, fill: col("sol") }, svg);
    el("path", { d: "M0 300Q36 262 74 292Q108 270 146 304H400V390H0Z", fill: col("selva") }, svg);
    el("path", { d: "M250 306Q290 262 330 292Q366 264 400 290V310Z", fill: col("selva") }, svg);
    piramide(svg).setAttribute("transform", "translate(160 330) scale(.92) translate(-200 -330)");
    el("path", { d: "M0 326Q60 316 130 328T270 324T400 322V390H0Z", fill: col("selva2") }, svg);
    const neblina = [[50, 316, 92, 11], [236, 326, 118, 10], [356, 308, 80, 12]]
      .map(([x, y, rx, ry]) => ({ x, n: el("ellipse", { cx: x, cy: y, rx, ry, fill: col("blanco"), opacity: 0.4 }, svg) }));
    caja(0, 346, 400, 44, "piedra", svg); caja(0, 346, 400, 5, "piedra4", svg);
    for (let x = 22; x < 400; x += 46) el("path", { d: `M${x} 351L${x - 8} 390`, stroke: col("junta"), "stroke-width": 1.4 }, svg);
    // de dónde salen (el templo y los escalones) y a dónde llegan (el cielo, bajo el texto)
    const bandada = [[134, 120, 34, 150], [160, 120, 78, 120], [188, 120, 262, 122], [106, 191, 30, 206], [214, 191, 330, 144], [72, 265, 96, 168], [246, 265, 372, 120], [150, 120, 230, 160]]
      .map(([x0, y0, x1, y1], i) => {
        const g = el("g", { class: "v-esc-pajaro" }, svg);
        const ala = el("path", { d: "M-12 -4Q-6 -11 0 0Q6 -11 12 -4Q6 -6 0 4Q-6 -6 -12 -4Z", fill: col("oscuro2") }, g);
        el("ellipse", { cy: 1, rx: 3.5, ry: 4.5, fill: col("oscuro2") }, g);
        return { g, ala, x0, y0: y0 - 6, x1, y1, i };
      });
    return (ms) => {
      pon(sol, { cy: 262 - 100 * suave(tramo(ms, 0, 3200)) });
      neblina.forEach((n, i) => pon(n.n, { cx: n.x + Math.sin(ms / 900 + i * 2) * 18 }));
      bandada.forEach((p) => {
        const t = tramo(ms, 1500 + p.i * 170, 2600), s = suave(t), vuela = t > 0 && t < 1, aleteo = Math.cos(ms / 80 + p.i * 1.7);
        pon(p.g, { transform: `translate(${p.x0 + (p.x1 - p.x0) * s} ${p.y0 + (p.y1 - p.y0) * s + Math.sin(Math.PI * t) * 14 + (vuela ? aleteo * 2 : 0)})` });
        pon(p.ala, { transform: t === 0 ? "scale(.45 .5)" : vuela ? `scale(1.15 ${aleteo})` : "scale(1)" });
      });
    };
  }

  /** Salida: de mañana en Campeche; las casas de colores asoman sobre la muralla y ondean los banderines. */
  function murallas(svg) {
    cielo(svg, "v-esc-cielo-campeche", ["manana1", "manana2", "manana3"]);
    const sol = el("circle", { cx: 70, cy: 214, r: 26, fill: col("sol") }, svg);
    [[-6, 196, 62, "rosa"], [56, 178, 56, "amarillo"], [112, 202, 52, "turquesa"], [164, 184, 60, "coral"], [224, 206, 54, "morado"], [278, 180, 64, "naranja"], [342, 194, 64, "turquesa"]]
      .forEach(([x, y, w, color]) => {
        caja(x, y, w, 270 - y, color, svg); caja(x - 1, y - 6, w + 2, 8, "crema", svg);
        [x + 9, x + w - 23].forEach((v) => { caja(v - 2, y + 12, 18, 30, "crema", svg); caja(v, y + 14, 14, 28, "madera", svg); });
      });
    // la muralla, con sus almenas, la puerta y dos garitas
    for (let x = 2; x < 400; x += 28) el("path", { d: `M${x} 263V253L${x + 9} 247L${x + 18} 253V263Z`, fill: col("caliza") }, svg);
    caja(0, 262, 400, 68, "caliza", svg); caja(0, 262, 400, 6, "ocre", svg);
    for (let y = 286; y < 330; y += 20) el("path", { d: `M0 ${y}H400`, stroke: col("junta"), "stroke-width": 1.4 }, svg);
    caja(146, 242, 88, 88, "caliza2", svg); caja(142, 238, 96, 7, "ocre", svg);
    el("path", { d: "M156 239L190 218L224 239Z", fill: col("caliza2"), stroke: col("ocre"), "stroke-width": 3, "stroke-linejoin": "round" }, svg);
    arco(164, 330, 52, 72, "ocre", svg); arco(170, 330, 40, 65, "oscuro", svg);
    [30, 322].forEach((x) => {
      caja(x - 12, 232, 24, 38, "caliza2", svg); caja(x - 15, 268, 30, 6, "ocre", svg); arco(x - 4, 258, 8, 18, "oscuro", svg);
      el("path", { d: `M${x - 15} 233Q${x} 208 ${x + 15} 233Z`, fill: col("ocre") }, svg);
    });
    el("path", { d: "M190 219V158", stroke: col("oscuro"), "stroke-width": 2.6, "stroke-linecap": "round" }, svg);
    const bandera = el("path", { class: "v-esc-bandera-alta", fill: col("rojo") }, svg);
    caja(0, 330, 400, 16, "plaza", svg); caja(0, 330, 400, 4, "plaza2", svg);
    caja(0, 346, 400, 44, "calle", svg);
    for (let x = 8; x < 400; x += 40) caja(x, 376, 22, 4, "crema", svg, { rx: 2 });
    // banderines: dos cordones de triángulos
    const banderines = [];
    [[104, 134], [128, 164]].forEach(([borde, medio], j) => {
      el("path", { d: `M-10 ${borde}Q200 ${medio} 410 ${borde}`, fill: "none", stroke: col("oscuro"), "stroke-width": 1.3 }, svg);
      for (let i = 0; i < 12; i++) {
        const t = (i + 0.5 + j * 0.3) / 12.6, x = -10 + 420 * t, y = borde + 2 * t * (1 - t) * (medio - borde);
        const n = el("path", { class: "v-esc-banderin", d: "M-8 0H8L0 18Z", fill: col(["rojo", "turquesa", "amarillo", "rosa2", "blanco"][(i + j * 2) % 5]) }, svg);
        banderines.push({ n, x, y, i: i + j * 4 });
      }
    });
    return (ms) => {
      pon(sol, { cy: 214 - 80 * suave(tramo(ms, 0, 3200)) });
      const a = Math.sin(ms / 220) * 5, b = Math.cos(ms / 220) * 5;
      pon(bandera, { d: `M191 160Q204 ${160 + a} 216 162T240 ${162 + b}V${180 + b}Q228 ${180 - a} 216 180T191 180Z` });
      banderines.forEach((v) => pon(v.n, { transform: `translate(${v.x} ${v.y}) rotate(${Math.sin(ms / 280 + v.i * 0.9) * 16})` }));
    };
  }

  /** Llegada: atardece en Campeche; el sol se mete en el mar junto al baluarte. */
  function baluarte(svg) {
    cielo(svg, "v-esc-cielo-campeche-tarde", ["noche3", "tarde1", "tarde2", "tarde3", "tarde4"]);
    const sol = el("circle", { class: "v-esc-ocaso", cx: 92, cy: 150, r: 34, fill: col("sol") }, svg);
    caja(0, 240, 400, 150, "mar3", svg);
    const brillos = [[247, 78], [258, 56], [271, 66], [286, 38], [303, 48], [321, 26]].map(([y, w]) => caja(92 - w / 2, y, w, 3, "oro", svg, { rx: 1.5 }));
    // el baluarte: muro inclinado que avanza al mar, con almenas, cañones y su garita
    for (let x = 226; x < 400; x += 32) el("path", { d: `M${x} 233V220L${x + 10} 214L${x + 20} 220V233Z`, fill: col("piedra4") }, svg);
    [250, 282].forEach((x) => caja(x - 4, 224, 20, 6, "oscuro2", svg, { rx: 3 }));
    el("path", { d: "M170 330L196 232H400V330Z", fill: col("piedra4") }, svg);
    el("path", { d: "M170 330L196 232H246L232 330Z", fill: col("piedra5") }, svg);
    el("path", { d: "M232 330L246 232H400V330Z", fill: col("sombra"), opacity: 0.24 }, svg);
    caja(192, 230, 208, 7, "ocre", svg);
    for (let y = 262; y < 330; y += 30) el("path", { d: `M${196 - ((y - 232) / 98) * 26} ${y}H400`, stroke: col("ocre"), "stroke-width": 1.6 }, svg);
    caja(188, 190, 28, 40, "piedra", svg); caja(202, 190, 14, 40, "sombra", svg, { opacity: 0.2 });
    el("path", { d: "M183 230H221L214 240H190Z", fill: col("ocre") }, svg);
    el("path", { d: "M184 191Q202 160 220 191Z", fill: col("ocre") }, svg);
    el("circle", { cx: 202, cy: 172, r: 4, fill: col("oscuro2") }, svg);
    arco(196, 218, 11, 20, "oscuro2", svg);
    const ventana = arco(196, 218, 11, 20, "sol", svg);
    el("path", { d: "M0 330H400V390H0Z", fill: col("piedra6") }, svg); caja(0, 330, 400, 60, "sombra", svg, { opacity: 0.3 });
    caja(0, 346, 400, 44, "calle", svg); caja(0, 346, 400, 5, "piedra4", svg);
    for (let x = 8; x < 400; x += 40) caja(x, 376, 22, 4, "crema", svg, { rx: 2 });
    const gaviotas = [[40, 126, 1], [126, 146, 0.8], [250, 120, 0.7]].map(([x, y, k], i) => {
      const n = el("path", { class: "v-esc-gaviota", d: "M-13 -3Q-6 -10 0 0Q6 -10 13 -3", fill: "none", stroke: col("oscuro2"), "stroke-width": 2.6, "stroke-linecap": "round" }, svg);
      return { n, x, y, k, i };
    });
    return (ms) => {
      const t = tramo(ms, 0, 6400);
      pon(sol, { cy: 150 + 90 * t });
      brillos.forEach((b, i) => pon(b, { opacity: entre((0.25 + 0.75 * t) * (0.7 + 0.3 * Math.sin(ms / 250 + i * 1.8))), transform: `translate(${Math.sin(ms / 480 + i * 1.4) * 8} 0)` }));
      pon(ventana, { opacity: tramo(ms, 4200, 600) });
      gaviotas.forEach((g) => pon(g.n, { transform: `translate(${g.x + ms * 0.006 * g.k} ${g.y + Math.sin(ms / 700 + g.i * 2) * 6}) scale(${g.k} ${g.k * (0.65 + 0.35 * Math.sin(ms / 200 + g.i))})` }));
    };
  }

  /** Llegada: atardecer en Chichén Itzá; la serpiente de luz del equinoccio baja por la escalinata de la pirámide. */
  function chichen(svg) {
    cielo(svg, "v-esc-cielo-chichen", ["tarde1", "tarde2", "tarde3", "tarde4"]);
    const estrellas = [[40, 128], [88, 104], [130, 138], [270, 108], [318, 130], [362, 102], [60, 176]]
      .map(([cx, cy]) => el("circle", { class: "v-esc-estrella", cx, cy, r: 1.8, fill: col("blanco") }, svg));
    const sol = el("circle", { cx: 70, cy: 150, r: 30, fill: col("sol") }, svg);
    el("path", { d: "M0 306Q40 276 78 300Q110 280 140 306H400V390H0Z", fill: col("selva") }, svg);
    el("path", { d: "M268 306Q300 270 332 296Q366 272 400 298V310Z", fill: col("selva") }, svg);
    piramide(svg);
    // triángulos de luz sobre el borde de la escalinata
    const luces = Array.from({ length: 7 }, (_, i) => {
      const y = 152 + i * 23, x = 184 - ((y - 150) / 180) * 22;
      return el("path", { class: "v-esc-luz", d: `M${x} ${y}L${x - 17} ${y + 15}L${x - 2.8} ${y + 23}Z`, fill: col("sol"), stroke: col("oro"), "stroke-width": 1.5, "stroke-linejoin": "round" }, svg);
    });
    el("path", { d: "M0 330H400V390H0Z", fill: col("selva2") }, svg);
    const serpiente = el("g", { class: "v-esc-serpiente" }, svg);
    el("circle", { cx: 150, cy: 326, r: 28, fill: col("oro"), opacity: 0.3 }, serpiente);
    el("path", { d: "M165 316Q143 305 128 320L110 326L128 330L112 340Q140 346 165 333Z", fill: col("oro"), stroke: col("ocre"), "stroke-width": 2, "stroke-linejoin": "round" }, serpiente);
    el("circle", { cx: 140, cy: 320, r: 3.4, fill: col("oscuro2") }, serpiente);
    el("path", { d: "M112 333l-14-4M112 333l-13 6", stroke: col("rojo"), "stroke-width": 2.6, "stroke-linecap": "round" }, serpiente);
    const pinta = (ms) => {
      pon(sol, { cy: 150 + 130 * tramo(ms, 0, 5600) });
      estrellas.forEach((s, i) => pon(s, { opacity: entre(tramo(ms, 2600 + i * 240, 900) * (0.65 + 0.35 * Math.sin(ms / 260 + i))) }));
      luces.forEach((l, i) => pon(l, { opacity: tramo(ms, 2400 + i * 320, 380) }));
      const c = tramo(ms, 4700, 600);
      pon(serpiente, { opacity: c, transform: `translate(150 326) scale(${0.5 + 0.5 * suave(c) + brinco(tramo(ms, 5200, 500)) * 0.5}) translate(-150 -326)` });
    };
    pinta.deja = [118, 165];   // la cabeza de la serpiente, al pie de la escalinata, se ve
    return pinta;
  }

  /** Una palmera: tronco de [x, base] a la copa [cx, cy] y hojas de tamaño `k` que se mecen; devuelve su pinta(ms). */
  function palma(p, x, base, cx, cy, k, hojas, i) {
    el("path", { d: `M${x} ${base}Q${(x + cx) / 2 - 4} ${(base + cy) / 2} ${cx} ${cy}`, fill: "none", stroke: col("madera"), "stroke-width": 8 * k, "stroke-linecap": "round" }, p);
    const copa = el("g", { class: "v-esc-palma" }, p);
    [[1, -35], [-1, -35], [1, 2], [-1, 2], [1, 40], [-1, 40]].forEach(([lado, a], j) =>
      el("path", { d: "M0 0Q22 -24 50 6Q24 -9 0 5Z", fill: col(hojas[j > 1 ? 0 : 1]), transform: `scale(${lado} 1) rotate(${a})` }, copa));
    [[-4, 4], [4, 5]].forEach(([dx, dy]) => el("circle", { cx: dx, cy: dy, r: 3.6, fill: col("oscuro") }, copa));
    return (ms) => pon(copa, { transform: `translate(${cx} ${cy}) rotate(${Math.sin(ms / 520 + i * 2) * 6}) scale(${k})` });
  }

  /** Salida: amanece en Cancún; el sol sale del mar turquesa y las olas llegan suaves a la playa. */
  function playa(svg) {
    cielo(svg, "v-esc-cielo-cancun", ["alba1", "alba2", "alba3", "alba4"]);
    const sol = el("circle", { cx: 126, cy: 252, r: 32, fill: col("sol") }, svg);
    caja(0, 232, 400, 34, "caribe3", svg); caja(0, 262, 400, 30, "caribe2", svg); caja(0, 288, 400, 40, "caribe1", svg);
    // la zona hotelera, a lo lejos
    [[180, 206, 16], [199, 190, 20], [222, 214, 14], [239, 198, 18]].forEach(([x, y, w]) => {
      caja(x, y, w, 234 - y, "crema", svg);
      for (let v = y + 6; v < 228; v += 7) caja(x + 3, v, w - 6, 2.4, "caribe4", svg);
    });
    caja(172, 231, 96, 4, "arena", svg, { rx: 2 });
    const velero = el("g", { class: "v-esc-velero" }, svg);
    el("path", { d: "M0 -30V-4H-17Z", fill: col("blanco") }, velero); el("path", { d: "M3 -23V-4H15Z", fill: col("coral") }, velero);
    el("path", { d: "M-18 0H18L12 7H-12Z", fill: col("madera") }, velero);
    const olas = [0, 1, 2].map(() => el("path", { class: "v-esc-ola", d: "M-40 0Q-15 -7 10 0T60 0T110 0T160 0T210 0T260 0T310 0T360 0T410 0T460 0", fill: "none", stroke: col("blanco"), "stroke-width": 3.5, "stroke-linecap": "round" }, svg));
    el("path", { d: "M0 322Q90 306 196 320T400 312V390H0Z", fill: col("arena") }, svg);
    const espuma = el("path", { d: "M-20 322Q40 311 100 315T200 321T320 315T440 313", fill: "none", stroke: col("blanco"), "stroke-width": 5, "stroke-linecap": "round" }, svg);
    const mece = palma(svg, 24, 340, 46, 186, 1.2, ["hoja", "selva2"], 0);
    caja(0, 346, 400, 44, "plaza2", svg); caja(0, 346, 400, 5, "piedra4", svg);
    for (let x = 22; x < 400; x += 46) el("path", { d: `M${x} 351V390`, stroke: col("junta"), "stroke-width": 1.4 }, svg);
    return (ms) => {
      pon(sol, { cy: 252 - 90 * suave(tramo(ms, 0, 3200)) });
      pon(velero, { transform: `translate(${58 + ms * 0.006} ${256 + Math.sin(ms / 420) * 1.5})` });
      // cada ola nace mar adentro, avanza hacia la arena y se deshace
      olas.forEach((o, i) => {
        const t = (ms / 3200 + i / 3) % 1;
        pon(o, { transform: `translate(${Math.sin(ms / 800 + i * 2) * 14} ${266 + 46 * t})`, opacity: 0.85 * Math.sin(Math.PI * t) });
      });
      pon(espuma, { transform: `translate(${Math.sin(ms / 750) * 10} ${Math.sin(ms / 480) * 3})` });
      mece(ms);
    };
  }

  /** Llegada: de noche en la playa de Cancún; la luna sobre el mar, las palmeras se mecen y se prenden los focos. */
  function palmeras(svg) {
    cielo(svg, "v-esc-cielo-cancun-noche", ["noche1", "noche2", "noche3"]);
    [[26, 112], [82, 134], [206, 108], [268, 128], [352, 106], [382, 150], [112, 104]].forEach(([cx, cy]) => el("circle", { cx, cy, r: 1.6, fill: col("blanco"), opacity: 0.8 }, svg));
    el("circle", { cx: 142, cy: 150, r: 36, fill: col("sol"), opacity: 0.2 }, svg);
    el("circle", { cx: 142, cy: 150, r: 23, fill: col("crema") }, svg);
    [[134, 143, 5], [150, 157, 4], [147, 140, 2.6]].forEach(([cx, cy, r]) => el("circle", { cx, cy, r, fill: col("pluma2") }, svg));
    caja(0, 232, 400, 100, "mar3", svg);
    const brillos = [[240, 62], [251, 40], [263, 52], [277, 30], [292, 44], [307, 24]].map(([y, w]) => caja(142 - w / 2, y, w, 2.8, "pluma2", svg, { rx: 1.4 }));
    const espuma = el("path", { class: "v-esc-ola", d: "M-20 316Q40 308 100 314T220 316T340 312T440 314", fill: "none", stroke: col("blanco"), "stroke-width": 3.5, "stroke-linecap": "round" }, svg);
    const orilla = "M0 320Q100 308 200 322T400 314V390H0Z";
    el("path", { d: orilla, fill: col("arena") }, svg); el("path", { d: orilla, fill: col("sombra"), opacity: 0.38 }, svg);
    const mecen = [[26, 342, 44, 182, 1.15], [250, 336, 232, 196, 0.95], [376, 344, 362, 160, 1.1]]
      .map(([x, base, cx, cy, k], i) => palma(svg, x, base, cx, cy, k, ["selva2", "selva"], i));
    // los focos, en un cable de palmera a palmera
    el("path", { d: "M44 194Q138 252 232 206", fill: "none", stroke: col("oscuro2"), "stroke-width": 1.6 }, svg);
    const focos = Array.from({ length: 9 }, (_, i) => {
      const t = (i + 0.5) / 9, x = 44 + 188 * t, y = 194 * (1 - t) * (1 - t) + 504 * t * (1 - t) + 206 * t * t;
      const g = el("g", { class: "v-esc-foco" }, svg), color = ["sol", "coral", "caribe2", "rosa2"][i % 4];
      el("circle", { cx: x, cy: y + 6, r: 10, fill: col(color), opacity: 0.3 }, g);
      el("circle", { cx: x, cy: y + 6, r: 4.5, fill: col(color) }, g);
      return g;
    });
    caja(0, 346, 400, 44, "calle", svg); caja(0, 346, 400, 5, "piedra4", svg);
    for (let x = 8; x < 400; x += 40) caja(x, 376, 22, 4, "crema", svg, { rx: 2 });
    return (ms) => {
      mecen.forEach((m) => m(ms));
      brillos.forEach((b, i) => pon(b, { opacity: 0.45 + 0.4 * Math.sin(ms / 270 + i * 1.8), transform: `translate(${Math.sin(ms / 520 + i * 1.3) * 7} 0)` }));
      pon(espuma, { transform: `translate(${Math.sin(ms / 750) * 11} ${Math.sin(ms / 480) * 3})` });
      focos.forEach((f, i) => pon(f, { opacity: tramo(ms, 1200 + i * 380, 350) * (0.85 + 0.15 * Math.sin(ms / 230 + i * 2)) }));
    };
  }

  /** La laguna de Bacalar: la selva de la otra orilla y las siete franjas de color (de y = 196 hacia abajo). */
  function laguna(p) {
    el("path", { d: "M0 218V204Q22 190 48 202Q74 188 104 203Q140 194 170 205Q206 190 240 202Q276 192 308 204Q346 188 372 201Q390 196 400 200V218Z", fill: col("selva2") }, p);
    ["caribe5", "caribe4", "mar2", "mar1", "caribe3", "caribe2", "caribe1"].forEach((color, i) => {
      const y = 215 + i * 16, o = i % 2 ? 7 : -7;
      el("path", { d: `M0 ${y}Q100 ${y + o} 200 ${y}T400 ${y}V346H0Z`, fill: col(color) }, p);
    });
  }

  /** Salida: de mañana en Bacalar; el muelle de madera entra a la laguna de siete colores y una garza levanta el vuelo. */
  function garza(svg) {
    cielo(svg, "v-esc-cielo-bacalar", ["manana1", "manana2", "manana3"]);
    const sol = el("circle", { cx: 224, cy: 216, r: 25, fill: col("sol") }, svg);
    laguna(svg);
    const brillos = [[58, 232, 30], [214, 246, 40], [250, 276, 26], [36, 268, 22], [196, 306, 34], [338, 292, 30]].map(([x, y, w]) => caja(x - w / 2, y, w, 2.6, "blanco", svg, { class: "v-esc-reflejo", rx: 1.3 }));
    el("path", { d: "M0 338Q110 328 220 340T400 334V390H0Z", fill: col("arena") }, svg);
    // el muelle: se angosta hacia adentro, con sus tablas y pilotes
    const lado = (u) => [8 + 128 * u, 108 + 62 * u, 346 - 104 * u];
    [0.3, 0.62, 1].forEach((u) => { const [a, b, y] = lado(u); [a, b - 5].forEach((x) => caja(x, y - 12 + 6 * u, 5, 28 - 12 * u, "madera", svg, { rx: 2 })); });
    el("path", { d: "M8 346L136 242H170L108 346Z", fill: col("piedra5") }, svg);
    for (let i = 1; i < 11; i++) { const [a, b, y] = lado(Math.pow(i / 11, 0.85)); el("path", { d: `M${a} ${y}H${b}`, stroke: col("madera"), "stroke-width": 1.8 }, svg); }
    el("path", { d: "M8 346L136 242M108 346L170 242", stroke: col("ocre"), "stroke-width": 3 }, svg);
    const ave = el("g", { class: "v-esc-garza" }, svg);
    const patas = el("path", { d: "M-3 6V20M4 6V20", stroke: col("oscuro2"), "stroke-width": 1.8, "stroke-linecap": "round" }, ave);
    el("ellipse", { rx: 14, ry: 8, fill: col("blanco") }, ave);
    el("path", { d: "M-12 -2L-23 2L-11 5Z", fill: col("pluma2") }, ave);
    el("path", { d: "M9 -3Q20 -8 13 -15Q9 -20 15 -23", fill: "none", stroke: col("blanco"), "stroke-width": 4.5, "stroke-linecap": "round" }, ave);
    el("circle", { cx: 16, cy: -23, r: 4.5, fill: col("blanco") }, ave);
    el("path", { d: "M19 -25L33 -21L19 -20Z", fill: col("naranja") }, ave);
    el("circle", { cx: 17, cy: -24, r: 1.2, fill: col("oscuro2") }, ave);
    const ala = el("path", { d: "M-8 -2Q-8 -28 12 -26Q4 -10 6 -1Z", fill: col("pluma"), stroke: col("pluma2"), "stroke-width": 1.4 }, ave);
    return (ms) => {
      pon(sol, { cy: 216 - 82 * suave(tramo(ms, 0, 3200)) });
      brillos.forEach((b, i) => pon(b, { opacity: 0.4 + 0.4 * Math.sin(ms / 260 + i * 1.7), transform: `translate(${Math.sin(ms / 560 + i) * 7} 0)` }));
      // parada en la punta del muelle y, antes de que arranque el corredor, vuela hacia la otra orilla
      const t = tramo(ms, 3000, 2600), s = suave(t), aleteo = Math.sin(ms / 140);
      pon(ave, { transform: `translate(${154 - 96 * s} ${222 - 74 * s + (t > 0 ? aleteo * 2.5 : 0)}) scale(${t > 0 ? -1 : 1} 1)` });
      pon(patas, { opacity: 1 - entre(t * 4) });
      pon(ala, { transform: t > 0 ? `scale(1.25 ${aleteo * 1.1})` : "scale(.9 .3)" });
    };
  }

  /** Llegada: atardece en Bacalar; la hamaca se mece entre dos palmeras sobre la laguna y salen las luciérnagas. */
  function hamaca(svg) {
    cielo(svg, "v-esc-cielo-bacalar-tarde", ["noche3", "tarde2", "tarde3", "tarde4"]);
    const sol = el("circle", { cx: 138, cy: 166, r: 27, fill: col("sol") }, svg);
    laguna(svg);
    caja(0, 214, 400, 132, "noche2", svg, { opacity: 0.36 });
    const brillos = [[226, 56], [238, 36], [268, 46], [290, 28]].map(([y, w]) => caja(138 - w / 2, y, w, 2.8, "oro", svg, { rx: 1.4 }));
    el("path", { d: "M0 334Q110 322 220 336T400 328V390H0Z", fill: col("selva") }, svg);
    const mecen = [[36, 342, 50, 150], [242, 342, 228, 150]].map(([x, base, cx, cy], i) => palma(svg, x, base, cx, cy, 1.1, ["selva2", "selva"], i));
    const red = el("g", { class: "v-esc-hamaca" }, svg);
    const cuerdas = el("path", { fill: "none", stroke: col("crema"), "stroke-width": 2.2, "stroke-linecap": "round" }, red);
    const tela = el("path", { fill: col("coral"), stroke: col("crema"), "stroke-width": 2.4, "stroke-linejoin": "round" }, red);
    const raya = el("path", { fill: "none", stroke: col("amarillo"), "stroke-width": 4, "stroke-linecap": "round" }, red);
    caja(0, 346, 400, 44, "calle", svg); caja(0, 346, 400, 5, "piedra4", svg);
    for (let x = 8; x < 400; x += 40) caja(x, 376, 22, 4, "crema", svg, { rx: 2 });
    const luciernagas = [[24, 252], [76, 188], [108, 128], [190, 176], [262, 146], [300, 268], [66, 292], [168, 118], [212, 282], [354, 226], [126, 198], [32, 126], [330, 118], [252, 232]]
      .map(([x, y], i) => {
        const g = el("g", { class: "v-esc-luciernaga" }, svg);
        el("circle", { r: 8, fill: col("sol"), opacity: 0.3 }, g); el("circle", { r: 2.6, fill: col("sol") }, g);
        return { g, x, y, i };
      });
    return (ms) => {
      pon(sol, { cy: 166 + 44 * tramo(ms, 0, 6000) });
      mecen.forEach((m) => m(ms));
      brillos.forEach((b, i) => pon(b, { opacity: 0.45 + 0.4 * Math.sin(ms / 280 + i * 1.8), transform: `translate(${Math.sin(ms / 500 + i * 1.3) * 7} 0)` }));
      const d = Math.sin(ms / 560) * 12;
      pon(cuerdas, { d: `M42 206L${68 + d * 0.5} 222M232 206L${206 + d * 0.5} 222` });
      pon(tela, { d: `M${68 + d * 0.5} 222Q${137 + d * 1.5} 286 ${206 + d * 0.5} 222Q${137 + d} 250 ${68 + d * 0.5} 222Z` });
      pon(raya, { d: `M${86 + d * 0.7} 232Q${137 + d * 1.3} 258 ${188 + d * 0.7} 232` });
      luciernagas.forEach((l) => pon(l.g, {
        transform: `translate(${l.x + Math.sin(ms / 640 + l.i * 2.1) * 10} ${l.y + Math.cos(ms / 520 + l.i * 1.4) * 7})`,
        opacity: tramo(ms, 1400 + l.i * 260, 500) * (0.75 + 0.25 * Math.sin(ms / 170 + l.i * 2.7)),
      }));
    };
  }

  ESCENAS.registrar("salida-merida", merida);
  ESCENAS.registrar("llegada-merida", montejo);
  ESCENAS.registrar("salida-progreso", muelle);
  ESCENAS.registrar("llegada-progreso", faro);
  ESCENAS.registrar("salida-izamal", izamal);
  ESCENAS.registrar("llegada-izamal", arcos);
  ESCENAS.registrar("salida-chichen_itza", pajaros);
  ESCENAS.registrar("llegada-chichen_itza", chichen);
  ESCENAS.registrar("salida-campeche", murallas);
  ESCENAS.registrar("llegada-campeche", baluarte);
  ESCENAS.registrar("salida-cancun", playa);
  ESCENAS.registrar("llegada-cancun", palmeras);
  ESCENAS.registrar("salida-bacalar", garza);
  ESCENAS.registrar("llegada-bacalar", hamaca);
})();
