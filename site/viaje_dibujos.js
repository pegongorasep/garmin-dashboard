// Los dibujos de los lugares de Tu viaje (objeto `DIBUJOS`): en el mapa y las escenas (viaje.js) y en la tarjeta de Hoy (viaje_hoy.js).
// SVG como texto, sin librerías; colores solo con variables de tokens.css. Se pide antes que cualquiera de los dos.
const DIBUJOS = (() => {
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
    // Camino de Santiago
    catedral: r(-18, -12, 36, 12, "i1") + r(-15, -34, 9, 34, "i2") + r(6, -34, 9, 34, "i2") + p("M-16 -34L-10.5 -45L-5 -34ZM5 -34L10.5 -45L16 -34Z", "i4") + r(-6, -24, 12, 24, "i1") + p("M-7 -24L0 -33L7 -24Z", "i4") + puerta(0) + r(-1, -39, 2, 7, "i6") + r(-3, -37, 6, 2, "i6"),
    muralla: r(-24, -14, 48, 14, "i2") + [-24, -12, 0, 12, 20].map((x) => r(x, -18, 4, 4, "i2")).join("") + r(-24, -26, 9, 26, "i1") + r(15, -26, 9, 26, "i1") + r(-25, -30, 11, 4, "i1") + r(14, -30, 11, 4, "i1") + puerta(0),
    presa: r(-24, -24, 48, 6, "i5") + p("M-24 -18H24L28 0H-28Z", "i2") + linea("M-14 -16V-2M-4 -16V-2M6 -16V-2M16 -16V-2", "i1", 1.6) + r(-24, -26, 48, 2, "i1"),
    horreo: r(-9, -5, 3, 5, "i1") + r(6, -5, 3, 5, "i1") + r(-13, -7, 26, 2, "i2") + r(-11, -18, 22, 11, "i3") + linea("M-6 -17V-8M0 -17V-8M6 -17V-8", "i8", 1.4) + p("M-14 -18L0 -28L14 -18Z", "i4") + r(-1, -34, 2, 6, "i1") + r(-3, -32, 6, 2, "i1"),
    iglesia: r(-12, -14, 18, 14, "i2") + p("M-14 -14L-3 -23L8 -14Z", "i4") + r(6, -30, 9, 30, "i1") + p("M5 -30L10.5 -40L16 -30Z", "i4") + r(9, -27, 3, 5, "i8") + puerta(-3),
  };
  const dib = (nombre) => DIB[nombre] || "";
  return { col, r, p, c, linea, dib };
})();
