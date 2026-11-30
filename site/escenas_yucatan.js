// Los fondos propios de las escenas de Yucatán (ver `registrar` en escenas.js): Mérida, Progreso, la salida de Izamal y la llegada a Chichén
// Itzá (salida = de mañana; llegada = de tarde o de noche), acomodados a las zonas que el reproductor necesita libres. Aquí no van corredores,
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
    const banderas = [];
    [[118, 150, 0], [92, 114, 1]].forEach(([borde, medio, j]) => {
      el("path", { d: `M-10 ${borde}Q200 ${medio} 410 ${borde}`, fill: "none", stroke: col("oscuro"), "stroke-width": 1.3 }, svg);
      for (let i = 0; i < 14; i++) {
        const t = (i + 0.5 + j * 0.2) / 14.5, x = -10 + 420 * t, y = borde + 2 * t * (1 - t) * (medio - borde);
        const g = el("g", { class: "v-esc-bandera" }, svg);
        el("path", { d: "M-9 0H9V15L6 12L3 16L0 12L-3 16L-6 12L-9 15Z", fill: col(["rojo", "amarillo", "turquesa", "rosa2", "morado"][(i + j * 2) % 5]) }, g);
        el("path", { d: "M0 3L3 6L0 9L-3 6Z", fill: col("blanco"), opacity: 0.75 }, g);
        banderas.push({ g, x, y, i: i + j * 5 });
      }
    });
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
      banderas.forEach((b) => pon(b.g, { transform: `translate(${b.x} ${b.y}) rotate(${Math.sin(ms / 330 + b.i * 0.8) * 9}) skewX(${Math.sin(ms / 260 + b.i) * 7})` }));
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
    // la iglesia, con su espadaña
    caja(128, 152, 124, 88, "amarillo", svg);
    el("path", { d: "M142 153V134H160V122H174Q190 106 206 122H220V134H238V153Z", fill: col("amarillo"), stroke: col("crema"), "stroke-width": 3, "stroke-linejoin": "round" }, svg);
    [[146, 150], [165, 142], [183, 138], [201, 142], [220, 150]].forEach(([x, y]) => arco(x, y, 14, 19, "oscuro", svg));
    el("path", { d: "M190 114V102M185 106H195", stroke: col("oscuro"), "stroke-width": 2.4, "stroke-linecap": "round" }, svg);
    caja(124, 153, 132, 5, "crema", svg);
    el("circle", { cx: 190, cy: 179, r: 11, fill: col("madera"), stroke: col("crema"), "stroke-width": 3 }, svg);
    arco(168, 232, 44, 36, "crema", svg); arco(173, 232, 34, 30, "madera", svg);
    // los arcos del atrio
    caja(0, 232, 400, 68, "amarillo", svg); caja(0, 228, 400, 7, "crema", svg);
    for (let x = 6; x < 400; x += 22) el("path", { d: `M${x} 229L${x + 5} 218L${x + 10} 229Z`, fill: col("crema") }, svg);
    for (let x = 4; x < 400; x += 36) { arco(x, 300, 28, 54, "crema", svg); arco(x + 4, 300, 20, 49, "ocre", svg); }
    caja(0, 300, 400, 10, "ocre", svg);
    // la plaza y la calle
    caja(0, 310, 400, 80, "plaza", svg); caja(0, 310, 400, 4, "plaza2", svg);
    el("path", { d: "M0 325H400", stroke: col("junta"), "stroke-width": 1.4 }, svg);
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
      const t = tramo(ms, 0, 6400), x = 342 - 272 * t, anda = t < 1 ? 1 : 0;
      pon(calesa, { transform: `translate(${x} ${340 - anda * Math.abs(Math.sin(ms / 130)) * 1.5})` });
      patas.forEach((p, i) => pon(p.n, { transform: `translate(${p.x} -19) rotate(${anda * Math.sin(ms / 130 + (i % 2) * Math.PI + (i > 1 ? 1 : 0)) * 22})` }));
      ruedas.forEach((r) => pon(r.g, { transform: `translate(${r.x} ${r.y}) rotate(${((x - 342) / r.r) * (180 / Math.PI)})` }));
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
    const piramide = el("g", {}, svg);
    for (let i = 0; i < 9; i++) {
      const abajo = 330 - i * 20, medio = 150 - i * 12.5, arriba = medio - 7;
      el("path", { d: `M${200 - medio} ${abajo}L${200 - arriba} ${abajo - 20}H${200 + arriba}L${200 + medio} ${abajo}Z`, fill: col(i % 2 ? "caliza" : "piedra5") }, piramide);
      el("path", { d: `M200 ${abajo}V${abajo - 20}H${200 + arriba}L${200 + medio} ${abajo}Z`, fill: col("sombra"), opacity: 0.22 }, piramide);
    }
    el("path", { d: "M162 150V112H238V150Z", fill: col("caliza") }, piramide);
    el("path", { d: "M154 112H246L238 100H162Z", fill: col("ocre") }, piramide);
    el("path", { d: "M188 150V124H212V150Z", fill: col("oscuro2") }, piramide);
    el("path", { d: "M184 150H216L238 330H162Z", fill: col("caliza2") }, piramide);
    for (let y = 158; y < 330; y += 9) { const m = 16 + ((y - 150) / 180) * 22; el("path", { d: `M${200 - m} ${y}H${200 + m}`, stroke: col("ocre"), "stroke-width": 1.6 }, piramide); }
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

  ESCENAS.registrar("salida-merida", merida);
  ESCENAS.registrar("llegada-merida", montejo);
  ESCENAS.registrar("salida-progreso", muelle);
  ESCENAS.registrar("llegada-progreso", faro);
  ESCENAS.registrar("salida-izamal", izamal);
  ESCENAS.registrar("llegada-chichen_itza", chichen);
})();
