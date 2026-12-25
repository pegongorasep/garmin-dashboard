// The dances (docs/PLAN_BAILES.md B3): twelve choreographies (4 zones x 3 levels) that pose the REAL monito of corredor.js
// through its `poseH` hook. Approved sample: docs/muestras/bailes_y_companeros.html.
// Pure motion: `BAILES[zone].f(t, level)` returns {H, x, off, k, sx, fase, air, puffs?, snap?} and `BAILES.animar` plays one dance
// once on a runner. NO objects in any dance (clothes are already won); the only exception is the jarana 3 tray
// (`baile_charola`, a wardrobe piece in the head frame that replaces the hat while it plays; not a won object, so it is in no catalog).
// Loaded after vestuario.js and corredor.js. Colors only from tokens.css variables.
const BAILES = (() => {
  const MM = CORREDOR.datos.CUERPOS.monito.M;
  const el = (tag, at = {}, padre) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const k in at) n.setAttribute(k, at[k]);
    if (padre) padre.appendChild(n);
    return n;
  };
  const mas = (p, a, l) => [p[0] + Math.sin(a) * l, p[1] + Math.cos(a) * l];
  const pt = (p) => p[0].toFixed(1) + " " + p[1].toFixed(1);
  const trazo = (padre, color, ancho, cap = "round") => el("path",
    { fill: "none", stroke: color, "stroke-width": ancho, "stroke-linecap": cap, "stroke-linejoin": "round" }, padre);
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const lerpP = (p, q, t) => [lerp(p[0], q[0], t), lerp(p[1], q[1], t)];
  const smooth = (a, b, t) => { const u = clamp((t - a) / (b - a), 0, 1); return u * u * (3 - 2 * u); };
  // arms [[upper, fore], [upper, fore]]
  const lerpA = (a, b, t) => a.map((p, i) => [lerp(p[0], b[i][0], t), lerp(p[1], b[i][1], t)]);

  // Dance skeleton: feet are given as targets in the body frame (0 = standing on the ground, negative = up) and the knees are solved
  // (two-bone IK with the monito's own bone lengths), so a heel tap, a high knee or a squat is just a foot position.
  // arms = absolute angles from straight down.
  function skel({ lean = 0, feet, knees = [1, 1], arms }) {
    const cadera = [0, MM.cadera];
    const hombro = [lean, MM.hombro];
    return { cadera, hombro, lados: [0, 1].map((i) => {
      const vx = feet[i][0] - cadera[0];
      const vy = feet[i][1] - cadera[1];
      const len = Math.hypot(vx, vy) || 1;
      const dist = Math.min(len, 2 * MM.muslo - 0.05);
      const ux = vx / len;
      const uy = vy / len;
      const half = dist / 2;
      const h = Math.sqrt(Math.max(0, MM.muslo * MM.muslo - half * half));
      const rodilla = [cadera[0] + ux * half + uy * h * knees[i], cadera[1] + uy * half - ux * h * knees[i]];
      const pie = [cadera[0] + ux * dist, cadera[1] + uy * dist];
      const codo = mas(hombro, arms[i][0], MM.brazo);
      const mano = mas(codo, arms[i][1], MM.brazo);
      return { rodilla, pie, codo, mano };
    }) };
  }
  const sxMin = (v) => (Math.abs(v) < 0.06 ? (v < 0 ? -0.06 : 0.06) : v);

  // ── The only dance prop: the jarana tray, a wardrobe piece in the frame of the head (so the real silhouette/halo code handles it).
  //    Registered here, not in vestuario.js: it is not a won object, so no catalog (viaje/vestuario/*.yaml, Mi monito lists)
  //    knows it. ──
  const yT = -18.5;
  const C = {
    cueroBorde: "var(--viaje-obj-cuero-borde)",
    madera: "var(--viaje-obj-madera)",
    maderaBorde: "var(--viaje-obj-madera-borde)",
    tallo: "var(--viaje-obj-tallo)",
    vidrio: "var(--viaje-obj-vidrio)",
  };
  if (typeof VESTUARIO !== "undefined") VESTUARIO.COSAS.baile_charola = { r: "cabeza", partes: [{
    capa: "arriba", marco: "cabeza", mece: [5, 0, yT], svg:
    `<path d="M-17 ${yT}H17" stroke="${C.cueroBorde}" stroke-width="4.6" stroke-linecap="round"/>` +
    `<path d="M-17 ${yT}H17" stroke="${C.madera}" stroke-width="3" stroke-linecap="round"/>` +
    `<rect x="-3" y="${yT - 17}" width="6" height="15.5" rx="1.6" fill="${C.tallo}" stroke="${C.cueroBorde}" stroke-width="1"/>` +
    `<rect x="-1.8" y="${yT - 21}" width="3.6" height="5" rx="1" fill="${C.tallo}" stroke="${C.cueroBorde}" stroke-width="1"/>` +
    [-11.5, 8].map((x) => `<path d="M${x} ${yT - 11}L${x + 7} ${yT - 11}L${x + 5.6} ${yT - 1.5}L${x + 1.4} ${yT - 1.5}Z" `
      + `fill="${C.vidrio}" stroke="${C.maderaBorde}" stroke-width="1" stroke-linejoin="round"/>`).join("") }] };

  // ══ Choreographies: each returns {H, x, off, k, sx, fase, air, puffs?, snap?} for time t (s). off = body offset (+ down). ══
  // NO objects in any dance (clothes are already won): levels differ by MOVEMENT. Only exception: jarana N3 balances the tray on the head
  // (it replaces the hat).
  // Rule for every figure: the hands' key action is at the sides or in front at chest/shoulder height, never just above the head
  // (the head covers it).
  // snap = {i | at, a, dy?, flip?}: a small burst mark at a hand (i) or at a body-frame point (at); flip draws it pointing down.
  /** Two-bone arm solver: absolute angles [upper, fore] (from straight down) so the hand reaches `target` from the shoulder.
   *  bend = +-1 picks the elbow side. */
  function armTo(lean, target, bend) {
    const vx = target[0] - lean;
    const vy = target[1] - MM.hombro;
    const d = Math.min(Math.hypot(vx, vy), 2 * MM.brazo - 0.05);
    const a = Math.atan2(vx, vy);
    const f = Math.acos(d / (2 * MM.brazo));
    return [a + bend * f, a - bend * f];
  }
  // ── Yucatán · jarana: upright, stiff torso, FAST tiny heel taps (5 per second).
  //    N2: sideways cross-step zapateado, arms out with snaps. N3: tray descent. ──
  const JA_ARMS = (p) => [[2.0 + 0.04 * Math.sin(p * 0.4), 2.9], [-2.0 - 0.04 * Math.sin(p * 0.4), -2.9]];
  const JA_OPEN = [[1.57, 1.57], [-1.57, -1.57]];
  const JA_STAMPS = [1.8, 3.4];   // N2: the two turning points of the cross-step, where the half turn and the stamp happen
  function jarana(t, nivel) {
    const p = t * 2 * Math.PI * 5;
    const q = Math.sin(p);
    let amp = 1;
    let sq = 0;
    let ow = 0;
    let fin = 0;
    let cw = 0;
    let x = 0;
    let face = 1;
    let off = 0;
    let snap = null;
    let pl = 0;
    if (nivel === 2) {   // cross-step zapateado travelling left and right
      cw = smooth(0.9, 1.2, t) * (1 - smooth(4.2, 4.5, t));
      if (t >= 1 && t <= 4.2) {
        const tt = t - 1;
        x = 14 * Math.sin(2 * Math.PI * tt / 3.2);
        face = clamp(4 * Math.cos(2 * Math.PI * tt / 3.2), -1, 1);
      }
    }
    if (nivel === 3) {   // tray: taps, slow balanced descent to a deep squat, heel taps down low, back up, final stamp
      sq = smooth(1.4, 3.2, t) * (1 - smooth(4.6, 5.6, t));
      pl = smooth(3.1, 3.3, t) * (1 - smooth(4.5, 4.7, t));
      fin = smooth(6.0, 6.2, t);
      amp = clamp(1 - smooth(1.2, 1.5, t) + smooth(5.4, 5.6, t), 0, 1) * (1 - fin);
      ow = Math.max(smooth(1.3, 2.0, t) * (1 - smooth(5.0, 5.6, t)), smooth(6.05, 6.35, t));
    }
    const a = Math.max(0, q) * amp;
    const b = Math.max(0, -q) * amp;
    let feet = [[2 + 3.2 * a, -3 * a], [-2 + 3.2 * b, -3 * b]];
    off = -0.7 * Math.abs(q) * amp;
    let arms = JA_ARMS(p);
    if (nivel === 2 && cw > 0) {
      const pp = 2 * Math.PI * t / 0.4;
      const wv = 0.5 + 0.5 * Math.sin(2 * Math.PI * t / 0.8);
      const cross = [[1 + 4.5 * Math.sin(pp), -3 * Math.max(0, Math.cos(pp))], [-1 - 4.5 * Math.sin(pp), -3 * Math.max(0, -Math.cos(pp))]];
      feet = [lerpP(feet[0], cross[0], cw), lerpP(feet[1], cross[1], cw)];
      JA_STAMPS.forEach((s) => {   // lift one foot just before the switch, then stamp
        feet[0][1] -= 6 * cw * smooth(s - 0.3, s - 0.08, t) * (1 - smooth(s - 0.08, s, t));
        if (t >= s && t - s < 0.14) off += 1.6 * (1 - (t - s) / 0.14);
      });
      // arms OUT at shoulder height; the hand that snaps flexes the elbow a little, the two alternate
      const out = [[lerp(1.5, 1.7, wv), lerp(1.57, 1.25, wv)], [-lerp(1.5, 1.7, 1 - wv), -lerp(1.57, 1.25, 1 - wv)]];
      arms = lerpA(arms, out, cw);
      snap = { i: wv > 0.5 ? 0 : 1, a: cw };
    }
    if (nivel === 3) {
      const o = 9 * sq;
      feet = feet.map((f, i) => [lerp(f[0], i ? -4.5 : 4.5, sq), f[1] - o]);
      const tp = Math.sin(2 * Math.PI * t * 3);   // small heel taps while low, one foot then the other
      feet[0][1] -= 2.6 * Math.max(0, tp) * pl;
      feet[1][1] -= 2.6 * Math.max(0, -tp) * pl;
      off += o;
      arms = lerpA(arms, JA_OPEN, ow);
      const up = smooth(6.2, 6.5, t) * (1 - smooth(6.5, 6.56, t));
      const hit = smooth(6.5, 6.56, t) * (1 - smooth(6.56, 6.85, t));
      feet[0] = [lerp(feet[0][0], 6, smooth(6.2, 6.5, t)), feet[0][1] - 7 * up];
      off += 1.5 * hit;
    }
    return { H: skel({ feet, arms }), x, off, sx: sxMin(face), fase: t * 14, air: 0.1, snap };
  }

  // ── Holanda · klompendans: GROUNDED and HEAVY, no jumps. A stomp every 0.45 s, sway, high knees, hands on hips, dust on each stomp.
  //    N2: heel-toe points, then stomp-stomp-CLAP (the knee rises high and the hands clap under it).
  //    N3: the windmill: arms out like sails turning, side-steps round a wide circle, deep knee bend and one big stomp. ──
  const KL_P = 3.8;
  const KL_WALK = 1.9;
  const KL_T = 0.9;
  const HIP = (t) => [[1.0 + 0.04 * Math.sin(t * 7), -0.45], [-1.0 - 0.04 * Math.sin(t * 7), 0.45]];
  const KL_LINK = (t) => {
    const s = Math.sin(2 * Math.PI * t / 1.4);
    return [[1.2 + 0.6 * s, 1.5 + 0.6 * s], [0.9 + 0.6 * s, 1.2 + 0.6 * s]];
  };
  // N2: two stomp-stomp-clap cycles; in a cycle: stomp at 0.30, stomp at 0.75, knee up + clap at ~1.14, foot down at 1.30
  const KL_C0 = 3.85;
  const KL_CYC = 1.35;
  const KL_NCYC = 2;
  // N3: circle period and radius, seconds per sail turn, sails horizontal
  const KL_MP = 5.2;
  const KL_MR = 14;
  const KL_MTURN = 1.2;
  const KL_SAIL = 1.5708;
  const klBump = (u, a, b, h) => (u > a && u < b ? h * Math.sin(Math.PI * (u - a) / (b - a)) : 0);
  const klCycle = (t) => {
    const c = clamp(Math.floor((t - KL_C0) / KL_CYC), 0, KL_NCYC - 1);
    const u = t - KL_C0 - c * KL_CYC;
    return { c, u, up: smooth(0.9, 1.05, u) * (1 - smooth(1.22, 1.33, u)) };
  };
  // N3 sail phase (in full turns x KL_MTURN seconds): speeds up for 0.5 s, steady, slows down;
  // exactly 3 turns, ending horizontal at t = 5.0.
  const klPhase = (t) => {
    const u = t - 0.9;
    if (u < 0) return 0;
    if (u < 0.5) return u * u;
    if (u < 3.6) return 0.25 + u - 0.5;
    if (u < 4.1) {
      const v = u - 3.6;
      return 3.35 + v - v * v;
    }
    return 3.6;
  };
  const klFin3 = (t) => smooth(4.5, 5.2, t);
  // N1 crosses the card back and forth for the whole dance; N2 does one pass (until KL_WALK) and then stays on the spot;
  // N3 side-steps round a circle.
  const klTrav = (t, nivel) => (nivel === 1 || (nivel === 2 && t < KL_WALK) ? 16 * Math.sin(2 * Math.PI * t / KL_P) : 0);
  const klX = (t, nivel) => (nivel === 3 ? KL_MR * (1 - klFin3(t)) * Math.sin(2 * Math.PI * t / KL_MP) : klTrav(t, nivel));
  const klFace = (t, nivel) => (nivel === 1 ? clamp(5 * Math.cos(2 * Math.PI * t / KL_P), -1, 1) : nivel === 3 ? 1
    : lerp(clamp(5 * Math.cos(2 * Math.PI * Math.min(t, KL_WALK) / KL_P), -1, 1), 1, smooth(1.95, 2.2, t)));
  const klLandings = (nivel) => {
    const L = [];
    if (nivel === 1) for (let tl = 0.45; tl <= 3.8 + 1e-6; tl += 0.45) L.push({ t: tl, s: 1 });
    if (nivel === 2) {
      for (let tl = 0.45; tl <= 1.85 + 1e-6; tl += 0.45) L.push({ t: tl, s: 1 });
      for (let c = 0; c < KL_NCYC; c++) [0.30, 0.75, 1.30].forEach((u) => L.push({ t: KL_C0 + c * KL_CYC + u, s: u > 1 ? 1.2 : 1 }));
    }
    if (nivel === 3) { for (let tl = 0.45; tl <= 5.4 + 1e-6; tl += 0.45) L.push({ t: tl, s: 1 }); L.push({ t: 6.65, s: 2.4 }); }
    return L;
  };
  const KL_L = [1, 2, 3].map(klLandings);
  // Heel-toe point (N2, 2.0-3.8 s): in each 0.9 s window one foot points heel forward, taps, swings back to point the toe, taps;
  // the other stays planted.
  const klPoint = (t, i) => {
    const w = (t - 2.0) / KL_T;
    if (w < 0 || w >= 2 || Math.floor(w) % 2 !== i) return [0, 0];
    const v = w - Math.floor(w);
    const go = smooth(0, 0.12, v);
    const swing = smooth(0.45, 0.6, v);
    const lift = 1.6 * (0.5 - 0.5 * Math.cos(4 * Math.PI * v)) + 3 * Math.sin(Math.PI * go) + 3 * Math.sin(Math.PI * swing);
    return [5 * go - 9 * swing + 4 * smooth(0.9, 1.0, v), -lift];
  };
  function klompendans(t, nivel) {
    const T = KL_T;
    const paso = (q) => (q < 0.5
      ? [lerp(-3, 4, smooth(0, 0.5, q)), -11 * Math.sin(Math.PI * Math.pow(q / 0.5, 0.7))]
      : [lerp(4, -3, (q - 0.5) / 0.5), 0]);
    let feet = [paso((t / T) % 1), paso((t / T + 0.5) % 1)];
    let arms = HIP(t);
    let snap = null;
    let pw = 0;
    let k = 1;
    let d = 0;
    let cw = 0;
    if (nivel === 2) {
      pw = smooth(1.9, 2.05, t) * (1 - smooth(3.8, 3.95, t));
      if (pw > 0) feet = [lerpP(feet[0], klPoint(t, 0), pw), lerpP(feet[1], klPoint(t, 1), pw)];
      // partner-hold swing while pointing
      arms = lerpA(arms, KL_LINK(t), smooth(1.7, 1.95, t) * (1 - smooth(3.7, 3.95, t)));
      cw = smooth(3.75, 3.9, t);
      if (cw > 0) {   // stomp-stomp-clap: the planted stance, two stomps, then one knee rises high and the hands clap beneath it
        const { c, u, up } = klCycle(t);
        const r = c % 2;
        const stance = [[3.5, 0], [-3.5, 0]];
        const step = (i) => [stance[i][0], -klBump(u, i ? 0.5 : 0.05, i ? 0.75 : 0.30, 6)];
        const cyc = [0, 1].map((i) => lerpP(step(i), [8.5, -11.7], i === r ? up : 0));
        feet = [lerpP(feet[0], cyc[0], cw), lerpP(feet[1], cyc[1], cw)];
        const pulse = smooth(1.05, 1.12, u) * (1 - smooth(1.16, 1.24, u));
        const apart = 3.4 * (1 - pulse);
        const clap = [armTo(0, [5 - apart / 2, -14.5], -1), armTo(0, [5 + apart / 2, -14.5], -1)];
        arms = lerpA(arms, clap, up * cw);
        if (pulse > 0.05) snap = { at: [5, -14.5], dy: 0, flip: true, a: pulse };
      }
    }
    let lean = 3.2 * Math.cos(2 * Math.PI * t / T) * (1 - 0.8 * pw) * (1 - cw);
    let off = 0.5;
    if (nivel === 3) {   // side-steps: heavy lift and stomp, one foot per 0.45 s beat, facing front while circling
      const n = Math.floor(t / 0.45);
      const f = (t / 0.45) % 1;
      const lift = t < 5.4 ? 6.5 * Math.sin(Math.PI * f) : 0;
      feet = [[3.5, n % 2 === 0 ? -lift : 0], [-3.5, n % 2 === 1 ? -lift : 0]];
      lean = 2 * Math.cos(2 * Math.PI * t / T);
      const th = 1.5708 + 2 * Math.PI * (t >= 5.0 ? 0 : klPhase(t) / KL_MTURN);
      const ww = smooth(0.3, 0.9, t) * (1 - smooth(5.0, 5.5, t));
      // both arms straight, one sail each side, turning together
      arms = lerpA(HIP(t), [[th, th], [th - Math.PI, th - Math.PI]], ww);
      d = Math.cos(2 * Math.PI * t / KL_MP) * (1 - klFin3(t));
      k = 1 + 0.1 * d;
      off += 3.2 * d;
    }
    KL_L[nivel - 1].forEach((l) => { const a = t - l.t; if (a >= 0 && a < 0.14) off += 1.4 * (1 - a / 0.14); });
    if (nivel === 3 && t > 5.8) {   // deep knee-bend, then one big stomp
      const c = smooth(5.8, 6.2, t);
      const o = 6.5 * c;
      const lift = 9 * smooth(6.3, 6.55, t) * (1 - smooth(6.58, 6.65, t));
      feet = [[lerp(feet[0][0], 5, smooth(6.3, 6.55, t)), -o - lift], [lerp(feet[1][0], -3, c), -o]];
      feet[0][0] = lerp(feet[0][0], 3, 1 - smooth(6.3, 6.55, t));
      off = o + 1.2 * (smooth(6.63, 6.66, t) - smooth(6.66, 6.9, t));
      lean = 0;
      k = 1;
    }
    const x = klX(t, nivel);
    const sx = sxMin(klFace(t, nivel));
    const puffX = (l) => klX(l.t, nivel) + Math.sign(klFace(l.t, nivel) || 1) * 6;
    const puffs = KL_L[nivel - 1].filter((l) => t - l.t >= 0 && t - l.t < 0.45)
      .map((l) => ({ x: puffX(l), u: (t - l.t) / 0.45, s: l.s }));
    return { H: skel({ lean, feet, knees: [1, 1], arms }), x, off, k, sx, fase: t * 5, air: 0, puffs, snap };
  }

  // ── Camino · muiñeira: LIGHT and airy, the ONLY dance that hops; quick and bouncy, circling with depth.
  //    N1: small hops with forward kicks, one arm up / one out with snaps. N2: fast punteado steps, then one big split leap.
  //    N3: hop turns (each hop spins the body in the air), then two high side jumps with a heel click at the top;
  //    ends planted, arms out wide. ──
  const MU_H = 0.55;
  const MU_P = [2.8, 5.5, 4.4];
  const MU_R = [13, 15, 13];
  const MU_UP = [2.4, 3.0];
  const MU_OUT = [1.5, 1.6];
  // N3 side jumps: [start, x from, x to]; the jump lasts MU_JD s; planted from MU_STOP
  const MU_J = [[2.75, 0, 8], [3.7, 8, 0]];
  const MU_JD = 0.8;
  const MU_STOP = 4.5;
  const muFin = (t, nivel) => (nivel === 3 ? smooth(2.0, 2.6, t) : 0);
  const muTh = (t, nivel) => 2 * Math.PI * t / MU_P[nivel - 1];
  const muJx = (t) => {
    for (const [t0, a, b] of MU_J) if (t >= t0 && t < t0 + MU_JD) return lerp(a, b, smooth(0, 1, (t - t0) / MU_JD));
    return t >= MU_J[0][0] && t < MU_J[1][0] ? 8 : 0;
  };
  const muX = (t, nivel) => MU_R[nivel - 1] * (1 - muFin(t, nivel)) * Math.sin(muTh(t, nivel)) + (nivel === 3 ? muJx(t) : 0);
  const muFace = (t, nivel) => {
    if (nivel !== 3) return clamp(4 * Math.cos(muTh(t, nivel)), -1, 1);
    // hop turn: half a turn in the air on each of the first four hops
    const n = Math.floor(t / MU_H);
    const e = smooth(0.12, 0.88, (t / MU_H) % 1);
    return Math.cos(Math.PI * (n < 4 ? n + e : 4));
  };
  function muineira(t, nivel) {
    const fin = muFin(t, nivel);
    const d = Math.cos(muTh(t, nivel)) * (1 - fin);
    const k = 1 + 0.1 * d;
    const stop = nivel === 3 && t >= MU_STOP;
    let mode = "kick";
    let t0 = 0;
    let step = MU_H;
    let amp = 10;
    let side = 1;
    if (nivel === 2 && t >= 1.1 && t < 3.3) {   // eight quick little bounces
      mode = "punt";
      t0 = 1.1;
      step = MU_H / 2;
      amp = 4.5;
    } else if (nivel === 2 && t >= 3.3 && t < 4.4) {   // one big split leap (peak kept well inside the frame)
      mode = "leap";
      t0 = 3.3;
      step = 1.1;
      amp = 15;
    } else if (nivel === 3 && t >= MU_J[0][0]) {
      const j = MU_J.findIndex(([a]) => t >= a && t < a + MU_JD);
      if (j >= 0 && !stop) {   // high side jump, heels click at the top
        mode = "click";
        t0 = MU_J[j][0];
        step = MU_JD;
        amp = 14;
        side = MU_J[j][2] > MU_J[j][1] ? 1 : -1;
      } else { mode = "stand"; amp = 0; }
    }
    const n = Math.floor((t - t0) / step);
    const u = ((t - t0) / step) % 1;
    const s = Math.sin(Math.PI * u);
    const hopH = stop ? 0 : amp * 4 * u * (1 - u);
    const S = stop ? 0 : s;
    let feet;
    let sw = 0;
    let ck = 0;
    if (mode === "punt") {   // feet cross over and point while bouncing
      const fx = 4.5 * Math.cos(Math.PI * u) * (n % 2 ? 1 : -1);
      feet = [[fx, -3.5 * S], [-fx, -2 * S]];
    }
    else if (mode === "leap") {   // legs spread in the air
      sw = smooth(0.12, 0.38, u) * (1 - smooth(0.62, 0.88, u));
      feet = [[lerp(2, 11, sw), -lerp(5 * S, 6, sw)], [lerp(-2, -10, sw), -lerp(5 * S, 6, sw)]];
    } else if (mode === "click") {   // both feet meet to one side at the top of the jump
      ck = smooth(0.3, 0.42, u) * (1 - smooth(0.58, 0.7, u));
      feet = [lerpP([2.5, -5 * S], [side * 5.8 + 0.9, -10], ck), lerpP([-2.5, -5 * S], [side * 5.8 - 0.9, -10], ck)];
    } else if (mode === "stand") feet = [[3, 0], [-3, 0]];
    else {   // forward kick
      const nn = Math.floor(t / MU_H);
      const kick = nn % 2;
      feet = [[0, 0], [0, 0]];
      feet[kick] = [3 + 7 * S, -6 * S];
      feet[1 - kick] = [-2 - S, -5 * S];
    }
    const w = stop ? 1 : (Math.cos(Math.PI * t / MU_H) + 1) / 2;
    const wob = 0.08 * Math.sin(t * 9);
    const armAt = (mix, sway) => [lerp(MU_OUT[0], MU_UP[0], mix) + sway, lerp(MU_OUT[1], MU_UP[1], mix)];
    let arms = [armAt(w, wob), armAt(1 - w, -wob)];
    if (sw > 0) arms = lerpA(arms, [[2.8, 3.1], [-2.8, -3.1]], sw);
    // arms out wide at shoulder height from the jumps on
    if (nivel === 3) arms = lerpA(arms, [[1.57, 1.57], [-1.57, -1.57]], smooth(2.45, 2.75, t));
    let puffs;
    let snap = stop || sw > 0.2 ? null : w > 0.65 ? { i: 0, a: (w - 0.65) / 0.35 } : w < 0.35 ? { i: 1, a: (0.35 - w) / 0.35 } : null;
    if (nivel === 3) {
      // spark where the heels meet
      if (t >= 2.4) snap = ck > 0.5 ? { at: [side * 5.8, -10], dy: 0, a: (ck - 0.5) * 2 } : null;
      puffs = [];
      [MU_J[0][0] + MU_JD, MU_J[1][0] + MU_JD].forEach((tl) => {
        if (t - tl >= 0 && t - tl < 0.4) puffs.push({ x: muX(tl, 3), u: (t - tl) / 0.4, s: 0.7 });
      });
    }
    const off = 3.2 * d - hopH * k;
    return { H: skel({ feet, arms }), x: muX(t, nivel), off, k, sx: sxMin(muFace(t, nivel)), fase: t * 7, air: hopH / 10, puffs, snap };
  }
  // ── Baja California · calabaceado (the cowboy dance of the peninsula): thumbs on the belt.
  //    N1: heel stomps, alternating, with a little dust. N2: forward kicks and two full turns. N3: jumps with one arm waving. ──
  const CA_BELT = [[0.95, -0.75], [-0.95, 0.75]];
  const CA_HZ = [1.5, 1.4, 1.5];
  const CA_TURNS = [[1.7, 2.7], [3.6, 4.5]];   // N2: the two turns
  const CA_LEAP = [0.9, 4.6];   // N3: the jumping goes from here to here
  const CA_END = [3.7, 5.2, 5.6];   // from here on the dance settles into the closing stance
  function calabaceado(t, nivel) {
    const ph = Math.sin(t * CA_HZ[nivel - 1] * 2 * Math.PI);
    const a = Math.max(0, ph);
    const b = Math.max(0, -ph);
    const r = Math.abs(ph);
    const rest = smooth(CA_END[nivel - 1], CA_END[nivel - 1] + 0.4, t);
    const live = 1 - rest;
    let feet = [[4 + 6 * a * live, -3 * a * live], [-4 + 6 * b * live, -3 * b * live]];
    let arms = CA_BELT;
    let off = -1.5 * r * live;
    let sx = 1;
    let lean = 0;
    let air = 0;
    let puffs;
    if (nivel === 1) {
      puffs = [];
      for (let n = 1; n < 6; n++) {
        const ts = (n - 0.5) / (2 * CA_HZ[0]);   // a stomp each time a foot comes down
        if (t - ts >= 0 && t - ts < 0.4) puffs.push({ x: n % 2 ? 4 : -4, u: (t - ts) / 0.4, s: 0.6 });
      }
    }
    if (nivel === 2) {
      feet = [[4 + 11 * a * live, -8 * a * live], [-4 - 9 * b * live, -9 * b * live]];
      off = -3.5 * r * live;
      const turn = CA_TURNS.reduce((sum, [from, to]) => sum + smooth(from, to, t), 0) * 2 * Math.PI;
      sx = Math.cos(turn);
    }
    if (nivel === 3) {
      const jumping = smooth(CA_LEAP[0], CA_LEAP[0] + 0.3, t) * (1 - smooth(CA_LEAP[1], CA_LEAP[1] + 0.3, t));
      const u = (t % 0.7) / 0.7;
      air = 4 * u * (1 - u) * jumping;
      feet = [lerpP(feet[0], [3, -9 * air], jumping), lerpP(feet[1], [-3, -9 * air], jumping)];
      off = -3.5 * air - 1.5 * r * live * (1 - jumping);   // 3.5: the head and the raised hand stay inside the frame of Mi monito
      const wave = 1.8 + 0.3 * Math.sin(t * 11);   // the hand waves beside the head, not straight up (it would leave the frame)
      arms = [[0, 0], CA_BELT[1]];
      arms[0] = [lerp(CA_BELT[0][0], wave, jumping), lerp(CA_BELT[0][1], wave + 0.35, jumping)];
      lean = 1.5 * jumping * Math.sin(t * 5.5);
    }
    return { H: skel({ lean, feet, arms }), x: 0, off, k: 1, sx: sxMin(sx), fase: t * 8, air, puffs };
  }
  const ZONAS = {
    yucatan: { f: jarana, dur: [2.2, 5.0, 7.0], props: [[], [], ["baile_charola"]] },
    holanda: { f: klompendans, dur: [3.8, 7.0, 7.2], props: [[], [], []] },
    camino_primitivo: { f: muineira, dur: [2.8, 5.5, 5.4], props: [[], [], []] },
    baja_california: { f: calabaceado, dur: [3.0, 5.4, 6.0], props: [[], [], []] },
  };
  const ahora = () => (typeof performance !== "undefined" ? performance.now() : Date.now());
  // reduced motion: one still pose, taken at this fraction of the dance, held this long
  const STILL_MS = 900;
  const STILL_AT = 0.45;

  /** Poses `mono` (from CORREDOR.monito) with one frame of a dance. `base` = where the caller placed it ({x, y, k});
   *  the dance moves around that point. */
  function pon(mono, r, base) {
    const k = r.k || 1;
    const sx = r.sx === undefined ? 1 : r.sx;
    mono.poseH(r.H, "baila", r.fase || 0);
    mono.coloca(base.x + (r.x || 0) * base.k, base.y + (r.off || 0) * base.k, k * base.k, sx);
  }

  /** The dust puffs and the finger-snap mark of a frame, in `capa` (a group already placed and scaled like the runner). */
  function marcas(capa) {
    const puffs = [0, 1, 2, 3].map(() => {
      const g = el("g", { opacity: 0 }, capa);
      [0, 1, 2].forEach(() => el("circle", { r: 2, fill: "var(--ink)" }, g));
      return g;
    });
    const snap = el("path", {
      d: "M0 -4L0 -9M-3.5 -3L-7 -6.5M3.5 -3L7 -6.5",
      stroke: "var(--ink)",
      "stroke-width": 1.3,
      "stroke-linecap": "round",
      fill: "none",
      opacity: 0,
    }, capa);
    return (r, t) => {
      const x = r.x || 0;
      const off = r.off || 0;
      const k = r.k || 1;
      const sx = r.sx === undefined ? 1 : r.sx;
      puffs.forEach((g, i) => {
        const p = r.puffs && r.puffs[i];
        if (!p) { g.setAttribute("opacity", 0); return; }
        g.setAttribute("opacity", (0.4 * (1 - p.u)).toFixed(2));
        [...g.children].forEach((ci, j) => {
          const dir = j - 1;
          ci.setAttribute("cx", (p.x + dir * (2 + 7 * p.u) * p.s).toFixed(1));
          ci.setAttribute("cy", (2.5 - 2.5 * p.u * p.s * (j === 1 ? 1.6 : 0.6)).toFixed(1));
          ci.setAttribute("r", ((1.3 + 2.4 * p.u) * p.s).toFixed(2));
        });
      });
      if (r.snap) {
        const h = r.snap.at || r.H.lados[r.snap.i].mano;
        const flick = Math.sin(t * 70) > -0.2 ? 1 : 0.15;
        const sparkX = (x + k * sx * h[0]).toFixed(1);
        const sparkY = (off + k * h[1] + (r.snap.dy === undefined ? -3 : r.snap.dy)).toFixed(1);
        snap.setAttribute("transform", `translate(${sparkX} ${sparkY})${r.snap.flip ? " scale(1 -1)" : ""}`);
        snap.setAttribute("opacity", (clamp(r.snap.a * 1.5, 0, 1) * flick).toFixed(2));
      } else snap.setAttribute("opacity", 0);
    };
  }

  /** The dances are written with the monito's bones (MM). Another body (the tall «figura» of Mi monito: hip -39, shoulder -55,
   head at -68) gets the same pose rebuilt on its own bones: same joint angles, legs/torso/arms stretched to its lengths, and the travel
   and jumps scaled like the legs. Without this the body danced at monito size while the head stayed at the figura's height,
   floating above it. */
  function aCuerpo(r, B) {
    if (!B || B === MM) return r;
    const sL = B.muslo / MM.muslo;
    const sT = (B.hombro - B.cadera) / (MM.hombro - MM.cadera);
    const sA = B.brazo / MM.brazo;
    const H = r.H;
    const cadera = [H.cadera[0] * sL, B.cadera];
    const hombro = [cadera[0] + (H.hombro[0] - H.cadera[0]) * sT, cadera[1] + (H.hombro[1] - H.cadera[1]) * sT];
    const de = (o, p, q, s) => [q[0] + (p[0] - o[0]) * s, q[1] + (p[1] - o[1]) * s];
    const lados = H.lados.map((l) => ({
      rodilla: de(H.cadera, l.rodilla, cadera, sL),
      pie: de(H.cadera, l.pie, cadera, sL),
      codo: de(H.hombro, l.codo, hombro, sA),
      mano: de(H.hombro, l.mano, hombro, sA),
    }));
    const out = { ...r, H: { cadera, hombro, lados }, x: (r.x || 0) * sL, off: (r.off || 0) * sL };
    if (r.puffs) out.puffs = r.puffs.map((p) => ({ ...p, x: p.x * sL }));
    if (r.snap && r.snap.at) out.snap = { ...r.snap, at: [r.snap.at[0] * sL, r.snap.at[1] * sL] };
    return out;
  }

  const SITIO_X = 0.3, SITIO_MAX = 5;   // `enSitio`: how much of the sideways travel is kept, and its limit (monito units)

  /** Plays one dance once on `mono` (a runner from CORREDOR.monito/figura; `svgPadre` = the svg it was drawn in) and restores it standing
   ("quieto") at the end. `zona` = yucatan | holanda | camino_primitivo | baja_california,
   `nivel` = 1..3. Options: `alTerminar()`, `quieto` (reduced motion:
   one still mid-dance pose for ~900 ms, no motion), `base` {x, y, k} (where the caller placed the runner; default 0, 0, 1; its `lado` is
   not touched), `enSitio` (keep the dance on the spot: the sideways travel, up to +-16 units, is cut to +-SITIO_MAX so crowded neighbours
   (the group row) do not run into each other; the body, the jumps and the look stay as in the sample). Jarana 3 swaps in a twin of the
   runner carrying the tray instead of the hat (the original is hidden meanwhile). Returns `cancelar()`, which stops and restores right
   away (without calling `alTerminar`). */
  function animar(mono, svgPadre, zona, nivel, { alTerminar, quieto = false, enSitio = false, base: b } = {}) {
    const Z = ZONAS[zona];
    const dur = Z && Z.dur[nivel - 1];
    const base = { x: 0, y: 0, k: 1, ...b };
    let fin = false;
    let raf = 0;
    let plazo = 0;
    let gemelo = null;
    let capa = null;
    const restaura = () => {
      if (gemelo) { gemelo.g.remove(); mono.g.removeAttribute("display"); }
      if (capa) capa.remove();
      mono.pose("quieto");
      mono.coloca(base.x, base.y, base.k, 1);
    };
    const cancelar = () => {
      if (fin) return;
      fin = true;
      if (raf && typeof cancelAnimationFrame === "function") cancelAnimationFrame(raf);
      clearTimeout(plazo);
      restaura();
    };
    if (!dur) { fin = true; if (alTerminar) alTerminar(); return () => {}; }
    let cuerpo = mono;
    const q = mono.quien || {};
    const tienePieza = Z.props[nivel - 1].length > 0 && typeof VESTUARIO !== "undefined";
    if (tienePieza) {   // the hat comes off and the prop goes on: a twin with the new outfit takes the runner's place
      const quita = new Set(Z.props[nivel - 1].map(CORREDOR.ranuraDe));
      const viste = (q.viste || []).filter((id) => !quita.has(CORREDOR.ranuraDe(id))).concat(Z.props[nivel - 1]);
      gemelo = CORREDOR[mono.d.nombre === "figura" ? "figura" : "monito"](mono.g.parentNode, { ...q, viste });
      mono.g.parentNode.insertBefore(gemelo.g, mono.g.nextSibling);
      mono.g.setAttribute("display", "none");
      cuerpo = gemelo;
    }
    capa = el("g", { transform: `translate(${base.x} ${base.y}) scale(${base.k})` }, svgPadre);
    const dibuja = marcas(capa);
    const cuadro = (t) => {
      const r0 = Z.f(t, nivel);
      const r1 = enSitio ? { ...r0, x: clamp((r0.x || 0) * SITIO_X, -SITIO_MAX, SITIO_MAX) } : r0;
      const r = aCuerpo(r1, cuerpo.d.M);
      pon(cuerpo, r, base);
      dibuja(r, t);
    };
    const termina = () => { if (fin) return; fin = true; restaura(); if (alTerminar) alTerminar(); };
    if (quieto) { cuadro(dur * STILL_AT); plazo = setTimeout(termina, STILL_MS); return cancelar; }
    const t0 = ahora();
    const paso = () => {
      if (fin) return;
      const t = (ahora() - t0) / 1000;
      if (t >= dur) { termina(); return; }
      cuadro(t);
      raf = requestAnimationFrame(paso);
    };
    cuadro(0);
    raf = requestAnimationFrame(paso);
    return cancelar;
  }

  return { ...ZONAS, animar, aCuerpo, skel, armTo, smooth, clamp, lerp, lerpP, lerpA, sxMin, MM };
})();
