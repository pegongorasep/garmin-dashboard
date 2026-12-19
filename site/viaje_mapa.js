// Tu viaje, el mapa (objeto `VIAJE_MAPA`): proyección y trazo de la ruta, el SVG del mapa con sus adornos, el corredor que corre por la ruta,
// el monito propio, los nombres que se tocan y el arrastre del mapa acercado. Se pide con Tu viaje antes de viaje_pasaporte.js y viaje.js.
// Python decide qué se ve; aquí solo se dibuja. Sin librerías. Colores solo con variables de tokens.css.
const VIAJE_MAPA = (() => {
  const { col, r, p, c, linea, dib } = DIBUJOS;   // viaje_dibujos.js, que se pide antes que este
  const W = 400, H = 390;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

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
    let desde = visto === undefined || sinMovimiento() || typeof IntersectionObserver === "undefined" ? km : desdeDe(visto, km);
    const anima = desde < km;
    let letrero = anima ? h("div", { class: "v-paso", role: "status" }, h("span", { hidden: true })) : null;
    let pasos = ruta.paradas.filter((s) => s.km > desde && s.km <= km);
    const pasados = new Set();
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
    /** «Repetir» (el ↻ de arriba): corre otra vez desde `k` (los km de antes de lo último que se sumó); no hace nada si ya va corriendo. */
    mapa.repetir = (k) => {
      if (cuadro || !svg.isConnected) return;
      parar();
      desde = k;
      pasos = ruta.paradas.filter((s) => s.km > desde && s.km <= km);
      pasados.clear();
      ms = 0;
      antes = null;
      ultimo = 0;
      anotado = true;   // lo visto ya es `km`
      if (!letrero) letrero = h("div", { class: "v-paso", role: "status" }, h("span", { hidden: true }));
      letrero.firstChild.hidden = true;
      mapa.append(letrero);
      escena();
      cuadro = requestAnimationFrame(tic);
    };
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
  return { W, arrastre, camino, cuerpoDe, deSentido, desdeDe, esc, leerKm, llaveKm, lugarLibre, mapaSVG, piesDe, ponerCorredor, ponerVB, rutaAlReves, soltarCorredor, suave, toqueNombre, zoomDe };   // lo que usan viaje_pasaporte.js y viaje.js
})();
