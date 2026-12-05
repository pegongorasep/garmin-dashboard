// El corredor «cabezón» de Tu viaje: en el mapa (viaje.js) y en las escenas. SVG a mano, sin librerías; colores solo con variables de
// tokens.css. El origen está en los pies y mira a la derecha. Se pide solo al abrir Tu viaje (vista_progreso.js). El dibujo es el de la
// muestra aprobada (docs/muestras/viaje2_pagina.html, opción «cabezon»).
const CORREDOR = (() => {
  const HALO = "var(--viaje-mono-halo)", ROPA = "var(--viaje-mono-ropa)", ATRAS = "var(--viaje-mono-ropa2)", TENIS = "var(--viaje-mono-tenis)";
  const RELOJ = "var(--viaje-mono-reloj)", RELOJ_CARA = "var(--viaje-mono-reloj-cara)";
  const M = { cadera: -18, hombro: -29, inclina: 3, muslo: 9, brazo: 8, gana: 11, r: 15, cy: -47, cuello: 1.5, g: { torso: 12, muslo: 7, pierna: 5.5, tenis: 6.5, brazo: 5 } };
  // Lo que ocupa uno (con escala 1): a cada lado de los pies, hacia arriba y hacia abajo. En pelotón: entre uno y otro, y la insignia «+N».
  const MEDIO = 22, ALTO = 75, BAJO = 4, SEP = 33, SEP_MUCHOS = 22, MAS = 32;
  const el = (tag, at = {}, padre) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const k in at) n.setAttribute(k, at[k]);
    if (padre) padre.appendChild(n);
    return n;
  };

  // Lo que el monito lleva de la última ciudad que cruzó (`quien.paso` = {objeto, donde}, de ui.viaje.paso). «cabeza»: el dibujo tiene su origen en el
  // centro de la cabeza (mide 30) y se queda con el reloj puesto; «mano»: el origen es el centro del objeto, que cuelga de la mano derecha (sin reloj
  // mientras lo lleva). Colores: tokens --viaje-obj-*. Muestra aprobada: docs/muestras/monito_objeto.html.
  const C = {
    "banda": "var(--viaje-obj-banda)",
    "blanco": "var(--viaje-obj-blanco)",
    "cubo": "var(--viaje-obj-cubo)",
    "cubo-borde": "var(--viaje-obj-cubo-borde)",
    "delft": "var(--viaje-obj-delft)",
    "delft-borde": "var(--viaje-obj-delft-borde)",
    "flor-centro": "var(--viaje-obj-flor-centro)",
    "flor1": "var(--viaje-obj-flor1)",
    "flor2": "var(--viaje-obj-flor2)",
    "flor3": "var(--viaje-obj-flor3)",
    "gorra": "var(--viaje-obj-gorra)",
    "gorra-borde": "var(--viaje-obj-gorra-borde)",
    "gorra2": "var(--viaje-obj-gorra2)",
    "paja": "var(--viaje-obj-paja)",
    "paja-borde": "var(--viaje-obj-paja-borde)",
    "paja2": "var(--viaje-obj-paja2)",
    "pan": "var(--viaje-obj-pan)",
    "pan-borde": "var(--viaje-obj-pan-borde)",
    "semilla": "var(--viaje-obj-semilla)",
    "tallo": "var(--viaje-obj-tallo)",
    "tulipan": "var(--viaje-obj-tulipan)",
    "tulipan-borde": "var(--viaje-obj-tulipan-borde)",
    "vidrio": "var(--viaje-obj-vidrio)",
    "waffle": "var(--viaje-obj-waffle)",
    "waffle-borde": "var(--viaje-obj-waffle-borde)",
    "waffle-rejilla": "var(--viaje-obj-waffle-rejilla)",
  };
  const JIPI = `<ellipse cx="0" cy="-10" rx="21" ry="4.6" fill="${C["paja"]}" stroke="${C["paja-borde"]}" stroke-width="1.5"/><path d="M-11 -11q0-14 11-14t11 14z" fill="${C["paja2"]}" stroke="${C["paja-borde"]}" stroke-width="1.5" stroke-linejoin="round"/><path d="M-11 -13.2h22" stroke="${C["banda"]}" stroke-width="2.6"/>`;
  const OBJETOS = {
    jipi: JIPI + `<g transform="translate(-8,-15)"><circle r="3.2" fill="${C["flor1"]}"/><circle cx="4" cy="2" r="3" fill="${C["flor2"]}"/><circle cx="-3" cy="3" r="2.8" fill="${C["flor3"]}"/><circle cx="1" cy="1" r="1.2" fill="${C["flor-centro"]}"/></g>`,
    gorro: `<path d="M-14.5-9q0-14 14.5-14t14.5 14z" fill="${C["delft"]}" stroke="${C["delft-borde"]}" stroke-width="1.5" stroke-linejoin="round"/><path d="M-14.5-10.5h29" stroke="${C["blanco"]}" stroke-width="3"/><g stroke="${C["blanco"]}" stroke-width="1.5" fill="none"><circle cx="0" cy="-17" r="3.4"/><path d="M0-22.5v3M0-14.5v3M-5.5-17h3M2.5-17h3"/></g><circle cx="0" cy="-24.5" r="2.8" fill="${C["blanco"]}" stroke="${C["delft-borde"]}" stroke-width="1.1"/>`,
    gorra: `<path d="M-14.5-9q0-14 14.5-14t14.5 14z" fill="${C["gorra"]}" stroke="${C["gorra-borde"]}" stroke-width="1.5" stroke-linejoin="round"/><path d="M6-10.5q10-1 17 3.5q-8 1-17 .5z" fill="${C["gorra2"]}" stroke="${C["gorra-borde"]}" stroke-width="1.4" stroke-linejoin="round"/><g transform="translate(-6,-18) rotate(-12) scale(.85)"><path d="M0 11V0" stroke="${C["tallo"]}" stroke-width="2" stroke-linecap="round"/><path d="M-6-10c0 7 2.5 11 6 11s6-4 6-11l-3 2.5-3-4-3 4z" fill="${C["tulipan"]}" stroke="${C["tulipan-borde"]}" stroke-width="1.3" stroke-linejoin="round"/></g>`,
    torta: `<path d="M-10-3q10-12 20 0z" fill="${C["pan"]}" stroke="${C["pan-borde"]}" stroke-width="1.4" stroke-linejoin="round"/><path d="M-10-3h20v2.6h-20z" fill="${C["banda"]}"/><path d="M-10 .6q10 3 20 0v3.2q-10 4-20 0z" fill="${C["pan"]}" stroke="${C["pan-borde"]}" stroke-width="1.4" stroke-linejoin="round"/><circle cx="-4" cy="-6.5" r=".9" fill="${C["semilla"]}"/><circle cx="3" cy="-8" r=".9" fill="${C["semilla"]}"/>`,
    cubo: `<g transform="rotate(45)"><rect x="-8" y="-8" width="16" height="16" fill="${C["cubo"]}" stroke="${C["cubo-borde"]}" stroke-width="1.6"/><rect x="-3.6" y="-3.6" width="7.2" height="7.2" fill="${C["vidrio"]}" stroke="${C["cubo-borde"]}" stroke-width="1.2"/></g>`,
    muneca: `<circle cx="0" cy="-6.5" r="3.6" fill="${C["pan"]}" stroke="${C["pan-borde"]}" stroke-width="1.3"/><path d="M-3.2 -3.4h6.4l4.4 12h-15.2z" fill="${C["pan"]}" stroke="${C["pan-borde"]}" stroke-width="1.4" stroke-linejoin="round"/><path d="M-5.6 3.4h11.2" stroke="${C["banda"]}" stroke-width="2.2"/><circle cx="-1.3" cy="-6.8" r=".7" fill="${C["semilla"]}"/><circle cx="1.3" cy="-6.8" r=".7" fill="${C["semilla"]}"/>`,
    waffle: `<circle r="10" fill="${C["waffle"]}" stroke="${C["waffle-borde"]}" stroke-width="1.5"/><path d="M-6.5-6.5l13 13M-6.5 0l6.5 6.5M0-6.5l6.5 6.5M6.5-6.5l-13 13M0-6.5l-6.5 6.5M6.5 0l-6.5 6.5" stroke="${C["waffle-rejilla"]}" stroke-width=".95" fill="none"/>`,
  };
  // Las piezas que se suman en el Camino (`quien.piezas` = lista de ids, de ui.viaje.piezas): cada una con su lugar, ninguna tapa a otra. Dibujadas sobre la
  // pose «quieto» (origen en los pies, mira a la derecha) y movidas con el cuerpo: `capa` = en qué capa van (atras: detrás del cuerpo; medio: sobre el torso,
  // bajo el brazo de enfrente; frente: sobre el cuerpo, bajo la cabeza; arriba: sobre la cabeza) y `ancla` = qué sigue (torso y cabeza: el hombro; mano: la mano
  // de la ida, la que va adelante en «quieto» (el bastón y la calabaza colgada); pie0 y pie1: cada pie). Muestra aprobada: docs/muestras/camino.html.
  const OB = {
    "madera": "var(--viaje-obj-madera)",
    "madera-borde": "var(--viaje-obj-madera-borde)",
    "cuero": "var(--viaje-obj-cuero)",
    "cuero-borde": "var(--viaje-obj-cuero-borde)",
    "mochila": "var(--viaje-obj-mochila)",
    "mochila-borde": "var(--viaje-obj-mochila-borde)",
    "calabaza": "var(--viaje-obj-calabaza)",
    "calabaza-borde": "var(--viaje-obj-calabaza-borde)",
    "fieltro": "var(--viaje-obj-fieltro)",
    "fieltro-borde": "var(--viaje-obj-fieltro-borde)",
    "capa": "var(--viaje-obj-capa)",
    "capa-borde": "var(--viaje-obj-capa-borde)",
    "concha": "var(--viaje-obj-concha)",
    "concha-borde": "var(--viaje-obj-concha-borde)",
  };
  const O = (n) => OB[n], HALO_PIEZA = "var(--viaje-mono-halo)", DORADO = "var(--viaje-dorado)", DORADO_FONDO = "var(--viaje-dorado-fondo)";
  const concha = (x, y, k, oro) => {
    const rel = oro ? DORADO : O("concha"), borde = oro ? DORADO_FONDO : O("concha-borde");
    return `<g transform="translate(${x} ${y}) scale(${k})"><path d="M0 4.5L-6.3-1.8Q-6.6-7.4 0-7.6Q6.6-7.4 6.3-1.8Z" fill="${rel}" stroke="${borde}" stroke-width="1.2" stroke-linejoin="round"/><path d="M0 4.5L-4.4-5.6M0 4.5L-1.5-7.3M0 4.5L1.5-7.3M0 4.5L4.4-5.6" stroke="${borde}" stroke-width=".8" fill="none"/><path d="M-2.6 4.6h5.2" stroke="${borde}" stroke-width="1.4"/></g>`;
  };
  const BOTA = `<path d="M-0.6-5L0 0L5 0" fill="none" stroke="${O("cuero")}" stroke-width="7.2" stroke-linecap="round" stroke-linejoin="round"/><path d="M-2.6 2.9H7.6" stroke="${O("cuero-borde")}" stroke-width="1.6" stroke-linecap="round"/>`;
  const MANO_QUIETO = [7, -14.6];   // dónde queda la mano de la ida en «quieto»: el bastón se dibujó con respecto a ella
  const PIEZAS = {
    baston: [{ capa: "frente", ancla: "mano", svg: `<path d="M8-31V0.8" stroke="${HALO_PIEZA}" stroke-width="5" stroke-linecap="round"/><path d="M8-31V0.8" stroke="${O("madera")}" stroke-width="2.6" stroke-linecap="round"/><circle cx="8" cy="-31" r="2.4" fill="${O("madera-borde")}"/>` }],
    botas: [{ capa: "frente", ancla: "pie0", svg: BOTA }, { capa: "frente", ancla: "pie1", svg: BOTA }],
    mochila: [{ capa: "atras", ancla: "torso", svg: `<rect x="-17.5" y="-33" width="12.5" height="18" rx="3.4" fill="${HALO_PIEZA}" stroke="${HALO_PIEZA}" stroke-width="4.5"/><rect x="-17.5" y="-33" width="12.5" height="18" rx="3.4" fill="${O("mochila")}" stroke="${O("mochila-borde")}" stroke-width="1.4"/><path d="M-17.5-19.5h12.5" stroke="${O("mochila-borde")}" stroke-width="1.2"/>` },
      { capa: "medio", ancla: "torso", svg: `<path d="M-5-30.5L4.5-20" stroke="${O("mochila-borde")}" stroke-width="1.8" stroke-linecap="round"/>` }],
    calabaza: [{ capa: "frente", ancla: "mano", svg: `<path d="M8.6-30.5Q11.5-30.5 12-29" stroke="${O("madera-borde")}" stroke-width="1" fill="none"/><g fill="${O("calabaza")}" stroke="${O("calabaza-borde")}" stroke-width="1.1"><circle cx="12.4" cy="-26.6" r="1.9"/><circle cx="12.4" cy="-22.4" r="3"/></g>` }],
    sombrero: [{ capa: "arriba", ancla: "torso", svg: `<g transform="translate(1.5 -47)"><ellipse cx="0" cy="-9" rx="20" ry="4.6" fill="${O("fieltro")}" stroke="${O("fieltro-borde")}" stroke-width="1.5"/><path d="M-11-10.5Q-11-24 0-24T11-10.5Z" fill="${O("fieltro")}" stroke="${O("fieltro-borde")}" stroke-width="1.5" stroke-linejoin="round"/><path d="M-11-12.6h22" stroke="${O("cuero-borde")}" stroke-width="2.4"/></g>` }],
    capa: [{ capa: "medio", ancla: "torso", svg: `<path d="M-6-31.5Q2.5-35.5 11.5-31.5L9.5-22Q2-19-6.5-22Z" fill="${O("capa")}" stroke="${O("capa-borde")}" stroke-width="1.3" stroke-linejoin="round"/>` }],
    concha: [{ capa: "frente", ancla: "torso", svg: concha(-11.25, -25, 0.95, false) }],
    // Fisterra: una concha dorada grande al frente del sombrero, con brillo y rayitos (la de la mochila se queda).
    concha_oro: [{ capa: "arriba", ancla: "torso", svg: `<circle cx="1.5" cy="-63" r="9.5" fill="${DORADO}" opacity=".35"/><g stroke="${DORADO}" stroke-width="2" stroke-linecap="round"><path d="M-7.7 -65.5L-12.0 -66.6"/><path d="M-4.6 -70.3L-7.5 -73.7"/><path d="M1.5 -72.5L1.5 -77.0"/><path d="M7.6 -70.3L10.5 -73.7"/><path d="M10.7 -65.5L15.0 -66.6"/></g><g stroke="${HALO_PIEZA}" stroke-width="3.2" fill="none"><path d="M1.5-57.6L-5.3-64.4Q-5.6-70.4 1.5-70.6Q8.6-70.4 8.3-64.4Z"/></g>` + concha(1.5, -63, 1.08, true) }],
  };
  let recortes = 0;   // cada cara con su recorte: puede haber varios mapas en la página

  /** La cabeza: la foto recortada en círculo; sin foto (o si no carga), un color con banda. `color` = el aro de su tramo en el grupo. */
  function cabeza(padre, r, foto, color) {
    const fuera = el("g", {}, padre), g = el("g", {}, fuera), tinta = color || "var(--accent)";
    el("circle", { r: r + 2.4, fill: HALO }, g);
    el("circle", { r, fill: tinta }, g);
    el("path", { d: `M${-r * 0.93} ${-r * 0.3}Q0 ${-r * 0.75} ${r * 0.93} ${-r * 0.3}`, fill: "none", stroke: HALO, "stroke-width": r * 0.22 }, g);
    if (foto) {   // la foto va encima: mientras carga se ve la banda
      const id = "v-cara" + ++recortes;
      el("circle", { r }, el("clipPath", { id }, g));
      const img = el("image", { x: -r, y: -r, width: 2 * r, height: 2 * r, preserveAspectRatio: "xMidYMid slice", "clip-path": `url(#${id})` }, g);
      const aro = el("circle", { r, fill: "none", stroke: tinta, "stroke-width": color ? 3 : 2.2 }, g);
      img.addEventListener("error", () => { img.remove(); aro.remove(); });
      img.setAttribute("href", foto);
    }
    // la cara no se voltea cuando el corredor mira a la izquierda
    return { pon: (x, y) => fuera.setAttribute("transform", `translate(${x} ${y})`), mira: (lado) => g.setAttribute("transform", `scale(${lado} 1)`) };
  }

  const mas = (p, a, l) => [p[0] + Math.sin(a) * l, p[1] + Math.cos(a) * l];
  const pt = (p) => p[0].toFixed(1) + " " + p[1].toFixed(1);
  function huesos(modo, fase) {
    const corre = modo === "corre", cadera = [0, M.cadera], hombro = [corre ? M.inclina : 0, M.hombro];
    return { cadera, hombro, lados: [0, Math.PI].map((o, i) => {
      const pierna = corre ? Math.sin(fase + o) * 0.8 : (i ? -0.22 : 0.22), dobla = corre ? Math.max(0, Math.cos(fase + o)) * 1.25 + 0.1 : 0;   // la rodilla se dobla al llevar la pierna adelante
      const rodilla = mas(cadera, pierna, M.muslo), pie = mas(rodilla, pierna - dobla, M.muslo);
      const brazo = corre ? -Math.sin(fase + o) * 0.85 : modo === "festeja" ? (i ? -1 : 1) * 2.35 : (i ? -0.45 : 0.45);
      const codo = mas(hombro, brazo, M.brazo), mano = mas(codo, corre ? brazo + 1.45 : modo === "festeja" ? brazo + (i ? -0.35 : 0.35) : brazo, M.brazo);
      if (modo === "mira" && i) {   // el brazo de enfrente doblado hacia arriba: mira su reloj
        const c = mas(hombro, 0.7, M.brazo);
        return { rodilla, pie, codo: c, mano: mas(c, 2.5, M.brazo) };
      }
      if (modo === "gana") {   // brazos largos y abiertos, por fuera de la cabeza (en «festeja» quedan detrás de ella)
        const s = i ? -1 : 1, alza = mas(hombro, s * (1.65 + 0.2 * Math.sin(fase)), M.gana);
        return { rodilla, pie, codo: alza, mano: mas(alza, s * (2.5 + 0.35 * Math.sin(fase)), M.gana) };
      }
      return { rodilla, pie, codo, mano };
    }) };
  }
  const trazo = (padre, color, ancho, cap = "round") => el("path", { fill: "none", stroke: color, "stroke-width": ancho, "stroke-linecap": cap, "stroke-linejoin": "round" }, padre);

  /** El reloj (quien.reloj): en la muñeca del brazo de enfrente. La correa cruza el antebrazo al 74 % y la carátula va encima, sin girar.
   Devuelve cómo ponerlo según el codo y la mano. */
  function reloj(padre) {
    const g = el("g", {}, padre), correa = trazo(g, RELOJ, 3.6, "butt"), cara = el("g", {}, g);
    el("circle", { r: 4.4, fill: RELOJ }, cara);
    el("circle", { r: 3.3, fill: RELOJ_CARA }, cara);
    el("path", { d: "M0 0L-1.6 -1.6M0 0L2.1 -1", fill: "none", stroke: RELOJ, "stroke-width": 0.8, "stroke-linecap": "round" }, cara);
    return (codo, mano) => {
      const dx = mano[0] - codo[0], dy = mano[1] - codo[1], l = Math.hypot(dx, dy) || 1, nx = -dy / l, ny = dx / l;
      const c = [codo[0] + dx * 0.74, codo[1] + dy * 0.74];
      correa.setAttribute("d", `M${pt([c[0] - nx * 5.6, c[1] - ny * 5.6])}L${pt([c[0] + nx * 5.6, c[1] + ny * 5.6])}`);
      cara.setAttribute("transform", `translate(${pt(c)})`);
    };
  }

  /** Un corredor dentro de `padre`. `quien`: {foto, color, reloj, paso, piezas}. `pose("quieto" | "mira" | "corre" | "festeja" | "gana", fase)` y `coloca(x, y, escala, lado)`. */
  function monito(padre, quien = {}) {
    const g = el("g", { class: "v-corredor" }, padre);
    const halo = trazo(g, HALO, M.g.torso * 0.55 + 6), haloT = trazo(g, HALO, M.g.torso + 5);
    const lado = (frente) => {
      const c = el("g", {}, g), t = frente ? ROPA : ATRAS;
      return { c, muslo: trazo(c, t, M.g.muslo), pierna: trazo(c, t, M.g.pierna), tenis: trazo(c, TENIS, M.g.tenis), brazo: trazo(c, t, M.g.brazo) };
    };
    const piezas = Array.isArray(quien.piezas) ? quien.piezas.filter((p) => PIEZAS[p]) : [];   // con piezas (el Camino) manda lo que se suma, no un objeto suelto
    const capas = { atras: el("g", {}, g), medio: null, frente: null, arriba: null }, partes = [];   // `atras`: detrás de todo el cuerpo (después del halo)
    const atras = lado(false), torso = trazo(g, "var(--accent)", M.g.torso);
    capas.medio = el("g", {}, g);
    const delante = lado(true);
    capas.frente = el("g", {}, g);
    const paso = !piezas.length && quien.paso && OBJETOS[quien.paso.objeto] ? quien.paso : null, enMano = !!paso && paso.donde === "mano";
    const ponReloj = quien.reloj && !enMano ? reloj(delante.c) : null;   // la persona tiene reloj: se ve en su muñeca y, quieta, lo mira (con algo en esa mano, sin reloj)
    const objM = el("g", { class: "v-objeto" }, g);   // encima del brazo, debajo de la cabeza
    const cara = cabeza(g, M.r, quien.foto, quien.color);
    const objC = el("g", { class: "v-objeto" }, g);   // el sombrero va sobre la cabeza
    capas.arriba = el("g", {}, g);
    piezas.forEach((p) => PIEZAS[p].forEach((x) => {
      const n = el("g", { class: "v-pieza", "data-pieza": p }, capas[x.capa]);
      n.innerHTML = x.svg;
      partes.push({ ancla: x.ancla, g: n });
    }));
    if (paso) (enMano ? objM : objC).innerHTML = OBJETOS[paso.objeto];
    function pose(modo, fase = 0) {
      if (enMano && modo === "festeja") modo = "gana";   // con algo en la mano los brazos van abiertos: así no se esconde detrás de la cabeza
      const H = huesos(ponReloj && modo === "quieto" ? "mira" : modo, fase);
      let todo = "";
      [atras, delante].forEach((p, i) => {
        const s = H.lados[i], dedo = [s.pie[0] + M.g.tenis * 0.7, s.pie[1]];
        p.muslo.setAttribute("d", `M${pt(H.cadera)}L${pt(s.rodilla)}`);
        p.pierna.setAttribute("d", `M${pt(s.rodilla)}L${pt(s.pie)}`);
        p.tenis.setAttribute("d", `M${pt(s.pie)}L${pt(dedo)}`);
        p.brazo.setAttribute("d", `M${pt(H.hombro)}L${pt(s.codo)}L${pt(s.mano)}`);
        todo += `M${pt(H.cadera)}L${pt(s.rodilla)}L${pt(s.pie)}L${pt(dedo)}M${pt(H.hombro)}L${pt(s.codo)}L${pt(s.mano)}`;
        if (i === 1 && ponReloj) ponReloj(s.codo, s.mano);
        if (i === 1 && enMano) {   // cuelga de la mano, apartado de la cabeza (radio 17.4 + la mitad del objeto)
          const cx = H.hombro[0] + M.cuello, dx = s.mano[0] - cx, dy = s.mano[1] - M.cy, d = Math.hypot(dx, dy) || 1;
          const lejos = Math.max(d + 8, 17.4 + 11);
          objM.setAttribute("transform", `translate(${(cx + (dx / d) * lejos).toFixed(1)} ${(M.cy + (dy / d) * lejos).toFixed(1)})`);
        }
      });
      partes.forEach((x) => {   // cada pieza sigue a lo suyo: hombro (torso y cabeza), mano de la ida o pie
        const a = x.ancla, dx = H.hombro[0];
        const [mx, my] = a === "mano" ? H.lados[0].mano : a === "pie0" ? H.lados[0].pie : a === "pie1" ? H.lados[1].pie : [dx, 0];
        x.g.setAttribute("transform", a === "mano" ? `translate(${(mx - MANO_QUIETO[0]).toFixed(1)} ${(my - MANO_QUIETO[1]).toFixed(1)})` : a === "torso" ? `translate(${dx} 0)` : `translate(${mx.toFixed(1)} ${my.toFixed(1)})`);
      });
      const t = `M${pt(H.cadera)}L${pt(H.hombro)}`;
      halo.setAttribute("d", todo); haloT.setAttribute("d", t); torso.setAttribute("d", t);
      cara.pon(H.hombro[0] + M.cuello, M.cy);
      if (paso && !enMano) objC.setAttribute("transform", `translate(${H.hombro[0] + M.cuello} ${M.cy})`);
    }
    const coloca = (x, y, k = 1, haciaDonde = 1) => {
      g.setAttribute("transform", `translate(${x} ${y}) scale(${k * haciaDonde} ${k})`);
      cara.mira(haciaDonde);
    };
    pose("quieto");
    return { g, pose, coloca };
  }

  /** La distancia entre corredores según cuántos son: con más de 3, más juntos (achocados). */
  const sepDe = (n) => (n <= 3 ? SEP : SEP_MUCHOS);

  /** Lo que ocupan `n` corredores juntos (más la insignia si `resto` > 0), respecto al punto donde van: {x0, x1, y0, y1}. `sep` = distancia entre ellos. */
  function caja(n, resto, k = 1, sep = null) {
    if (sep === null) sep = sepDe(n);
    const medio = ((n - 1) * sep) / 2 + MEDIO;
    return { x0: -medio * k, x1: (medio + (resto > 0 ? MAS : 0)) * k, y0: -ALTO * k, y1: BAJO * k };
  }

  /** Varios corredores juntos y parejos (uno solo también vale), en el orden de la lista; `resto` > 0 agrega «+N» a la derecha.
   `sep` = distancia entre ellos (sin ella, `sepDe(n)`; más chica, más encimados: la tarjeta de Hoy). Quien trae `yo` va en su lugar de la fila
   pero pintado encima de los demás. */
  function peloton(padre, lista, resto = 0, sep = null) {
    const g = el("g", { class: "v-peloton", "aria-hidden": "true" }, padre);
    const todos = lista.map((q) => monito(g, q)), n = todos.length;
    if (sep === null) sep = sepDe(n);
    lista.forEach((q, i) => { if (q && q.yo) g.appendChild(todos[i].g); });   // encima: su nodo al final, `todos[i]` sigue siendo el lugar i
    let insignia = null;
    if (resto > 0) {
      insignia = el("g", { class: "v-mas-n" }, g);
      el("circle", { r: 14, fill: "var(--surface)", stroke: "var(--ink)", "stroke-width": 1.5 }, insignia);
      el("text", { y: 5, "text-anchor": "middle", "font-size": 14, "font-weight": 700, "font-family": "var(--font-sans)", fill: "var(--ink)" }, insignia).textContent = "+" + resto;
    }
    return {
      g,
      pose(modo, fase = 0) { todos.forEach((m, i) => m.pose(modo, fase + i * 1.9)); },
      coloca(x, y, k = 1, lado = 1) {
        todos.forEach((m, i) => m.coloca(x + (i - (n - 1) / 2) * sep * k, y, k, lado));
        if (insignia) insignia.setAttribute("transform", `translate(${x + (((n - 1) / 2) * sep + MEDIO + MAS / 2) * k} ${y + M.cy * k}) scale(${k})`);
      },
    };
  }

  /** El dibujo de un objeto suelto (la estampita del pasaporte): un `<svg>` con su recuadro según vaya en la cabeza o en la mano; "" si no existe. */
  const CAJA_OBJ = { cabeza: "-24 -30 48 24", mano: "-12 -12 24 24" };
  const estampa = (objeto, donde) => (OBJETOS[objeto] ? `<svg viewBox="${CAJA_OBJ[donde] || CAJA_OBJ.mano}" focusable="false" aria-hidden="true">${OBJETOS[objeto]}</svg>` : "");

  /** Una pieza suelta del Camino (la fila de piezas del pasaporte): un `<svg>` con su recuadro, dibujada como va en «quieto» (con sus capas en orden;
   los pies y la mano, donde quedan en esa pose); "" si no existe. */
  const CAJA_PIEZA = { baston: "-10 -33 36 36", botas: "-8 -13 20 20", mochila: "-23 -36 24 24", calabaza: "4 -32 16 16", sombrero: "-20 -73 43 24", capa: "-8 -37 22 18", concha: "-19 -33 16 16", concha_oro: "-15 -80 33 33" };
  const CAPAS = ["atras", "medio", "frente", "arriba"];
  function pieza(nombre) {
    if (!PIEZAS[nombre] || !CAJA_PIEZA[nombre]) return "";
    const H = huesos("quieto", 0);
    const sitio = (a) => (a === "pie0" ? `translate(${pt(H.lados[0].pie)})` : a === "pie1" ? `translate(${pt(H.lados[1].pie)})`
      : a === "mano" ? `translate(${(H.lados[0].mano[0] - MANO_QUIETO[0]).toFixed(1)} ${(H.lados[0].mano[1] - MANO_QUIETO[1]).toFixed(1)})` : "");
    const dentro = CAPAS.map((c) => PIEZAS[nombre].filter((x) => x.capa === c).map((x) => `<g transform="${sitio(x.ancla)}">${x.svg}</g>`).join("")).join("");
    return `<svg viewBox="${CAJA_PIEZA[nombre]}" focusable="false" aria-hidden="true">${dentro}</svg>`;
  }

  return { monito, peloton, caja, sepDe, estampa, pieza };
})();
