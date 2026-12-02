// El corredor «cabezón» de Tu viaje: en el mapa (viaje.js) y en las escenas. SVG a mano, sin librerías; colores solo con variables de
// tokens.css. El origen está en los pies y mira a la derecha. Se pide solo al abrir Tu viaje (vista_progreso.js). El dibujo es el de la
// muestra aprobada (docs/muestras/viaje2_pagina.html, opción «cabezon»).
const CORREDOR = (() => {
  const HALO = "var(--viaje-mono-halo)", ROPA = "var(--viaje-mono-ropa)", ATRAS = "var(--viaje-mono-ropa2)", TENIS = "var(--viaje-mono-tenis)";
  const RELOJ = "var(--viaje-mono-reloj)", RELOJ_CARA = "var(--viaje-mono-reloj-cara)";
  const M = { cadera: -18, hombro: -29, inclina: 3, muslo: 9, brazo: 8, gana: 11, r: 15, cy: -47, cuello: 1.5, g: { torso: 12, muslo: 7, pierna: 5.5, tenis: 6.5, brazo: 5 } };
  // Lo que ocupa uno (con escala 1): a cada lado de los pies, hacia arriba y hacia abajo. En pelotón: entre uno y otro, y la insignia «+N».
  const MEDIO = 22, ALTO = 64.4, BAJO = 4, SEP = 33, SEP_MUCHOS = 22, MAS = 32;
  const el = (tag, at = {}, padre) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const k in at) n.setAttribute(k, at[k]);
    if (padre) padre.appendChild(n);
    return n;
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

  /** Un corredor dentro de `padre`. `quien`: {foto, color, reloj}. `pose("quieto" | "mira" | "corre" | "festeja" | "gana", fase)` y `coloca(x, y, escala, lado)`. */
  function monito(padre, quien = {}) {
    const g = el("g", { class: "v-corredor" }, padre);
    const halo = trazo(g, HALO, M.g.torso * 0.55 + 6), haloT = trazo(g, HALO, M.g.torso + 5);
    const lado = (frente) => {
      const c = el("g", {}, g), t = frente ? ROPA : ATRAS;
      return { c, muslo: trazo(c, t, M.g.muslo), pierna: trazo(c, t, M.g.pierna), tenis: trazo(c, TENIS, M.g.tenis), brazo: trazo(c, t, M.g.brazo) };
    };
    const atras = lado(false), torso = trazo(g, "var(--accent)", M.g.torso), delante = lado(true);
    const ponReloj = quien.reloj ? reloj(delante.c) : null;   // la persona tiene reloj: se ve en su muñeca y, quieta, lo mira
    const cara = cabeza(g, M.r, quien.foto, quien.color);
    function pose(modo, fase = 0) {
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
      });
      const t = `M${pt(H.cadera)}L${pt(H.hombro)}`;
      halo.setAttribute("d", todo); haloT.setAttribute("d", t); torso.setAttribute("d", t);
      cara.pon(H.hombro[0] + M.cuello, M.cy);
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

  return { monito, peloton, caja, sepDe };
})();
