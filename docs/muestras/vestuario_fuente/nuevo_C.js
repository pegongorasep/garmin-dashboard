
  /** Una cosa suelta (la fila de «Mi monito», el pasaporte): un `<svg>` con su recuadro, dibujada como va en «quieto» en el monito; "" si no existe. */
  const CAJA_PIEZA = {/*@CAJAS@*/};
  function pieza(nombre) {
    const p = PIEZAS[nombre];
    if (!p || !CAJA_PIEZA[nombre]) return "";
    const d = CUERPOS.monito, F = marcos(d, huesos(d.M, "quieto", 0));
    const dentro = CAPAS.map((c) => p.partes.filter((x) => x.capa === c && !x.detalle).map((x) => `<g transform="${tf(F[x.marco])}">${dibujo(x, d)}</g>`).join("")).join("");
    return `<svg viewBox="${CAJA_PIEZA[nombre]}" focusable="false" aria-hidden="true">${dentro}</svg>`;
  }

  // ── Revisiones de regiones (para la consola y la prueba) ──
  const mundo = (m, [x0, y0, x1, y1]) => {   // la caja de un marco, ya en el mundo (el cuadro que la contiene)
    const c = Math.cos((m.r * Math.PI) / 180), s = Math.sin((m.r * Math.PI) / 180);
    const ps = [[x0, y0], [x1, y0], [x0, y1], [x1, y1]].map(([x, y]) => [m.x + m.k * (c * x - s * y), m.y + m.k * (s * x + c * y)]);
    return [Math.min(...ps.map((p) => p[0])), Math.min(...ps.map((p) => p[1])), Math.max(...ps.map((p) => p[0])), Math.max(...ps.map((p) => p[1]))];
  };
  /** Pares de regiones que se enciman en «quieto» (sin contar las capas sobre el cuerpo ni mano/muñeca). [] = bien. */
  function regionesEncimadas(cual = "monito") {
    const d = CUERPOS[cual], F = marcos(d, huesos(d.M, "quieto", 0)), lista = [];
    Object.keys(REGIONES).forEach((r) => [].concat(REGIONES[r].marco).forEach((m) => lista.push([r, mundo(F[m], REGIONES[r].caja(d))])));
    const fuera = [];
    for (let i = 0; i < lista.length; i++) for (let j = i + 1; j < lista.length; j++) {
      const [a, A] = lista[i], [b, B] = lista[j];
      if (a === b || SIN_CONTAR(a, b)) continue;
      if (A[0] < B[2] - 0.01 && B[0] < A[2] - 0.01 && A[1] < B[3] - 0.01 && B[1] < A[3] - 0.01) fuera.push(a + " / " + b);
    }
    return fuera;
  }
  /** Revisa en el navegador (getBBox) que cada parte de cada cosa quede dentro de la región de su ranura (la de su base, si es mejora). Devuelve las que se salen. */
  function revisa(ids, cual = "monito", tolerancia = 1) {
    const d = CUERPOS[cual], fuera = [], svg = el("svg", { width: 0, height: 0, style: "position:absolute" }, document.body);
    ids.forEach((id) => {
      const r = REGIONES[ranuraDe(id)];
      if (!r) return;
      const [x0, y0, x1, y1] = r.caja(d);
      PIEZAS[id].partes.forEach((x) => {
        const g = el("g", {}, svg); g.innerHTML = dibujo(x, d);
        const b = g.getBBox();
        if (![].concat(r.marco).includes(x.marco)) fuera.push(`${id}: va en «${x.marco}» y su región es «${r.marco}»`);
        else if (b.x < x0 - tolerancia || b.y < y0 - tolerancia || b.x + b.width > x1 + tolerancia || b.y + b.height > y1 + tolerancia)
          fuera.push(`${id}${x.detalle ? " (detalle)" : ""}: [${b.x.toFixed(1)} ${b.y.toFixed(1)} ${(b.x + b.width).toFixed(1)} ${(b.y + b.height).toFixed(1)}] fuera de ${ranuraDe(id)} [${x0} ${y0} ${x1} ${y1}]`);
        g.remove();
      });
    });
    svg.remove();
    return fuera;
  }

  return { monito, figura, peloton, caja, sepDe, estampa, pieza, revisa, regionesEncimadas, ranuraDe, ORDEN, datos: { PIEZAS, CUERPOS, REGIONES, huesos, marcos, tf, dibujo } };
})();
