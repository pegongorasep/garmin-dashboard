// Los fondos propios de las escenas de Yucatán (ver `registrar` en escenas.js): la salida de Mérida y la llegada a Chichén Itzá, como en la
// muestra aprobada (docs/muestras/viaje2_pagina.html), acomodados a las zonas que el reproductor necesita libres. Aquí no van corredores,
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

  /** Salida: amanece en la Plaza Grande de Mérida (catedral, casonas, flamboyán, papel picado y palomas que vuelan al arrancar). */
  function merida(svg) {
    cielo(svg, "v-esc-cielo-merida", ["alba1", "alba2", "alba3", "alba4"]);
    const sol = el("circle", { cx: 322, cy: 232, r: 34, fill: col("sol") }, svg);
    const ciudad = el("g", {}, svg);
    const caja = (x, y, w, h, color, p, extra = {}) => el("rect", { x, y, width: w, height: h, fill: col(color), ...extra }, p);
    const arco = (x, base, w, h, color, p) => el("path", { d: `M${x} ${base}V${base - h + w / 2}A${w / 2} ${w / 2} 0 0 1 ${x + w} ${base - h + w / 2}V${base}Z`, fill: col(color) }, p);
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
  ESCENAS.registrar("llegada-chichen_itza", chichen);
})();
