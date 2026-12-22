// The Camino Primitivo's part of the tappable life of the map: the art of its `vida` and of its places that react (see mapa_vida.js for the
// format). Flat drawings, base at (0,0) going up; colors are the --viaje-* tokens of viaje_dibujos.js. `torre:bells` and
// `faro:lighthouse_flash` are drawn by the other countries.
(() => {
  const { col, r, p, c, linea, ellipse, ring, group, at, scaled, turn, puffs, splash } = MAPA_VIDA.kit();

  // ── pieces used by more than one drawing ──
  /** A small person standing at (0,0). */
  const person = (skirt, shirt) => p("M-4.5 0L-2 -9H2L4.5 0Z", skirt) + linea("M0 -9V-13", shirt, 4) + c(0, -16.5, 2.8, "i1");
  /** Someone pouring cider from high up: the bottle in the raised hand, the glass held low. */
  const pourer = () => person("g10", "i6") + linea("M0 -12L6 -20L8 -26", "i1", 1.6) + linea("M0 -11L-7 -8", "i1", 1.6)
    + r(-10, -10, 4, 5, "i5") + turn(8, -28, "mv-p", p("M-2 -8H2V-3L3 0V7H-3V0L-2 -3Z", "mata2") + r(-3, 1, 6, 3, "i6"))
    + turn(1, -25, "mv-fx mv-pour", linea("M0 0Q-8 3 -9 15", "i3", 2.2) + c(-12, 15, 1.3, "i3") + c(-6, 16, 1.3, "i3"));
  /** Two door leaves hinged at both sides of (0,0), `w` wide each and `tall`, over a dark opening with something inside. */
  const doors = (w, tall, inside) => r(-w, -tall, 2 * w, tall, "i8") + inside
    + turn(-w, 0, "mv-door", r(0, -tall, w, tall, "i2") + c(w - 1.6, -tall / 2, 0.8, "i8"))
    + turn(w, 0, "mv-door", r(-w, -tall, w, tall, "i2") + c(1.6 - w, -tall / 2, 0.8, "i8"));
  const corn = (x, y) => ellipse(x, y, 1.6, 3.6, "i3") + linea(`M${x} ${y + 3}l-2 -3`, "i7", 1.2);
  const cheese = (x, y, late) => turn(x, y, `mv-fx mv-roll${late ? " mv-late" : ""}`, c(0, 0, 5.5, "i3") + linea("M-5.5 0H5.5", "i1", 1.6)
    + c(-2, -2.6, 1.1, "i6"));
  const bell = (x, y, className) => at(x, y, group(className, linea("M0 0V3", "i8", 1) + p("M-5 12Q-4 2 0 2Q4 2 5 12Z", "i3")
    + c(0, 13, 1.6, "i8")));
  const note = (x, y, late) => turn(x, y, `mv-fx mv-puff${late ? " mv-late" : ""}`, ellipse(0, 0, 2.4, 1.8, "i8")
    + linea("M2 0V-8L6 -6", "i8", 1.2));

  function pony(className) {
    return group(className, linea("M-8 -7L-9 0M-4 -7L-3 0M5 -7L4 0M9 -7L11 0", "i8", 2.2) + linea("M-10 -13Q-16 -11 -14 -4", "g10", 3)
      + ellipse(0, -11, 11, 6, "i8") + p("M5 -14L10 -23L14 -21L11 -10Z", "i8") + ellipse(14, -20, 4.8, 3.4, "i8")
      + p("M9 -23L10 -27L12 -23Z", "i8") + linea("M9 -23Q4 -19 4 -14", "g10", 3) + c(15, -21, 0.8, "i6"));
  }

  // ── extras ──
  const drawings = {
    meiga: { size: [34, 44], rest: [-20, -38, 18, 2], stage: [-22, -66, 28, 4], art: group("mv-p", '<g opacity="0.75">'
      + linea("M-15 -8L13 -16", "i8", 2.2) + p("M-12 -9L-21 -11L-19 -2L-11 -6Z", "i2") + p("M-7 -10L0 -27L8 -15Z", "g10")
      + c(1, -27, 3.6, "i7") + linea("M4 -27l3 1.6", "i7", 1.6) + p("M-6 -29L8 -29L6 -31H3L-3 -39L-2 -31Z", "g10")
      + linea("M2 -21L9 -16", "g10", 2) + "</g>") },
    trasgu: { size: [24, 32], rest: [-14, -22, 14, 3], stage: [-15, -36, 16, 4], art: group("mv-fx mv-peek",
      p("M-6 -20Q-2 -35 9 -30Q4 -28 6 -20Z", "i4") + c(0, -17, 5, "i1") + p("M-5 -18L-11 -21L-5 -14ZM5 -18L11 -21L5 -14Z", "i1")
      + c(-2, -18, 0.8, "g10") + c(2, -18, 0.8, "g10") + linea("M-2.6 -15Q0 -13 2.6 -15", "g10", 0.9)
      + linea("M8 -9L12 -16", "i1", 2) + c(12.5, -18, 3, "i1") + c(12.5, -18, 1.2, "i8")) + c(-7, -6, 7, "mata") + c(7, -6, 7, "mata")
      + c(0, -9, 8, "mata2") + c(-2.4, -10, 0.9, "i6") + c(2.4, -10, 0.9, "i6") },
    horreo: { size: [38, 34], rest: [-20, -35, 20, 1], stage: [-21, -37, 21, 3], art: [-13, 10].map((x) => r(x, -7, 3, 7, "i2")
      + r(x - 1.5, -9, 6, 2.5, "i1")).join("") + r(-17, -23, 34, 14, "i3")
      + linea("M-13 -22V-10M-9 -22V-10M9 -22V-10M13 -22V-10", "i8", 1.4)
      + at(0, -9, doors(6, 13, corn(-2.5, -6) + corn(2.5, -7))) + p("M-20 -23L0 -34L20 -23Z", "i4") + r(-1, -39, 2, 6, "i1")
      + r(-3, -37, 6, 2, "i1") },
    bell_cow: { size: [34, 30], rest: [-20, -29, 19, 1], stage: [-23, -30, 20, 4], art: linea("M-6 -7V0M0 -6V0M9 -6V0M14 -7V0", "i2", 2.8)
      + linea("M15 -15Q20 -12 18 -4", "i2", 1.8) + ellipse(4, -12, 13, 8, "i1") + linea("M-15 -23Q-20 -24 -19 -29M-7 -23Q-2 -24 -3 -29",
      "i6", 2) + ellipse(-11, -18, 6.5, 7, "i1") + ellipse(-18, -20, 3, 1.8, "i2") + ellipse(-4, -20, 3, 1.8, "i2")
      + ellipse(-11, -13, 5, 3.4, "i6") + c(-13, -13, 0.8, "i8") + c(-9, -13, 0.8, "i8") + c(-13.5, -20, 1.1, "g10")
      + c(-8.5, -20, 1.1, "g10") + turn(-7, -10, "mv-p", linea("M0 -1V2", "i8", 1.4) + p("M-4.5 10Q-4 2 0 2Q4 2 4.5 10Z", "i3")
      + c(0, 10.5, 1.4, "i8")) },
    arrow: { size: [28, 32], rest: [-14, -31, 14, 2], stage: [-18, -40, 18, 3], art: ellipse(0, 0, 13, 2.6, "mata")
      + p("M-9 0V-24Q0 -33 9 -24V0Z", "i2") + r(-9, -3, 18, 3, "i1") + group("mv-fx mv-flash", c(0, -16, 16, "i6"))
      + r(-7, -22, 14, 13, "i5") + p("M-6 -18H0V-21.5L6.5 -15.5L0 -9.5V-13H-6Z", "i3") },
    pilgrim: { size: [30, 32], rest: [-14, -31, 15, 1], stage: [-16, -33, 30, 3], art: group("mv-p",
      linea("M-3 -8L-6 0M2 -8L5 0", "g10", 2.6) + ellipse(-8, -15, 4.5, 6, "i4") + p("M-7 -6L-3 -20H4L7 -6Z", "i8")
      + c(1, -13, 2.2, "i6") + linea("M10 -28L12 0", "i2", 2) + c(10.4, -23, 2.6, "i3") + linea("M2 -17L10 -15", "i1", 1.8)
      + c(1, -23, 4.2, "i1") + c(2.6, -23.5, 0.8, "g10") + ellipse(1, -26.5, 9, 2, "i2") + p("M-4 -27Q1 -35 6 -27Z", "i2"))
      + puffs(-12, -3, 3.4) },
    chestnut: { size: [38, 42], rest: [-21, -46, 21, 2], stage: [-23, -47, 23, 6], art: p("M-8 2Q-3 -2 -4 -10L-3 -22H3L4 -10Q3 -2 8 2Z",
      "i8") + c(0, -34, 12, "mata2") + c(-11, -28, 9.5, "mata") + c(11, -28, 9.5, "mata") + c(-3, -23, 8, "mata")
      + [[-11, -30], [3, -38], [12, -24], [0, -25]].map(([x, y]) => c(x, y, 3, "i2") + c(x, y + 0.6, 1.4, "i8")).join("")
      + [[-13, -24], [2, -27], [13, -22]].map(([x, y], i) => turn(x, y, i === 1 ? "mv-fx mv-leaf mv-late" : "mv-fx mv-leaf",
        ellipse(0, 0, 3.6, 1.8, "i3"))).join("") },
    queimada: { size: [30, 34], rest: [-17, -30, 17, 2], stage: [-19, -44, 19, 3], art: ellipse(0, 0, 14, 3, "i8", ' opacity="0.35"')
      + p("M-15 -15Q-13 0 0 0Q13 0 15 -15Z", "i2") + linea("M-12 -9Q0 -4 12 -9", "i4", 1.8) + ellipse(0, -15, 15, 3.6, "i1")
      + ellipse(0, -15, 11.5, 2.4, "i8") + p("M-4 -15Q-6 -20 -1 -24Q-1 -20 3 -19Q6 -17 3 -15Z", "i5")
      + turn(0, -15, "mv-fx mv-flame", p("M-11 0Q-15 -9 -7 -17Q-7 -10 -3 -10Q-6 -20 2 -28Q2 -18 6 -15Q8 -17 8 -21Q16 -9 10 0Z", "i5")
      + p("M-5 0Q-7 -6 0 -14Q0 -8 4 -7Q7 -3 4 0Z", "i3")) },
    cruceiro: { size: [24, 40], rest: [-12, -40, 12, 1], stage: [-20, -50, 20, 3], art: group("mv-fx mv-flash", c(0, -32, 14, "i3"))
      + r(-11, -4, 22, 4, "i1") + r(-7, -8, 14, 4, "i2") + r(-2.5, -28, 5, 20, "i1") + r(-4, -30, 8, 3, "i2") + r(-2, -40, 4, 10, "i2")
      + r(-8, -37, 16, 3.6, "i2") },
    cider: { size: [30, 40], rest: [-13, -37, 14, 1], stage: [-20, -40, 17, 3], art: pourer() },
    hospital: { size: [42, 32], rest: [-23, -28, 23, 3], stage: [-34, -32, 34, 5], art: p("M-23 3Q-8 -8 4 -3Q14 -8 23 3Z", "mata")
      + p("M-18 -1V-24L-14 -27L-12 -21L-8 -23V-14L-4 -12V-1Z", "i2") + p("M3 -2V-13L8 -12V-20L13 -23V-17L18 -18V-1Z", "i2")
      + p("M-14 -2V-9A3 3 0 0 1 -8 -9V-2Z", "i8") + r(9, -10, 4, 5, "i8") + r(-3, -5, 5, 4, "i1")
      + [[-10, -16, ""], [9, -8, " mv-late"], [-3, -3, ""]].map(([x, y, late]) => turn(x, y, `mv-fx mv-fog${late}`,
        ellipse(0, 0, 15, 5, "i6") + ellipse(6, -3, 8, 4, "i6"))).join("") },
    asturcon: { size: [42, 32], rest: [-23, -28, 23, 2], stage: [-24, -36, 34, 3], art: at(8, -5, scaled(0, 0, 0.8, pony("mv-p2")))
      + at(-6, 0, pony("mv-p")) + puffs(-19, -3, 4) },
    wolf: { size: [30, 30], rest: [-15, -29, 15, 1], stage: [-17, -40, 26, 3], art: linea("M-7 -3Q-16 -1 -14 -11", "g10", 4)
      + p("M-9 0Q-11 -14 0 -18L7 -13L6 0Z", "mono-ropa") + linea("M3 -9V0M7 -9V0", "g10", 2.4) + turn(3, -16, "mv-p",
      p("M-5 3L-4 -6L-3 -13L1 -7Q5 -8 7 -5L14 -2L12 1L4 3Z", "mono-ropa") + c(4, -3.5, 1, "i3") + c(14, -2, 1.3, "g10"))
      + [[14, -27, ""], [18, -20, " mv-late"]].map(([x, y, late]) => turn(x, y, `mv-fx mv-puff${late}`,
        linea("M0 -4Q4 0 0 4M4 -6Q10 0 4 6", "i8", 1.3))).join("") },
  };

  // ── places that react: drawn over the place drawing (its coordinates: base (0,0), about 54 wide and 51 tall) ──
  /** The big censer of the cathedral, swinging from the top. */
  const censer = p("M-13 0V-28Q0 -46 13 -28V0Z", "i8") + turn(0, -40, "mv-p", linea("M0 0V22", "i6", 1.4)
    + p("M-6 26Q0 17 6 26Z", "i3") + p("M-7 27H7Q6 35 0 35Q-6 35 -7 27Z", "i3") + r(-4, 35, 8, 2.5, "i2")
    + puffs(-6, 24, 3.6) + puffs(6, 22, 3.6));
  /** A bagpiper and their notes. */
  const piper = at(-20, 7, group("mv-p", person("g10", "i4") + p("M-5 -20Q0 -25 5 -20Z", "g10") + ellipse(5, -10, 5, 4, "i5")
    + linea("M4 -13L1 -23M7 -12L11 -21", "i8", 1.8) + linea("M5 -8L2 0", "i8", 1.8))) + note(-8, -18) + note(2, -26, true);
  const pot = at(16, 6, p("M-10 -10Q-9 1 0 1Q9 1 10 -10Z", "i2") + ellipse(0, -10, 10, 2.8, "i8")
    + linea("M-4 -11Q-8 -17 -3 -16M0 -11Q0 -20 4 -17M4 -11Q9 -14 7 -18", "rosa", 2.4) + puffs(-4, -18, 4) + puffs(5, -20, 4));
  const places = {
    "catedral:botafumeiro": { stage: [-27, -52, 27, 2], over: censer },
    "catedral:bottle_pour": { stage: [-32, -51, 27, 9], over: at(-18, 7, pourer()) },
    "horreo:open_doors": { stage: [-27, -51, 27, 2], over: at(0, -7, doors(8, 11, corn(-3.5, -5) + corn(1, -6) + corn(5, -5))) },
    "horreo:cheese_roll": { stage: [-27, -51, 40, 7], over: cheese(-18, -2) + cheese(-3, 0, true) },
    "iglesia:bells": { stage: [-27, -51, 27, 2], over: linea("M-18 -38H4", "i8", 2.6) + bell(-13, -37, "mv-p") + bell(-2, -37, "mv-p2") },
    "muralla:wall_walk": { stage: [-27, -51, 27, 2], over: at(-18, -18, group("mv-p", person("i4", "i5") + r(-4, -22, 8, 2, "i8")
      + linea("M5 -14L7 0", "i8", 1.4))) },
    "presa:water_gush": { stage: [-30, -51, 30, 9], over: [-9, 9].map((x) => turn(x, -18, "mv-fx mv-gush",
      p("M-3 0H3L8 19H-8Z", "i5") + linea("M-1 2L-3 17M2 2L4 17", "i6", 1.4))).join("") + splash(-12, 3) + splash(12, 3) },
    "pueblo:dance": { stage: [-30, -51, 27, 10], over: piper },
    "pueblo:steam": { stage: [-27, -51, 30, 8], over: pot },
    "pueblo:splash": { stage: [-30, -51, 30, 9], over: linea("M-24 5q4 -3 8 0t8 0t8 0t8 0t8 0t8 0", "i5", 2.2) + splash(-12, 3)
      + splash(14, 3) + turn(1, -2, "mv-fx mv-splash mv-late", ring(0, 5, 11, 3, "i6")) },
  };

  MAPA_VIDA.add({ drawings, places });
})();
