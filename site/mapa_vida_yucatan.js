// Yucatán's part of the tappable life of the map: the art of its `vida` and of its places that react (see mapa_vida.js for the format).
// Flat drawings, base at (0,0) going up; colors are the --viaje-* tokens of viaje_dibujos.js.
(() => {
  const { col, r, p, c, linea } = DIBUJOS;   // viaje_dibujos.js, loaded before this one

  const ellipse = (x, y, rx, ry, fill, more = "") => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${col(fill)}"${more}/>`;
  const ring = (x, y, rx, ry, stroke, more = "") => (
    `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="none" stroke="${col(stroke)}" stroke-width="1.5"${more}/>`
  );
  const group = (className, inner) => `<g class="${className}">${inner}</g>`;
  const at = (x, y, inner) => `<g transform="translate(${x} ${y})">${inner}</g>`;
  const scaled = (x, y, k, inner) => `<g transform="translate(${x} ${y}) scale(${k})">${inner}</g>`;
  const turn = (x, y, className, inner) => at(x, y, group(className, inner));
  const palm = (x, y, size = 1) => scaled(x, y, size, linea("M0 0Q3 -10 0 -20", "i8", 3)
    + linea("M0 -20Q-9 -27 -13 -17M0 -20Q9 -27 13 -17M0 -20Q-5 -32 -12 -28M0 -20Q5 -32 12 -28", "i7", 3));
  const puffs = (x, y, size = 4) => turn(x, y, "mv-fx mv-puff", c(0, 0, size, "i6"))
    + turn(x, y, "mv-fx mv-puff mv-late", c(0, 0, size - 1, "i6"));
  const splash = (x, y) => turn(x, y, "mv-fx mv-splash", linea("M-6 0L-9 -8M0 -2V-12M6 0L9 -8", "i6", 2) + c(-12, -5, 1.4, "i6")
    + c(12, -5, 1.4, "i6"));
  const person = (skirt, shirt) => p("M-4.5 0L-2 -9H2L4.5 0Z", skirt) + linea("M0 -9V-13", shirt, 4) + c(0, -16.5, 2.8, "i1")
    + linea("M-2 -12L-6 -16M2 -12L6 -16", "i1", 1.3);

  // ── extras ──
  function flamingo(bent) {
    const legs = bent ? linea("M0 0V-11M4 -11L8 -6L3 -4", "rosa", 1.4) : linea("M0 0V-11M4 0V-11", "rosa", 1.4);
    const neck = linea("M0 0Q-7 -2 -3 -8Q1 -12 -2 -14", "g8", 2.6) + c(-3, -14, 2.9, "g8")
      + linea("M-5.5 -14Q-9 -13.5 -8.5 -9.5", "i6", 2.2)
      + c(-3.4, -15, 0.8, "i8");
    return legs + p("M8 -18L15 -15L9 -12Z", "g8") + ellipse(3, -15, 8.5, 5.5, "g8") + p("M0 -17Q7 -19 11 -14Q5 -11 0 -17Z", "rosa")
      + at(-3, -15, neck);
  }
  const bee = (x, y, late) => turn(x, y, late ? "mv-p2" : "mv-p", ellipse(0, 0, 4.2, 3, "i3") + linea("M-1 -2.6V2.6M2 -2.4V2.4", "i8", 1.2)
    + ellipse(-1, -4, 2.6, 1.7, "i6") + ellipse(2.6, -4, 2.6, 1.7, "i6"));
  const cannonSmoke = (x, y) => puffs(x, y, 5) + turn(x, y, "mv-fx mv-flash", c(0, 0, 4, "i3"));

  const drawings = {
    flamingos: { size: [40, 30], rest: [-27, -32, 29, 8], stage: [-28, -56, 39, 8], art: ellipse(0, 1, 27, 7, "i5", ' opacity="0.75"')
      + group("mv-p2", scaled(9, -5, "-0.82 0.82", flamingo(false))) + group("mv-p", at(-9, 1, flamingo(false)))
      + group("mv-p2", scaled(17, 4, 0.68, flamingo(true))) },
    jaguar: { size: [40, 30], rest: [-23, -17, 23, 10], stage: [-23, -34, 23, 10], art: at(0, -2, group("mv-p",
      c(-7, -10, 3.2, "i3") + c(7, -10, 3.2, "i3") + c(-7, -10, 1.4, "i8") + c(7, -10, 1.4, "i8") + c(0, -2, 9, "i3")
        + ellipse(1, 2, 5, 3.6, "i1")
      + c(-3, -4, 1.3, "i8") + c(3.6, -4, 1.3, "i8") + p("M-1 0H3L1 2.4Z", "i8") + c(-5.5, 0, 1, "i8") + c(6.5, 0, 1, "i8")
        + c(0, -8, 1, "i8")))
      + c(-11, -3, 8, "mata") + c(11, -3, 8, "mata") + c(0, 1, 9, "mata2") + c(-18, 1, 5, "mata2") + c(18, 1, 5, "mata2") },
    hacienda: { size: [46, 36], rest: [-34, -34, 34, 8], stage: [-34, -54, 36, 8], art: at(-24, -2,
      linea("M0 0L-7 -7M0 0L-3 -11M0 0L3 -11M0 0L7 -7", "mata2", 2.5))
      + r(0, -20, 24, 22, "i4") + p("M-3 -20L12 -31L27 -20Z", "i8") + p("M8 2V-7A4 4 0 0 1 16 -7V2Z", "i8") + r(3, -15, 4, 5, "i8")
      + r(17, -15, 4, 5, "i8") + r(27, -34, 6, 36, "i2") + r(26, -36, 8, 3, "i8") + puffs(30, -40, 5)
      + at(-18, 7, group("mv-p", r(-12, -8, 13, 5, "i3") + c(-9, -2, 2.2, "i8") + c(-2, -2, 2.2, "i8") + linea("M1 -5H8", "i8", 1)
        + ellipse(13, -7, 6, 3.6, "i2") + linea("M9 -5V0M16 -5V0M17 -8L20 -12", "i2", 1.8) + c(20.5, -12.5, 2.4, "i2"))) },
    train: { size: [48, 28], rest: [-31, -17, 32, 3], stage: [-31, -32, 44, 3], art: linea("M-30 2H31", "i8", 1.4) + group("mv-p",
      r(-28, -15, 17, 13, "i7") + r(-10, -15, 17, 13, "i7") + p("M8 -2V-16H19Q29 -12 30 -2Z", "i6") + linea("M-28 -5H27", "i3", 2)
      + [-25, -19, -7, -1, 11].map((x) => r(x, -12, 4, 4, "i8")).join("")
      + [-24, -15, -6, 3, 13, 23].map((x) => c(x, 0, 2.4, "mono-ropa")).join("")) + puffs(16, -20, 5) },
    toh: { size: [26, 32], rest: [-14, -38, 14, 6], stage: [-15, -40, 15, 8], art: linea("M-12 -16Q0 -13 12 -16", "i8", 2.6)
      + c(-11, -18, 3.5, "mata2")
      + at(0, -16, ellipse(0, -8, 6, 8, "i7") + c(1, -17, 4.6, "i5") + linea("M-3 -17H4", "mono-ropa", 2.2)
        + p("M5 -18L13 -16L5 -15Z", "mono-ropa")
        + group("mv-swing", linea("M0 -2V15", "i5", 2) + ellipse(0, 18, 2.6, 4, "i5"))) },
    hammock: { size: [40, 28], rest: [-30, -40, 30, 2], stage: [-31, -40, 31, 4], art: palm(-18, 0, 1.2) + palm(18, 0, 1.2)
      + at(0, -22, group("mv-p", linea("M-17 0L-10 8M17 0L10 8", "i6", 1) + p("M-11 7Q0 16 11 7Q0 27 -11 7Z", "i4")
        + linea("M-8 13Q0 20 8 13", "i3", 2.2) + c(-6, 10, 3.4, "i1"))) },
    cochinita: { size: [34, 34], rest: [-21, -38, 21, 0], stage: [-21, -48, 21, 0], art: r(-18, -14, 36, 14, "i6") + r(-18, -9, 36, 3, "i4")
      + linea("M-17 -14V-32M17 -14V-32", "i8", 2) + p("M-21 -30L-15 -38H15L21 -30Z", "i4")
        + linea("M-11 -37L-13 -31M0 -37V-31M11 -37L13 -31", "i6", 3)
      + c(0, -23, 3.6, "i1") + linea("M0 -19V-15", "i5", 6) + ellipse(-10, -16, 5.5, 2.6, "i3") + ellipse(10, -16, 5.5, 2.6, "i3")
      + linea("M-13 -17q3 -3 6 0M7 -17q3 -3 6 0", "g8", 1.6) + turn(-10, -21, "mv-fx mv-puff", c(0, 0, 4, "i6"))
      + turn(10, -23, "mv-fx mv-puff mv-late", c(0, 0, 4, "i6")) },
    turtle: { size: [34, 30], rest: [-17, -16, 17, 16], stage: [-22, -24, 22, 16], art: ring(0, 4, 16, 11, "i6",
      ' stroke-dasharray="2 6" opacity="0.6"')
      + group("mv-p", ellipse(-8, -3, 6, 2.8, "i7", ' transform="rotate(28 -8 -3)"')
        + ellipse(8, -3, 6, 2.8, "i7", ' transform="rotate(-28 8 -3)"')
        + ellipse(-7, 8, 4, 2, "i7", ' transform="rotate(-35 -7 8)"') + ellipse(7, 8, 4, 2, "i7", ' transform="rotate(35 7 8)"')
        + ellipse(0, -11, 4, 4.8, "i7") + c(-1.8, -12, 0.9, "i8") + c(1.8, -12, 0.9, "i8") + ellipse(0, 0, 8.5, 10, "i8")
        + ellipse(0, 0, 7, 8.5, "mata") + p("M0 -5L4 -2V3L0 6L-4 3V-2Z", "i2")) + splash(0, -6) },
    whaleshark: { size: [46, 30], rest: [-30, -16, 22, 18], stage: [-30, -32, 23, 18], art: linea("M-28 14q5 -4 10 0t10 0t10 0t10 0t10 0",
      "i6", 1.3)
      + group("mv-p", p("M-20 0Q-12 -10 6 -9Q22 -8 22 0Q22 7 6 8Q-12 9 -20 0Z", "mono-ropa") + p("M-18 0L-30 -10L-26 0L-30 8Z", "mono-ropa")
        + p("M2 -8L-4 -16L10 -8Z", "mono-ropa") + linea("M6 6Q16 7 21 2", "i6", 2)
        + [[-10, -2], [-4, -5], [-2, 2], [5, -3], [8, 3], [12, -4]].map(([x, y]) => c(x, y, 1.3, "i6")).join("") + c(17, -2, 1.4, "i6"))
      + splash(0, -8) },
    pirates: { size: [40, 40], rest: [-22, -42, 22, 4], stage: [-34, -46, 34, 4], art: linea("M-22 1q5.5 -5 11 0t11 0t11 0t11 0", "i6", 1.3)
      + linea("M-7 -8V-38M9 -8V-33", "i8", 2) + p("M-14 -33H-1Q2 -25 -1 -17H-14Q-11 -25 -14 -33Z", "i6")
        + p("M3 -28H15Q18 -22 15 -16H3Q6 -22 3 -28Z", "i1")
      + p("M-7 -42H5L2 -38L5 -35H-7Z", "mono-ropa") + c(-2.5, -38.5, 1.6, "i6") + p("M-21 -10H21L14 0H-14Z", "i8")
        + linea("M-18 -7H18", "i3", 2)
      + c(-8, -3.5, 1.6, "i6") + c(0, -3.5, 1.6, "i6") + c(8, -3.5, 1.6, "i6") + cannonSmoke(-22, -8) + cannonSmoke(22, -8) },
    ceiba: { size: [38, 46], rest: [-22, -50, 22, 2], stage: [-24, -50, 24, 6], art: p("M-9 2Q-3 -2 -4 -12L-3 -28H3L4 -12Q3 -2 9 2Z", "i8")
      + linea("M-2 -24L-11 -31M2 -24L11 -31", "i8", 2.5) + c(0, -38, 11, "mata2") + c(-12, -34, 9, "mata") + c(12, -34, 9, "mata")
        + c(0, -33, 8, "mata")
      + [[-14, -28], [2, -30], [13, -27]].map(([x, y], i) => turn(x, y, i === 1 ? "mv-fx mv-leaf mv-late" : "mv-fx mv-leaf", ellipse(0, 0,
        3.4, 1.8, "mata2"))).join("") },
    melipona: { size: [28, 30], rest: [-14, -32, 14, 2], stage: [-18, -40, 18, 2], art: r(-11, -15, 22, 15, "i8")
      + ellipse(0, -15, 11, 4, "i2")
      + ellipse(0, -15, 6, 2, "i8") + c(0, -7, 2.6, "mono-ropa") + linea("M-11 -10H-5M5 -5H11", "i2", 1.2) + bee(-8, -24, false)
        + bee(8, -20, true)
      + bee(4, -28, false) },
    alux: { size: [24, 34], rest: [-13, -35, 17, 6], stage: [-13, -36, 23, 6], art: linea("M0 0V-18", "i8", 6) + c(-3, -25, 10, "mata")
      + c(5, -20, 7, "mata2")
      + at(8, -9, ellipse(0, 0, 7, 5, "mono-ropa"))
      + group("mv-fx mv-peek", c(8, -9, 6, "i2") + p("M2 -13L8 -23L14 -13Z", "i4") + p("M4 2L6 -4H11L13 2Z", "i6")
        + linea("M6 -6Q9 -4 11 -6", "i8", 0.9))
      + at(8, -10, c(-2.2, 0, 1.5, "i6") + c(2.8, 0, 1.5, "i6") + c(-2, 0, 0.7, "i8") + c(3, 0, 0.7, "i8")) + c(2, 1, 5, "mata")
        + c(12, 1, 5, "mata") },
    chicxulub: { size: [36, 48], rest: [-20, -44, 20, 10], stage: [-22, -48, 36, 24], art: ring(0, -4, 17, 12, "i8",
      ' stroke-dasharray="3 4" opacity="0.6"')
      + ring(0, -4, 9, 6, "i8", ' opacity="0.6"') + at(0, -30, c(0, 0, 5, "i4") + linea("M4 -4L14 -13", "i3", 3.5)
        + linea("M2 -6L8 -14", "i4", 2))
      + turn(0, -4, "mv-fx mv-dust", c(0, 0, 16, "i3")) + turn(0, -6, "mv-fx mv-meteor", linea("M12 -20L2 -3", "i3", 4)
        + c(0, 0, 5, "i4")) },
  };

  // ── places that react: drawn over the place drawing (its coordinates: base (0,0), about 54 wide and 51 tall) ──
  const dancers = at(-21, 7, group("mv-p", person("i6", "g8"))) + at(21, 7, group("mv-p2", person("i6", "i6") + r(-3, -21, 6, 3, "i1")));
  const bell = (x, late) => at(x, -22, group(late ? "mv-p2" : "mv-p", linea("M0 0V3", "i8", 1) + p("M-5 12Q-4 2 0 2Q4 2 5 12Z", "i1")
    + c(0, 13, 1.6, "i8")));
  const places = {
    "merida:dance": { stage: [-28, -51, 28, 10], over: dancers },
    "piramide:serpent": { stage: [-27, -52, 27, 2], over: group("mv-p", linea("M-2 -35l4 6l-4 6l4 6l-4 6l4 6l-3 6", "mata", 3.4)
      + c(-3, -2, 3.8, "mata")
      + c(-4, -3, 0.8, "i3")) },
    "convento:bells": { stage: [-27, -51, 27, 2], over: r(-14, -24, 28, 3, "i8") + bell(-7, false) + bell(7, true) },
    "templo:sunbeam": { stage: [-27, -62, 32, 2], over: at(20, -50, group("mv-p", c(0, 0, 7, "i3")
      + linea("M-11 0H-9M11 0H9M0 -11V-9M0 11V9M-8 -8L-7 -7M8 -8L7 -7M8 8L7 7", "i3", 2)))
      + group("mv-fx mv-flash", p("M16 -45L20 -41L4 -20L-6 -26Z", "i3")) },
    "faro:lighthouse_flash": { stage: [-32, -51, 32, 2], over: at(0, -36, group("mv-fx mv-flash",
      p("M6 -2L30 -12V10L6 2ZM-6 -2L-30 -12V10L-6 2Z", "i3")
      + c(0, 0, 7, "i3"))) },
    "pueblo:hammock_swing": { stage: [-27, -51, 27, 4], over: linea("M-19 0V-18M19 0V-18", "i8", 2.4)
      + at(0, -17, group("mv-p", linea("M-19 0L-11 7M19 0L11 7", "i8", 1)
      + p("M-12 6Q0 15 12 6Q0 25 -12 6Z", "i4") + c(-6, 8, 3.2, "i1"))) },
    "pueblo:well_splash": { stage: [-27, -51, 32, 4], over: r(9, -8, 14, 9, "i2") + linea("M10 -8V-19M22 -8V-19", "i8", 1.6)
      + p("M7 -18L16 -25L25 -18Z", "i4")
      + ellipse(16, -8, 7, 2.2, "i5") + splash(16, -10) },
    "uxmal:glow": { stage: [-32, -60, 32, 6], over: group("mv-fx mv-flash", ellipse(0, -24, 30, 32, "i3", ' opacity="0.35"')
      + [[-24, -36], [23, -42], [-14, -52], [18, -12]].map(([x, y]) => at(x, y,
        p("M0 -5L1.4 -1.4L5 0L1.4 1.4L0 5L-1.4 1.4L-5 0L-1.4 -1.4Z", "i3"))).join("")) },
    "baluarte:cannon_smoke": { stage: [-27, -54, 40, 2], over: linea("M14 -20L27 -24", "mono-ropa", 5) + cannonSmoke(29, -26) },
    "cenote:dive": { stage: [-27, -51, 27, 6], over: at(-14, -20, group("mv-p", c(0, -7.5, 3.2, "i1")
      + linea("M0 -4V2M0 -2L-4 1M0 -2L4 -5M0 2L-2.5 6M0 2L2.5 6", "i1", 2.2)
      + linea("M0 -3.5V1", "i4", 4.4))) + splash(3, -6) },
    "playa:splash": { stage: [-27, -51, 34, 4], over: splash(17, -4) + turn(17, -1, "mv-fx mv-splash mv-late", ring(0, 0, 10, 3, "i5")) },
    "laguna:colors": { stage: [-28, -51, 28, 4], over: ["i5", "i7", "mar2", "i3", "rosa"].map((color, i) => turn(-18
      + i * 9, -6, "mv-fx mv-wave" + (i % 2 ? " mv-late" : ""),
      ellipse(0, 0, 6, 6.5, color, ' opacity="0.85"'))).join("") },
  };

  MAPA_VIDA.add({ drawings, places });
})();
