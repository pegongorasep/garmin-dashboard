  const mas = (p, a, l) => [p[0] + Math.sin(a) * l, p[1] + Math.cos(a) * l];
  const pt = (p) => p[0].toFixed(1) + " " + p[1].toFixed(1);
  function huesos(M, modo, fase) {
    const corre = modo === "corre", cadera = [0, M.cadera], hombro = [corre ? M.inclina : 0, M.hombro];
    return { cadera, hombro, lados: [0, Math.PI].map((o, i) => {
      const pierna = corre ? Math.sin(fase + o) * 0.8 : (i ? -0.22 : 0.22), dobla = corre ? Math.max(0, Math.cos(fase + o)) * 1.25 + 0.1 : 0;   // la rodilla se dobla al llevar la pierna adelante
      const rodilla = mas(cadera, pierna, M.muslo), pie = mas(rodilla, pierna - dobla, M.muslo);
      const brazo = corre ? -Math.sin(fase + o) * 0.85 : modo === "festeja" ? (i ? -1 : 1) * 2.35 : (i ? -0.62 : 0.7);
      const codo = mas(hombro, brazo, M.brazo), mano = mas(codo, corre ? brazo + 1.45 : modo === "festeja" ? brazo + (i ? -0.35 : 0.35) : brazo, M.brazo);
      if (modo === "mira" && i) {   // el brazo de enfrente doblado hacia arriba: mira su reloj
        const c = mas(hombro, 0.2, M.brazo);   // el brazo baja pegado al cuerpo y el antebrazo sale hacia el frente, por debajo del pecho
        return { rodilla, pie, codo: c, mano: mas(c, 1.3, M.brazo) };
      }
      if (modo === "gana") {   // brazos largos y abiertos, por fuera de la cabeza (en «festeja» quedan detrás de ella)
        const s = i ? -1 : 1, alza = mas(hombro, s * (1.65 + 0.2 * Math.sin(fase)), M.gana);
        return { rodilla, pie, codo: alza, mano: mas(alza, s * (2.5 + 0.35 * Math.sin(fase)), M.gana) };
      }
      return { rodilla, pie, codo, mano };
    }) };
  }
  const trazo = (padre, color, ancho, cap = "round") => el("path", { fill: "none", stroke: color, "stroke-width": ancho, "stroke-linecap": cap, "stroke-linejoin": "round" }, padre);

  /** La silueta blanca de una cosa: el mismo dibujo con todo en blanco y los trazos más gruesos en `w` (= 2 x el borde). Las cosas no llevan halo propio:
   `cuerpo()` pinta UNA vez, debajo de todo, la silueta del cuerpo y de todas las cosas juntas, y así el borde blanco es uno solo y delgado. */
  function silueta(s, w) {
    const pila = [{ sw: 0, fill: true }];
    return s.replace(/<(\/?)(\w+)([^>]*?)(\/?)>/g, (m, cierra, tag, at, auto) => {
      if (cierra) { if (tag === "g") pila.pop(); return m; }
      const A = {}; (at.match(/[\w:-]+="[^"]*"/g) || []).forEach((p) => { const i = p.indexOf("="); A[p.slice(0, i)] = p.slice(i + 2, -1); });
      const her = pila[pila.length - 1], sw = A["stroke-width"] !== undefined ? parseFloat(A["stroke-width"]) : her.sw;
      const lleno = A.fill !== undefined ? A.fill !== "none" : her.fill;
      delete A.opacity;
      if (tag === "g") { if (A.fill !== undefined && lleno) A.fill = HALO; if (A.stroke !== undefined) A.stroke = HALO; if (A["stroke-width"] !== undefined) A["stroke-width"] = sw + w; if (!auto) pila.push({ sw, fill: lleno }); }
      else { A.fill = lleno ? HALO : "none"; A.stroke = HALO; A["stroke-width"] = +(sw + w).toFixed(2); A["stroke-linecap"] = "round"; A["stroke-linejoin"] = "round"; }
      return "<" + tag + Object.keys(A).map((k) => ` ${k}="${A[k]}"`).join("") + (auto ? "/" : "") + ">";
    });
  }
  // Los cuerpos. `M` = huesos (largos y dónde va la cabeza), `g` = grosores, `k` = escala de cada marco (1 = como se dibujaron las cosas), `L` = largo del tronco en su marco,
  // `suelo` = de la mano al piso en el marco de la mano. La figura: cabeza de radio 8 (1/5 del alto), cuello, tronco de 16 y piernas de 39; unas 5 cabezas de alto.
  const CUERPOS = {
    monito: { nombre: "monito", M, g: M.g, E: 1.5, k: { cabeza: 1, cuello: 1, tronco: 1, muneca: 1, mano: 1, pie: 1, reloj: 1 }, L: 11, suelo: 15.4 },
    figura: { nombre: "figura", M: { cadera: -39, hombro: -55, inclina: 5, muslo: 20, brazo: 13.3, gana: 15, r: 8, cy: -74, cuello: 1.2 },
      g: { torso: 14, muslo: 6.4, pierna: 4.8, tenis: 5.2, brazo: 3.8, cuello: 4.4 }, E: 1.4, cuello: true,
      k: { cabeza: 8 / 15, cuello: 0.7, tronco: 14 / 12, muneca: 0.8, mano: 1.5, pie: 0.8, reloj: 0.8 }, L: 16 / (14 / 12), suelo: 21.3 },
  };
  /** Dónde está cada marco en esta pose: {x, y, r (grados), k}. La cosa se pinta dentro de `translate rotate scale` de su marco. */
  function marcos(d, H) {
    const [hx, hy] = H.hombro, [cx, cy] = H.cadera, rad = 180 / Math.PI, a = H.lados[0];
    const lean = Math.atan2(hx - cx, cy - hy) * rad, dir = Math.atan2(a.mano[1] - a.codo[1], a.mano[0] - a.codo[0]) * rad;
    return {
      cabeza: { x: hx + d.M.cuello, y: d.M.cy, r: 0, k: d.k.cabeza },
      cuello: { x: hx, y: hy, r: lean, k: d.k.cuello },
      tronco: { x: hx, y: hy, r: lean, k: d.k.tronco },
      muneca: { x: a.codo[0] + 0.74 * (a.mano[0] - a.codo[0]), y: a.codo[1] + 0.74 * (a.mano[1] - a.codo[1]), r: dir, k: d.k.muneca },
      mano: { x: a.mano[0], y: a.mano[1], r: 0, k: d.k.mano },
      pie0: { x: H.lados[0].pie[0], y: H.lados[0].pie[1], r: 0, k: d.k.pie },
      pie1: { x: H.lados[1].pie[0], y: H.lados[1].pie[1], r: 0, k: d.k.pie },
    };
  }
  const tf = (m) => `translate(${m.x.toFixed(2)} ${m.y.toFixed(2)})` + (m.r ? ` rotate(${m.r.toFixed(2)})` : "") + (m.k !== 1 ? ` scale(${m.k.toFixed(4)})` : "");
  const dibujo = (x, d) => (typeof x.svg === "function" ? x.svg(d) : x.svg);

  /** El reloj (quien.reloj): en la muñeca del brazo de enfrente. La correa cruza el antebrazo al 74 % y la carátula va encima, sin girar. `k` = escala (la figura es más delgada). */
  function reloj(padre, k = 1, haloG, E = 1.5) {
    const hr = el("circle", { r: 4.4 * k + E, fill: HALO }, haloG), g = el("g", {}, padre), correa = trazo(g, RELOJ, 3.6 * k, "butt"), cara = el("g", {}, g), c = el("g", { transform: `scale(${k})` }, cara);
    el("circle", { r: 4.4, fill: RELOJ }, c);
    el("circle", { r: 3.3, fill: RELOJ_CARA }, c);
    el("path", { d: "M0 0L-1.6 -1.6M0 0L2.1 -1", fill: "none", stroke: RELOJ, "stroke-width": 0.8, "stroke-linecap": "round" }, c);
    return (codo, mano) => {
      const dx = mano[0] - codo[0], dy = mano[1] - codo[1], l = Math.hypot(dx, dy) || 1, nx = -dy / l, ny = dx / l, a = 3.2 * k;
      const p = [codo[0] + dx * 0.74, codo[1] + dy * 0.74];
      correa.setAttribute("d", `M${pt([p[0] - nx * a, p[1] - ny * a])}L${pt([p[0] + nx * a, p[1] + ny * a])}`);
      cara.setAttribute("transform", `translate(${pt(p)})`); hr.setAttribute("cx", p[0].toFixed(1)); hr.setAttribute("cy", p[1].toFixed(1));
    };
  }

  /** Un cuerpo (`d` de CUERPOS) dentro de `padre`. `quien`: {foto, color, reloj, paso, viste (ids de cosa; antes `piezas`), nivel: "mini", regiones}.
   `pose("quieto" | "mira" | "corre" | "festeja" | "gana", fase)` y `coloca(x, y, escala, lado)`. Al animar solo cambian `transform`: las cosas no se vuelven a dibujar. */
  function cuerpo(d, padre, quien = {}) {
    const gr = d.g, g = el("g", { class: "v-corredor" }, padre), grande = d.nombre === "figura", mini = quien.nivel === "mini";
    const E = mini ? 3 : d.E, capaHalo = el("g", { class: "v-halo" }, g), tw = (w) => trazo(capaHalo, HALO, w + 2 * E);   // el borde blanco: uno solo, debajo de todo
    const haloT = tw(gr.torso), haloN = d.cuello ? tw(gr.cuello) : null;
    const lado = (frente) => {
      const c = el("g", {}, g), t = frente ? ROPA : ATRAS;
      return { c, muslo: trazo(c, t, gr.muslo), pierna: trazo(c, t, gr.pierna), tenis: trazo(c, TENIS, gr.tenis), brazo: trazo(c, t, gr.brazo),
        h: { muslo: tw(gr.muslo), pierna: tw(gr.pierna), tenis: tw(gr.tenis), brazo: tw(gr.brazo) } };
    };
    const viste = (quien.viste || quien.piezas || []).filter((p) => PIEZAS[p] && (!mini || MINI.has(ranuraDe(p))));   // con cosas manda lo que se suma, no un objeto suelto
    const capas = { halo: capaHalo, atras: el("g", {}, g), brazo: null, medio: null, frente: null, arriba: null, regiones: null }, partes = [];
    const atras = lado(false);
    capas.brazo = el("g", {}, g);   // sobre el brazo de atrás (pulsera), bajo el torso
    const torso = trazo(g, "var(--accent)", gr.torso), cuello = d.cuello ? trazo(g, ROPA, gr.cuello) : null;
    capas.medio = el("g", {}, g);
    const delante = lado(true);
    capas.frente = el("g", {}, g);
    const paso = !grande && !viste.length && quien.paso && OBJETOS[quien.paso.objeto] ? quien.paso : null, enMano = !!paso && paso.donde === "mano";
    const ponReloj = quien.reloj && !enMano && !mini ? reloj(delante.c, d.k.reloj, capaHalo, E) : null;   // con reloj Garmin: se ve en su muñeca y, quieta, lo mira
    const objM = el("g", { class: "v-objeto" }, g);   // encima del brazo, debajo de la cabeza
    const cara = cabeza(g, d.M.r, quien.foto, quien.color, E);   // el aro de color y la foto nunca se tapan: lo de la cabeza va encima del aro (y <= -13.4), no sobre la cara
    const objC = el("g", { class: "v-objeto" }, g);
    capas.arriba = el("g", {}, g);
    capas.regiones = el("g", { class: "v-regiones" }, g);
    viste.forEach((id) => PIEZAS[id].partes.forEach((x) => {
      if (x.detalle && !grande) return;   // la capa `detalle` solo se ve en la figura grande
      const s = dibujo(x, d), k = d.k[x.marco.replace(/\d$/, "")];
      [[capas[x.capa], s, "v-pieza"], [capaHalo, silueta(s, (2 * E) / k), "v-silueta"]].forEach(([capa, svg, clase]) => {   // la cosa y su silueta blanca (en la capa del borde)
        const w = el("g", {}, capa), m = x.mece ? el("g", {}, w) : null;   // w: el marco; m: el vaivén (capa, bufanda, borla, lo que cuelga)
        el("g", { class: clase, "data-pieza": id }, m || w).innerHTML = svg;
        partes.push({ marco: x.marco, w, m, mece: x.mece });
      });
    }));
    if (quien.regiones) Object.keys(REGIONES).forEach((r) => [].concat(REGIONES[r].marco).forEach((marco) => {   // «Ver regiones»: cada caja, punteada, en su marco
      const [x0, y0, x1, y1] = REGIONES[r].caja(d), w = el("g", {}, capas.regiones);
      el("rect", { x: x0, y: y0, width: x1 - x0, height: y1 - y0, fill: "none", stroke: "var(--accent)", "stroke-width": 0.9, "stroke-dasharray": "2.4 1.8" }, w);
      el("text", { x: x0 + 0.6, y: y0 + 2.6, "font-size": 2.8, fill: "var(--muted)", "font-family": "var(--font-sans)" }, w).textContent = r;
      partes.push({ marco, w, m: null });
    }));
    if (paso) (enMano ? objM : objC).innerHTML = OBJETOS[paso.objeto];
    function pose(modo, fase = 0) {
      if (enMano && modo === "festeja") modo = "gana";   // con algo en la mano los brazos van abiertos: así no se esconde detrás de la cabeza
      const H = huesos(d.M, ponReloj && modo === "quieto" ? "mira" : modo, fase);
      [atras, delante].forEach((p, i) => {
        const s = H.lados[i], dedo = [s.pie[0] + gr.tenis * 0.7, s.pie[1]];
        const ds = { muslo: `M${pt(H.cadera)}L${pt(s.rodilla)}`, pierna: `M${pt(s.rodilla)}L${pt(s.pie)}`, tenis: `M${pt(s.pie)}L${pt(dedo)}`, brazo: `M${pt(H.hombro)}L${pt(s.codo)}L${pt(s.mano)}` };
        Object.keys(ds).forEach((k) => { p[k].setAttribute("d", ds[k]); p.h[k].setAttribute("d", ds[k]); });
        if (i === 1 && ponReloj) ponReloj(s.codo, s.mano);
        if (i === 1 && enMano) {   // cuelga de la mano, apartado de la cabeza (radio 17.4 + la mitad del objeto)
          const cx = H.hombro[0] + d.M.cuello, dx = s.mano[0] - cx, dy = s.mano[1] - d.M.cy, dd = Math.hypot(dx, dy) || 1;
          const lejos = Math.max(dd + 8, 17.4 + 11);
          objM.setAttribute("transform", `translate(${(cx + (dx / dd) * lejos).toFixed(1)} ${(d.M.cy + (dy / dd) * lejos).toFixed(1)})`);
        }
      });
      const t = `M${pt(H.cadera)}L${pt(H.hombro)}`;
      haloT.setAttribute("d", t); torso.setAttribute("d", t);
      if (cuello) { const n = `M${pt(H.hombro)}L${pt([H.hombro[0] + d.M.cuello * 0.8, d.M.cy + d.M.r * 0.6])}`; cuello.setAttribute("d", n); haloN.setAttribute("d", n); }
      const F = marcos(d, H), bal = !REDUCIDO && modo === "corre";
      partes.forEach((x) => {
        x.w.setAttribute("transform", tf(F[x.marco]));
        if (x.m) x.m.setAttribute("transform", bal ? `rotate(${(x.mece[0] * Math.sin(fase - 1.3)).toFixed(2)} ${x.mece[1]} ${x.mece[2]})` : "");   // movimiento secundario: se mece al correr
      });
      cara.pon(H.hombro[0] + d.M.cuello, d.M.cy);
      if (paso && !enMano) objC.setAttribute("transform", `translate(${H.hombro[0] + d.M.cuello} ${d.M.cy})`);
    }
    const coloca = (x, y, k = 1, haciaDonde = 1) => {
      g.setAttribute("transform", `translate(${x} ${y}) scale(${k * haciaDonde} ${k})`);
      cara.mira(haciaDonde);
    };
    pose("quieto");
    return { g, pose, coloca, d };
  }
  const monito = (padre, quien) => cuerpo(CUERPOS.monito, padre, quien);
  const figura = (padre, quien) => cuerpo(CUERPOS.figura, padre, quien);
