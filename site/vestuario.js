// El vestuario del monito (docs/PLAN_VESTUARIO.md): el dibujo de cada cosa que se gana en un lugar y las regiones del cuerpo donde puede ir. Solo datos y
// dibujos (SVG a mano, sin librerías); colores solo con variables de tokens.css (--viaje-obj-*, --viaje-mono-*). Lo pinta corredor.js: `quien.viste` = ids de
// cosa (los de viaje/vestuario/*.yaml; una prueba exige un dibujo por cosa y ninguno de sobra). Zona nueva = sus dibujos aquí. Muestra aprobada:
// docs/muestras/vestuario_*.html y mi_monito.html (fuente: docs/muestras/vestuario_fuente/).
// CONVENCIÓN: un solo catálogo por parte del cuerpo. `COSAS` tiene una sección por ranura, en el orden de `ORDEN`, sin importar de qué zona sea la cosa
// (Yucatán, Holanda, Camino...); una mejora va justo después de su base. Zona nueva = agrega sus cosas dentro de las secciones de sus ranuras (no abras una
// sección por zona). Las ranuras son las de `viaje.RANURAS` (Python; la prueba del vestuario exige las mismas). Las regiones y los tamaños de cada
// ranura están en un solo lugar: la tabla «TAMAÑOS FIJOS POR RANURA» de abajo y `REGIONES`.
const VESTUARIO = (() => {
  // ══ El vestuario (docs/PLAN_VESTUARIO.md 2, 6a, 6c) ══
  // `monito` (el cabezón de siempre, Hoy/mapa/grupo) y `figura` (cabeza chica, cuello, brazos y piernas largos: «Mi monito»; 5 cabezas de alto).
  // Los dos comparten el catálogo de cosas: cada cosa se dibuja una vez en el marco de su parte del cuerpo (ver vest_helpers) y cada cuerpo dice dónde está cada marco.
  const CAPAS = ["atras", "brazo", "medio", "frente", "arriba"];   // brazo: lo que va en el brazo de atrás (pulsera), encima de él y debajo del torso
  const ORDEN = ["espalda", "torso", "hombros", "cintura", "pecho", "cuello", "pies", "muneca", "cabeza", "mano"];   // en este orden se pintan las cosas puestas
  const MINI = new Set(["cabeza", "espalda", "hombros", "torso"]);   // nivel mini (mapa, pelotón apretado): solo lo que se lee de lejos
  // ══ Vestuario: cada cosa se dibuja UNA vez en el marco de su parte del cuerpo (docs/PLAN_VESTUARIO.md 6a, 6c) ══
  // Marcos (cada cuerpo dice dónde está cada uno en cada pose: traslación, giro y escala; la cosa se acomoda sola):
  //   cabeza  origen en el centro de la cara, unidad = radio / 15 (el monito mide 15). Los sombreros se APOYAN arriba (y <= -9.5): pueden tapar la franja blanca y el borde del aro, nunca la cara.
  //   cuello  origen en la base del cuello (el hombro), sigue al tronco; +y baja por el pecho.
  //   tronco  origen en el hombro, +y baja hacia la cadera (largo `d.L`), +x es el frente, -x la espalda; sigue la inclinación. El torso es una cápsula de radio 6.
  //   muneca  la muñeca de ATRÁS (la que no lleva reloj): origen al 74 % del antebrazo, +x = la dirección del antebrazo.
  //   mano    la mano de atrás (la del bastón): origen en la mano, sin giro; `d.suelo` = de la mano al piso.
  //   pie0 / pie1  cada pie, sin giro.
  // TAMAÑOS FIJOS POR RANURA (en unidades de su marco; el torso mide 12 de ancho y `d.L` + 12 de alto, la cabeza 30 de diámetro):
  //   ranura    ancho x alto máximos                      cómo se agarra
  //   cabeza    36 x 19 (1.2 x el diámetro, sobre la cara) se apoya arriba; tapa la franja y el borde del aro, nunca la cara
  //   cuello    14 x 7                                    rodea el cuello
  //   hombros   cápsula del torso (+1.2) / capa 22 x 26   sigue el contorno redondeado de tronco y hombros; la capa cae por detrás
  //   torso     10 de ancho, de hombro a cadera           estampado sobre el cuerpo
  //   pecho     10 x 5 (botón, medalla, lentes)           cordón o cinta desde el cuello, o pegado a la playera
  //   espalda   10.5 x 15 (nada más alto que el tronco)   asoma 10 por la espalda; correa sobre el hombro; lo que cuelga, de un cordón
  //   cintura   cinturón 13 de largo; hebilla o bolsa 5   cinturón sobre la cadera; todo cuelga de él
  //   muneca    banda de 2.6 x 6.4 (como la correa del reloj) rodea el antebrazo de atrás
  //   mano      bastón 3 de ancho; mejoras de 4 a 7       la mano lo toma; lo demás cuelga de él con cordón o lazo
  //   pies      cada zapato dentro de 12 x 12             en el pie
  //   mejora    siempre más chica que su base (<= 70 %) y sin taparla, agarrada a ella (cordón, lazo o encima)
  // Una cosa tiene 2 o 3 colores de los tokens, el mismo contorno oscuro (1.2) y como mucho un brillo. NINGUNA cosa lleva halo propio: el único borde
  // blanco lo pinta `cuerpo()` una vez para toda la silueta (cuerpo y cosas juntos) con `silueta()`.
  // `d` = {L, suelo} del cuerpo; una cosa puede ser texto o función de `d`. Capas: atras | brazo | medio | frente | arriba.
  // Parte: {capa, marco, svg, detalle?: solo en la figura grande, mece?: [grados, px, py]: se mece al correr}.
  const token = (pref) => (n) => `var(--${pref}${n})`, V = token("viaje-obj-"), MONO = token("viaje-mono-");   // (--viaje-obj-<n> y --viaje-mono-<n>: los revisa la prueba del vestuario)
  const R = (r, partes) => ({ r, partes }), MEJ = (sobre, partes) => ({ sobre, partes });
  const TUL = (x, y, k, r) => `<g transform="translate(${x} ${y}) rotate(${r}) scale(${k})"><path d="M0 11V0" stroke="${V("tallo")}" stroke-width="2" stroke-linecap="round"/><path d="M-6-10c0 7 2.5 11 6 11s6-4 6-11l-3 2.5-3-4-3 4z" fill="${V("tulipan")}" stroke="${V("tulipan-borde")}" stroke-width="1.3" stroke-linejoin="round"/></g>`;
  const COLLAR = () => { let s = ""; for (let i = 0; i < 7; i++) s += `<circle cx="${(-5 + 10 * i / 6).toFixed(1)}" cy="${(-2.6 + 3.4 * Math.sin(Math.PI * i / 6)).toFixed(1)}" r="1.3" fill="${V("tallo")}" stroke="${V("cuero-borde")}" stroke-width=".6"/>`; return s + `<circle cx="0" cy="2.4" r="1.5" fill="${V("tallo")}" stroke="${V("cuero-borde")}" stroke-width=".8"/>`; };
  const BUFANDA = (c, b) => `<rect x="-6.5" y="-3.2" width="13" height="5.6" rx="2.8" fill="${c}" stroke="${b}" stroke-width="1"/><path d="M-3.2-2.6v4.4M.6-2.8v4.8M4.2-2.6v4.4" stroke="${V("blanco")}" stroke-width="1"/>`;
  // Un patín chico (5 de ancho): bota blanca y cuchilla; cuelga de su cordón por arriba (origen = donde se amarra).
  const SKATE = (x, y, r) => `<g transform="translate(${x} ${y}) rotate(${r}) scale(.85)"><path d="M-2 0h3.6v3.2l2.2 1v1.6h-5.8z" fill="${V("blanco")}" stroke="${V("gorra-borde")}" stroke-width="1" stroke-linejoin="round"/><path d="M-2.6 6.8h7.4" stroke="${V("gorra")}" stroke-width="1.2" stroke-linecap="round"/><path d="M-1.2 5.8v1M2.6 5.8v1" stroke="${V("gorra-borde")}" stroke-width=".8"/></g>`;
  const PIE = (svg) => [{ capa: "frente", marco: "pie0", svg }, { capa: "frente", marco: "pie1", svg }];
  // Un estampado de playera: sigue la cápsula del torso (11.4 sobre 12), de hombro a cadera, con contorno oscuro.
  const ESTAMPA = (relleno, borde, extra = "") => (d) => `<path d="M0 .6V${d.L - .6}" stroke="${borde}" stroke-width="11.6" stroke-linecap="round"/><path d="M0 .6V${d.L - .6}" stroke="${relleno}" stroke-width="9.6" stroke-linecap="round"/>` + (typeof extra === "function" ? extra(d) : extra);
  // La pulsera: una banda delgada (2.6) que rodea el antebrazo de atrás, como la correa del reloj en el otro brazo.
  const BANDA = "M0-3.2V3.2";
  const PULSERA = (dentro) => `<path d="${BANDA}" fill="none" stroke="${V("gorra-borde")}" stroke-width="3.8" stroke-linecap="butt"/>` + dentro;
  const PULSERA7 = () => PULSERA(["banda", "calabaza", "cubo", "tallo", "vidrio", "delft", "flor1"].map((c, i) => `<path d="M0 ${(-3.2 + i * 6.4 / 7).toFixed(2)}V${(-3.2 + (i + 1) * 6.4 / 7).toFixed(2)}" fill="none" stroke="${V(c)}" stroke-width="2.6"/>`).join(""));
  // Camino de Santiago: colores y piezas sueltas
  const OB = (n) => V(n), DORADO = "var(--viaje-dorado)", DORADO_FONDO = "var(--viaje-dorado-fondo)";
  const O = OB;
  const concha = (x, y, k, oro) => {
    const rel = oro ? DORADO : O("concha"), borde = oro ? DORADO_FONDO : O("concha-borde");
    return `<g transform="translate(${x} ${y}) scale(${k})"><path d="M0 4.5L-6.3-1.8Q-6.6-7.4 0-7.6Q6.6-7.4 6.3-1.8Z" fill="${rel}" stroke="${borde}" stroke-width="1.2" stroke-linejoin="round"/><path d="M0 4.5L-4.4-5.6M0 4.5L-1.5-7.3M0 4.5L1.5-7.3M0 4.5L4.4-5.6" stroke="${borde}" stroke-width=".8" fill="none"/><path d="M-2.6 4.6h5.2" stroke="${borde}" stroke-width="1.4"/></g>`;
  };
  const BOTA = `<path d="M-0.6-5L0 0L5 0" fill="none" stroke="${O("cuero-borde")}" stroke-width="8.4" stroke-linecap="round" stroke-linejoin="round"/><path d="M-0.6-5L0 0L5 0" fill="none" stroke="${O("cuero")}" stroke-width="6.2" stroke-linecap="round" stroke-linejoin="round"/><path d="M-2.6 2.9H7.6" stroke="${O("cuero-borde")}" stroke-width="1.6" stroke-linecap="round"/>`;
  // Lentes colgados de la playera (ranura pecho): un cordón en V desde el cuello; se ven completos con o sin foto.
  const LENTES = (lente, aro, grosor) => `<g transform="translate(2.2 6.3)"><path d="M-2.8-1.6L0-3.4L2.8-1.6" fill="none" stroke="${aro}" stroke-width=".8" stroke-linejoin="round"/><g fill="${lente}" stroke="${aro}" stroke-width="${grosor}"><circle cx="-2.8" cy="0" r="1.9"/><circle cx="2.8" cy="0" r="1.9"/></g><path d="M-.9-.3Q0-1 .9-.3" fill="none" stroke="${aro}" stroke-width=".9"/></g>`;
  // Un sombrero: ala (elipse de 36 de ancho = 1.2 x la cabeza) apoyada sobre la frente y copa encima.
  const ALA = (rx, ry, rel, borde, cy = -12) => `<ellipse cx="0" cy="${cy}" rx="${rx}" ry="${ry}" fill="${rel}" stroke="${borde}" stroke-width="1.2"/>`;
  // Baja California (cowboy set; tokens `--viaje-obj-vaq-*`): hat, bandana, vest, belt with buckle and boots.
  // Each one stays inside the region of its slot.
  const VQ = (n) => V("vaq-" + n);
  const LINE = (c, w) => `fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"`;
  const SOLID = (fill, line, w = 1) => `fill="${fill}" stroke="${line}" stroke-width="${w}" stroke-linejoin="round"`;
  const HAT_CROWN = "M-10.5-12Q-11.4-25 -6-26Q0-22.6 6-26Q11.4-25 10.5-12Q0-9.8 -10.5-12Z";
  const COWBOY_HAT = ALA(18, 3.2, VQ("ala"), VQ("borde"), -12.2)
    + `<path d="${HAT_CROWN}" ${SOLID(VQ("paja"), VQ("borde"), 1.2)}/>`
    + `<path d="M-10.6-14.2Q0-11.8 10.6-14.2" ${LINE(VQ("bota-borde"), 2.6)}/>`
    + `<path d="M-3.6-18.2Q0-16.6 3.6-18.2" ${LINE(VQ("borde"), .9)}/>`
    + `<rect x="2.4" y="-15.6" width="3.4" height="2.6" rx=".7" ${SOLID(VQ("oro"), VQ("oro-borde"), .7)}/>`;
  const NECKERCHIEF = `<path d="M-5.4-3.2H6.4L.5 3.2Z" ${SOLID(VQ("rojo"), VQ("bota-borde"))}/>`
    + `<circle cx="6" cy="-2.4" r="1.3" ${SOLID(VQ("rojo"), VQ("bota-borde"), .8)}/>`;
  const DOT = (x, y) => `<circle cx="${x}" cy="${y}" r=".8"/>`;
  const NECKERCHIEF_DOTS = `<g fill="${VQ("crema")}">${DOT(-2.6, -1.6)}${DOT(1.6, -1.8)}${DOT(4, -1.4)}${DOT(.6, .8)}</g>`;
  const VEST_LEFT = (l) => `M-5.6-2V${l - .6}Q-5.6 ${l + .8} -4 ${l + .8}H-1.2L-1.4 2.2L-3.2-3Q-4.6-3.4 -5.6-2Z`;
  const VEST_RIGHT = (l) => `M5.6-2V${l - .6}Q5.6 ${l + .8} 4 ${l + .8}H1.2L1.4 2.2L3.2-3Q4.6-3.4 5.6-2Z`;
  const VEST_PANELS = (l) => `<path d="${VEST_LEFT(l)} ${VEST_RIGHT(l)}" ${SOLID(VQ("chaleco"), VQ("bota-borde"), .9)}/>`;
  const BUTTON = (x) => `<circle cx="${x}" cy="4" r=".9" ${SOLID(VQ("oro"), VQ("oro-borde"), .5)}/>`;
  const VEST_POCKETS = (l) => `<path d="M-4.6 ${l - 3.4}H-2.2M2.2 ${l - 3.4}H4.6" ${LINE(VQ("bota-borde"), .7)}/>`;
  const VEST_DETAIL = (l) => BUTTON(-2.4) + BUTTON(2.4) + VEST_POCKETS(l);
  const BELT_STRAP = (l, c, w) => `<path d="M-6.4 ${l - .4}H6.4" stroke="${c}" stroke-width="${w}"/>`;
  const BELT_BUCKLE = (l) => BELT_STRAP(l, VQ("bota-borde"), 3.6) + BELT_STRAP(l, VQ("bota"), 2.2)
    + `<rect x="1" y="${l - 2.2}" width="5.4" height="4.4" rx="1.4" ${SOLID(VQ("oro"), VQ("oro-borde"))}/>`;
  const BELT_HOLE = (l) => `<rect x="2.4" y="${l - 1}" width="2.6" height="2" rx=".6" ${SOLID("none", VQ("oro-borde"), .6)}/>`;
  const BELT_DETAIL = (l) => BELT_HOLE(l)
    + `<path d="M-5 ${l - .4}h1M-3 ${l - .4}h1" ${LINE(VQ("crema"), .6)}/>`;
  const BOOT_LEG = "M-.8-5.2L0-.6L6.4-.4";
  const COWBOY_BOOT = `<path d="${BOOT_LEG}" ${LINE(VQ("bota-borde"), 8.4)}/><path d="${BOOT_LEG}" ${LINE(VQ("bota"), 6.2)}/>`
    + `<path d="M-3.4-4.4H2" stroke="${VQ("crema")}" stroke-width="1.3"/><path d="M-3.4 2.6H1.2V4.4H-3.4Z" fill="${VQ("bota-borde")}"/>`
    + `<path d="M4.4-1.8Q6.4-1 8.4-.4" ${LINE(VQ("crema"), .7)}/>`;
  const COSAS = {
    // ── ESPALDA: nada más alta que el tronco; asoma 10 por la espalda; siempre con correa o cordón ──
    hamaca: R("espalda", [{ capa: "atras", marco: "tronco", mece: [3, -8, 0], svg: `<rect x="-15.8" y=".2" width="8.4" height="11.6" rx="3.8" fill="${V("blanco")}" stroke="${V("gorra-borde")}" stroke-width="1.2"/><path d="M-13.4 .8V11.2M-11.6 .8V11.2" stroke="${V("tulipan")}" stroke-width="1.5"/><path d="M-12.5 .8V11.2" stroke="${V("delft")}" stroke-width="1.2"/><path d="M-15.8 3.6h8.4M-15.8 8.6h8.4" stroke="${V("cuero-borde")}" stroke-width="1"/>` },
      { capa: "medio", marco: "tronco", svg: `<path d="M-8 .6Q-5.2 2.4-6.2 7" fill="none" stroke="${V("cuero-borde")}" stroke-width="1.6" stroke-linecap="round"/>` }]),
    mochila_cubo: R("espalda", [{ capa: "atras", marco: "tronco", svg: `<path d="M-16.6 1.2L-15.2-1.6H-6.2L-7.6 1.2Z" fill="${V("paja2")}" stroke="${V("cubo-borde")}" stroke-width="1.2" stroke-linejoin="round"/><rect x="-16.6" y="1.2" width="9" height="10.6" rx=".8" fill="${V("cubo")}" stroke="${V("cubo-borde")}" stroke-width="1.2"/><rect x="-14.1" y="4.2" width="4" height="4" fill="${V("vidrio")}" stroke="${V("cubo-borde")}" stroke-width="1"/>` },
      { capa: "medio", marco: "tronco", svg: `<path d="M-6.8-1.2Q-5.4 2.4-6.2 7" fill="none" stroke="${V("cubo-borde")}" stroke-width="1.7" stroke-linecap="round"/>` }]),
    patines: R("espalda", [{ capa: "atras", marco: "tronco", mece: [8, -8, 0], svg: `<path d="M-6.6-.2Q-10.8-2.4-14 2.4" fill="none" stroke="${V("gorra-borde")}" stroke-width="1.1" stroke-linecap="round"/><path d="M-10.6 -1.3V3.4M-14.4 2.2V4.4" stroke="${V("gorra-borde")}" stroke-width=".9"/>` + SKATE(-10.4, 3.2, -6) + SKATE(-14.2, 4.2, 8) }]),
    // mochila: 10.2 x 14 (menos que el tronco), con correa sobre el hombro
    mochila: R("espalda", [{ capa: "atras", marco: "tronco", svg: `<rect x="-16.8" y="-1.5" width="10.2" height="14" rx="3" fill="${O("mochila")}" stroke="${O("mochila-borde")}" stroke-width="1.2"/><path d="M-16.8 4H-6.6" stroke="${O("mochila-borde")}" stroke-width=".9"/>` },
      { capa: "atras", marco: "tronco", detalle: true, svg: `<rect x="-15.2" y="7.2" width="7" height="4" rx="1" fill="none" stroke="${O("mochila-borde")}" stroke-width=".8"/>` },
      { capa: "medio", marco: "tronco", svg: `<path d="M-6.8-1.2Q-5.4 2.4-6.2 7" fill="none" stroke="${O("mochila-borde")}" stroke-width="1.7" stroke-linecap="round"/>` }]),
    // torre: chica (5 x 5), cuelga de un cordón desde el fondo de la mochila
    torrecita: MEJ("mochila", [{ capa: "atras", marco: "tronco", mece: [9, -10.4, 12.5], svg: `<path d="M-10.4 12.5V14.4" stroke="${O("mochila-borde")}" stroke-width="1"/><path d="M-13.4 18.6V14.4H-12V15.6H-11V14.4H-9.8V15.6H-8.6V18.6Z" fill="${O("gorra")}" stroke="${O("gorra-borde")}" stroke-width=".9" stroke-linejoin="round"/><path d="M-11.8 18.6v-1.6a1 1 0 0 1 2 0v1.6" fill="${O("gorra-borde")}"/>` }]),
    // concha: 7.6 x 7.3, centrada en la mochila (que se sigue viendo arriba y abajo); la dorada ocupa el mismo lugar y la reemplaza
    concha: MEJ("mochila", [{ capa: "atras", marco: "tronco", svg: concha(-11.7, 5.6, .6, false) }]),
    concha_oro: MEJ("concha", [{ capa: "atras", marco: "tronco", mece: [4, -11.7, 5.6], svg: concha(-11.7, 5.6, .78, true) }]),
    // compostela: un tubito de 2.8 x 11 atado al costado de la mochila con dos tiras
    tubo_compostela: MEJ("mochila", [{ capa: "atras", marco: "tronco", mece: [5, -17.4, 0], svg: `<rect x="-19.6" y="0" width="2.8" height="11" rx="1.4" fill="${O("paja2")}" stroke="${O("paja-borde")}" stroke-width="1"/><path d="M-19.6 3H-14.6M-19.6 8H-14.6" stroke="${O("banda")}" stroke-width="1.3"/>` }]),
    // estrella: una cuenta chica cosida en la esquina de la mochila
    estrella_mar: MEJ("mochila", [{ capa: "atras", marco: "tronco", mece: [7, -9.4, 9.6], svg: `<g transform="translate(-9.6 9.4) rotate(-12)"><path d="M0.0 -3.4L0.9 -1.2L3.2 -1.0L1.5 0.5L2.0 2.8L0.0 1.5L-2.0 2.8L-1.5 0.5L-3.2 -1.0L-0.9 -1.2Z" fill="${O("waffle")}" stroke="${O("waffle-borde")}" stroke-width=".9" stroke-linejoin="round"/></g>` }]),
    // ── TORSO: un estampado sobre el cuerpo, que sigue su cápsula ──
    playera_amarilla: R("torso", [{ capa: "medio", marco: "tronco", svg: ESTAMPA(V("cubo"), V("cubo-borde"), `<path d="M-3-3Q0 .6 3-3" fill="none" stroke="${V("cubo-borde")}" stroke-width="1.1"/>`) },
      { capa: "medio", marco: "tronco", detalle: true, svg: `<rect x="1.4" y="3" width="2.6" height="2.6" rx=".4" fill="none" stroke="${V("cubo-borde")}" stroke-width=".7"/>` }]),
    guayabera: R("torso", [{ capa: "medio", marco: "tronco", svg: ESTAMPA(V("blanco"), V("gorra-borde"), (d) => `<path d="M-1.6-1.4V${d.L}M1.6-1.4V${d.L}" stroke="${V("gorra")}" stroke-width=".9"/>`) },
      { capa: "medio", marco: "tronco", detalle: true, svg: (d) => `<g fill="none" stroke="${V("gorra-borde")}" stroke-width=".7"><rect x="-3.7" y="1.6" width="2.2" height="2.6"/><rect x="1.5" y="1.6" width="2.2" height="2.6"/><rect x="-3.7" y="${d.L - 4.4}" width="2.2" height="2.6"/><rect x="1.5" y="${d.L - 4.4}" width="2.2" height="2.6"/></g>` }]),
    playera_rayas: R("torso", [{ capa: "medio", marco: "tronco", svg: ESTAMPA(V("blanco"), V("delft-borde"), (d) => { let s = ""; for (let y = 1; y <= d.L - .4; y += 3.5) s += `M-4.4 ${y.toFixed(1)}H4.4`; return `<path d="${s}" stroke="${V("delft")}" stroke-width="1.9"/>`; }) }]),
    playera_naranja: R("torso", [{ capa: "medio", marco: "tronco", svg: ESTAMPA(V("calabaza"), V("calabaza-borde"), `<path d="M-3-3Q0 .6 3-3" fill="none" stroke="${V("blanco")}" stroke-width="1.4"/>`) }]),
    chaleco_vaquero: R("torso", [{ capa: "medio", marco: "tronco", svg: (d) => VEST_PANELS(d.L) },
      { capa: "medio", marco: "tronco", detalle: true, svg: (d) => VEST_DETAIL(d.L) }]),
    // ── HOMBROS: prendas que siguen la cápsula del tronco (radio 6) y los hombros ──
    impermeable: R("hombros", [{ capa: "atras", marco: "tronco", svg: `<ellipse cx="-6.4" cy="-1.8" rx="3.4" ry="4.2" transform="rotate(-18 -6.4 -1.8)" fill="${V("cubo")}" stroke="${V("cubo-borde")}" stroke-width="1.2"/>` },
      { capa: "medio", marco: "tronco", mece: [3, 0, 0], svg: (d) => `<path d="M0 .4V${d.L - .4}" stroke="${V("cubo-borde")}" stroke-width="13.6" stroke-linecap="round"/><path d="M0 .4V${d.L - .4}" stroke="${V("cubo")}" stroke-width="11.6" stroke-linecap="round"/><path d="M2.2-1.2V${d.L + 3.6}" stroke="${V("cubo-borde")}" stroke-width=".9"/><path d="M-4.6 ${d.L + 3}Q0 ${d.L + 5} 4.6 ${d.L + 3}" fill="none" stroke="${V("cubo-borde")}" stroke-width=".9"/>` },
      { capa: "medio", marco: "tronco", detalle: true, svg: `<g fill="${V("cubo-borde")}"><circle cx="4.2" cy="3.6" r=".8"/><circle cx="4.2" cy="6.4" r=".8"/><circle cx="4.2" cy="9.2" r=".8"/></g>` }]),
    toalla: R("hombros", [{ capa: "frente", marco: "tronco", mece: [4, 0, -3], svg: `<path d="M-6.8 9.4V0A6.8 6.8 0 0 1 6.8 0V7.2" fill="none" stroke="${V("tulipan-borde")}" stroke-width="4.6" stroke-linejoin="round"/><path d="M-6.8 9.4V0A6.8 6.8 0 0 1 6.8 0V7.2" fill="none" stroke="${V("tulipan")}" stroke-width="3.2" stroke-linejoin="round"/>` },
      { capa: "frente", marco: "tronco", mece: [4, 0, -3], detalle: true, svg: `<path d="M-8.4 6.4h3.2M-8.4 8.2h3.2M5.2 4.4h3.2M5.2 6.2h3.2" stroke="${V("blanco")}" stroke-width=".9"/>` }]),
    // capa: cae por detrás desde los hombros y asoma por los lados; el broche cruza el cuello
    capa: R("hombros", [{ capa: "atras", marco: "tronco", mece: [5, 2, -3], svg: `<path d="M-1.5-5.4Q-9.6-4.6-10.2 3.4Q-11.4 12-10.6 18.6Q-3 20.4 4.6 18.6Q7.8 11.4 7.6 3.4Q6.6-4.2-1.5-5.4Z" fill="${O("capa")}" stroke="${O("capa-borde")}" stroke-width="1.2" stroke-linejoin="round"/>` },
      { capa: "medio", marco: "tronco", svg: `<path d="M-4.8-1.4Q0 1.4 4.8-1.4" fill="none" stroke="${O("capa-borde")}" stroke-width="1.5" stroke-linecap="round"/><circle cx="0" cy=".7" r="1.3" fill="${O("concha")}" stroke="${O("concha-borde")}" stroke-width=".8"/>` },
      { capa: "atras", marco: "tronco", detalle: true, mece: [5, 2, -3], svg: `<path d="M-2.4-3Q-3.6 8-2.6 17.6M2.4-3Q3.6 8 2.6 17.6" fill="none" stroke="${O("capa-borde")}" stroke-width=".7"/>` }]),
    // ── CINTURA: cinturón sobre la cadera; lo demás cuelga de él ──
    faja_grecas: R("cintura", [{ capa: "frente", marco: "tronco", svg: (d) => `<path d="M-6.4 ${d.L - .4}H6.4" stroke="${V("tulipan-borde")}" stroke-width="3.8"/><path d="M-6.4 ${d.L - .4}H6.4" stroke="${V("banda")}" stroke-width="2.4"/>` },
      { capa: "frente", marco: "tronco", detalle: true, svg: (d) => `<path d="M-5.6 ${d.L + .1}h1.4v-1.4h1.4v1.4h1.4v-1.4h1.4v1.4h1.4v-1.4h1.4v1.4h1.4v-1.4h1.4v1.4" fill="none" stroke="${V("blanco")}" stroke-width=".7"/>` }]),
    rinonera_stroop: R("cintura", [{ capa: "frente", marco: "tronco", svg: (d) => `<path d="M-6.4 ${d.L - .4}H6" stroke="${V("cuero-borde")}" stroke-width="2.2"/><circle cx="7.4" cy="${d.L + 1.2}" r="3.5" fill="${V("waffle")}" stroke="${V("waffle-borde")}" stroke-width="1.2"/><path d="M5.2 ${d.L - .1}l4.4 2.6M5.2 ${d.L + 2.5}l4.4-2.6" stroke="${V("waffle-rejilla")}" stroke-width=".9" fill="none"/>` }]),
    cantimplora: R("cintura", [{ capa: "frente", marco: "tronco", mece: [6, 6.5, 0], svg: (d) => `<path d="M-6.4 ${d.L - .4}H6.4" stroke="${V("cuero-borde")}" stroke-width="2"/><path d="M6.4 ${d.L - .6}L7 ${d.L + .4}" stroke="${V("cuero-borde")}" stroke-width="1.2"/><rect x="4.4" y="${d.L + .2}" width="5" height="4.6" rx="2" fill="${V("gorra")}" stroke="${V("gorra-borde")}" stroke-width="1"/><rect x="5.6" y="${d.L - 1.2}" width="2.4" height="1.6" rx=".6" fill="${V("madera")}" stroke="${V("madera-borde")}" stroke-width=".7"/>` }]),
    cinto_hebilla: R("cintura", [{ capa: "frente", marco: "tronco", svg: (d) => BELT_BUCKLE(d.L) },
      { capa: "frente", marco: "tronco", detalle: true, svg: (d) => BELT_DETAIL(d.L) }]),
    // ── PECHO: chico, del tamaño de un botón; siempre agarrado del cuello o de la playera ──
    lentes_sol: R("pecho", [{ capa: "frente", marco: "tronco", mece: [6, 2.2, 3.4], svg: LENTES(MONO("reloj"), V("gorra"), 1) }]),
    lentes_redondos: R("pecho", [{ capa: "frente", marco: "tronco", mece: [6, 2.2, 3.4], svg: LENTES(V("vidrio"), V("madera-borde"), 1.2) }]),
    pin_kukulkan: R("pecho", [{ capa: "frente", marco: "tronco", svg: `<circle cx="3.2" cy="6" r="2.4" fill="${V("cubo")}" stroke="${V("cubo-borde")}" stroke-width="1"/><path d="M1.6 6.6Q2.4 4.8 3.2 6T4.9 5.4" fill="none" stroke="${V("tallo")}" stroke-width="1" stroke-linecap="round"/>` }]),
    medalla_mondrian: R("pecho", [{ capa: "frente", marco: "tronco", mece: [7, 3.4, 4.2], svg: `<path d="M1.4 4.2L3.1 6M5.6 4.2L3.9 6" fill="none" stroke="${V("tulipan")}" stroke-width="1.5"/><rect x="1.2" y="5.8" width="4.6" height="2.6" fill="${V("blanco")}" stroke="${V("gorra-borde")}" stroke-width=".9"/><rect x="1.6" y="6.2" width="1.5" height="1.8" fill="${V("tulipan")}"/><rect x="4.2" y="7.2" width="1.2" height=".8" fill="${V("delft")}"/><rect x="4.2" y="6.2" width="1.2" height=".8" fill="${V("cubo")}"/>` }]),
    // ── CUELLO ──
    jade: R("cuello", [{ capa: "frente", marco: "cuello", svg: COLLAR() }]),
    paliacate: R("cuello", [{ capa: "frente", marco: "cuello", mece: [5, .5, -3], svg: `<path d="M-5.4-3.2H6.4L.5 3.2Z" fill="${V("banda")}" stroke="${V("tulipan-borde")}" stroke-width="1" stroke-linejoin="round"/>` },
      { capa: "frente", marco: "cuello", detalle: true, svg: `<g fill="${V("semilla")}"><circle cx="-2.2" cy="-1.2" r=".8"/><circle cx="1.8" cy="-1.4" r=".8"/><circle cx="4" cy="-1" r=".8"/><circle cx=".6" cy="1" r=".8"/></g>` }]),
    paliacate_baja: R("cuello", [{ capa: "frente", marco: "cuello", mece: [5, .5, -3], svg: NECKERCHIEF },
      { capa: "frente", marco: "cuello", detalle: true, svg: NECKERCHIEF_DOTS }]),
    bufanda_delft: R("cuello", [{ capa: "frente", marco: "cuello", svg: BUFANDA(V("delft"), V("delft-borde")) },
      { capa: "frente", marco: "cuello", mece: [9, 2, 1.8], svg: `<path d="M1 1.4L4.2 3.6L2.6 4.2L-.2 2.2z" fill="${V("delft")}" stroke="${V("delft-borde")}" stroke-width="1" stroke-linejoin="round"/>` }]),
    bufanda_roja: R("cuello", [{ capa: "frente", marco: "cuello", svg: BUFANDA(V("tulipan"), V("tulipan-borde")) },
      { capa: "frente", marco: "cuello", mece: [9, 2, 1.8], svg: `<path d="M1 1.4L4.2 3.6L2.6 4.2L-.2 2.2z" fill="${V("tulipan")}" stroke="${V("tulipan-borde")}" stroke-width="1" stroke-linejoin="round"/>` }]),
    // ── PIES ──
    huaraches: R("pies", PIE(`<path d="M-2.4-.4H5.4" stroke="${V("pan-borde")}" stroke-width="7" stroke-linecap="round"/><path d="M-2.4-.4H5.4" stroke="${V("pan")}" stroke-width="5" stroke-linecap="round"/><path d="M-1-2.2L4.4 2M4.4-2.2L-1 2" fill="none" stroke="${V("cuero")}" stroke-width="1.2" stroke-linecap="round"/>`)),
    zuecos: R("pies", PIE(`<path d="M-3.6-3.4Q-3.8 3.4-3.4 3.4H8Q10.2 3.4 9.8 1.2Q9.2-.8 7-1.4Q3.5-1.8 1.8-3.4Z" fill="${V("pan")}" stroke="${V("pan-borde")}" stroke-width="1.2" stroke-linejoin="round"/><path d="M2.6-1.4Q5.2-.6 6.6.4" fill="none" stroke="${V("pan-borde")}" stroke-width=".8"/>`)),
    botas_hule: R("pies", PIE(`<path d="M-.8-8L0-.6L5.4-.6" fill="none" stroke="${V("cuero-borde")}" stroke-width="8.4" stroke-linecap="round" stroke-linejoin="round"/><path d="M-.8-8L0-.6L5.4-.6" fill="none" stroke="${V("tallo")}" stroke-width="6.2" stroke-linecap="round" stroke-linejoin="round"/><path d="M-4.2-7.6H2.6" stroke="${V("blanco")}" stroke-width="1.2"/><path d="M-2.8 3H7.4" stroke="${V("cuero-borde")}" stroke-width="1.8" stroke-linecap="round"/>`)),
    botas_vaqueras: R("pies", PIE(COWBOY_BOOT)),
    botas: R("pies", PIE(BOTA)),
    calcetines: MEJ("botas", PIE(`<path d="M-0.8-7.8V-5.2" stroke="${O("blanco")}" stroke-width="7.6"/><path d="M-4.6-6.6H3" stroke="${O("banda")}" stroke-width="1.5"/>`)),
    // ── MUÑECA (la de atrás: el reloj va en la de enfrente): una banda delgada que rodea el antebrazo ──
    pulsera_siete: R("muneca", [{ capa: "brazo", marco: "muneca", svg: PULSERA7() }]),
    pulsera_plata: R("muneca", [{ capa: "brazo", marco: "muneca", svg: PULSERA(`<path d="${BANDA}" fill="none" stroke="${V("blanco")}" stroke-width="2.2"/>`) }]),
    // ── CABEZA: sombreros de 1.2 x la cabeza, apoyados arriba (tapan la franja y el borde del aro, nunca la cara) ──
    jipi: R("cabeza", [{ capa: "arriba", marco: "cabeza", svg: ALA(18, 3.2, V("paja"), V("paja-borde")) + `<path d="M-9.2-12.4Q-9.2-25 0-25T9.2-12.4Z" fill="${V("paja2")}" stroke="${V("paja-borde")}" stroke-width="1.2" stroke-linejoin="round"/><path d="M-9-14.4H9" stroke="${V("banda")}" stroke-width="2.2"/>` },
      { capa: "arriba", marco: "cabeza", detalle: true, svg: `<g transform="translate(-5.6 -18.6)"><circle r="1.9" fill="${V("flor1")}"/><circle cx="2.4" cy="1.2" r="1.7" fill="${V("flor2")}"/><circle cx="-1.8" cy="1.8" r="1.6" fill="${V("flor3")}"/></g>` }]),
    sombrero_playa: R("cabeza", [{ capa: "arriba", marco: "cabeza", svg: ALA(18, 3.4, V("blanco"), V("paja-borde"), -12.2) + `<path d="M-8.4-12.4Q-8.4-22.6 0-22.6T8.4-12.4Z" fill="${V("blanco")}" stroke="${V("paja-borde")}" stroke-width="1.2" stroke-linejoin="round"/><path d="M-8.2-14.6H8.2" stroke="${V("delft")}" stroke-width="2.6"/>` }]),
    corona_tulipanes: R("cabeza", [{ capa: "arriba", marco: "cabeza", svg: `<path d="M-15-9.8Q0-21.6 15-9.8" fill="none" stroke="${V("tallo")}" stroke-width="2.6" stroke-linecap="round"/>` + TUL(-12.2, -15.8, .55, -28) + TUL(12.2, -15.8, .55, 28) + TUL(0, -19.2, .62, 0) }]),
    gorra_tulipan: R("cabeza", [{ capa: "arriba", marco: "cabeza", svg: `<path d="M-14.5-9.4Q-14.5-23 0-23T14.5-9.4Z" fill="${V("gorra")}" stroke="${V("gorra-borde")}" stroke-width="1.2" stroke-linejoin="round"/><path d="M8-12.4Q15-13 19-10.6Q14-9.8 8-10.2Z" fill="${V("gorra2")}" stroke="${V("gorra-borde")}" stroke-width="1.2" stroke-linejoin="round"/>` + TUL(-4.6, -17.2, .6, -10) }]),
    foquito: R("cabeza", [{ capa: "arriba", marco: "cabeza", svg: `<path d="M-14.5-9.8Q0-16.8 14.5-9.8" fill="none" stroke="${V("tulipan-borde")}" stroke-width="4.2" stroke-linecap="round"/><path d="M-14.5-9.8Q0-16.8 14.5-9.8" fill="none" stroke="${V("banda")}" stroke-width="2.6" stroke-linecap="round"/><rect x="-2" y="-18.6" width="4" height="4.4" rx=".8" fill="${V("gorra")}" stroke="${V("gorra-borde")}" stroke-width="1"/><path d="M-1.9-18.4Q-4.8-20-4.4-22.8A4.4 4.4 0 0 1 4.4-22.8Q4.8-20 1.9-18.4Z" fill="${V("cubo")}" stroke="${V("cubo-borde")}" stroke-width="1.1"/>` }]),
    sombrero_quesero: R("cabeza", [{ capa: "arriba", marco: "cabeza", svg: ALA(16, 3, V("paja"), V("paja-borde")) + `<rect x="-8.5" y="-20.4" width="17" height="8.6" rx="1.4" fill="${V("paja2")}" stroke="${V("paja-borde")}" stroke-width="1.2"/><path d="M-8.5-14.6h17" stroke="${V("delft")}" stroke-width="2.4"/><rect x="-6" y="-25.2" width="12" height="5" rx="1.4" fill="${V("cubo")}" stroke="${V("cubo-borde")}" stroke-width="1.1"/>` },
      { capa: "arriba", marco: "cabeza", detalle: true, svg: `<g fill="${V("cubo-borde")}"><circle cx="-2.4" cy="-22.6" r=".8"/><circle cx="2.2" cy="-22.2" r=".6"/></g>` }]),
    sombrero: R("cabeza", [{ capa: "arriba", marco: "cabeza", svg: ALA(18, 3.2, O("fieltro"), O("fieltro-borde"), -12.2) + `<path d="M-10-12.4Q-10-24.6 0-24.6T10-12.4Z" fill="${O("fieltro")}" stroke="${O("fieltro-borde")}" stroke-width="1.2" stroke-linejoin="round"/><path d="M-10-14.6H10" stroke="${O("cuero")}" stroke-width="2.2"/>` }]),
    sombrero_vaquero: R("cabeza", [{ capa: "arriba", marco: "cabeza", svg: COWBOY_HAT }]),
    flor_sombrero: MEJ("sombrero", [{ capa: "arriba", marco: "cabeza", svg: `<g transform="translate(-6.6 -14.8) scale(.95)"><g fill="${O("flor1")}" stroke="${O("flor3")}" stroke-width=".6"><circle cx="0" cy="-2.1" r="1.7"/><circle cx="2" cy="-.6" r="1.7"/><circle cx="1.2" cy="1.7" r="1.7"/><circle cx="-1.2" cy="1.7" r="1.7"/><circle cx="-2" cy="-.6" r="1.7"/></g><circle r="1.2" fill="${O("flor-centro")}"/></g>` }]),
    // ── MANO ──
    baston: R("mano", [{ capa: "frente", marco: "mano", svg: (d) => `<path d="M1-16.4V${d.suelo}" stroke="${O("madera-borde")}" stroke-width="3.8" stroke-linecap="round"/><path d="M1-16.4V${d.suelo}" stroke="${O("madera")}" stroke-width="2.2" stroke-linecap="round"/><circle cx="1" cy="-16.4" r="2.2" fill="${O("madera")}" stroke="${O("madera-borde")}" stroke-width="1.1"/>` }]),
    // un lazo: dos orejas y dos puntas que cuelgan, atado al bastón
    cinta_roja: MEJ("baston", [{ capa: "frente", marco: "mano", mece: [10, 1, -10.9], svg: `<path d="M1-10.9L-.9-5.2L.2-5.8L1-4.8M1-10.9L3.1-5.4L1.9-6L1-4.8" fill="${O("banda")}" stroke="${O("tulipan-borde")}" stroke-width=".8" stroke-linejoin="round"/><path d="M1-10.9C-1.4-13.8-4-12-2.8-10.2C-1.8-9.2 0-9.9 1-10.9ZM1-10.9C3.4-13.8 6-12 4.8-10.2C3.8-9.2 2-9.9 1-10.9Z" fill="${O("banda")}" stroke="${O("tulipan-borde")}" stroke-width=".9" stroke-linejoin="round"/><circle cx="1" cy="-10.9" r="1.1" fill="${O("tulipan-borde")}"/>` }]),
    empunadura: MEJ("baston", [{ capa: "frente", marco: "mano", svg: `<rect x="-1" y="-7.4" width="4" height="6" rx="1.2" fill="${O("cuero")}" stroke="${O("cuero-borde")}" stroke-width=".9"/><path d="M-1-5.6l4-1.2M-1-3.6l4-1.2" stroke="${O("cuero-borde")}" stroke-width=".8"/>` }]),
    calabaza: MEJ("baston", [{ capa: "frente", marco: "mano", mece: [8, 1.6, -15.9], svg: `<path d="M1.6-15.9Q4.5-15.9 5-14.4" stroke="${O("madera-borde")}" stroke-width="1" fill="none"/><g fill="${O("calabaza")}" stroke="${O("calabaza-borde")}" stroke-width="1.1"><circle cx="5.4" cy="-12" r="1.9"/><circle cx="5.4" cy="-7.8" r="3"/></g>` }]),
    borla: MEJ("calabaza", [{ capa: "frente", marco: "mano", mece: [14, 5.4, -4.9], svg: `<path d="M5.4-4.9v1.8" stroke="${O("banda")}" stroke-width="1.3"/><path d="M4.1-3.2h2.6l.9 4h-4.4z" fill="${O("banda")}" stroke="${O("tulipan-borde")}" stroke-width=".6" stroke-linejoin="round"/>` }]),

  };
  /** La ranura de una cosa; una mejora usa la de su base. */
  const ranuraDe = (id) => { const p = COSAS[id]; return !p ? null : p.sobre ? ranuraDe(p.sobre) : p.r; };
  // Regiones fijas: una caja por ranura, en el marco de su parte. Una cosa solo se dibuja dentro de la de su ranura (una mejora, dentro de la de su base).
  // Frente (x >= -6.6) y espalda (x <= -6.6) del tronco no se enciman. Lo que no cuenta: las capas sobre el cuerpo (torso, hombros) y el brazo (mano, muñeca), que en cada pose cruza el tronco.
  const REGIONES = {
    cabeza: { marco: "cabeza", caja: () => [-19, -28, 19, -9.5] },
    cuello: { marco: "cuello", caja: () => [-6.6, -3.6, 8, 3.4] },
    pecho: { marco: "tronco", caja: () => [-1.5, 3.6, 8.5, 8] },
    cintura: { marco: "tronco", caja: (d) => [-6.6, d.L - 2.4, 11.5, d.L + 5] },
    espalda: { marco: "tronco", caja: (d) => [-19.6, -4, -6.6, d.L + 8] },
    hombros: { marco: "tronco", caja: (d) => [-12.5, -7.5, 9, d.L + 8] },
    torso: { marco: "tronco", caja: (d) => [-7.2, -6.8, 7.2, d.L + 6.8] },
    muneca: { marco: "muneca", caja: () => [-3, -5.2, 4.5, 5.2] },
    mano: { marco: "mano", caja: (d) => [-4, -18, 8, d.suelo + 1.5] },
    pies: { marco: ["pie0", "pie1"], caja: () => [-9, -8.4, 12, 6] },
  };
  const SIN_CONTAR = (a, b) => a === "torso" || b === "torso" || a === "hombros" || b === "hombros" || a === "mano" || b === "mano" || a === "muneca" || b === "muneca";

  // El recuadro (viewBox) de cada cosa suelta dibujada en el monito en «quieto» (la fila de la credencial, «Mi monito»); lo mide la herramienta de la muestra.
  const CAJAS = {sombrero_vaquero: "-17 -73 37 18", paliacate_baja: "-6 -33 14 8", chaleco_vaquero: "-6 -33 12 16", cinto_hebilla: "-7 -21 14 7", botas_vaqueras: "-8 -6 21 9", sombrero_playa: "-17 -71 37 16", corona_tulipanes: "-17 -74 37 18", gorra_tulipan: "-14 -72 35 17", foquito: "-14 -71 31 15", sombrero_quesero: "-15 -73 33 18", jade: "-7 -34 14 10", paliacate: "-6 -33 13 8", bufanda_delft: "-7 -33 14 9", bufanda_roja: "-7 -33 14 9", impermeable: "-12 -35 18 22", toalla: "-8 -30 16 11", playera_amarilla: "-4 -33 8 15", guayabera: "-3 -31 6 14", playera_rayas: "-5 -29 10 11", playera_naranja: "-4 -33 8 15", lentes_sol: "-3 -27 11 7", lentes_redondos: "-3 -27 11 7", pin_kukulkan: "0 -26 7 6", medalla_mondrian: "0 -26 7 6", hamaca: "-17 -30 12 14", mochila_cubo: "-18 -32 13 16", patines: "-18 -31 13 13", faja_grecas: "-7 -19 14 2", rinonera_stroop: "-7 -21 19 9", cantimplora: "-7 -20 17 8", pulsera_plata: "6 -21 6 6", huaraches: "-7 -4 17 7", zuecos: "-9 -5 24 9", botas_hule: "-9 -9 21 13", baston: "8 -36 7 36", empunadura: "8 -25 6 8", calabaza: "11 -34 9 13", borla: "13 -23 6 8", botas: "-8 -6 21 9", calcetines: "-10 -9 18 4", mochila: "-18 -31 13 15", sombrero: "-17 -73 37 18", capa: "-12 -35 21 26", concha: "-16 -29 9 9", concha_oro: "-18 -30 12 11", jipi: "-17 -73 37 18", pulsera_siete: "6 -21 6 6", cinta_roja: "6 -30 10 9", torrecita: "-14 -17 6 8", tubo_compostela: "-21 -30 7 13", flor_sombrero: "-10 -66 9 8", estrella_mar: "-14 -24 8 9",};
  return { COSAS, REGIONES, SIN_CONTAR, CAJAS, CAPAS, ORDEN, MINI, ranuraDe };
})();
