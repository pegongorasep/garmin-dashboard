// Tu viaje (Progreso › Tu viaje): el mapa, la ruta, el corredor (dibujado en corredor.js), la fila de rutas y cuándo salen las escenas
// (que se dibujan en escenas.js). Se pide solo al abrir el segmento (vista_progreso.js).
// Python decide el estado y los textos (GET /api/viaje); aquí solo se dibuja. Sin librerías. Colores solo con variables de tokens.css.
const VIAJE = (() => {
  const W = 400, H = 390;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  // ── dibujos: base en (0,0), hacia arriba; los colores son variables --viaje-* ──
  const col = (f) => "var(--" + "viaje-" + f + ")";   // --viaje-i1…i8, mar, tierra… (tokens.css)
  const r = (x, y, w, hh, f) => `<rect x="${x}" y="${y}" width="${w}" height="${hh}" fill="${col(f)}"/>`;
  const p = (d, f) => `<path d="${d}" fill="${col(f)}"/>`;
  const c = (x, y, q, f) => `<circle cx="${x}" cy="${y}" r="${q}" fill="${col(f)}"/>`;
  const linea = (d, f, w = 2) => `<path d="${d}" fill="none" stroke="${col(f)}" stroke-width="${w}" stroke-linecap="round"/>`;
  const palma = (x, y, k = 1) => `<g transform="translate(${x} ${y}) scale(${k})">${linea("M0 0Q3 -10 0 -20", "i8", 3)}${linea("M0 -20Q-9 -27 -13 -17M0 -20Q9 -27 13 -17M0 -20Q-5 -32 -12 -28M0 -20Q5 -32 12 -28", "i7", 3)}</g>`;
  const puerta = (x) => p(`M${x - 4} 0V-8A4 4 0 0 1 ${x + 4} -8V0Z`, "i8");
  const DIB = {
    merida: r(-16, -18, 32, 18, "i1") + r(-16, -32, 9, 32, "i1") + r(7, -32, 9, 32, "i1") + p("M-17 -32L-11.5 -39L-6 -32ZM6 -32L11.5 -39L17 -32Z", "i4") + puerta(0) + c(0, -16, 3, "i2"),
    faro: p("M-8 0L-5 -34H5L8 0Z", "i6") + p("M-7.3 -8L-6.6 -16H6.6L7.3 -8ZM-5.9 -24L-5.2 -31H5.2L5.9 -24Z", "i4") + r(-5, -40, 10, 7, "i3") + p("M-7 -40L0 -47L7 -40Z", "i4"),
    templo: r(-18, -6, 36, 6, "i2") + r(-14, -12, 28, 6, "i1") + r(-9, -26, 18, 14, "i1") + r(-3, -22, 6, 10, "i8") + r(-11, -29, 22, 4, "i2") + c(0, -36, 5, "i3"),
    convento: r(-20, -16, 40, 16, "i3") + r(-9, -28, 18, 28, "i3") + p("M-10 -28L0 -38L10 -28Z", "i6") + [-17, -9, 3, 11].map((x) => p(`M${x} 0V-7A3 3 0 0 1 ${x + 6} -7V0Z`, "i6")).join("") + c(0, -20, 3, "i6"),
    piramide: [[-24, 0], [-20, -7], [-16, -14], [-12, -21], [-8, -28]].map(([x, y], i) => r(x, y - 7, -2 * x, 7, i % 2 ? "i1" : "i2")).join("") + r(-4, -35, 8, 35, "i6") + r(-7, -43, 14, 8, "i1") + r(-2.5, -41, 5, 6, "i8"),
    uxmal: p("M-22 0Q-20 -32 -9 -36H9Q20 -32 22 0Z", "i2") + p("M-5 0L-3 -36H3L5 0Z", "i1") + r(-9, -45, 18, 9, "i1") + r(-2.5, -43, 5, 7, "i8"),
    baluarte: p("M-24 0L-20 -18H20L24 0Z", "i2") + [-20, -11, -2, 7, 15].map((x) => r(x, -23, 5, 6, "i2")).join("") + r(-5, -34, 10, 14, "i1") + p("M-6 -34Q0 -43 6 -34Z", "i4") + puerta(0),
    playa: p("M-24 0Q0 -9 24 0Z", "i3") + palma(-11, -3, 1.2) + linea("M9 -3L13 -22", "i6", 2) + p("M0 -19Q11 -35 26 -15Q13 -22 0 -19Z", "i4") + p("M9 -21Q12 -28 15 -27Q19 -24 18 -18Q13 -21 9 -21Z", "i6"),
    cenote: `<ellipse cx="0" cy="-7" rx="22" ry="10" fill="${col("i2")}"/><ellipse cx="0" cy="-5" rx="17" ry="7" fill="${col("i5")}"/>` + linea("M-15 -12V-5M-9 -15V-7M10 -15V-6M15 -12V-7", "i7", 2.5),
    pueblo: r(-14, -12, 14, 12, "i6") + p("M-16 -12L-7 -20L2 -12Z", "i4") + r(2, -9, 11, 9, "i1") + p("M0 -9L7.5 -16L15 -9Z", "i8") + r(-9, -7, 4, 7, "i8"),
    laguna: `<ellipse cx="0" cy="-6" rx="26" ry="8" fill="${col("i5")}"/>` + r(-16, -9, 24, 2, "i8") + r(-15, -9, 2, 7, "i8") + r(5, -9, 2, 7, "i8") + palma(17, -5, 1.1),
    // Holanda
    binnenhof: r(-12, -12, 24, 12, "i1") + p("M-14 -12L0 -29L14 -12Z", "i8") + r(-21, -22, 6, 22, "i2") + r(15, -22, 6, 22, "i2") + p("M-22 -22L-18 -34L-14 -22ZM14 -22L18 -34L22 -22Z", "i4") + puerta(0) + c(0, -17, 2.5, "i3"),
    molino: p("M-8 0L-5 -22H5L8 0Z", "i1") + p("M-6 -22L0 -29L6 -22Z", "i4") + linea("M-18 -40L18 -8M18 -40L-18 -8", "i8", 2.4) + c(0, -24, 3, "i2") + puerta(0),
    tulipanes: [[-11, 22, "i4"], [0, 27, "i3"], [11, 20, "i4"]].map(([x, a, f]) => linea(`M${x} 0V-${a}`, "i7", 2.2) + p(`M${x - 5} -${a} Q${x - 5} -${a + 10} ${x} -${a + 10} Q${x + 5} -${a + 10} ${x + 5} -${a} Q${x} -${a - 4} ${x - 5} -${a}Z`, f)).join("") + p("M0 -2Q-9 -9 -17 -7Q-9 -2 0 -2Z", "i7"),
    canal: [[-21, 9, 24, "i4"], [-11, 10, 31, "i1"], [0, 9, 21, "i2"], [10, 11, 28, "i8"]].map(([x, w, a, f]) => r(x, -a, w, a, f) + p(`M${x - 1} -${a}L${x + w / 2} -${a + 6}L${x + w + 1} -${a}Z`, "i6") + r(x + w / 2 - 1.5, -a + 6, 3, 4, "i6")).join("") + r(-23, -3, 46, 3, "i5"),
    barca: `<ellipse cx="0" cy="-3" rx="24" ry="5" fill="${col("i5")}"/>` + r(-7, -22, 14, 12, "i6") + p("M-10 -22L0 -33L10 -22Z", "i3") + p("M-17 -9H17L12 -2Q0 1 -12 -2Z", "i8") + linea("M11 -8L17 -30", "i8", 2),
    puente: r(-24, -13, 48, 6, "i2") + r(-24, -7, 48, 7, "i1") + [-20, -5, 10].map((x) => p(`M${x} 0V-3A5 5 0 0 1 ${x + 10} -3V0Z`, "i5")).join("") + r(14, -30, 7, 17, "i2") + p("M13 -30L17.5 -39L22 -30Z", "i4"),
    torre: r(-6, -26, 12, 26, "i4") + r(-5, -34, 10, 8, "i1") + p("M-6 -34L0 -50L6 -34Z", "i8") + c(0, -14, 3, "i6") + p("M-3 0V-6A3 3 0 0 1 3 -6V0Z", "i8"),
    dique: `<path d="M-24 -3Q-18 -8 -12 -3T0 -3T12 -3T24 -3" fill="none" stroke="${col("i5")}" stroke-width="2" stroke-linecap="round"/>` + p("M-24 0H24L21 -8H-21Z", "i2") + r(-21, -10, 42, 2, "i1") + r(-4, -26, 8, 16, "i1") + p("M-6 -26L0 -34L6 -26Z", "i4"),
  };
  const dib = (nombre) => DIB[nombre] || "";
  const DECO = {
    ceiba: () => linea("M0 0V-9", "i8", 2.5) + c(0, -12, 7, "mata2") + c(-5, -9, 5, "mata") + c(5, -9, 5, "mata"),
    agave: () => linea("M0 0L-7 -7M0 0L-3 -10M0 0L3 -10M0 0L7 -7", "mata2", 2.5),
    flamenco: () => linea("M0 0V-11M3 0V-11", "rosa", 1.3) + `<ellipse cx="3" cy="-14" rx="8" ry="5" fill="${col("rosa")}"/>` + linea("M-3 -15Q-9 -18 -5 -23Q-2 -27 -6 -28", "rosa", 2.4),
    lancha: () => p("M-14 -5H14L9 2H-9Z", "i6") + p("M-8 -5V-10H3V-5Z", "i4"),
    tulipan: () => linea("M0 0V-9", "i7", 2) + p("M-4.5 -9Q-4.5 -18 0 -18Q4.5 -18 4.5 -9Q0 -6 -4.5 -9Z", "rosa") + p("M0 -3Q-6 -8 -10 -6Q-5 -2 0 -3Z", "mata2"),
    vaca: () => `<ellipse cx="0" cy="-9" rx="10" ry="5.5" fill="${col("i6")}"/>` + c(-11, -11, 3.6, "i6") + c(3, -10, 2.6, "i8") + c(-4, -7, 1.8, "i8") + linea("M-6 -4V0M6 -4V0", "i8", 2),
    velero: () => p("M-12 -1H12L8 5H-8Z", "i8") + linea("M0 -1V-23", "i8", 1.6) + p("M2 -22V-4H13Z", "i6") + p("M-2 -19V-4H-10Z", "i6"),
  };

  // ── geometría ──
  const azar = (s) => () => (s = Math.imul(s ^ (s >>> 15), 1 | s), s ^= s + Math.imul(s ^ (s >>> 7), 61 | s), ((s ^ (s >>> 14)) >>> 0) / 4294967296);
  function cat(P, n, cerr) {   // curva suave (Catmull-Rom) por los puntos P
    const o = [], L = P.length, g = (i) => (cerr ? P[(i + L) % L] : P[Math.max(0, Math.min(L - 1, i))]);
    for (let i = 0; i < (cerr ? L : L - 1); i++) {
      const [a, b, q, d] = [g(i - 1), g(i), g(i + 1), g(i + 2)];
      for (let k = 0; k < n; k++) {
        const t = k / n, f = (j) => 0.5 * (2 * b[j] + (q[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * q[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * q[j] + d[j]) * t * t * t);
        o.push([f(0), f(1)]);
      }
    }
    if (!cerr) o.push(P[L - 1]);
    return o;
  }
  const dd = (P) => "M" + P.map((q) => q[0].toFixed(1) + " " + q[1].toFixed(1)).join("L");
  const dentro = (x, y, P) => {
    let z = false;
    for (let i = 0, j = P.length - 1; i < P.length; j = i++) {
      const [a, b] = P[i], [e, f] = P[j];
      if ((b > y) !== (f > y) && x < ((e - a) * (y - b)) / (f - b) + a) z = !z;
    }
    return z;
  };
  function proy(pts, lat, mx, my, baja = 16) {   // longitud/latitud -> el cuadro del mapa, `baja` unidades bajo el centro
    const k = Math.cos((lat * Math.PI) / 180), X = pts.map((q) => q[0] * k), Y = pts.map((q) => -q[1]);
    const a = Math.min(...X), b = Math.max(...X), e = Math.min(...Y), f = Math.max(...Y);
    const s = Math.min((W - 2 * mx) / Math.max(b - a, 0.05), (H - 2 * my) / Math.max(f - e, 0.05));
    return (x, y) => [W / 2 + (x * k - (a + b) / 2) * s, H / 2 + baja + (-y - (e + f) / 2) * s];
  }
  function camino(R, ini, pr) {   // el trazo de la ruta (curvo) y cómo ubicar un km sobre él
    const N = [ini, ...R.paradas].map((q) => pr(q.lon, q.lat)), P = [N[0]];
    for (let i = 0; i < N.length - 1; i++) {
      const [a, b] = [N[i], N[i + 1]], dx = b[0] - a[0], dy = b[1] - a[1];
      [[0.3, 0.1], [0.68, -0.09]].forEach(([t, o]) => { o *= i % 2 ? -1 : 1; P.push([a[0] + dx * t - dy * o, a[1] + dy * t + dx * o]); });
      P.push(b);
    }
    const n = 10, S = cat(P, n), ks = [0, ...R.paradas.map((q) => q.km)], paso = 3 * n;
    return { S, N, en: (k) => {
      k = Math.min(Math.max(k, 0), R.km);
      let i = 0;
      while (i < ks.length - 2 && k > ks[i + 1]) i++;
      const u = (i + (k - ks[i]) / (ks[i + 1] - ks[i])) * paso, j = Math.min(Math.floor(u), S.length - 2), t = u - j;
      const q = [S[j][0] + (S[j + 1][0] - S[j][0]) * t, S[j][1] + (S[j + 1][1] - S[j][1]) * t];
      return { q, j, hecho: [...S.slice(0, j + 1), q] };
    } };
  }

  /** Los trozos del recorrido del grupo, uno tras otro (cada uno de su largo en km) y un punto claro en cada unión. Python manda el orden. */
  function trozos(C, tramos, km) {
    let a = 0, s = "", uniones = "";
    tramos.filter((t) => t.km > 0).forEach((t, i, v) => {
      const b = i === v.length - 1 ? km : Math.min(a + t.km, km);
      if (b <= a) return;
      const A = C.en(a), B = C.en(b), P = [A.q, ...C.S.slice(A.j + 1, B.j + 1), B.q];
      s += `<path d="${dd(P)}" fill="none" stroke="${col(t.color)}" stroke-width="6" stroke-linecap="butt" stroke-linejoin="round"/>`;
      if (i < v.length - 1 && b < km) uniones += `<circle cx="${B.q[0].toFixed(1)}" cy="${B.q[1].toFixed(1)}" r="4" fill="var(--surface)"/>`;
      a = b;
    });
    return s + uniones;
  }

  /** La línea recorrida hasta `km`: entera o, en el grupo, por tramos de colores. */
  function hechoSVG(C, km, tramos) {
    const P = dd(C.en(km).hecho);
    return `<path d="${P}" fill="none" stroke="${col("camino")}" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/>`
      + (tramos ? trozos(C, tramos, km) : `<path d="${P}" fill="none" stroke="var(--accent)" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>`);
  }
  /** Dónde se paran los corredores para el punto `q` del camino sin salirse por los lados. `c` = lo que ocupan ({x0, x1, y0, y1}). */
  const ancla = (q, c) => [Math.min(Math.max(q[0], 4 - c.x0), W - 4 - c.x1), q[1]];
  const ocupa = ([x, y], c) => ({ x0: x + c.x0, x1: x + c.x1, y0: y + c.y0, y1: y + c.y1 });
  const chocan = (a, b) => a.x0 < b.x1 && a.x1 > b.x0 && a.y0 < b.y1 && a.y1 > b.y0;

  /** La esquina para `n` botones de 44 px: abajo a la izquierda o a la derecha, o bajo las etiquetas de arriba. La que no tape a los
   *  corredores y tape menos lugares y camino. -> {id: "ai" | "ad" | "si" | "sd", x0, y0, x1, y1} */
  function esquina({ n, k }, cuerpo, cam) {
    const w = (n * 44 + (n - 1) * 4) * k, alto = 44 * k, m = 8 * k, arriba = 60 * k;
    const cajas = [["ai", m, H - m - alto], ["ad", W - m - w, H - m - alto], ["si", m, arriba], ["sd", W - m - w, arriba]]
      .map(([id, x0, y0]) => ({ id, x0, y0, x1: x0 + w, y1: y0 + alto }));
    const peso = (b) => (cuerpo && chocan(b, cuerpo) ? 1000 : 0)
      + 10 * cam.N.filter(([x, y]) => chocan(b, { x0: x - 16, x1: x + 16, y0: y - 40, y1: y + 8 })).length
      + cam.S.filter(([x, y]) => x > b.x0 && x < b.x1 && y > b.y0 && y < b.y1).length;
    return cajas.reduce((a, b) => (peso(b) < peso(a) ? b : a));
  }

  /** El mapa en SVG. `rs` = rutas que se dibujan, `ruta` = la de la persona, `km` = lo que lleva, `todo` = todas las rutas del país.
   *  `tramos` (grupo, opcional) = [{km, color: "g1"…"g12"|"g0"}]: lo recorrido se pinta por tramos seguidos, cada uno de su largo.
   *  `geo` (solo con una ruta): {cuerpo} = lo que ocupan los corredores, para que las etiquetas no queden debajo; aquí se le pone `C`,
   *  el camino. Los corredores se dibujan aparte (`ponerCorredor`). Con `geo.rep` ({n, k}: cuántos botones de repetir y unidades del mapa por
   *  px) aquí se escoge su esquina (`geo.esquina`) y las etiquetas tampoco quedan debajo. */
  function mapaSVG(d, rs, ruta, km, todo, alt, tramos, geo = {}) {
    const mp = d.mapa, ini = mp.inicio;
    const pts = [[ini.lon, ini.lat], ...rs.flatMap((x) => x.paradas.map((s) => [s.lon, s.lat]))];
    const pr = proy(pts, ini.lat, todo ? 48 : 66, todo ? 64 : 84, todo ? 16 : 50);   // una sola ruta va más abajo: arriba cabe el corredor
    const T = cat(mp.costa.map((q) => pr(...q)), 6, true), A = mp.agua && cat(mp.agua.map((q) => pr(...q)), 6, true);
    const cams = rs.map((x) => camino(x, ini, pr)), C = todo ? null : cams[0];
    const tierra = (x, y) => dentro(x, y, T) && !(A && dentro(x, y, A));
    const obst = [...cams.flatMap((q) => q.S), ...cams.flatMap((q) => q.N.flatMap((n) => [n, [n[0], n[1] - 24], [n[0] - 24, n[1] + 12], [n[0] + 24, n[1] + 12]]))];
    const sem = (ruta ? ruta.id : "x"), a = azar(sem.charCodeAt(0) * 977 + (sem.charCodeAt(1) || 0) * 31 + (todo ? 5 : 0) + 7);
    let deco = "", mar = "", nm = 0;
    const pu = [pr(mp.isla[0], mp.isla[1])];
    for (let i = 0; i < 260; i++) {
      const x = 14 + a() * (W - 28), y = 62 + a() * (H - 76), u = a();
      if (obst.some((o) => Math.hypot(o[0] - x, o[1] - y) < 26) || pu.some((o) => Math.hypot(o[0] - x, o[1] - y) < 30)) continue;
      if (tierra(x, y)) {
        if ([[18, 0], [-18, 0], [0, 12]].some(([m, n]) => !tierra(x + m, y + n))) continue;
        pu.push([x, y]);
        const f = DECO[mp.deco[u < 0.6 ? 0 : 1]];
        if (f) deco += `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${(0.8 + u * 0.4).toFixed(2)})">${f()}</g>`;
      } else if (x > 26 && x < W - 26 && ![[24, 0], [-24, 0], [0, 18], [0, -26]].some(([m, n]) => tierra(x + m, y + n))) {
        pu.push([x, y]);
        const f = nm < 2 ? DECO[mp.mar[nm++]] : null;
        mar += f ? `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)})"><g class="v-flota">${f()}</g></g>`
          : `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)})"><path class="v-ola" d="M-11 0q5.5 -6 11 0t11 0" fill="none" stroke="${col("mar2")}" stroke-width="2.5" stroke-linecap="round"/></g>`;
      }
    }
    const [ix, iy] = pr(mp.isla[0], mp.isla[1]), [jx, jy] = pr(mp.isla[0] + mp.isla[2], mp.isla[1] + mp.isla[3]);
    let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(alt)}"><rect width="${W}" height="${H}" fill="${col("mar")}"/>`
      + `<path d="${dd(T)}Z" fill="${col("tierra")}" stroke="${col("mar2")}" stroke-opacity=".45" stroke-width="22" stroke-linejoin="round"/>`
      + `<path d="${dd(T)}Z" fill="${col("tierra")}" stroke="${col("orilla")}" stroke-width="9" stroke-linejoin="round"/><path d="${dd(T)}Z" fill="${col("tierra")}"/>`
      + `<ellipse cx="${ix.toFixed(1)}" cy="${iy.toFixed(1)}" rx="${Math.abs(jx - ix).toFixed(1)}" ry="${Math.abs(jy - iy).toFixed(1)}" fill="${col("tierra")}" stroke="${col("orilla")}" stroke-width="4"/>`
      + (A ? `<path d="${dd(A)}Z" fill="${col("mar")}" stroke="${col("orilla")}" stroke-width="3"/>` : "") + mar + deco;
    cams.forEach((q, i) => {
      const hecha = todo && rs[i].hecha;
      s += `<path d="${dd(q.S)}" fill="none" stroke="${col(hecha ? "camino" : "falta")}" stroke-width="${hecha ? 6 : 5}" stroke-linecap="round"${hecha ? "" : ' stroke-dasharray="1 11"'}/>`;
    });
    geo.C = C;
    if (C) s += `<g class="v-hecho">${hechoSVG(C, km, tramos)}</g>`;
    const cuerpo = C && geo.cuerpo ? ocupa(ancla(C.en(km).q, geo.cuerpo), geo.cuerpo) : null;
    const rep = C && geo.rep ? esquina(geo.rep, cuerpo, cams[0]) : null;
    if (rep) geo.esquina = rep.id;
    // lugares: la etiqueta busca un sitio donde no choque con otra
    const cajas = [], choca = (x, y, w) => cajas.some((b) => Math.abs(b[0] - x) < (b[2] + w) / 2 + 2 && Math.abs(b[1] - y) < 13);
    rs.forEach((x, i) => cams[i].N.forEach((n, j) => { if (!todo || !j || j === cams[i].N.length - 1) cajas.push([n[0], n[1] - 9, 26], [n[0], n[1] - 20, 26]); }));
    const ya = new Set();
    const lug = (nombre, [x, y], dibujo, k, on, grande) => {
      if (ya.has(nombre)) return "";
      ya.add(nombre);
      const tx = nombre + (todo || !k ? "" : ` · ${k}`), aw = tx.length * 6.4, es = todo ? 0.62 : grande ? 1.15 : 0.82;
      const sitios = [[x, y + 20], [x + aw / 2 + 14, y + 4], [x - aw / 2 - 14, y + 4], [x, y + 32], [x + aw / 2 + 20, y + 16], [x - aw / 2 - 20, y + 16], [x, y - 44],
        [x, y + 46], [x + aw / 2 + 30, y - 18], [x - aw / 2 - 30, y - 18], [x, y - 76],
        [x + aw / 2 + 12, y - 10], [x - aw / 2 - 12, y - 10], [x + aw / 2 + 50, y + 4], [x - aw / 2 - 50, y + 4], [x, y + 60], [x, y - 58], [x + 30, y - 44], [x - 30, y - 44]]
        .map(([m, o]) => [Math.min(Math.max(m, aw / 2 + 5), W - aw / 2 - 5), o]);
      const libre = ([m, o]) => o > 10 && o < H - 6 && ![cuerpo, rep].some((b) => b && chocan(b, { x0: m - aw / 2, x1: m + aw / 2, y0: o - 10, y1: o + 3 }));
      // el primer sitio sin choques; si no hay, el libre del corredor que menos se encime (pesa más tapar otra etiqueta que un dibujo)
      const estorba = ([m, o]) => cajas.reduce((a, b) => a + (Math.abs(b[1] - o + 4) < 13 ? Math.max(0, (b[2] + aw) / 2 + 2 - Math.abs(b[0] - m)) * (b[3] || 1) : 0), 0);
      const [lx, ly] = sitios.find((q) => libre(q) && !choca(q[0], q[1] - 4, aw)) || sitios.filter(libre).sort((a, b) => estorba(a) - estorba(b))[0] || sitios[0];
      cajas.push([lx, ly - 4, aw, 10]);
      const tapa = [x - 27 * es, y - 7 - 51 * es, x + 27 * es, y - 7 + 2 * es].map((q) => q.toFixed(1)).join(" ");   // lo que ocupa el dibujo
      return `<g class="v-lugar" data-km="${k}" data-nombre="${esc(nombre)}"><circle class="v-punto" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="6" fill="${on ? "var(--accent)" : "var(--surface)"}" stroke="var(--surface)" stroke-width="2.5"/>`
        + `<g class="v-dibujo" data-ocupa="${tapa}"><g transform="translate(${x.toFixed(1)} ${(y - 7).toFixed(1)}) scale(${es})"><g opacity="${on ? 1 : 0.82}">${dib(dibujo)}</g></g></g>`
        + `<text class="v-lbl${on ? "" : " v-no"}" x="${lx.toFixed(1)}" y="${ly.toFixed(1)}">${esc(tx)}</text></g>`;
    };
    s += lug(ini.nombre, cams[0].N[0], ini.dibujo, 0, true, false);
    rs.forEach((x, i) => x.paradas.forEach((q, j) => {
      const ultima = j === x.paradas.length - 1;
      if (!todo || ultima) s += lug(q.nombre, cams[i].N[j + 1], q.dibujo, q.km, todo ? !!x.hecha : km >= q.km, ultima && !todo);
    }));
    return s + "</svg>";
  }

  // ── el corredor en el mapa: va donde va la ruta y, con km nuevos, corre desde lo último que se vio en este teléfono ──
  const ESPERA = 600, CARRERA = 2800, LETRERO = 1400;   // ms: antes de salir, corriendo y lo que se queda el nombre del último lugar
  const EN_META = 700;   // ms festejando en la meta antes de que se abra la escena de llegada
  /** Desde dónde corre: lo guardado si va atrás de donde va hoy; si no (nada guardado, roto o por delante), ya está ahí. */
  const desdeDe = (guardado, km) => (typeof guardado === "number" && guardado >= 0 && km - guardado >= 0.05 ? guardado : km);
  const leerKm = (llave) => {   // número | null (no hay o está roto) | undefined (el teléfono no deja leer)
    let t;
    try { t = localStorage.getItem(llave); } catch (e) { return undefined; }
    const n = t === null || t === "" ? NaN : Number(t);
    return Number.isFinite(n) ? n : null;
  };
  const guardarKm = (llave, km) => { try { localStorage.setItem(llave, String(km)); } catch (e) { /* sin almacenamiento: aparece donde va */ } };
  /** La llave de lo último visto: por cuenta, por viaje (`quien` = "p" el personal, "g<id>" el de un grupo) y por ruta. */
  const llaveKm = (quien, ruta) => {
    const l = ((((typeof ui === "function" ? ui() : {}).primer_inicio || {}).barras) || {}).llave;
    return l === undefined || l === null ? null : `viaje-km-${l}-${quien}-${ruta}`;
  };
  const sinMovimiento = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const suave = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

  /** Pone los corredores sobre el mapa ya pintado. `o`: { C (camino), cuerpo, lista, resto, k, ruta, km, tramos, llave (null = quieto y sin
   *  guardar nada), paso (clave del letrero), alMeta() (una vez, con el mapa a la vista: ya llegó, corriendo o porque ya estaba) }. Deja en `mapa.parar()` cómo cancelar. La animación solo avanza con el mapa a la vista y se
   *  cancela sola si el mapa sale de la página. Los dibujos de los lugares que quedan debajo se esconden. */
  function ponerCorredor(mapa, o) {
    const svg = mapa.querySelector("svg");
    if (!svg) return;
    const { C, ruta, km } = o, R = ruta.km;
    const quienes = CORREDOR.peloton(svg, o.lista, o.resto);
    const lugares = [...svg.querySelectorAll(".v-lugar")].map((g) => ({ nombre: g.getAttribute("data-nombre"), km: Number(g.getAttribute("data-km")),
      punto: g.querySelector(".v-punto"), texto: g.querySelector("text"), dibujo: g.querySelector(".v-dibujo") }));
    const linea = svg.querySelector(".v-hecho");
    function pinta(k, ms, corre) {
      const q = ancla(C.en(k).q, o.cuerpo), lado = C.en(Math.min(k + 2, R)).q[0] >= C.en(Math.max(k - 2, 0)).q[0] ? 1 : -1;
      quienes.coloca(q[0], q[1] - (corre ? Math.abs(Math.sin(ms / 95)) * 2.5 : 0), o.k, lado);
      quienes.pose(corre ? "corre" : k >= R ? "festeja" : "quieto", corre ? ms / 95 : 0);
      const yo = ocupa(q, o.cuerpo);
      lugares.forEach((l) => {
        const [x0, y0, x1, y1] = l.dibujo.getAttribute("data-ocupa").split(" ").map(Number), on = k >= l.km;
        l.dibujo.classList.toggle("v-tapado", chocan(yo, { x0, y0, x1, y1 }));
        l.dibujo.firstChild.firstChild.setAttribute("opacity", on ? 1 : 0.82);
        l.punto.setAttribute("fill", on ? "var(--accent)" : "var(--surface)");
        l.texto.classList.toggle("v-no", !on);
      });
    }
    const visto = o.llave ? leerKm(o.llave) : undefined;
    const desde = visto === undefined || sinMovimiento() || typeof IntersectionObserver === "undefined" ? km : desdeDe(visto, km);
    const anima = desde < km;
    const letrero = anima ? h("div", { class: "v-paso", role: "status" }, h("span", { hidden: true })) : null;
    const pasos = ruta.paradas.filter((s) => s.km > desde && s.km <= km), pasados = new Set();
    let cuadro = 0, ojo = null, ms = 0, antes = null, ultimo = 0, anotado = false, avisado = false;
    const alMeta = () => { if (o.alMeta && !avisado && mapa.isConnected !== false) { avisado = true; o.alMeta(); } };
    function parar() {
      if (cuadro) cancelAnimationFrame(cuadro);
      cuadro = 0;
      if (ojo) ojo.disconnect();
      ojo = null;
      if (letrero) letrero.remove();
    }
    function escena() {
      const u = Math.min(Math.max((ms - ESPERA) / CARRERA, 0), 1), k = u >= 1 ? km : desde + (km - desde) * suave(u);
      linea.innerHTML = hechoSVG(C, k, o.tramos);
      pinta(k, ms, u > 0 && u < 1);
      pasos.forEach((s) => {
        if (k < s.km || pasados.has(s)) return;
        pasados.add(s);
        ultimo = ms;
        const l = lugares.find((x) => x.nombre === s.nombre);
        if (l) l.punto.classList.add("v-brinca");
        letrero.firstChild.textContent = T(o.paso, { lugar: s.nombre });
        letrero.firstChild.hidden = false;
      });
      if (letrero.firstChild.hidden === false && ms - ultimo >= LETRERO) letrero.firstChild.hidden = true;
      if (u >= 1 && !anotado) { anotado = true; guardarKm(o.llave, km); }
    }
    function tic(t) {
      cuadro = 0;
      if (!svg.isConnected) { parar(); return; }
      ms += antes === null ? 0 : Math.min(t - antes, 64);   // tras una pausa sigue donde iba, sin saltos
      antes = t;
      escena();
      if (o.alMeta && ms >= ESPERA + CARRERA + EN_META) { parar(); alMeta(); return; }
      if (ms < ESPERA + CARRERA + LETRERO) cuadro = requestAnimationFrame(tic); else parar();
    }
    mapa.parar = parar;
    if (anima) { mapa.append(letrero); escena(); } else pinta(km, 0, false);
    if (visto === undefined) return;   // mirando otra ruta (o sin almacenamiento): quieto y sin tocar lo guardado
    if (typeof IntersectionObserver === "undefined") { guardarKm(o.llave, km); if (o.alMeta) setTimeout(alMeta); return; }
    ojo = new IntersectionObserver((v) => {   // «visto» = el mapa a la vista; escondido, se detiene
      const e = v[v.length - 1], alto = e.intersectionRect.height;   // medio mapa o media pantalla, lo que sea menos (mapas muy altos)
      const seVe = alto > 0 && alto >= Math.min(e.boundingClientRect.height, innerHeight) * 0.49;
      if (seVe && !anima) { guardarKm(o.llave, km); parar(); alMeta(); }
      else if (seVe && !cuadro) { antes = null; cuadro = requestAnimationFrame(tic); }
      else if (!seVe && cuadro) { cancelAnimationFrame(cuadro); cuadro = 0; }
    }, { threshold: [0, 0.25, 0.5] });
    ojo.observe(mapa);
  }
  /** Antes de reemplazar la pantalla: cancela lo que se esté moviendo. */
  const soltarCorredor = (raiz) => raiz.querySelectorAll(".v-mapa").forEach((m) => { if (m.parar) m.parar(); });

  // ── pasaporte: sellos con el dibujo de su ruta (una tinta, como un sello de goma) ──
  const MONO = [28, 55, 42, 75, 62, 14, 50, 88].map((q, i) => `--viaje-i${i + 1}:color-mix(in srgb,currentColor ${q}%,transparent)`).join(";");
  let sid = 0;
  const lineas = (t) => {   // el nombre en renglones de 13 letras como máximo
    const l = [""];
    t.toUpperCase().split(" ").forEach((w) => { if ((l[l.length - 1] + " " + w).length > 13 && l[l.length - 1]) l.push(w); else l[l.length - 1] = (l[l.length - 1] + " " + w).trim(); });
    return l.slice(0, 3);
  };
  const FORMA = {
    c: (q) => `<circle cx="60" cy="60" r="${q}"/>`,
    h: (q) => `<path d="M${[0, 1, 2, 3, 4, 5, 6, 7].map((i) => { const a = ((i + 0.5) * Math.PI) / 4; return (60 + (q + 3) * Math.cos(a)).toFixed(1) + " " + (60 + (q + 3) * Math.sin(a)).toFixed(1); }).join("L")}Z"/>`,
  };
  /** El sello (o su hueco): redondo si es personal, de ocho lados si es de grupo. Pendiente = silueta punteada y tenue. */
  function selloSVG(x, giro) {
    const on = x.hecho, f = FORMA[x.grupo ? "h" : "c"], tinta = on ? (x.grupo ? "var(--morado)" : "var(--accent)") : "var(--muted)";
    const ls = lineas(x.nombre), y0 = ls.length > 1 ? 27 : 32;
    const txt = ls.map((q, i) => `<text x="60" y="${y0 + i * 10}" text-anchor="middle" font-size="9" font-weight="700" letter-spacing=".3" fill="currentColor">${esc(q)}</text>`).join("");
    const fecha = on && x.fecha ? `<text x="60" y="${x.grupo ? 98 : 100}" text-anchor="middle" font-size="8.5" font-weight="600" fill="currentColor">${esc(x.fecha)}</text>` : "";
    const arte = `<g transform="translate(60 ${ls.length > 2 ? 90 : 88}) scale(.7)" style="${MONO}" opacity="${on ? 1 : 0.5}">${dib(x.dibujo)}</g>`;
    return `<svg class="p-sello${on ? "" : " p-hueco"}" viewBox="0 0 120 120" focusable="false" aria-hidden="true" style="color:${tinta};transform:rotate(${on ? giro : 0}deg)">`
      + `<g fill="none" stroke="currentColor" stroke-width="${on ? 3 : 1.8}"${on ? "" : ' stroke-dasharray="4 5"'}>${f(52)}</g>`
      + (on ? `<g fill="none" stroke="currentColor" stroke-width="1">${f(46)}</g>` : "") + `<g opacity="${on ? 1 : 0.7}">${txt}</g>${arte}${fecha}</svg>`;
  }
  const GIROS = [-8, 5, -3, 7, -6, 4];
  const giroDe = (id) => GIROS[[...id].reduce((a, ch) => a + ch.charCodeAt(0), 0) % GIROS.length];

  const CANDADO = '<svg viewBox="0 0 24 24" focusable="false"><path d="M8 11V8a4 4 0 0 1 8 0v3" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/><rect x="5" y="11" width="14" height="9" rx="2.5" fill="currentColor"/></svg>';

  /** El pasaporte. Primera pantalla, «Mi pasaporte»: solo los sellos ganados, en el orden en que se ganaron. «Ver todos los sellos» abre una
   *  hoja por país, también con los que faltan (con candado o «En camino»). Tocar un hueco dice cómo se gana o cuándo se ganó y deja repetir
   *  sus escenas. `est` ({todos, hoja}) vive fuera para que no se pierda al repintar. `o`: { pais (la hoja que se abre primero),
   *  repetir(tipo, hueco, boton) }. Altura fija: la hoja y su pie miden siempre lo mismo (los sellos se desplazan si son muchos). */
  function pasaporteNodo(pas, est, o) {
    const hojas = pas.hojas, ganados = {};
    hojas.forEach((x) => x.sellos.forEach((q) => { if (q.hecho) ganados[q.id] = q; }));
    const mios = pas.orden.map((id) => ganados[id]).filter(Boolean);
    const libro = h("div", { class: "p-libro", tabindex: "0", role: "group" });
    const pie = h("div", { class: "p-pag" });
    const pagina = h("span", { class: "p-num", "aria-live": "polite" });
    const ant = h("button", { type: "button", class: "p-flecha", id: "p-ant", "aria-label": T("sitio.viaje.pas_ant"), onclick: () => ir(est.hoja - 1, "ant") }, "←");
    const sig = h("button", { type: "button", class: "p-flecha", id: "p-sig", "aria-label": T("sitio.viaje.pas_sig"), onclick: () => ir(est.hoja + 1, "sig") }, "→");
    const todos = h("button", { type: "button", class: "p-boton", id: "p-todos", onclick: () => {
      est.hoja = Math.max(0, hojas.findIndex((x) => x.pais === o.pais)); cambiar(true); } }, T("sitio.viaje.pas_todos"));
    const volver = h("button", { type: "button", class: "p-boton", id: "p-mios", onclick: () => cambiar(false) }, T("sitio.viaje.pas_volver"));

    function hoja(titulo, cuenta, sellos, ayuda) {
      const det = h("p", { class: "p-det", "aria-live": "polite" }, ayuda);
      const reps = h("div", { class: "v-rep" });
      const botones = sellos.map((q) => {
        const camino = q.estado === "en_camino";
        const abajo = h("span", { class: q.grupo ? "p-grupo" : "p-estado" },
          q.grupo ? `${T("sitio.viaje.pas_grupo")} · ${q.grupo_nombre}` : camino ? T("sitio.viaje.pas_en_camino") : "");
        if (q.estado === "candado") abajo.innerHTML = CANDADO;
        const b = h("button", { type: "button", class: "p-slot", "data-id": q.id,
          "aria-label": camino ? `${q.detalle} ${T("sitio.viaje.pas_en_camino")}` : q.detalle }, h("span", { class: "p-arte" }), abajo);
        b.firstChild.innerHTML = selloSVG(q, giroDe(q.id));
        b.addEventListener("click", () => {
          det.textContent = q.detalle;
          reps.replaceChildren(...botonesRepetir(q, (t, boton) => o.repetir(t, q, boton)));
        });
        return b;
      });
      const centro = sellos.length ? h("div", { class: "p-sellos" }, botones)
        : h("div", { class: "p-centro" }, h("p", {}, T("sitio.viaje.pas_vacio")));
      return h("div", { class: "p-hoja" }, h("div", { class: "p-cab" }, h("h3", {}, titulo), h("span", {}, cuenta)),
        centro, h("div", { class: "p-abajo" }, det, reps));
    }
    function ir(i, foco) {   // una hoja por país
      est.hoja = Math.min(Math.max(i, 0), hojas.length - 1);
      const x = hojas[est.hoja];
      libro.replaceChildren(hoja(x.nombre, x.cuenta, x.sellos, T("sitio.viaje.pas_toca")));
      pagina.textContent = T("sitio.viaje.pas_hoja", { n: est.hoja + 1, m: hojas.length });
      ant.disabled = est.hoja === 0; sig.disabled = est.hoja === hojas.length - 1;
      if ((foco === "ant" && ant.disabled) || (foco === "sig" && sig.disabled)) libro.focus();
    }
    function cambiar(abrirTodos, inicial) {
      est.todos = abrirTodos;
      pie.classList.toggle("todos", abrirTodos);
      libro.setAttribute("aria-label", T(abrirTodos ? "sitio.viaje.pas_libro" : "sitio.viaje.pas_mio"));
      if (abrirTodos) { pie.replaceChildren(volver, ant, pagina, sig); ir(est.hoja); }
      else {
        pie.replaceChildren(todos);
        libro.replaceChildren(hoja(T("sitio.viaje.pas_mio"), pas.texto_total, mios, mios.length ? T("sitio.viaje.pas_toca_mio") : ""));
      }
      if (!inicial) (abrirTodos ? volver : todos).focus();
    }
    libro.addEventListener("keydown", (ev) => {
      const k = { ArrowLeft: -1, ArrowRight: 1 }[ev.key];
      if (k && est.todos) { ev.preventDefault(); ir(est.hoja + k); }
    });
    cambiar(!!est.todos, true);
    return h("section", { class: "v-card p-card" }, libro, pie);
  }

  // ── escenas: cuáles salen solas (una vez por teléfono) y repetirlas ──
  /** ids de los sellos que este teléfono no ha visto. `visto`: arreglo guardado, o null (primera vez en este teléfono: solo cuentan los
   *  de hoy o ayer, así un teléfono nuevo no celebra los sellos viejos). `slots`: {id: sello}. */
  const nuevos = (orden, slots, visto) =>
    orden.filter((id) => slots[id] && (visto === null ? slots[id].reciente : !visto.includes(id)));
  const llaveCuenta = () => {
    const l = ((((typeof ui === "function" ? ui() : {}).primer_inicio || {}).barras) || {}).llave;
    return l === undefined ? null : l;
  };
  const llaveSellos = () => (llaveCuenta() === null ? null : `viaje-sellos-${llaveCuenta()}`);
  const leerVistos = (llave) => {   // arreglo | null (no hay o está roto) | undefined (el teléfono no deja leer)
    let t;
    try { t = localStorage.getItem(llave); } catch (e) { return undefined; }
    try { const v = JSON.parse(t); return Array.isArray(v) ? v : null; } catch (e) { return null; }
  };
  const guardarVistos = (llave, ids) => { try { localStorage.setItem(llave, JSON.stringify(ids)); } catch (e) { /* sin almacenamiento: no salen solas */ } };
  /** Una escena de una ruta en un viaje (`quien` = "p" el personal, "g<id>" el de un grupo), en este teléfono. */
  const llaveEscena = (quien, ruta, tipo) => (llaveCuenta() === null ? null : `viaje-escena-${llaveCuenta()}-${quien}-${ruta}-${tipo}`);
  /** ¿Puede salir sola? No se ha visto y el teléfono sí puede recordarlo (si no deja leer o escribir, nunca salen solas). */
  const sinVer = (llave) => {
    if (!llave) return false;
    try {
      if (localStorage.getItem(llave) === "1") return false;
      localStorage.setItem(llave, "0");
      return true;
    } catch (e) { return false; }
  };
  const anotarEscena = (llave) => { try { if (llave) localStorage.setItem(llave, "1"); } catch (e) { /* sin almacenamiento */ } };

  /** La llegada del pasaporte que este teléfono todavía no ha visto: {sello (el más reciente), anotar()} o null (y entonces anota los sellos
   *  que no necesitan escena). `anotar` deja vistos todos los nuevos: nunca salen en cadena. Lo ya visto en el mapa de un grupo no cuenta. */
  function llegadaPendiente(pas) {
    const llave = llaveSellos();
    if (!llave || !pas) return null;
    const vistos = leerVistos(llave);
    if (vistos === undefined) return null;
    const slots = {};
    pas.hojas.forEach((x) => x.sellos.forEach((q) => { if (q.hecho) slots[q.id] = q; }));
    const orden = pas.orden.filter((id) => slots[id]);
    const deSello = (id) => llaveEscena(id.split("/")[2], slots[id].ruta, "llegada");
    const faltan = nuevos(orden, slots, vistos).filter((id) => (slots[id].escenas || {}).llegada && sinVer(deSello(id)));
    if (!faltan.length) { if (vistos === null || orden.some((id) => !vistos.includes(id))) guardarVistos(llave, orden); return null; }
    return { sello: slots[faltan[faltan.length - 1]], anotar: () => { guardarVistos(llave, orden); faltan.forEach((id) => anotarEscena(deSello(id))); } };
  }

  /** Abre la escena `tipo` de la ruta `x` ({id, nombre, km, dibujo, escenas}); al verla (terminar, saltar o cerrar) queda anotada.
   *  `o`: { quien, grupo, lista y resto (los corredores), volver, alVer(), alCerrar() }. false si no se pudo abrir. */
  function verEscena(tipo, x, o) {
    return typeof ESCENAS !== "undefined" && ESCENAS.abrir({ tipo, id: x.escenas[tipo], nombre: x.nombre, km: x.km, arte: dib(x.dibujo),
      grupo: !!o.grupo, corredores: o.lista, resto: o.resto, volver: o.volver, onCerrar: o.alCerrar,
      onVisto: () => { anotarEscena(llaveEscena(o.quien, x.id, tipo)); if (o.alVer) o.alVer(); } });
  }
  /** La que sale sola en esta pintada (nunca más de una). `s`: { tipo, x (la ruta), quien, grupo, lista, resto, enMapa (antes corre en el
   *  mapa hasta la meta), alVer }. `listo`: ya se cerró (o no hizo falta) y el mapa queda como siempre. */
  const escenaSola = (s) => Object.assign(s, { lanzada: false, listo: false,
    lanzar(alCerrar) {
      if (s.lanzada) return;
      s.lanzada = true;
      const cerrar = () => { s.listo = true; if (alCerrar) alCerrar(); };
      if (!sinVer(llaveEscena(s.quien, s.x.id, s.tipo)) || !verEscena(s.tipo, s.x, { ...s, alCerrar: cerrar })) cerrar();
    } });
  const hayEscenas = () => typeof ESCENAS !== "undefined" && !ESCENAS.abierta();
  /** La salida de la ruta en curso, si este teléfono no la ha visto. */
  function salidaSola(d, de) {
    const x = d.estado === "en_camino" && d.ruta ? d.rutas.find((r) => r.id === d.ruta.id) : null;
    return x && (x.escenas || {}).salida && sinVer(llaveEscena(de.quien, x.id, "salida")) ? escenaSola({ tipo: "salida", x, ...de, ...de.quienes(x) }) : null;
  }
  /** Tu viaje: primero una llegada nueva de tu pasaporte (aunque ya vayas en otra ruta o sea de un grupo); si no, la salida. */
  function solaPersonal(d, quienes) {
    if (!hayEscenas()) return null;
    const p = llegadaPendiente(d.pasaporte);
    if (!p) return salidaSola(d, { quien: "p", grupo: false, quienes });
    const q = p.sello, aqui = d.estado === "llego" && !!d.ruta && q.id === `${d.pais.id}/${d.ruta.id}/p`;
    const x = aqui ? d.rutas.find((r) => r.id === d.ruta.id) : { id: q.ruta, nombre: q.nombre, km: q.km, dibujo: q.dibujo, escenas: q.escenas };
    return escenaSola({ tipo: "llegada", x, quien: q.id.split("/")[2], grupo: !!q.grupo, ...quienes(x), enMapa: aqui, alVer: p.anotar });
  }
  /** El viaje del grupo: la llegada de la ruta recién terminada (o de una que este teléfono venía siguiendo y ya cambiaron); si no, la salida. */
  function solaGrupo(d, quien, quienes) {
    if (!hayEscenas()) return null;
    const vistos = (llaveSellos() && leerVistos(llaveSellos())) || [];   // un sello de grupo ya visto en el viaje personal no se repite
    const nueva = (x) => !!(x.escenas || {}).llegada && !vistos.includes(`${d.pais.id}/${x.id}/${quien}`) && sinVer(llaveEscena(quien, x.id, "llegada"));
    const aqui = d.estado === "llego" && d.ruta ? d.rutas.find((r) => r.id === d.ruta.id) : null;
    const seguida = (x) => { const l = llaveKm(quien, x.id), km = l ? leerKm(l) : null; return typeof km === "number" && km < x.km; };
    const x = aqui && nueva(aqui) ? aqui : d.rutas.find((r) => !(d.ruta && r.id === d.ruta.id) && seguida(r) && nueva(r));
    if (!x) return salidaSola(d, { quien, grupo: true, quienes });
    return escenaSola({ tipo: "llegada", x, quien, grupo: true, ...quienes(x), enMapa: x === aqui });
  }
  /** Llama `fn` una vez cuando `nodo` se ve (si ya te fuiste a otra pantalla, al regresar). Devuelve cómo cancelarlo. */
  function cuandoSeVea(nodo, fn) {
    if (typeof IntersectionObserver === "undefined") { const t = setTimeout(() => { if (nodo.isConnected !== false) fn(); }); return () => clearTimeout(t); }
    const ojo = new IntersectionObserver((v) => { if (v[v.length - 1].isIntersecting && nodo.isConnected) { ojo.disconnect(); fn(); } });
    ojo.observe(nodo);
    return () => ojo.disconnect();
  }
  const ICONO_ESCENA = { salida: '<path d="M8 5.5v13l10.5-6.5z" fill="currentColor"/>',
    llegada: '<path d="M6 21V4M6 5h12l-3 4 3 4H6" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>' };
  /** Los botones para repetir lo desbloqueado de la ruta `x` (de lo bloqueado no hay botón). */
  function botonesRepetir(x, alTocar) {
    return ["salida", "llegada"].filter((t) => typeof ESCENAS !== "undefined" && (x.escenas || {})[t]).map((t) => {
      const icono = h("span", { "aria-hidden": "true" });
      icono.innerHTML = `<svg viewBox="0 0 24 24" focusable="false">${ICONO_ESCENA[t]}</svg>`;
      const b = h("button", { type: "button", class: "v-rep-b", id: "v-rep-" + t, "data-tipo": t, "aria-label": T("sitio.viaje.esc_rep_" + t), onclick: () => alTocar(t, b) },
        icono, h("small", {}, T("sitio.viaje.esc_corto_" + t)));
      return b;
    });
  }

  // ── pantalla ──
  const svgDib = (nombre) => { const e = h("span", { class: "v-dib", "aria-hidden": "true" }); e.innerHTML = `<svg viewBox="-30 -52 60 60" focusable="false">${dib(nombre)}</svg>`; return e; };
  const enlazar = (cb) => (ev) => { ev.preventDefault(); cb(); };

  /** Lo que comparten Tu viaje y el del grupo. */
  async function pedirViaje(url, csrf, campos) {   // POST de «elegir» o «abandonar»; devuelve la respuesta nueva o lanza Error("<estado>")
    const resp = await fetch(url, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
      body: new URLSearchParams({ csrf: csrf || "", ...campos }) });
    if (!resp.ok) throw new Error(String(resp.status));
    return resp.json();
  }
  function dialogoConfirma(titulo, texto, si, no, alSi, alCerrar) {
    const dl = DS.dialogo({ titulo, cuerpo: [
      h("p", {}, texto),
      h("div", { class: "botones" }, DS.boton(si, { onclick: () => { dl.close(); alSi(); } }), DS.boton(no, { variante: "sec", onclick: () => dl.close() }))] });
    const alSalir = () => dl.close();   // salir de la pantalla (atrás, otra pestaña) no deja la pregunta encima de otra cosa
    window.addEventListener("hashchange", alSalir);
    dl.addEventListener("close", () => { window.removeEventListener("hashchange", alSalir); dl.remove(); alCerrar(); });
    document.body.append(dl); dl.showModal();
  }
  /** El ⋯ discreto al pie de la tarjeta: su menú flota encima (no empuja nada) y trae una sola opción. Lo cierran Escape, salir con Tab,
   *  tocar fuera y salir de la pantalla. `alElegir(boton)` recibe el ⋯, que ya tiene el foco. */
  function menuRuta(etiqueta, texto, alElegir) {
    const boton = h("button", { type: "button", class: "v-mas", id: "v-mas", "aria-label": etiqueta, "aria-haspopup": "menu", "aria-expanded": "false", "aria-controls": "v-menu" },
      h("span", { "aria-hidden": "true" }, "⋯"));
    const opcion = h("button", { type: "button", role: "menuitem", id: "v-abandonar" }, texto);
    const lista = h("div", { class: "v-menu", id: "v-menu", role: "menu", "aria-label": etiqueta, hidden: true }, opcion);
    const caja = h("div", { class: "v-pie" }, boton, lista);
    const fuera = (ev) => { if (!caja.contains(ev.target)) poner(false); };
    const alSalir = () => poner(false);
    function poner(abierto) {
      lista.hidden = !abierto;
      boton.setAttribute("aria-expanded", String(abierto));
      const m = abierto ? "addEventListener" : "removeEventListener";
      document[m]("pointerdown", fuera, true);
      window[m]("hashchange", alSalir);
      if (abierto) opcion.focus();
    }
    boton.addEventListener("click", () => poner(lista.hidden));
    boton.addEventListener("keydown", (ev) => { if (ev.key === "ArrowDown" || ev.key === "ArrowUp") { ev.preventDefault(); poner(true); } });
    caja.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && !lista.hidden) { ev.preventDefault(); poner(false); boton.focus(); } });
    caja.addEventListener("focusout", (ev) => { if (ev.relatedTarget && !caja.contains(ev.relatedTarget)) poner(false); });
    opcion.addEventListener("click", () => { poner(false); boton.focus(); alElegir(boton); });
    return caja;
  }
  /** El ⋯ con «Abandonar ruta» (con una ruta en curso): pide confirmar y llama `alSi(boton)`; al cancelar, el foco vuelve al ⋯. `g`: grupo. */
  function menuAbandonar(g, alSi) {
    const t = (k) => T("sitio.viaje." + k);
    return menuRuta(t("menu"), t("abandonar"), (b) => {
      let si = false;
      dialogoConfirma(t("abandonar_t"), t(g ? "g_abandonar_x" : "abandonar_x"), t("abandonar_si"), t("abandonar_no"),
        () => { si = true; alSi(b); }, () => { if (!si) b.focus(); });
    });
  }
  function insignia(x) {
    if (x.hecha) return h("em", { class: "v-ins ok" }, T("sitio.viaje.hecha"));
    if (x.avance_km > 0) return h("em", { class: "v-ins suave" }, T("sitio.viaje.guardado", { km: Math.floor(x.avance_km) }));
    if (x.recomendada) return h("em", { class: "v-ins" }, T("sitio.viaje.recomendada"));
    return null;
  }
  /** El botón para una ruta con el viaje sin ruta (tras abandonar): dice si se sigue, se repite o se empieza. */
  const textoSinRuta = (x) => T(x.avance_km > 0 ? "sitio.viaje.seguir_esta" : x.hecha ? "sitio.viaje.otra_vez" : "sitio.viaje.empezar_esta");
  /** Tras elegir: el foco va al botón de esa ruta en la fila o, si ya solo se ve ella, a sus datos. */
  const enfocarElegida = (raiz, id) => { const e = raiz.querySelector("#v-fila-" + id) || raiz.querySelector("#v-datos"); if (e) e.focus({ preventScroll: true }); };
  /** La ruta que se ve al abrir: la del viaje (en curso o recién terminada) y, sin ella, la recomendada. */
  const rutaInicial = (d) => (d.ruta || d.rutas.find((x) => x.id === d.recomendada) || d.rutas.find((x) => x.recomendada) || d.rutas[0]).id;
  /** Deja a la vista el botón de la ruta mostrada moviendo solo la fila (nunca la página). */
  function aLaVista(fila, b) {
    if (!fila.clientWidth || !b) return;
    const f = fila.getBoundingClientRect(), r = b.getBoundingClientRect(), m = 16;
    if (r.left < f.left + m) fila.scrollLeft -= f.left + m - r.left;
    else if (r.right > f.right - m) fila.scrollLeft += r.right - f.right + m;
  }
  /** La tarjeta del mapa con la fila de rutas debajo, igual para Tu viaje y el del grupo. Tocar una ruta solo la muestra: cambian el mapa, la
   *  etiqueta y los datos, sin guardar nada ni reconstruir la tarjeta. Los datos de todas las rutas van encimados en la misma casilla, así la
   *  tarjeta mide siempre lo de la más alta. Con una ruta en curso solo está esa: sin fila, sin «Ver todo» y sin botón.
   *  `mira` ({id, todo}) = lo que se está viendo; `est.fila` guarda el desplazamiento entre repintados.
   *  `o`: { tramos(x), leyenda(x), llegada() (tapa el mapa en la ruta recién terminada), boton(x) -> {texto, alTocar(boton)}, menu() (el ⋯ de
   *  la ruta en curso; sin él no hay), corredores(x) -> {lista: [{foto, color}], resto, k} (quién va en el mapa), quien ("p" | "g<id>", para
   *  recordar lo visto), paso (clave del letrero al pasar por un lugar), repetir(tipo, x, boton) (los botones junto al mapa; `llegada` los
   *  recibe para ponerlos en su pantalla), sola (la escena que sale sola, ver `escenaSola`), titulo, sub, aviso }; todo menos `sub` y `aviso`
   *  puede faltar. Devuelve {nodo, montar(), cierraSola()}: `montar` va ya puesta en la página; `cierraSola`, al cerrarse `sola`. */
  function tarjetaViaje(d, mira, est, o) {
    const solo = d.estado === "en_camino";
    const elegida = () => d.rutas.find((x) => x.id === mira.id);
    const vistas = solo ? [elegida()] : d.rutas;   // las rutas que tiene la tarjeta
    const mapa = h("div", { class: "v-mapa" });
    const botones = solo ? [] : d.rutas.map((x) => h("button", { type: "button", class: "v-ruta", id: "v-fila-" + x.id, "aria-pressed": "false",
      onclick: () => { mira.id = x.id; mira.todo = false; o.aviso.textContent = ""; mostrar(); } },
    svgDib(x.dibujo), h("span", { class: "v-rn" }, x.nombre), h("small", {}, T("sitio.viaje.km_ruta", { km: x.km })), h("span", { class: "v-slot" }, insignia(x))));
    const fila = solo ? null : h("div", { class: "v-fila-rutas", role: "group", "aria-label": T("sitio.viaje.rutas_t") }, botones);
    const paneles = vistas.map((x) => h("div", { class: "v-panel", "data-ruta": x.id }, h("div", { class: "v-num" }, x.vista.resumen), barraNodo(x.vista.pct, x.nombre),
      o.leyenda ? o.leyenda(x) : null, h("p", { class: "v-sec" }, x.vista.linea), h("p", { class: "v-mini" }, x.vista.mini)));
    const accion = o.boton && !solo ? DS.boton("", { id: "v-accion", onclick: () => o.boton(elegida()).alTocar(accion) }) : null;

    function pintarMapa() {
      const x = elegida(), v = x.vista, sola = o.sola && !o.sola.listo && o.sola.x.id === x.id ? o.sola : null;
      const corre = !!sola && !!sola.enMapa;   // recién terminada: antes corre hasta la meta, sin la pantalla de «llegaste» encima
      const tapa = !!o.llegada && !!d.ruta && x.id === d.ruta.id && !mira.todo && !corre;
      if (mapa.parar) mapa.parar();
      mapa.parar = null;
      const van = !mira.todo && o.corredores && typeof CORREDOR !== "undefined" ? o.corredores(x) : null;
      const geo = van && van.lista.length ? { cuerpo: CORREDOR.caja(van.lista.length, van.resto, van.k) } : {};
      const tramos = !mira.todo && o.tramos ? o.tramos(x) : null;
      const reps = o.repetir && !mira.todo ? botonesRepetir(x, (t, b) => o.repetir(t, x, b)) : [];
      if (reps.length && !tapa && !solo) geo.rep = { n: reps.length, k: W / (mapa.clientWidth || 288) };
      mapa.innerHTML = mapaSVG(d, mira.todo ? d.rutas : [x], x, v.km, mira.todo, mira.todo ? d.textos.mapa_alt : v.mapa_alt, tramos, geo);
      const zoom = T(!mira.todo ? "sitio.viaje.ver_todo" : d.ruta && x.id === d.ruta.id ? "sitio.viaje.ver_ruta" : "sitio.viaje.ver_una");
      mapa.append(h("div", { class: "v-chips" },
        solo && !tapa && reps.length ? h("div", { class: "v-rep" }, reps) : tapa || solo ? h("span", {}) : h("button", { type: "button", id: "v-zoom", onclick: () => { mira.todo = !mira.todo; pintarMapa(); mapa.querySelector("#v-zoom").focus({ preventScroll: true }); } }, zoom),
        h("span", { class: "v-etq" }, mira.todo ? d.pais.nombre : T("sitio.viaje.de_a", { inicio: d.mapa.inicio.nombre, ruta: x.nombre }))));
      if (geo.esquina) mapa.append(h("div", { class: "v-rep en-" + geo.esquina }, reps));
      if (tapa) mapa.append(o.llegada(reps));
      // solo corre (y recuerda) el mapa de la ruta en curso o recién terminada; mientras sale la escena de salida, espera quieto
      const recuerda = (corre || (solo && !(sola && sola.tipo === "salida"))) && d.ruta && x.id === d.ruta.id;
      const alMeta = corre ? () => sola.lanzar(cierraSola) : null;
      if (geo.cuerpo) ponerCorredor(mapa, { ...van, C: geo.C, cuerpo: geo.cuerpo, ruta: x, km: v.km, tramos, paso: o.paso,
        llave: recuerda ? llaveKm(o.quien, x.id) : null, alMeta });
      else if (corre) mapa.parar = cuandoSeVea(mapa, alMeta);
    }
    function cierraSola() {   // se repinta el mapa: queda la pantalla de «llegaste» o el corredor sale desde lo último visto
      if (mapa.isConnected === false) return;
      pintarMapa();
      const t = o.sola && o.sola.enMapa ? mapa.querySelector("#v-llego-t") : null;
      if (t) t.focus({ preventScroll: true });
    }
    function mostrar() {
      const x = elegida(), i = d.rutas.indexOf(x);
      pintarMapa();
      botones.forEach((b, j) => b.setAttribute("aria-pressed", String(i === j)));
      paneles.forEach((p, j) => p.classList.toggle("on", vistas[j] === x));
      if (accion) accion.textContent = o.boton(x).texto;
      if (fila) aLaVista(fila, botones[i]);
    }
    function montar() {   // al ponerse en la página (y si la fila cambia de ancho): el desplazamiento de antes y la ruta mostrada a la vista
      if (!fila) return;
      const acomodar = () => {
        if (!fila.clientWidth) return;
        if (est.fila && est.fila.pais === d.pais.id) fila.scrollLeft = est.fila.x;
        aLaVista(fila, botones[d.rutas.indexOf(elegida())]);
      };
      acomodar();
      fila.addEventListener("scroll", () => { if (fila.clientWidth) est.fila = { pais: d.pais.id, x: fila.scrollLeft }; }, { passive: true });
      if (typeof ResizeObserver !== "undefined") new ResizeObserver(acomodar).observe(fila);
    }
    mostrar();
    const datos = h("div", { class: "v-paneles", id: solo ? "v-datos" : null, tabindex: solo ? "-1" : null, role: solo ? "group" : null,
      "aria-label": solo ? elegida().nombre : null }, paneles);
    const nodo = h("section", { class: "v-card" }, mapa, fila, h("div", { class: "v-cuerpo" },
      o.titulo && !solo ? h("h2", {}, o.titulo) : null, datos, accion, o.aviso,
      solo ? null : h("p", { class: "v-mini" }, o.sub), solo && o.menu ? o.menu() : null));
    return { nodo, montar, cierraSola };
  }
  /** El país (Yucatán | Holanda): solo con el viaje sin ruta (sin empezar, abandonada o recién terminada) y si hay más de uno. Mide siempre
   *  lo mismo (un segmento). Elegir pide `GET <urlVer>?pais=<id>` y repinta con la respuesta (`previa`: se ven las rutas de ese país antes de elegir). */
  function paisNodo(d, urlVer, repintar, falla) {
    if (!(d.paises || []).length || d.paises.length < 2 || !["sin_empezar", "sin_ruta", "llego"].includes(d.estado)) return null;
    const caja = DS.segmento({ id: "v-pais", etiqueta: T("sitio.viaje.pais_etq"), activo: d.pais.id, clase: "ancha", modo: "grupo",
      opciones: d.paises.map((x) => ({ id: x.id, texto: x.corto })),
      onCambio: async (id) => {
        if (id === d.pais.id) return;
        try {
          const resp = await fetch(`${urlVer}?pais=${encodeURIComponent(id)}`, { credentials: "same-origin", headers: { Accept: "application/json" } });
          if (!resp.ok) throw new Error(String(resp.status));
          repintar(await resp.json(), "v-pais-" + id);
        } catch (e) { falla(); caja.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.id === d.pais.id))); }
      } });
    caja.querySelectorAll("button").forEach((b) => { b.id = "v-pais-" + b.dataset.id; });
    return caja;
  }
  function barraNodo(pct, etiqueta) {
    const barra = h("div", { class: "v-barra", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(Math.round(pct)), "aria-label": etiqueta }, h("i", {}));
    barra.firstChild.style.width = pct + "%";
    return barra;
  }

  /** Pinta Tu viaje en `raiz` con la respuesta de /api/viaje. `ops`: { csrf, url } para elegir ruta. */
  function pintar(raiz, d, ops = {}, foco0 = null) {
    const url = ops.url || "/api/viaje/elegir";
    const mira = { id: rutaInicial(d), todo: false };
    let enviando = false;
    const est = ops.estado || (ops.estado = { nivel: "mapa", todos: false, hoja: 0 });
    const ruta = d.ruta, llego = d.estado === "llego", vacio = d.estado === "sin_empezar", suelto = d.estado === "sin_ruta", previa = !!d.previa;
    const urlVer = url.replace(/\/elegir$/, "");
    const aviso = h("p", { class: "v-aviso", role: "alert" });
    const quienes = () => ({ lista: [{ foto: d.foto }], resto: 0 });
    const sola = solaPersonal(d, quienes);

    async function guardar(destino, campos, boton, enfocar) {
      if (enviando) return;
      enviando = true; aviso.textContent = ""; raiz.classList.add("ocupado");
      try {
        const nuevo = await pedirViaje(destino, ops.csrf, campos);
        window.dispatchEvent(new Event("viaje:cambio"));   // Hoy se pone al día (línea de Tu viaje)
        enviando = false; raiz.classList.remove("ocupado");
        pintar(raiz, nuevo, { ...ops, estado: est });
        enfocar(nuevo);
      } catch (e) {
        enviando = false; raiz.classList.remove("ocupado");
        aviso.textContent = T("sitio.viaje.fallo");
        if (boton) boton.focus();
      }
    }
    const enviar = (id, boton) => guardar(url, { pais: d.pais.id, ruta: id }, boton, () => enfocarElegida(raiz, id));
    const abandonar = (boton) => guardar(urlVer + "/abandonar", { ruta: ruta.id }, boton, (nuevo) => enfocarElegida(raiz, rutaInicial(nuevo)));
    const elige = vacio && !previa;   // `previa` (otro país tras llegar) se comporta como «llegó»
    function accion(x) {   // el botón aparte, para la ruta que se está viendo
      const texto = elige ? T("sitio.viaje.empezar") : suelto ? textoSinRuta(x) : T(x.hecha ? "sitio.viaje.otra_vez" : "sitio.viaje.elegir_esta");
      return { texto, alTocar: (b) => enviar(x.id, b) };
    }
    function llegada(reps) {
      const verPas = d.pasaporte ? DS.boton(T("sitio.viaje.ver_pas"), { variante: "sec", onclick: () => {
        est.nivel = "pasaporte"; est.todos = false; dibujar("v-nivel-pas");
        const lista = raiz.querySelector(".p-sellos"); if (lista) lista.scrollTop = lista.scrollHeight;   // el recién ganado va al final
      } }) : null;
      return pantallaLlego(d, reps, verPas);
    }

    function dibujar(foco) {
      soltarCorredor(raiz);
      soltarEspera(raiz);
      const nivel = d.pasaporte ? DS.segmento({ id: "v-nivel", etiqueta: T("sitio.viaje.nivel_etq"), activo: est.nivel, clase: "ancha",
        opciones: [{ id: "mapa", texto: T("sitio.viaje.nivel_mapa") }, { id: "pasaporte", texto: T("sitio.viaje.nivel_pas") }],
        onCambio: (id) => { est.nivel = id; dibujar("v-nivel-" + (id === "mapa" ? "mapa" : "pas")); } }) : null;
      if (nivel) nivel.querySelectorAll("button").forEach((b) => { b.id = "v-nivel-" + (b.dataset.id === "mapa" ? "mapa" : "pas"); });
      const pasaporte = d.pasaporte && est.nivel === "pasaporte";
      const tarjeta = pasaporte ? null : tarjetaViaje(d, mira, est, { llegada: llego ? llegada : null, boton: accion, aviso, menu: () => menuAbandonar(false, abandonar),
        corredores: () => ({ ...quienes(), k: 0.95 }), quien: "p", paso: "sitio.viaje.paso", sola,
        repetir: (t, x, volver) => verEscena(t, x, { quien: "p", ...quienes(), volver }),
        titulo: T(llego || previa ? "sitio.viaje.siguiente_t" : suelto ? "sitio.viaje.sin_ruta_t" : "sitio.viaje.empezar_t"),
        sub: T(llego || previa ? "sitio.viaje.siguiente_x" : suelto ? "sitio.viaje.sin_ruta_x" : "sitio.viaje.rutas_x") });
      const pais = pasaporte ? null : paisNodo(d, urlVer, (nuevo, foco) => pintar(raiz, nuevo, { ...ops, estado: est }, foco), () => { aviso.textContent = T("sitio.viaje.fallo"); });
      const libreta = pasaporte ? pasaporteNodo(d.pasaporte, est, { pais: d.pais.id,
        repetir: (t, q, volver) => verEscena(t, { ...q, id: q.ruta }, { quien: q.id.split("/")[2], grupo: !!q.grupo, ...quienes(), volver }) }) : null;
      raiz.replaceChildren(h("div", { class: "v-raiz" }, nivel, libreta || [pais, tarjeta.nodo]));
      if (tarjeta) tarjeta.montar();
      if (foco) { const e = raiz.querySelector("#" + foco); if (e) e.focus({ preventScroll: true }); }
      esperarSola(raiz, sola, tarjeta);
    }
    dibujar(foco0);
  }

  /** La pantalla de «llegaste» sobre el mapa; los botones de repetir van a los lados del dibujo (no le suman alto). */
  function pantallaLlego(d, reps = [], extra = null) {
    const de = (t) => reps.find((b) => b.dataset.tipo === t) || h("span", {});
    return h("div", { class: "v-llego" }, h("div", { class: "v-llego-fila" }, reps.length ? de("salida") : null, svgDib(d.ruta.dibujo), reps.length ? de("llegada") : null),
      h("h2", { id: "v-llego-t", tabindex: "-1" }, d.textos.llego_t), h("p", {}, d.textos.llego_x), extra);
  }
  /** La escena pendiente sale al verse la pantalla; si antes toca correr en el mapa, la tarjeta del mapa la lanza al llegar. */
  function esperarSola(raiz, sola, tarjeta) {
    if (sola && !sola.lanzada && !(sola.enMapa && tarjeta)) raiz.espera = cuandoSeVea(raiz, () => sola.lanzar(tarjeta ? tarjeta.cierraSola : null));
  }
  const soltarEspera = (raiz) => { if (raiz.espera) raiz.espera(); raiz.espera = null; };

  /** Tu viaje de grupo (#juntos/<id>/viaje) con la respuesta de /api/grupos/<id>/viaje. `ops`: { csrf, url (POST), alElegir(), recargar(mensaje), mensaje, estado }.
   *  Sin pasaporte. Quien no administra puede tocar y mirar las rutas, sin el botón de elegir; las escenas las ve igual, una vez cada quien. */
  function pintarGrupo(raiz, d, ops = {}, foco0 = null) {
    const url = ops.url || "";
    const vacio = d.estado === "sin_empezar", llego = d.estado === "llego", suelto = d.estado === "sin_ruta", puede = !!d.puede_elegir, previa = !!d.previa;
    const urlVer = url.replace(/\/elegir$/, "");
    const mira = { id: rutaInicial(d), todo: false };
    const est = ops.estado || (ops.estado = {});
    let enviando = false;
    const aviso = h("p", { class: "v-aviso", role: "alert" }, ops.mensaje || "");

    async function guardar(destino, campos, boton, enfocar) {
      if (enviando) return;
      enviando = true; aviso.textContent = ""; raiz.classList.add("ocupado");
      try {
        const nuevo = await pedirViaje(destino, ops.csrf, campos);
        enviando = false; raiz.classList.remove("ocupado");
        if (ops.alElegir) ops.alElegir();   // la tarjeta de la página del grupo se pone al día (no es la línea de Hoy)
        pintarGrupo(raiz, nuevo, { ...ops, mensaje: "" });
        enfocar(nuevo);
      } catch (e) {
        enviando = false; raiz.classList.remove("ocupado");
        if (e && e.message === "403" && ops.recargar) { aviso.textContent = T("sitio.viaje.g_sin_permiso"); ops.recargar(T("sitio.viaje.g_sin_permiso")); return; }
        aviso.textContent = T("sitio.viaje.fallo");
        if (boton) boton.focus();
      }
    }
    const enviar = (id, boton) => guardar(url, { pais: d.pais.id, ruta: id }, boton, () => enfocarElegida(raiz, id));
    const abandonar = (boton) => guardar(urlVer + "/abandonar", { ruta: d.ruta.id }, boton, (nuevo) => enfocarElegida(raiz, rutaInicial(nuevo)));
    const elige = vacio && !previa;   // `previa` (otro país tras llegar) se comporta como «llegaron»
    function accion(x) {
      const texto = elige ? T("sitio.viaje.g_empezar") : suelto ? textoSinRuta(x) : T(x.hecha ? "sitio.viaje.otra_vez" : "sitio.viaje.elegir_esta");
      return { texto, alTocar: (b) => enviar(x.id, b) };
    }
    const tramos = (x) => [...x.vista.personas.map((p) => ({ km: p.km, color: "g" + p.color })), ...(x.vista.otros.km > 0 ? [{ km: x.vista.otros.km, color: "g0" }] : [])];

    function corredores(x) {   // a quiénes y cuántos más lo decide Python (`peloton`)
      const pel = x.vista.peloton;
      return pel ? { lista: pel.corredores.filter((q) => q.mapa).map((q) => ({ foto: q.foto, color: col("g" + q.color) })), resto: pel.mas_mapa, k: 0.8 } : null;
    }
    const quien = "g" + ((url.match(/grupos\/([^/]+)\//) || [])[1] || "");
    function enEscena(x) {   // en las escenas salen hasta cinco, y «+N» por el resto
      const pel = x.vista.peloton || {};
      return { lista: (pel.corredores || []).map((q) => ({ foto: q.foto, color: col("g" + q.color) })), resto: pel.mas || 0 };
    }
    const sola = solaGrupo(d, quien, enEscena);

    function leyenda(x) {
      const { personas, otros } = x.vista;
      const filas = personas.map((p) => ({ clase: "v-c" + p.color, nombre: p.yo ? T("sitio.viaje.g_tu") : p.nombre, km: p.km, pct: p.pct }));
      if (otros.km > 0) filas.push({ clase: "v-c0", nombre: T("sitio.viaje.g_otros"), km: otros.km, pct: otros.pct });
      return h("ul", { class: "v-leyenda", "aria-label": T("sitio.viaje.g_leyenda") }, filas.map((f) => h("li", {},
        h("span", { class: "v-muestra " + f.clase, "aria-hidden": "true" }), h("span", { class: "v-ln" }, f.nombre),
        h("span", { class: "v-lk" }, T("sitio.viaje.g_km_pct", { km: fmt(f.km, f.km % 1 ? 1 : 0), pct: fmt(f.pct, 0) })))));
    }

    function dibujar(foco) {
      soltarCorredor(raiz);
      soltarEspera(raiz);
      const tarjeta = tarjetaViaje(d, mira, est, { tramos: vacio ? null : tramos, leyenda: vacio ? null : leyenda, boton: puede ? accion : null, aviso,
        corredores, quien, paso: "sitio.viaje.g_paso", sola,
        repetir: (t, x, volver) => verEscena(t, x, { quien, grupo: true, ...enEscena(x), volver }),
        menu: puede ? () => menuAbandonar(true, abandonar) : null,
        llegada: llego ? (reps) => pantallaLlego(d, reps) : null,
        titulo: T(previa || llego ? "sitio.viaje.g_siguiente_t" : suelto ? "sitio.viaje.g_sin_ruta_t" : "sitio.viaje.g_empezar_t"),
        sub: T(!puede ? (suelto ? "sitio.viaje.g_sin_ruta_miembro" : "sitio.viaje.g_rutas_miembro")
          : llego || previa ? "sitio.viaje.g_siguiente_x" : suelto ? "sitio.viaje.g_sin_ruta_x" : "sitio.viaje.g_rutas_x") });
      const pais = paisNodo(d, urlVer, (nuevo, f) => pintarGrupo(raiz, nuevo, { ...ops, mensaje: "" }, f), () => { aviso.textContent = T("sitio.viaje.fallo"); });
      raiz.replaceChildren(h("div", { class: "v-raiz" }, pais, tarjeta.nodo));
      tarjeta.montar();
      if (foco) { const e = raiz.querySelector("#" + foco); if (e) e.focus({ preventScroll: true }); }
      esperarSola(raiz, sola, tarjeta);
    }
    dibujar(foco0);
  }

  return { pintar, pintarGrupo, nuevos, llegadaPendiente, desdeDe, dib };   // `dib`: también el catálogo (/diseno)
})();
