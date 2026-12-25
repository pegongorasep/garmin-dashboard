// Tu viaje, el pasaporte y las escenas (objeto `VIAJE_PASAPORTE`): los sellos de tinta, la credencial y la Compostela, lo ya visto en
// este teléfono,
// cuándo salen las escenas solas y los botones para repetirlas. Se pide con Tu viaje después de viaje_mapa.js y antes de viaje.js.
const VIAJE_PASAPORTE = (() => {
  const { col, r, p, c, linea, dib } = DIBUJOS;   // viaje_dibujos.js, que se pide antes que este
  const { esc, camino, leerKm, deSentido, llaveKm } = VIAJE_MAPA;   // viaje_mapa.js
  // ── pasaporte: sellos con el dibujo de su ruta (una tinta, como un sello de goma) ──
  const MONO = [28, 55, 42, 75, 62, 14, 50, 88]
    .map((q, i) => `--viaje-i${i + 1}:color-mix(in srgb,currentColor ${q}%,transparent)`).join(";");
  let sid = 0;
  // ── the stamps (docs/PLAN_PULIDO_UX.md F5): a paper disc, its ink by level (Python: `tinta`), the place as a small coloured scene,
  //    an ornament that grows with the level, the name on an arc, the date, running/walking and level badges, and the group's faces ──
  const LAGUNA = ["{laguna-1}", "{laguna-2}", "{ola-4}", "{laguna-4}", "{laguna-5}", "{laguna-6}", "{laguna-7}"];
  const TULIPAN = ["{rojo}", "{sol}", "{rosa}"];
  const RAYOS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((i) =>
    `<path d="M0-31V-25" stroke="{sol}" stroke-width="2" stroke-linecap="round" transform="rotate(${-81 + i * 18})"/>`).join("");
const SOL = (x, y, r) => `<circle cx="${x}" cy="${y}" r="${r}" fill="{sol}"/>`;
const OLAS = (y, c) => `<path d="M-30 ${y}q5-4 10 0t10 0t10 0t10 0t10 0t10 0V${y + 14}H-30Z" fill="${c}"/>`;
const D = {
  faro: () => `${SOL(18,-16,6)}<path d="M2-14L26-22V-8Z" fill="{luz}" opacity=".8"/>${OLAS(14,"{ola-1}")}${OLAS(19,"{ola-2}")}
    <path d="M-10 16L-7-14H3L6 16Z" fill="{blanco}" stroke="{gris}" stroke-width="1"/>
    <path d="M-8-6H4L4.8 1H-8.8Z" fill="{rojo}"/><path d="M-9.4 8H5.4L6 14H-10Z" fill="{rojo}"/>
    <rect x="-8" y="-20" width="12" height="6" fill="{amarillo}" stroke="{gris}" stroke-width="1"/>
    <path d="M-10-20L-2-27L6-20Z" fill="{rojo}"/>
    <path d="M-24-10q3-3 6 0M-18-16q3-3 6 0" fill="none" stroke="{gris-2}" stroke-width="1.2" stroke-linecap="round"/>`,
  convento: () => `${SOL(-20,-18,5)}<rect x="-28" y="6" width="56" height="12" fill="{arena}"/>
    <rect x="-24" y="-4" width="48" height="12" fill="{amarillo}"/>
    ${[-20,-10,0,10].map((x)=>`<path d="M${x} 8V1a4 4 0 0 1 8 0V8Z" fill="{crema}"/>`).join("")}
    <rect x="-7" y="-18" width="14" height="14" fill="{amarillo}"/><path d="M-9-18L0-27L9-18Z" fill="{amarillo-os}"/>
    <path d="M0-27V-32M-2.5-30H2.5" stroke="{cafe}" stroke-width="1.4"/>
    <circle cx="0" cy="-11" r="3" fill="{crema}"/><path d="M-28 18H28" stroke="{oro-2}" stroke-width="1.5"/>
    <path d="M-3 18V11a3 3 0 0 1 6 0V18Z" fill="{cafe}"/>`,
  piramide: () => `${SOL(19,-18,6)}<path d="M-30 18H30" stroke="{pasto}" stroke-width="5"/>
    ${[0,1,2,3,4,5].map((i)=>`<rect x="${-25+i*4}" y="${11-i*5}" width="${50-i*8}" height="5"
    fill="${i%2?"{piedra-claro}":"{piedra}"}"/>`).join("")}
    <rect x="-6" y="-21" width="12" height="7" fill="{piedra-3}"/><rect x="-2" y="-19" width="4" height="5" fill="{cafe-os2}"/>
    <path d="M-4 16L-2-14H2L4 16Z" fill="{piedra-2}"/>${[-10,-5,0,5,10].map((y)=>`<path d="M${-3.6 + y*0.03} ${y}H${3.6 -
    y*0.03}" stroke="{piedra-os}" stroke-width=".8"/>`).join("")}
    <path d="M-27-14q4-4 8 0q4-3 6 1H-27Z" fill="{blanco}" opacity=".9"/>`,
  muralla: () => `${OLAS(12,"{ola-1}")}${OLAS(17,"{ola-2}")}${SOL(-20,-18,5)}
    <path d="M-26 12V-4h5v4h5v-4h5v4h5v-4h5v4h5v-4h5v4h5v-4h5v4h5v12Z" fill="{muralla}" stroke="{cafe}" stroke-width="1"/>
    <path d="M10 12V-14h4v3h4v-3h4v26Z" fill="{muralla-2}" stroke="{cafe}" stroke-width="1"/>
    <path d="M16-14V-26L25-22L16-19" fill="{rojo}" stroke="{rojo-os}" stroke-width=".6"/>
    <path d="M-5 12V4a4 4 0 0 1 8 0v8Z" fill="{cafe-os}"/><rect x="-20" y="2" width="9" height="3" rx="1.5" fill="{gris}"/>
    <circle cx="-18" cy="7" r="2.6" fill="{cafe-os}"/>`,
  palmera: () => `${SOL(-16,-14,8)}${OLAS(8,"{ola-3}")}${OLAS(13,"{ola-4}")}<path d="M-30 18Q-6 8 30 18Z" fill="{playa}"/>
    <path d="M8 16Q5 0 11-12" fill="none" stroke="{cafe}" stroke-width="3.4" stroke-linecap="round"/>
    <path d="M11-12Q0-22-9-13M11-12Q3-26 9-28M11-12Q22-26 28-16M11-12Q24-12 26-3M11-12Q2-10-2-2" fill="none" stroke="{hoja}"
    stroke-width="3.4" stroke-linecap="round"/>
    <circle cx="10" cy="-10" r="2" fill="{cafe-os}"/><circle cx="13" cy="-9" r="2" fill="{cafe-os}"/>
    <path d="M-20 14L-12 2" stroke="{cafe-os}" stroke-width="1.2"/><path d="M-22 4Q-12-6-2 4Z" fill="{rojo}"/>
    <path d="M-17 4Q-12-4-7 4" fill="{blanco}"/>`,
  laguna: () => `<path d="M-30-10Q-10-22 30-12V-2H-30Z" fill="{pasto-claro}"/>${LAGUNA.map((c, i) =>
    `<path d="M-30 ${-4 + i * 3.2}q10-3 20 0t20 0t20 0V${-0.8 + i * 3.2}H-30Z" fill="${c}"/>`
    + `<rect x="-30" y="${-2.4 + i * 3.2}" width="60" height="3.4" fill="${c}"/>`).join("")}
    <path d="M-30 18Q0 12 30 18Z" fill="{playa}"/>
    <path d="M-4 16V4H14V16M-4 8H14" fill="none" stroke="{cafe-os}" stroke-width="2"/>
    <path d="M-22 14Q-24-4-19-14" fill="none" stroke="{cafe}" stroke-width="2.6" stroke-linecap="round"/>
    <path d="M-19-14Q-28-18-32-10M-19-14Q-22-24-15-25M-19-14Q-10-20-6-12" fill="none" stroke="{hoja}" stroke-width="2.8"
    stroke-linecap="round"/>${SOL(20,-18,5)}`,
  peninsula: () => `<rect x="-30" y="-26" width="60" height="50" rx="6" fill="{mapa-mar}"/>
    <path d="M-22 18L-20-2Q-18-16-2-20Q16-22 22-10Q25 0 20 16Q8 10-4 18Q-14 22-22 18Z" fill="{mapa-tierra}" stroke="{pasto}"
    stroke-width="1.2"/>
    <path d="M-8-14Q6-18 16-8Q20 2 14 10Q2 8-6 12Q-16 12-15 0Q-14-10-8-14Z" fill="none" stroke="{rojo}" stroke-width="2"
    stroke-dasharray="3 2.4" stroke-linecap="round"/>
    ${[[-8,-14],[16,-8],[14,10],[-6,12],[-15,0]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="2.2" fill="{blanco}"
    stroke="{rojo}" stroke-width="1.2"/>`).join("")}
    <path d="M0-9L2.6-2.6L9-2L4 2.2L5.6 9L0 5.4L-5.6 9L-4 2.2L-9-2L-2.6-2.6Z" fill="{sol}" stroke="{oro-sombra}"
    stroke-width=".8"/>
    <g transform="translate(22 -19)"><circle r="5" fill="{blanco}" stroke="{gris-2}" stroke-width=".8"/>
    <path d="M0-4L1.4 0L0 4L-1.4 0Z" fill="{rojo}"/></g>`,
  molino: () => `${SOL(-20,-18,5)}<path d="M-30 18H30V10Q0 4-30 10Z"
    fill="{pasto-claro}"/>${[-24,-17,-10,14,21].map((x,i)=>`<path d="M${x} 14V9" stroke="{hoja}" stroke-width="1.2"/>
    <path d="M${x-2.4} 6q2.4 5 4.8 0l-1.6 1.6l-.8-2.4l-.8 2.4Z"
    fill="${["{rojo}","{sol}","{rosa}","{sol}","{rojo}"][i]}"/>`).join("")}
    <path d="M-5 14L-2-6H6L9 14Z" fill="{cafe}"/><rect x="0" y="6" width="4" height="8" fill="{cafe-os2}"/>
    <path d="M-3-6L2-12L7-6Z" fill="{cafe-os}"/>
    <g transform="translate(2 -8)">
    <path d="M0 0L-16-12M0 0L16-12M0 0L-14 12M0 0L14 12" stroke="{blanco}" stroke-width="4.2" stroke-linecap="round"/>
    <path d="M0 0L-16-12M0 0L16-12M0 0L-14 12M0 0L14 12" stroke="{rojo}" stroke-width="2.2" stroke-linecap="round"/>
    <circle r="2.4" fill="{gris}"/></g>`,
  tulipanes: () => `${SOL(20,-18,6)}<path d="M-30 18H30V-4Q0-10-30-4Z" fill="{pasto-claro}"/>`
    + [-4, 4, 12].map((y, row) => [-24, -12, 0, 12, 24].map((x, i) =>
      `<path d="M${x + row * 3} ${y + 4}V${y + 11}" stroke="{hoja}" stroke-width="1.4"/>`
      + `<path d="M${x + row * 3 - 3.4} ${y}q3.4 9 6.8 0l-1.8-3l-1.6 2l-1.6-2l-1.6 2Z" `
        + `fill="${TULIPAN[(i + row) % 3]}"/>`).join("")).join(""),
  canal: () => `<rect x="-30" y="-26" width="60" height="26" fill="{cielo}"/>`
    + [[-26, 12, "{ladrillo}"], [-14, 16, "{tulipan-2}"], [-2, 12, "{azul-delft}"], [10, 18, "{ladrillo}"],
      [22, 12, "{pizarra}"]].map(([x, h, c]) =>
      `<path d="M${x} 6V${6 - h}L${x + 5.5} ${-h - 1}L${x + 11} ${6 - h}V6Z" fill="${c}"/>`
      + `<rect x="${x + 3.2}" y="${6 - h + 5}" width="4.6" height="4" fill="{crema}"/>`).join("")
    + `<rect x="-30" y="6" width="60" height="14" fill="{agua}"/><path d="M-30 12q5-3 10 0t10 0t10 0t10 0t10 0t10 0" fill="none" `
    + `stroke="{blanco}" stroke-width="1" opacity=".7"/><path d="M-6 17L6 12L10 14L0 19Z" fill="{madera}"/>`,
  barca: () => `${SOL(-20,-16,5)}<rect x="-30" y="4" width="60" height="16" fill="{agua}"/>`
    + `<path d="M-28 6q4-3 8 0t8 0t8 0t8 0t8 0t8 0" fill="none" stroke="{blanco}" stroke-width="1" opacity=".7"/>`
    + `<path d="M-14 10H14L9 17H-9Z" fill="{madera}" stroke="{cafe-os}" stroke-width="1"/><path d="M0 10V-12L10 8Z" fill="{crema}"/>`
    + `<path d="M0 10V-14" stroke="{cafe-os}" stroke-width="1.4"/>`
    + [-26, -22, 22, 26].map((x) => `<path d="M${x} 6V-8" stroke="{musgo}" stroke-width="1.6"/>`).join(""),
  puente: () => `<rect x="-30" y="-26" width="60" height="30" fill="{cielo}"/>${SOL(20,-18,5)}<rect x="-30" y="12" width="60" `
    + `height="8" fill="{agua}"/>`
    + `<path d="M-30 0H30V12H-30Z" fill="{piedra-claro}" stroke="{piedra-os}" stroke-width="1"/>`
    + `<path d="M-20 12a8 8 0 0 1 16 0M4 12a8 8 0 0 1 16 0" fill="{agua}" stroke="{piedra-os}" stroke-width="1.2"/>`
    + `<path d="M-30 0V-6H30V0" fill="none" stroke="{piedra-os}" stroke-width="1.6"/>`,
  torre: () => `<rect x="-30" y="-26" width="60" height="44" fill="{cielo}"/>${SOL(-20,-18,5)}<path d="M-30 18H30" `
    + `stroke="{pasto}" stroke-width="5"/>`
    + `<rect x="-7" y="-6" width="14" height="24" fill="{piedra}" stroke="{piedra-os}" stroke-width="1"/>`
    + `<rect x="-9" y="-9" width="18" height="4" fill="{piedra-claro}"/><path d="M-6-9L0-27L6-9Z" fill="{rojo}"/>`
    + `<path d="M-2 18V10a2 2 0 0 1 4 0V18Z" fill="{cafe-os2}"/><rect x="-2" y="-2" width="4" height="5" fill="{cafe-os2}"/>`,
  binnenhof: () => `<rect x="-30" y="-26" width="60" height="44" fill="{cielo}"/><path d="M-30 18H30" stroke="{pasto}" stroke-width="5"/>`
    + `<rect x="-24" y="-2" width="48" height="20" fill="{ladrillo}"/><path d="M-26-2L0-16L26-2Z" fill="{pizarra}"/>`
    + `<rect x="-24" y="-24" width="9" height="22" fill="{ladrillo}"/><path d="M-26-24L-19.5-34L-13-24Z" fill="{pizarra}"/>`
    + `<rect x="15" y="-24" width="9" height="22" fill="{ladrillo}"/><path d="M13-24L19.5-34L26-24Z" fill="{pizarra}"/>`
    + [-14, -6, 2, 10].map((x) => `<path d="M${x} 18V8a3 3 0 0 1 6 0V18Z" fill="{crema}"/>`).join(""),
  iglesia: () => `<rect x="-30" y="-26" width="60" height="44" fill="{cielo}"/>${SOL(20,-18,5)}<path d="M-30 18H30" `
    + `stroke="{pasto}" stroke-width="5"/>`
    + `<rect x="-18" y="-2" width="36" height="20" fill="{piedra}" stroke="{piedra-os}" stroke-width="1"/>`
    + `<path d="M-20-2L0-14L20-2Z" fill="{ladrillo}"/>
    <rect x="-5" y="-22" width="10" height="12" fill="{piedra-claro}" stroke="{piedra-os}" stroke-width="1"/>`
    + `<path d="M-3-22a3 3 0 0 1 6 0Z" fill="{cafe-os2}"/><path d="M-4 18V8a4 4 0 0 1 8 0V18Z" fill="{cafe-os}"/>`,
  presa: () => `<rect x="-30" y="-26" width="60" height="44" fill="{cielo}"/><path d="M-30-8Q0-14 30-8V-2H-30Z" fill="{agua}"/>`
    + `<path d="M-30 -2H30L24 18H-24Z" fill="{piedra}" stroke="{piedra-os}" stroke-width="1"/>`
    + `<path d="M-14 -2L-17 18M-4 -2V18M6 -2L8 18M16 -2L19 18" stroke="{ola-1}" stroke-width="2.4" opacity=".9"/>`
    + `<path d="M-30 -8V-14L-22-10M30-8V-14L22-10" fill="none" stroke="{pasto}" stroke-width="3"/>`,
  catedral: () => `<rect x="-30" y="-26" width="60" height="44" fill="{cielo}"/><path d="M-30 18H30" stroke="{pasto}" stroke-width="5"/>`
    + `<rect x="-20" y="-6" width="40" height="24" fill="{piedra-claro}" stroke="{piedra-os}" stroke-width="1"/>`
    + `<rect x="-20" y="-22" width="11" height="16" fill="{piedra-claro}" stroke="{piedra-os}" stroke-width="1"/>`
    + `<rect x="9" y="-22" width="11" height="16" fill="{piedra-claro}" stroke="{piedra-os}" stroke-width="1"/>`
    + `<path d="M-21-22L-14.5-32L-8-22ZM8-22L14.5-32L21-22Z" fill="{piedra}"/><path d="M-6-6a6 6 0 0 1 12 0Z" fill="{piedra}"/>`
    + `<path d="M-4 18V6a4 4 0 0 1 8 0V18Z" fill="{cafe-os2}"/><path d="M0-14V-18M-2-16H2" stroke="{oro-hoja}" stroke-width="1.2"/>`,
  // emblems of the gold stamp: a trophy, and on its chest something of the zone (the key comes from the zone's data: `emblema`)
  copa: (emblema) => `${RAYOS}<path d="M-13-18H13V-6Q13 6 0 8Q-13 6-13-6Z" fill="{sol}" stroke="{oro-borde}" stroke-width="1.2"/>`
    + `<path d="M-13-14H-20Q-20-2-11-1M13-14H20Q20-2 11-1" fill="none" stroke="{oro-borde}" stroke-width="2.2" stroke-linecap="round"/>`
    + `<g transform="translate(0 -6)">${(EMBLEMAS[emblema] || EMBLEMAS.estrella)()}</g>`
    + `<rect x="-3" y="8" width="6" height="6" fill="{oro-hoja}" stroke="{oro-borde}" stroke-width="1"/>`
    + `<rect x="-11" y="14" width="22" height="6" rx="2" fill="{oro-borde}"/>`,
};
const EMBLEMAS = {
  peninsula: () => `<path d="M-7-6L-6 0Q-5-7 0-8Q6-8 7-3Q8 1 6 5Q2 3-2 6Q-5 7-7 5Z" fill="{mapa-tierra}" stroke="{pasto}" `
    + `stroke-width=".8"/>`
    + `<circle cx="2" cy="-1" r="1.6" fill="{rojo}"/>`,
  molino: () => `<path d="M-2.4 7L-1.2-2H1.2L2.4 7Z" fill="{cafe}"/><path d="M0-2L-8-8M0-2L8-8M0-2L-7 4M0-2L7 4" stroke="{blanco}" `
    + `stroke-width="2.4" stroke-linecap="round"/>
    <path d="M0-2L-8-8M0-2L8-8M0-2L-7 4M0-2L7 4" stroke="{rojo}" stroke-width="1.2" stroke-linecap="round"/>`,
  concha: () => `<path d="M0 7L-8 0Q-8.6-8 0-8.4Q8.6-8 8 0Z" fill="{crema}" stroke="{oro-borde}" stroke-width="1"/>`
    + `<path d="M0 7L-5-6M0 7L-1.8-8M0 7L1.8-8M0 7L5-6" stroke="{oro-borde}" stroke-width=".8" fill="none"/>`,
  estrella: () => `<path d="M0-8L2.4-2.6L8-2L3.6 1.8L5 7.6L0 4.6L-5 7.6L-3.6 1.8L-8-2L-2.4-2.6Z" fill="{crema}" `
    + `stroke="{oro-borde}" stroke-width=".8"/>`,
};  // the drawing key of a place -> its scene (keys without a scene fall back to the one-ink drawing)
  const ESCENA = { baluarte: "muralla", playa: "palmera", merida: "peninsula" };
  const pint = (svg) => svg.replace(/\{([a-z0-9-]+)\}/g, (_, nombre) => `var(--sello-${nombre})`);
  // ink per tier: [ink, leaves, thin edge]
  const TINTAS_SELLO = {
    jade: ["{jade}", "{jade}", "{jade}"], maya: ["{maya}", "{maya}", "{maya}"], rosa: ["{rosa}", "{rosa}", "{rosa}"],
    plata: ["{plata}", "{plata-hoja}", "{plata-borde}"], oro: ["{oro}", "{oro-hoja}", "{oro-borde}"],
    camino: ["{camino-azul}", "{camino-amarillo}", "{camino-azul}"],
  };
  const OCTAGONO = (r) => {
    const puntos = [0, 1, 2, 3, 4, 5, 6, 7].map((i) => {
      const angulo = Math.PI / 8 + (i * Math.PI) / 4;
      return `${(80 + r * Math.cos(angulo)).toFixed(1)},${(80 + r * Math.sin(angulo)).toFixed(1)}`;
    });
    return `<polygon points="${puntos.join(" ")}"`;
  };
  const forma = (grupo, r, extra) => (grupo ? `${OCTAGONO(r)} ${extra}/>` : `<circle cx="80" cy="80" r="${r}" ${extra}/>`);
  /** The little bites of the postage-stamp edge, around the outline. */
  const dientes = (r, grupo) => {
    const n = grupo ? 40 : 36;
    return Array.from({ length: n }, (_, i) => {
      const a = (i * 2 * Math.PI) / n;
      const lado = ((((a - Math.PI / 8) % (Math.PI / 4)) + Math.PI / 4) % (Math.PI / 4)) - Math.PI / 8;
      const rr = grupo ? r / Math.cos(lado) : r;
      return `<circle cx="${(80 + rr * Math.cos(a)).toFixed(1)}" cy="${(80 + rr * Math.sin(a)).toFixed(1)}" r="3" `
        + `fill="var(--surface)"/>`;
    }).join("");
  };
  const estrellita = (cx, cy, s, color) =>
    `<path transform="translate(${cx} ${cy}) scale(${s})" d="M0-5L1.5-1.5L5-1.2L2.3 1.2L3.1 5L0 3L-3.1 5L-2.3 `
      + `1.2L-5-1.2L-1.5-1.5Z" fill="${color}"/>`;
  const hojaLaurel = (angulo, lado, hoja, borde) => {
    const x0 = 80 + 74 * Math.cos(angulo);
    const y0 = 80 + 74 * Math.sin(angulo);
    const giro = ((angulo * 180) / Math.PI + 90 + lado * 38).toFixed(0);
    return `<ellipse cx="${x0.toFixed(1)}" cy="${y0.toFixed(1)}" rx="6.4" ry="2.7" fill="${hoja}" stroke="${borde}" stroke-width=".6" `
      + `transform="rotate(${giro} ${x0.toFixed(1)} ${y0.toFixed(1)})"/>`;
  };
  /** The laurel: arching over the top half; with `entera`, all around. */
  const laurel = (entera, hoja, borde) => {
    let hojas = "";
    const abre = (a, lado) => hojaLaurel(a, lado, hoja, borde);
    for (let k = 0; k < 9; k++) hojas += abre(Math.PI * 1.03 + k * 0.135, 1) + abre(Math.PI * 1.97 - k * 0.135, -1);
    if (entera) {
      for (let k = 0; k < 6; k++) hojas += abre(Math.PI * 0.9 - k * 0.135, 1) + abre(Math.PI * 0.1 + k * 0.135, -1);
    }
    return hojas;
  };
  const CORONITA = '<path transform="translate(80 3)" d="M-11 5L-13-6L-6 0L0-9L6 0L13-6L11 5Z" fill="{oro-hoja}" stroke="{oro-borde}" '
    + 'stroke-width="1" stroke-linejoin="round"/><circle cx="80" cy="-6" r="1.8" fill="{rosa}"/>'
    + '<circle cx="67" cy="-3" r="1.5" fill="{maya}"/><circle cx="93" cy="-3" r="1.5" fill="{jade}"/>';
  /** The ornament that grows with the difficulty: 1–2 plain, 3–4 dotted inner ring, 5–6 postage edge and two stars, 7 silver laurel on
   *  top with a star, zone complete: gold laurel all around and a little crown. */
  function aroSello(x, tinta) {
    const [color, hoja, borde] = TINTAS_SELLO[tinta];
    const g = !!x.grupo;
    const base = `${forma(g, 70, 'fill="var(--sello-papel)"')}${forma(g, 70, `fill="${color}" opacity=".10"`)}`;
    const aro = (r, ancho, extra = "") => forma(g, r, `fill="none" stroke="${color}" stroke-width="${ancho}" ${extra}`);
    if (tinta === "jade") return base + aro(68, 3.2) + aro(62, 1);
    if (tinta === "maya") return base + aro(68, 3.2) + aro(62, 2, 'stroke-dasharray="0.1 6" stroke-linecap="round"');
    if (tinta === "rosa") {
      return forma(g, 71, `fill="${color}"`) + dientes(71, g) + forma(g, 64, 'fill="var(--sello-papel)"')
        + forma(g, 64, `fill="${color}" `
          + `opacity=".10"`) + aro(60, 1.2) + estrellita(36, 104, 1.1, color) + estrellita(124, 104, 1.1, color);
    }
    if (tinta === "plata") {
      return base + aro(68, 4.5) + forma(g, 63, 'fill="none" stroke="{plata-aro}" stroke-width="1.8"') + laurel(false, hoja, color)
        + (g ? "" : estrellita(80, 6, 1.7, borde));
    }
    if (tinta === "oro") return base + aro(68, 5) + aro(61, 1.4) + laurel(true, hoja, borde) + CORONITA;
    return base + aro(68, 3.2) + forma(g, 62, `fill="none" stroke="${hoja}" stroke-width="1.6"`);   // camino: blue ring, yellow thin ring
  }
  const MODO_CAMINA = '<ellipse cx="-3.4" cy="1.4" rx="2.8" ry="5" fill="{blanco}"/>'
    + '<ellipse cx="3.4" cy="-1.4" rx="2.8" ry="5" fill="{blanco}"/>';
  const MODO_CORRE = '<path d="M-6-4.6L-.6 0L-6 4.6M.4-4.6L5.8 0L.4 4.6" fill="none" stroke="{blanco}" stroke-width="2.6" '
    + 'stroke-linecap="round" stroke-linejoin="round"/>';
  /** One face on top of a group stamp: the photo if there is one, the initials otherwise. */
  function caraSello(cara, cx, id) {
    const circulo = `<circle r="10.5" fill="color-mix(in srgb, var(--z${1 + (Number(cara.color) || 0) % 6}) 35%, var(--sello-papel))" `
      + 'stroke="var(--sello-papel)" stroke-width="2.2"/>';
    const contenido = cara.foto
      ? `<clipPath id="${id}"><circle r="10.5"/></clipPath><image href="${esc(cara.foto)}" x="-10.5" y="-10.5" width="21" height="21" `
        + `preserveAspectRatio="xMidYMid slice" clip-path="url(#${id})"/>`
      : `<text y="3.6" text-anchor="middle" font-size="8.6" font-weight="600" fill="{tinta-cara}">${esc(cara.iniciales || "?")}</text>`;
    return `<g transform="translate(${cx} 0)">${circulo}${contenido}</g>`;
  }
  const nombreCorto = (texto) => {
    const nombre = String(texto || "").toUpperCase();
    return nombre.length > 24 ? `${nombre.slice(0, 23)}…` : nombre;
  };
  /** The goal of a piece of an ordered trip: a bigger stamp, with a double gold edge around its own ring. */
  const aroMeta = (x) => (x.meta ? forma(!!x.grupo, 76, 'fill="none" stroke="{oro}" stroke-width="3.6"')
    + forma(!!x.grupo, 72.4, 'fill="none" stroke="{oro-borde}" stroke-width="1"') : "");
  /** The medal of the place of a goal, shown in the panel of its stamp: a gold disc with the place's drawing and a ribbon. */
  function medallaNodo(m) {
    const caja = h("span", { class: "p-medalla-dib", "aria-hidden": "true" });
    caja.innerHTML = pint('<svg viewBox="-34 -40 68 80" focusable="false"><path d="M-14-38L-6-10H6L14-38Z" fill="{rosa}"/>'
      + '<circle cx="0" cy="10" r="26" fill="{oro}" stroke="{oro-borde}" stroke-width="3"/>'
      + '<circle cx="0" cy="10" r="20" fill="var(--sello-papel)" stroke="{oro-borde}" stroke-width="1.2"/>'
      + `<g transform="translate(0 16) scale(.5)" style="color:{oro-borde};${MONO}">${dib(m.dibujo)}</g></svg>`);
    return h("div", { class: "p-medalla", role: "note" }, caja, h("b", {}, m.nombre));
  }
  /** The stamp (or its hole): round if personal, eight-sided if group; the unearned one is a dashed, pale outline. Python decides the ink
   *  (`tinta`), mode (`modo`), level (`nivel`), the gold emblem, the group's faces (`caras`, `mas`),
   *  «×N» (`numero`) and «⇄» (`dorado`). */
  function selloSVG(x, giro) {
    const on = !!x.hecho;
    const uid = `sl${sid++}`;
    if (!on) return selloHueco(x, uid);
    const oro = !!x.zona_oro;
    const tinta = oro ? "oro" : (TINTAS_SELLO[x.tinta] ? x.tinta : "camino");
    const color = TINTAS_SELLO[tinta][0];
    const g = !!x.grupo;
    const nombre = nombreCorto(x.nombre);
    const tam = (nombre.length > 18 ? 9.2 : nombre.length > 11 ? 10.5 : 12) * (g ? 0.9 : 1);
    const arco = g ? "M35 80A45 45 0 0 1 125 80" : "M28 80A52 52 0 0 1 132 80";
    const rotulo = `<path id="${uid}a" d="${arco}" fill="none"/>
    <text font-size="${tam}" font-weight="700" letter-spacing=".8" fill="${color}">`
      + `<textPath href="#${uid}a" startOffset="50%" text-anchor="middle">${esc(nombre)}</textPath></text>`;
    const dibujo = oro ? D.copa(x.emblema) : (D[ESCENA[x.dibujo] || x.dibujo] || (() => ""))();
    const mono = `<g transform="scale(.8)" style="color:${color};${MONO}">${dib(x.dibujo)}</g>`;
    const sinEscena = !oro && !D[ESCENA[x.dibujo] || x.dibujo];
    const escena = `<g transform="translate(80 ${oro ? 84 : 86})"><clipPath id="${uid}c">
    <rect x="-30" y="-34" width="60" height="58" rx="8"/></clipPath>`
      + `<g clip-path="url(#${uid}c)">${sinEscena ? mono : dibujo}</g></g>`;
    const fecha = x.fecha ? `<text x="80" y="126" text-anchor="middle" font-size="9.5" font-weight="600" `
      + `fill="${color}">${esc(x.fecha)}</text>` : "";
    const modo = `<g class="p-modo" transform="translate(30 128)">
    <circle r="13" fill="${color}" stroke="var(--sello-papel)" stroke-width="2.5"/>`
      + `${x.modo === "caminar" ? MODO_CAMINA : MODO_CORRE}</g>`;
    const nivel = x.nivel ? `<g class="p-nivel" transform="translate(130 128)">
    <circle r="13" fill="var(--sello-papel)" stroke="${color}" `
      + `stroke-width="2.5"/>
    <text y="4.6" text-anchor="middle" font-size="13" font-weight="700" fill="${color}">${x.nivel}</text></g>` : "";
    const caras = (x.caras || []).slice(0, 3);
    const posiciones = caras.length === 1 ? [0] : caras.length === 2 ? [-10, 10] : [-17, 0, 17];
    const mas = x.mas > 0
      ? `<g transform="translate(${posiciones[posiciones.length - 1] + 14} 0)">
    <rect x="-10" y="-8" width="22" height="16" rx="8" fill="${color}" `
        + `stroke="var(--sello-papel)" stroke-width="2"/><text x="1" y="3.6" text-anchor="middle" font-size="8.6" font-weight="700" `
        + `fill="{blanco}">+${x.mas}</text></g>` : "";
    const rostros = g && caras.length
      ? `<g class="p-caras" transform="translate(${x.mas > 0 ? 74 : 80} `
        + `13)">${caras.map((c, i) => caraSello(c, posiciones[i], `${uid}f${i}`)).join("")}${mas}</g>`
      : "";
    const pastilla = (clase, cx, texto, tamano) => `<g class="${clase}" transform="translate(${cx} 40)">
    <rect x="-15" y="-10" width="30" height="20" rx="10" `
      + `fill="var(--sello-papel)" stroke="${color}" stroke-width="2.2"/>
    <text y="4.4" text-anchor="middle" font-size="${tamano}" font-weight="700" `
      + `fill="${color}">${esc(texto)}</text></g>`;
    const marcas = (x.dorado && !oro ? pastilla("p-vaiven", 24, "⇄", 14) : "")   // no pill over the words of the gold stamp
       + (x.numero ? pastilla("p-veces", 136, `×${x.numero}`, 11.5) : "");
    const clases = ["p-sello", `p-t-${tinta}`, x.meta ? "p-meta" : "", g ? "p-es-grupo" : "", x.modo === "caminar" ? "p-caminata" : "",
      oro ? "p-dorado" : ""].filter(Boolean).join(" ");
    return pint(`<svg class="${clases}" viewBox="-6 -8 172 174" focusable="false" aria-hidden="true" `
      + `style="transform:rotate(${giro}deg)">`
      + `${aroSello(x, tinta)}${aroMeta(x)}${escena}${rotulo}${fecha}${modo}${nivel}${rostros}${marcas}</svg>`);
  }
  /** A stamp not earned yet: a dashed, pale outline of the same shape with its name and a faint drawing. */
  function selloHueco(x, uid) {
    const g = !!x.grupo;
    const nombre = nombreCorto(x.nombre);
    const arco = g ? "M35 80A45 45 0 0 1 125 80" : "M28 80A52 52 0 0 1 132 80";
    const dibujo = x.zona_oro ? "" : `<g transform="translate(80 86) scale(.8)" style="color:var(--muted);${MONO}" `
      + `opacity=".5">${dib(x.dibujo)}</g>`;
    return `<svg class="p-sello p-hueco" viewBox="-6 -8 172 174" focusable="false" aria-hidden="true">`
      + forma(g, 68, 'fill="none" stroke="var(--muted)" stroke-width="2.4" stroke-dasharray="5 6" opacity=".7"')
      + `<path id="${uid}a" d="${arco}" fill="none"/>
    <text font-size="${nombre.length > 18 ? 9.2 : 11}" font-weight="700" letter-spacing=".8" `
      + `fill="var(--muted)" opacity=".8">
    <textPath href="#${uid}a" startOffset="50%" text-anchor="middle">${esc(nombre)}</textPath></text>${dibujo}</svg>`;
  }
  const GIROS = [-8, 5, -3, 7, -6, 4];
  const giroDe = (id) => GIROS[[...id].reduce((a, ch) => a + ch.charCodeAt(0), 0) % GIROS.length];

  const CANDADO = '<svg viewBox="0 0 24 24" focusable="false">'
    + '<path d="M8 11V8a4 4 0 0 1 8 0v3" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>'
    + '<rect x="5" y="11" width="14" height="9" rx="2.5" fill="currentColor"/></svg>';

  /** El pasaporte, una sola pantalla con dos partes siempre a la vista: «Mi pasaporte» (los sellos ganados, personales y de grupo, en el
   *  orden en que se ganaron; sin ninguno, el texto de vacío) y, debajo, «Sellos por ganar» (los que faltan de cada país, con candado o
   *  «En camino»). Tocar un hueco dice cómo se gana o cuándo se ganó (y cuántas veces) y deja repetir sus escenas (ida y regreso).
   *  `o`: { quien {foto, reloj} (el monito de cada panel), repetir(tipo, hueco, ruta en ese sentido, boton) }.
   *  Altura fija: la hoja, cada parte y el pie miden siempre lo mismo (los sellos se desplazan si son muchos). */
  function pasaporteNodo(pas, est, o) {
    const hojas = pas.hojas;
    const ganados = {};
    hojas.forEach((x) => x.sellos.forEach((q) => { if (q.hecho) ganados[q.id] = q; }));
    // the gold zone stamps go after the route ones
    const mios = [...pas.orden.map((id) => ganados[id]).filter(Boolean), ...hojas.map((x) => x.oro).filter((q) => q && q.hecho)];
    // id de sello -> la hoja de su país si trae credencial (el Camino) / la hoja de su país (para «Ver en grande»)
    const credDe = {};
    const hojaDe = {};
    hojas.forEach((x) => [...x.sellos, ...(x.oro ? [x.oro] : [])].forEach((q) => {
      hojaDe[q.id] = x;
      if (x.credencial) credDe[q.id] = x;
    }));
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

    /** El monito de arriba del panel (`q.monito`): lugar fijo de 92 × 106 px con su texto a la derecha, vestido con lo que lleva en la
     *  zona de esa hoja (`m.viste`; sin él, sin nada). */
    function monitoNodo(m, completo) {
      const NS = "http://www.w3.org/2000/svg";
      const svg = document.createElementNS(NS, "svg");
      svg.setAttribute("viewBox", "-40 -84 80 92");
      svg.setAttribute("aria-hidden", "true");
      const texto = h("p", {},
        h("b", {}, m.titulo),
        ...(m.texto ? [h("br"), m.texto] : []),
        ...(completo ? [h("br"), h("span", { class: "p-completo" }, T("sitio.viaje.pas_completo"))] : []));
      if (typeof CORREDOR !== "undefined") CORREDOR.monito(svg, { ...(o.quien || {}), viste: m.viste || [] });
      return { nodos: [h("div", { class: "p-mono" }, svg, texto)] };
    }
    // lo que se dice de un sello, su monito y sus videos
    function delSello(q) {
      const zona = hojaDe[q.id] || null;
      const mono = q.monito ? monitoNodo(q.monito, !!(zona && zona.completo)) : null;
      // Mi monito, en la zona de esta hoja
      const grande = zona ? h("a", { class: "p-grande", href: `#monito/${zona.pais}` }, T("sitio.monito.ver_en_grande")) : null;
      const det = h("p", { class: "p-det" });
      const dichos = [
        h("span", { class: "p-dice" }, q.detalle),
        q.cuentas ? h("span", { class: "p-cuentas" }, q.cuentas) : null,
        q.version ? h("span", { class: "p-cuentas" }, q.version) : null,
      ];
      det.replaceChildren(...dichos.filter(Boolean));
      // the gold zone stamp: only what it says
      if (q.zona_oro) return [det, grande].filter(Boolean);
      // en el Camino, además, la credencial
      const hoja = credDe[q.id] || null;
      // las de ida y, si las hay, las del regreso
      const reps = h("div", { class: "v-rep" }, ["ida", "regreso"].flatMap((s) => {
        if (s === "regreso" && !q.inicio) return [];
        const x = lado({ ...q, id: q.ruta }, s, q.inicio);
        return botonesRepetir(x, (t, boton) => o.repetir(t, q, x, boton), s === "regreso");
      }));
      const compos = hoja ? ["compostela", "fisterrana"].filter((k) => hoja[k]).map((k) =>
        h("button", { type: "button", class: "boton oro", onclick: () => verCompostela(k, hoja[k]) }, T("sitio.viaje.ver_" + k))) : [];
      return [
        ...(mono ? mono.nodos : []),
        det,
        q.medalla ? medallaNodo(q.medalla) : null,
        grande,
        hoja ? credencialNodo(hoja.credencial) : null,
        compos.length ? h("div", { class: "p-compos" }, compos) : null,
        reps,
      ].filter(Boolean);
    }
    function hueco(q, panel) {
      const camino = q.estado === "en_camino";
      const enCamino = camino ? T("sitio.viaje.pas_en_camino") : "";
      const abajo = h("span", { class: q.grupo ? "p-grupo" : "p-estado" },
        q.grupo ? `${T(camino ? "sitio.viaje.pas_en_camino" : "sitio.viaje.pas_grupo")} · ${q.grupo_nombre}` : enCamino);
      if (q.estado === "candado") abajo.innerHTML = CANDADO;
      const b = h("button", {
        type: "button", class: "p-slot", "data-id": q.id, "aria-expanded": "false",
        "aria-label": [q.detalle, q.version, q.cuentas, camino ? T("sitio.viaje.pas_en_camino") : ""].filter(Boolean).join(" "),
      }, h("span", { class: "p-arte" }), abajo);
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

    const faltan = hojas.map((x) => ({ x, falta: [...x.sellos, ...(x.oro ? [x.oro] : [])].filter((q) => !q.hecho) }))
      .filter((y) => y.falta.length);
    const mias = mios.length ? parte("p-t-mio", pares(mios))
      : h("div", { class: "p-centro", role: "group", "aria-labelledby": "p-t-mio" }, h("p", {}, T("sitio.viaje.pas_vacio")));
    const nombrePais = (x) => [h("div", { class: "p-pais" },
      `${x.nombre} · ${x.cuenta}`,
      x.variante ? h("small", {}, x.variante) : null,
      x.completo ? h("small", { class: "p-completo" }, T("sitio.viaje.pas_completo")) : null)];
    const lista = (grupos) => grupos.flatMap(({ x, falta }) => [...nombrePais(x), ...pares(falta)]);
    // Con la barra nueva (Viajes): «Por ganar» solo trae lo que va en camino; el resto de sellos, plegado debajo (Python marca
    // `por_ganar`).
    const nuevo = hojas.some((x) => x.sellos.some((q) => "por_ganar" in q));
    const keepOnly = (keep) => faltan.map(({ x, falta }) => ({ x, falta: falta.filter(keep) })).filter((y) => y.falta.length);
    const enCamino = nuevo ? keepOnly((q) => q.por_ganar) : faltan;
    const resto = nuevo ? keepOnly((q) => !q.por_ganar) : [];
    const nResto = resto.reduce((n, y) => n + y.falta.length, 0);
    const porGanar = enCamino.length || !nuevo
      ? [cab(T("sitio.viaje.pas_por_ganar"), "", "p-t-falta"), parte("p-t-falta", lista(enCamino))] : [];
    const todos = nResto ? [DS.desplegable(
      { titulo: T("sitio.viaje.pas_ver_todos", { n: nResto }), liga: true, clase: "p-todos" }, parte("p-t-todos", lista(resto)))] : [];
    // the legend: what each ink and shape means (a short paragraph that wraps; it never changes with what is chosen)
    const puntoLey = (tinta, clave) => h("span", { class: "p-ley-item" },
      h("i", { class: "p-ley-punto", style: `background:var(--sello-${tinta})` }), T(`sitio.viaje.pas_ley_${clave}`));
    const ley = h("div", { class: "p-ley", role: "note", "aria-label": T("sitio.viaje.pas_ley_titulo") },
      h("div", { class: "p-ley-tintas" }, puntoLey("jade", "jade"), puntoLey("maya", "maya"), puntoLey("rosa", "rosa"),
        puntoLey("plata", "plata"), puntoLey("oro", "oro")),
      h("p", {}, T("sitio.viaje.pas_ley_forma")));
    const hoja = h("div", { class: "p-hoja" }, cab(T("sitio.viaje.pas_mio"), pas.texto_total, "p-t-mio"), mias, ...porGanar, ...todos, ley);
    return h("section", { class: "v-card p-card" }, hoja);
  }

  // ── credencial y Compostela (el Camino) ──
  const FIG = {   // la figura de cada sello de tinta (Python elige cuál por lugar)
    cruz: '<path d="M0-9V9M-6-3H6" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/>',
    torre: '<path d="M-5 9V-4L0-10L5-4V9ZM-2 9V3H2V9" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
    catedral: '<path d="M-10 9V-2L-7-8L-4-2V9M4 9V-2L7-8L10-2V9M-4 9V1Q0-4 4 1V9" fill="none" stroke="currentColor" stroke-width="1.7" '
      + 'stroke-linejoin="round"/>',
    ola: '<path d="M-10 4Q-6-4 0 3Q6-4 10 4M-10 9Q-6 3 0 8Q6 3 10 9" fill="none" stroke="currentColor" '
      + 'stroke-width="2" stroke-linecap="round"/>',
    casa: '<path d="M-8 9V-1L0-8L8-1V9ZM-2 9V3H2V9" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
    almeja: '<path d="M0 8L-9-2Q-8-9 0-9Q8-9 9-2Z M0 8L-4-8M0 8V-9M0 8L4-8" fill="none" stroke="currentColor" '
      + 'stroke-width="1.5" stroke-linejoin="round"/>',
    cirio: '<path d="M-2 9Q-2-3 0-10Q2-3 2 9ZM-2 3L-7 0M2-1L7-4M-1-5L-5-8" fill="none" stroke="currentColor" '
      + 'stroke-width="1.8" stroke-linecap="round"/>',
    ballena: '<path d="M-10 3Q-9-5 0-5Q8-5 9 1Q10-2 12-3Q12 4 8 6Q-8 9-10 3ZM-3-6Q-4-10-7-10M-3-6Q-2-10 1-10" fill="none" '
      + 'stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/>',
    mision: '<path d="M-10 9V0H-1V9ZM-1 9V-8H7V9ZM-1-8L3-12L7-8M3-4V0" fill="none" stroke="currentColor" '
      + 'stroke-width="1.6" stroke-linejoin="round"/>',
    espiga: '<path d="M0 10V-8M0-2L-5-6M0-2L5-6M0 3L-5-1M0 3L5-1" fill="none" stroke="currentColor" '
      + 'stroke-width="1.8" stroke-linecap="round"/>',
    vela: '<path d="M-1-9V5H-10ZM2-5V5H9ZM-11 7H11L8 11H-8Z" fill="none" stroke="currentColor" '
      + 'stroke-width="1.6" stroke-linejoin="round"/>',
    arco: '<path d="M-10 10Q-10-8 0-8Q10-8 10 10M-5 10Q-5-1 0-1Q5-1 5 10" fill="none" stroke="currentColor" '
      + 'stroke-width="1.8" stroke-linecap="round"/>',
    concha: '<g transform="scale(1.25)">'
      + '<path d="M0 4.5L-6.3-1.8Q-6.6-7.4 0-7.6Q6.6-7.4 6.3-1.8Z" fill="none" stroke="currentColor" stroke-width="1.2" '
      + 'stroke-linejoin="round"/><path d="M0 4.5L-4.4-5.6M0 4.5L-1.5-7.3M0 4.5L1.5-7.3M0 4.5L4.4-5.6M-2.6 4.6h5.2" '
      + 'stroke="currentColor" stroke-width=".9" fill="none"/></g>',
  };
  const TINTAS = ["var(--viaje-tinta-azul)", "var(--viaje-tinta-roja)", "var(--viaje-tinta-verde)", "var(--viaje-tinta-morada)"];
  const GIRO_SELLO = [-12, 8, -4, 14, -9, 5];
  const escSvg = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  /** El sello de tinta de una casilla (rotado, de una de 4 tintas) o, sin fecha, un círculo punteado con el nombre. */
  function casillaSVG(c, i) {
    if (!c.fecha) {
      return '<svg viewBox="0 0 80 80" aria-hidden="true"><circle cx="40" cy="38" r="25" fill="none" stroke="var(--viaje-cred-borde)" '
        + 'stroke-width="1.4" stroke-dasharray="3 4"/><text x="40" y="42" text-anchor="middle" font-size="9" '
        + `fill="var(--viaje-cred-tenue)">${escSvg(c.corto)}</text></svg>`;
    }
    const oval = i % 3 === 1;
    const borde = oval ? '<ellipse rx="30" ry="22" fill="none" stroke="currentColor" stroke-width="2"/>'
      : '<circle r="27" fill="none" stroke="currentColor" stroke-width="2.2"/>'
        + '<circle r="23" fill="none" stroke="currentColor" stroke-width=".8"/>';
    const lines = nameLines(c.corto);
    const two = lines.length > 1;
    const baseline = oval ? 13 : 15;
    const texts = lines.map((line, k) => nameText(line, two ? baseline - 7 + 7 * k : baseline, two ? 7 : 7.5)).join("");
    return '<svg viewBox="0 0 80 80" aria-hidden="true">'
      + `<g transform="translate(40 40) rotate(${GIRO_SELLO[i % 6]})" style="color:${TINTAS[c.tinta % 4]}" opacity=".9">`
      + `${borde}<g transform="translate(0 ${two ? -9 : -4})">${FIG[c.figura] || FIG.concha}</g>${texts}</g></svg>`;
  }
  /** The name on a sticker: two words go on two lines («SAN» / «QUINTÍN»), so a long name never runs over the ring. */
  const nameLines = (name) => {
    const words = String(name).toUpperCase().split(" ");
    return words.length === 2 && name.length > 8 ? words : [words.join(" ")];
  };
  const MAX_NAME_WIDTH = 36;   // the chord of the ring at the baseline of the name, in the 80-unit sticker
  /** One line of the name; squeezed to the ring when it would be wider (about 5.2 units per letter at this size). */
  function nameText(line, y, size) {
    const tooWide = line.length * 5.2 * (size / 7.5) > MAX_NAME_WIDTH;
    const fit = tooWide ? ` textLength="${MAX_NAME_WIDTH}" lengthAdjust="spacingAndGlyphs"` : "";
    const look = `text-anchor="middle" font-size="${size}" font-weight="700" letter-spacing=".4"`;
    return `<text y="${y}" ${look}${fit} fill="currentColor">${escSvg(line)}</text>`;
  }
  /** La credencial: una casilla por lugar; tocar una escribe su `dice` en un renglón de altura fija. */
  function credencialNodo(c) {
    const dice = h("p", { class: "cred-dice", "aria-live": "polite" }, T("sitio.viaje.cred_toca"));
    const caja = c.casillas.map((x, i) => {
      const b = h("button", { type: "button", class: "cred-caja", "aria-label": x.dice, onclick: () => dice.replaceChildren(x.dice) });
      b.innerHTML = casillaSVG(x, i);
      return b;
    });
    const header = h("header", {}, h("b", {}, c.titulo || T("sitio.viaje.cred_t")), h("span", {}, c.cuenta));
    return h("div", { class: "cred" }, header, h("div", { class: "cred-rejilla" }, caja), dice);
  }
  /** La hoja de la Compostela (o la Fisterrana): un recuerdo de la app, no el documento oficial. */
  function verCompostela(clave, x) {
    const fis = clave === "fisterrana";
    const concha = h("span", { class: "compo-concha", "aria-hidden": "true" });
    concha.innerHTML = typeof CORREDOR !== "undefined" ? CORREDOR.pieza("concha_oro") : "";
    const hoja = h("div", { class: "compo" },
      h("span", { class: "s" }, T("sitio.viaje.compo_marca")),
      h("span", { class: "t" }, T(fis ? "sitio.viaje.fister_t" : "sitio.viaje.compo_t")),
      h("span", { class: "s" }, T("sitio.viaje.compo_ruta")),
      h("p", {}, T("sitio.viaje.compo_consta")),
      h("span", { class: "n" }, x.nombre),
      h("p", {}, x.texto),
      concha,
      h("small", {}, T(fis ? "sitio.viaje.fister_leyenda" : "sitio.viaje.compo_leyenda")));
    const dialog = DS.dialogo({ titulo: T(fis ? "sitio.viaje.fister_t" : "sitio.viaje.compo_t"), cuerpo: [hoja] });
    dialog.classList.add("dialogo-compo");
    const onLeave = () => dialog.close();
    window.addEventListener("hashchange", onLeave);
    dialog.addEventListener("close", () => {
      window.removeEventListener("hashchange", onLeave);
      dialog.remove();
    });
    document.body.append(dialog);
    dialog.showModal();
  }

  // ── escenas: cuáles salen solas (una vez por teléfono) y repetirlas ──
  /** ids de los sellos que este teléfono no ha visto Y que Python marca como de hoy o ayer (`reciente`): lo más viejo nunca sale solo,
   *  tampoco en un teléfono nuevo (queda en el pasaporte). `visto`: arreglo guardado o null. `slots`: {id: sello}. */
  const nuevos = (orden, slots, visto) =>
    orden.filter((id) => slots[id] && slots[id].reciente && (visto === null || !visto.includes(id)));
  const llaveCuenta = () => {
    const boot = (typeof ui === "function" ? ui() : {}).primer_inicio || {};
    const llave = (boot.barras || {}).llave;
    return llave === undefined ? null : llave;
  };
  const llaveSellos = () => (llaveCuenta() === null ? null : `viaje-sellos-${llaveCuenta()}`);
  // arreglo | null (no hay o está roto) | undefined (el teléfono no deja leer)
  const leerVistos = (llave) => {
    let raw;
    try { raw = localStorage.getItem(llave); } catch (e) { return undefined; }
    try {
      const saved = JSON.parse(raw);
      return Array.isArray(saved) ? saved : null;
    } catch (e) { return null; }
  };
  const guardarVistos = (llave, ids) => {
    try { localStorage.setItem(llave, JSON.stringify(ids)); } catch (e) { /* sin almacenamiento: no salen solas */ }
  };
  /** Una escena de una ruta y sentido en un viaje (`quien` = "p" el personal, "g<id>" el de un grupo), en este teléfono. */
  const llaveEscena = (quien, ruta, tipo, sentido, veces) => {
    if (llaveCuenta() === null) return null;
    // repeating a route (2nd time on) is a new arrival
    const again = veces >= 2 ? `-${veces}` : "";
    return `viaje-escena-${llaveCuenta()}-${quien}-${ruta}${deSentido(sentido)}-${tipo}${again}`;
  };
  /** La ruta (o el hueco del pasaporte) `x` como se ve en ese sentido: en el regreso la meta es la ciudad de inicio (`ini`) y las escenas
   *  son las suyas; el sello que cae es el de la ruta (`sello`), que es uno solo. */
  function lado(x, sentido, ini) {
    const way = sentido === "regreso" ? "regreso" : "ida";
    const y = { ...x, sentido: way, vista: (x.sentidos || {})[way] || x.vista };
    return way === "ida" ? y : { ...y, nombre: ini.nombre, dibujo: ini.dibujo, sello: x.dibujo, escenas: x.escenas_regreso || {} };
  }
  const REGRESO = "#regreso";   // en lo visto del pasaporte, el regreso de un sello se anota aparte
  /** The id of one arrival in what the phone has seen: the stamp (and way) for the first time, `#<n>` from the n-th time on (n = idas
   *  or regresos). */
  const idVisto = (sid, sentido, veces) => sid + (sentido === "regreso" ? REGRESO : "") + (veces >= 2 ? `#${veces}` : "");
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
   *  los sellos que no necesitan escena). `anotar` deja vistos todos los nuevos: nunca salen en cadena. Lo ya visto en el mapa de un
   *  grupo no cuenta. El regreso de un sello se anota aparte y, en un teléfono nuevo, no sale (el sello no dice cuándo fue). */
  function llegadaPendiente(pas) {
    const llave = llaveSellos();
    if (!llave || !pas) return null;
    const vistos = leerVistos(llave);
    if (vistos === undefined) return null;
    const slots = {};
    // sello id -> the id of its «ida» slot
    const porSello = {};
    pas.hojas.forEach((x) => x.sellos.forEach((q) => {
      if (q.hecho && !q.de_paso) {
        porSello[q.id] = idVisto(q.id, "ida", q.idas);
        slots[porSello[q.id]] = { sello: q, sentido: "ida", veces: q.idas, escenas: q.escenas, reciente: q.reciente };
      }
    }));
    const idas = pas.orden.filter((id) => porSello[id]).map((id) => porSello[id]);
    const regresos = idas.filter((id) => (slots[id].sello.escenas_regreso || {}).llegada).map((id) => {
      const q = slots[id].sello;
      const rid = idVisto(q.id, "regreso", q.regresos);
      slots[rid] = { sello: q, sentido: "regreso", veces: q.regresos, escenas: q.escenas_regreso, reciente: !!q.reciente_regreso };
      return rid;
    });
    const orden = [...idas, ...regresos];
    const deSello = (id) => {
      const { sello, sentido, veces } = slots[id];
      return llaveEscena(sello.id.split("/")[2], sello.ruta, "llegada", sentido, veces);
    };
    const faltan = nuevos(orden, slots, vistos).filter((id) => (slots[id].escenas || {}).llegada && sinVer(deSello(id)));
    if (!faltan.length) {
      if (vistos === null || orden.some((id) => !vistos.includes(id))) guardarVistos(llave, orden);
      return null;
    }
    const { sello, sentido, veces } = slots[faltan[faltan.length - 1]];
    const anotar = () => {
      guardarVistos(llave, orden);
      faltan.forEach((id) => anotarEscena(deSello(id)));
    };
    return { sello, sentido, veces, anotar };
  }

  /** Abre el video de la ruta `x` ({id, nombre, km, dibujo, escenas, sentido}, ya vista en su sentido: `lado`) desde la parte `tipo`; al
   *  verla (terminar o cerrar) queda anotada. Solo trae lo desbloqueado: de lo demás el botón sale apagado. `o`: { quien, grupo, lista y
   *  resto (los corredores), volver, hasta y auto (ver ESCENAS.abrir), alVer(), alCerrar() }. false si no se pudo abrir. */
  function verEscena(tipo, x, o) {
    const datos = (t) => (x.escenas[t] ? {
      tipo: t, id: x.escenas[t], nombre: x.nombre, km: x.km, arte: dib(x.dibujo), sello: dib(x.sello || x.dibujo),
      grupo: !!o.grupo, corredores: o.lista, resto: o.resto,
    } : null);
    // a dónde llega (en el regreso, `nombre` ya es a dónde se regresa) y cuántos km faltan según lo que se ve de esa ruta
    const falta = x.vista && typeof x.vista.km === "number" && x.km > 0 && x.vista.km < x.km
      ? Math.max(1, Math.ceil(x.km - x.vista.km)) : null;
    const onSeen = () => {
      anotarEscena(llaveEscena(o.quien, x.id, tipo, x.sentido, tipo === "llegada" ? o.veces : undefined));
      // one seen-marker for both places: the arrival card of Hoy (`ui.*.llegada.id`) does not open again after this scene
      if (tipo === "llegada" && typeof CELEBRA_HOY !== "undefined") {
        CELEBRA_HOY.marcarLlegada([o.quien, x.id, x.sentido || "ida", o.veces || 1].join("-"));
      }
      if (o.alVer) o.alVer();
    };
    return typeof ESCENAS !== "undefined" && !!ESCENAS.abrir({
      salida: datos("salida"), llegada: datos("llegada"), desde: tipo, hasta: o.hasta, destino: x.nombre, falta_km: falta, auto: !!o.auto,
      volver: o.volver, onCerrar: o.alCerrar, onVisto: onSeen,
    });
  }
  /** La que sale sola en esta pintada (nunca más de una). `s`: { tipo, x (la ruta), quien, grupo, lista, resto, enMapa (antes corre en el
   *  mapa hasta la meta), alVer }. `listo`: ya se cerró (o no hizo falta) y el mapa queda como siempre. */
  const salioSola = new Set();   // scenes that already opened by themselves in this page load: a repaint never opens one again
  const escenaSola = (s) => Object.assign(s, {
    lanzada: false,
    listo: false,
    lanzar(alCerrar) {
      if (s.lanzada) return;
      s.lanzada = true;
      const cerrar = () => {
        s.listo = true;
        if (alCerrar) alCerrar();
      };
      const llave = llaveEscena(s.quien, s.x.id, s.tipo, s.x.sentido, s.tipo === "llegada" ? s.veces : undefined);
      if (salioSola.has(llave) || !sinVer(llave)) { cerrar(); return; }
      salioSola.add(llave);
      if (!verEscena(s.tipo, s.x, { ...s, auto: s.tipo === "salida", alCerrar: cerrar })) cerrar();
    },
  });
  const hayEscenas = () => typeof ESCENAS !== "undefined" && !ESCENAS.abierta();
  /** La salida de la ruta en curso, si este teléfono no la ha visto. */
  function salidaSola(d, de) {
    const r = d.estado === "en_camino" && d.ruta ? d.rutas.find((q) => q.id === d.ruta.id) : null;
    const x = r ? lado(r, r.sentido, d.mapa.inicio) : null;
    const unseen = x && (x.escenas || {}).salida && sinVer(llaveEscena(de.quien, x.id, "salida", x.sentido));
    return unseen ? escenaSola({ tipo: "salida", hasta: "salida", x, ...de, ...de.quienes(x) }) : null;
  }
  /** Tu viaje: primero una llegada nueva de tu pasaporte (aunque ya vayas en otra ruta o sea de un grupo); si no, la salida. */
  function solaPersonal(d, quienes) {
    if (!hayEscenas()) return null;
    const p = llegadaPendiente(d.pasaporte);
    if (!p) return salidaSola(d, { quien: "p", grupo: false, quienes });
    const q = p.sello;
    const aqui = d.estado === "llego" && !!d.ruta && q.id === `${d.pais.id}/${d.ruta.id}/p` && (d.ruta.sentido || "ida") === p.sentido;
    // an arrival only plays by itself on its own «llegaste» screen: never on top of the route picker (or of another route's map);
    // from there it opens only when the person taps the stamp
    if (!aqui) return salidaSola(d, { quien: "p", grupo: false, quienes });
    const x = aqui ? lado(d.rutas.find((r) => r.id === d.ruta.id), p.sentido, d.mapa.inicio)
      : lado({ ...q, id: q.ruta }, p.sentido, q.inicio);
    return escenaSola({
      tipo: "llegada", x, quien: q.id.split("/")[2], grupo: !!q.grupo, veces: p.veces, ...quienes(x), enMapa: aqui, alVer: p.anotar,
    });
  }
  /** El viaje del grupo: la llegada de la ruta recién terminada (o de una que este teléfono venía siguiendo y ya cambiaron); si no, la
   *  salida. */
  function solaGrupo(d, quien, quienes) {
    if (!hayEscenas()) return null;
    // un sello de grupo ya visto en el viaje personal no se repite
    const vistos = (llaveSellos() && leerVistos(llaveSellos())) || [];
    // the passport stamps by id: how many times each way was done (a repeat is a new arrival)
    const sellos = {};
    ((d.pasaporte || {}).hojas || []).forEach((hoja) => (hoja.sellos || []).forEach((q) => { sellos[q.id] = q; }));
    const idSello = (x) => `${d.pais.id}/${x.id}/${quien}`;
    const vecesDe = (x) => {
      const q = sellos[idSello(x)];
      return q ? (x.sentido === "regreso" ? q.regresos : q.idas) : 1;
    };
    const reciente = (x) => {
      const sello = sellos[idSello(x)] || {};
      return !!(x.sentido === "regreso" ? sello.reciente_regreso : sello.reciente);
    };
    const nueva = (x) => !!(x.escenas || {}).llegada && reciente(x) && !vistos.includes(idVisto(idSello(x), x.sentido, vecesDe(x)))
      && sinVer(llaveEscena(quien, x.id, "llegada", x.sentido, vecesDe(x)));
    const todas = d.rutas.flatMap((r) => ["ida", "regreso"].map((s) => lado(r, s, d.mapa.inicio)));
    const actual = (x) => !!d.ruta && x.id === d.ruta.id && x.sentido === (d.ruta.sentido || "ida");
    const aqui = d.estado === "llego" ? todas.find(actual) : null;
    const seguida = (x) => {
      const llave = llaveKm(quien, x.id, x.sentido);
      const km = llave ? leerKm(llave) : null;
      return typeof km === "number" && km < x.km;
    };
    const x = aqui && nueva(aqui) ? aqui : todas.find((r) => !actual(r) && seguida(r) && nueva(r));
    if (!x) return salidaSola(d, { quien, grupo: true, quienes });
    return escenaSola({ tipo: "llegada", x, quien, grupo: true, veces: vecesDe(x), ...quienes(x), enMapa: x === aqui });
  }
  /** Llama `fn` una vez cuando `nodo` se ve (si ya te fuiste a otra pantalla, al regresar). Devuelve cómo cancelarlo. */
  function cuandoSeVea(nodo, fn) {
    if (typeof IntersectionObserver === "undefined") {
      const t = setTimeout(() => { if (nodo.isConnected !== false) fn(); });
      return () => clearTimeout(t);
    }
    const observer = new IntersectionObserver((entries) => {
      if (entries[entries.length - 1].isIntersecting && nodo.isConnected) {
        observer.disconnect();
        fn();
      }
    });
    observer.observe(nodo);
    return () => observer.disconnect();
  }
  const ICONO_ESCENA = { salida: '<path d="M8 5.5v13l10.5-6.5z" fill="currentColor"/>',
    llegada: '<path d="M6 21V4M6 5h12l-3 4 3 4H6" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
      + 'stroke-linejoin="round"/>' };
  /** Los botones para repetir lo desbloqueado de la ruta `x` (de lo bloqueado no hay botón). `marcado`: los del regreso cuando salen
   *  junto a los de ida (el pasaporte): llevan «⇄». */
  function botonesRepetir(x, alTocar, marcado) {
    const fin = marcado ? "_regreso" : "";
    return ["salida", "llegada"].filter((t) => typeof ESCENAS !== "undefined" && (x.escenas || {})[t]).map((t) => {
      const icono = h("span", { "aria-hidden": "true" });
      icono.innerHTML = `<svg viewBox="0 0 24 24" focusable="false">${ICONO_ESCENA[t]}</svg>`;
      const b = h("button", {
        type: "button", class: "v-rep-b", id: "v-rep-" + t + (marcado ? "-regreso" : ""), "data-tipo": t,
        "aria-label": T("sitio.viaje.esc_rep_" + t + fin), onclick: () => alTocar(t, b),
      }, icono, h("small", {}, (marcado ? "⇄ " : "") + T("sitio.viaje.esc_corto_" + t)));
      return b;
    });
  }
  // lo que usa viaje.js
  return {
    botonesRepetir, cuandoSeVea, giroDe, lado, llegadaPendiente, nuevos, pasaporteNodo, selloSVG, solaGrupo, solaPersonal, verEscena,
  };
})();
