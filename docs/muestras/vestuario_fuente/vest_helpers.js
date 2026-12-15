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
  const V = (n) => `var(--viaje-obj-${n})`, MONO = (n) => `var(--viaje-mono-${n})`;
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
