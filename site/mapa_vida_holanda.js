// Holland's part of the tappable life of the map: the art of its `vida` and of its places that react (see mapa_vida.js for the format).
// Flat drawings, base at (0,0) going up; colors are the --viaje-* tokens of viaje_dibujos.js.
(() => {
  const { col, r, p, c, linea, ellipse, ring, group, at, scaled, turn, puffs, splash } = MAPA_VIDA.kit();

  // ── pieces used by more than one drawing ──
  const circle = (x, y, radius, stroke, width = 2) => (
    `<circle cx="${x}" cy="${y}" r="${radius}" fill="none" stroke="${col(stroke)}" stroke-width="${width}"/>`
  );
  const waves = (y, half) => linea(`M${-half} ${y}q4 -3 8 0` + "t8 0".repeat(Math.round(half / 4) - 1), "i5", 1.6);
  const tulipHead = (color) => p("M-4.5 0Q-5 -9 -2.5 -9L0 -6L2.5 -9Q5 -9 4.5 0Q0 4 -4.5 0Z", color);
  const openTulip = (color) => p("M0 2Q-9 -1 -8 -10L-3 -5L0 -11L3 -5L8 -10Q9 -1 0 2Z", color) + c(0, -2, 1.6, "i3");

  /** A bicycle of about 34 x 22 whose spokes turn. */
  function bicycle() {
    const spokes = (x) => turn(x, -8, "mv-spin", linea("M-6 0H6M0 -6V6", "i6", 0.9));
    const wheel = (x) => circle(x, -8, 7.5, "i6") + spokes(x);
    return wheel(-10) + wheel(10) + linea("M-10 -8L-4 -18H7L0 -8ZM-4 -18L0 -8M10 -8L6 -21H10M-6 -20H-2", "i4", 2);
  }
  const passingBoat = (y) => turn(0, y, "mv-fx mv-pass", p("M-11 -5H11L7 1H-8Z", "i4") + r(-4, -11, 8, 6, "i6") + r(-2, -9, 3, 2.5, "i5")
    + linea("M-14 2h-5", "i6", 1.4));
  const cheese = (x, y, radius = 5) => c(x, y, radius, "i4") + c(x - radius / 3, y - radius / 3, radius / 4, "i6");
  const rollingCheese = (x, y, late) => turn(x, y, `mv-fx mv-roll${late ? " mv-late" : ""}`, c(0, 0, 5, "i3") + linea("M-5 0H5", "i4", 2));
  const sheep = (x, y, className) => at(x, y, group(className, linea("M-4 -2V3M4 -2V3", "g10", 1.8) + ellipse(0, -5, 8, 5.5, "i6")
    + c(-4, -8, 3.4, "i6") + c(2, -9, 3.6, "i6") + ellipse(8, -8, 3.2, 3.8, "g10") + c(9, -9, 0.7, "i6")));
  const clog = (x, y, className) => at(x, y, group(className, p("M-11 0Q-13 -9 -4 -10H0Q2 -5 8 -6Q12 -7 13 -11Q17 0 6 0Z", "i3")
    + ellipse(-5, -9, 4.5, 1.8, "i8") + linea("M2 -4Q6 -2 10 -4", "i4", 1.8)));
  const bell = (x, y, className) => at(x, y, group(className, linea("M0 0V3", "i8", 1) + p("M-6 13Q-5 2 0 2Q5 2 6 13Z", "i3")
    + c(0, 14, 1.8, "i8")));
  /** A windmill's four sails around (0,0), `size` = half their diagonal reach. */
  function sails(size) {
    const sail = `M0 0L${size} ${-size}M${size * 0.35} ${-size * 0.65}L${size * 0.65} ${-size * 0.35}`;
    return [0, 90, 180, 270].map((angle) => (
      `<g transform="rotate(${angle})">${p(`M2 -2L${size} ${-size}L${size + 4} ${-size + 5}L7 1Z`, "i6")}${linea(sail, "i8", 2)}</g>`
    )).join("") + c(0, 0, 3, "i4");
  }

  // ── extras ──
  const drawings = {
    cow: { size: [34, 28], rest: [-20, -27, 19, 1], stage: [-22, -46, 20, 2], art: group("mv-p",
      linea("M-6 -7V0M0 -6V0M9 -6V0M14 -7V0", "i6", 2.6) + linea("M15 -15Q20 -13 18 -5", "i6", 1.6)
      + ellipse(4, -12, 13, 8, "i6") + p("M-1 -19Q7 -19 6 -13Q1 -9 -2 -13Z", "g10") + p("M10 -15Q17 -14 15 -8Q9 -7 10 -15Z", "g10")
      + linea("M-15 -23L-17 -27M-7 -23L-5 -27", "i1", 2) + ellipse(-11, -18, 6.5, 7, "i6") + ellipse(-14, -21, 2.8, 3.4, "g10")
      + ellipse(-11, -13, 5.5, 3.6, "rosa") + c(-13, -13, 0.9, "g10") + c(-9, -13, 0.9, "g10") + c(-9, -20, 1.2, "g10")
      + c(-14, -20, 1, "i6")) + turn(-17, -28, "mv-fx mv-flash", linea("M-1 -1L-4 -6M3 -3V-9M-4 2L-9 0", "i6", 1.8)) },
    tulips: { size: [40, 30], rest: [-22, -29, 22, 3], stage: [-24, -36, 24, 5], art: ellipse(0, 0, 21, 4, "i8")
      + [[-15, 14, "i4"], [-7.5, 20, "i3"], [0, 15, "rosa"], [7.5, 21, "i4"], [15, 13, "g7"]].map(([x, height, color], i) => (
        linea(`M${x} 0V-${height}M${x} -4q-4 -1 -4 -7`, "i7", 2) + turn(x, -height, i % 2 ? "mv-p mv-late" : "mv-p", tulipHead(color))
      )).join("") },
    bike: { size: [32, 30], rest: [-19, -26, 19, 1], stage: [-30, -28, 34, 2], art: group("mv-p", bicycle()
      + r(8, -26, 8, 5, "i2") + c(10, -27, 2.2, "rosa") + c(14, -27, 2.2, "i3")) },
    houseboat: { size: [38, 28], rest: [-22, -29, 22, 4], stage: [-35, -30, 35, 10], art: p("M-20 -8H20L16 1H-17Z", "i8")
      + r(-15, -21, 27, 13, "i5") + p("M-18 -21L-13 -27H10L15 -21Z", "i4") + r(-11, -18, 6, 6, "i6") + r(-2, -18, 6, 6, "i6")
      + r(6, -17, 4, 9, "i8") + c(16, -11, 3, "mata2") + waves(3, 20) + passingBoat(6) },
    cheese_market: { size: [34, 32], rest: [-18, -35, 18, 1], stage: [-20, -38, 40, 2], art: linea("M-15 -12V-28M15 -12V-28", "i8", 2)
      + p("M-18 -27L-13 -35H13L18 -27Z", "i6") + p("M-18 -27L-13 -35H-7L-9 -27ZM0 -27L0 -35H7L9 -27Z", "i4")
      + r(-17, -11, 34, 4, "i1") + linea("M-14 -7V0M14 -7V0", "i8", 2.4) + [-10, 0, 10].map((x) => cheese(x, -16)).join("")
      + cheese(-5, -23) + cheese(5, -23) + rollingCheese(12, -5) },
    clogs: { size: [30, 24], rest: [-19, -19, 19, 1], stage: [-22, -26, 22, 3], art: clog(5, -6, "mv-p2") + clog(-6, 0, "mv-p") },
    heron: { size: [26, 36], rest: [-15, -39, 15, 3], stage: [-18, -63, 26, 5], art: ring(0, 0, 11, 3, "i5") + group("mv-p",
      linea("M-1 -13V0M3 -13L7 -8L3 -5", "i3", 1.6) + p("M8 -19L16 -13L6 -12Z", "g0") + ellipse(2, -17, 9, 6.5, "g0")
      + linea("M-4 -19Q-11 -23 -5 -28Q0 -32 -5 -34", "i6", 3.4) + c(-6, -34, 3.6, "i6") + p("M-9 -35L-17 -31L-8 -32Z", "i3")
      + linea("M-7 -36Q-1 -38 4 -34", "g10", 1.6) + c(-7, -34.5, 0.8, "g10")
      + turn(0, -19, "mv-swing", p("M-2 -1Q8 -4 14 5Q5 6 -2 -1Z", "mono-ropa"))) },
    stroopwafel: { size: [34, 34], rest: [-19, -38, 19, 1], stage: [-20, -52, 20, 2], art: linea("M-15 -13V-24M15 -13V-24", "i8", 2)
      + r(-17, -13, 34, 13, "i4") + r(-17, -13, 34, 3, "i1") + c(0, -27, 11, "i3") + circle(0, -27, 11, "i2", 2)
      + linea("M-8 -31L4 -19M-4 -35L8 -23M8 -31L-4 -19M4 -35L-8 -23", "i8", 1.2) + puffs(-9, -38, 4) + puffs(9, -36, 4) },
    dike_sheep: { size: [40, 28], rest: [-23, -24, 23, 3], stage: [-23, -44, 23, 5], art: p("M-22 1L-13 -9H13L22 1Z", "mata2")
      + waves(3, 20) + sheep(-10, -11, "mv-p") + sheep(9, -9, "mv-p2") },
    skutsje: { size: [38, 40], rest: [-21, -42, 22, 4], stage: [-24, -44, 38, 8], art: waves(3, 20) + group("mv-sail",
      linea("M-1 -9V-40", "i8", 2) + p("M1 -37L17 -31L18 -11H1Z", "i1") + linea("M1 -37L17 -31M1 -11H18", "i8", 1.8)
      + p("M-3 -35L-17 -11H-3Z", "i6") + p("M-1 -41L9 -38L-1 -36Z", "i4")
      + p("M-20 -10Q-18 0 -9 0H13Q20 -1 21 -11Q10 -7 -20 -10Z", "i8") + linea("M-15 -5H16", "i3", 1.8)
      + ellipse(5, -4, 3, 6, "i2")) + splash(-16, 0) },
    greenhouse: { size: [40, 30], rest: [-22, -26, 22, 1], stage: [-27, -38, 27, 4], art: [-20, 0].map((x) => at(x, 0,
      p("M0 0V-16L10 -25L20 -16V0Z", "i5") + [6, 14].map((plant) => c(plant, -3, 3.5, "mata2")).join("")
      + linea("M0 0V-16L10 -25L20 -16V0ZM10 -25V0M0 -11H20", "i6", 1.4))).join("")
      + group("mv-fx mv-flash", ellipse(0, -13, 25, 17, "i3", ' opacity="0.65"')
        + linea("M0 -29V-36M-17 -25L-22 -31M17 -25L22 -31", "i3", 2.2)) },
    barrier: { size: [46, 30], rest: [-30, -23, 30, 5], stage: [-31, -30, 31, 9], art: r(-27, -6, 54, 10, "mar2") + waves(2, 24)
      + group("mv-shut", p("M-28 -10L-9 -15V-1L-28 -6Z", "i6") + linea("M-27 -8H-9M-18 -12L-14 -4L-10 -12", "i2", 1.2)
        + r(-11, -18, 4, 19, "i6"))
      + group("mv-shutb", p("M28 -10L9 -15V-1L28 -6Z", "i6") + linea("M27 -8H9M18 -12L14 -4L10 -12", "i2", 1.2)
        + r(7, -18, 4, 19, "i6"))
      + [-28, 28].map((x) => p(`M${x - 4} 2L${x} -20L${x + 4} 2Z`, "i4")).join("") + splash(0, -3) },
    dike_boy: { size: [28, 34], rest: [-17, -25, 17, 3], stage: [-23, -30, 18, 6], art: p("M-16 1L-11 -20H1L6 1Z", "mata")
      + linea("M-11 -20H1", "mata2", 2.5) + waves(2, 16) + at(10, 0, group("mv-p", linea("M-2 0V-5M2 0V-5", "i8", 2)
        + p("M-4 -4L-2 -13H2L4 -4Z", "i5") + linea("M-1 -11L-7 -10", "i1", 1.8) + c(0, -16, 3.4, "i1")
        + p("M-4 -17Q0 -23 4 -17Z", "i4")))
      + c(1, -10, 1.3, "g10") + turn(1, -10, "mv-fx mv-gush", linea("M0 0Q-9 -5 -17 7M0 1Q-6 0 -9 9", "i6", 2.6)
        + c(-18, 2, 1.8, "i5") + c(-13, -6, 1.5, "i5")) },
    kabouter: { size: [24, 32], rest: [-14, -26, 14, 3], stage: [-15, -34, 16, 4], art: group("mv-fx mv-peek",
      p("M1 -16L7 -33L13 -16Z", "i4") + c(7, -14, 4.6, "i1") + p("M2 -13Q7 -1 12 -13Q7 -10 2 -13Z", "i6")
      + c(5.5, -15, 0.8, "g10") + c(9, -15, 0.8, "g10") + c(7.2, -12.8, 1.3, "rosa") + p("M2 0L3 -10H11L12 0Z", "i5"))
      + r(-7, -11, 6, 11, "i1") + p("M-14 -9Q-13 -20 -4 -20Q5 -20 6 -9Z", "i4") + c(-9, -13, 1.8, "i6") + c(-2, -16, 1.5, "i6")
      + c(1, -12, 1.2, "i6") + c(9, 0, 5, "mata") + c(3, 1, 3.5, "mata2") },
  };

  // ── places that react: drawn over the place drawing (its coordinates: base (0,0), about 54 wide and 51 tall) ──
  const tulipBloom = [[-11, 22, "i4"], [0, 27, "i3"], [11, 20, "i4"]].map(([x, height, color]) => (
    turn(x, -height - 2, "mv-p", openTulip(color))
  )).join("");
  /** A plate that gets painted in blue (Delft). */
  const painting = at(15, -34, c(0, 0, 11, "i6") + circle(0, 0, 8.5, "i5", 1.2)
    + turn(0, 0, "mv-fx mv-dab", c(0, 0, 2.6, "i5"))
    + turn(0, 0, "mv-fx mv-dab mv-late", [[0, -5], [5, 0], [0, 5], [-5, 0]].map(([x, y]) => c(x, y, 2.2, "i5")).join(""))
    + turn(7, 8, "mv-p", linea("M0 0L9 9", "i8", 2.6) + p("M-3 -3L2 0L0 2Z", "i5")));
  const boatOnCanal = r(-25, -1, 50, 7, "i5") + passingBoat(2);
  const places = {
    "binnenhof:bells": { stage: [-27, -52, 27, 2], over: r(-15, -49, 30, 3, "i8") + bell(-8, -47, "mv-p") + bell(8, -47, "mv-p2") },
    "torre:bells": { stage: [-27, -52, 27, 2], over: linea("M-16 -38H16", "i8", 2.6) + bell(-14, -38, "mv-p") + bell(14, -38, "mv-p2") },
    "pueblo:boat_pass": { stage: [-35, -51, 35, 8], over: boatOnCanal },
    "canal:boat_pass": { stage: [-35, -51, 35, 8], over: boatOnCanal },
    "tulipanes:bloom": { stage: [-27, -52, 27, 2], over: tulipBloom },
    "torre:paint": { stage: [-27, -52, 30, 2], over: painting },
    "pueblo:paint": { stage: [-27, -52, 30, 2], over: painting },
    "puente:bridge_lift": { stage: [-27, -51, 27, 4], over: r(-12, -14, 24, 14, "mar2") + waves(-3, 12)
      + turn(-12, -11, "mv-p", r(0, -3, 12, 5, "i4")) + turn(12, -11, "mv-p2", r(-12, -3, 12, 5, "i4")) },
    "molino:blades_spin": { stage: [-31, -55, 31, 8], over: turn(0, -24, "mv-p", sails(17)) },
    "puente:blades_spin": { stage: [-33, -51, 27, 4], over: p("M-23 -13L-21 -30H-13L-11 -13Z", "i1")
      + p("M-22 -30L-17 -36L-12 -30Z", "i4") + turn(-17, -30, "mv-p", sails(11)) },
    "barca:punt": { stage: [-35, -51, 35, 9], over: at(-6, 4, group("mv-p", p("M-15 -4H15L11 2H-11Z", "i3")
      + linea("M-2 -4V-13", "i5", 4) + c(-2, -16, 2.8, "i1") + linea("M-12 4L4 -22", "i8", 1.8) + linea("M-2 -12L-6 -10", "i1", 1.6)))
      + waves(7, 24) },
    "pueblo:bulb_light": { stage: [-27, -62, 27, 2], over: at(0, -39, group("mv-fx mv-flash", c(0, 0, 14, "i3")
      + linea("M-21 0H-16M16 0H21M0 -21V-16M-15 -15L-11 -11M15 -15L11 -11", "i3", 2.4)) + c(0, 0, 8, "i6") + r(-3.5, 7, 7, 6, "i2")
      + linea("M-3 3L-1 -2L1 2L3 -3", "i8", 1.2) + turn(0, 0, "mv-fx mv-flash", c(0, 0, 8, "i3"))) },
    "puente:coins": { stage: [-27, -56, 27, 2], over: [[-12, -18, ""], [0, -24, " mv-late"], [11, -20, ""]].map(([x, y, late]) => (
      turn(x, y, `mv-fx mv-coin${late}`, c(0, 0, 5.5, "i3") + circle(0, 0, 3, "i8", 1.2))
    )).join("") },
    "torre:bike_ride": { stage: [-37, -51, 37, 4], over: turn(0, 1, "mv-fx mv-pass", scaled(0, 0, 0.7, bicycle())) },
    "torre:skate": { stage: [-27, -51, 27, 9], over: ellipse(0, 2, 24, 6, "i6") + linea("M-16 3q8 3 16 0", "i5", 1.2)
      + at(0, 2, group("mv-p", linea("M-1 -8L-5 0M1 -8L6 -2", "g10", 2) + linea("M0 -8L2 -15", "i4", 4.5) + c(3, -18, 2.8, "i1")
        + linea("M2 -13L-5 -12M2 -13L8 -15", "i1", 1.4) + linea("M-8 1H-2M4 -1L9 -3", "mono-ropa", 1.4))) },
    "dique:splash": { stage: [-30, -51, 30, 4], over: splash(-15, -5) + splash(14, -6) + turn(-1, -3, "mv-fx mv-splash mv-late",
      ring(0, 0, 14, 4, "i6")) },
    "pueblo:cheese_roll": { stage: [-27, -51, 42, 6], over: rollingCheese(-18, -2) + rollingCheese(-4, -1, true) },
  };

  MAPA_VIDA.add({ drawings, places });
})();
