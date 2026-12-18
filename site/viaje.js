// Tu viaje (Progreso › Tu viaje): el mapa, la ruta, el corredor (dibujado en corredor.js), la fila de rutas y cuándo salen las escenas
// (que se dibujan en escenas.js). Se pide solo al abrir el segmento (vista_progreso.js).
// Python decide el estado y los textos (GET /api/viaje); aquí solo se dibuja. Sin librerías. Colores solo con variables de tokens.css.
const VIAJE = (() => {
  const W = 400, H = 390;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  const { col, r, p, c, linea, dib } = DIBUJOS;   // viaje_dibujos.js, que se pide antes que este
  const DECO = {
    ceiba: () => linea("M0 0V-9", "i8", 2.5) + c(0, -12, 7, "mata2") + c(-5, -9, 5, "mata") + c(5, -9, 5, "mata"),
    agave: () => linea("M0 0L-7 -7M0 0L-3 -10M0 0L3 -10M0 0L7 -7", "mata2", 2.5),
    flamenco: () => linea("M0 0V-11M3 0V-11", "rosa", 1.3) + `<ellipse cx="3" cy="-14" rx="8" ry="5" fill="${col("rosa")}"/>` + linea("M-3 -15Q-9 -18 -5 -23Q-2 -27 -6 -28", "rosa", 2.4),
    lancha: () => p("M-14 -5H14L9 2H-9Z", "i6") + p("M-8 -5V-10H3V-5Z", "i4"),
    tulipan: () => linea("M0 0V-9", "i7", 2) + p("M-4.5 -9Q-4.5 -18 0 -18Q4.5 -18 4.5 -9Q0 -6 -4.5 -9Z", "rosa") + p("M0 -3Q-6 -8 -10 -6Q-5 -2 0 -3Z", "mata2"),
    vaca: () => `<ellipse cx="0" cy="-9" rx="10" ry="5.5" fill="${col("i6")}"/>` + c(-11, -11, 3.6, "i6") + c(3, -10, 2.6, "i8") + c(-4, -7, 1.8, "i8") + linea("M-6 -4V0M6 -4V0", "i8", 2),
    horreo: () => r(-6, -5, 2, 5, "i1") + r(4, -5, 2, 5, "i1") + r(-8, -13, 16, 8, "i3") + p("M-10 -13L0 -20L10 -13Z", "i4"),
    pesquero: () => p("M-12 -1H12L8 5H-8Z", "i4") + r(-4, -9, 6, 8, "i6") + linea("M5 -1V-14", "i8", 1.5),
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
  /** La proyección del mapa de `rs` (las rutas que se dibujan): la misma para dibujar y para saber cuánto mide un km. */
  const proyDe = (d, rs, todo) => proy([[d.mapa.inicio.lon, d.mapa.inicio.lat], ...rs.flatMap((x) => x.paradas.map((q) => [q.lon, q.lat]))], d.mapa.inicio.lat,
    todo ? 48 : 66, todo ? 64 : 84, todo ? 16 : 50);
  /** Cuántas veces se acerca el mapa para que se vean `ancho_km` de ancho (1 = el mapa entero). */
  function zoomDe(d, x, ancho_km) {
    const ini = d.mapa.inicio, pr = proyDe(d, [x], false);
    const u = (ancho_km / (111.32 * Math.cos((ini.lat * Math.PI) / 180))) * (pr(ini.lon + 1, ini.lat)[0] - pr(ini.lon, ini.lat)[0]);
    return u > 0 ? Math.max(1, W / u) : 1;
  }
  /** Pone la ventana del mapa acercado ({x, y, w, h}) con su centro lo más cerca de (cx, cy) sin salirse de `lim` (la zona de la ruta). Con eje «x» solo se mueve de lado. */
  function ponerVB(svg, vb, lim, cx, cy, eje) {
    const f = (c, w, a, b) => (b - a <= w ? (a + b) / 2 - w / 2 : Math.min(Math.max(c - w / 2, a), b - w));
    vb.x = f(cx, vb.w, lim.x0, lim.x1);
    const bt = vb.bt || 0;   // la franja de arriba que tapan los chips: la ruta se centra en lo que queda libre debajo
    let cyv = eje === "x" ? lim.cy : cy;
    if (eje === "x" && lim.S) {   // lo que se ve (ruta en la ventana, y los corredores si caen en ella) se centra en el área libre bajo los chips
      const a = vb.x, b = vb.x + vb.w, u = vb.w / W, ex = lim.extra;
      let y0 = Infinity, y1 = -Infinity;
      lim.S.forEach(([x, y]) => { if (x >= a && x <= b) { y0 = Math.min(y0, y); y1 = Math.max(y1, y); } });
      if (ex && ex.x1 > a && ex.x0 < b) { y0 = Math.min(y0, ex.y0); y1 = Math.max(y1, ex.y1); }
      if (y0 <= y1) { cyv = (y0 - 40 * u + y1 + 20 * u) / 2; vb.y = cyv - (vb.h - bt) / 2 - bt; svg.setAttribute("viewBox", [vb.x, vb.y, vb.w, vb.h].map((q) => q.toFixed(1)).join(" ")); return; }
    }
    vb.y = f(cyv, vb.h - bt, lim.y0, lim.y1) - bt;
    svg.setAttribute("viewBox", [vb.x, vb.y, vb.w, vb.h].map((q) => q.toFixed(1)).join(" "));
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

  /** El mismo trazo recorrido al revés (el regreso): su km 0 es el destino. Quien lo usa no nota la diferencia. */
  function alReves(C, R) {
    const S = [...C.S].reverse();
    return { S, N: C.N, en: (k) => {
      const o = C.en(R - Math.min(Math.max(k, 0), R)), j = S.length - 2 - o.j;
      return { q: o.q, j, hecho: [...S.slice(0, j + 1), o.q] };
    } };
  }
  const kmReves = (R, k) => Math.round((R - k) * 1000) / 1000;
  /** La ruta como se recorre en el regreso: los lugares en orden contrario, con sus km desde el destino, y al final la ciudad de inicio. */
  const rutaAlReves = (x, ini) => ({ ...x, paradas: [...x.paradas.slice(0, -1).reverse().map((s) => ({ ...s, km: kmReves(x.km, s.km) })), { ...ini, km: x.km }] });

  /** Los trozos del recorrido del grupo, uno tras otro (cada uno de su largo en km) y un punto claro en cada unión. Python manda el orden. */
  function trozos(C, tramos, km, u = 1) {
    let a = 0, s = "", uniones = "";
    tramos.filter((t) => t.km > 0).forEach((t, i, v) => {
      const b = i === v.length - 1 ? km : Math.min(a + t.km, km);
      if (b <= a) return;
      const A = C.en(a), B = C.en(b), P = [A.q, ...C.S.slice(A.j + 1, B.j + 1), B.q];
      s += `<path d="${dd(P)}" fill="none" stroke="${col(t.color)}" stroke-width="${6 * u}" stroke-linecap="butt" stroke-linejoin="round"/>`;
      if (i < v.length - 1 && b < km) uniones += `<circle cx="${B.q[0].toFixed(1)}" cy="${B.q[1].toFixed(1)}" r="${4 * u}" fill="var(--surface)"/>`;
      a = b;
    });
    return s + uniones;
  }

  /** La línea recorrida hasta `km`: entera o, en el grupo, por tramos de colores. */
  function hechoSVG(C, km, tramos, u = 1) {
    const P = dd(C.en(km).hecho);
    return `<path d="${P}" fill="none" stroke="${col("camino")}" stroke-width="${11 * u}" stroke-linecap="round" stroke-linejoin="round"/>`
      + (tramos ? trozos(C, tramos, km, u) : `<path d="${P}" fill="none" stroke="var(--accent)" stroke-width="${6 * u}" stroke-linecap="round" stroke-linejoin="round"/>`);
  }
  /** Dónde se paran los corredores para el punto `q` del camino sin salirse por los lados. `c` = lo que ocupan ({x0, x1, y0, y1}). */
  const ancla = (q, c) => [Math.min(Math.max(q[0], 4 - c.x0), W - 4 - c.x1), q[1]];
  const ocupa = ([x, y], c) => ({ x0: x + c.x0, x1: x + c.x1, y0: y + c.y0, y1: y + c.y1 });
  /** Cuánto se suben los corredores sobre el km exacto (unidades del mapa; 14 con la escala 0.8) y lo que ocupan ya subidos: {x0, x1, y0, y1}. */
  const piesDe = (k) => 14 * k / 0.8;
  const cuerpoDe = (n, resto, k) => { const c = CORREDOR.caja(n, resto, k), p = piesDe(k); return { ...c, y0: c.y0 - p, y1: c.y1 - p }; };
  const chocan = (a, b) => a.x0 < b.x1 && a.x1 > b.x0 && a.y0 < b.y1 && a.y1 > b.y0;
  const HUECOS = [8, 22];   // a qué distancia del punto se prueban los lados (unidades del mapa)
  /** Dónde se paran los corredores quietos sin tapar nada. `P` = el punto del camino, `c` = lo que ocupan respecto a sus pies ({x0, x1, y0, y1}, `CORREDOR.caja`),
   *  `pies` = cuánto se suben sobre el punto, `obst` = cajas de dibujos, puntos y nombres de los lugares, `muestras` = puntos del camino (los que están a menos de
   *  16 del punto propio no cuentan), `vis` = la ventana del mapa acercado (se prefiere un lugar dentro). El primer lugar libre: arriba (como siempre), luego der, izq, abajo y diagonales a 8 y a 22, y arriba a 22.
   *  -> {x, y, id, n} (los pies) o null si no hay ninguno. */
  function lugarLibre(P, c, pies, obst, muestras, u = 1, vis = null) {
    const cx = (x) => Math.min(Math.max(x, 4 - c.x0), W - 4 - c.x1);
    const lista = [{ id: "arriba", x: cx(P[0]), y: P[1] - pies, n: 0 }];
    HUECOS.forEach((g0, anillo) => {
      const g = g0 * u, der = P[0] + g - c.x0, izq = P[0] - g - c.x1, medio = P[1] - (c.y0 + c.y1) / 2, sobre = P[1] - g - c.y1, bajo = P[1] + g - c.y0;
      [["der", der, medio], ["izq", izq, medio], ["abajo", P[0], bajo], ["arriba-der", der, sobre], ["arriba-izq", izq, sobre], ["abajo-der", der, bajo], ["abajo-izq", izq, bajo]]
        .forEach(([id, x, y], i) => lista.push({ id, x, y, n: 1 + anillo * 10 + i }));
      if (anillo) lista.push({ id: "arriba", x: cx(P[0]), y: P[1] - pies - g, n: 20 });
    });
    const libre = (q, enVentana) => {
      const b = { x0: q.x + c.x0, x1: q.x + c.x1, y0: q.y + c.y0, y1: q.y + c.y1 };
      if (enVentana && (b.x0 < vis.x + 4 || b.x1 > vis.x + vis.w - 4 || b.y0 < vis.y + (vis.bt || 0) + 4 || b.y1 > vis.y + vis.h - 4)) return false;
      if (b.x0 < 4 || b.x1 > W - 4 || b.y0 < 4 || b.y1 > H - 4 || obst.some((x) => chocan(b, x))) return false;
      return !muestras.some(([x, y]) => Math.hypot(x - P[0], y - P[1]) > 16 * u && x > b.x0 && x < b.x1 && y > b.y0 && y < b.y1);
    };
    return (vis && lista.find((q) => libre(q, true))) || lista.find((q) => libre(q, false)) || null;   // primero uno que quede dentro de la ventana
  }

  /** La esquina para `n` botones de 44 px: abajo a la izquierda o a la derecha, o bajo las etiquetas de arriba. La que no tape a los
   *  corredores y tape menos lugares y camino. -> {id: "ai" | "ad" | "si" | "sd", x0, y0, x1, y1} */
  function esquina({ n, k, vb, sin }, cuerpo, cam) {   // `vb`: la ventana del mapa acercado; `sin`: una esquina que no se usa (ocupada por otro botón)
    const v0 = vb || { x: 0, y: 0, w: W, h: H };
    const w = (n * 44 + (n - 1) * 4) * k, alto = 44 * k, m = 8 * k, arriba = 60 * k;
    const cajas = [["ai", m, v0.h - m - alto], ["ad", v0.w - m - w, v0.h - m - alto], ["si", m, arriba], ["sd", v0.w - m - w, arriba]]
      .filter(([id]) => id !== sin).map(([id, x0, y0]) => ({ id, x0: v0.x + x0, y0: v0.y + y0, x1: v0.x + x0 + w, y1: v0.y + y0 + alto }));
    const peso = (b) => (cuerpo && chocan(b, cuerpo) ? 1000 : 0)
      + 10 * cam.N.filter(([x, y]) => chocan(b, { x0: x - 16, x1: x + 16, y0: y - 40, y1: y + 8 })).length
      + cam.S.filter(([x, y]) => x > b.x0 && x < b.x1 && y > b.y0 && y < b.y1).length;
    return cajas.reduce((a, b) => (peso(b) < peso(a) ? b : a));
  }

  /** El mapa en SVG. `rs` = rutas que se dibujan, `ruta` = la de la persona, `km` = lo que lleva, `todo` = todas las rutas del país.
   *  `tramos` (grupo, opcional) = [{km, color: "g1"…"g12"|"g0"}]: lo recorrido se pinta por tramos seguidos, cada uno de su largo.
   *  `geo` (solo con una ruta): {cuerpo} = lo que ocupan los corredores ya subidos (`cuerpoDe`), para que las etiquetas no queden debajo; aquí se le pone `C`,
   *  el camino. Los corredores se dibujan aparte (`ponerCorredor`). Con `geo.rep` ({n, k}: cuántos botones de repetir y unidades del mapa por
   *  px) aquí se escoge su esquina (`geo.esquina`) y las etiquetas tampoco quedan debajo. Con `geo.reg` (el regreso de la única ruta) `km` se
   *  cuenta desde el destino: lo recorrido sale de allá y los km de cada lugar también. */
  function mapaSVG({ d, rs, ruta, km, todo, alt, tramos, geo = {} }) {
    const mp = d.mapa, ini = mp.inicio;
    const pr = proyDe(d, rs, todo);   // una sola ruta va más abajo: arriba cabe el corredor
    const z = !todo && geo.z > 1 ? geo.z : 1, u = 1 / z;   // acercado: lo que se dibuja a mano se achica z veces en el mapa para verse igual de grande en pantalla
    const COSTA = cat(mp.costa.map((q) => pr(...q)), 6, true), A = mp.agua && cat(mp.agua.map((q) => pr(...q)), 6, true);
    const cams = rs.map((x) => camino(x, ini, pr)), reg = !!geo.reg && !todo, C = todo ? null : reg ? alReves(cams[0], rs[0].km) : cams[0];
    const tierra = (x, y) => dentro(x, y, COSTA) && !(A && dentro(x, y, A));
    const nombres = !todo && geo.nombres ? new Set(geo.nombres) : null;   // los lugares con nombre a la vista (Python); null = todos
    const obst = [...cams.flatMap((q) => q.S), ...cams.flatMap((q) => q.N.flatMap((n) => [n, [n[0], n[1] - 24], [n[0] - 24, n[1] + 12], [n[0] + 24, n[1] + 12]]))];
    const sem = (ruta ? ruta.id : "x"), a = azar(sem.charCodeAt(0) * 977 + (sem.charCodeAt(1) || 0) * 31 + (todo ? 5 : 0) + 7);
    const decos = [], mares = [], bloques = [], tope = todo ? 1e9 : Math.round(26 * z * z);   // misma densidad a la vista en todas las vistas: acercado hay z² veces más puntos de azar (y adornos z veces más chicos)
    const intentos = todo ? 260 : Math.min(Math.round(260 * z * z), 4000);   // los adornos se filtran al final (nada encima de nombres, dibujos ni corredores)
    let nm = 0;
    const pu = [pr(mp.isla[0], mp.isla[1])];
    for (let i = 0; i < intentos; i++) {
      const x = 14 + a() * (W - 28), y = 62 + a() * (H - 76), r = a();
      if (obst.some((o) => Math.hypot(o[0] - x, o[1] - y) < 26 * u) || pu.some((o) => Math.hypot(o[0] - x, o[1] - y) < 30 * u)) continue;
      if (tierra(x, y)) {
        if ([[18, 0], [-18, 0], [0, 12]].some(([m, n]) => !tierra(x + m * u, y + n * u))) continue;
        if (decos.length >= tope) continue;
        pu.push([x, y]);
        const f = DECO[mp.deco[r < 0.6 ? 0 : 1]], sc = (0.8 + r * 0.4) * u;
        if (f) decos.push({ box: { x0: x - 18 * sc, x1: x + 18 * sc, y0: y - 26 * sc, y1: y + 8 * sc }, svg: `<g class="v-deco" data-ocupa="${[x - 18 * sc, y - 26 * sc, x + 18 * sc, y + 8 * sc].map((q) => q.toFixed(1)).join(" ")}"><g transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${sc.toFixed(3)})">${f()}</g></g>` });
      } else if (x > 26 * u && x < W - 26 * u && ![[24, 0], [-24, 0], [0, 18], [0, -26]].some(([m, n]) => tierra(x + m * u, y + n * u))) {
        pu.push([x, y]);
        const f = nm < (todo ? 2 : Math.round(2 * z * z)) ? DECO[mp.mar[nm++ % mp.mar.length]] : null;
        mares.push({ box: { x0: x - 16 * u, x1: x + 16 * u, y0: y - 24 * u, y1: y + 8 * u }, svg: f ? `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${u.toFixed(3)})"><g class="v-flota">${f()}</g></g>`
          : `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${u.toFixed(3)})"><path class="v-ola" d="M-11 0q5.5 -6 11 0t11 0" fill="none" stroke="${col("mar2")}" stroke-width="2.5" stroke-linecap="round"/></g>` });
      }
    }
    const [ix, iy] = pr(mp.isla[0], mp.isla[1]), [jx, jy] = pr(mp.isla[0] + mp.isla[2], mp.isla[1] + mp.isla[3]);
    const vb = z > 1 ? { x: 0, y: 0, w: W / z, h: H / z, bt: geo.franja ? geo.franja * (W / z) : 0 } : null;   // `franja`: lo que tapan los chips, en fracción del ancho
    let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(alt)}"><rect y="${-H}" width="${W}" height="${3 * H}" fill="${col("mar")}"/>`
      + `<path d="${dd(COSTA)}Z" fill="${col("tierra")}" stroke="${col("mar2")}" stroke-opacity=".45" stroke-width="${22 * u}" stroke-linejoin="round"/>`
      + `<path d="${dd(COSTA)}Z" fill="${col("tierra")}" stroke="${col("orilla")}" stroke-width="${9 * u}" stroke-linejoin="round"/><path d="${dd(COSTA)}Z" fill="${col("tierra")}"/>`
      + `<ellipse cx="${ix.toFixed(1)}" cy="${iy.toFixed(1)}" rx="${Math.abs(jx - ix).toFixed(1)}" ry="${Math.abs(jy - iy).toFixed(1)}" fill="${col("tierra")}" stroke="${col("orilla")}" stroke-width="${4 * u}"/>`
      + (A ? `<path d="${dd(A)}Z" fill="${col("mar")}" stroke="${col("orilla")}" stroke-width="${3 * u}"/>` : "") + "\u0001";
    cams.forEach((q, i) => {
      const hecha = todo && (rs[i].hecha || (d.estado === "en_camino" && d.ruta && rs[i].id === d.ruta.id));   // la ruta en curso también se ve resaltada
      s += `<path d="${dd(q.S)}" fill="none" stroke="${col(hecha ? "camino" : "falta")}" stroke-width="${(hecha ? 6 : 5) * u}" stroke-linecap="round"${hecha ? "" : ` stroke-dasharray="${u} ${11 * u}"`}/>`;
    });
    geo.C = C;
    geo.muestras = cams.flatMap((q) => q.S);   // el camino de todas las rutas dibujadas
    geo.cam = cams[0];
    if (C) s += `<g class="v-hecho">${hechoSVG(C, km, tramos, u)}</g>`;
    const cuerpo = C && geo.cuerpo ? ocupa(ancla(C.en(km).q, geo.cuerpo), geo.cuerpo) : null;
    const punto = C ? (([x, y]) => ({ x0: x - 9 * u, x1: x + 9 * u, y0: y - 9 * u, y1: y + 9 * u }))(C.en(km).q) : null;   // el km exacto: ninguna etiqueta encima
    if (vb && C) {   // la ventana abre centrada en el monito; la zona por la que se puede mover es la de la ruta con un margen
      const xs = cams[0].N.map((q) => q[0]), ys = cams[0].N.map((q) => q[1]), mg = 30;
      const lim = { x0: Math.max(0, Math.min(...xs) - mg), x1: Math.min(W, Math.max(...xs) + mg), y0: Math.max(0, Math.min(...ys) - mg), y1: Math.min(H, Math.max(...ys) + mg),
        cy: (Math.min(...ys) + Math.max(...ys)) / 2 };
      const q0 = C.en(km).q, c = geo.cuerpo;
      if (c) {   // los corredores se ven completos al abrir: la zona incluye todo lo que pueden ocupar junto al punto (`lugarLibre`: hasta 22 de distancia)
        const w = c.x1 - c.x0, ex = { x0: q0[0] - 22 * u - w, x1: q0[0] + 22 * u + w, y0: q0[1] + c.y0 - 22 * u, y1: q0[1] + 22 * u + (c.y1 - c.y0) };
        lim.x0 = Math.max(0, Math.min(lim.x0, ex.x0 - 8)); lim.x1 = Math.min(W, Math.max(lim.x1, ex.x1 + 8));
        lim.y0 = Math.min(lim.y0, ex.y0 - 8); lim.y1 = Math.max(lim.y1, ex.y1 + 8);
        lim.extra = ex;
      }
      lim.S = cams[0].S;
      ponerVB({ setAttribute() {} }, vb, lim, q0[0], q0[1], geo.eje);
      Object.assign(geo, { vb, lim });
      s = s.replace(`viewBox="0 0 ${W} ${H}"`, `viewBox="${vb.x.toFixed(1)} ${vb.y.toFixed(1)} ${vb.w.toFixed(1)} ${vb.h.toFixed(1)}"`);
    }
    const arribaLibre = vb ? vb.y + vb.bt : 0;   // acercado: nada de lugares ni etiquetas bajo los chips
    if (geo.rep) { geo.rep.vb = vb; geo.rep.sin = geo.sin; }
    const rep = C && geo.rep ? esquina(geo.rep, cuerpo, cams[0]) : null;
    if (rep) geo.esquina = rep.id;
    // lugares: la etiqueta busca un sitio donde no choque con otra
    const cajas = [], choca = (x, y, w) => cajas.some((b) => Math.abs(b[0] - x) < (b[2] + w) / 2 + 2 * u && Math.abs(b[1] - y) < 13 * u);
    rs.forEach((x, i) => cams[i].N.forEach((n, j) => { if (!todo || !j || j === cams[i].N.length - 1) cajas.push([n[0], n[1] - 9 * u, 26 * u], [n[0], n[1] - 20 * u, 26 * u]); }));
    const ya = new Set();
    const lug = (nombre, [x, y], dibujo, k, on, grande, idx) => {
      if (ya.has(nombre)) return "";
      ya.add(nombre);
      const d = (n) => n * u, visible = !nombres || nombres.has(idx);   // sin nombre a la vista: punto y dibujo; el nombre sale al tocarlo (`v-tap`)
      const tx = nombre + (todo || !k ? "" : ` · ${k}`), aw = tx.length * 6.4 * u, es = (todo ? 0.62 : grande ? 1.15 : geo.lejos ? 0.55 : 0.82) * u;
      const sitios = [[x, y + d(20)], [x + aw / 2 + d(14), y + d(4)], [x - aw / 2 - d(14), y + d(4)], [x, y + d(32)], [x + aw / 2 + d(20), y + d(16)], [x - aw / 2 - d(20), y + d(16)], [x, y - d(44)],
        [x, y + d(46)], [x + aw / 2 + d(30), y - d(18)], [x - aw / 2 - d(30), y - d(18)], [x, y - d(76)],
        [x + aw / 2 + d(12), y - d(10)], [x - aw / 2 - d(12), y - d(10)], [x + aw / 2 + d(50), y + d(4)], [x - aw / 2 - d(50), y + d(4)], [x, y + d(60)], [x, y - d(58)], [x + d(30), y - d(44)], [x - d(30), y - d(44)]]
        .map(([m, o]) => [Math.min(Math.max(m, aw / 2 + 5), W - aw / 2 - 5), o]);
      const libre = ([m, o]) => o > Math.max(10, arribaLibre + d(12)) && o < H - 6 && ![cuerpo, rep, punto].some((b) => b && chocan(b, { x0: m - aw / 2, x1: m + aw / 2, y0: o - d(10), y1: o + d(3) }));
      // el primer sitio sin choques; si no hay, el libre del corredor que menos se encime (pesa más tapar otra etiqueta que un dibujo)
      const estorba = ([m, o]) => cajas.reduce((a, b) => a + (Math.abs(b[1] - o + d(4)) < d(13) ? Math.max(0, (b[2] + aw) / 2 + d(2) - Math.abs(b[0] - m)) * (b[3] || 1) : 0), 0);
      const [lx, ly] = visible ? sitios.find((q) => libre(q) && !choca(q[0], q[1] - d(4), aw)) || sitios.filter(libre).sort((a, b) => estorba(a) - estorba(b))[0] || sitios[0]
        : [Math.min(Math.max(x, aw / 2 + 5), W - aw / 2 - 5), y - d(11) - 51 * es];   // el nombre que sale al tocar va encima del dibujo
      if (visible) { cajas.push([lx, ly - d(4), aw, 10]); bloques.push({ x0: lx - aw / 2, x1: lx + aw / 2, y0: ly - d(11), y1: ly + d(4) }); }
      const tapa = [x - 27 * es, y - d(7) - 51 * es, x + 27 * es, y - d(7) + 2 * es].map((q) => q.toFixed(1)).join(" ");   // lo que ocupa el dibujo
      const tp = tapa.split(" ").map(Number);
      bloques.push({ x0: tp[0], y0: tp[1], x1: tp[2], y1: tp[3] }, { x0: x - d(8), x1: x + d(8), y0: y - d(8), y1: y + d(8) });
      const letra = z > 1 ? ` style="font-size:${d(11).toFixed(2)}px;stroke-width:${d(4).toFixed(2)}px"` : "";
      const info = !todo && geo.datos ? geo.datos[idx] : null, toca = !!info && !!(info.dato || info.nota);   // Python trae su dato y su nota ya escritos
      return `<g class="v-lugar${toca ? " vr-tocable" : ""}" data-km="${k}" data-nombre="${esc(nombre)}" data-i="${idx}"${toca ? ` tabindex="0" role="button" aria-label="${esc(T("sitio.viaje.lugar_ver", { lugar: nombre }))}"` : ""}><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${d(14)}" fill="transparent"/>`
        + `<circle class="v-punto" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${d(6)}" fill="${on ? "var(--accent)" : "var(--surface)"}" stroke="var(--surface)" stroke-width="${d(2.5)}"/>`
        + `<g class="v-dibujo" data-ocupa="${tapa}"><g transform="translate(${x.toFixed(1)} ${(y - d(7)).toFixed(1)}) scale(${es.toFixed(3)})"><g opacity="${on ? 1 : 0.82}">${dib(dibujo)}</g></g></g>`
        + `<text class="v-lbl${on ? "" : " v-no"}${visible ? "" : " v-tap"}" x="${lx.toFixed(1)}" y="${ly.toFixed(1)}"${letra}${visible ? ` data-caja="${[lx - aw / 2, ly - d(11), lx + aw / 2, ly + d(4)].map((q) => q.toFixed(1)).join(" ")}"` : ""}>${esc(tx)}</text></g>`;
    };
    s += lug(ini.nombre, cams[0].N[0], ini.dibujo, reg ? rs[0].km : 0, !reg || km >= rs[0].km, reg, 0);   // la meta se dibuja más grande
    rs.forEach((x, i) => x.paradas.forEach((q, j) => {
      const ultima = j === x.paradas.length - 1, k = reg ? kmReves(x.km, q.km) : q.km;
      if (!todo || ultima) s += lug(q.nombre, cams[i].N[j + 1], q.dibujo, k, todo ? !!x.hecha : km >= k, ultima && !todo && !reg, j + 1);
    }));
    const libres = (v) => v.filter((q) => ![...bloques, cuerpo, punto, rep].some((b) => b && chocan(q.box, b))).map((q) => q.svg).join("");
    return s.replace("\u0001", libres(mares) + libres(decos)) + "</svg>";
  }

  // ── el corredor en el mapa: va donde va la ruta y, con km nuevos, corre desde lo último que se vio en este teléfono ──
  const ESPERA = 600, CARRERA = 2800, LETRERO = 1400;   // ms: antes de salir, corriendo y lo que se queda el nombre del último lugar
  const DESLIZA = 450;   // ms que tardan los corredores en deslizarse al lugar libre al terminar de correr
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
  /** Lo que el regreso agrega a una llave del teléfono: las de ida quedan como siempre (lo ya visto no se repite). */
  const deSentido = (sentido) => (sentido === "regreso" ? "-regreso" : "");
  /** La llave de lo último visto: por cuenta, por viaje (`quien` = "p" el personal, "g<id>" el de un grupo), por ruta y sentido. */
  const llaveKm = (quien, ruta, sentido) => {
    const l = ((((typeof ui === "function" ? ui() : {}).primer_inicio || {}).barras) || {}).llave;
    return l === undefined || l === null ? null : `viaje-km-${l}-${quien}-${ruta}${deSentido(sentido)}`;
  };
  const sinMovimiento = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const suave = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

  /** Pone los corredores sobre el mapa ya pintado. `o`: { C (camino), cuerpo, lista, resto, k, ruta, km, tramos, llave (null = quieto y sin
   *  guardar nada), paso (clave del letrero), alMeta() (una vez, con el mapa a la vista: ya llegó, corriendo o porque ya estaba) }. Deja en `mapa.parar()` cómo cancelar. La animación solo avanza con el mapa a la vista y se
   *  cancela sola si el mapa sale de la página. Los dibujos de los lugares que quedan debajo se esconden. */
  function ponerCorredor(mapa, o) {
    const svg = mapa.querySelector("svg");
    if (!svg) return;
    const { C, ruta, km } = o, R = ruta.km, u = o.u || 1;
    const pies = piesDe(o.k), marcar = (tag, at) => { const n = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const a in at) n.setAttribute(a, at[a]); svg.appendChild(n); return n; };
    const piquito = marcar("path", { class: "v-piquito", fill: "var(--ink)", opacity: 0.85 });   // encima del camino, debajo de los corredores
    const marca = marcar("circle", { class: "v-marca", r: 6 * u, fill: "var(--accent)", stroke: "var(--surface)", "stroke-width": 2.5 * u });
    const lugares = [...svg.querySelectorAll(".v-lugar")].map((g) => ({ nombre: g.getAttribute("data-nombre"), km: Number(g.getAttribute("data-km")),
      punto: g.querySelector(".v-punto"), texto: g.querySelector("text"), dibujo: g.querySelector(".v-dibujo") }));
    lugares.forEach((l) => { if (l.texto && l.texto.classList && !l.texto.classList.contains("v-tap")) svg.appendChild(l.texto); });   // los nombres a la vista van sobre la rayita del punto, debajo de los corredores
    const quienes = CORREDOR.peloton(svg, o.lista, o.resto);
    const linea = svg.querySelector(".v-hecho");
    const adornos = [...svg.querySelectorAll(".v-deco")].map((n) => { const [x0, y0, x1, y1] = n.getAttribute("data-ocupa").split(" ").map(Number); return [n, { x0, y0, x1, y1 }]; });
    // lo que ocupan los corredores respecto a sus pies, y el lugar donde se quedan quietos al final (null = arriba y se esconde lo que tapan)
    const cp = { ...o.cuerpo, y0: o.cuerpo.y0 + pies, y1: o.cuerpo.y1 + pies };
    const num = (n, a) => (n && n.getAttribute ? Number(n.getAttribute(a)) : NaN);
    const obst = lugares.flatMap((l) => {
      const cj = l.texto && l.texto.getAttribute ? (l.texto.getAttribute("data-caja") || "").split(" ").map(Number) : [], cxp = num(l.punto, "cx"), cyp = num(l.punto, "cy");
      const dib = (l.dibujo.getAttribute("data-ocupa") || "").split(" ").map(Number);
      return [dib.length === 4 ? { x0: dib[0], y0: dib[1], x1: dib[2], y1: dib[3] } : null, Number.isFinite(cxp) && Number.isFinite(cyp) ? { x0: cxp - 7 * u, x1: cxp + 7 * u, y0: cyp - 7 * u, y1: cyp + 7 * u } : null,
        cj.length === 4 && cj.every(Number.isFinite) ? { x0: cj[0], y0: cj[1], x1: cj[2], y1: cj[3] } : null].filter(Boolean);
    });
    if (o.vb && o.vb.bt) obst.push({ x0: o.vb.x, x1: o.vb.x + o.vb.w, y0: o.vb.y - 1000, y1: o.vb.y + o.vb.bt });   // la franja bajo los chips
    const fin = lugarLibre(C.en(km).q, cp, pies, obst, o.muestras || [], u, o.vb || null);
    if (fin && o.rep && o.cam && mapa.querySelectorAll) {   // los botones de repetir se eligen con la caja final de los corredores
      const caja = ocupa([fin.x, fin.y], cp), r = esquina(o.rep, caja, o.cam);
      const b = [...mapa.querySelectorAll(".v-rep")].find((n) => /\ben-/.test(n.getAttribute("class") || ""));
      if (b) b.setAttribute("class", "v-rep en-" + r.id);
    }
    function pinta(k, ms, corre, g = 1) {
      const P = C.en(k).q, q = ancla(P, o.cuerpo), lado = C.en(Math.min(k + 2, R)).q[0] >= C.en(Math.max(k - 2, 0)).q[0] ? 1 : -1;
      const yb = P[1] - pies + 2 * u, pb = Math.min(Math.max(P[0], q[0] + o.cuerpo.x0 + 5 * u), q[0] + o.cuerpo.x1 - 5 * u);   // el piquito baja de los pies al punto
      if (o.sigue) o.sigue(P);   // el mapa acercado va con el monito (hasta que la persona lo mueve)
      marca.setAttribute("cx", P[0]);
      marca.setAttribute("cy", P[1]);
      // quieto en la meta: de arriba (donde corrió) al lugar libre; corriendo o sin lugar libre, arriba como siempre
      const fondo = !corre && fin && k === km ? g : 0, sx = q[0] + (fin ? (fin.x - q[0]) * fondo : 0), sy = P[1] - pies - (corre ? Math.abs(Math.sin(ms / 95)) * 2.5 : 0) + (fin ? (fin.y - (P[1] - pies)) * fondo : 0);
      if (Math.abs(sx - q[0]) < 0.5 && Math.abs(sy - (P[1] - pies)) < 0.5 || corre || !fin) {
        piquito.setAttribute("d", `M${pb - 5 * u} ${yb}L${pb + 5 * u} ${yb}L${P[0]} ${P[1] - 5 * u}Z`);
        piquito.setAttribute("stroke", "none");
      } else {   // a un lado: un palito del punto al lugar más cercano de los pies
        const fx = Math.max(sx + cp.x0 + 10 * u, Math.min(P[0], sx + cp.x1 - 10 * u)), fy = Math.max(sy + cp.y0 + 30 * o.k, Math.min(P[1], sy));
        piquito.setAttribute("d", `M${P[0]} ${P[1]}L${fx} ${fy}`);
        piquito.setAttribute("stroke", "var(--ink)");
        piquito.setAttribute("stroke-width", 2 * u);
        piquito.setAttribute("stroke-linecap", "round");
      }
      quienes.coloca(sx, sy, o.k, lado);
      quienes.pose(corre ? "corre" : k >= R ? "festeja" : "quieto", corre ? ms / 95 : 0);
      const yo = ocupa([sx, sy], cp);
      adornos.forEach(([n, b]) => n.classList.toggle("v-tapado", chocan(yo, b)));   // un adorno que quedaría bajo los corredores se esconde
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
    let cuadro = 0, bailaId = 0, ojo = null, ms = 0, antes = null, ultimo = 0, anotado = false, avisado = false;
    const alMeta = () => { if (o.alMeta && !avisado && mapa.isConnected !== false) { avisado = true; o.alMeta(); } };
    function parar() {
      if (cuadro) cancelAnimationFrame(cuadro);
      cuadro = 0;
      if (bailaId) cancelAnimationFrame(bailaId);
      bailaId = 0;
      if (ojo) ojo.disconnect();
      ojo = null;
      if (letrero) letrero.remove();
    }
    function escena() {
      const t = Math.min(Math.max((ms - ESPERA) / CARRERA, 0), 1), k = t >= 1 ? km : desde + (km - desde) * suave(t);   // t = avance de la carrera; u = escala del mapa
      linea.innerHTML = hechoSVG(C, k, o.tramos, u);
      pinta(k, ms, t > 0 && t < 1, t >= 1 ? suave(Math.min((ms - ESPERA - CARRERA) / DESLIZA, 1)) : 0);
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
      if (t >= 1 && !anotado) { anotado = true; guardarKm(o.llave, km); }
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
    if (o.mio && quienes.monos) monitoMio(svg, quienes, o.lista.findIndex((q) => q && q.yo), o.mio, { bailando: () => cuadro || bailaId, pinta: () => pinta(km, 0, false), marca: (id) => { bailaId = id; } });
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
  /** Tu monito en el mapa (el de `i` en el pelotón): lleva una marca «⋯» junto a la cabeza y, al tocarlo (un toque de verdad: arrastrar el mapa no cuenta), abre el
   *  menú chico «Ver mi monito» (#monito/<zona>) · «Bailar». Con teclado: Enter o espacio. Los demás del pelotón siguen sin voz ni toque. `e`: {bailando(), pinta(), marca(id)}. */
  function monitoMio(svg, quienes, i, zona, e) {
    const mono = quienes.monos[i];
    if (!mono || typeof DS === "undefined" || !DS.menuChico) return;
    const nodo = mono.g, ns = "http://www.w3.org/2000/svg", pon = (tag, at, padre) => { const n = document.createElementNS(ns, tag); for (const a in at) n.setAttribute(a, at[a]); padre.appendChild(n); return n; };
    quienes.g.removeAttribute("aria-hidden");
    quienes.monos.forEach((m, j) => { if (j !== i) m.g.setAttribute("aria-hidden", "true"); });
    pon("rect", { x: -22, y: -76, width: 44, height: 80, fill: "transparent" }, nodo);   // el lugar donde se toca: todo el cuerpo
    const marca = pon("g", { class: "v-yo-mas", "aria-hidden": "true" }, nodo);
    pon("circle", { cx: 14, cy: -70, r: 8 }, marca);
    pon("text", { x: 14, y: -66 }, marca).textContent = "⋯";
    let visto = false;   // el pulso suave sale una sola vez por teléfono, hasta el primer toque (nunca con «reducir movimiento»)
    try { visto = !!localStorage.getItem("monito-menu-visto"); } catch (x) { visto = true; }
    if (!visto && !sinMovimiento()) marca.setAttribute("class", "v-yo-mas v-pulso");
    const etiqueta = T("sitio.monito.menu_etq");
    Object.entries({ role: "button", tabindex: "0", "aria-haspopup": "menu", "aria-label": etiqueta, class: "v-corredor v-yo" }).forEach(([k, v]) => nodo.setAttribute(k, v));
    const bailar = () => {
      if (e.bailando()) return;
      const ini = performance.now(), quieto = sinMovimiento(), dura = quieto ? 900 : 1800;
      const paso = (t) => {
        const ms = t - ini;
        if (ms >= dura || !svg.isConnected) { e.marca(0); e.pinta(); return; }
        if (quieto) mono.pose("gana", 0); else mono.pose(Math.floor(ms / 225) % 2 ? "festeja" : "gana", ms / 90);
        e.marca(requestAnimationFrame(paso));
      };
      e.marca(requestAnimationFrame(paso));
    };
    const abrir = () => { marca.setAttribute("class", "v-yo-mas"); try { localStorage.setItem("monito-menu-visto", "1"); } catch (x) { /* sin almacenamiento */ } return abrirMenu(); };
    const abrirMenu = () => DS.menuChico(nodo, [{ texto: T("sitio.monito.menu_ver"), alElegir: () => { location.hash = `#monito/${zona}`; } }, { texto: T("sitio.monito.menu_bailar"), alElegir: bailar }], { etiqueta });
    let abajo = null;
    nodo.addEventListener("pointerdown", (ev) => { abajo = { x: ev.clientX, y: ev.clientY }; });
    nodo.addEventListener("click", (ev) => { const a = abajo; abajo = null; if (a && Math.hypot(ev.clientX - a.x, ev.clientY - a.y) <= 6) abrir(); });   // un arrastre del mapa no abre nada
    nodo.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); abrir(); } });
  }
  const NOMBRE_MS = 2000;   // lo que se queda a la vista el nombre de un lugar que se toca
  /** Tocar un lugar sin nombre a la vista muestra su nombre un momento (sin mover nada: va encima de su dibujo). */
  function toqueNombre(svg, datos, host) {
    let reloj = 0, abajo = null;
    svg.addEventListener("pointerdown", (e) => { abajo = { x: e.clientX, y: e.clientY }; });
    const toca = (g, e) => {
      const info = datos && host ? datos[Number(g.getAttribute("data-i"))] : null;
      if (!info || !(info.dato || info.nota) || typeof DS === "undefined" || !DS.globoLugar) return false;
      if (e) e.stopPropagation();
      svg.querySelectorAll(".v-ver").forEach((n) => n.classList.remove("v-ver"));
      DS.globoLugar(host, g.querySelector(".v-punto") || g, { nombre: g.getAttribute("data-nombre"), dato: info.dato, nota: info.nota });
      return true;
    };
    svg.addEventListener("keydown", (e) => {
      const g = e.target && e.target.closest ? e.target.closest(".v-lugar") : null;
      if (g && (e.key === "Enter" || e.key === " ") && toca(g)) e.preventDefault();
    });
    svg.addEventListener("click", (e) => {
      const a = abajo; abajo = null;
      if (a && Math.hypot(e.clientX - a.x, e.clientY - a.y) > 6) return;   // un arrastre del mapa no es un toque
      const g = e.target && e.target.closest ? e.target.closest(".v-lugar") : null, t = g ? g.querySelector(".v-tap") : null;
      if (g && toca(g, e)) return;   // con globito, el nombre ya va en él
      if (!t) return;
      svg.querySelectorAll(".v-ver").forEach((n) => n.classList.remove("v-ver"));
      clearTimeout(reloj);
      t.classList.add("v-ver");
      svg.appendChild(g);   // por encima de los demás dibujos
      reloj = setTimeout(() => t.classList.remove("v-ver"), NOMBRE_MS);
    });
  }
  /** Arrastrar el mapa acercado con el dedo (pointer events): libre o solo de lado (`g.eje`), sin salirse de `g.lim`. Un toque corto no lo mueve. */
  function arrastre(svg, g) {
    let ini = null;
    svg.addEventListener("pointerdown", (e) => { if (!e.button) ini = { x: e.clientX, y: e.clientY, vx: g.vb.x, vy: g.vb.y, id: e.pointerId, mueve: false }; });
    svg.addEventListener("pointermove", (e) => {
      if (!ini || e.pointerId !== ini.id) return;
      const dx = e.clientX - ini.x, dy = e.clientY - ini.y;
      if (!ini.mueve) {
        if (Math.hypot(dx, dy) < 6) return;
        ini.mueve = g.movido = true;
        if (svg.setPointerCapture) try { svg.setPointerCapture(e.pointerId); } catch (x) { /* sin captura: sigue por el svg */ }
      }
      const pu = g.vb.w / (svg.clientWidth || W);
      ponerVB(svg, g.vb, g.lim, ini.vx - dx * pu + g.vb.w / 2, ini.vy - dy * pu + g.vb.h / 2, g.eje);
    });
    ["pointerup", "pointercancel"].forEach((t) => svg.addEventListener(t, () => { ini = null; }));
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
  /** Una pastilla a un lado del sello (el «×N» a la derecha, el «⇄» del dorado a la izquierda): lo que va dentro no gira ni tapa el dibujo. */
  const pastilla = (clase, x, texto, tam) => `<g class="${clase}"><circle cx="${x}" cy="66" r="14" fill="var(--viaje-tierra)" stroke="currentColor" stroke-width="2"/>`
    + `<text x="${x}" y="66" dy=".35em" text-anchor="middle" font-size="${tam}" font-weight="700" fill="currentColor">${esc(texto)}</text></g>`;
  /** El sello (o su hueco): redondo si es personal, de ocho lados si es de grupo. Pendiente = silueta punteada y tenue. Con `dorado`: oro,
   *  fondo, doble aro grueso y «⇄». Con `numero`: «×N». Lo decide Python; sin esas claves sale el sello normal. */
  function selloSVG(x, giro) {
    const on = x.hecho, oro = !!(on && x.dorado), f = FORMA[x.grupo ? "h" : "c"];
    const tinta = !on ? "var(--muted)" : oro ? "var(--viaje-dorado)" : x.grupo ? "var(--morado)" : "var(--accent)";
    const aros = oro ? `<g fill="var(--viaje-dorado-fondo)" stroke="currentColor" stroke-width="4">${f(54)}</g><g fill="none" stroke="currentColor" stroke-width="2.5">${f(47)}</g>`
      : `<g fill="none" stroke="currentColor" stroke-width="${on ? 3 : 1.8}"${on ? "" : ' stroke-dasharray="4 5"'}>${f(52)}</g>`
        + (on ? `<g fill="none" stroke="currentColor" stroke-width="1">${f(46)}</g>` : "");
    const marcas = (oro ? pastilla("p-vaiven", 18, "⇄", 17) : "") + (on && x.numero ? pastilla("p-veces", 102, `×${x.numero}`, 12) : "");
    const ls = lineas(x.nombre), y0 = ls.length > 1 ? 27 : 32;
    const txt = ls.map((q, i) => `<text x="60" y="${y0 + i * 10}" text-anchor="middle" font-size="9" font-weight="700" letter-spacing=".3" fill="currentColor">${esc(q)}</text>`).join("");
    const fecha = on && x.fecha ? `<text x="60" y="${x.grupo ? 98 : 100}" text-anchor="middle" font-size="8.5" font-weight="600" fill="currentColor">${esc(x.fecha)}</text>` : "";
    const arte = `<g transform="translate(60 ${ls.length > 2 ? 90 : 88}) scale(.7)" style="${MONO}" opacity="${on ? 1 : 0.5}">${dib(x.dibujo)}</g>`;
    return `<svg class="p-sello${on ? "" : " p-hueco"}${oro ? " p-dorado" : ""}" viewBox="0 0 120 120" focusable="false" aria-hidden="true" style="color:${tinta};transform:rotate(${on ? giro : 0}deg)">`
      + `${aros}<g opacity="${on ? 1 : 0.7}">${txt}</g>${arte}${fecha}${marcas}</svg>`;
  }
  const GIROS = [-8, 5, -3, 7, -6, 4];
  const giroDe = (id) => GIROS[[...id].reduce((a, ch) => a + ch.charCodeAt(0), 0) % GIROS.length];

  const CANDADO = '<svg viewBox="0 0 24 24" focusable="false"><path d="M8 11V8a4 4 0 0 1 8 0v3" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/><rect x="5" y="11" width="14" height="9" rx="2.5" fill="currentColor"/></svg>';

  /** El pasaporte, una sola pantalla con dos partes siempre a la vista: «Mi pasaporte» (los sellos ganados, personales y de grupo, en el orden
   *  en que se ganaron; sin ninguno, el texto de vacío) y, debajo, «Sellos por ganar» (los que faltan de cada país, con candado o «En camino»).
   *  Tocar un hueco dice cómo se gana o cuándo se ganó (y cuántas veces) y deja repetir sus escenas (ida y regreso).
   *  `o`: { quien {foto, reloj} (el monito de cada panel), repetir(tipo, hueco, ruta en ese sentido, boton) }. Altura fija: la hoja, cada parte y el pie miden siempre lo mismo (los sellos se
   *  desplazan si son muchos). */
  function pasaporteNodo(pas, est, o) {
    const hojas = pas.hojas, ganados = {};
    hojas.forEach((x) => x.sellos.forEach((q) => { if (q.hecho) ganados[q.id] = q; }));
    const mios = pas.orden.map((id) => ganados[id]).filter(Boolean);
    const credDe = {}, hojaDe = {};   // id de sello -> la hoja de su país si trae credencial (el Camino) / la hoja de su país (para «Ver en grande»)
    hojas.forEach((x) => x.sellos.forEach((q) => { hojaDe[q.id] = x; if (x.credencial) credDe[q.id] = x; }));

    // Un solo panel abierto a la vez, justo debajo de lo que se tocó: tocarlo otra vez lo esconde y la hoja crece hacia abajo.
    let abierto = null;   // {boton, panel}
    const nuevoPanel = () => h("div", { class: "p-panel", "aria-live": "polite", hidden: true });
    function cerrar() {
      if (!abierto) return;
      abierto.boton.setAttribute("aria-expanded", "false");
      abierto.panel.replaceChildren();
      abierto.panel.hidden = true;
      abierto = null;
    }
    function alternar(boton, panel, contenido) {
      const era = abierto && abierto.boton === boton;
      cerrar();
      if (era) return;
      panel.replaceChildren(...contenido());
      panel.hidden = false;
      boton.setAttribute("aria-expanded", "true");
      abierto = { boton, panel };
    }

    /** El monito de arriba del panel (`q.monito`): lugar fijo de 92 × 106 px con su texto a la derecha, vestido con lo que lleva en la zona de esa hoja
     *  (`m.viste`; sin él, sin nada). */
    function monitoNodo(m, completo) {
      const NS = "http://www.w3.org/2000/svg", svg = document.createElementNS(NS, "svg");
      svg.setAttribute("viewBox", "-40 -84 80 92"); svg.setAttribute("aria-hidden", "true");
      const texto = h("p", {}, h("b", {}, m.titulo), ...(m.texto ? [h("br"), m.texto] : []), ...(completo ? [h("br"), h("span", { class: "p-completo" }, T("sitio.viaje.pas_completo"))] : []));
      if (typeof CORREDOR !== "undefined") CORREDOR.monito(svg, { ...(o.quien || {}), viste: m.viste || [] });
      return { nodos: [h("div", { class: "p-mono" }, svg, texto)] };
    }
    function delSello(q) {   // lo que se dice de un sello, su monito y sus videos
      const zona = hojaDe[q.id] || null;
      const mono = q.monito ? monitoNodo(q.monito, !!(zona && zona.completo)) : null;
      const grande = zona ? h("a", { class: "p-grande", href: `#monito/${zona.pais}` }, T("sitio.monito.ver_en_grande")) : null;   // Mi monito, en la zona de esta hoja
      const det = h("p", { class: "p-det" });
      det.replaceChildren(...[h("span", { class: "p-dice" }, q.detalle), q.cuentas ? h("span", { class: "p-cuentas" }, q.cuentas) : null].filter(Boolean));
      const hoja = credDe[q.id] || null;   // en el Camino, además, la credencial
      const reps = h("div", { class: "v-rep" }, ["ida", "regreso"].flatMap((s) => {   // las de ida y, si las hay, las del regreso
        if (s === "regreso" && !q.inicio) return [];
        const x = lado({ ...q, id: q.ruta }, s, q.inicio);
        return botonesRepetir(x, (t, boton) => o.repetir(t, q, x, boton), s === "regreso");
      }));
      const compos = hoja ? ["compostela", "fisterrana"].filter((k) => hoja[k]).map((k) =>
        h("button", { type: "button", class: "boton oro", onclick: () => verCompostela(k, hoja[k]) }, T("sitio.viaje.ver_" + k))) : [];
      return [...(mono ? mono.nodos : []), det, grande, hoja ? credencialNodo(hoja.credencial) : null,
        compos.length ? h("div", { class: "p-compos" }, compos) : null, reps].filter(Boolean);
    }
    function hueco(q, panel) {
      const camino = q.estado === "en_camino";
      const abajo = h("span", { class: q.grupo ? "p-grupo" : "p-estado" },
        q.grupo ? `${T(camino ? "sitio.viaje.pas_en_camino" : "sitio.viaje.pas_grupo")} · ${q.grupo_nombre}` : camino ? T("sitio.viaje.pas_en_camino") : "");
      if (q.estado === "candado") abajo.innerHTML = CANDADO;
      const b = h("button", { type: "button", class: "p-slot", "data-id": q.id, "aria-expanded": "false",
        "aria-label": [q.detalle, q.cuentas, camino ? T("sitio.viaje.pas_en_camino") : ""].filter(Boolean).join(" ") }, h("span", { class: "p-arte" }), abajo);
      b.firstChild.innerHTML = selloSVG(q, giroDe(q.id));
      b.addEventListener("click", () => alternar(b, panel, () => delSello(q)));
      return b;
    }
    /** Los sellos de dos en dos y, tras cada par, el lugar de su panel. */
    const pares = (lista) => lista.flatMap((q, i) => {
      if (i % 2) return [];
      const panel = nuevoPanel();
      return [...lista.slice(i, i + 2).map((x) => hueco(x, panel)), panel];
    });
    const cab = (titulo, cuenta, id) => h("div", { class: "p-cab" }, h("h3", { id }, titulo), cuenta ? h("span", {}, cuenta) : null);
    const parte = (id, hijos) => h("div", { class: "p-sellos", role: "group", "aria-labelledby": id }, hijos);

    const faltan = hojas.map((x) => ({ x, falta: x.sellos.filter((q) => !q.hecho) })).filter((y) => y.falta.length);
    const mias = mios.length ? parte("p-t-mio", pares(mios)) : h("div", { class: "p-centro", role: "group", "aria-labelledby": "p-t-mio" }, h("p", {}, T("sitio.viaje.pas_vacio")));
    const nombrePais = (x) => [h("div", { class: "p-pais" }, `${x.nombre} · ${x.cuenta}`, x.variante ? h("small", {}, x.variante) : null, x.completo ? h("small", { class: "p-completo" }, T("sitio.viaje.pas_completo")) : null)];
    const lista = (grupos) => grupos.flatMap(({ x, falta }) => [...nombrePais(x), ...pares(falta)]);
    // Con la barra nueva (Viajes): «Por ganar» solo trae lo que va en camino; el resto de sellos, plegado debajo (Python marca `por_ganar`).
    const nuevo = typeof navViajes === "function" && navViajes() && hojas.some((x) => x.sellos.some((q) => "por_ganar" in q));
    const enCamino = nuevo ? faltan.map(({ x, falta }) => ({ x, falta: falta.filter((q) => q.por_ganar) })).filter((y) => y.falta.length) : faltan;
    const resto = nuevo ? faltan.map(({ x, falta }) => ({ x, falta: falta.filter((q) => !q.por_ganar) })).filter((y) => y.falta.length) : [];
    const nResto = resto.reduce((n, y) => n + y.falta.length, 0);
    const porGanar = enCamino.length || !nuevo ? [cab(T("sitio.viaje.pas_por_ganar"), "", "p-t-falta"), parte("p-t-falta", lista(enCamino))] : [];
    const todos = nResto ? [DS.desplegable({ titulo: T("sitio.viaje.pas_ver_todos", { n: nResto }), liga: true, clase: "p-todos" }, parte("p-t-todos", lista(resto)))] : [];
    const hoja = h("div", { class: "p-hoja" }, cab(T("sitio.viaje.pas_mio"), pas.texto_total, "p-t-mio"), mias, ...porGanar, ...todos);
    return h("section", { class: "v-card p-card" }, hoja);
  }

  // ── credencial y Compostela (el Camino) ──
  const FIG = {   // la figura de cada sello de tinta (Python elige cuál por lugar)
    cruz: '<path d="M0-9V9M-6-3H6" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/>',
    torre: '<path d="M-5 9V-4L0-10L5-4V9ZM-2 9V3H2V9" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
    catedral: '<path d="M-10 9V-2L-7-8L-4-2V9M4 9V-2L7-8L10-2V9M-4 9V1Q0-4 4 1V9" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>',
    concha: '<g transform="scale(1.25)"><path d="M0 4.5L-6.3-1.8Q-6.6-7.4 0-7.6Q6.6-7.4 6.3-1.8Z" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round"/><path d="M0 4.5L-4.4-5.6M0 4.5L-1.5-7.3M0 4.5L1.5-7.3M0 4.5L4.4-5.6M-2.6 4.6h5.2" stroke="currentColor" stroke-width=".9" fill="none"/></g>',
  };
  const TINTAS = ["var(--viaje-tinta-azul)", "var(--viaje-tinta-roja)", "var(--viaje-tinta-verde)", "var(--viaje-tinta-morada)"];
  const GIRO_SELLO = [-12, 8, -4, 14, -9, 5];
  const escSvg = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  /** El sello de tinta de una casilla (rotado, de una de 4 tintas) o, sin fecha, un círculo punteado con el nombre. */
  function casillaSVG(c, i) {
    if (!c.fecha) return `<svg viewBox="0 0 80 80" aria-hidden="true"><circle cx="40" cy="38" r="25" fill="none" stroke="var(--viaje-cred-borde)" stroke-width="1.4" stroke-dasharray="3 4"/><text x="40" y="42" text-anchor="middle" font-size="9" fill="var(--viaje-cred-tenue)">${escSvg(c.corto)}</text></svg>`;
    const oval = i % 3 === 1, borde = oval ? '<ellipse rx="30" ry="22" fill="none" stroke="currentColor" stroke-width="2"/>'
      : '<circle r="27" fill="none" stroke="currentColor" stroke-width="2.2"/><circle r="23" fill="none" stroke="currentColor" stroke-width=".8"/>';
    return `<svg viewBox="0 0 80 80" aria-hidden="true"><g transform="translate(40 40) rotate(${GIRO_SELLO[i % 6]})" style="color:${TINTAS[c.tinta % 4]}" opacity=".9">${borde}<g transform="translate(0 -4)">${FIG[c.figura] || FIG.concha}</g><text y="${oval ? 13 : 15}" text-anchor="middle" font-size="7.5" font-weight="700" letter-spacing=".4" fill="currentColor">${escSvg(c.corto.toUpperCase())}</text></g></svg>`;
  }
  /** La credencial: una casilla por lugar; tocar una escribe su `dice` en un renglón de altura fija. */
  function credencialNodo(c) {
    const dice = h("p", { class: "cred-dice", "aria-live": "polite" }, T("sitio.viaje.cred_toca"));
    const caja = c.casillas.map((x, i) => {
      const b = h("button", { type: "button", class: "cred-caja", "aria-label": x.dice, onclick: () => dice.replaceChildren(x.dice) });
      b.innerHTML = casillaSVG(x, i);
      return b;
    });
    return h("div", { class: "cred" }, h("header", {}, h("b", {}, T("sitio.viaje.cred_t")), h("span", {}, c.cuenta)), h("div", { class: "cred-rejilla" }, caja), dice);
  }
  /** La hoja de la Compostela (o la Fisterrana): un recuerdo de la app, no el documento oficial. */
  function verCompostela(clave, x) {
    const fis = clave === "fisterrana";
    const concha = h("span", { class: "compo-concha", "aria-hidden": "true" });
    concha.innerHTML = typeof CORREDOR !== "undefined" ? CORREDOR.pieza("concha_oro") : "";
    const hoja = h("div", { class: "compo" }, h("span", { class: "s" }, T("sitio.viaje.compo_marca")), h("span", { class: "t" }, T(fis ? "sitio.viaje.fister_t" : "sitio.viaje.compo_t")),
      h("span", { class: "s" }, T("sitio.viaje.compo_ruta")), h("p", {}, T("sitio.viaje.compo_consta")), h("span", { class: "n" }, x.nombre), h("p", {}, x.texto), concha,
      h("small", {}, T(fis ? "sitio.viaje.fister_leyenda" : "sitio.viaje.compo_leyenda")));
    const dl = DS.dialogo({ titulo: T(fis ? "sitio.viaje.fister_t" : "sitio.viaje.compo_t"), cuerpo: [hoja] });
    dl.classList.add("dialogo-compo");
    const alSalir = () => dl.close();
    window.addEventListener("hashchange", alSalir);
    dl.addEventListener("close", () => { window.removeEventListener("hashchange", alSalir); dl.remove(); });
    document.body.append(dl); dl.showModal();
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
  /** Una escena de una ruta y sentido en un viaje (`quien` = "p" el personal, "g<id>" el de un grupo), en este teléfono. */
  const llaveEscena = (quien, ruta, tipo, sentido) =>
    (llaveCuenta() === null ? null : `viaje-escena-${llaveCuenta()}-${quien}-${ruta}${deSentido(sentido)}-${tipo}`);
  /** La ruta (o el hueco del pasaporte) `x` como se ve en ese sentido: en el regreso la meta es la ciudad de inicio (`ini`) y las escenas
   *  son las suyas; el sello que cae es el de la ruta (`sello`), que es uno solo. */
  function lado(x, sentido, ini) {
    const s = sentido === "regreso" ? "regreso" : "ida", y = { ...x, sentido: s, vista: (x.sentidos || {})[s] || x.vista };
    return s === "ida" ? y : { ...y, nombre: ini.nombre, dibujo: ini.dibujo, sello: x.dibujo, escenas: x.escenas_regreso || {} };
  }
  const REGRESO = "#regreso";   // en lo visto del pasaporte, el regreso de un sello se anota aparte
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

  /** La llegada del pasaporte que este teléfono todavía no ha visto: {sello (el más reciente), sentido, anotar()} o null (y entonces anota
   *  los sellos que no necesitan escena). `anotar` deja vistos todos los nuevos: nunca salen en cadena. Lo ya visto en el mapa de un grupo no
   *  cuenta. El regreso de un sello se anota aparte y, en un teléfono nuevo, no sale (el sello no dice cuándo fue). */
  function llegadaPendiente(pas) {
    const llave = llaveSellos();
    if (!llave || !pas) return null;
    const vistos = leerVistos(llave);
    if (vistos === undefined) return null;
    const slots = {};
    pas.hojas.forEach((x) => x.sellos.forEach((q) => { if (q.hecho && !q.de_paso) slots[q.id] = { sello: q, sentido: "ida", escenas: q.escenas, reciente: q.reciente }; }));
    const idas = pas.orden.filter((id) => slots[id]);
    const regresos = idas.filter((id) => (slots[id].sello.escenas_regreso || {}).llegada).map((id) => {
      const q = slots[id].sello;
      slots[id + REGRESO] = { sello: q, sentido: "regreso", escenas: q.escenas_regreso, reciente: false };
      return id + REGRESO;
    });
    const orden = [...idas, ...regresos];
    const deSello = (id) => { const { sello, sentido } = slots[id]; return llaveEscena(sello.id.split("/")[2], sello.ruta, "llegada", sentido); };
    const faltan = nuevos(orden, slots, vistos).filter((id) => (slots[id].escenas || {}).llegada && sinVer(deSello(id)));
    if (!faltan.length) { if (vistos === null || orden.some((id) => !vistos.includes(id))) guardarVistos(llave, orden); return null; }
    const { sello, sentido } = slots[faltan[faltan.length - 1]];
    return { sello, sentido, anotar: () => { guardarVistos(llave, orden); faltan.forEach((id) => anotarEscena(deSello(id))); } };
  }

  /** Abre el video de la ruta `x` ({id, nombre, km, dibujo, escenas, sentido}, ya vista en su sentido: `lado`) desde la parte `tipo`; al verla (terminar o cerrar) queda anotada.
   *  Solo trae lo desbloqueado: de lo demás el botón sale apagado. `o`: { quien, grupo, lista y resto (los corredores), volver, hasta y auto (ver
   *  ESCENAS.abrir), alVer(), alCerrar() }. false si no se pudo abrir. */
  function verEscena(tipo, x, o) {
    const datos = (t) => (x.escenas[t] ? { tipo: t, id: x.escenas[t], nombre: x.nombre, km: x.km, arte: dib(x.dibujo), sello: dib(x.sello || x.dibujo),
      grupo: !!o.grupo, corredores: o.lista, resto: o.resto } : null);
    // a dónde llega (en el regreso, `nombre` ya es a dónde se regresa) y cuántos km faltan según lo que se ve de esa ruta
    const falta = x.vista && typeof x.vista.km === "number" && x.km > 0 && x.vista.km < x.km ? Math.max(1, Math.ceil(x.km - x.vista.km)) : null;
    return typeof ESCENAS !== "undefined" && !!ESCENAS.abrir({ salida: datos("salida"), llegada: datos("llegada"), desde: tipo, hasta: o.hasta,
      destino: x.nombre, falta_km: falta, auto: !!o.auto,
      volver: o.volver, onCerrar: o.alCerrar, onVisto: () => { anotarEscena(llaveEscena(o.quien, x.id, tipo, x.sentido)); if (o.alVer) o.alVer(); } });
  }
  /** La que sale sola en esta pintada (nunca más de una). `s`: { tipo, x (la ruta), quien, grupo, lista, resto, enMapa (antes corre en el
   *  mapa hasta la meta), alVer }. `listo`: ya se cerró (o no hizo falta) y el mapa queda como siempre. */
  const escenaSola = (s) => Object.assign(s, { lanzada: false, listo: false,
    lanzar(alCerrar) {
      if (s.lanzada) return;
      s.lanzada = true;
      const cerrar = () => { s.listo = true; if (alCerrar) alCerrar(); };
      if (!sinVer(llaveEscena(s.quien, s.x.id, s.tipo, s.x.sentido)) || !verEscena(s.tipo, s.x, { ...s, auto: s.tipo === "salida", alCerrar: cerrar })) cerrar();
    } });
  const hayEscenas = () => typeof ESCENAS !== "undefined" && !ESCENAS.abierta();
  /** La salida de la ruta en curso, si este teléfono no la ha visto. */
  function salidaSola(d, de) {
    const r = d.estado === "en_camino" && d.ruta ? d.rutas.find((q) => q.id === d.ruta.id) : null;
    const x = r ? lado(r, r.sentido, d.mapa.inicio) : null;
    return x && (x.escenas || {}).salida && sinVer(llaveEscena(de.quien, x.id, "salida", x.sentido)) ? escenaSola({ tipo: "salida", hasta: "salida", x, ...de, ...de.quienes(x) }) : null;
  }
  /** Tu viaje: primero una llegada nueva de tu pasaporte (aunque ya vayas en otra ruta o sea de un grupo); si no, la salida. */
  function solaPersonal(d, quienes) {
    if (!hayEscenas()) return null;
    const p = llegadaPendiente(d.pasaporte);
    if (!p) return salidaSola(d, { quien: "p", grupo: false, quienes });
    const q = p.sello, aqui = d.estado === "llego" && !!d.ruta && q.id === `${d.pais.id}/${d.ruta.id}/p` && (d.ruta.sentido || "ida") === p.sentido;
    const x = aqui ? lado(d.rutas.find((r) => r.id === d.ruta.id), p.sentido, d.mapa.inicio) : lado({ ...q, id: q.ruta }, p.sentido, q.inicio);
    return escenaSola({ tipo: "llegada", x, quien: q.id.split("/")[2], grupo: !!q.grupo, ...quienes(x), enMapa: aqui, alVer: p.anotar });
  }
  /** El viaje del grupo: la llegada de la ruta recién terminada (o de una que este teléfono venía siguiendo y ya cambiaron); si no, la salida. */
  function solaGrupo(d, quien, quienes) {
    if (!hayEscenas()) return null;
    const vistos = (llaveSellos() && leerVistos(llaveSellos())) || [];   // un sello de grupo ya visto en el viaje personal no se repite
    const nueva = (x) => !!(x.escenas || {}).llegada && !vistos.includes(`${d.pais.id}/${x.id}/${quien}${x.sentido === "regreso" ? REGRESO : ""}`)
      && sinVer(llaveEscena(quien, x.id, "llegada", x.sentido));
    const todas = d.rutas.flatMap((r) => ["ida", "regreso"].map((s) => lado(r, s, d.mapa.inicio)));
    const actual = (x) => !!d.ruta && x.id === d.ruta.id && x.sentido === (d.ruta.sentido || "ida");
    const aqui = d.estado === "llego" ? todas.find(actual) : null;
    const seguida = (x) => { const l = llaveKm(quien, x.id, x.sentido), km = l ? leerKm(l) : null; return typeof km === "number" && km < x.km; };
    const x = aqui && nueva(aqui) ? aqui : todas.find((r) => !actual(r) && seguida(r) && nueva(r));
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
  /** Los botones para repetir lo desbloqueado de la ruta `x` (de lo bloqueado no hay botón). `marcado`: los del regreso cuando salen junto a
   *  los de ida (el pasaporte): llevan «⇄». */
  function botonesRepetir(x, alTocar, marcado) {
    const fin = marcado ? "_regreso" : "";
    return ["salida", "llegada"].filter((t) => typeof ESCENAS !== "undefined" && (x.escenas || {})[t]).map((t) => {
      const icono = h("span", { "aria-hidden": "true" });
      icono.innerHTML = `<svg viewBox="0 0 24 24" focusable="false">${ICONO_ESCENA[t]}</svg>`;
      const b = h("button", { type: "button", class: "v-rep-b", id: "v-rep-" + t + (marcado ? "-regreso" : ""), "data-tipo": t, "aria-label": T("sitio.viaje.esc_rep_" + t + fin), onclick: () => alTocar(t, b) },
        icono, h("small", {}, (marcado ? "⇄ " : "") + T("sitio.viaje.esc_corto_" + t)));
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
    if (x.puede_regreso && x.regreso_km >= 1 && x.regreso_km < x.km)   // un regreso a medias (abandonado): sus km siguen guardados
      return h("em", { class: "v-ins suave" }, T("sitio.viaje.guardado_regreso", { km: Math.floor(x.regreso_km) }));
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
   *  tarjeta mide siempre lo de la más alta. Con una ruta en curso solo está esa: sin fila y sin botón, pero sí el de «Ver zona» (el mapa de todas las rutas, con la tuya resaltada).
   *  `mira` ({id, todo}) = lo que se está viendo; `est.fila` guarda el desplazamiento entre repintados.
   *  Una ruta con `puede_regreso` tiene dos botones («Hacer la ida» y «Hacer el regreso») en el lugar del de siempre.
   *  `o`: { tramos(x), leyenda(x), llegada() (tapa el mapa en la ruta recién terminada), boton(x, sentido) -> {texto, alTocar(boton)}, menu() (el ⋯ de
   *  la ruta en curso; sin él no hay), corredores(x) -> {lista: [{foto, color}], resto, k} (quién va en el mapa), quien ("p" | "g<id>", para
   *  recordar lo visto), paso (clave del letrero al pasar por un lugar), repetir(tipo, x, boton) (los botones junto al mapa; `llegada` los
   *  recibe para ponerlos en su pantalla), sola (la escena que sale sola, ver `escenaSola`), titulo, sub, aviso }; todo menos `sub` y `aviso`
   *  puede faltar. Devuelve {nodo, montar(), cierraSola()}: `montar` va ya puesta en la página; `cierraSola`, al cerrarse `sola`. */
  /** «Mi monito ›»: la liga de la derecha del renglón bajo el mapa (el mismo lugar en el personal y en el de grupo; el renglón ya existe, no suma altura).
   *  Abre #monito/<zona> con el país que se mira. Solo con una ruta en curso o recién terminada; nada en el sitio del coach. */
  const puedeMonito = (d) => ["en_camino", "llego"].includes(d.estado) && !!d.pais && !!d.pais.id && !(typeof deCoach === "function" && deCoach());
  function monitoLiga(d) {
    if (!puedeMonito(d)) return null;
    return h("a", { class: "v-monito", id: "v-monito", href: `#monito/${d.pais.id}` }, T("sitio.viaje.hoy_monito"));
  }
  function tarjetaViaje(d, mira, est, o) {
    const solo = d.estado === "en_camino";
    const elegida = () => d.rutas.find((x) => x.id === mira.id);
    const vistas = solo ? [elegida()] : d.rutas;   // las rutas que tiene la tarjeta
    const mapa = h("div", { class: "v-mapa" });
    const nombreDe = (x) => (x.sentido === "regreso" ? x.vista.titulo : x.nombre);   // en el regreso manda el texto de Python
    const botones = solo ? [] : d.rutas.map((x) => h("button", { type: "button", class: "v-ruta", id: "v-fila-" + x.id, "aria-pressed": "false",
      onclick: () => { mira.id = x.id; mira.todo = false; o.aviso.textContent = ""; mostrar(); } },
    svgDib(x.dibujo), h("span", { class: "v-rn" }, x.nombre), h("small", {}, T("sitio.viaje.km_ruta", { km: x.km })), h("span", { class: "v-slot" }, insignia(x))));
    const fila = solo ? null : h("div", { class: "v-fila-rutas", role: "group", "aria-label": T("sitio.viaje.rutas_t") }, botones);
    const paneles = vistas.map((x) => h("div", { class: "v-panel", "data-ruta": x.id }, h("div", { class: "v-num" }, x.vista.resumen), barraNodo(x.vista.pct, nombreDe(x)),
      o.leyenda ? o.leyenda(x) : null, h("p", { class: "v-sec" }, x.vista.linea), h("p", { class: "v-mini" }, x.vista.mini)));
    const accion = o.boton && !solo ? DS.boton("", { id: "v-accion", onclick: () => o.boton(elegida()).alTocar(accion) }) : null;
    const dos = accion && d.rutas.some((x) => x.puede_regreso) ? ["ida", "regreso"].map((s) => {
      const b = DS.boton(T("sitio.viaje.hacer_" + s), { id: "v-hacer-" + s, onclick: () => o.boton(elegida(), s).alTocar(b) });
      return b;
    }) : [];

    function pintarMapa() {
      const x = elegida(), v = x.vista, reg = !mira.todo && x.sentido === "regreso", lx = lado(x, x.sentido, d.mapa.inicio);
      const sola = o.sola && !o.sola.listo && o.sola.x.id === x.id && o.sola.x.sentido === lx.sentido ? o.sola : null;
      const corre = !!sola && !!sola.enMapa;   // recién terminada: antes corre hasta la meta, sin la pantalla de «llegaste» encima
      const tapa = !!o.llegada && !!d.ruta && x.id === d.ruta.id && !mira.todo && !corre;
      if (mapa.parar) mapa.parar();
      mapa.parar = null;
      const van = !mira.todo && o.corredores && typeof CORREDOR !== "undefined" ? o.corredores(x) : null;
      // mapa grande con muchos pueblos: Python dice qué lugares llevan nombre y si abre acercado; aquí solo se acerca (viewBox) o se ve todo
      const cerca = v.cerca && !mira.todo ? v.cerca : null, zz = cerca ? zoomDe(d, x, cerca.ancho_km) : 1, acerca = !!cerca && zz > 1.2 && !mira.lejos, zk = acerca ? zz : 1;
      const geo = van && van.lista.length ? { cuerpo: cuerpoDe(van.lista.length, van.resto, van.k / zk) } : {};
      Object.assign(geo, { z: zk, eje: cerca && cerca.eje, lejos: !!cerca && !acerca, nombres: !mira.todo && v.nombres ? v.nombres : null, sin: !!cerca && zz > 1.2 ? "ad" : null,
        franja: acerca ? 58 / (mapa.clientWidth || 288) : 0 });   // 58 px: los chips (8 + 44) y un respiro
      const tramos = !mira.todo && o.tramos ? o.tramos(x) : null;
      const reps = o.repetir && !mira.todo ? botonesRepetir(lx, (t, b) => o.repetir(t, lx, b)) : [];
      if (reps.length && !tapa && !solo) geo.rep = { n: reps.length, k: W / (mapa.clientWidth || 288) / zk };
      geo.reg = reg;
      geo.datos = !mira.todo && v.datos ? v.datos : null;
      mapa.innerHTML = mapaSVG({ d, rs: mira.todo ? d.rutas : [x], ruta: x, km: v.km, todo: mira.todo, alt: mira.todo ? d.textos.mapa_alt : v.mapa_alt, tramos, geo });
      const svg = mapa.querySelector ? mapa.querySelector("svg") : null;
      if (mapa.setAttribute) mapa.setAttribute("class", "v-mapa" + (geo.vb ? ` v-pan v-pan-${geo.eje === "x" ? "x" : "xy"}` : ""));
      if (svg && svg.addEventListener) {
        toqueNombre(svg, mira.todo ? null : v.datos, mapa);
        if (geo.vb) { arrastre(svg, geo); geo.sigue = (P) => { if (!geo.movido) ponerVB(svg, geo.vb, geo.lim, P[0], P[1], geo.eje); }; }
      }
      const zoom = T(!mira.todo ? "sitio.viaje.ver_todo" : d.ruta && x.id === d.ruta.id ? "sitio.viaje.ver_ruta" : "sitio.viaje.ver_una");
      const botonZoom = h("button", { type: "button", id: "v-zoom", onclick: () => { mira.todo = !mira.todo; pintarMapa(); mapa.querySelector("#v-zoom").focus({ preventScroll: true }); } }, zoom);
      const etq = h("span", { class: "v-etq" }, mira.todo ? d.pais.nombre : reg ? v.titulo : T("sitio.viaje.de_a", { inicio: d.mapa.inicio.nombre, ruta: x.nombre }));
      // con una ruta en curso los botones de repetir ocupan la izquierda: «Ver zona» va a la derecha (al ver la zona ya no hay de esos botones)
      mapa.append(h("div", { class: "v-chips" }, ...(tapa ? [h("span", {}), etq] : !solo || mira.todo ? [botonZoom, etq]
        : [reps.length ? h("div", { class: "v-rep" }, reps) : h("span", {}), etq, botonZoom])));
      if (cerca && zz > 1.2 && !mira.todo) {   // solo en rutas que abren de cerca: «Ver todo» / «Acercar» (mismo lugar y tamaño)
        mapa.append(h("button", { type: "button", id: "v-cerca", class: "v-cerca", onclick: () => { mira.lejos = acerca; pintarMapa(); mapa.querySelector("#v-cerca").focus({ preventScroll: true }); } },
          T(acerca ? "sitio.viaje.cerca_todo" : "sitio.viaje.cerca_acercar")));
      }
      if (geo.esquina) mapa.append(h("div", { class: "v-rep en-" + geo.esquina }, reps));
      if (tapa) mapa.append(o.llegada(reps));
      // solo corre (y recuerda) el mapa de la ruta en curso o recién terminada; mientras sale la escena de salida, espera quieto
      const recuerda = (corre || (solo && !(sola && sola.tipo === "salida"))) && d.ruta && x.id === d.ruta.id;
      const alMeta = corre ? () => sola.lanzar(cierraSola) : null;
      // en el regreso el camino y los lugares van al revés: el corredor sale del destino y mira hacia donde avanza sobre la curva
      if (geo.cuerpo) ponerCorredor(mapa, { ...van, k: van.k / zk, u: 1 / zk, sigue: geo.sigue, vb: geo.vb, C: geo.C, muestras: geo.muestras, rep: geo.rep, cam: geo.cam, cuerpo: geo.cuerpo, mio: puedeMonito(d) ? d.pais.id : null, ruta: reg ? rutaAlReves(x, d.mapa.inicio) : x, km: v.km, tramos, paso: o.paso,
        llave: recuerda ? llaveKm(o.quien, x.id, x.sentido) : null, alMeta });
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
      if (accion) {
        accion.textContent = o.boton(x).texto;
        accion.hidden = !!x.puede_regreso;
        dos.forEach((b) => { b.hidden = !x.puede_regreso; });
      }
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
      "aria-label": solo ? nombreDe(elegida()) : null }, paneles);
    const nodo = h("section", { class: "v-card" }, mapa, h("p", { class: "v-variante" }, h("span", {}, d.pais.variante || ""), monitoLiga(d)), fila, h("div", { class: "v-cuerpo" },
      o.titulo && !solo ? h("h2", {}, o.titulo) : null, datos, accion ? h("div", { class: "v-acciones" }, accion, dos) : null, o.aviso,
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
  /** «Ver otras rutas» (viaje en camino) y «Volver a mi ruta» (ya mirando): un solo renglón de botón en el mismo lugar, así abrir y cerrar no
   *  cambian la altura. Pide `GET <urlVer>[?pais=<id>]`; Python manda `textos.mirando` solo al mirar. Nada se guarda. */
  function mirarNodo(d, urlVer, repintar, falla) {
    const mirando = !!(d.textos && d.textos.mirando);
    if (!mirando && d.estado !== "en_camino") return null;
    const b = DS.boton(T(mirando ? "sitio.viaje.volver_ruta" : "sitio.viaje.ver_otras"), { id: "v-mirar", variante: "sec", onclick: async () => {
      try {
        const resp = await fetch(mirando ? urlVer : `${urlVer}?pais=${encodeURIComponent(d.pais.id)}`, { credentials: "same-origin", headers: { Accept: "application/json" } });
        if (!resp.ok) throw new Error(String(resp.status));
        repintar(await resp.json(), "v-mirar");
      } catch (e) { falla(); }
    } });
    return h("div", { class: "v-mirar" }, b);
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
    const est = ops.estado || (ops.estado = { nivel: "mapa" });
    const ruta = d.ruta, llego = d.estado === "llego", vacio = d.estado === "sin_empezar", suelto = d.estado === "sin_ruta", previa = !!d.previa;
    const urlVer = url.replace(/\/elegir$/, "");
    const aviso = h("p", { class: "v-aviso", role: "alert" });
    const quienes = () => ({ lista: [{ foto: d.foto, reloj: d.reloj, viste: d.viste }], resto: 0 });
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
    const enviar = (id, boton, sentido) => guardar(url, { pais: d.pais.id, ruta: id, ...(sentido ? { sentido } : {}) }, boton, () => enfocarElegida(raiz, id));
    const abandonar = (boton) => guardar(urlVer + "/abandonar", { ruta: ruta.id }, boton, (nuevo) => enfocarElegida(raiz, rutaInicial(nuevo)));
    const elige = vacio && !previa;   // `previa` (otro país tras llegar) se comporta como «llegó»
    function accion(x, sentido) {   // el botón aparte, para la ruta que se está viendo
      const texto = elige ? T("sitio.viaje.empezar") : suelto ? textoSinRuta(x) : T(x.hecha ? "sitio.viaje.otra_vez" : "sitio.viaje.elegir_esta");
      return { texto, alTocar: (b) => enviar(x.id, b, sentido) };
    }
    function llegada(reps) {
      const verPas = d.pasaporte ? DS.boton(T("sitio.viaje.ver_pas"), { onclick: () => {
        est.nivel = "pasaporte"; if (window.usoPantalla) window.usoPantalla("pasaporte"); dibujar("v-nivel-pas");
        const lista = raiz.querySelector(".p-sellos"); if (lista) lista.scrollTop = lista.scrollHeight;   // el recién ganado va al final
      } }) : null;
      return pantallaLlego(d, reps, verPas);
    }

    function dibujar(foco) {
      soltarCorredor(raiz);
      soltarEspera(raiz);
      const nivel = d.pasaporte ? DS.segmento({ id: "v-nivel", etiqueta: T("sitio.viaje.nivel_etq"), activo: est.nivel, clase: "ancha",
        opciones: [{ id: "mapa", texto: T("sitio.viaje.nivel_mapa") }, { id: "pasaporte", texto: T("sitio.viaje.nivel_pas") }],
        onCambio: (id) => { est.nivel = id; if (id === "pasaporte" && window.usoPantalla) window.usoPantalla("pasaporte"); dibujar("v-nivel-" + (id === "mapa" ? "mapa" : "pas")); } }) : null;
      if (nivel) nivel.querySelectorAll("button").forEach((b) => { b.id = "v-nivel-" + (b.dataset.id === "mapa" ? "mapa" : "pas"); });
      const pasaporte = d.pasaporte && est.nivel === "pasaporte";
      const mirando = !!(d.textos && d.textos.mirando);
      const tarjeta = pasaporte ? null : tarjetaViaje(d, mira, est, { llegada: llego ? llegada : null, boton: mirando ? null : accion, aviso, menu: () => menuAbandonar(false, abandonar),
        corredores: () => { const q = quienes(); return { ...q, lista: q.lista.map((c) => ({ ...c, yo: true })), k: 0.95 }; }, quien: "p", paso: "sitio.viaje.paso", sola,
        repetir: (t, x, volver) => verEscena(t, x, { quien: "p", ...quienes(), volver }),
        titulo: T(mirando ? "sitio.viaje.mirando_t" : llego || previa ? "sitio.viaje.siguiente_t" : suelto ? "sitio.viaje.sin_ruta_t" : "sitio.viaje.empezar_t"),
        sub: mirando ? d.textos.mirando : T(llego || previa ? "sitio.viaje.siguiente_x" : suelto ? "sitio.viaje.sin_ruta_x" : "sitio.viaje.rutas_x") });
      const repintar = (nuevo, foco) => pintar(raiz, nuevo, { ...ops, estado: est }, foco), falla = () => { aviso.textContent = T("sitio.viaje.fallo"); };
      const pais = pasaporte ? null : paisNodo(d, urlVer, repintar, falla);
      const mirar = pasaporte ? null : mirarNodo(d, urlVer, repintar, falla);
      const libreta = pasaporte ? pasaporteNodo(d.pasaporte, est, {
        quien: quienes().lista[0], repetir: (t, q, x, volver) => verEscena(t, x, { quien: q.id.split("/")[2], grupo: !!q.grupo, ...quienes(), volver }) }) : null;
      raiz.replaceChildren(h("div", { class: "v-raiz" }, nivel, libreta || [pais, tarjeta.nodo, mirar]));
      if (tarjeta) tarjeta.montar();
      if (foco) { const e = raiz.querySelector("#" + foco); if (e) e.focus({ preventScroll: true }); }
      esperarSola(raiz, sola, tarjeta);
    }
    dibujar(foco0);
  }

  /** La pantalla de «llegaste» sobre el mapa; los botones de repetir van a los lados del dibujo (no le suman alto). */
  function pantallaLlego(d, reps = [], extra = null) {
    const de = (t) => reps.find((b) => b.dataset.tipo === t) || h("span", {});
    const meta = d.ruta.sentido === "regreso" ? d.mapa.inicio.dibujo : d.ruta.dibujo;
    return h("div", { class: "v-llego" }, h("div", { class: "v-llego-fila" }, reps.length ? de("salida") : null, svgDib(meta), reps.length ? de("llegada") : null),
      h("h2", { id: "v-llego-t", tabindex: "-1" }, d.textos.llego_t), h("p", {}, d.textos.llego_x), extra);
  }
  /** La escena pendiente sale al verse la pantalla; si antes toca correr en el mapa, la tarjeta del mapa la lanza al llegar. */
  function esperarSola(raiz, sola, tarjeta) {
    if (sola && !sola.lanzada && !(sola.enMapa && tarjeta)) raiz.espera = cuandoSeVea(raiz, () => sola.lanzar(tarjeta ? tarjeta.cierraSola : null));
  }
  const soltarEspera = (raiz) => { if (raiz.espera) raiz.espera(); raiz.espera = null; };

  /** Tu viaje de grupo (#juntos/<id>/viaje) con la respuesta de /api/grupos/<id>/viaje. `ops`: { csrf, url (POST), alElegir(), recargar(mensaje), mensaje, estado }.
   *  Con `pasaporte` (el de quien mira) lleva el mismo Mapa | Pasaporte que el viaje personal. Quien no administra puede tocar y mirar las rutas, sin el botón de elegir; las escenas las ve igual, una vez cada quien. */
  function pintarGrupo(raiz, d, ops = {}, foco0 = null) {
    const url = ops.url || "";
    const vacio = d.estado === "sin_empezar", llego = d.estado === "llego", suelto = d.estado === "sin_ruta", puede = !!d.puede_elegir, previa = !!d.previa;
    const urlVer = url.replace(/\/elegir$/, "");
    const mira = { id: rutaInicial(d), todo: false };
    const est = ops.estado || (ops.estado = {});
    if (!est.nivel) est.nivel = "mapa";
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
    const enviar = (id, boton, sentido) => guardar(url, { pais: d.pais.id, ruta: id, ...(sentido ? { sentido } : {}) }, boton, () => enfocarElegida(raiz, id));
    const abandonar = (boton) => guardar(urlVer + "/abandonar", { ruta: d.ruta.id }, boton, (nuevo) => enfocarElegida(raiz, rutaInicial(nuevo)));
    const elige = vacio && !previa;   // `previa` (otro país tras llegar) se comporta como «llegaron»
    function accion(x, sentido) {
      const texto = elige ? T("sitio.viaje.g_empezar") : suelto ? textoSinRuta(x) : T(x.hecha ? "sitio.viaje.otra_vez" : "sitio.viaje.elegir_esta");
      return { texto, alTocar: (b) => enviar(x.id, b, sentido) };
    }
    const tramos = (x) => [...x.vista.personas.map((p) => ({ km: p.km, color: "g" + p.color })), ...(x.vista.otros.km > 0 ? [{ km: x.vista.otros.km, color: "g0" }] : [])];

    function corredores(x) {   // a quiénes y cuántos más lo decide Python (`peloton`)
      const pel = x.vista.peloton;
      return pel ? { lista: pel.corredores.filter((q) => q.mapa).map((q) => ({ foto: q.foto, reloj: q.reloj, viste: q.viste, color: col("g" + q.color), yo: !!q.yo })), resto: pel.mas_mapa, k: 0.8 } : null;
    }
    const quien = "g" + ((url.match(/grupos\/([^/]+)\//) || [])[1] || "");
    function enEscena(x) {   // en las escenas salen hasta seis, y «+N» por el resto
      const pel = x.vista.peloton || {};
      return { lista: (pel.corredores || []).map((q) => ({ foto: q.foto, reloj: q.reloj, color: col("g" + q.color), yo: !!q.yo })), resto: pel.mas || 0 };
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

    function solo() {   // las escenas del pasaporte son de quien mira: sale solo él (su foto y su reloj, si salen en el pelotón)
      const yo = d.rutas.flatMap((x) => (x.vista && x.vista.peloton ? x.vista.peloton.corredores : [])).find((q) => q.yo) || {};
      return { lista: [{ foto: yo.foto, reloj: yo.reloj }], resto: 0 };
    }
    function llegada(reps) {
      const verPas = d.pasaporte ? DS.boton(T("sitio.viaje.ver_pas"), { onclick: () => {
        est.nivel = "pasaporte"; if (window.usoPantalla) window.usoPantalla("pasaporte"); dibujar("v-nivel-pas");
        const lista = raiz.querySelector(".p-sellos"); if (lista) lista.scrollTop = lista.scrollHeight;
      } }) : null;
      return pantallaLlego(d, reps, verPas);
    }

    function dibujar(foco) {
      soltarCorredor(raiz);
      soltarEspera(raiz);
      const nivel = d.pasaporte ? DS.segmento({ id: "v-nivel", etiqueta: T("sitio.viaje.nivel_etq"), activo: est.nivel, clase: "ancha",
        opciones: [{ id: "mapa", texto: T("sitio.viaje.nivel_mapa") }, { id: "pasaporte", texto: T("sitio.viaje.nivel_pas") }],
        onCambio: (id) => { est.nivel = id; if (id === "pasaporte" && window.usoPantalla) window.usoPantalla("pasaporte"); dibujar("v-nivel-" + (id === "mapa" ? "mapa" : "pas")); } }) : null;
      if (nivel) nivel.querySelectorAll("button").forEach((b) => { b.id = "v-nivel-" + (b.dataset.id === "mapa" ? "mapa" : "pas"); });
      if (d.pasaporte && est.nivel === "pasaporte") {
        const libreta = pasaporteNodo(d.pasaporte, est, { quien: solo().lista[0], repetir: (t, q, x, volver) => verEscena(t, x, { quien: q.id.split("/")[2], grupo: !!q.grupo, ...solo(), volver }) });
        raiz.replaceChildren(h("div", { class: "v-raiz" }, nivel, libreta));
        if (foco) { const e = raiz.querySelector("#" + foco); if (e) e.focus({ preventScroll: true }); }
        return;
      }
      const mirando = !!(d.textos && d.textos.mirando);
      const tarjeta = tarjetaViaje(d, mira, est, { tramos: vacio ? null : tramos, leyenda: vacio ? null : leyenda, boton: puede && !mirando ? accion : null, aviso,
        corredores, quien, paso: "sitio.viaje.g_paso", sola,
        repetir: (t, x, volver) => verEscena(t, x, { quien, grupo: true, ...enEscena(x), volver }),
        menu: puede ? () => menuAbandonar(true, abandonar) : null,
        llegada: llego ? llegada : null,
        titulo: T(mirando ? "sitio.viaje.mirando_t" : previa || llego ? "sitio.viaje.g_siguiente_t" : suelto ? "sitio.viaje.g_sin_ruta_t" : "sitio.viaje.g_empezar_t"),
        sub: mirando ? d.textos.mirando : T(!puede ? (suelto ? "sitio.viaje.g_sin_ruta_miembro" : "sitio.viaje.g_rutas_miembro")
          : llego || previa ? "sitio.viaje.g_siguiente_x" : suelto ? "sitio.viaje.g_sin_ruta_x" : "sitio.viaje.g_rutas_x") });
      const repintar = (nuevo, f) => pintarGrupo(raiz, nuevo, { ...ops, mensaje: "" }, f), falla = () => { aviso.textContent = T("sitio.viaje.fallo"); };
      const pais = paisNodo(d, urlVer, repintar, falla);
      raiz.replaceChildren(h("div", { class: "v-raiz" }, nivel, pais, tarjeta.nodo, mirarNodo(d, urlVer, repintar, falla)));
      tarjeta.montar();
      if (foco) { const e = raiz.querySelector("#" + foco); if (e) e.focus({ preventScroll: true }); }
      esperarSola(raiz, sola, tarjeta);
    }
    dibujar(foco0);
  }

  return { pintar, pintarGrupo, nuevos, llegadaPendiente, desdeDe, piesDe, cuerpoDe, lugarLibre, dib, sello: selloSVG, giro: giroDe };   // `dib` y `sello`: también el catálogo (/diseno)
})();
