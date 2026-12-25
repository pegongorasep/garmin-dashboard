// The arrival scenes of Baja California (docs/PLAN_VIAJES_EN_ORDEN.md, B4): one per destination (9), registered as `llegada-<place id>`
// (see `registrar` in escenas.js). Simple on purpose: a sky, the place and one thing that moves. The four goals (Cataviña, Santa Rosalía,
// Ciudad Constitución, Los Cabos) add the special touch: golden pennants and fireworks over the scene. Nothing is drawn here for the runners,
// the sign, the stamp or the confetti (the player does that). Everything comes from pinta(ms); colours only with the `--viaje-esc-*`
// variables of tokens.css. Asked for with Tu viaje, after escenas.js; if it does not arrive, the generic scene plays.
(() => {
  const { el, pon, entre, tramo, suave } = ESCENAS.util;
  const col = (name) => "var(--" + "viaje-esc-" + name + ")";
  const WIDTH = 400;
  const GROUND = 346;

  /** A vertical gradient sky from the top down. */
  function sky(svg, id, colors) {
    const gradient = el("linearGradient", { id, x1: 0, y1: 0, x2: 0, y2: 1 }, el("defs", {}, svg));
    colors.forEach((name, i) => el("stop", { offset: i / (colors.length - 1), "stop-color": col(name) }, gradient));
    el("rect", { width: WIDTH, height: 390, fill: `url(#${id})` }, svg);
  }

  const box = (x, y, w, h, color, parent, extra = {}) => el("rect", { x, y, width: w, height: h, fill: col(color), ...extra }, parent);
  const path = (d, color, parent, extra = {}) => el("path", { d, fill: col(color), ...extra }, parent);
  const stroke = (d, color, width, parent) => el("path", { d, fill: "none", stroke: col(color), "stroke-width": width, "stroke-linecap": "round" }, parent);

  /** The sun, going down (or up) with the time of the scene; returns its draw function. */
  function sun(svg, x, from, to, color = "sol") {
    const disc = el("circle", { cx: x, cy: from, r: 26, fill: col(color) }, svg);
    return (ms) => pon(disc, { cy: from + (to - from) * suave(tramo(ms, 0, 6000)) });
  }

  /** The road at the bottom of every scene, where the runners stand. */
  function road(svg) {
    box(0, GROUND, WIDTH, 44, "calle", svg);
    box(0, GROUND, WIDTH, 5, "piedra4", svg);
    for (let x = 8; x < WIDTH; x += 40) box(x, 376, 22, 4, "crema", svg, { rx: 2 });
  }

  /** Low desert hills behind the place. */
  function hills(svg, color, base, tops) {
    const points = tops.map(([x, y]) => `L${x} ${y}`).join("");
    path(`M0 ${base}${points}L${WIDTH} ${base}V${GROUND}H0Z`, color, svg);
  }

  /** A little cloud that drifts slowly. */
  function clouds(svg, list) {
    const drawn = list.map(([x, y, k], i) => {
      const group = el("g", {}, svg);
      [[-16, 4, 17, 9], [3, -4, 20, 13], [24, 5, 14, 8]].forEach(([cx, cy, rx, ry]) => el("ellipse", { cx, cy, rx, ry, fill: col("blanco"), opacity: 0.85 }, group));
      return { group, x, y, k, speed: 0.003 + i * 0.0015 };
    });
    return (ms) => drawn.forEach((c) => pon(c.group, { transform: `translate(${(c.x + ms * c.speed) % 460 - 30} ${c.y}) scale(${c.k})` }));
  }

  /** Seagulls or birds crossing, drawn as two strokes. */
  function birds(svg, list) {
    const drawn = list.map(([x, y]) => ({ g: stroke("M-7 0Q-3.5 -5 0 0Q3.5 -5 7 0", "oscuro", 1.8, svg), x, y }));
    return (ms) => drawn.forEach((b, i) => pon(b.g, { transform: `translate(${(b.x + ms * (0.02 + i * 0.006)) % 440 - 20} ${b.y + Math.sin(ms / 400 + i) * 5})` }));
  }

  // ── The nine places ──

  /** Ensenada: La Bufadora, the blowhole that shoots seawater up. */
  function ensenada(svg) {
    sky(svg, "v-esc-bc-ensenada", ["manana1", "manana2", "manana3"]);
    const moveSun = sun(svg, 300, 230, 120);
    const moveClouds = clouds(svg, [[40, 120, 1], [230, 90, 0.8]]);
    box(0, 250, WIDTH, 100, "mar2", svg);
    stroke("M0 262Q50 254 100 262T200 262T300 262T400 262", "mar1", 2, svg);
    path("M0 346V270Q60 262 110 278Q150 262 196 290L228 346Z", "piedra3", svg);
    path("M118 282Q150 266 196 292L186 300Q150 282 118 290Z", "piedra5", svg);
    const jets = [0, 1, 2].map((i) => el("path", { d: "", fill: "none", stroke: col("blanco"), "stroke-width": 5 - i, "stroke-linecap": "round", opacity: 0.9 }, svg));
    path("M196 290Q212 302 240 296Q262 292 280 300L300 346H196Z", "piedra4", svg);
    road(svg);
    return (ms) => {
      moveSun(ms);
      moveClouds(ms);
      const lift = Math.max(0, Math.sin(ms / 620));
      jets.forEach((j, i) => {
        const height = 30 + lift * 62 - i * 9;
        const sway = (i - 1) * 7 * lift;
        pon(j, { d: `M${158 + i * 3} 284Q${158 + i * 3 + sway} ${284 - height * 0.6} ${158 + i * 3 + sway * 1.6} ${284 - height}`, opacity: 0.35 + 0.6 * lift });
      });
    };
  }

  /** San Quintín: oyster beds in the bay at low tide, rows of posts with their ropes. */
  function sanQuintin(svg) {
    sky(svg, "v-esc-bc-quintin", ["tarde1", "tarde2", "tarde3"]);
    const moveSun = sun(svg, 120, 190, 245, "naranja");
    const moveBirds = birds(svg, [[40, 120], [210, 96], [330, 140]]);
    box(0, 230, WIDTH, 120, "mar3", svg);
    const ripples = [250, 268, 290, 314].map((y, i) => stroke(`M0 ${y}Q100 ${y - 5} 200 ${y}T400 ${y}`, "mar1", 1.6 + i * 0.3, svg));
    for (let row = 0; row < 3; row++) {
      for (let k = 0; k < 6; k++) box(38 + k * 62 + row * 14, 264 + row * 22, 4, 18 + row * 4, "madera", svg, { rx: 1.5 });
      stroke(`M${38 + row * 14} ${272 + row * 22}H${400 + row * 14}`, "crema", 1.3, svg);
    }
    path("M270 336Q300 306 338 336Z", "crema", svg, { stroke: col("ocre"), "stroke-width": 2 });
    stroke("M304 334V316M290 334L296 320M318 334L312 320", "ocre", 1.6, svg);
    box(0, 336, WIDTH, 10, "arena", svg);
    road(svg);
    return (ms) => {
      moveSun(ms);
      moveBirds(ms);
      ripples.forEach((r, i) => pon(r, { transform: `translate(${Math.sin(ms / 700 + i) * 6} 0)` }));
    };
  }

  /** A boojum tree (cirio): a tall green cone with short arms. */
  function cirio(svg, x, base, height, sway) {
    const g = el("g", {}, svg);
    path(`M${x - 6} ${base}Q${x - 5} ${base - height * 0.5} ${x} ${base - height}Q${x + 3} ${base - height * 0.5} ${x + 4} ${base}Z`, "selva", g, { stroke: col("oscuro"), "stroke-width": 1.4 });
    for (let k = 1; k <= 6; k++) {
      const y = base - height * (k / 7.5);
      const side = k % 2 ? 1 : -1;
      stroke(`M${x - 1 * side} ${y}l${side * (12 - k)} ${-5}`, "selva2", 2.4, g);
    }
    el("circle", { cx: x, cy: base - height - 3, r: 3.5, fill: col("amarillo") }, g);
    return (ms) => pon(g, { transform: `rotate(${Math.sin(ms / 900 + sway) * 1.4} ${x} ${base})` });
  }

  /** Cataviña (goal): the cirios and the round boulders at sunset. */
  function catavina(svg) {
    sky(svg, "v-esc-bc-catavina", ["tarde3", "tarde2", "naranja"]);
    const moveSun = sun(svg, 90, 210, 262, "oro");
    hills(svg, "ocre", 300, [[60, 270], [150, 292], [260, 262], [340, 288], [400, 272]]);
    [[40, 330, 38], [118, 336, 30], [300, 332, 44], [372, 338, 28]].forEach(([x, y, r]) => {
      el("ellipse", { cx: x, cy: y, rx: r, ry: r * 0.72, fill: col("piedra5"), stroke: col("piedra3"), "stroke-width": 2 }, svg);
      el("ellipse", { cx: x - r * 0.3, cy: y - r * 0.28, rx: r * 0.32, ry: r * 0.2, fill: col("piedra6"), opacity: 0.55 }, svg);
    });
    box(0, 336, WIDTH, 10, "arena", svg);
    const moves = [[210, 340, 100, 0], [168, 340, 70, 1.5], [252, 340, 82, 3], [336, 340, 56, 4.5]].map(([x, base, h, s]) => cirio(svg, x, base, h, s));
    road(svg);
    return (ms) => {
      moveSun(ms);
      moves.forEach((m) => m(ms));
    };
  }

  /** Guerrero Negro: a gray whale lifts its tail in the lagoon and blows. */
  function guerreroNegro(svg) {
    sky(svg, "v-esc-bc-guerrero", ["manana1", "manana2", "manana3"]);
    const moveSun = sun(svg, 320, 200, 110);
    const moveClouds = clouds(svg, [[30, 110, 1.1], [200, 80, 0.8]]);
    box(0, 236, WIDTH, 112, "mar2", svg);
    box(0, 236, WIDTH, 4, "mar1", svg);
    path("M0 346V324Q90 310 170 328Q250 312 400 326V346Z", "arena", svg);
    const whale = el("g", {}, svg);
    path("M-46 20Q-40-18 4-16Q40-14 54 8Q64-6 76-8Q76 14 56 24Q12 36-46 20Z", "piedra3", whale, { stroke: col("oscuro"), "stroke-width": 2, "stroke-linejoin": "round" });
    el("circle", { cx: -28, cy: 2, r: 2.6, fill: col("blanco") }, whale);
    stroke("M-44 14Q-20 20 20 16", "piedra5", 2, whale);
    const spout = el("path", { d: "", fill: "none", stroke: col("blanco"), "stroke-width": 3.5, "stroke-linecap": "round" }, svg);
    box(0, 280, WIDTH, 70, "mar3", svg, { opacity: 0.55 });
    road(svg);
    return (ms) => {
      moveSun(ms);
      moveClouds(ms);
      const rise = suave(tramo(ms, 600, 2200));
      pon(whale, { transform: `translate(210 ${300 - 40 * rise + Math.sin(ms / 500) * 3}) rotate(${-8 * rise})` });
      const puff = Math.max(0, Math.sin(ms / 900));
      const height = 14 + 36 * puff;
      pon(spout, { d: `M188 ${272 - 40 * rise}Q184 ${262 - height - 40 * rise} 176 ${256 - height - 40 * rise}M188 ${272 - 40 * rise}Q192 ${262 - height - 40 * rise} 200 ${256 - height - 40 * rise}`, opacity: puff });
    };
  }

  /** Santa Rosalía (goal): the iron church, with its bell and cross. */
  function santaRosalia(svg) {
    sky(svg, "v-esc-bc-rosalia", ["tarde4", "tarde3", "tarde2"]);
    const moveSun = sun(svg, 330, 200, 255, "oro");
    const moveBirds = birds(svg, [[60, 110], [300, 90]]);
    hills(svg, "ocre", 296, [[90, 262], [200, 286], [310, 258], [400, 280]]);
    box(112, 224, 176, 122, "piedra4", svg, { stroke: col("oscuro"), "stroke-width": 2.4 });
    path("M104 226L200 170L296 226Z", "piedra3", svg, { stroke: col("oscuro"), "stroke-width": 2.4, "stroke-linejoin": "round" });
    box(178, 138, 44, 40, "piedra4", svg, { stroke: col("oscuro"), "stroke-width": 2.4 });
    path("M174 140L200 112L226 140Z", "piedra3", svg, { stroke: col("oscuro"), "stroke-width": 2.4, "stroke-linejoin": "round" });
    stroke("M200 112V92M192 100H208", "oscuro", 2.6, svg);
    path("M190 178V152Q200 140 210 152V178Z", "oscuro", svg);
    const bell = path("M-4 0Q-4-8 0-9Q4-8 4 0Z", "oro", svg);
    [[132, 286], [170, 286], [230, 286], [268, 286]].forEach(([x, y]) => path(`M${x - 9} ${y + 60}V${y - 8}Q${x} ${y - 24} ${x + 9} ${y - 8}V${y + 60}Z`, "oscuro2", svg));
    for (let x = 118; x < 286; x += 12) stroke(`M${x} 232V246`, "piedra5", 1.2, svg);
    path("M184 346V300Q200 280 216 300V346Z", "rojo2", svg, { stroke: col("oscuro"), "stroke-width": 2 });
    road(svg);
    return (ms) => {
      moveSun(ms);
      moveBirds(ms);
      pon(bell, { transform: `translate(200 160) rotate(${Math.sin(ms / 260) * 14})` });
    };
  }

  /** Loreto: the mission, with its bell tower and the sea behind it. */
  function loreto(svg) {
    sky(svg, "v-esc-bc-loreto", ["manana1", "manana2", "alba3"]);
    const moveSun = sun(svg, 70, 230, 118);
    const moveClouds = clouds(svg, [[200, 100, 1], [330, 140, 0.7]]);
    box(0, 262, WIDTH, 84, "mar2", svg);
    stroke("M0 270Q100 262 200 270T400 270", "mar1", 2, svg);
    box(100, 232, 150, 114, "crema", svg, { stroke: col("ocre"), "stroke-width": 2.4 });
    path("M92 234L175 196L258 234Z", "rojo", svg, { stroke: col("ocre"), "stroke-width": 2.4, "stroke-linejoin": "round" });
    box(236, 150, 56, 196, "crema", svg, { stroke: col("ocre"), "stroke-width": 2.4 });
    path("M230 152L264 118L298 152Z", "rojo", svg, { stroke: col("ocre"), "stroke-width": 2.4, "stroke-linejoin": "round" });
    path("M250 196V176Q264 160 278 176V196Z", "oscuro", svg);
    const bell = path("M-5 0Q-5-9 0-11Q5-9 5 0Z", "oro", svg);
    [[128, 236], [180, 236]].forEach(([x, y]) => path(`M${x} ${y + 110}V${y + 28}Q${x + 14} ${y + 6} ${x + 28} ${y + 28}V${y + 110}Z`, "oscuro", svg));
    path("M52 346V300Q52 282 64 282Q76 282 76 300V346Z", "selva", svg);
    stroke("M64 282V270", "selva2", 2, svg);
    road(svg);
    return (ms) => {
      moveSun(ms);
      moveClouds(ms);
      pon(bell, { transform: `translate(264 186) rotate(${Math.sin(ms / 240) * 16})` });
    };
  }

  /** Ciudad Constitución (goal): fields in rows under the sun, with a little windmill. */
  function ciudadConstitucion(svg) {
    sky(svg, "v-esc-bc-constitucion", ["manana1", "manana2", "manana3"]);
    const moveSun = sun(svg, 90, 240, 110);
    const moveClouds = clouds(svg, [[170, 100, 1], [320, 130, 0.8]]);
    box(0, 270, WIDTH, 76, "selva2", svg);
    for (let row = 0; row < 7; row++) {
      const y = 276 + row * 10;
      stroke(`M${-40 + row * 6} ${y}L${400} ${y - 6}`, row % 2 ? "selva" : "hoja", 3.4, svg);
    }
    stroke("M286 346V232", "piedra5", 4, svg);
    const blades = el("g", {}, svg);
    [0, 90, 180, 270].forEach((angle) => path("M0 0L-4-26L4-26Z", "blanco", blades, { transform: `rotate(${angle})`, stroke: col("piedra5"), "stroke-width": 1 }));
    el("circle", { cx: 0, cy: 0, r: 3.4, fill: col("oscuro") }, blades);
    road(svg);
    return (ms) => {
      moveSun(ms);
      moveClouds(ms);
      pon(blades, { transform: `translate(286 232) rotate(${ms / 8})` });
    };
  }

  /** La Paz: a sailboat on the bay by the seafront at dusk. */
  function laPaz(svg) {
    sky(svg, "v-esc-bc-lapaz", ["noche3", "tarde2", "tarde3", "tarde4"]);
    const moveSun = sun(svg, 120, 190, 256, "naranja");
    box(0, 252, WIDTH, 96, "mar2", svg);
    const glints = [[96, 262, 34], [120, 276, 48], [86, 292, 28]].map(([x, y, w]) => box(x - w / 2, y, w, 2.6, "oro", svg, { rx: 1.3 }));
    const boat = el("g", {}, svg);
    path("M-2-62V4H-46Z", "blanco", boat, { stroke: col("piedra5"), "stroke-width": 1.4, "stroke-linejoin": "round" });
    path("M4-50V4H34Z", "coral", boat, { stroke: col("piedra5"), "stroke-width": 1.4, "stroke-linejoin": "round" });
    path("M-52 8H42L32 24H-42Z", "madera", boat, { stroke: col("oscuro"), "stroke-width": 1.6 });
    for (let k = 0; k < 6; k++) path(`M${28 + k * 54} 346V316l8-6l8 6V346Z`, "crema", svg, { stroke: col("ocre"), "stroke-width": 1.2 });
    box(0, 336, WIDTH, 10, "plaza", svg);
    [[30, 330], [350, 330]].forEach(([x, y]) => {
      stroke(`M${x} ${y}V${y - 38}`, "madera", 3.6, svg);
      stroke(`M${x} ${y - 38}Q${x - 18} ${y - 44} ${x - 24} ${y - 28}M${x} ${y - 38}Q${x + 18} ${y - 44} ${x + 24} ${y - 28}`, "selva", 3, svg);
    });
    road(svg);
    return (ms) => {
      moveSun(ms);
      glints.forEach((g, i) => pon(g, { opacity: 0.4 + 0.4 * Math.sin(ms / 300 + i * 1.7), transform: `translate(${Math.sin(ms / 500 + i) * 6} 0)` }));
      pon(boat, { transform: `translate(${220 + Math.sin(ms / 1100) * 4} ${262 + Math.sin(ms / 700) * 3}) rotate(${Math.sin(ms / 900) * 2})` });
    };
  }

  /** Los Cabos (goal): El Arco, the rock arch where the Pacific meets the Gulf. */
  function losCabos(svg) {
    sky(svg, "v-esc-bc-cabos", ["tarde3", "tarde2", "naranja", "oro"]);
    const moveSun = sun(svg, 200, 214, 258, "sol");
    box(0, 252, WIDTH, 96, "mar1", svg);
    const waves = [262, 280, 304, 326].map((y, i) => stroke(`M0 ${y}Q50 ${y - 6} 100 ${y}T200 ${y}T300 ${y}T400 ${y}`, "mar3", 2 + i * 0.4, svg));
    path("M120 346Q112 226 168 214Q196 208 214 222Q232 206 258 226Q288 262 280 346H252Q256 270 232 252Q214 240 200 262Q192 300 196 346Z", "piedra3", svg, {
      stroke: col("oscuro"), "stroke-width": 2.4, "stroke-linejoin": "round" });
    path("M120 346Q116 252 160 232Q146 270 150 346Z", "piedra5", svg);
    box(0, 336, WIDTH, 10, "arena", svg);
    road(svg);
    return (ms) => {
      moveSun(ms);
      waves.forEach((w, i) => pon(w, { transform: `translate(${Math.sin(ms / 800 + i * 1.3) * 10} 0)` }));
    };
  }

  // ── The special touch of a goal: golden pennants over the top and fireworks ──
  const SPARK_COLORS = ["oro", "coral", "turquesa", "blanco", "naranja"];

  /** The same scene plus pennants and fireworks; returns a background with the same contract as any other. */
  function asGoal(scene, id) {
    return (svg, options) => {
      const move = scene(svg, options);
      const pennants = [];
      for (let k = 0; k < 11; k++) {
        const group = el("g", {}, svg);
        path("M-9 0H9V16L0 11L-9 16Z", SPARK_COLORS[k % 3 === 2 ? 4 : k % 2 ? 0 : 1], group, { stroke: col("oscuro"), "stroke-width": 0.8 });
        pennants.push({ group, x: 6 + k * 39, y: 112 + 14 * Math.sin((k / 10) * Math.PI) });
      }
      stroke("M0 110Q200 150 400 110", "oscuro", 1.3, svg);
      const bursts = [[88, 186, 700], [318, 170, 1700], [200, 190, 2700], [100, 230, 3900], [300, 226, 4700]].map(([x, y, start]) => ({
        x, y, start, rays: Array.from({ length: 12 }, (_, k) => el("path", { d: "", stroke: col(SPARK_COLORS[(k + start) % 5]), "stroke-width": 3.4, "stroke-linecap": "round", fill: "none" }, svg)) }));
      return (ms) => {
        move(ms);
        pennants.forEach((p, i) => pon(p.group, { transform: `translate(${p.x} ${p.y}) rotate(${Math.sin(ms / 300 + i) * 8})` }));
        bursts.forEach((b) => {
          const t = tramo(ms, b.start, 1500);
          b.rays.forEach((r, k) => {
            const angle = (k / b.rays.length) * Math.PI * 2;
            const near = 8 + 50 * suave(t);   // a goal's fireworks are big: they open over half the sky
            const far = near + 16 * (1 - t);
            pon(r, { d: t > 0 && t < 1 ? `M${b.x + Math.cos(angle) * near} ${b.y + Math.sin(angle) * near}L${b.x + Math.cos(angle) * far} ${b.y + Math.sin(angle) * far}` : "", opacity: entre(1.4 - t) });
          });
        });
      };
    };
  }

  const SCENES = { ensenada, san_quintin: sanQuintin, catavina: asGoal(catavina), guerrero_negro: guerreroNegro, santa_rosalia: asGoal(santaRosalia),
    loreto, ciudad_constitucion: asGoal(ciudadConstitucion), la_paz: laPaz, los_cabos: asGoal(losCabos) };
  Object.keys(SCENES).forEach((place) => ESCENAS.registrar(`llegada-${place}`, SCENES[place]));
})();
