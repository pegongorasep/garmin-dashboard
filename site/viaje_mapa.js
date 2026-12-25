// Tu viaje, el mapa (objeto `VIAJE_MAPA`): proyección y trazo de la ruta, el SVG del mapa con sus adornos, el corredor que corre
// por la ruta, el monito propio, los nombres que se tocan y el arrastre del mapa acercado. Se pide con Tu viaje antes de
// viaje_pasaporte.js y viaje.js.
// Python decide qué se ve; aquí solo se dibuja. Sin librerías. Colores solo con variables de tokens.css.
// The things that react to a tap are `MAPA_VIDA` (mapa_vida.js, optional: without it the map is as always).
// The window of the zoomed map uses `MAPA_CAMARA` (mapa_camara.js, loaded before this file).
const VIAJE_MAPA = (() => {
  const { col, r, p, c, linea, dib } = DIBUJOS;   // viaje_dibujos.js, loaded before this one
  const W = 400;
  const H = 390;
  const ENTITIES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };
  const esc = (s) => String(s).replace(/[&<>"]/g, (char) => ENTITIES[char]);

  const DECO = {
    ceiba: () => linea("M0 0V-9", "i8", 2.5) + c(0, -12, 7, "mata2") + c(-5, -9, 5, "mata") + c(5, -9, 5, "mata"),
    agave: () => linea("M0 0L-7 -7M0 0L-3 -10M0 0L3 -10M0 0L7 -7", "mata2", 2.5),
    lancha: () => p("M-14 -5H14L9 2H-9Z", "i6") + p("M-8 -5V-10H3V-5Z", "i4"),
    tulipan: () => linea("M0 0V-9", "i7", 2) + p("M-4.5 -9Q-4.5 -18 0 -18Q4.5 -18 4.5 -9Q0 -6 -4.5 -9Z", "rosa")
      + p("M0 -3Q-6 -8 -10 -6Q-5 -2 0 -3Z", "mata2"),
    vaca: () => `<ellipse cx="0" cy="-9" rx="10" ry="5.5" fill="${col("i6")}"/>`
      + c(-11, -11, 3.6, "i6") + c(3, -10, 2.6, "i8") + c(-4, -7, 1.8, "i8") + linea("M-6 -4V0M6 -4V0", "i8", 2),
    horreo: () => r(-6, -5, 2, 5, "i1") + r(4, -5, 2, 5, "i1") + r(-8, -13, 16, 8, "i3") + p("M-10 -13L0 -20L10 -13Z", "i4"),
    gaviota: () => linea("M-8 0q4 -6 8 0q4 -6 8 0", "i6", 1.8),
    pesquero: () => p("M-12 -1H12L8 5H-8Z", "i4") + r(-4, -9, 6, 8, "i6") + linea("M5 -1V-14", "i8", 1.5),
    velero: () => p("M-12 -1H12L8 5H-8Z", "i8") + linea("M0 -1V-23", "i8", 1.6) + p("M2 -22V-4H13Z", "i6") + p("M-2 -19V-4H-10Z", "i6"),
  };

  // ── geometry ──
  /** Seeded random numbers in [0, 1): the same seed gives the same decorations. */
  const azar = (seed) => () => {
    seed = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    seed ^= seed + Math.imul(seed ^ (seed >>> 7), 61 | seed);
    return ((seed ^ (seed >>> 14)) >>> 0) / 4294967296;
  };

  /** Smooth (Catmull-Rom) curve through `points`, `steps` pieces between each pair; `closed` joins the last with the first. */
  function cat(points, steps, closed) {
    const out = [];
    const total = points.length;
    const at = (i) => (closed ? points[(i + total) % total] : points[Math.max(0, Math.min(total - 1, i))]);
    const last = closed ? total : total - 1;
    for (let i = 0; i < last; i++) {
      const [p0, p1, p2, p3] = [at(i - 1), at(i), at(i + 1), at(i + 2)];
      for (let k = 0; k < steps; k++) {
        const t = k / steps;
        const axis = (j) => 0.5 * (2 * p1[j] + (p2[j] - p0[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
          + (3 * p1[j] - p0[j] - 3 * p2[j] + p3[j]) * t * t * t);
        out.push([axis(0), axis(1)]);
      }
    }
    if (!closed) out.push(points[total - 1]);
    return out;
  }

  const xy = (point) => point[0].toFixed(1) + " " + point[1].toFixed(1);
  const dd = (points) => "M" + points.map(xy).join("L");
  const fixed = (values) => values.map((value) => value.toFixed(1)).join(" ");

  /** Is (x, y) inside the polygon? */
  const dentro = (x, y, polygon) => {
    let inside = false;
    for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
      const [ax, ay] = polygon[i];
      const [bx, by] = polygon[j];
      if ((ay > y) !== (by > y) && x < ((bx - ax) * (y - ay)) / (by - ay) + ax) inside = !inside;
    }
    return inside;
  };

  /** Longitude/latitude -> the map frame, `lower` units below its center. */
  function proy(pts, lat, mx, my, lower = 16) {
    const squeeze = Math.cos((lat * Math.PI) / 180);
    const xs = pts.map((q) => q[0] * squeeze);
    const ys = pts.map((q) => -q[1]);
    const [left, right] = [Math.min(...xs), Math.max(...xs)];
    const [top, bottom] = [Math.min(...ys), Math.max(...ys)];
    const scale = Math.min((W - 2 * mx) / Math.max(right - left, 0.05), (H - 2 * my) / Math.max(bottom - top, 0.05));
    return (lon, latitude) => [
      W / 2 + (lon * squeeze - (left + right) / 2) * scale,
      H / 2 + lower + (-latitude - (top + bottom) / 2) * scale,
    ];
  }

  /** The projection of the map of `rs` (the routes drawn): the same one to draw and to know how long a km is. */
  const proyDe = (d, rs, todo) => {
    const start = d.mapa.inicio;
    const points = [[start.lon, start.lat], ...rs.flatMap((x) => x.paradas.map((q) => [q.lon, q.lat]))];
    const [mx, my, lower] = todo ? [48, 64, 16] : [66, 84, 50];   // a single route goes lower: the runner fits above
    return proy(points, start.lat, mx, my, lower);
  };

  /** How many map units `km` take, measured east from `start` with the projection `project`. */
  function kmUnits(project, start, km) {
    const degrees = km / (111.32 * Math.cos((start.lat * Math.PI) / 180));
    return degrees * (project(start.lon + 1, start.lat)[0] - project(start.lon, start.lat)[0]);
  }

  /** How many times the map zooms in so that `ancho_km` of width are visible (1 = the whole map). */
  function zoomDe(d, x, ancho_km) {
    const units = kmUnits(proyDe(d, [x], false), d.mapa.inicio, ancho_km);
    return units > 0 ? Math.max(1, W / units) : 1;
  }

  // ── the window of the zoomed map ──
  const viewBoxText = (vb) => fixed([vb.x, vb.y, vb.w, vb.h]);

  const DRAG_REACH_KM = 22;   // how far from the route line the middle of the zoomed map can be dragged (dashboard/viaje.py has its twin)

  // what stays over the bottom right corner of the zoomed map, as [width, height] in frame units: the «Ver todo» pill and the «center»
  // button above it (dashboard/viaje.py has its twins)
  const PILL_CORNER = [110, 45];
  const CENTER_CORNER = [72, 145];
  const GLIDE_MS = 300;   // how long the «center» button takes to bring the window back

  /** The boxes the two buttons take in the window `view` ({x, y, w, h}); `u` = 1 / zoom. */
  const buttonBoxes = (view, u) => [PILL_CORNER, CENTER_CORNER].map(([width, height]) => (
    { x0: view.x + view.w - width * u, x1: view.x + view.w, y0: view.y + view.h - height * u, y1: view.y + view.h }));

  /** (x, y) if it is within `reach` of the line; otherwise the point `reach` away from the nearest point of the line, toward (x, y). */
  function nearLine(line, reach, x, y) {
    let nearest = line[0];
    let distance = Math.hypot(x - nearest[0], y - nearest[1]);
    for (let i = 1; i < line.length; i++) {
      const [ax, ay] = line[i - 1];
      const dx = line[i][0] - ax;
      const dy = line[i][1] - ay;
      const length = dx * dx + dy * dy;
      const along = length ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / length)) : 0;
      const spot = [ax + dx * along, ay + dy * along];
      const apart = Math.hypot(x - spot[0], y - spot[1]);
      if (apart < distance) {
        nearest = spot;
        distance = apart;
      }
    }
    if (distance <= reach) return [x, y];
    const share = reach / distance;
    return [nearest[0] + (x - nearest[0]) * share, nearest[1] + (y - nearest[1]) * share];
  }

  /** Puts the window of the zoomed map ({x, y, w, h}) with (cx, cy) as close as possible to the middle of what the chips leave free,
   *  no farther than `vb.reach` from the route (`vb.line`) and without ever leaving the map frame (what «Ver todo» shows). `vb.bt` = the
   *  strip at the top that the chips cover. */
  function ponerVB(svg, vb, cx, cy) {
    const covered = vb.bt || 0;
    if (vb.line) {
      // where the line goes too close to the frame for the window to follow, the reach counts from as close as the window gets
      const inside = ([x, y]) => [
        Math.max(vb.w / 2, Math.min(W - vb.w / 2, x)),
        Math.max((vb.h + covered) / 2, Math.min(H - (vb.h - covered) / 2, y)),
      ];
      [cx, cy] = nearLine(vb.line.map(inside), vb.reach, cx, cy);
    }
    const frame = { x: 0, y: 0, w: W, h: H };
    // world and screen share units here (zoom 1): the camera only keeps the window inside the frame
    const camera = MAPA_CAMARA.create({ width: vb.w, height: vb.h, limits: { box: frame, minZoom: 1, maxZoom: 1 } });
    camera.centerOn({ x: cx, y: cy - covered / 2 });
    const view = camera.viewBox();
    vb.x = view.x;
    vb.y = view.y;
    svg.setAttribute("viewBox", viewBoxText(vb));
  }

  // ── the route line ──
  /** The line of the route (curved) and how to place a km on it: {S: the points of the curve, N: the places, en(km)}. */
  function camino(R, ini, pr) {
    const places = [ini, ...R.paradas].map((q) => pr(q.lon, q.lat));
    const controls = [places[0]];
    for (let i = 0; i < places.length - 1; i++) {
      const [from, to] = [places[i], places[i + 1]];
      const dx = to[0] - from[0];
      const dy = to[1] - from[1];
      [[0.3, 0.1], [0.68, -0.09]].forEach(([along, offset]) => {
        offset *= i % 2 ? -1 : 1;
        controls.push([from[0] + dx * along - dy * offset, from[1] + dy * along + dx * offset]);
      });
      controls.push(to);
    }
    const steps = 10;
    const curve = cat(controls, steps);
    const kms = [0, ...R.paradas.map((q) => q.km)];
    const perLeg = 3 * steps;
    /** Where km `k` falls: {q: the point, j: index of the curve point just before, hecho: the curve up to q}. */
    const en = (k) => {
      k = Math.min(Math.max(k, 0), R.km);
      let leg = 0;
      while (leg < kms.length - 2 && k > kms[leg + 1]) leg++;
      const position = (leg + (k - kms[leg]) / (kms[leg + 1] - kms[leg])) * perLeg;
      const j = Math.min(Math.floor(position), curve.length - 2);
      const t = position - j;
      const q = [curve[j][0] + (curve[j + 1][0] - curve[j][0]) * t, curve[j][1] + (curve[j + 1][1] - curve[j][1]) * t];
      return { q, j, hecho: [...curve.slice(0, j + 1), q] };
    };
    return { S: curve, N: places, en };
  }

  /** The same line walked backwards (the way back): its km 0 is the destination. Whoever uses it does not notice the difference. */
  function alReves(C, R) {
    const curve = [...C.S].reverse();
    const en = (k) => {
      const forward = C.en(R - Math.min(Math.max(k, 0), R));
      const j = curve.length - 2 - forward.j;
      return { q: forward.q, j, hecho: [...curve.slice(0, j + 1), forward.q] };
    };
    return { S: curve, N: C.N, en };
  }
  const kmReves = (R, k) => Math.round((R - k) * 1000) / 1000;
  /** The route as it is walked on the way back: places in reverse order, with km from the destination, and the start city at the end. */
  const rutaAlReves = (x, ini) => {
    const places = x.paradas.slice(0, -1).reverse().map((s) => ({ ...s, km: kmReves(x.km, s.km) }));
    return { ...x, paradas: [...places, { ...ini, km: x.km }] };
  };

  /** The pieces of a group's walk, one after the other (each as long as its km) and a light dot at every joint. Python sends the order. */
  function trozos(C, tramos, km, u = 1) {
    let start = 0;
    let pieces = "";
    let joints = "";
    tramos.filter((t) => t.km > 0).forEach((tramo, i, all) => {
      const end = i === all.length - 1 ? km : Math.min(start + tramo.km, km);
      if (end <= start) return;
      const from = C.en(start);
      const to = C.en(end);
      const points = [from.q, ...C.S.slice(from.j + 1, to.j + 1), to.q];
      pieces += `<path d="${dd(points)}" fill="none" stroke="${col(tramo.color)}" stroke-width="${6 * u}"`
        + ` stroke-linecap="butt" stroke-linejoin="round"/>`;
      if (i < all.length - 1 && end < km) {
        joints += `<circle cx="${to.q[0].toFixed(1)}" cy="${to.q[1].toFixed(1)}" r="${4 * u}" fill="var(--surface)"/>`;
      }
      start = end;
    });
    return pieces + joints;
  }

  /** The line walked up to `km`: whole or, in a group, in colored pieces. */
  function hechoSVG(C, km, tramos, u = 1) {
    const path = dd(C.en(km).hecho);
    const stroke = (color, width) => `<path d="${path}" fill="none" stroke="${color}" stroke-width="${width}"`
      + ` stroke-linecap="round" stroke-linejoin="round"/>`;
    return stroke(col("camino"), 11 * u) + (tramos ? trozos(C, tramos, km, u) : stroke("var(--accent)", 6 * u));
  }

  // ── where the runners stand ──
  /** Where the runners stand for point `q` of the line without leaving by the sides. `size` = what they take ({x0, x1, y0, y1}). */
  const ancla = (q, size) => [Math.min(Math.max(q[0], 4 - size.x0), W - 4 - size.x1), q[1]];
  const ocupa = ([x, y], size) => ({ x0: x + size.x0, x1: x + size.x1, y0: y + size.y0, y1: y + size.y1 });
  /** How much the runners are raised above the exact km (map units; 14 at scale 0.8). */
  const piesDe = (k) => 14 * k / 0.8;
  /** What the runners take once raised: {x0, x1, y0, y1}. */
  const cuerpoDe = (n, resto, k) => {
    const box = CORREDOR.caja(n, resto, k);
    const raise = piesDe(k);
    return { ...box, y0: box.y0 - raise, y1: box.y1 - raise };
  };
  const chocan = (a, b) => a.x0 < b.x1 && a.x1 > b.x0 && a.y0 < b.y1 && a.y1 > b.y0;
  const HUECOS = [8, 22];   // distances from the point at which the sides are tried (map units)

  /** The spots to try around point `P`, best first: {id, x, y, n}. */
  function spotsAround(P, size, raise, u) {
    const keepInside = (x) => Math.min(Math.max(x, 4 - size.x0), W - 4 - size.x1);
    const spots = [{ id: "arriba", x: keepInside(P[0]), y: P[1] - raise, n: 0 }];
    HUECOS.forEach((gap, ring) => {
      const g = gap * u;
      const right = P[0] + g - size.x0;
      const left = P[0] - g - size.x1;
      const middle = P[1] - (size.y0 + size.y1) / 2;
      const above = P[1] - g - size.y1;
      const below = P[1] + g - size.y0;
      const sides = [["der", right, middle], ["izq", left, middle], ["abajo", P[0], below], ["arriba-der", right, above],
        ["arriba-izq", left, above], ["abajo-der", right, below], ["abajo-izq", left, below]];
      sides.forEach(([id, x, y], i) => spots.push({ id, x, y, n: 1 + ring * 10 + i }));
      if (ring) spots.push({ id: "arriba", x: keepInside(P[0]), y: P[1] - raise - g, n: 20 });
    });
    return spots;
  }

  /** Where the still runners stand without covering anything. `P` = the point of the line, `c` = what they take from their feet
   *  ({x0, x1, y0, y1}, `CORREDOR.caja`), `pies` = how much they are raised above the point, `obst` = boxes of drawings, dots and place
   *  names, `muestras` = points of the line (those closer than 16 to their own point do not count), `vis` = the window of the zoomed map
   *  (a spot inside it is preferred). First free spot: above (as always), then right, left, below and diagonals at 8 and at 22, and above
   *  at 22. -> {x, y, id, n} (the feet) or null if there is none. */
  function lugarLibre(P, c, pies, obst, muestras, u = 1, vis = null) {
    const spots = spotsAround(P, c, pies, u);
    const fits = (spot, inWindow) => {
      const box = ocupa([spot.x, spot.y], c);
      if (inWindow) {
        const top = vis.y + (vis.bt || 0);
        if (box.x0 < vis.x + 4 || box.x1 > vis.x + vis.w - 4 || box.y0 < top + 4 || box.y1 > vis.y + vis.h - 4) return false;
      }
      if (box.x0 < 4 || box.x1 > W - 4 || box.y0 < 4 || box.y1 > H - 4 || obst.some((other) => chocan(box, other))) return false;
      return !muestras.some(([x, y]) => Math.hypot(x - P[0], y - P[1]) > 16 * u && x > box.x0 && x < box.x1 && y > box.y0 && y < box.y1);
    };
    const inside = vis && spots.find((spot) => fits(spot, true));   // first one inside the window
    return inside || spots.find((spot) => fits(spot, false)) || null;
  }

  /** The corner for `n` buttons of 44 px: bottom left or right, or below the labels at the top. The one that does not cover the runners
   *  and covers fewer places and less line. `vb` = the window of the zoomed map; `sin` = a corner not to use (another button has it).
   *  -> {id: "ai" | "ad" | "si" | "sd", x0, y0, x1, y1} */
  function esquina({ n, k, vb, sin }, cuerpo, cam) {
    const view = vb || { x: 0, y: 0, w: W, h: H };
    const width = (n * 44 + (n - 1) * 4) * k;
    const height = 44 * k;
    const margin = 8 * k;
    const top = 60 * k;
    const corners = [["ai", margin, view.h - margin - height], ["ad", view.w - margin - width, view.h - margin - height],
      ["si", margin, top], ["sd", view.w - margin - width, top]];
    const boxes = corners.filter(([id]) => id !== sin).map(([id, x0, y0]) => (
      { id, x0: view.x + x0, y0: view.y + y0, x1: view.x + x0 + width, y1: view.y + y0 + height }));
    const weight = (box) => {
      const onRunners = cuerpo && chocan(box, cuerpo) ? 1000 : 0;
      const places = cam.N.filter(([x, y]) => chocan(box, { x0: x - 16, x1: x + 16, y0: y - 40, y1: y + 8 }));
      const line = cam.S.filter(([x, y]) => x > box.x0 && x < box.x1 && y > box.y0 && y < box.y1);
      return onRunners + 10 * places.length + line.length;
    };
    return boxes.reduce((best, box) => (weight(box) < weight(best) ? box : best));
  }

  // ── the map in SVG ──
  /** The points around the places where nothing gets decorated: the line of every route, and every place with its drawing and name. */
  function busyPoints(cams) {
    const around = (n) => [n, [n[0], n[1] - 24], [n[0] - 24, n[1] + 12], [n[0] + 24, n[1] + 12]];
    return [...cams.flatMap((q) => q.S), ...cams.flatMap((q) => q.N.flatMap(around))];
  }

  /** A sea creature or a wave at (x, y). */
  function seaSVG(x, y, u, creature) {
    const place = `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${u.toFixed(3)})">`;
    if (creature) return `${place}<g class="v-flota">${creature()}</g></g>`;
    return `${place}<path class="v-ola" d="M-11 0q5.5 -6 11 0t11 0" fill="none" stroke="${col("mar2")}"`
      + ` stroke-width="2.5" stroke-linecap="round"/></g>`;
  }

  /** A land decoration at (x, y): its box and its SVG. */
  function landDeco(x, y, scale, draw) {
    const edges = [x - 18 * scale, y - 26 * scale, x + 18 * scale, y + 8 * scale];
    return {
      box: { x0: edges[0], y0: edges[1], x1: edges[2], y1: edges[3] },
      svg: `<g class="v-deco" data-ocupa="${fixed(edges)}">`
        + `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${scale.toFixed(3)})">${draw()}</g></g>`,
    };
  }

  /** The random decorations of land and sea (the ones that end up under a name, a drawing or the runners are removed later).
   *  `isLand(x, y)`; `busy` = points to keep clear; `z`, `u` = zoom of the map and its inverse. */
  function scatterDecorations({ mp, ruta, todo, z, u, pr, busy, isLand }) {
    const seed = ruta ? ruta.id : "x";
    const random = azar(seed.charCodeAt(0) * 977 + (seed.charCodeAt(1) || 0) * 31 + (todo ? 5 : 0) + 7);
    const decos = [];
    const mares = [];
    // same density on screen in every view: zoomed there are z² times more random points (and decorations z times smaller)
    const cap = todo ? 1e9 : Math.round(26 * z * z);
    const tries = todo ? 260 : Math.min(Math.round(260 * z * z), 4000);
    const creatures = todo ? 2 : Math.round(2 * z * z);
    let used = 0;
    const taken = [pr(mp.isla[0], mp.isla[1])];
    const near = (points, x, y, distance) => points.some((o) => Math.hypot(o[0] - x, o[1] - y) < distance);
    for (let i = 0; i < tries; i++) {
      const x = 14 + random() * (W - 28);
      const y = 62 + random() * (H - 76);
      const size = random();
      if (near(busy, x, y, 26 * u) || near(taken, x, y, 30 * u)) continue;
      if (isLand(x, y)) {
        if ([[18, 0], [-18, 0], [0, 12]].some(([dx, dy]) => !isLand(x + dx * u, y + dy * u))) continue;
        if (decos.length >= cap) continue;
        taken.push([x, y]);
        const draw = DECO[mp.deco[size < 0.6 ? 0 : 1]];
        if (draw) decos.push(landDeco(x, y, (0.8 + size * 0.4) * u, draw));
      } else {
        const coast = [[24, 0], [-24, 0], [0, 18], [0, -26]].some(([dx, dy]) => isLand(x + dx * u, y + dy * u));
        if (x <= 26 * u || x >= W - 26 * u || coast) continue;
        taken.push([x, y]);
        const creature = used < creatures ? DECO[mp.mar[used++ % mp.mar.length]] : null;
        mares.push({ box: { x0: x - 16 * u, x1: x + 16 * u, y0: y - 24 * u, y1: y + 8 * u }, svg: seaSVG(x, y, u, creature) });
      }
    }
    return { mares, decos };
  }

  /** The sea, the coast, the island and the inner water. */
  function landSVG(mp, pr, coast, water, u) {
    const [ix, iy] = pr(mp.isla[0], mp.isla[1]);
    const [jx, jy] = pr(mp.isla[0] + mp.isla[2], mp.isla[1] + mp.isla[3]);
    const shore = `<path d="${dd(coast)}Z" fill="${col("tierra")}"`;
    const inner = water ? `<path d="${dd(water)}Z" fill="${col("mar")}" stroke="${col("orilla")}" stroke-width="${3 * u}"/>` : "";
    return `<rect y="${-H}" width="${W}" height="${3 * H}" fill="${col("mar")}"/>`
      + `${shore} stroke="${col("mar2")}" stroke-opacity=".45" stroke-width="${22 * u}" stroke-linejoin="round"/>`
      + `${shore} stroke="${col("orilla")}" stroke-width="${9 * u}" stroke-linejoin="round"/>${shore}/>`
      + `<ellipse cx="${ix.toFixed(1)}" cy="${iy.toFixed(1)}" rx="${Math.abs(jx - ix).toFixed(1)}" ry="${Math.abs(jy - iy).toFixed(1)}"`
      + ` fill="${col("tierra")}" stroke="${col("orilla")}" stroke-width="${4 * u}"/>`
      + inner;
  }

  /** The dotted line of every route drawn; in the whole-country view the finished ones and the current one stand out. */
  function routesSVG({ d, rs, cams, todo, u }) {
    return cams.map((cam, i) => {
      const current = d.estado === "en_camino" && d.ruta && rs[i].id === d.ruta.id;
      const done = todo && (rs[i].hecha || current);
      const dashes = done ? "" : ` stroke-dasharray="${u} ${11 * u}"`;
      return `<path d="${dd(cam.S)}" fill="none" stroke="${col(done ? "camino" : "falta")}" stroke-width="${(done ? 6 : 5) * u}"`
        + ` stroke-linecap="round"${dashes}/>`;
    }).join("");
  }

  /** The places of the map: each one with its dot, its drawing and its name. The name looks for a spot that does not clash with another
   *  one. `add(...)` returns the SVG of a place; `blocks` collects what names and drawings take, so no decoration goes under them. */
  function createPlaces({ todo, z, u, geo, names, freeTop, cuerpo, repeatBox, point, life }) {
    // zoomed, the buttons stay over this corner of the frame: nothing can be dragged out from under them
    const corners = z > 1 ? buttonBoxes({ x: 0, y: 0, w: W, h: H }, u) : [];
    const boxes = [];   // what names and place dots take: [center x, y, width, weight]
    const blocks = [];
    const seen = new Set();
    const units = (n) => n * u;
    const clashes = (x, y, w) => boxes.some((b) => Math.abs(b[0] - x) < (b[2] + w) / 2 + 2 * u && Math.abs(b[1] - y) < 13 * u);

    const reserve = ([x, y]) => boxes.push([x, y - 9 * u, 26 * u], [x, y - 20 * u, 26 * u]);

    /** Spots where the name of the place at (x, y) may go, best first; `width` = the width of the name. */
    function nameSpots(x, y, width) {
      const right = x + width / 2;
      const left = x - width / 2;
      const spots = [
        [x, y + units(20)], [right + units(14), y + units(4)], [left - units(14), y + units(4)], [x, y + units(32)],
        [right + units(20), y + units(16)], [left - units(20), y + units(16)], [x, y - units(44)], [x, y + units(46)],
        [right + units(30), y - units(18)], [left - units(30), y - units(18)], [x, y - units(76)],
        [right + units(12), y - units(10)], [left - units(12), y - units(10)], [right + units(50), y + units(4)],
        [left - units(50), y + units(4)], [x, y + units(60)], [x, y - units(58)],
        [x + units(30), y - units(44)], [x - units(30), y - units(44)],
      ];
      return spots.map(([m, o]) => [Math.min(Math.max(m, width / 2 + 5), W - width / 2 - 5), o]);
    }

    /** The first spot without clashes; if none, the one clear of the runners that overlaps least (covering another name weighs more). */
    function bestSpot(spots, width) {
      const covered = [cuerpo, repeatBox, point, ...corners, ...life];
      const free = ([m, o]) => {
        const box = { x0: m - width / 2, x1: m + width / 2, y0: o - units(10), y1: o + units(3) };
        return o > Math.max(10, freeTop + units(12)) && o < H - 6 && !covered.some((b) => b && chocan(b, box));
      };
      const overlap = ([m, o]) => boxes.reduce((total, b) => {
        if (Math.abs(b[1] - o + units(4)) >= units(13)) return total;
        return total + Math.max(0, (b[2] + width) / 2 + units(2) - Math.abs(b[0] - m)) * (b[3] || 1);
      }, 0);
      return spots.find((q) => free(q) && !clashes(q[0], q[1] - units(4), width))
        || spots.filter(free).sort((a, b) => overlap(a) - overlap(b))[0]
        || spots[0];
    }

    /** The size of the drawing of a place (a goal is drawn bigger). */
    const drawingScale = (big) => (todo ? 0.62 : big ? 1.15 : geo.lejos ? 0.55 : 0.82) * u;

    function add(nombre, [x, y], dibujo, k, on, big, idx, reaccion) {
      if (seen.has(nombre)) return "";
      seen.add(nombre);
      let visible = !names || names.has(idx);   // no name in sight: dot and drawing; the name shows on tap (`v-tap`)
      // a km reader sees the bare number (short names fit the map); another unit is always named
      const metric = typeof U === "undefined" || U.label() === "km";   // unidades: ok
      const dist = metric ? String(k) : `${U.dist(k, 1)} ${U.label()}`;
      const text = nombre + (todo || !k ? "" : ` · ${dist}`);
      const width = text.length * 6.4 * u;
      const scale = drawingScale(big);
      // the name shown on tap goes above the drawing
      const spot = visible ? bestSpot(nameSpots(x, y, width), width) : null;
      // no spot without a clash left (a long route on a narrow phone): the name goes to the tap, except the start and the goal
      if (spot && !big && idx !== 0 && clashes(spot[0], spot[1] - units(4), width)) visible = false;
      const [lx, ly] = visible
        ? spot
        : [Math.min(Math.max(x, width / 2 + 5), W - width / 2 - 5), y - units(11) - 51 * scale];
      if (visible) {
        boxes.push([lx, ly - units(4), width, 10]);
        blocks.push({ x0: lx - width / 2, x1: lx + width / 2, y0: ly - units(11), y1: ly + units(4) });
      }
      // what the drawing takes
      const tapa = fixed([x - 27 * scale, y - units(7) - 51 * scale, x + 27 * scale, y - units(7) + 2 * scale]);
      const [x0, y0, x1, y1] = tapa.split(" ").map(Number);
      blocks.push({ x0, y0, x1, y1 }, { x0: x - units(8), x1: x + units(8), y0: y - units(8), y1: y + units(8) });
      const font = z > 1 ? ` style="font-size:${units(11).toFixed(2)}px;stroke-width:${units(4).toFixed(2)}px"` : "";
      const info = !todo && geo.datos ? geo.datos[idx] : null;   // Python brings its fact and its note already written
      const tappable = !!info && !!(info.dato || info.nota);
      const button = tappable
        ? ` tabindex="0" role="button" aria-label="${esc(T("sitio.viaje.lugar_ver", { lugar: nombre }))}"`
        : "";
      const reaction = tappable && typeof MAPA_VIDA !== "undefined"
        ? MAPA_VIDA.placeReaction({ dibujo, reaccion, x, y, scale, u, drawingBox: [x0, y0, x1, y1], screenWidth: geo.ancho })
        : null;
      const at = `cx="${x.toFixed(1)}" cy="${y.toFixed(1)}"`;
      const nameBox = visible ? ` data-caja="${fixed([lx - width / 2, ly - units(11), lx + width / 2, ly + units(4)])}"` : "";
      const classes = (tappable ? " vr-tocable" : "") + (reaction ? reaction.className : "");
      return `<g class="v-lugar${classes}" data-km="${k}" data-nombre="${esc(nombre)}" data-i="${idx}"${button}>`
        + (reaction ? reaction.under : "")
        + `<circle ${at} r="${units(14)}" fill="transparent"/>`
        + `<circle class="v-punto" ${at} r="${units(6)}" fill="${on ? "var(--accent)" : "var(--surface)"}"`
        + ` stroke="var(--surface)" stroke-width="${units(2.5)}"/>`
        + `<g class="v-dibujo" data-ocupa="${tapa}">`
        + `<g transform="translate(${x.toFixed(1)} ${(y - units(7)).toFixed(1)}) scale(${scale.toFixed(3)})">`
        + `<g opacity="${on ? 1 : 0.82}">${dib(dibujo)}${reaction ? reaction.over : ""}</g></g></g>`
        + `<text class="v-lbl${on ? "" : " v-no"}${visible ? "" : " v-tap"}" x="${lx.toFixed(1)}" y="${ly.toFixed(1)}"`
        + `${font}${nameBox}>${esc(text)}</text></g>`;
    }

    return { add, reserve, blocks };
  }

  /** All the places of the routes drawn. `reg` = the way back: km are counted from the destination. */
  function placesSVG({ places, ini, rs, cams, km, todo, reg }) {
    cams.forEach((cam, i) => cam.N.forEach((n, j) => {
      if (!todo || !j || j === cams[i].N.length - 1) places.reserve(n);
    }));
    const startKm = reg ? rs[0].km : 0;
    const atStart = !reg || km >= rs[0].km;
    // the goal is drawn bigger
    let svg = places.add(ini.nombre, cams[0].N[0], ini.dibujo, startKm, atStart, reg, 0, ini.reaccion);
    rs.forEach((x, i) => x.paradas.forEach((q, j) => {
      const last = j === x.paradas.length - 1;
      const k = reg ? kmReves(x.km, q.km) : q.km;
      if (todo && !last) return;
      const on = todo ? !!x.hecha : km >= k;
      svg += places.add(q.nombre, cams[i].N[j + 1], q.dibujo, k, on, last && !todo && !reg, j + 1, q.reaccion);
    }));
    return svg;
  }

  /** The map in SVG. `rs` = routes drawn, `ruta` = the person's, `km` = what they have, `todo` = every route of the country.
   *  `tramos` (group, optional) = [{km, color: "g1"…"g12"|"g0"}]: what is walked is painted in consecutive pieces, each as long as its km.
   *  `geo` (only with one route): {cuerpo} = what the raised runners take (`cuerpoDe`), so that names do not go under them; here `C`, the
   *  line, is set on it. Runners are drawn apart (`ponerCorredor`). With `geo.rep` ({n, k}: how many repeat buttons and map units per px)
   *  their corner is picked here (`geo.esquina`) and names do not go under them either. With `geo.reg` (the way back of the only route)
   *  `km` is counted from the destination: what is walked starts there and so do the km of each place. */
  function mapaSVG({ d, rs, ruta, km, todo, alt, tramos, geo = {} }) {
    // projection
    const mp = d.mapa;
    const ini = mp.inicio;
    const pr = proyDe(d, rs, todo);
    // zoomed: what is drawn by hand shrinks z times in the map so that it looks as big on screen
    const z = !todo && geo.z > 1 ? geo.z : 1;
    const u = 1 / z;
    const coast = cat(mp.costa.map((q) => pr(...q)), 6, true);
    const water = mp.agua && cat(mp.agua.map((q) => pr(...q)), 6, true);
    const cams = rs.map((x) => camino(x, ini, pr));
    const reg = !!geo.reg && !todo;
    const C = todo ? null : reg ? alReves(cams[0], rs[0].km) : cams[0];
    const names = !todo && geo.nombres ? new Set(geo.nombres) : null;   // the places with a name in sight (Python); null = all
    const isLand = (x, y) => dentro(x, y, coast) && !(water && dentro(x, y, water));
    geo.C = C;
    geo.muestras = cams.flatMap((q) => q.S);   // the line of every route drawn
    geo.cam = cams[0];

    // runners, the exact km and the window
    const cuerpo = C && geo.cuerpo ? ocupa(ancla(C.en(km).q, geo.cuerpo), geo.cuerpo) : null;
    let point = null;   // the exact km: no name on top of it
    if (C) {
      const [x, y] = C.en(km).q;
      point = { x0: x - 9 * u, x1: x + 9 * u, y0: y - 9 * u, y1: y + 9 * u };
    }
    const covered = geo.franja ? geo.franja * (W / z) : 0;   // `franja`: what the chips cover, as a fraction of the width
    const vb = z > 1 ? { x: 0, y: 0, w: W / z, h: H / z, bt: covered } : null;
    let viewBox = `0 0 ${W} ${H}`;
    if (vb && C) {   // the window opens centered on the runner
      const q0 = C.en(km).q;
      vb.line = cams[0].S;
      vb.reach = kmUnits(pr, ini, DRAG_REACH_KM);
      ponerVB({ setAttribute() {} }, vb, q0[0], q0[1]);
      geo.vb = vb;
      geo.at = q0;   // where the runner is: the «center» button goes back there
      viewBox = viewBoxText(vb);
    }
    const freeTop = vb ? vb.bt : 0;   // zoomed: no names in the strip that stays under the chips even dragged to the top
    if (geo.rep) {
      geo.rep.vb = vb;
      geo.rep.sin = geo.sin;
    }
    const repeatBox = C && geo.rep ? esquina(geo.rep, cuerpo, cams[0]) : null;
    if (repeatBox) geo.esquina = repeatBox.id;

    // the things off the route: Python says which ones this view shows; none goes under a repeat button or the exact km
    const view = todo ? null : rs[0].vista;
    const life = view && typeof MAPA_VIDA !== "undefined"
      ? MAPA_VIDA.things({ vida: mp.vida, shown: z > 1 ? view.vida_cerca : view.vida, pr, u, keepClear: [repeatBox, point],
        screenWidth: geo.ancho })
      : [];
    const lifeBoxes = life.map(({ box: [x0, y0, x1, y1] }) => ({ x0, y0, x1, y1 }));
    const around = lifeBoxes.flatMap(({ x0, y0, x1, y1 }) => [[x0, y0], [x1, y0], [x0, y1], [x1, y1], [(x0 + x1) / 2, (y0 + y1) / 2]]);
    const scatter = scatterDecorations({ mp, ruta, todo, z, u, pr, busy: [...busyPoints(cams), ...around], isLand });

    // land, routes and places
    const head = `<svg viewBox="${viewBox}" role="img" aria-label="${esc(alt)}">` + landSVG(mp, pr, coast, water, u);
    let over = routesSVG({ d, rs, cams, todo, u });
    if (C) over += `<g class="v-hecho">${hechoSVG(C, km, tramos, u)}</g>`;
    const places = createPlaces({ todo, z, u, geo, names, freeTop, cuerpo, repeatBox, point, life: lifeBoxes });
    if (life.length) over += MAPA_VIDA.thingsSVG(life);
    over += placesSVG({ places, ini, rs, cams, km, todo, reg });

    // decorations: only the ones that end up under nothing
    const taken = [...places.blocks, ...lifeBoxes, cuerpo, point, repeatBox];
    const clear = (list) => list.filter((q) => !taken.some((b) => b && chocan(q.box, b))).map((q) => q.svg).join("");
    return head + clear(scatter.mares) + clear(scatter.decos) + over + "</svg>";
  }

  // ── the runner on the map: it goes where the route goes and, with new km, runs from what was last seen on this phone ──
  const ESPERA = 600;    // ms before starting
  const CARRERA = 2800;  // ms running
  const LETRERO = 1400;  // ms the name of the last place stays
  const DESLIZA = 450;   // ms the runners take to slide to the free spot when they finish running
  const EN_META = 700;   // ms celebrating at the goal before the arrival scene opens

  /** Where it runs from: what was saved if it is behind today's km; otherwise (nothing saved, broken or ahead) it is already there. */
  const desdeDe = (saved, km) => (typeof saved === "number" && saved >= 0 && km - saved >= 0.05 ? saved : km);
  /** number | null (missing or broken) | undefined (the phone does not let us read) */
  const leerKm = (key) => {
    let text;
    try {
      text = localStorage.getItem(key);
    } catch (e) {
      return undefined;
    }
    const value = text === null || text === "" ? NaN : Number(text);
    return Number.isFinite(value) ? value : null;
  };
  const guardarKm = (key, km) => {
    try {
      localStorage.setItem(key, String(km));
    } catch (e) { /* no storage: it shows where it is */ }
  };
  /** What the way back adds to a key of the phone: the ones of the way out stay as always (what was seen is not repeated). */
  const deSentido = (sentido) => (sentido === "regreso" ? "-regreso" : "");
  /** The key of the last thing seen: by account, by trip (`quien` = "p" personal, "g<id>" a group), by route and direction. */
  const llaveKm = (quien, ruta, sentido) => {
    const account = ((((typeof ui === "function" ? ui() : {}).primer_inicio || {}).barras) || {}).llave;
    return account === undefined || account === null ? null : `viaje-km-${account}-${quien}-${ruta}${deSentido(sentido)}`;
  };
  const sinMovimiento = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const suave = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

  const boxOf = (numbers) => ({ x0: numbers[0], y0: numbers[1], x1: numbers[2], y1: numbers[3] });
  const numbersOf = (node, attribute) => (node.getAttribute(attribute) || "").split(" ").map(Number);

  /** A new SVG node at the end of `parent`. */
  const addNode = (parent, tag, attributes) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const name in attributes) node.setAttribute(name, attributes[name]);
    parent.appendChild(node);
    return node;
  };

  /** The places already painted on the map, with their parts. */
  const paintedPlaces = (svg) => [...svg.querySelectorAll(".v-lugar")].map((g) => ({
    nombre: g.getAttribute("data-nombre"), km: Number(g.getAttribute("data-km")),
    punto: g.querySelector(".v-punto"), texto: g.querySelector("text"), dibujo: g.querySelector(".v-dibujo"),
  }));

  /** What the drawing, the dot and the name of each place take: the runners avoid it when they stop. */
  function placeObstacles(places, u) {
    const numberAt = (node, attribute) => (node && node.getAttribute ? Number(node.getAttribute(attribute)) : NaN);
    return places.flatMap((place) => {
      const name = place.texto && place.texto.getAttribute ? numbersOf(place.texto, "data-caja") : [];
      const cx = numberAt(place.punto, "cx");
      const cy = numberAt(place.punto, "cy");
      const drawing = numbersOf(place.dibujo, "data-ocupa");
      const boxes = [
        drawing.length === 4 ? boxOf(drawing) : null,
        Number.isFinite(cx) && Number.isFinite(cy) ? { x0: cx - 7 * u, x1: cx + 7 * u, y0: cy - 7 * u, y1: cy + 7 * u } : null,
        name.length === 4 && name.every(Number.isFinite) ? boxOf(name) : null,
      ];
      return boxes.filter(Boolean);
    });
  }

  /** The repeat buttons are chosen again with the final box of the runners. */
  function moveRepeatButtons(mapa, rep, cam, runners) {
    const corner = esquina(rep, runners, cam);
    const button = [...mapa.querySelectorAll(".v-rep")].find((n) => /\ben-/.test(n.getAttribute("class") || ""));
    if (button) button.setAttribute("class", "v-rep en-" + corner.id);
    return corner;
  }

  /** The tail that joins the runners with their km: a little beak below their feet or, standing aside, a stick. */
  function paintTail(tail, { P, sx, sy, anchorX, raise, o, size, u, aside }) {
    if (!aside) {
      const feet = P[1] - raise + 2 * u;
      const x = Math.min(Math.max(P[0], anchorX + o.cuerpo.x0 + 5 * u), anchorX + o.cuerpo.x1 - 5 * u);
      tail.setAttribute("d", `M${x - 5 * u} ${feet}L${x + 5 * u} ${feet}L${P[0]} ${P[1] - 5 * u}Z`);
      tail.setAttribute("stroke", "none");
      return;
    }
    const fx = Math.max(sx + size.x0 + 10 * u, Math.min(P[0], sx + size.x1 - 10 * u));
    const fy = Math.max(sy + size.y0 + 30 * o.k, Math.min(P[1], sy));
    tail.setAttribute("d", `M${P[0]} ${P[1]}L${fx} ${fy}`);
    tail.setAttribute("stroke", "var(--ink)");
    tail.setAttribute("stroke-width", 2 * u);
    tail.setAttribute("stroke-linecap", "round");
  }

  /** Decorations and places under the runners hide; places already passed light up. */
  function paintUnder(runners, k, decorations, places) {
    decorations.forEach(([node, box]) => node.classList.toggle("v-tapado", chocan(runners, box)));
    places.forEach((place) => {
      const on = k >= place.km;
      place.dibujo.classList.toggle("v-tapado", chocan(runners, boxOf(numbersOf(place.dibujo, "data-ocupa"))));
      place.dibujo.firstChild.firstChild.setAttribute("opacity", on ? 1 : 0.82);
      place.punto.setAttribute("fill", on ? "var(--accent)" : "var(--surface)");
      place.texto.classList.toggle("v-no", !on);
    });
  }

  /** Puts the runners on the painted map. `o`: { C (line), cuerpo, lista, resto, k, ruta, km, tramos, llave (null = still and nothing is
   *  saved), paso (key of the sign), alMeta() (once, with the map in sight: it arrived, running or because it was already there) }. It
   *  leaves in `mapa.parar()` how to cancel. The animation only advances with the map in sight and cancels itself if the map leaves the
   *  page. The drawings of the places that end up below are hidden. */
  function ponerCorredor(mapa, o) {
    const svg = mapa.querySelector("svg");
    if (!svg) return;
    const { C, ruta, km } = o;
    const total = ruta.km;
    const u = o.u || 1;
    const raise = piesDe(o.k);
    // above the line, below the runners
    const tail = addNode(svg, "path", { class: "v-piquito", fill: "var(--ink)", opacity: 0.85 });
    const mark = addNode(svg, "circle", {
      class: "v-marca", r: 6 * u, fill: "var(--accent)", stroke: "var(--surface)", "stroke-width": 2.5 * u,
    });
    const places = paintedPlaces(svg);
    // names in sight go above the stick of the point, below the runners
    places.forEach((place) => {
      const text = place.texto;
      if (text && text.classList && !text.classList.contains("v-tap")) svg.appendChild(text);
    });
    const squad = CORREDOR.peloton(svg, o.lista, o.resto);
    const walked = svg.querySelector(".v-hecho");
    const things = [...svg.querySelectorAll(".mv-thing")];   // they also hide while the runners are over them
    const decorations = [...svg.querySelectorAll(".v-deco"), ...things].map((node) => [node, boxOf(numbersOf(node, "data-ocupa"))]);
    // what the runners take from their feet, and the spot where they end up still (null = above, hiding what they cover)
    const size = { ...o.cuerpo, y0: o.cuerpo.y0 + raise, y1: o.cuerpo.y1 + raise };
    const obstacles = placeObstacles(places, u);
    if (o.vb && o.vb.bt) obstacles.push({ x0: o.vb.x, x1: o.vb.x + o.vb.w, y0: o.vb.y - 1000, y1: o.vb.y + o.vb.bt });   // below the chips
    if (o.vb) obstacles.push(...buttonBoxes(o.vb, u));   // the window as it opens: they do not rest under the buttons
    const spot = lugarLibre(C.en(km).q, size, raise, obstacles, o.muestras || [], u, o.vb || null);
    if (spot && o.rep && o.cam && mapa.querySelectorAll) {
      const corner = moveRepeatButtons(mapa, o.rep, o.cam, ocupa([spot.x, spot.y], size));
      things.filter((node) => chocan(corner, boxOf(numbersOf(node, "data-ocupa")))).forEach((node) => node.classList.add("v-fuera"));
    }

    /** Paints the runners at km `k`; `ms` = time of the run, `running`, `slide` (0..1) = how far into the final spot. */
    function paint(k, ms, running, slide = 1) {
      const P = C.en(k).q;
      const anchor = ancla(P, o.cuerpo);
      const side = C.en(Math.min(k + 2, total)).q[0] >= C.en(Math.max(k - 2, 0)).q[0] ? 1 : -1;
      if (o.sigue) o.sigue(P);   // the zoomed map goes with the runner (until the person moves it)
      mark.setAttribute("cx", P[0]);
      mark.setAttribute("cy", P[1]);
      // still at the goal: from above (where it ran) to the free spot; running or with no free spot, above as always
      const settled = !running && spot && k === km ? slide : 0;
      const top = P[1] - raise;
      const sx = anchor[0] + (spot ? (spot.x - anchor[0]) * settled : 0);
      const bob = running ? Math.abs(Math.sin(ms / 95)) * 2.5 : 0;
      const sy = P[1] - raise - bob + (spot ? (spot.y - top) * settled : 0);
      const stayed = Math.abs(sx - anchor[0]) < 0.5 && Math.abs(sy - top) < 0.5;
      paintTail(tail, { P, sx, sy, anchorX: anchor[0], raise, o, size, u, aside: !(stayed || running || !spot) });
      squad.coloca(sx, sy, o.k, side);
      squad.pose(running ? "corre" : k >= total ? "festeja" : "quieto", running ? ms / 95 : 0);
      paintUnder(ocupa([sx, sy], size), k, decorations, places);
    }

    const seen = o.llave ? leerKm(o.llave) : undefined;
    const still = seen === undefined || sinMovimiento() || typeof IntersectionObserver === "undefined";
    let from = still ? km : desdeDe(seen, km);
    const animates = from < km;
    const newSign = () => h("div", { class: "v-paso", role: "status" }, h("span", { hidden: true }));
    let sign = animates ? newSign() : null;
    const between = () => ruta.paradas.filter((s) => s.km > from && s.km <= km);
    let steps = between();
    const passed = new Set();
    let frame = 0;
    let dance = 0;
    let watcher = null;
    let ms = 0;
    let previous = null;
    let lastPlace = 0;
    let saved = false;
    let warned = false;
    const atGoal = () => {
      if (!o.alMeta || warned || mapa.isConnected === false) return;
      warned = true;
      o.alMeta();
    };
    function stop() {
      if (frame) cancelAnimationFrame(frame);
      frame = 0;
      if (dance) cancelAnimationFrame(dance);
      dance = 0;
      if (watcher) watcher.disconnect();
      watcher = null;
      if (sign) sign.remove();
    }
    /** One picture of the run at time `ms`. */
    function scene() {
      const t = Math.min(Math.max((ms - ESPERA) / CARRERA, 0), 1);   // progress of the run
      const k = t >= 1 ? km : from + (km - from) * suave(t);
      walked.innerHTML = hechoSVG(C, k, o.tramos, u);
      paint(k, ms, t > 0 && t < 1, t >= 1 ? suave(Math.min((ms - ESPERA - CARRERA) / DESLIZA, 1)) : 0);
      steps.forEach((step) => {
        if (k < step.km || passed.has(step)) return;
        passed.add(step);
        lastPlace = ms;
        const place = places.find((x) => x.nombre === step.nombre);
        if (place) place.punto.classList.add("v-brinca");
        sign.firstChild.textContent = T(o.paso, { lugar: step.nombre });
        sign.firstChild.hidden = false;
      });
      if (sign.firstChild.hidden === false && ms - lastPlace >= LETRERO) sign.firstChild.hidden = true;
      if (t >= 1 && !saved) {
        saved = true;
        guardarKm(o.llave, km);
      }
    }
    function tick(t) {
      frame = 0;
      if (!svg.isConnected) {
        stop();
        return;
      }
      ms += previous === null ? 0 : Math.min(t - previous, 64);   // after a pause it goes on where it was, without jumps
      previous = t;
      scene();
      if (o.alMeta && ms >= ESPERA + CARRERA + EN_META) {
        stop();
        atGoal();
        return;
      }
      if (ms < ESPERA + CARRERA + LETRERO) frame = requestAnimationFrame(tick);
      else stop();
    }

    if (o.mio && squad.monos) {
      const mine = o.lista.findIndex((q) => q && q.yo);
      const actions = { bailando: () => frame || dance, pinta: () => paint(km, 0, false), marca: (id) => { dance = id; } };
      monitoMio(svg, squad, mine, o.mio, actions);
    }
    mapa.parar = stop;
    /** «Repeat» (the ↻ at the top): runs again from `k` (the km before the last ones added); does nothing if it is already running. */
    mapa.repetir = (k) => {
      if (frame || !svg.isConnected) return;
      stop();
      from = k;
      steps = between();
      passed.clear();
      ms = 0;
      previous = null;
      lastPlace = 0;
      saved = true;   // what was seen is already `km`
      if (!sign) sign = newSign();
      sign.firstChild.hidden = true;
      mapa.append(sign);
      scene();
      frame = requestAnimationFrame(tick);
    };
    if (animates) {
      mapa.append(sign);
      scene();
    } else {
      paint(km, 0, false);
    }
    if (seen === undefined) return;   // looking at another route (or no storage): still and the saved value untouched
    if (typeof IntersectionObserver === "undefined") {
      guardarKm(o.llave, km);
      if (o.alMeta) setTimeout(atGoal);
      return;
    }
    watcher = new IntersectionObserver((entries) => {   // «seen» = the map in sight; hidden, it stops
      const entry = entries[entries.length - 1];
      const height = entry.intersectionRect.height;   // half the map or half the screen, whichever is less (very tall maps)
      const inSight = height > 0 && height >= Math.min(entry.boundingClientRect.height, innerHeight) * 0.49;
      if (inSight && !animates) {
        guardarKm(o.llave, km);
        stop();
        atGoal();
      } else if (inSight && !frame) {
        previous = null;
        frame = requestAnimationFrame(tick);
      } else if (!inSight && frame) {
        cancelAnimationFrame(frame);
        frame = 0;
      }
    }, { threshold: [0, 0.25, 0.5] });
    watcher.observe(mapa);
  }

  /** Your monito on the map (number `i` of the squad): it carries a «⋯» mark next to its head and, when tapped (a real tap: dragging
   *  the map does not count), opens the small menu «See my monito» (#monito/<zona>) · «Dance». With the keyboard: Enter or space. The rest
   *  of the squad stay without voice or touch. `e`: {bailando(), pinta(), marca(id)}. */
  function monitoMio(svg, quienes, i, zona, e) {
    const mono = quienes.monos[i];
    if (!mono || typeof DS === "undefined" || !DS.menuChico) return;
    const nodo = mono.g;
    quienes.g.removeAttribute("aria-hidden");
    quienes.monos.forEach((m, j) => {
      if (j !== i) m.g.setAttribute("aria-hidden", "true");
    });
    addNode(nodo, "rect", { x: -22, y: -76, width: 44, height: 80, fill: "transparent" });   // where to tap: the whole body
    const marca = addNode(nodo, "g", { class: "v-yo-mas", "aria-hidden": "true" });
    addNode(marca, "circle", { cx: 14, cy: -70, r: 8 });
    addNode(marca, "text", { x: 14, y: -66 }).textContent = "⋯";
    let visto = false;   // the soft pulse shows only once per phone, until the first tap (never with «reduce motion»)
    try {
      visto = !!localStorage.getItem("monito-menu-visto");
    } catch (x) {
      visto = true;
    }
    if (!visto && !sinMovimiento()) marca.setAttribute("class", "v-yo-mas v-pulso");
    const etiqueta = T("sitio.monito.menu_etq");
    const attributes = { role: "button", tabindex: "0", "aria-haspopup": "menu", "aria-label": etiqueta, class: "v-corredor v-yo" };
    Object.entries(attributes).forEach(([name, value]) => nodo.setAttribute(name, value));
    const dance = () => {
      if (e.bailando()) return;
      const start = performance.now();
      const calm = sinMovimiento();
      const duration = calm ? 900 : 1800;
      const step = (t) => {
        const ms = t - start;
        if (ms >= duration || !svg.isConnected) {
          e.marca(0);
          e.pinta();
          return;
        }
        if (calm) mono.pose("gana", 0);
        else mono.pose(Math.floor(ms / 225) % 2 ? "festeja" : "gana", ms / 90);
        e.marca(requestAnimationFrame(step));
      };
      e.marca(requestAnimationFrame(step));
    };
    const openMenu = () => DS.menuChico(nodo, [
      { texto: T("sitio.monito.menu_ver"), alElegir: () => { location.hash = `#monito/${zona}`; } },
      { texto: T("sitio.monito.menu_bailar"), alElegir: dance },
    ], { etiqueta });
    const open = () => {
      marca.setAttribute("class", "v-yo-mas");
      try {
        localStorage.setItem("monito-menu-visto", "1");
      } catch (x) { /* no storage */ }
      return openMenu();
    };
    let pressed = null;
    nodo.addEventListener("pointerdown", (ev) => { pressed = { x: ev.clientX, y: ev.clientY }; });
    nodo.addEventListener("click", (ev) => {
      const a = pressed;
      pressed = null;
      if (a && Math.hypot(ev.clientX - a.x, ev.clientY - a.y) <= 6) open();   // dragging the map opens nothing
    });
    nodo.addEventListener("keydown", (ev) => {
      if (ev.key !== "Enter" && ev.key !== " ") return;
      ev.preventDefault();
      open();
    });
  }

  const NOMBRE_MS = 2000;   // how long the name of a tapped place stays in sight
  const closestPlace = (event) => (event.target && event.target.closest ? event.target.closest(".v-lugar") : null);

  /** Tapping a place shows its card or, for one without a name in sight, its name for a moment (nothing moves: it goes above its
   *  drawing). `life` = {d, strip} (route map): the card goes outside what reacts and the things found are counted. */
  function toqueNombre(svg, datos, host, life = null) {
    let timer = 0;
    let pressed = null;
    svg.addEventListener("pointerdown", (e) => { pressed = { x: e.clientX, y: e.clientY }; });
    const hideNames = () => svg.querySelectorAll(".v-ver").forEach((n) => n.classList.remove("v-ver"));
    const showCard = (g, event) => {
      const info = datos && host ? datos[Number(g.getAttribute("data-i"))] : null;
      if (!info || !(info.dato || info.nota) || typeof DS === "undefined" || !DS.globoLugar) return false;
      if (event) event.stopPropagation();
      hideNames();
      if (life && typeof MAPA_VIDA !== "undefined") {
        MAPA_VIDA.showPlace(host, life.strip, g, info, life.d);
      } else {
        DS.globoLugar(host, g.querySelector(".v-punto") || g, { nombre: g.getAttribute("data-nombre"), dato: info.dato, nota: info.nota });
      }
      return true;
    };
    svg.addEventListener("keydown", (e) => {
      const g = closestPlace(e);
      if (g && (e.key === "Enter" || e.key === " ") && showCard(g)) e.preventDefault();
    });
    svg.addEventListener("click", (e) => {
      const a = pressed;
      pressed = null;
      if (a && Math.hypot(e.clientX - a.x, e.clientY - a.y) > 6) return;   // dragging the map is not a tap
      const g = closestPlace(e);
      const name = g ? g.querySelector(".v-tap") : null;
      if (g && showCard(g, e)) return;   // with a card, the name is already in it
      if (!name) return;
      hideNames();
      clearTimeout(timer);
      name.classList.add("v-ver");
      svg.appendChild(g);   // above the other drawings
      timer = setTimeout(() => name.classList.remove("v-ver"), NOMBRE_MS);
    });
  }

  const HANDOFF_MARGIN_PX = 40;   // finger travel past the map's vertical limit that does nothing, before the page takes over
  const PAGE_TOP_PX = 1;   // the Android pull-to-refresh nudge leaves the page 1 px down: that still counts as the top
  const INERTIA_FRICTION = 0.95;   // per 16 ms frame
  const INERTIA_MIN_SPEED = 0.02;   // px per ms: below it the glide stops
  const INERTIA_MAX_MS = 1200;
  const REST_MS = 80;   // a finger held still this long before lifting leaves no inertia

  /** One vertical step of a touch drag on the zoomed map, as a pure decision. `step.dy` = how far the finger went up or down
   *  (px, down is positive), `step.overshoot` = the part of it that the map did not follow because the window was clamped,
   *  `step.canScroll(sign)` = whether the page can scroll that way. `state` = {sign, spent, handed}. Returns the new state,
   *  `scroll` (px for `window.scrollBy`, 0 for none) and `vibrate`. Before the handoff only the overshoot in one direction adds
   *  up (turning back or following the map again resets it); after it the page follows the finger 1:1 for the rest of the gesture. */
  function handoffStep(state, step) {
    if (state.handed) return { state, scroll: -step.dy, vibrate: false };
    const sign = Math.sign(step.overshoot);
    if (!sign) return { state: { sign: 0, spent: 0, handed: false }, scroll: 0, vibrate: false };
    const spent = (sign === state.sign ? state.spent : 0) + Math.abs(step.overshoot);
    if (spent < HANDOFF_MARGIN_PX || !step.canScroll(sign)) return { state: { sign, spent, handed: false }, scroll: 0, vibrate: false };
    const excess = (spent - HANDOFF_MARGIN_PX) * sign;
    return { state: { sign, spent, handed: true }, scroll: -excess, vibrate: true };
  }

  /** Whether the page can scroll under a finger moving `sign` (down = 1 pulls the page back up). */
  function pageCanScroll(sign) {
    const root = document.documentElement;
    const room = (root.scrollHeight || 0) - (window.innerHeight || 0);
    if (sign > 0) return window.scrollY > PAGE_TOP_PX;
    return window.scrollY < room - 1;
  }

  /** One short vibration: the haptic of the native apps, or the browser's own where it has one (none on iOS Safari); never throws. */
  function vibrateHandoff() {
    if (window.AhiApp && typeof window.AhiApp.vibra === "function") {
      vibrarApp("toque");
      return;   // the Android WebView also has navigator.vibrate: both would be felt as two
    }
    try {
      if (typeof navigator !== "undefined" && typeof navigator.vibrate === "function") navigator.vibrate(15);
    } catch (x) { /* no vibration */ }
  }

  /** After the finger lifts from a handoff: the page keeps going a little, slowing down. Any new touch on the page stops it. */
  function glidePage(speed) {
    let frame = 0;
    let last = performance.now();
    const began = last;
    let current = speed;
    const stop = () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("touchstart", stop, true);
    };
    const tick = (now) => {
      const elapsed = Math.min(Math.max(now - last, 0), 50);
      last = now;
      window.scrollBy(0, current * elapsed);
      current *= Math.pow(INERTIA_FRICTION, elapsed / 16);
      const alive = Math.abs(current) > INERTIA_MIN_SPEED && now - began < INERTIA_MAX_MS;
      if (alive) frame = requestAnimationFrame(tick);
      else stop();
    };
    window.addEventListener("touchstart", stop, { capture: true, passive: true });
    frame = requestAnimationFrame(tick);
  }

  /** Dragging the zoomed map with a finger (pointer events): any direction, near the route and inside the map frame (`ponerVB`). Each
   *  move starts from where the window is, so it slides along the limit without jumping. A short tap does not move it.
   *  With a touch, past the map's vertical limit and a dead margin the page takes the scroll (`handoffStep`). */
  function arrastre(svg, g) {
    let start = null;
    const forget = () => { start = null; };
    svg.addEventListener("pointerdown", (e) => {
      const handoff = { sign: 0, spent: 0, handed: false };
      if (!e.button) start = { x: e.clientX, y: e.clientY, id: e.pointerId, moving: false, handoff, speed: 0, at: e.timeStamp || 0 };
    });
    svg.addEventListener("pointermove", (e) => {
      if (!start || e.pointerId !== start.id) return;
      const dx = e.clientX - start.x;
      const dy = e.clientY - start.y;
      if (!start.moving) {
        if (Math.hypot(dx, dy) < 6) return;
        start.moving = true;
        g.movido = true;
        if (g.stopGlide) g.stopGlide();   // the finger wins over the «center» button
        if (svg.setPointerCapture) {
          try {
            svg.setPointerCapture(e.pointerId);
          } catch (x) { /* no capture: it goes on through the svg */ }
        }
      }
      start.x = e.clientX;
      start.y = e.clientY;
      if (start.handoff.handed) {
        followPage(e, dy);
        return;
      }
      const perPixel = g.vb.w / (svg.clientWidth || W);
      const cx = g.vb.x + g.vb.w / 2 - dx * perPixel;
      const cy = g.vb.y + (g.vb.h + (g.vb.bt || 0)) / 2 - dy * perPixel;
      const before = g.vb.y;
      ponerVB(svg, g.vb, cx, cy);
      const upright = Math.abs(dy) > Math.abs(dx);   // a sideways drag that drifts a little is still the map's
      if (e.pointerType === "touch" && upright) offerPage(e, dy, dy - (before - g.vb.y) / perPixel);
    });
    /** The part of this vertical step that the map did not follow goes to `handoffStep`; it only counts when it is the same way. */
    function offerPage(e, dy, notFollowed) {
      const overshoot = Math.abs(notFollowed) <= Math.abs(dy) && notFollowed * dy > 0 ? notFollowed : 0;
      const result = handoffStep(start.handoff, { dy, overshoot, canScroll: pageCanScroll });
      start.handoff = result.state;
      if (result.vibrate) vibrateHandoff();
      if (result.scroll) window.scrollBy(0, result.scroll);
    }
    function followPage(e, dy) {
      const result = handoffStep(start.handoff, { dy, overshoot: 0, canScroll: pageCanScroll });
      window.scrollBy(0, result.scroll);
      const elapsed = (e.timeStamp || 0) - start.at;
      start.at = e.timeStamp || 0;
      if (elapsed > 0) start.speed = result.scroll / elapsed;
    }
    svg.addEventListener("pointerup", (e) => {
      const done = start;
      forget();
      if (!done || !done.handoff.handed || e.pointerId !== done.id || sinMovimiento()) return;
      const rested = (e.timeStamp || 0) - done.at > REST_MS;
      if (!rested && Math.abs(done.speed) > INERTIA_MIN_SPEED) glidePage(done.speed);
    });
    svg.addEventListener("pointercancel", forget);
  }

  const ANDROID_APP = /AhiLaLlevasApp\/\S+ \(android\)/;

  /** A gesture that starts on the zoomed map (`box` with `v-pan`) is the map's from start to end: no page scroll, bounce or
   *  pull-to-refresh, also after turning back. `touch-action` on the box (viaje.css) covers the browsers; this adds:
   *  - `touchmove` is cancelled from the drag threshold on (below it a tap stays a tap).
   *  - The Android app pulls to refresh natively, only while the page cannot scroll up: with the page at the top, it is moved 1 px
   *    for as long as the finger is down. */
  function holdGesture(box) {
    let start = null;
    let nudged = false;
    box.addEventListener("touchstart", (e) => {
      start = null;
      if (!box.classList.contains("v-pan")) return;
      const finger = e.touches[0];
      start = { x: finger.clientX, y: finger.clientY, dragging: false };
      if (!nudged && window.scrollY <= 0 && ANDROID_APP.test(navigator.userAgent)) {
        window.scrollTo(window.scrollX, 1);
        nudged = true;
      }
    }, { passive: true });
    box.addEventListener("touchmove", (e) => {
      if (!start) return;
      const finger = e.touches[0];
      start.dragging ||= Math.hypot(finger.clientX - start.x, finger.clientY - start.y) >= 6;
      if (start.dragging && e.cancelable) e.preventDefault();
    }, { passive: false });
    const release = (e) => {
      if (e.touches.length) return;   // another finger is still down
      start = null;
      if (nudged && window.scrollY <= 1) window.scrollTo(window.scrollX, 0);
      nudged = false;
    };
    ["touchend", "touchcancel"].forEach((type) => box.addEventListener(type, release, { passive: true }));
  }

  /** Glides the zoomed window back to the runner (`g.at`), clamped as on opening; from then on it follows the runner again. */
  function recenter(svg, g) {
    if (g.stopGlide) g.stopGlide();
    const { x, y } = g.vb;
    const place = (share) => {
      const goal = { ...g.vb };
      ponerVB({ setAttribute() {} }, goal, g.at[0], g.at[1]);
      g.vb.x = share < 1 ? x + (goal.x - x) * share : goal.x;
      g.vb.y = share < 1 ? y + (goal.y - y) * share : goal.y;
      svg.setAttribute("viewBox", viewBoxText(g.vb));
    };
    const arrive = () => {
      place(1);
      g.movido = false;
      g.stopGlide = null;
    };
    if (sinMovimiento() || typeof requestAnimationFrame !== "function") {
      arrive();
      return;
    }
    g.movido = true;   // meanwhile the runner does not pull the window
    let begin = null;
    let frame = 0;
    const step = (time) => {
      if (svg.isConnected === false) return;
      if (begin === null) begin = time;
      const share = Math.min((time - begin) / GLIDE_MS, 1);
      if (share >= 1) {
        arrive();
        return;
      }
      place(suave(share));
      frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    g.stopGlide = () => {
      cancelAnimationFrame(frame);
      g.stopGlide = null;
    };
  }

  /** Before the screen is replaced: cancels whatever is moving. */
  const soltarCorredor = (root) => root.querySelectorAll(".v-mapa").forEach((m) => {
    if (m.parar) m.parar();
  });

  // used by viaje_pasaporte.js and viaje.js
  return { W, arrastre, handoffStep, camino, cuerpoDe, deSentido, desdeDe, esc, holdGesture, leerKm, llaveKm, lugarLibre, mapaSVG,
    piesDe, ponerCorredor, ponerVB, recenter, rutaAlReves, soltarCorredor, suave, toqueNombre, zoomDe };
})();
