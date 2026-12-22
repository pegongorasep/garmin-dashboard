// The explorer (`MAPA_EXPLORAR`): the whole country in a full-screen dialog that is dragged, pinched and zoomed. Python sends what to show;
// this file only paints it. Loaded with "Tu viaje", after mapa_camara.js and viaje_mapa.js, and before viaje.js.
// While the map moves only the `viewBox`, `--map-k` (screen px -> map units) and, at thresholds, `data-level` and the hidden names change.
// Everything drawn by hand keeps its size on screen: its group is `.mx-pin`, placed with `--map-x`/`--map-y` and scaled by `--map-k`.
const MAPA_EXPLORAR = (() => {
  const { col, dib } = DIBUJOS;
  const { DECO, alReves, azar, camino, cat, dd, dentro, esc, hechoSVG, piesDe } = VIAJE_MAPA;

  const UNITS_PER_DEGREE = 200;
  const KM_PER_DEGREE = 111.32;
  const UNITS_PER_KM = UNITS_PER_DEGREE / KM_PER_DEGREE;
  const OPENING_KM = 100;      // width in sight when it opens
  const CLOSEST_KM = 15;       // width in sight at the closest zoom
  const LEVEL_1_KM = 380;      // wider than this: level 1
  const LEVEL_2_KM = 140;      // wider than this: level 2
  const FALLBACK_SCREEN = { width: 360, height: 640 };
  const PAN_STEP = 80;         // px per arrow key
  const ZOOM_STEP = 1.6;
  const DRAG_START = 6;        // px: less than this is a tap
  const DOUBLE_TAP_MS = 320;
  const DOUBLE_TAP_PX = 32;
  const NAME_CHAR_PX = 6.4;
  const NAME_HEIGHT_PX = 14;
  const PEEK_MS = 2000;
  // Random decorations by level: how many at most and how far apart from each other and from what is drawn on purpose.
  const FILLER = [{ level: 1, count: 30, gapKm: 36 }, { level: 2, count: 90, gapKm: 15 }, { level: 3, count: 260, gapKm: 6 }];
  const CREATURES_PER_LEVEL = 2;

  const CENTER_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="6" fill="none"'
    + ' stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="2" fill="currentColor"/>'
    + '<path d="M12 2v4M12 18v4M2 12h4M18 12h4" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';

  const fixed = (value) => value.toFixed(1);
  const km = (units) => units / UNITS_PER_KM;

  // ── geometry ──
  /** Longitude/latitude -> map units; the same for the whole country, so only the camera moves. */
  function worldProjection(startLat) {
    const squeeze = Math.cos((startLat * Math.PI) / 180);
    return (lon, lat) => [lon * squeeze * UNITS_PER_DEGREE, -lat * UNITS_PER_DEGREE];
  }

  /** Every place of the country's routes, with some air around: the box the view never leaves. */
  function countryBox(d, project) {
    const places = [d.mapa.inicio, ...d.rutas.flatMap((route) => route.paradas)];
    const points = places.map((place) => project(place.lon, place.lat));
    const xs = points.map((point) => point[0]);
    const ys = points.map((point) => point[1]);
    const width = Math.max(...xs) - Math.min(...xs);
    const height = Math.max(...ys) - Math.min(...ys);
    const margin = Math.max(width, height) * 0.14 + 10 * UNITS_PER_KM;
    return { x: Math.min(...xs) - margin, y: Math.min(...ys) - margin, w: width + 2 * margin, h: height + 2 * margin };
  }

  const zoomLimits = (screen, box) => {
    const minZoom = Math.min(screen.width / box.w, screen.height / box.h);
    return { box, minZoom, maxZoom: Math.max(screen.width / (CLOSEST_KM * UNITS_PER_KM), minZoom) };
  };

  const levelOf = (widthKm) => {
    if (widthKm > LEVEL_1_KM) return 1;
    return widthKm > LEVEL_2_KM ? 2 : 3;
  };

  /** The smallest zoom at which each name can show without touching a name that comes before it. `names` = [{x, y, width}] by priority,
   *  x/y in map units, width in screen px. */
  function nameZooms(names) {
    const zooms = [];
    names.forEach((name, i) => {
      let minZoom = 0;
      for (let j = 0; j < i; j++) {
        const dx = Math.abs(name.x - names[j].x);
        const dy = Math.abs(name.y - names[j].y);
        const width = (name.width + names[j].width) / 2;
        const clash = Math.min(dx ? width / dx : Infinity, dy ? NAME_HEIGHT_PX / dy : Infinity);   // they touch below this zoom
        if (clash > zooms[j]) minZoom = Math.max(minZoom, clash);
      }
      zooms.push(minZoom);
    });
    return zooms;
  }

  // ── what goes on the map ──
  const isBackwards = (route) => !!route && route.sentido === "regreso";

  /** The places of every route, one per name, in the order their names matter: the start, the watched route's goal, the places Python
   *  shows on the photo, the goal of the other routes, the rest of the watched route and the rest. */
  function placeList(d, route, walked) {
    const start = d.mapa.inicio;
    const found = new Map();
    const add = (place, rank, info, reached) => {
      const known = found.get(place.nombre);
      if (!known) {
        found.set(place.nombre, { nombre: place.nombre, dibujo: place.dibujo, lon: place.lon, lat: place.lat, rank, info, reached });
        return;
      }
      known.rank = Math.min(known.rank, rank);
      known.info = known.info || info;
      known.reached = known.reached || reached;
    };
    const infoOf = (other, index) => {
      const info = other.vista && other.vista.datos ? other.vista.datos[index] : null;
      return info && (info.dato || info.nota) ? info : null;
    };
    const others = d.rutas.filter((other) => !route || other.id !== route.id);
    if (route) {
      const shown = new Set((route.vista && route.vista.nombres) || []);
      const backwards = isBackwards(route);
      add(start, 0, infoOf(route, 0), !backwards || walked >= route.km);
      route.paradas.forEach((stop, i) => {
        const last = i === route.paradas.length - 1;
        const rank = last ? 1 : shown.has(i + 1) ? 2 : 4;
        const distance = backwards ? route.km - stop.km : stop.km;
        add(stop, rank, infoOf(route, i + 1), walked >= distance);
      });
    } else {
      add(start, 0, null, true);
    }
    others.slice().sort((a, b) => b.km - a.km).forEach((other) => {
      other.paradas.forEach((stop, i) => {
        const last = i === other.paradas.length - 1;
        add(stop, last ? 3 : 5, infoOf(other, i + 1), !!other.hecha);
      });
    });
    return [...found.values()].sort((a, b) => a.rank - b.rank);
  }

  const pin = (x, y, inner, attributes = "") =>
    `<g class="mx-pin" style="--map-x:${fixed(x)}px;--map-y:${fixed(y)}px"${attributes}>${inner}</g>`;

  /** The drawings of the places and of the decorations, each defined once. */
  function symbols(places, mp) {
    const wave = `<path d="M-11 0q5.5 -6 11 0t11 0" fill="none" stroke="${col("mar2")}" stroke-width="2.5" stroke-linecap="round"/>`;
    const drawings = [...new Set(places.map((place) => place.dibujo))].map((name) => `<g id="mx-d-${name}">${dib(name)}</g>`);
    const fillers = [...new Set([...mp.deco, ...mp.mar])].filter((name) => DECO[name])
      .map((name) => `<g id="mx-f-${name}">${DECO[name]()}</g>`);
    return `<defs>${drawings.join("")}${fillers.join("")}<g id="mx-f-wave">${wave}</g></defs>`;
  }

  /** The sea, the land (the coast and, under it, what lies beyond the photo), the island and the inner water. All the shores go first and
   *  all the fills after them, so that no line shows where two pieces of land overlap. */
  function landSVG(mp, project, box) {
    const shape = (points) => dd(cat(points.map((point) => project(...point)), 6, true)) + "Z";
    const lands = [...(mp.land_beyond || []), mp.costa].map(shape);
    const shore = (color, width, extra = "") => lands.map((path) => `<path d="${path}" fill="none" stroke="${col(color)}"`
      + ` stroke-width="${width}" stroke-linejoin="round" vector-effect="non-scaling-stroke"${extra}/>`).join("");
    const fills = lands.map((path) => `<path d="${path}" fill="${col("tierra")}"/>`).join("");
    const [ix, iy] = project(mp.isla[0], mp.isla[1]);
    const [jx, jy] = project(mp.isla[0] + mp.isla[2], mp.isla[1] + mp.isla[3]);
    const island = `<ellipse cx="${fixed(ix)}" cy="${fixed(iy)}" rx="${fixed(Math.abs(jx - ix))}" ry="${fixed(Math.abs(jy - iy))}"`
      + ` fill="${col("tierra")}" stroke="${col("orilla")}" stroke-width="4" vector-effect="non-scaling-stroke"/>`;
    const water = mp.agua ? `<path d="${shape(mp.agua)}" fill="${col("mar")}" stroke="${col("orilla")}" stroke-width="3"`
      + ` vector-effect="non-scaling-stroke"/>` : "";
    return `<rect x="${fixed(box.x - 3 * box.w)}" y="${fixed(box.y - 3 * box.h)}" width="${fixed(7 * box.w)}" height="${fixed(7 * box.h)}"`
      + ` fill="${col("mar")}"/>` + shore("mar2", 22, ' stroke-opacity=".45"') + shore("orilla", 9) + fills + island + water;
  }

  /** Is (x, y) on land? */
  function landTest(mp, project) {
    const outline = (points) => cat(points.map((point) => project(...point)), 6, true);
    const lands = [mp.costa, ...(mp.land_beyond || [])].map(outline);
    const water = mp.agua ? outline(mp.agua) : null;
    return (x, y) => lands.some((land) => dentro(x, y, land)) && !(water && dentro(x, y, water));
  }

  /** Seeded random trees, waves and creatures, more of them (and closer together) at each level. */
  function fillerSVG({ mp, box, isLand, clear, seed }) {
    const random = azar(seed);
    const placed = [];
    let svg = "";
    FILLER.forEach(({ level, count, gapKm }) => {
      const gap = gapKm * UNITS_PER_KM;
      let drawn = 0;
      let creatures = 0;
      let marks = "";
      for (let attempt = 0; attempt < count * 8 && drawn < count; attempt++) {
        const x = box.x + random() * box.w;
        const y = box.y + random() * box.h;
        const pick = random();
        const near = ([px, py]) => Math.hypot(px - x, py - y) < gap;
        if (clear.some(near) || placed.some(near)) continue;
        const land = isLand(x, y);
        const margin = gap / 3;
        if ([[margin, 0], [-margin, 0], [0, margin], [0, -margin]].some(([dx, dy]) => isLand(x + dx, y + dy) !== land)) continue;
        let name = mp.deco[pick < 0.6 ? 0 : 1];
        if (!land) {
          name = creatures < CREATURES_PER_LEVEL ? mp.mar[creatures % mp.mar.length] : "wave";
          creatures += 1;
        }
        if (name !== "wave" && !DECO[name]) continue;
        placed.push([x, y]);
        drawn += 1;
        marks += `<use class="mx-pin" href="#mx-f-${name}" style="--map-x:${fixed(x)}px;--map-y:${fixed(y)}px"/>`;
      }
      svg += `<g class="mx-l${level}">${marks}</g>`;
    });
    return svg;
  }

  const stroke = (points, color, width, dashes = "") => `<path d="${dd(points)}" fill="none" stroke="${col(color)}" stroke-width="${width}"`
    + ` stroke-linecap="round" stroke-linejoin="round"${dashes ? ` stroke-dasharray="${dashes}"` : ""}/>`;

  function placeSVG(place, index, [x, y]) {
    const fill = place.reached ? "var(--accent)" : "var(--surface)";
    const label = T("sitio.viaje.lugar_ver", { lugar: place.nombre });
    const inner = `<circle cy="-12" r="22" fill="transparent"/>`
      + `<circle class="v-punto" r="6" fill="${fill}" stroke="var(--surface)" stroke-width="2.5"/>`
      + `<use href="#mx-d-${place.dibujo}" transform="translate(0 -7) scale(.82)" opacity="${place.reached ? 1 : 0.82}"/>`
      + `<text class="v-lbl mx-name${place.reached ? "" : " v-no"}" y="20">${esc(place.nombre)}</text>`;
    return pin(x, y, inner, ` data-place="${index}" role="button" tabindex="0" aria-label="${esc(label)}"`);
  }

  /** The map of the country as SVG text (what goes inside <svg>). -> {content, label, box, me: {x, y}, places, names, ahead} */
  function build({ d, ruta = null, km: walked = 0, tramos = null }) {
    const mp = d.mapa;
    const start = mp.inicio;
    const project = worldProjection(start.lat);
    const box = countryBox(d, project);
    const curves = d.rutas.filter((other) => !ruta || other.id !== ruta.id).map((other) => camino(other, start, project).S);
    let line = null;
    if (ruta) {
      const forward = camino(ruta, start, project);
      line = isBackwards(ruta) ? alReves(forward, ruta.km) : forward;
    }
    const here = line ? line.en(walked).q : project(start.lon, start.lat);
    const places = placeList(d, ruta, walked);
    const points = places.map((place) => project(place.lon, place.lat));
    const clear = [...(line ? line.S : []), ...curves.flat(), ...points, project(mp.isla[0], mp.isla[1])];
    const seed = [...(d.pais.id || "x")].reduce((total, letter) => total * 31 + letter.charCodeAt(0), 7);
    const filler = fillerSVG({ mp, box, isLand: landTest(mp, project), clear, seed });
    let routes = curves.map((curve) => stroke(curve, "falta", 4, "1 9")).join("");
    if (line) routes += stroke(line.S, "camino", 4, "1 10") + hechoSVG(line, walked, tramos);
    const label = T("sitio.viaje.explorar_t", { pais: d.pais.nombre });
    const content = symbols(places, mp) + landSVG(mp, project, box)
      + filler + `<g class="mx-lines">${routes}</g>`
      + places.map((place, i) => placeSVG(place, i, points[i])).reverse().join("")
      + pin(here[0], here[1], "", ' data-me="1"');
    const names = points.map(([x, y], i) => ({ x, y, width: places[i].nombre.length * NAME_CHAR_PX }));
    let ahead = true;   // the runners look the way the route goes
    if (line) ahead = line.en(Math.min(walked + 2, ruta.km)).q[0] >= line.en(Math.max(walked - 2, 0)).q[0];
    return { content, label, box, me: { x: here[0], y: here[1] }, places, names: nameZooms(names), ahead };
  }

  /** The runners at their km, as on the photo: the squad above, a dot and a beak on the exact point. */
  function drawRunners(node, runners, { finished, ahead }) {
    const hasSquad = !!runners && !!runners.lista && !!runners.lista.length && typeof CORREDOR !== "undefined";
    const raise = hasSquad ? piesDe(runners.k) : 0;
    let beak = "";
    if (hasSquad) beak = `<path d="M-5 ${fixed(2 - raise)}H5L0 -5Z" fill="var(--ink)" opacity=".85"/>`;
    node.innerHTML = beak + '<circle r="6" fill="var(--accent)" stroke="var(--surface)" stroke-width="2.5"/>';
    if (!hasSquad) return;
    const squad = CORREDOR.peloton(node, runners.lista, runners.resto);
    squad.coloca(0, -raise, runners.k, ahead ? 1 : -1);
    squad.pose(finished ? "festeja" : "quieto", 0);
  }

  // ── gestures: they only talk to the camera ──
  /** One finger drags, two pinch around their middle, a double tap or the wheel zoom. `onTap(target)` answers true if it used the tap. */
  function gestures(element, camera, { onChange, onTap }) {
    const pointers = new Map();
    let press = null;
    let lastTap = null;
    const local = (event) => {
      const rect = element.getBoundingClientRect();
      return { x: event.clientX - rect.left, y: event.clientY - rect.top };
    };
    const pair = () => {
      const [a, b] = [...pointers.values()];
      return { middle: { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }, distance: Math.hypot(a.x - b.x, a.y - b.y) };
    };
    const capture = (id) => {
      try {
        element.setPointerCapture(id);
      } catch (e) { /* no capture: it goes on through the element */ }
    };

    element.addEventListener("pointerdown", (event) => {
      if (event.button) return;
      const point = local(event);
      pointers.set(event.pointerId, point);
      if (pointers.size === 1) press = { ...point, target: event.target, moved: false };
      else press.moved = true;
    });

    element.addEventListener("pointermove", (event) => {
      const previous = pointers.get(event.pointerId);
      if (!previous) return;
      const next = local(event);
      if (pointers.size === 1) {
        if (!press.moved && Math.hypot(next.x - press.x, next.y - press.y) < DRAG_START) return;
        press.moved = true;
        capture(event.pointerId);
        pointers.set(event.pointerId, next);
        camera.panBy(next.x - previous.x, next.y - previous.y);
      } else {
        capture(event.pointerId);
        const before = pair();
        pointers.set(event.pointerId, next);
        const after = pair();
        if (before.distance > 0) camera.zoomAt(before.middle, after.distance / before.distance);
        camera.panBy(after.middle.x - before.middle.x, after.middle.y - before.middle.y);
      }
      onChange();
    });

    const release = (event) => {
      pointers.delete(event.pointerId);
      if (event.type === "pointercancel" && press) press.moved = true;
    };
    element.addEventListener("pointerup", release);
    element.addEventListener("pointercancel", release);

    // the tap is the click: it comes after the pointer events, so the balloon it opens is not closed by its own click
    element.addEventListener("click", (event) => {
      if (!event.detail) {   // keyboard or screen reader
        onTap(event.target);
        return;
      }
      if (!press || press.moved) return;
      const point = local(event);
      if (onTap(press.target)) {
        lastTap = null;
        return;
      }
      const near = lastTap && Math.hypot(point.x - lastTap.x, point.y - lastTap.y) < DOUBLE_TAP_PX;
      if (near && event.timeStamp - lastTap.time < DOUBLE_TAP_MS) {
        lastTap = null;
        camera.zoomAt(point, 2);
        onChange();
      } else {
        lastTap = { ...point, time: event.timeStamp };
      }
    });

    element.addEventListener("wheel", (event) => {
      event.preventDefault();
      camera.zoomAt(local(event), Math.exp(-event.deltaY * (event.ctrlKey ? 0.01 : 0.0015)));
      onChange();
    }, { passive: false });
  }

  // ── the dialog ──
  let current = null;

  const closeBalloons = (dialog) => dialog.querySelectorAll(".vr-globo-lugar").forEach((node) => node.remove());

  const control = (name, label, content, onclick) => {
    const button = h("button", { type: "button", class: "mx-btn mx-" + name, "aria-label": label, onclick });
    button.innerHTML = content;
    return button;
  };

  /** Opens the explorer. `d` = the trip of /api/viaje, `ruta` = the route looked at, `km` = what is walked on it, `corredores` = {lista,
   *  resto, k} (who is on the map), `tramos` (group) the colored pieces, `opener()` = the button that gets the focus back. */
  function open({ d, ruta = null, km: walked = 0, corredores = null, tramos = null, opener = null }) {
    if (current) return null;
    const map = build({ d, ruta, km: walked, tramos });
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    Object.entries({ "data-level": "3", role: "group", "aria-label": map.label }).forEach(([name, value]) => svg.setAttribute(name, value));
    svg.innerHTML = map.content;
    const holder = h("div", { class: "mx-map" }, svg);
    const t = (key) => T("sitio.viaje.explorar_" + key);
    let camera = null;
    let closed = false;
    let pushed = false;
    let level = 0;
    let peek = 0;
    const nameNodes = [];
    svg.querySelectorAll("[data-place]").forEach((node) => {
      nameNodes[Number(node.getAttribute("data-place"))] = node.querySelector(".mx-name");
    });

    // Only the viewBox, --map-k, the level and the names that appear or go change while moving.
    function apply() {
      const view = camera.viewBox();
      svg.setAttribute("viewBox", [view.x, view.y, view.w, view.h].map((value) => value.toFixed(2)).join(" "));
      svg.style.setProperty("--map-k", (1 / camera.state.zoom).toFixed(5));
      const next = levelOf(km(view.w));
      if (next !== level) {
        level = next;
        svg.setAttribute("data-level", String(level));
      }
      nameNodes.forEach((node, i) => node.classList.toggle("mx-off", camera.state.zoom < map.names[i]));
      closeBalloons(dialog);
    }
    function measure() {
      const rect = svg.getBoundingClientRect();
      const screen = { width: rect.width || FALLBACK_SCREEN.width, height: rect.height || FALLBACK_SCREEN.height };
      camera.resize(screen.width, screen.height);
      camera.clamp(zoomLimits(screen, map.box));
    }
    const center = () => {
      camera.centerOn(map.me, camera.state.width / (OPENING_KM * UNITS_PER_KM));
      apply();
    };
    const zoomMiddle = (factor) => {
      camera.zoomAt({ x: camera.state.width / 2, y: camera.state.height / 2 }, factor);
      apply();
    };
    const resize = () => {
      measure();
      apply();
    };

    /** The same balloon as on the photo; a place with nothing to tell shows its name for a moment. */
    function tap(target) {
      const node = target && target.closest ? target.closest("[data-place]") : null;
      if (!node) return false;
      const place = map.places[Number(node.getAttribute("data-place"))];
      const info = place.info;
      if (info && typeof DS !== "undefined" && DS.globoLugar) {
        closeBalloons(dialog);
        DS.globoLugar(dialog, node.querySelector(".v-punto") || node, { nombre: place.nombre, dato: info.dato, nota: info.nota });
        return true;
      }
      const name = node.querySelector(".mx-name");
      clearTimeout(peek);
      name.classList.add("mx-peek");
      peek = setTimeout(() => name.classList.remove("mx-peek"), PEEK_MS);
      return true;
    }

    const shut = control("close", t("cerrar"), "✕", () => close());
    const dialog = h("dialog", { class: "mx-dialog", "aria-label": T("sitio.viaje.explorar_t", { pais: d.pais.nombre }) },
      holder, shut,
      control("in", t("mas"), "+", () => zoomMiddle(ZOOM_STEP)),
      control("out", t("menos"), "−", () => zoomMiddle(1 / ZOOM_STEP)),
      control("me", t(ruta ? "yo" : "salida"), CENTER_ICON, center));

    function onKey(event) {
      const moves = { ArrowLeft: [PAN_STEP, 0], ArrowRight: [-PAN_STEP, 0], ArrowUp: [0, PAN_STEP], ArrowDown: [0, -PAN_STEP] };
      const onPlace = event.target && event.target.closest ? event.target.closest("[data-place]") : null;
      if (moves[event.key]) {
        camera.panBy(...moves[event.key]);
        apply();
      } else if (event.key === "+" || event.key === "=") {
        zoomMiddle(ZOOM_STEP);
      } else if (event.key === "-") {
        zoomMiddle(1 / ZOOM_STEP);
      } else if (event.key === "0") {
        center();
      } else if ((event.key === "Enter" || event.key === " ") && onPlace) {
        tap(onPlace);
      } else {
        return;
      }
      event.preventDefault();
    }

    // The phone's back button only closes the explorer: opening adds one history entry and closing takes it back.
    const onBack = () => {
      pushed = false;
      close();
    };
    function done() {   // once, however it was closed (button, Escape, back or changing screen)
      if (closed) return;
      closed = true;
      current = null;
      clearTimeout(peek);
      closeBalloons(dialog);
      window.removeEventListener("resize", resize);
      window.removeEventListener("hashchange", close);
      window.removeEventListener("popstate", onBack);
      document.documentElement.classList.remove("mx-open");
      dialog.remove();
      const back = opener ? opener() : null;
      if (back && back.focus) back.focus({ preventScroll: true });
      if (pushed && history.state && history.state.mapExplorer) history.back();
    }
    function close() {
      if (dialog.open !== false) dialog.close();
      done();
    }

    dialog.addEventListener("close", done);
    dialog.addEventListener("keydown", onKey);
    window.addEventListener("resize", resize);
    window.addEventListener("hashchange", close);
    if (typeof history !== "undefined" && history.pushState) {
      history.pushState({ mapExplorer: true }, "");
      pushed = true;
      window.addEventListener("popstate", onBack);
    }
    document.documentElement.classList.add("mx-open");
    document.body.append(dialog);
    dialog.showModal();
    current = dialog;
    camera = MAPA_CAMARA.create({ ...FALLBACK_SCREEN });
    measure();
    center();
    const me = svg.querySelector("[data-me]");
    if (me) drawRunners(me, corredores, { finished: !!ruta && walked >= ruta.km, ahead: map.ahead });
    gestures(svg, camera, { onChange: apply, onTap: tap });
    shut.focus();
    return { close, camera };
  }

  return { open, build, gestures, nameZooms, levelOf, zoomLimits };
})();
