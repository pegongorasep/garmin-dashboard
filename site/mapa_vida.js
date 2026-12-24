// Tappable life of the trip map (object `MAPA_VIDA`): the things off the route (`mapa.vida`) and the route places that react to a tap,
// their balloon (always outside what moves) and the «Encontraste N de M» counter. Nothing moves on its own. Python decides which things
// each map shows (`vista.vida` / `vista.vida_cerca`); here they are only painted. Loaded before viaje_mapa.js. No libraries.
//
// Adding a country = one file, mapa_vida_<country>.js, that calls `MAPA_VIDA.add({ drawings, places })`:
//   drawings[dibujo] = { size: [w, h] (the box of DRAWING_BOXES in dashboard/viaje.py), rest: [left, top, right, bottom] of the art in its
//     own units (what gets fitted into `size`), stage: the same with the whole reach of its reaction, art: svg text }.
//   places["<place dibujo>:<reaccion>"] = { stage, over: svg text drawn over the place drawing while it reacts }.
// A reaction is CSS (viaje.css): `.mv-go.r-<reaccion>` animates the parts of the art named `mv-p` (the part that moves), `mv-p2` (a late
// copy of it), `mv-fx` (hidden at rest: puffs, splashes) and `mv-over` (the overlay of a place).
// What has no art yet is not painted and cannot be tapped.
const MAPA_VIDA = (() => {
  const drawings = {};
  const places = {};
  const add = (catalog) => {
    Object.assign(drawings, catalog.drawings);
    Object.assign(places, catalog.places);
  };

  const REACT_MS = 2000;      // how long a reaction lasts
  const HINT_MS = 2200;
  const MAP_UNITS = 400;      // width of the map frame
  const TARGET_PX = 44;       // smallest touch target
  const GAP = 6;              // px between the balloon and what moves
  const WIDTHS = [210, 170];  // px: the widths the balloon tries

  const fixed = (values) => values.map((value) => value.toFixed(1)).join(" ");
  const ENTITIES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };
  const esc = (s) => String(s).replace(/[&<>"]/g, (char) => ENTITIES[char]);
  const calm = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ── drawing helpers shared by the country files (they need viaje_dibujos.js, loaded before) ──
  function kit() {
    const { col, r, p, c, linea } = DIBUJOS;
    const ellipse = (x, y, rx, ry, fill, more = "") => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${col(fill)}"${more}/>`;
    const ring = (x, y, rx, ry, stroke, more = "") => (
      `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="none" stroke="${col(stroke)}" stroke-width="1.5"${more}/>`
    );
    const group = (className, inner) => `<g class="${className}">${inner}</g>`;
    const at = (x, y, inner) => `<g transform="translate(${x} ${y})">${inner}</g>`;
    const scaled = (x, y, k, inner) => `<g transform="translate(${x} ${y}) scale(${k})">${inner}</g>`;
    const turn = (x, y, className, inner) => at(x, y, group(className, inner));
    const puffs = (x, y, size = 4) => turn(x, y, "mv-fx mv-puff", c(0, 0, size, "i6"))
      + turn(x, y, "mv-fx mv-puff mv-late", c(0, 0, size - 1, "i6"));
    const splash = (x, y) => turn(x, y, "mv-fx mv-splash", linea("M-6 0L-9 -8M0 -2V-12M6 0L9 -8", "i6", 2) + c(-12, -5, 1.4, "i6")
      + c(12, -5, 1.4, "i6"));
    return { col, r, p, c, linea, ellipse, ring, group, at, scaled, turn, puffs, splash };
  }

  // ── where each thing goes ──
  /** How the art of `drawing` sits in the map at (x, y) with the inverse zoom `u`: {k, dx, dy} of `translate(dx dy) scale(k)`. */
  function fit(drawing, x, y, u) {
    const [width, height] = drawing.size;
    const [left, top, right, bottom] = drawing.rest;
    const k = Math.min(width / (right - left), (height + 2) / (bottom - top)) * u;
    return { k, dx: x - ((left + right) / 2) * k, dy: y + 2 * u - bottom * k };
  }
  const placed = (box, { k, dx, dy }) => [box[0] * k + dx, box[1] * k + dy, box[2] * k + dx, box[3] * k + dy];

  /** A box at least `side` wide and tall, with the same center. */
  function atLeast([x0, y0, x1, y1], side) {
    const width = Math.max(x1 - x0, side);
    const height = Math.max(y1 - y0, side);
    const cx = (x0 + x1) / 2;
    const cy = (y0 + y1) / 2;
    return [cx - width / 2, cy - height / 2, cx + width / 2, cy + height / 2];
  }
  const touchUnits = (screenWidth, u) => (TARGET_PX * MAP_UNITS * u) / (screenWidth || 360);
  const overlaps = (a, b) => a.x0 < b.x1 && a.x1 > b.x0 && a.y0 < b.y1 && a.y1 > b.y0;
  const asRect = ([x0, y0, x1, y1]) => ({ x0, y0, x1, y1 });

  /** The things of `vida` this map shows (`shown` = indices sent by Python) that have art and are not under a button or the exact km
   *  (`keepClear`: boxes {x0, y0, x1, y1}). `pr(lon, lat)` = the projection, `u` = inverse of the zoom. */
  function things({ vida, shown, pr, u = 1, keepClear = [], screenWidth }) {
    return (shown || []).flatMap((index) => {
      const item = (vida || [])[index];
      const drawing = item && drawings[item.dibujo];
      if (!drawing) return [];
      const [x, y] = pr(item.lon, item.lat);
      const [width, height] = drawing.size;
      const box = [x - (width / 2) * u, y - height * u, x + (width / 2) * u, y + 2 * u];
      if (keepClear.some((other) => other && overlaps(asRect(box), other))) return [];
      const place = fit(drawing, x, y, u);
      const stage = placed(drawing.stage, place);
      const all = [Math.min(stage[0], box[0]), Math.min(stage[1], box[1]), Math.max(stage[2], box[2]), Math.max(stage[3], box[3])];
      return [{ index, item, box, stage: all, hit: atLeast(box, touchUnits(screenWidth, u)), place }];
    });
  }

  const rectSVG = (className, [x0, y0, x1, y1]) => (
    `<rect class="${className}" x="${x0.toFixed(1)}" y="${y0.toFixed(1)}" width="${(x1 - x0).toFixed(1)}" height="${(y1 - y0).toFixed(1)}"`
    + ` fill="transparent"/>`
  );

  /** The svg of what `things` returned. */
  function thingsSVG(list) {
    return list.map(({ index, item, box, stage, hit, place }) => {
      const label = esc(T("sitio.viaje.cosa_ver", { cosa: item.nombre }));
      return `<g class="mv-thing r-${esc(item.reaccion)}" data-i="${index}" data-ocupa="${fixed(box)}" tabindex="0" role="button"`
        + ` aria-label="${label}">`
        + rectSVG("mv-ring", hit)
        + rectSVG("mv-stage", stage)
        + `<g transform="translate(${place.dx.toFixed(2)} ${place.dy.toFixed(2)}) scale(${place.k.toFixed(4)})">`
        + `<g class="mv-art">${drawings[item.dibujo].art}</g></g></g>`;
    }).join("");
  }

  /** What a route place adds when it reacts (null: no reaction, or no art yet). `(x, y)` = the place, `scale` = of its drawing,
   *  `drawingBox` = what the drawing takes [x0, y0, x1, y1]. */
  function placeReaction({ dibujo, reaccion, x, y, scale, u = 1, drawingBox, screenWidth }) {
    const art = reaccion && places[`${dibujo}:${reaccion}`];
    if (!art) return null;
    const base = y - 7 * u;
    const reach = placed(art.stage, { k: scale, dx: x, dy: base });
    const dot = [x - 8 * u, y - 8 * u, x + 8 * u, y + 8 * u];
    const stage = [0, 1, 2, 3].map((i) => (i < 2 ? Math.min : Math.max)(reach[i], drawingBox[i], dot[i]));
    return {
      className: ` mv-react r-${reaccion}`,
      under: rectSVG("mv-ring", atLeast(drawingBox, touchUnits(screenWidth, u))) + rectSVG("mv-stage", stage),
      over: `<g class="mv-over">${art.over}</g>`,
    };
  }

  // ── the balloon ──
  /** The first side of `stage` (below, above, left, right; px of the map) where the balloon fits in a map of `box` = {width, height},
   *  preferring one that covers nothing of `avoid` (runners, buttons). `heightFor(width)` measures it. null: it goes under the map.
   *  -> {left, top, width, height} */
  function placeBalloon(stage, box, avoid, heightFor) {
    const card = [GAP, GAP, box.width - GAP, box.height - GAP];
    const clamp = (value, low, high) => Math.min(Math.max(value, low), high);
    const spots = [];
    WIDTHS.forEach((wanted) => {
      const width = Math.min(wanted, box.width - 2 * GAP);
      const height = heightFor(width);
      const midX = clamp((stage[0] + stage[2]) / 2 - width / 2, card[0], card[2] - width);
      const midY = clamp((stage[1] + stage[3]) / 2 - height / 2, card[1], card[3] - height);
      const sides = [[midX, stage[3] + GAP], [midX, stage[1] - GAP - height], [stage[0] - GAP - width, midY], [stage[2] + GAP, midY]];
      sides.forEach(([left, top]) => spots.push({ left, top, width, height }));
    });
    const area = (spot) => ({ x0: spot.left, y0: spot.top, x1: spot.left + spot.width, y1: spot.top + spot.height });
    const inside = (spot) => spot.left >= card[0] - 0.5 && spot.top >= card[1] - 0.5
      && spot.left + spot.width <= card[2] + 0.5 && spot.top + spot.height <= card[3] + 0.5;
    const fitting = spots.filter((spot) => inside(spot) && !overlaps(area(spot), asRect(stage)));
    return fitting.find((spot) => !avoid.some((other) => overlaps(area(spot), asRect(other)))) || fitting[0] || null;
  }

  // ── the counter ──
  // remembered on this phone per account (the same key as the celebrations); without a key or storage it lives in memory only
  const storageKey = () => {
    const bars = ((typeof ui === "function" ? ui() : {}).primer_inicio || {}).barras || {};
    return bars.llave === undefined || bars.llave === null ? null : `encontradas-${bars.llave}`;
  };
  const readFound = () => {
    try {
      const saved = JSON.parse(localStorage.getItem(storageKey()));
      return new Set(Array.isArray(saved) ? saved.filter((key) => typeof key === "string") : []);
    } catch (e) { return new Set(); }
  };
  let foundKey;   // the account key `found` was read for (the data may arrive after this script loads)
  let found = new Set();
  const foundSet = () => {
    const key = storageKey();
    if (key !== foundKey) {
      const carried = foundKey ? [] : [...found];   // what was found before the account key was known stays; another account starts clean
      foundKey = key;
      if (key) found = new Set([...carried, ...readFound()]);
    }
    return found;
  };
  const saveFound = () => {
    const key = storageKey();
    if (!key) return;
    try { localStorage.setItem(key, JSON.stringify([...found])); } catch (e) { /* no storage: memory only */ }
  };
  const hasArt = (d) => !!(d && d.mapa && d.mapa.vida_total && (d.mapa.vida || []).some((item) => drawings[item.dibujo]));
  const countFound = (country) => [...foundSet()].filter((key) => key.startsWith(`${country}|`)).length;
  const countText = (d) => T("sitio.viaje.encontraste", { n: countFound(d.pais.id), m: d.mapa.vida_total });

  /** The strip under the map: the counter, and room for the balloon that does not fit on it. null for a country without art. */
  function strip(d) {
    if (!hasArt(d)) return null;
    return h("div", { class: "mv-strip" }, h("p", { class: "mv-count", "aria-live": "polite" }, countText(d)));
  }
  function discover({ d, strip: under }, name) {
    foundSet().add(`${d.pais.id}|${name}`);
    saveFound();
    const line = under && under.querySelector && under.querySelector(".mv-count");
    if (line) line.textContent = countText(d);
  }

  // ── taps ──
  let closeOpen = null;   // closes the balloon on screen
  const close = () => {
    if (closeOpen) closeOpen();
    closeOpen = null;
  };

  /** Plays the reaction of `node` from the start. */
  function react(node) {
    node.classList.remove("mv-go", "mv-hint");
    if (node.getBoundingClientRect) node.getBoundingClientRect();   // a reflow restarts the CSS animation
    node.classList.add("mv-go");
    clearTimeout(node.mvTimer);
    node.mvTimer = setTimeout(() => node.classList.remove("mv-go"), REACT_MS);
  }

  /** The box of an element in px of `host`, as [x0, y0, x1, y1]. */
  function boxIn(host, element) {
    const origin = host.getBoundingClientRect();
    const rect = element.getBoundingClientRect();
    return [rect.left - origin.left, rect.top - origin.top, rect.right - origin.left, rect.bottom - origin.top];
  }

  function balloonNode(name, fact, note) {
    const node = document.createElement("div");
    node.className = "vr-globo vr-globo-lugar mv-globo";
    node.setAttribute("role", "status");
    node.append(h("b", {}, name));
    if (fact) node.append(h("br", {}), fact);
    if (note) node.append(h("i", { class: "vr-globo-nota" }, note));
    return node;
  }

  /** Balloon next to `target` (the node tapped): outside its stage, on the map `host`, or else in the strip under it. */
  function showBalloon(host, under, target, { name, fact, note }) {
    close();
    host.querySelectorAll(".vr-globo-lugar").forEach((x) => x.remove());
    const node = balloonNode(name, fact, note);
    host.appendChild(node);
    const box = host.getBoundingClientRect();
    const stageNode = target.querySelector(".mv-stage") || target.querySelector(".v-dibujo") || target;
    const avoid = [...host.querySelectorAll(".v-corredor, .v-chips button, .v-cerca, .v-center, .v-rep")].map((x) => boxIn(host, x));
    const heightFor = (width) => {
      node.style.width = `${width}px`;
      return node.offsetHeight;
    };
    const spot = placeBalloon(boxIn(host, stageNode), { width: box.width, height: box.height }, avoid, heightFor);
    if (spot) {
      node.style.width = `${spot.width}px`;
      node.style.left = `${spot.left}px`;
      node.style.top = `${spot.top}px`;
    } else {
      node.style.width = "";
      node.classList.add("mv-below");
      (under || host).appendChild(node);
    }
    closeOpen = DS.globoUno(node);
  }

  /** A route place was tapped and it has a balloon (`info` = {dato, nota}): the same text, outside what moves. */
  function showPlace(host, under, g, info, d) {
    const name = g.getAttribute("data-nombre");
    const reacts = g.classList.contains("mv-react");
    if (reacts) react(g);
    if (reacts && d) discover({ d, strip: under }, name);
    showBalloon(host, under, g, { name, fact: info.dato, note: info.nota });
  }

  // ── one small wiggle, the first time a map is seen ──
  let hinted = false;
  function hint(host, svg) {
    if (hinted || calm() || typeof IntersectionObserver === "undefined") return;
    const nodes = [...svg.querySelectorAll(".mv-react"), ...svg.querySelectorAll(".mv-thing")];
    if (!nodes.length) return;
    const seen = new IntersectionObserver((entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      seen.disconnect();
      if (hinted) return;
      hinted = true;
      const pick = [nodes[0], nodes[Math.floor(nodes.length / 2)], nodes[nodes.length - 1]];
      new Set(pick).forEach((node) => {
        node.classList.add("mv-hint");
        setTimeout(() => node.classList.remove("mv-hint"), HINT_MS);
      });
    }, { threshold: 0.5 });
    seen.observe(host);
  }

  const closest = (event, selector) => (event.target && event.target.closest ? event.target.closest(selector) : null);

  /** The taps of the things painted on the map `host`. `under` = its strip; `d` = the trip response. */
  function wire(host, svg, under, d) {
    close();
    let pressed = null;
    const open = (node) => {
      const item = d.mapa.vida[Number(node.getAttribute("data-i"))];
      react(node);
      discover({ d, strip: under }, item.nombre);
      showBalloon(host, under, node, { name: item.nombre, fact: item.dato });
    };
    svg.addEventListener("pointerdown", (e) => { pressed = { x: e.clientX, y: e.clientY }; });
    svg.addEventListener("pointermove", (e) => {
      if (pressed && e.buttons && Math.hypot(e.clientX - pressed.x, e.clientY - pressed.y) > 6) close();   // dragging closes it
    });
    // a tap or click must not focus a drawing: some phones draw a box around whatever has focus
    svg.addEventListener("mousedown", (e) => { if (closest(e, ".mv-thing, .v-lugar")) e.preventDefault(); });
    svg.addEventListener("click", (e) => {
      const from = pressed;
      pressed = null;
      if (from && Math.hypot(e.clientX - from.x, e.clientY - from.y) > 6) return;
      const node = closest(e, ".mv-thing");
      if (!node) return;
      e.stopPropagation();
      open(node);
    });
    svg.addEventListener("keydown", (e) => {
      const node = closest(e, ".mv-thing");
      if (!node || (e.key !== "Enter" && e.key !== " ")) return;
      e.preventDefault();
      open(node);
    });
    hint(host, svg);
  }

  /** A drawing alone (the catalog of /diseno). */
  function preview(name) {
    const drawing = drawings[name];
    const [left, top, right, bottom] = drawing.stage;
    return `<svg viewBox="${left} ${top} ${right - left} ${bottom - top}" class="mv-thing" focusable="false">`
      + `<g class="mv-art">${drawing.art}</g></svg>`;
  }

  return {
    add, kit, drawings, places, things, thingsSVG, placeReaction, placeBalloon, strip, discover, wire, showPlace, react, preview, close,
  };
})();
