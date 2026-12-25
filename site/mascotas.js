// The pets (docs/PLAN_BAILES.md B4/B5): eight companions, two per zone (flamenco, iguana | vaca, bici | perrito, burro | correcaminos, zorrito), ported from the approved sample
// docs/muestras/bailes_y_companeros.html. Pure drawing + a small animation; no data. Colors only from tokens.css (`--mascota-*`, `--viaje-mono-halo`).
//   MASCOTAS.dibujar(svgPadre, id, {x, y, k, lado}) -> {g, id, datos, coloca(x, y, k, lado), paso(ms, modo, u)}
//     `x, y` = where the pet's feet stand (svg units, the same scale as `CORREDOR.monito`), `k` = scale, `lado` = 1 faces right, -1 faces left.
//     `paso(ms, modo, u)` draws one frame: `ms` = any increasing clock (performance.now()); `modo` = "quieto" (paused mid-stride, no motion), "corre" (trot beside
//     the monito), "festeja" (the celebration, looping; `u` 0..1 forces its progress) or "ciclo" (the sample: trot 3.5 s, then celebrate).
//   MASCOTAS.LISTA[id] = {zona, mx, cx, walk?, vel?}: the sample's layout beside a monito (monito at x = mx, pet at x = cx; the bike is walked, not ridden).
//   MASCOTAS.pareja(svgPadre, id, quien, {x, y, k}) -> {mono, mascota, paso(ms, modo), coloca(x, y, k)}: the pet with the real monito (CORREDOR.monito) beside it.
// Loaded after corredor.js (lazily, `dif-mascotas-js`).
const MASCOTAS = (() => {
  const HALO = "var(--viaje-mono-halo)";
  const el = (tag, at = {}, padre) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const k in at) n.setAttribute(k, at[k]);
    if (padre) padre.appendChild(n);
    return n;
  };
  const mas = (p, a, l) => [p[0] + Math.sin(a) * l, p[1] + Math.cos(a) * l];
  const pt = (p) => p[0].toFixed(1) + " " + p[1].toFixed(1);
  const trazo = (padre, color, ancho, cap = "round") => el("path", { fill: "none", stroke: color, "stroke-width": ancho, "stroke-linecap": cap, "stroke-linejoin": "round" }, padre);
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const lerpP = (p, q, t) => [lerp(p[0], q[0], t), lerp(p[1], q[1], t)];
  const smooth = (a, b, t) => { const u = clamp((t - a) / (b - a), 0, 1); return u * u * (3 - 2 * u); };
  const lerpH = (A, B, t) => ({ cadera: lerpP(A.cadera, B.cadera, t), hombro: lerpP(A.hombro, B.hombro, t),
    lados: A.lados.map((s, i) => { const b = B.lados[i]; return { rodilla: lerpP(s.rodilla, b.rodilla, t), pie: lerpP(s.pie, b.pie, t), codo: lerpP(s.codo, b.codo, t), mano: lerpP(s.mano, b.mano, t) }; }) });
  const MM = () => CORREDOR.datos.CUERPOS.monito.M;

  // Companion drawing helpers: flat fills, round strokes, white halo like the monito
  const sh = (padre, tag, at) => el(tag, { stroke: HALO, "stroke-width": 1.2, "stroke-linejoin": "round", ...at }, padre);
  // A limb: halo stroke under a colour stroke; returns a setter taking a list of points.
  function pata(padre, col, w, halo = HALO, hw = 1.1) {
    const h = trazo(padre, halo, w + 2 * hw), c = trazo(padre, col, w);
    return (pts) => { const d = "M" + pts.map(pt).join("L"); h.setAttribute("d", d); c.setAttribute("d", d); };
  }
  const legPts = (hip, ang, bend, len) => { const k = mas(hip, ang, len); return [hip, k, mas(k, ang - bend, len)]; };
  const lerpL = (A, B, t) => A.map((p, i) => lerpP(p, B[i], t));
  const flexBend = (ph) => Math.max(0, Math.cos(ph)) * 1.0 + 0.1;
  let uid = 0;

  // ── Flamingo: long thin legs, neck bobbing; celebration = wings open + stands on one leg ──
  function flamenco(padre) {
    const g = el("g", {}, padre), body = el("g", {}, g), ROSA = "var(--mascota-rosa)", OSC = "var(--mascota-rosa-osc)";
    const wingB = sh(body, "path", { fill: OSC });
    const legB = pata(body, "var(--mascota-rosa-pata)", 1.7), legF = pata(body, "var(--mascota-rosa-pata2)", 1.7);
    sh(body, "path", { d: "M-6 -18L-13 -14L-6 -12Z", fill: OSC });
    sh(body, "ellipse", { cx: 0, cy: -17, rx: 7.5, ry: 4.6, fill: ROSA });
    const wingF = sh(body, "path", { fill: "var(--mascota-rosa-ala)", "stroke-width": 0.9 });
    const nh = trazo(body, HALO, 2.8 + 2.4), nc = trazo(body, ROSA, 2.8);
    const head = sh(body, "circle", { r: 2.4, fill: ROSA }), beak = sh(body, "path", { fill: "var(--mascota-rosa-pico)", "stroke-width": 0.9 });
    const tip = el("path", { fill: "var(--mascota-tinta)" }, body), eye = el("circle", { r: 0.6, fill: "var(--mascota-tinta)" }, body);
    const wing = (open, a, b) => { const t = lerpP(a, b, open); return `M2 -19Q${(t[0] + 4) / 2} ${t[1] - 3} ${pt(t)}Q-3 -14 2 -15Z`; };
    function pose(ph, c, u) {
      const run = 1 - c, hipB = [-1.5, -14], hipF = [2, -14];
      const rb = legPts(hipB, Math.sin(ph + Math.PI) * 0.65, flexBend(ph + Math.PI), 7), rf = legPts(hipF, Math.sin(ph) * 0.65, flexBend(ph), 7);
      const stand = [hipB, [hipB[0], -7], [hipB[0], 0]], tuck = [hipF, [hipF[0] + 3.5, -9], [hipF[0] + 0.5, -7.5]];
      legB(lerpL(rb, stand, c)); legF(lerpL(rf, tuck, c));
      body.setAttribute("transform", `translate(0 ${(-Math.abs(Math.sin(ph)) * 0.9 * run).toFixed(2)})`);
      const w = c * (0.8 + 0.2 * Math.sin(u * 28));
      wingB.setAttribute("d", wing(w, [-8, -15.5], [-12, -31]));
      wingF.setAttribute("d", wing(w, [-8, -15.5], [9, -30]));
      const hx = 8 + 1.6 * Math.sin(ph + 0.5) * run, hy = -30 + Math.cos(ph * 2) * run - 2 * c;
      const nd = `M4 -18C10 -20 3 -25 ${(hx - 1).toFixed(1)} ${(hy + 2).toFixed(1)}`;
      nh.setAttribute("d", nd); nc.setAttribute("d", nd);
      head.setAttribute("cx", hx); head.setAttribute("cy", hy);
      beak.setAttribute("d", `M${hx + 1.5} ${hy - 0.8}L${hx + 6} ${hy + 1.4}L${hx + 1.5} ${hy + 1.8}Z`);
      tip.setAttribute("d", `M${hx + 4.2} ${hy + 0.6}L${hx + 6} ${hy + 1.4}L${hx + 4} ${hy + 1.5}Z`);
      eye.setAttribute("cx", hx + 0.4); eye.setAttribute("cy", hy - 0.5);
    }
    return { g, pose };
  }

  // ── Holstein cow: black-and-white, trotting; tail swings; celebration = hop with a bell jingle ──
  function vaca(padre) {
    const g = el("g", {}, padre), body = el("g", {}, g), id = "cow" + (uid++), OUT = "var(--mascota-vaca-tinta)", BL = "var(--mascota-vaca-blanco)", BLF = "var(--mascota-vaca-gris)";
    const clip = el("clipPath", { id }, el("defs", {}, g));
    el("rect", { x: -10, y: -22, width: 21, height: 11, rx: 5 }, clip);
    const legs = [[-6.5, 0, BLF], [7, Math.PI, BLF], [-6.5, Math.PI, BL], [7, 0, BL]].map(([x, o, col]) => ({ x, o, set: pata(body, col, 2.4, OUT, 0.8) }));
    const tail = trazo(body, OUT, 1.4), tuft = el("circle", { r: 1.7, fill: OUT }, body);
    el("rect", { x: -10, y: -22, width: 21, height: 11, rx: 5, fill: BL, stroke: OUT, "stroke-width": 1.1 }, body);
    const pat = el("g", { "clip-path": `url(#${id})` }, body);
    [[-5, -18, 4, 3.2], [3, -12, 3.8, 2.8], [7, -20, 3, 2.4]].forEach(([cx, cy, rx, ry]) => el("ellipse", { cx, cy, rx, ry, fill: OUT }, pat));
    const head = el("g", {}, body);
    el("ellipse", { cx: 0, cy: 0, rx: 4.8, ry: 4.1, fill: BL, stroke: OUT, "stroke-width": 1.1 }, head);
    el("ellipse", { cx: -1.6, cy: -2.3, rx: 2.6, ry: 1.7, fill: OUT }, head);
    el("ellipse", { cx: -3.6, cy: -2.6, rx: 2.5, ry: 1.2, fill: OUT, transform: "rotate(-25 -3.6 -2.6)" }, head);
    el("ellipse", { cx: 3, cy: 1.6, rx: 2.7, ry: 2.1, fill: "var(--mascota-vaca-hocico)", stroke: OUT, "stroke-width": 0.8 }, head);
    el("circle", { cx: 0.9, cy: -0.9, r: 0.8, fill: OUT }, head);
    el("path", { d: "M-1.2 -4.6L-0.4 -6.6L0.8 -4.6Z", fill: "var(--mascota-vaca-cuerno)", stroke: OUT, "stroke-width": 0.6 }, head);
    const collar = el("path", { d: "M-1 4L3 3.4", stroke: "var(--mascota-vaca-collar)", "stroke-width": 1.8, "stroke-linecap": "round", fill: "none" }, head);
    const bell = el("g", {}, head);
    el("circle", { cx: 0, cy: 2.4, r: 2, fill: "var(--mascota-oro)", stroke: OUT, "stroke-width": 0.8 }, bell);
    el("circle", { cx: 0, cy: 3.4, r: 0.55, fill: OUT }, bell);
    const ring = el("path", { d: "M5.5 4L8 3M5.8 6.2L8.6 6.2M-4 4L-6.6 3", stroke: "var(--mascota-oro)", "stroke-width": 1.2, "stroke-linecap": "round", fill: "none" }, head);
    function pose(ph, c, u) {
      const run = 1 - c, hop = 6 * Math.abs(Math.sin(2 * Math.PI * u)) * c;
      legs.forEach((l, i) => {
        const front = i === 1 || i === 3, a = lerp(Math.sin(ph + l.o) * 0.55, front ? 0.45 : -0.3, c), bend = lerp(Math.max(0, Math.cos(ph + l.o)) * 0.9 + 0.1, 0.9, c);
        l.set(legPts([l.x, -11], a, bend, 5.2));
      });
      body.setAttribute("transform", `translate(0 ${(-hop - Math.abs(Math.sin(ph)) * 0.8 * run).toFixed(2)})`);
      const ta = -(0.35 + 0.55 * Math.sin(ph + 1) * run + 0.6 * Math.sin(u * 40) * c), tp = mas([-10, -19], ta, 9);
      tail.setAttribute("d", `M-10 -19L${pt(tp)}`); tuft.setAttribute("cx", tp[0]); tuft.setAttribute("cy", tp[1]);
      head.setAttribute("transform", `translate(13.5 -16) rotate(${(Math.sin(ph) * 5 * run - 8 * c).toFixed(1)})`);
      bell.setAttribute("transform", `rotate(${(Math.sin(ph * 2) * 10 * run + Math.sin(u * 45) * 35 * c).toFixed(1)} 1 3)`);
      ring.setAttribute("opacity", (c * (Math.sin(u * 45) > 0 ? 1 : 0.25)).toFixed(2));
    }
    return { g, pose };
  }

  // ── Little dog (pilgrim): tan and white, tongue out, wagging tail, yellow scallop shell on a bandana; celebration = jump and spin ──
  function perrito(padre) {
    const g = el("g", {}, padre), inner = el("g", {}, g), TAN = "var(--mascota-perro-pelo)", TAN2 = "var(--mascota-perro-pelo2)", CREMA = "var(--mascota-perro-crema)";
    const legs = [[-6, 0.5 + 2.2, TAN2], [4.5, 0.5, TAN2], [-6, 2.2, TAN], [4.5, 0, TAN]].map(([x, o, col]) => ({ x, o, set: pata(inner, col, 2.8, HALO, 1) }));
    const tail = pata(inner, TAN, 2.4);
    sh(inner, "ellipse", { cx: -1, cy: -13, rx: 8.5, ry: 4.8, fill: TAN });
    el("ellipse", { cx: 5, cy: -11.5, rx: 3.2, ry: 3, fill: CREMA }, inner);
    const band = el("path", { d: "M3 -16.5L9.5 -15L5.8 -9Z", fill: "var(--mascota-perro-panoleta)", stroke: HALO, "stroke-width": 0.8, "stroke-linejoin": "round" }, inner);
    const shell = el("g", { transform: "translate(5.9 -12.4)" }, inner);
    el("path", { d: "M0 1.8L-2.6 -1.2Q0 -3.2 2.6 -1.2Z", fill: "var(--mascota-oro)", stroke: "var(--mascota-perro-concha)", "stroke-width": 0.5, "stroke-linejoin": "round" }, shell);
    el("path", { d: "M0 1.6L-1 -1.6M0 1.6L0 -2M0 1.6L1 -1.6", stroke: "var(--mascota-perro-concha)", "stroke-width": 0.4, fill: "none" }, shell);
    const head = el("g", {}, inner);
    sh(head, "circle", { r: 4.8, fill: TAN });
    el("ellipse", { cx: 4, cy: 1.6, rx: 3.5, ry: 2.5, fill: CREMA }, head);
    const tongue = el("path", { d: "M3.6 3.6Q3.9 8 6.2 6.6Q6.6 4.4 6 3.4Z", fill: "var(--mascota-perro-lengua)", stroke: "var(--mascota-perro-lengua2)", "stroke-width": 0.4 }, head);
    el("circle", { cx: 7.2, cy: 0.5, r: 1.3, fill: "var(--mascota-tinta)" }, head);
    el("circle", { cx: 2, cy: -1.2, r: 0.9, fill: "var(--mascota-tinta)" }, head);
    const ear = sh(head, "ellipse", { cx: -1.8, cy: -0.6, rx: 2.1, ry: 3.7, fill: "var(--mascota-perro-oreja)" });
    function pose(ph0, c, u) {
      const ph = ph0 * 1.5, run = 1 - c;
      legs.forEach((l, i) => {
        const front = i === 1 || i === 3, a = lerp(Math.sin(ph + l.o) * 0.9, front ? 0.5 : -0.4, c), bend = lerp(Math.max(0, Math.cos(ph + l.o)) * 1.0 + 0.2, 0.9, c);
        l.set(legPts([l.x, -10], a, bend, 5));
      });
      const hop = 11 * Math.sin(Math.PI * u) * c, th = 2 * Math.PI * u, cs = Math.cos(th), sx = c > 0.02 && u > 0 && u < 1 ? (Math.abs(cs) < 0.05 ? 0.05 : cs) : 1;
      inner.setAttribute("transform", `translate(2 ${(-hop - Math.abs(Math.sin(ph)) * 1.1 * run).toFixed(2)}) scale(${sx.toFixed(3)} 1) translate(-2 0)`);
      const tp = mas([-9, -15], -(2.5 + 0.6 * Math.sin(ph * 2) * run + 0.7 * Math.sin(u * 50) * c), 7);
      tail([[-9, -15], tp]);
      head.setAttribute("transform", `translate(9.5 ${(-19 + Math.sin(ph * 2) * 0.6 * run).toFixed(1)}) rotate(${(-6 * c).toFixed(1)})`);
      tongue.setAttribute("transform", `scale(1 ${(0.85 + 0.3 * Math.sin(ph * 2 + 1)).toFixed(2)})`);
      ear.setAttribute("transform", `rotate(${(14 + 14 * Math.sin(ph * 2 + 2) * run + 20 * c).toFixed(1)} -1.8 -3)`);
    }
    return { g, pose };
  }

  // ── Dutch bike (opafiets): black, basket with a tulip; the monito walks it. Same pose() signature as an animal. ──
  function bici(padre) {
    const g = el("g", {}, padre), OSC = "var(--mascota-tinta)", wheels = [];
    const rueda = (cx) => {
      el("circle", { cx, cy: -8, r: 8, fill: "none", stroke: HALO, "stroke-width": 4 }, g);
      el("circle", { cx, cy: -8, r: 8, fill: "none", stroke: OSC, "stroke-width": 1.8 }, g);
      const sp = el("g", {}, g);
      el("path", { d: `M${cx - 7} -8H${cx + 7}M${cx} -15V-1M${cx - 5} -13L${cx + 5} -3M${cx + 5} -13L${cx - 5} -3`, stroke: "var(--mascota-bici-rayos)", "stroke-width": 0.7, fill: "none" }, sp);
      el("circle", { cx: cx + 5.2, cy: -8, r: 1.1, fill: "var(--mascota-bici-reflejo)" }, sp);
      wheels.push([sp, cx]);
    };
    rueda(-14); rueda(14);
    const frame = (d, w, col = OSC) => { el("path", { d, fill: "none", stroke: HALO, "stroke-width": w + 2, "stroke-linecap": "round", "stroke-linejoin": "round" }, g); el("path", { d, fill: "none", stroke: col, "stroke-width": w, "stroke-linecap": "round", "stroke-linejoin": "round" }, g); };
    frame("M-14 -8L-6 -8L-9 -20M-6 -8L8 -22M-14 -8L-9 -20M14 -8L10.5 -22M8 -22L11 -25", 1.8);
    frame("M9 -25.5Q11.5 -27 13.5 -24.5", 1.6);
    frame("M-12 -21.5L-5 -21.5", 2.6, "var(--mascota-bici-asiento)");
    // basket in front of the handlebar, with a tulip
    const cesto = el("g", {}, g);
    el("path", { d: "M12.5 -25.5L24 -25.5L22.4 -18.5L14 -18.5Z", fill: "var(--mascota-bici-cesto)", stroke: "var(--mascota-bici-cesto2)", "stroke-width": 1, "stroke-linejoin": "round" }, cesto);
    el("path", { d: "M14 -22.5L22.8 -22.5M17 -25.5L16.4 -18.5M20 -25.5L20.6 -18.5", stroke: "var(--mascota-bici-cesto2)", "stroke-width": 0.6, fill: "none" }, cesto);
    const tul = el("g", {}, cesto);
    el("path", { d: "M18 -25.5V-33", stroke: "var(--mascota-bici-tallo)", "stroke-width": 1.2, "stroke-linecap": "round", fill: "none" }, tul);
    el("path", { d: "M18 -28Q22 -28.5 22.5 -31Q19.5 -30 18 -28Z", fill: "var(--mascota-bici-tallo)" }, tul);
    el("path", { d: "M15.6 -33Q15.4 -37.5 18 -37.5Q20.6 -37.5 20.4 -33Q19 -34.2 18 -33Q17 -34.2 15.6 -33Z", fill: "var(--mascota-bici-tulipan)", stroke: HALO, "stroke-width": 0.7, "stroke-linejoin": "round" }, tul);
    const bell = el("circle", { cx: 7, cy: -27.4, r: 1.7, fill: "var(--mascota-oro)", stroke: OSC, "stroke-width": 0.7 }, g);
    const ring = el("path", { d: "M3.6 -30L1.6 -32M3.2 -27.6L0.4 -27.6M4.2 -25L2 -23.4M10 -30.6L11.6 -33", stroke: "var(--mascota-oro)", "stroke-width": 1.2, "stroke-linecap": "round", fill: "none" }, g);
    function pose(ph, c, u, dist) {
      wheels.forEach(([sp, cx]) => sp.setAttribute("transform", `rotate(${(dist / 8 * 57.3).toFixed(1)} ${cx} -8)`));
      tul.setAttribute("transform", `rotate(${(Math.sin(dist * 0.25) * 4 * (1 - c) + Math.sin(u * 30) * 3 * c).toFixed(1)} 18 -25.5)`);
      bell.setAttribute("r", (1.7 + 0.5 * c * Math.abs(Math.sin(u * 45))).toFixed(2));
      ring.setAttribute("opacity", (c * (Math.sin(u * 45) > 0 ? 1 : 0.2)).toFixed(2));
    }
    return { g, pose };
  }


  // ── Iguana: green, low, long tail, scurries; celebration = push-ups (chest and head bob) with the crest up ──
  function iguana(padre) {
    const g = el("g", {}, padre), VERDE = "var(--mascota-iguana-verde)", OSC = "var(--mascota-iguana-osc)", CLARO = "var(--mascota-iguana-claro)", CRESTA = "var(--mascota-iguana-cresta)";
    const legs = [[-6, 0.5 + 2.4, OSC, false], [5.5, 0.5, OSC, true], [-6, 2.4, VERDE, false], [5.5, 0, VERDE, true]].map(([x, o, col, front]) => ({ x, o, front, set: pata(g, col, 2.2, HALO, 0.9) }));
    const body = el("g", {}, g);
    const tailA = pata(body, VERDE, 3.4), tailB = pata(body, VERDE, 1.9);
    sh(body, "ellipse", { cx: 0, cy: -7.5, rx: 9.5, ry: 3.7, fill: VERDE });
    el("ellipse", { cx: 0, cy: -5.8, rx: 7.5, ry: 1.7, fill: CLARO }, body);
    el("path", { d: "M-4 -10.6L-3.2 -8.2M0 -10.9L0.8 -8.3M4 -10.6L4.4 -8.4", stroke: OSC, "stroke-width": 1.1, "stroke-linecap": "round", fill: "none" }, body);
    const cresta = el("g", {}, body);
    el("path", { d: "M-8.5 -10.6" + [...Array(8)].map(() => "l1 -3.2l1 3.2").join("") + "Z", fill: CRESTA, stroke: HALO, "stroke-width": 0.7, "stroke-linejoin": "round" }, cresta);
    const head = el("g", {}, body);
    sh(head, "ellipse", { cx: 2, cy: 0.4, rx: 5.2, ry: 3.1, fill: VERDE });
    el("path", { d: "M-1 2.6Q0 7 3.4 5.2Q3 3.4 2.6 2.8Z", fill: CLARO, stroke: OSC, "stroke-width": 0.6, "stroke-linejoin": "round" }, head);
    el("circle", { cx: 1.6, cy: -1, r: 1.2, fill: "var(--mascota-iguana-ojo)", stroke: "var(--mascota-tinta)", "stroke-width": 0.4 }, head);
    el("circle", { cx: 1.8, cy: -1, r: 0.5, fill: "var(--mascota-tinta)" }, head);
    el("circle", { cx: 6.4, cy: -0.4, r: 0.4, fill: "var(--mascota-tinta)" }, head);
    el("path", { d: "M4 1.6Q6 2.2 7 1.4", stroke: OSC, "stroke-width": 0.6, fill: "none", "stroke-linecap": "round" }, head);
    function pose(ph0, c, u) {
      const ph = ph0 * 1.3, run = 1 - c, push = Math.abs(Math.sin(u * Math.PI * 6)), hf = 3.4 * c * push;
      legs.forEach((l, i) => {
        const r = legPts([l.x, -6], Math.sin(ph + l.o) * 0.85, Math.max(0, Math.cos(ph + l.o)) * 0.7 + 0.5, 3.2);
        const cel = l.front ? [[l.x, -6 - hf], [l.x + 1.2, -6 - hf + (6 + hf) / 2], [l.x, 0]] : legPts([l.x, -6], 0.15, 0.7, 3.1);
        l.set(lerpL(r, cel, c));
      });
      const ang = Math.asin(Math.min(1, hf / 11.5)) * 57.3, bob = -Math.abs(Math.sin(ph)) * 0.6 * run;
      body.setAttribute("transform", `translate(0 ${bob.toFixed(2)}) rotate(${(-ang + Math.sin(ph) * 2.5 * run).toFixed(1)} -6 -6)`);
      const pts = [0, 1, 2, 3, 4, 5].map((i) => [-8 - i * 4.4, -7 + i * 0.8 + Math.sin(ph * 0.9 - i * 0.9) * 1.6 * (i / 5) * run - c * i * 0.9]);
      tailA(pts.slice(0, 4)); tailB(pts.slice(3));
      cresta.setAttribute("transform", `translate(0 -10.6) scale(1 ${(1 + 1.1 * c).toFixed(2)}) translate(0 10.6)`);
      head.setAttribute("transform", `translate(10 ${(-9.5 - c * push * 1.5).toFixed(1)}) rotate(${(Math.sin(ph * 0.7) * 4 * run - c * (6 + 16 * push)).toFixed(1)})`);
    }
    return { g, pose };
  }

  // ── Donkey (burro): grey, long ears, small saddle bags; celebration = bucks (kicks the back legs up) and the ears flap ──
  function burro(padre) {
    const g = el("g", {}, padre), body = el("g", {}, g), GRIS = "var(--mascota-burro-gris)", OSC = "var(--mascota-burro-osc)", CLARO = "var(--mascota-burro-claro)", CREMA = "var(--mascota-burro-crema)";
    const legs = [[-6.5, 0.5 + 3.1, OSC, false], [7, 0.5, OSC, true], [-6.5, 3.1, GRIS, false], [7, 0, GRIS, true]].map(([x, o, col, front]) => ({ x, o, front, set: pata(body, col, 2.6, HALO, 0.9) }));
    const tail = pata(body, OSC, 1.6), tuft = el("circle", { r: 1.9, fill: "var(--mascota-burro-borla)" }, body);
    sh(body, "ellipse", { cx: 0, cy: -17, rx: 11, ry: 5.3, fill: GRIS });
    el("ellipse", { cx: 1, cy: -14, rx: 8, ry: 2.2, fill: CLARO }, body);
    const bolsas = el("g", {}, body);
    el("path", { d: "M-5.5 -21.8Q0 -23.4 5.5 -21.8L5.5 -17.6L-5.5 -17.6Z", fill: "var(--mascota-burro-manta)", stroke: HALO, "stroke-width": 0.8, "stroke-linejoin": "round" }, bolsas);
    el("rect", { x: -4.8, y: -17.6, width: 9.6, height: 6.2, rx: 1.6, fill: "var(--mascota-burro-bolsa)", stroke: "var(--mascota-burro-bolsa2)", "stroke-width": 0.8 }, bolsas);
    el("path", { d: "M-4.8 -15H4.8M-1 -17.6V-14", stroke: "var(--mascota-burro-bolsa2)", "stroke-width": 0.6, fill: "none" }, bolsas);
    pata(body, GRIS, 5.6, HALO, 0.9)([[8, -19], [13, -26]]);
    const head = el("g", {}, body);
    const earB = el("g", {}, head), earF = el("g", {}, head);
    [[earB, OSC], [earF, GRIS]].forEach(([e, col]) => {
      el("path", { d: "M0 0C-2.5 -3 -2.8 -8 -1 -11C1 -9 2 -4 1.4 0Z", fill: col, stroke: HALO, "stroke-width": 0.8, "stroke-linejoin": "round" }, e);
      el("path", { d: "M-0.2 -1.5C-1.2 -4 -1.2 -7 -0.6 -8.6C0.4 -7 0.8 -4 0.8 -1.5Z", fill: "var(--mascota-burro-oreja)" }, e);
    });
    sh(head, "ellipse", { cx: 3.5, cy: 1.8, rx: 6.2, ry: 3.4, fill: GRIS, transform: "rotate(28 3.5 1.8)" });
    el("ellipse", { cx: 8, cy: 4.4, rx: 2.8, ry: 2.3, fill: CREMA }, head);
    el("circle", { cx: 9.6, cy: 4.4, r: 0.5, fill: "var(--mascota-tinta)" }, head);
    el("circle", { cx: 3.6, cy: 0.4, r: 0.9, fill: "var(--mascota-tinta)" }, head);
    function pose(ph, c, u) {
      const run = 1 - c, kick = Math.max(0, Math.sin(u * Math.PI * 6));
      legs.forEach((l) => {
        const a0 = Math.sin(ph + l.o) * 0.5, b0 = Math.max(0, Math.cos(ph + l.o)) * 0.9 + 0.1;
        const a = l.front ? lerp(a0, 0.1, c) : lerp(a0, -(0.35 + 0.9 * kick), c), bend = l.front ? lerp(b0, 0.2, c) : lerp(b0, 0.25 + 0.2 * kick, c);
        l.set(legPts([l.x, -14], a, bend, 7));
      });
      body.setAttribute("transform", `translate(0 ${(-Math.abs(Math.sin(ph)) * 0.8 * run).toFixed(2)}) rotate(${(12 * c * kick).toFixed(1)} 8 -14)`);
      const tp = mas([-11, -19], -(0.5 + 0.4 * Math.sin(ph + 1) * run + 0.5 * kick * c), 7);
      tail([[-11, -19], tp]); tuft.setAttribute("cx", tp[0]); tuft.setAttribute("cy", tp[1]);
      bolsas.setAttribute("transform", `rotate(${(Math.sin(ph * 2) * 2 * run).toFixed(1)} 0 -21)`);
      head.setAttribute("transform", `translate(13.5 -27) rotate(${(Math.sin(ph) * 3 * run - 6 * c * kick).toFixed(1)})`);
      const flap = Math.sin(u * 70) * 32 * c;
      earF.setAttribute("transform", `translate(1 -0.5) rotate(${(12 + Math.sin(ph * 2) * 6 * run + flap).toFixed(1)})`);
      earB.setAttribute("transform", `translate(0 -0.5) rotate(${(-8 + Math.sin(ph * 2 + 1) * 6 * run - flap).toFixed(1)})`);
    }
    return { g, pose };
  }

  // ── Roadrunner (correcaminos): slim, brown streaks, long tail, shaggy crest; runs fast on thin legs.
  //    Celebration = hops, crest up, tail wags ──
  function correcaminos(padre) {
    const g = el("g", {}, padre), body = el("g", {}, g);
    const PARDO = "var(--mascota-correcaminos)";
    const OSC = "var(--mascota-correcaminos-osc)";
    const CLARO = "var(--mascota-correcaminos-claro)";
    const legs = [[-1, 0.5 + 3.1, OSC], [1.5, 0, OSC]].map(([x, o, col]) => ({ x, o, set: pata(body, col, 1.6, HALO, 0.9) }));
    const tail = pata(body, PARDO, 3, HALO, 0.9);
    sh(body, "ellipse", { cx: 0, cy: -13, rx: 8.5, ry: 3.8, fill: PARDO, transform: "rotate(-8 0 -13)" });
    el("ellipse", { cx: 2.5, cy: -11.8, rx: 5, ry: 2, fill: CLARO }, body);
    const streaks = { stroke: OSC, "stroke-width": 0.7, "stroke-linecap": "round", fill: "none" };
    el("path", { d: "M-5 -14L-1 -16M-2 -12L2 -14.5M1 -15.5L4 -16.5", ...streaks }, body);
    const neck = pata(body, PARDO, 3.4, HALO, 0.9);
    const head = el("g", {}, body);
    const crestShape = "M-2 -2L-4.5 -6.5L-0.8 -4.8L-0.6 -8L1.4 -4.4L3 -6.4L2.6 -2Z";
    const crest = el("path", { d: crestShape, fill: OSC, stroke: HALO, "stroke-width": 0.5 }, head);
    sh(head, "circle", { r: 3.2, fill: CLARO });
    sh(head, "path", { d: "M2.6 -0.8L9.5 0.4L2.8 1.8Z", fill: OSC, "stroke-width": 0.6 });
    el("circle", { cx: 0.6, cy: -0.8, r: 0.8, fill: "var(--mascota-tinta)" }, head);
    const patch = { stroke: "var(--mascota-correcaminos-parche)", "stroke-width": 1, fill: "none", "stroke-linecap": "round" };
    el("path", { d: "M-0.8 1.2Q1 2.6 2.6 1.4", ...patch }, head);
    function pose(ph, c, u) {
      const run = 1 - c, fast = ph * 1.4;
      legs.forEach((l) => {
        const a = lerp(Math.sin(fast + l.o) * 1.0, 0.1, c);
        const bend = lerp(Math.max(0, Math.cos(fast + l.o)) * 1.1 + 0.15, 0.3, c);
        l.set(legPts([l.x, -11], a, bend, 5.4));
      });
      const hop = 9 * Math.abs(Math.sin(u * Math.PI * 3)) * c + Math.abs(Math.sin(fast)) * 0.9 * run;
      body.setAttribute("transform", `translate(0 ${(-hop).toFixed(2)})`);
      const wag = 0.15 * Math.sin(ph * 2) * run + 0.45 * Math.sin(u * 40) * c;
      const tp = mas([-7, -14], -(1.55 + wag), 13);
      tail([[-7, -14], [(tp[0] - 7) / 2 - 1, (tp[1] - 14) / 2 + 2], tp]);
      const lift = 1 + 3 * c;
      const hd = [7 + 0.6 * Math.sin(fast) * run, -21 - lift];
      neck([[4, -14], [5.5, -17.5], hd]);
      head.setAttribute("transform", `translate(${pt(hd)}) rotate(${(8 - 10 * c).toFixed(1)})`);
      crest.setAttribute("transform", `scale(1 ${(1 + 0.45 * c).toFixed(2)})`);
    }
    return { g, pose };
  }

  // ── Gray fox (zorrito): small, grey back, pale belly, big ears, bushy tail with a dark tip; trots.
  //    Celebration = pounce jumps, tail up ──
  function zorrito(padre) {
    const g = el("g", {}, padre), body = el("g", {}, g);
    const GRIS = "var(--mascota-zorro)";
    const OSC = "var(--mascota-zorro-osc)";
    const CLARO = "var(--mascota-zorro-claro)";
    const legSpec = [[-5.5, 0.5 + 3.1, OSC], [5, 0.5, OSC], [-5.5, 3.1, GRIS], [5, 0, GRIS]];
    const legs = legSpec.map(([x, o, col]) => ({ x, o, set: pata(body, col, 2.2, HALO, 0.9) }));
    const tail = sh(body, "path", { fill: GRIS });   // bushy: thin at the base, full in the middle, rounded at the end
    const tip = el("ellipse", { rx: 1.9, ry: 3.1, fill: "var(--mascota-tinta)" }, body);
    const bushy = (from, to) => {
      const dx = to[0] - from[0], dy = to[1] - from[1], len = Math.hypot(dx, dy) || 1, nx = -dy / len, ny = dx / len;
      const at = (t, w) => pt([from[0] + dx * t + nx * w, from[1] + dy * t + ny * w]);
      return `M${at(0, 1.6)}C${at(0.35, 3.6)} ${at(0.8, 3.9)} ${at(1.04, 0)}C${at(0.8, -3.9)} ${at(0.35, -3.6)} ${at(0, -1.6)}Z`;
    };
    sh(body, "ellipse", { cx: 0, cy: -12, rx: 8, ry: 4.2, fill: GRIS });
    el("ellipse", { cx: 1, cy: -9.8, rx: 6, ry: 1.9, fill: CLARO }, body);
    const head = el("g", {}, body);
    sh(head, "path", { d: "M-2 -2L-2.4 -7.5L1.4 -3.6Z", fill: GRIS, "stroke-width": 0.8 });
    sh(head, "path", { d: "M1.4 -3.6L4 -7.6L4.6 -2Z", fill: OSC, "stroke-width": 0.8 });
    el("path", { d: "M-1.6 -3.2L-1.8 -6L0.3 -3.6Z", fill: "var(--mascota-zorro-oreja)" }, head);
    sh(head, "ellipse", { rx: 4.6, ry: 3.8, fill: GRIS });
    sh(head, "path", { d: "M2 -0.4L8.6 1.6L2.4 3.4Z", fill: CLARO, "stroke-width": 0.7 });
    el("circle", { cx: 8.4, cy: 1.5, r: 0.9, fill: "var(--mascota-tinta)" }, head);
    el("circle", { cx: 2.2, cy: -0.9, r: 0.8, fill: "var(--mascota-tinta)" }, head);
    function pose(ph, c, u) {
      const run = 1 - c;
      legs.forEach((l, i) => {
        const front = i === 1 || i === 3;
        const a = lerp(Math.sin(ph + l.o) * 0.8, front ? 0.5 : -0.3, c);
        const bend = lerp(Math.max(0, Math.cos(ph + l.o)) * 1.0 + 0.2, 0.8, c);
        l.set(legPts([l.x, -9.5], a, bend, 4.6));
      });
      const pounce = 12 * Math.abs(Math.sin(u * Math.PI * 2)) * c;
      body.setAttribute("transform", `translate(0 ${(-pounce - Math.abs(Math.sin(ph)) * 0.9 * run).toFixed(2)})`);
      const tp = mas([-7.5, -13], -(1.7 + 0.25 * Math.sin(ph * 2) * run - 0.5 * c + 0.3 * Math.sin(u * 30) * c), 11);
      tail.setAttribute("d", bushy([-7.5, -13], tp));
      const tipAt = [tp[0] * 0.9 - 7.5 * 0.1, tp[1] * 0.9 - 13 * 0.1];   // the dark end sits on the last part of the tail
      const turn = (Math.atan2(tp[1] + 13, tp[0] + 7.5) * 180) / Math.PI;
      tip.setAttribute("transform", `translate(${pt(tipAt)}) rotate(${turn.toFixed(1)})`);
      head.setAttribute("transform", `translate(8 ${(-17 + Math.sin(ph * 2) * 0.5 * run).toFixed(1)}) rotate(${(-8 * c).toFixed(1)})`);
    }
    return { g, pose };
  }

  const DIBUJOS = { flamenco, iguana, vaca, bici, perrito, burro, correcaminos, zorrito };
  const LISTA = {
    flamenco: { zona: "yucatan", mx: 20, cx: -18 }, iguana: { zona: "yucatan", mx: 20, cx: -10 },
    vaca: { zona: "holanda", mx: 20, cx: -18 }, bici: { zona: "holanda", mx: -2, cx: 4, walk: true, vel: 0.5 },
    perrito: { zona: "camino_primitivo", mx: 20, cx: -18 }, burro: { zona: "camino_primitivo", mx: 20, cx: -18 },
    correcaminos: { zona: "baja_california", mx: 20, cx: -16 }, zorrito: { zona: "baja_california", mx: 20, cx: -16 },
  };
  const CICLO = 4.6, CORRE = 3.5;   // seconds: trot, then celebrate for the rest

  /** Draws pet `id` at (x, y) and returns its handle (see the header). The clock lives in the handle: `paso` only needs increasing `ms`. */
  function dibujar(svgPadre, id, { x = 0, y = 0, k = 1, lado = 1 } = {}) {
    const d = LISTA[id], g = el("g", { "data-mascota": id }, svgPadre), pieza = DIBUJOS[id](el("g", {}, g)), vel = (d && d.vel) || 1;
    const est = { ph: 0, dist: 0, last: null, t0: null };
    const coloca = (nx = 0, ny = 0, nk = 1, nl = 1) => g.setAttribute("transform", `translate(${(+nx).toFixed(2)} ${(+ny).toFixed(2)}) scale(${(nk * nl).toFixed(3)} ${nk})`);
    function paso(ms, modo = "quieto", u) {
      const dt = est.last === null ? 0 : clamp((ms - est.last) / 1000, 0, 0.05);
      est.last = ms;
      if (est.t0 === null) est.t0 = ms;
      let c = 0, uu = 0;
      if (modo === "ciclo") {
        const t = ((ms - est.t0) / 1000) % CICLO;
        c = smooth(CORRE - 0.1, CORRE + 0.2, t) * (1 - smooth(CICLO - 0.2, CICLO, t)); uu = clamp((t - CORRE) / (CICLO - CORRE), 0, 1);
      } else if (modo === "festeja") { c = 1; uu = u === undefined ? ((ms - est.t0) / 1000 % 1.1) / 1.1 : clamp(u, 0, 1); }
      if (modo === "corre" || modo === "ciclo") { est.ph += dt * 2 * Math.PI * 2.4 * (1 - c) * vel; est.dist += dt * 42 * (1 - c) * vel; }
      if (modo === "quieto") est.ph = Math.PI / 2;   // legs apart and straight: a calm stance
      pieza.pose(est.ph, c, uu, est.dist);
      return { ph: est.ph, c, u: uu, dist: est.dist };
    }
    coloca(x, y, k, lado);
    return { g, id, datos: d, coloca, paso };
  }

  // The monito walks beside the bike with his hands on the handlebar; otherwise he runs, and celebrates with the pet.
  function huesosAngulos(s) {
    const m = MM(), cadera = [0, m.cadera], hombro = [s.lean || 0, m.hombro];
    return { cadera, hombro, lados: [0, 1].map((i) => {
      const { a, d } = s.legs[i], rodilla = mas(cadera, a, m.muslo), pie = mas(rodilla, a - d, m.muslo);
      const codo = mas(hombro, s.arms[i][0], m.brazo), mano = mas(codo, s.arms[i][1], m.brazo);
      return { rodilla, pie, codo, mano };
    }) };
  }
  const marcha = (ph) => huesosAngulos({ lean: 2, legs: [{ a: Math.sin(ph) * 0.45, d: Math.max(0, Math.cos(ph)) * 0.5 }, { a: Math.sin(ph + Math.PI) * 0.45, d: Math.max(0, Math.cos(ph + Math.PI)) * 0.5 }], arms: [[1.1, 1.3], [0.95, 1.2]] });

  /** A pet and the real monito (`quien` as for CORREDOR.monito) side by side, in the sample's layout (monito at mx, pet at cx, relative to (x, y)). */
  function pareja(svgPadre, id, quien, { x = 0, y = 0, k = 1 } = {}) {
    const d = LISTA[id], g = el("g", {}, svgPadre), mascota = dibujar(g, id, { x: d.cx, y: 3 }), mono = CORREDOR.monito(g, quien);
    const coloca = (nx = 0, ny = 0, nk = 1) => g.setAttribute("transform", `translate(${nx} ${ny}) scale(${nk})`);
    function paso(ms, modo = "ciclo") {
      const r = mascota.paso(ms, modo), D = CORREDOR.datos;
      const run = d.walk ? marcha(r.ph) : D.huesos(MM(), modo === "quieto" ? "quieto" : "corre", r.ph);
      mono.poseH(modo === "quieto" ? D.huesos(MM(), "quieto", 0) : lerpH(run, D.huesos(MM(), "gana", ms / 90), r.c), "baila", r.ph);
      mono.coloca(d.mx, -(1.5 * Math.abs(Math.sin(r.ph)) * (1 - r.c)) * (modo === "quieto" ? 0 : 1), 1, 1);
    }
    coloca(x, y, k);
    return { g, mono, mascota, paso, coloca };
  }

  return { dibujar, pareja, LISTA, ids: Object.keys(LISTA) };
})();
