// Celebraciones de logros: diez escenas dibujadas a mano en SVG (el monito, la meta, el confeti) y la tarjeta que las abre.
// Aquí solo se dibuja; qué se celebra y con qué datos lo decide Python. Colores de tokens.css, movimiento de pinta(ms) (sin CSS).
// Necesita base.js (sv, h, T). Referencia visual: docs/prototipos/celebraciones.html.
const CELEBRA = (() => {
  const el = (tag, attrs, padre) => { const n = sv(tag, attrs); if (padre) padre.append(n); return n; };
  const poner = (n, attrs) => { for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); };
  const entre = (v) => Math.min(Math.max(v, 0), 1);
  const suave = (k) => (k < .5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2);
  const brinco = (ms, dur, alto) => (ms > 0 && ms < dur ? -alto * Math.sin(Math.PI * ms / dur) : 0);
  const tramo = (ms, desde, dura) => entre((ms - desde) / dura);
  const mezcla = (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k];
  const sinMov = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  /** Escala que se pasa de largo y vuelve (para lo que «pop» al aparecer); 0 antes de empezar. */
  const pop = (s) => (s ? Math.min(s * 2, 1) + .35 * Math.sin(Math.PI * s) : 0);
  /** Segundos como m:ss (o h:mm:ss). */
  const reloj = (s) => {
    const t = Math.round(s), m = Math.floor(t / 60) % 60, ss = String(t % 60).padStart(2, "0");
    return t >= 3600 ? `${Math.floor(t / 3600)}:${String(m).padStart(2, "0")}:${ss}` : `${m}:${ss}`;
  };

  /** El monito: trazos redondos como el ícono de correr. Pies en (0,0), mira a la derecha. modo: quieto | corre | salto | gana. */
  const monito = (svg) => {
    const g = el("g", { fill: "none", stroke: "var(--ink)", "stroke-width": 3, "stroke-linecap": "round", "stroke-linejoin": "round" }, svg);
    const atras = el("path", { opacity: .5 }, g), torso = el("path", {}, g), banda = el("path", { stroke: "var(--accent)", "stroke-width": 2.2 }, g);
    const frente = el("path", {}, g), cabeza = el("circle", { r: 4.3, fill: "var(--ink)", stroke: "none" }, g);
    return (modo, fase, x, y, escala, opacidad = 1) => {
      const rebote = modo === "corre" ? -2 * Math.abs(Math.sin(fase)) : 0;
      const cadera = [-1.5, -13.5 + rebote], hombro = [1.2, -21.5 + rebote];
      const punta = (p, a, l) => [p[0] + l * Math.sin(a), p[1] + l * Math.cos(a)];
      const linea = (...p) => "M" + p.map((q) => q.map((v) => v.toFixed(1)).join(" ")).join(" L");
      const pierna = (m, f) => {
        let muslo = m ? -.3 : .3, doblez = 0;
        if (modo === "corre") { muslo = .15 + .75 * Math.sin(f); doblez = .2 + 1.35 * Math.max(0, Math.cos(f)); }
        if (modo === "salto") { muslo = m ? -.35 : .9; doblez = 1.5; }
        const rodilla = punta(cadera, muslo, 7);
        return linea(cadera, rodilla, punta(rodilla, muslo - doblez, 7));
      };
      const brazo = (m, f) => {
        let a = m ? -.35 : .35, b = a + .5;
        if (modo === "corre") { a = -.85 * Math.sin(f); b = a + 1.5; }
        if (modo === "salto" || modo === "gana") { a = m ? -2.45 : 2.45; b = m ? -2.9 : 2.9; }
        const codo = punta(hombro, a, 5.5);
        return linea(hombro, codo, punta(codo, b, 5));
      };
      frente.setAttribute("d", pierna(false, fase) + brazo(false, fase));
      atras.setAttribute("d", pierna(true, fase + Math.PI) + brazo(true, fase + Math.PI));
      torso.setAttribute("d", linea(cadera, hombro));
      banda.setAttribute("d", `M-.6 ${-29 + rebote}Q3 ${-31.5 + rebote} 6.8 ${-29.4 + rebote}M-.6 ${-29 + rebote}l-5 ${modo === "corre" ? -.5 + Math.sin(fase * 1.7) : 2}`);
      poner(cabeza, { cx: 3, cy: -27.5 + rebote });
      poner(g, { transform: `translate(${x} ${y}) scale(${escala})`, opacity: opacidad });
    };
  };

  /** Meta en perspectiva: poste de atrás, listón de lado a lado (el monito pasa por en medio) y poste de adelante. */
  const porteria = (svg, o) => {
    const A = [o.x + o.ancho, o.piso - 8 - o.alto], B = [o.x - o.ancho, o.piso + 8 - o.alto], M = [o.x, o.piso - o.alto];
    const poste = (x, y1, y2) => el("path", { d: `M${x} ${y1}V${y2}`, stroke: "var(--muted)", "stroke-width": 3.5, "stroke-linecap": "round" }, svg);
    const liston = () => el("path", { fill: "none", stroke: o.color, "stroke-width": o.grueso, "stroke-linejoin": "round" }, svg);
    poste(A[0], o.piso - 8, o.techo ? o.techo[0] : A[1] - 8);
    const atras = liston(), corre = monito(svg), frente = liston();
    poste(B[0], o.piso + 8, o.techo ? o.techo[1] : B[1] - 8);
    const mitad = (n, P, lado, ms) => {
      const k = entre(ms / 600), s = suave(k), vuelo = Math.sin(Math.PI * k);
      const fin = [M[0] + (P[0] + 5 * lado - M[0]) * s + 22 * vuelo, M[1] + (o.piso + (lado > 0 ? -12 : 6) - M[1]) * s - 10 * vuelo];
      const c = [(P[0] + fin[0]) / 2 + 10 * vuelo, (P[1] + fin[1]) / 2 - 12 * vuelo];
      n.setAttribute("d", ms <= 0 ? `M${P}L${M}` : `M${P}Q${c} ${fin}`);
    };
    return { corre, rompe(ms) { mitad(atras, A, 1, ms); mitad(frente, B, -1, ms); } };
  };

  const azar = (i) => { const s = Math.sin(i * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
  const COLORES = ["var(--accent)", "var(--festejo)", "var(--liston)", "var(--serie-1)", "var(--morado)"];
  /** Confeti: 24 papelitos salen de (x, piso - 60) y el resto de las esquinas; caen y se quedan en el piso. */
  const confeti = (svg, x, piso) => {
    const papeles = Array.from({ length: 70 }, (_, i) => {
      const desde = i % 2 ? [8, piso] : [332, piso];
      return { n: el("rect", { x: -2.5, y: -1.5, width: i % 3 ? 5 : 3, height: i % 3 ? 3 : 6, rx: .6, fill: COLORES[i % 5], opacity: 0 }, svg),
        x0: i < 24 ? x : desde[0], y0: i < 24 ? piso - 60 : desde[1],
        vx: i < 24 ? (azar(i) - .5) * 220 : (i % 2 ? 1 : -1) * (40 + azar(i) * 190), vy: -(130 + azar(i + 99) * 150),
        suelo: piso + 2 + azar(i + 7) * 12, giro: (azar(i + 3) - .5) * 900, tarda: azar(i + 5) * 350 };
    });
    return (ms) => papeles.forEach((p) => {
      const t = Math.max(ms - p.tarda, 0) / 1000, sube = -p.vy / 260, freno = (1 - Math.exp(-1.4 * t)) / 1.4;
      const cae = t < sube ? p.vy * t + 130 * t * t : -p.vy * p.vy / 520 + 55 * (t - sube) ** 1.5;
      const y = Math.min(p.y0 + cae, p.suelo), abajo = y >= p.suelo;
      poner(p.n, { opacity: t > 0 ? (abajo ? .8 : 1) : 0, transform: `translate(${p.x0 + p.vx * freno} ${y}) rotate(${abajo ? p.giro : p.giro * t})` });
    });
  };
  const chispas = (svg, x, y) => {
    const rayos = Array.from({ length: 9 }, (_, i) => el("path", { stroke: i % 2 ? "var(--festejo)" : "var(--accent)", "stroke-width": 3, "stroke-linecap": "round", opacity: 0 }, svg));
    return (ms) => rayos.forEach((r, i) => {
      const k = entre(ms / 600), a = Math.PI * (.05 + i * .1125), d = 24 + 22 * k, l = 9 * (1 - k);
      poner(r, { d: `M${x - d * Math.cos(a)} ${y - d * Math.sin(a)}l${-l * Math.cos(a)} ${-l * Math.sin(a)}`, opacity: k > 0 && k < 1 ? 1 : 0 });
    });
  };

  /** Lienzo de 340 de ancho con su piso a `piso`. */
  const lienzo = (caja, piso) => {
    const svg = el("svg", { viewBox: caja, "aria-hidden": "true", focusable: "false" });
    el("path", { d: `M6 ${piso + 2}H334`, stroke: "var(--grid)", "stroke-width": 4, "stroke-linecap": "round" }, svg);
    return svg;
  };
  const texto = (svg, t, attrs) => { const n = el("text", { "text-anchor": "middle", "font-weight": 700, fill: "var(--ink)", ...attrs }, svg); n.textContent = t; return n; };

  // --- sesión y semana: el monito corre a la meta (en la semana, más grande, con listón rojo y confeti) ---
  const CARRERAS = {
    sesion: { alto: 92, corrida: 1500, dura: 2500, meta: 232, final: 284 },
    semana: { alto: 158, corrida: 1800, dura: 4000, meta: 205, final: 262 },
  };
  const escenaCorredor = (tipo) => {
    const c = CARRERAS[tipo], grande = tipo === "semana", piso = c.alto - 20;
    const svg = lienzo(`0 0 340 ${c.alto}`, piso), estela = el("path", { stroke: "var(--muted)", "stroke-width": 2, "stroke-linecap": "round" }, svg);
    if (grande) {
      el("path", { d: `M${c.meta - 26} 30L${c.meta + 26} 14`, stroke: "var(--liston)", "stroke-width": 18, "stroke-linecap": "round" }, svg);
      texto(svg, T("sitio.celebra.meta"), { x: c.meta, y: 26.5, "font-size": 12, "letter-spacing": 2, fill: "var(--on-bad)", transform: `rotate(-17 ${c.meta} 22)` });
    }
    const p = porteria(svg, { x: c.meta, piso, techo: grande && [14, 30], ancho: grande ? 26 : 15, alto: grande ? 38 : 24, grueso: grande ? 7 : 4, color: grande ? "var(--liston)" : "var(--accent)" });
    const fiesta = grande ? confeti(svg, c.meta, piso) : chispas(svg, c.final, piso - 22);
    const caritas = grande ? [["🎉", 34], ["🥳", 312]].map(([e, x]) => { const t = texto(svg, e, { "font-size": 30, "font-weight": 400 }); return { t, x }; }) : [];
    const inicio = 24, donde = (ms) => inicio + (c.final - inicio) * suave(entre(ms / c.corrida));
    let cruce = 0;
    while (cruce < c.corrida && donde(cruce) < c.meta - 4) cruce += 10;
    const pinta = (ms) => {
      const x = donde(ms), despues = ms - c.corrida;
      const y = grande ? brinco(despues, 520, 34) + brinco(despues - 600, 460, 24) : brinco(despues, 560, 24);
      const modo = ms <= 0 ? "quieto" : ms < c.corrida ? "corre" : y < -1 ? "salto" : "gana";
      p.corre(modo, ms / 60, x, piso + y, grande ? 1.75 : 1.4);
      p.rompe(ms - cruce);
      fiesta(grande ? ms - cruce : despues - 100);
      estela.setAttribute("d", modo === "corre" && x > 60 ? [10, 20, 30].map((h, i) => `M${x - 22 - i % 2 * 6} ${piso - h}h-${12 + i % 2 * 8}`).join("") : "");
      caritas.forEach((k, i) => {
        const s = entre((despues - i * 150) / 450), r = s ? 1 + .5 * Math.sin(Math.PI * s) : 0;
        k.t.setAttribute("transform", `translate(${k.x} ${64 + 8 * brinco(despues - 600, 460, 1)}) scale(${s ? r * Math.min(s * 3, 1) : 0})`);
      });
    };
    return { svg, pinta, dura: c.dura, cruzo: cruce, grande };
  };

  // --- InBody: monito de frente. panza y músculo van de 0 a 1; codo y mano son [separación desde el hombro, altura] ---
  const fuerte = (svg, x) => {
    const g = el("g", {}, svg);
    const trazo = () => el("path", { fill: "none", stroke: "var(--ink)", "stroke-linecap": "round", "stroke-linejoin": "round" }, g);
    const piernas = trazo(), brazos = trazo(), biceps = [-1, 1].map(() => el("circle", { fill: "var(--ink)" }, g));
    const torso = el("path", { fill: "var(--ink)" }, g);
    el("circle", { cx: x, cy: 38, r: 15, fill: "var(--ink)" }, g);
    el("path", { d: `M${x - 14} 32Q${x} 23 ${x + 14} 32`, stroke: "var(--accent)", "stroke-width": 5, fill: "none", "stroke-linecap": "round" }, g);
    el("path", { d: `M${x - 6} 39h.1M${x + 6} 39h.1M${x - 6} 44Q${x} 50 ${x + 6} 44`, stroke: "var(--surface)", "stroke-width": 3, fill: "none", "stroke-linecap": "round" }, g);
    const ombligo = el("circle", { cx: x, cy: 93, r: 2, fill: "var(--surface)" }, g);
    return (panza, mus, codo, mano) => {
      const ancho = 14 + 14 * mus, b = 30 * panza, hombro = [ancho - 3, 64];
      const E = [ancho + codo[0], codo[1]], M = [ancho + mano[0], mano[1]], B = mezcla(hombro, E, .55);
      poner(torso, { d: `M${x - ancho} 58Q${x} 51 ${x + ancho} 58Q${x + 8 + b * 1.5} 88 ${x + 11} 107H${x - 11}Q${x - 8 - b * 1.5} 88 ${x - ancho} 58Z` });
      poner(piernas, { d: `M${x - 7} 104L${x - 17} 136M${x + 7} 104L${x + 17} 136`, "stroke-width": 9 + 2 * mus });
      poner(brazos, { d: [-1, 1].map((s) => `M${x + s * hombro[0]} ${hombro[1]}L${x + s * E[0]} ${E[1]}L${x + s * M[0]} ${M[1]}`).join(""), "stroke-width": 6 + 4 * mus });
      biceps.forEach((c, i) => poner(c, { cx: x + (i ? 1 : -1) * B[0], cy: B[1] - 3 * mus, r: 2 + 8.5 * mus }));
      ombligo.setAttribute("opacity", entre((panza - .35) * 3));
    };
  };

  const escenaCuerpo = (grasa, musculo) => {
    const svg = lienzo("0 0 340 150", 138), humo = Array.from({ length: 6 }, () => el("circle", { fill: "var(--muted)", opacity: 0 }, svg));
    const dibuja = fuerte(svg, 170), destello = chispas(svg, 170, 62);
    const pinta = (ms) => {
      const k = suave(tramo(ms, 600, 1400)), flex = suave(tramo(ms, 1900, 450)) * (1 - .3 * Math.max(0, Math.sin(2 * Math.PI * tramo(ms, 2450, 800))));
      dibuja(grasa ? 1 - k : .12, musculo ? .08 + .92 * k : .2, mezcla([8, 85], [20, 66], flex), mezcla([10, 105], [8, 38], flex));
      humo.forEach((c, i) => {
        const v = grasa ? tramo(ms, 650 + i * 170, 700) : 0, s = i % 2 ? 1 : -1;
        poner(c, { cx: 170 + s * (30 + 46 * v), cy: 92 - (i % 3) * 8 - 22 * v, r: 3 + 6 * v, opacity: v > 0 && v < 1 ? .55 * (1 - v) : 0 });
      });
      destello(ms - 2300);
    };
    return { svg, pinta, dura: 3400, cruzo: 1900 };
  };

  const escenaPrime = () => {
    const svg = lienzo("0 -14 340 164", 138), dibuja = fuerte(svg, 170), barra = el("g", {}, svg);
    el("path", { d: "M92 0H248", stroke: "var(--muted)", "stroke-width": 5, "stroke-linecap": "round" }, barra);
    for (const [x, w, h, c] of [[96, 10, 36, "var(--liston)"], [108, 8, 26, "var(--serie-1)"], [224, 8, 26, "var(--serie-1)"], [234, 10, 36, "var(--liston)"]]) {
      el("rect", { x, y: -h / 2, width: w, height: h, rx: 3, fill: c }, barra);
    }
    const fiesta = confeti(svg, 170, 138);
    const estrella = el("path", { d: "M0-22L6.5-7 22-6 10 5 13.500 20 0 12-13.500 20-10 5-22-6-6.500-7Z", fill: "var(--festejo)" }, svg);
    const pinta = (ms) => {
      const sube = suave(tramo(ms, 500, 1100)), tiembla = ms > 1000 && ms < 1900 ? Math.sin(ms / 22) * 2.2 * (1 - sube * .6) : 0;
      const y = 112 - 108 * sube + tiembla;
      dibuja(0, 1, mezcla([14, 90], [18, 40], sube), [8, y]);
      barra.setAttribute("transform", `translate(0 ${y})`);
      const s = tramo(ms, 1800, 600);
      estrella.setAttribute("transform", `translate(293 ${40 - 50 * (1 - s)}) rotate(${360 * s}) scale(${pop(s)})`);
      fiesta(ms - 1700);
    };
    return { svg, pinta, dura: 3800, cruzo: 1600 };
  };

  /** Récord: el cronómetro da tres vueltas mientras baja de antes_s a ahora_s (segundos). */
  const escenaRecord = ({ antes_s: antes, ahora_s: ahora }) => {
    const svg = lienzo("0 0 340 142", 128);
    el("rect", { x: 163, y: 0, width: 14, height: 7, rx: 2, fill: "var(--accent)" }, svg);
    el("circle", { cx: 170, cy: 42, r: 34, fill: "none", stroke: "var(--accent)", "stroke-width": 5 }, svg);
    const punto = el("circle", { r: 4.5, fill: "var(--festejo)" }, svg), hora = texto(svg, "", { x: 170, y: 49, "font-size": 19 });
    const anterior = texto(svg, reloj(antes), { x: 268, y: 48, "font-size": 17, fill: "var(--muted)", "text-decoration": "line-through" });
    const menos = el("g", {}, svg);
    el("rect", { x: -32, y: -15, width: 64, height: 30, rx: 15, fill: "var(--accent)" }, menos);
    texto(menos, T("sitio.celebra.menos", { s: Math.round(antes - ahora) }), { y: 5, "font-size": 14, fill: "var(--on-accent)" });
    const corre = monito(svg), destello = chispas(svg, 288, 104);
    const pinta = (ms) => {
      const t = tramo(ms, 400, 1500), k = suave(t), despues = ms - 1900, y = brinco(despues, 520, 22);
      hora.textContent = reloj(antes - (antes - ahora) * t);
      const a = 6 * Math.PI * k;
      poner(punto, { cx: 170 + 34 * Math.sin(a), cy: 42 - 34 * Math.cos(a) });
      corre(ms < 400 ? "quieto" : t < 1 ? "corre" : y < -1 ? "salto" : "gana", ms / 42, 24 + 264 * k, 128 + y, 1.4);
      anterior.setAttribute("opacity", entre(despues / 300));
      menos.setAttribute("transform", `translate(70 42) scale(${pop(tramo(ms, 2100, 450))})`);
      destello(despues - 80);
    };
    return { svg, pinta, dura: 3000, cruzo: 1900 };
  };

  const escenaCarrera = () => {
    const svg = lienzo("0 0 340 138", 124), corre = monito(svg), medalla = el("g", {}, svg);
    el("path", { d: "M170 75L176 90L182 76", fill: "none", stroke: "var(--liston)", "stroke-width": 4, "stroke-linejoin": "round" }, medalla);
    el("circle", { cx: 176, cy: 96, r: 9, fill: "var(--festejo)" }, medalla);
    el("circle", { cx: 176, cy: 96, r: 4.5, fill: "none", stroke: "var(--surface)", "stroke-width": 1.5 }, medalla);
    const destello = chispas(svg, 176, 66), fiesta = confeti(svg, 170, 124);
    const pinta = (ms) => {
      const t = tramo(ms, 200, 1200), m = tramo(ms, 1500, 800), y = brinco(ms - 2450, 520, 14);
      const cae = 1 - Math.abs(Math.cos(m * Math.PI * 2.5)) * (1 - m);
      corre(ms < 200 ? "quieto" : t < 1 ? "corre" : ms < 2300 ? "quieto" : y < -1 ? "salto" : "gana", ms / 60, -24 + 194 * suave(t), 124 + y, 2.2);
      poner(medalla, { transform: `translate(0 ${-130 * (1 - cae) + y})`, opacity: m ? 1 : 0 });
      destello(ms - 2250);
      fiesta(ms - 2450);
    };
    return { svg, pinta, dura: 4000, cruzo: 2200 };
  };

  const escenaPlan = () => {
    const svg = lienzo("0 0 340 188", 174);
    for (const [x, y, n] of [[68, 142, "2"], [136, 126, "1"], [206, 154, "3"]]) {
      el("rect", { x, y, width: 66, height: 174 - y, rx: 5, fill: n === "1" ? "var(--accent)" : "var(--grid)" }, svg);
    }
    const fiesta = confeti(svg, 170, 174), corre = monito(svg), copa = el("g", {}, svg);
    el("path", { d: "M-14-16H14V-6Q14 6 0 8Q-14 6-14-6Z", fill: "var(--festejo)" }, copa);
    el("path", { d: "M-14-12h-7q0 12 10 12M14-12h7q0 12-10 12M0 8v8M-9 18h18", fill: "none", stroke: "var(--festejo)", "stroke-width": 3.5, "stroke-linecap": "round" }, copa);
    const pinta = (ms) => {
      const t = tramo(ms, 200, 900), j = tramo(ms, 1100, 650), y = brinco(ms - 2600, 500, 12);
      const x = j ? 40 + 130 * j : -24 + 64 * t, suelo = 174 - 48 * j - 55 * Math.sin(Math.PI * j);
      corre(ms < 200 ? "quieto" : t < 1 ? "corre" : j < 1 ? "salto" : y < -1 ? "salto" : "gana", ms / 60, x, (j ? suelo : 174) + y, 2.1);
      copa.setAttribute("transform", `translate(172.5 ${40 + 20 * (1 - tramo(ms, 1850, 600)) + y}) scale(${1.15 * pop(tramo(ms, 1850, 600))})`);
      fiesta(ms - 1900);
    };
    return { svg, pinta, dura: 4200, cruzo: 1900, grande: true };
  };

  /** A thing alone (the same drawing Mi monito shows: `CORREDOR.pieza`) as a `<g>` that can be put anywhere: `ponla(x, y, alto)` centers it at (x, y)
   *  and scales it to `alto` units tall (or wide). A thing without a drawing (a prize) is a gold spark. */
  /** The loose drawing of a thing (a garment) or, for a dance prize, a music note instead of the generic star; "" when there is none. */
  const dibujoDe = (id) => {
    const pieza = typeof CORREDOR !== "undefined" && typeof CORREDOR.pieza === "function" ? CORREDOR.pieza(id) : "";
    if (/^premio_.*_mascota$/.test(String(id))) {   // a pet not chosen yet has no drawing: a neutral paw print, not the star
      const toes = [[-8, -4], [-3, -9], [3, -9], [8, -4]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="2.6"/>`).join("");
      const pad = '<path d="M0-2C5-2 8 3 8 6C8 9-3 9-8 6C-8 3-5-2 0-2Z"/>';
      return `<svg viewBox="-12 -12 24 24" aria-hidden="true"><g fill="var(--viaje-dorado)">${toes}${pad}</g></svg>`;
    }
    if (pieza || !/_baile\d/.test(String(id))) return pieza;
    const nota = "M-3-9L8-12V4A4 3 0 1 1 5 1V-6L-1-5V7A4 3 0 1 1-3 4Z";
    return `<svg viewBox="-12 -12 24 24" aria-hidden="true"><path d="${nota}" fill="var(--viaje-dorado)"/></svg>`;
  };
  const suelta = (svg, id) => {
    const dibujo = dibujoDe(id);
    const m = /viewBox="(-?[\d.]+) (-?[\d.]+) ([\d.]+) ([\d.]+)"/.exec(dibujo || "");
    const g = el("g", {}, svg);
    let cx = 0, cy = 0, lado = 24;
    if (m) {
      const [x, y, w, hh] = m.slice(1).map(Number);
      cx = x + w / 2; cy = y + hh / 2; lado = Math.max(w, hh);
      g.innerHTML = dibujo.slice(dibujo.indexOf(">") + 1, dibujo.lastIndexOf("</svg>"));
    } else el("path", { d: "M0-12Q2-2 12 0Q2 2 0 12Q-2 2-12 0Q-2-2 0-12Z", fill: "var(--viaje-dorado)" }, g);
    const ponla = (x, y, alto, opacity = 1) => poner(g, { opacity, transform: `translate(${x.toFixed(2)} ${y.toFixed(2)}) scale(${(alto / lado).toFixed(4)}) translate(${-cx} ${-cy})` });
    return { g, ponla };
  };

  /** Splits a name into at most 2 lines of at most `max` characters (by words; the second line gets an ellipsis if it still does not fit).
   *  Counts characters because getComputedTextLength is not available for a detached svg. */
  const partir = (nombre, max) => {
    const palabras = String(nombre || "").split(/\s+/).filter(Boolean), lineas = [""];
    for (const p of palabras) {
      const i = lineas.length - 1, junta = lineas[i] ? `${lineas[i]} ${p}` : p;
      if (junta.length <= max || !lineas[i]) lineas[i] = junta;
      else if (i === 0) lineas.push(p);
      else lineas[1] = `${lineas[1]} ${p}`;
    }
    if (lineas[1] && lineas[1].length > max) lineas[1] = `${lineas[1].slice(0, max - 1).trimEnd()}…`;
    return lineas.filter(Boolean);
  };

  /** «¡Ganaste!» en Viajes: las cosas ganadas salen de una en una al centro (nunca dos juntas): aparecen con un resplandor dorado y un brinquito (0.5 s), se quedan
   *  (1.5 s) con su nombre debajo (hasta 2 renglones), y se achican y vuelan a tu monito (1 s, `CORREDOR.figura`, con su foto, reloj y ropa), donde se acomodan
   *  con una chispa. Al final el monito festeja 3 veces (brinco y brazos arriba, con un brillito dorado sobre lo nuevo) y se queda quieto con todo puesto.
   *  `datos`: { nuevas: [ids de cosa], nombres: [texto], viste: [ids], foto, reloj }. Sin CORREDOR (no cargó) salen solo las cosas. Todo depende solo de `ms`. */
  const escenaCosa = (datos = {}) => {
    const svg = lienzo("0 0 340 150", 138), nuevas = datos.nuevas || [], hay = typeof CORREDOR !== "undefined";
    const MX = 285, MY = 136, K = 1.3, destino = [MX, 78];   // where the monito stands and where the things settle on it
    const viste = [...new Set([...(datos.viste || []), ...nuevas])];
    const fig = hay ? CORREDOR.figura(svg, { foto: datos.foto || null, reloj: !!datos.reloj, viste }) : null;
    const piezas = nuevas.map((id) => (fig && fig.g && typeof fig.g.querySelectorAll === "function" ? [...fig.g.querySelectorAll(`[data-pieza="${id}"]`)] : []));
    piezas.flat().forEach((n) => { if (n.style) { n.style.transformBox = "fill-box"; n.style.transformOrigin = "center"; } });
    const vistas = nuevas.slice(0, 3), n = vistas.length, CX = 140, CY = 62;   // the center of the free area (the monito stands on the right)
    const INICIO = 100, APARECE = 350, QUEDA = 900, VUELA = 650, CICLO = APARECE + QUEDA + VUELA, FESTEJOS = 3;
    // One cheer (750 ms): crouch, jump with both arms up, land, a short pause. The three of them are clearly separate.
    const FESTEJO = 750, AGACHA = 120, AIRE = 420, ATERRIZA = 90, ALTO = 26;
    const sale = (i) => INICIO + CICLO * i;   // when thing i appears at the center
    const vuela = (i) => sale(i) + APARECE + QUEDA;   // when thing i starts to fly
    const llega = (i) => vuela(i) + VUELA;
    const ultima = n ? llega(n - 1) : INICIO + 100;
    const fiestaIni = ultima + 150, cruzo = ultima + 100, dura = fiestaIni + FESTEJO * FESTEJOS + 300;
    const brillos = vistas.map(() => el("circle", { r: 34, fill: "var(--viaje-dorado)", opacity: 0 }, svg));
    const cosas = vistas.map((id) => suelta(svg, id));
    const rotulos = vistas.map((_, i) => {
      const lineas = partir((datos.nombres || [])[i], 36), t = texto(svg, "", { x: CX, y: lineas.length > 1 ? 108 : 116, "font-size": 12, opacity: 0 });
      if (lineas.length > 1) lineas.forEach((l, j) => { const r = el("tspan", { x: CX, dy: j ? 13 : 0 }, t); r.textContent = l; });
      else t.textContent = lineas[0] || "";
      return t;
    });
    const destellos = vistas.map(() => chispas(svg, destino[0], destino[1])), brillitos = Array.from({ length: FESTEJOS }, () => chispas(svg, destino[0], destino[1] - 4));
    const fiestas = Array.from({ length: FESTEJOS }, () => confeti(svg, MX, 138));   // one burst per cheer
    const pinta = (ms_) => {
      const ms = Math.min(ms_, dura);   // from `dura` on it is always the same still frame
      const j = Math.floor((ms - fiestaIni) / FESTEJO), enFiesta = ms >= fiestaIni && j < FESTEJOS, m = enFiesta ? (ms - fiestaIni) % FESTEJO : 0;
      const y = enFiesta ? brinco(m - AGACHA, AIRE, ALTO) : 0;
      // squash anchored at the feet: crouch before the jump, spring back on landing
      const agacha = m < AGACHA ? m / AGACHA : m >= AGACHA + AIRE ? 1 - (m - AGACHA - AIRE) / ATERRIZA : 0, kk = K * (1 - .1 * Math.max(Math.min(agacha, 1), 0));
      const arriba = enFiesta && m >= AGACHA && m < AGACHA + AIRE + ATERRIZA;
      if (fig) {
        fig.coloca(MX, MY + y, enFiesta ? kk : K, -1);
        fig.pose(ms < fiestaIni ? "quieto" : enFiesta ? (arriba ? "festeja" : "quieto") : "gana", ms / 90);
      }
      vistas.forEach((_, i) => {
        const aparece = sale(i), k = tramo(ms, aparece, APARECE), v = tramo(ms, vuela(i), VUELA), se = suave(v);
        const pos = mezcla([CX, CY], destino, se), alto = (54 * (1 - se) + 14 * se) * Math.min(pop(k), 1.2), salto = v > 0 ? 0 : brinco(ms - aparece, APARECE, 8);
        const aqui = k > 0 && v < 1;
        poner(brillos[i], { cx: CX, cy: CY + salto, r: (34 * Math.min(pop(k), 1.2) * (1 - v)).toFixed(2), opacity: aqui ? (.42 * (1 - se)).toFixed(3) : 0 });
        cosas[i].ponla(pos[0], pos[1] + salto, Math.max(alto, .01), aqui ? 1 : 0);
        poner(rotulos[i], { opacity: aqui ? (k * (1 - tramo(ms, vuela(i), 200))).toFixed(3) : 0 });
        (piezas[i] || []).forEach((nodo) => {
          const lleg = tramo(ms, llega(i), 420), esc = 1 + .22 * Math.sin(Math.PI * lleg);
          poner(nodo, { opacity: ms >= llega(i) ? 1 : 0, transform: `scale(${esc.toFixed(3)})` });
        });
        destellos[i](ms - llega(i));
      });
      brillitos.forEach((b, i) => b(ms - fiestaIni - FESTEJO * i - AGACHA - 100));
      fiestas.forEach((f, i) => f((ms - fiestaIni - FESTEJO * i - AGACHA) * 2));   // faster than the other scenes so the confetti has settled by `dura`
    };
    return { svg, pinta, dura, cruzo, grande: true, sale: vistas.map((_, i) => sale(i)), llega: vistas.map((_, i) => llega(i)) };   // `sale`: when each thing appears (rows reveal then); `llega`: when it lands on the monito
  };

  const ESCENAS = {
    cosa: escenaCosa,
    sesion: () => escenaCorredor("sesion"), semana: () => escenaCorredor("semana"), plan: escenaPlan, record: escenaRecord, carrera: escenaCarrera,
    grasa: () => escenaCuerpo(true, false), musculo: () => escenaCuerpo(false, true), ambas: () => escenaCuerpo(true, true), prime: escenaPrime,
  };

  /** Dibujo de un logro. tipo: sesion | semana | plan | record | carrera | grasa | musculo | ambas | prime | cosa. `datos` solo lo usan
   *  record ({ antes_s, ahora_s }: segundos) y cosa ({ nuevas, viste, foto, reloj }). Devuelve { svg, dura (ms), cruzo (ms en que se «llega»: sale el título), pinta(ms), grande }. */
  const escena = (tipo, datos = {}) => ESCENAS[tipo](datos);

  /** Tarjeta que se abre arriba con la escena: { titulo, lineas: [texto], filas?: [{ id (cosa), texto, sello?, href?, ver? }] (una fila con el dibujo suelto de la cosa o el sello, y su botón «Ver»), liga?: { texto, href }, escena, onCerrar, onFin } → { nodo, jugar(), abrir() }.
   *  Al crearse está abierta y en su cuadro final (así se repinta sin animar). `abrir()` la despliega (con entrada) y juega una vez, `abrir({ jugar: false })` solo entra; `jugar()` solo
   *  repite la animación. onFin: una vez, al acabar la primera animación. Con «reducir movimiento»: cuadro final, sin ↻, sin transición. */
  const tarjeta = ({ titulo, lineas = [], filas = [], liga, escena: e, onCerrar, onFin } = {}) => {
    const quieto = sinMov();
    // a festejo opening over the open ☰ menu overlapped it: the menu closes first (no focus move: the card is the news)
    if (typeof menuAbierto !== "undefined" && menuAbierto && typeof ponerMenu === "function") ponerMenu(false, false);
    let cuadro = 0, espera = 0, terminada = false, cerrada = false;
    const anuncio = h("p", { class: "sr", role: "status" });
    const masNodo = h("span", { class: "cel-mas" });
    masNodo.hidden = true;
    const t = h("h2", { class: "cel-t" }, titulo);
    const reveladas = [];   // rows and lines that wait for their thing to appear (scenes with `sale`)
    const fila = (x) => {   // `x.sello`: the stamp of an arrival drawn as the passport does (VIAJE); `x.href`/`x.ver`: its «Ver» button
      const ico = h("span", { class: x.sello ? "cel-ico sello" : "cel-ico", "aria-hidden": "true" });
      if (x.sello) { if (typeof VIAJE !== "undefined" && VIAJE.sello) ico.innerHTML = VIAJE.sello(x.sello, VIAJE.giro(x.sello.id)); }
      else ico.innerHTML = dibujoDe(x.id);
      return h("div", { class: "cel-fila" }, ico, h("span", {}, x.texto), x.href ? h("a", { class: "boton texto chico cel-ver", href: x.href }, x.ver) : null);
    };
    const llegan = e.sale && e.sale.length ? e.sale : null;
    const nodosFilas = filas.map(fila), nodosLineas = lineas.map((l) => h("p", {}, l));
    // an arrival's stamp shows at once (it is not a flying thing); each thing's row shows when that thing appears
    let cosaN = 0;
    filas.forEach((x, i) => {
      const cuando = !llegan || x.sello ? 0 : llegan[Math.min(cosaN, llegan.length - 1)];
      if (!x.sello) cosaN += 1;
      reveladas.push([nodosFilas[i], cuando]);
    });
    nodosLineas.forEach((n) => reveladas.push([n, llegan ? llegan[llegan.length - 1] : 0]));
    // several things won at once: one row at a time with «1 de 3» and «Siguiente ›» (the card never grows to hold them all)
    const pagina = h("div", { class: "cel-pagina" });
    if (nodosFilas.length > 1) {
      const cuenta = h("span", { class: "cel-cuenta" });
      const mostrar = (i) => {
        nodosFilas.forEach((n, k) => { n.hidden = k !== i; });
        cuenta.textContent = T("sitio.celebra.n_de", { i: i + 1, n: nodosFilas.length });
        pagina.dataset.actual = String(i);
        const ultima = i === nodosFilas.length - 1;
        sig.textContent = T(ultima ? "sitio.celebra.cerrar" : "sitio.celebra.siguiente");   // the last page closes the card, it never loops
        sig.setAttribute("aria-label", T(ultima ? "sitio.celebra.cerrar" : "sitio.celebra.siguiente_aria"));
        if (ultima) { ultimaVista = true; talvez(); }
      };
      const siguiente = () => {
        const i = Number(pagina.dataset.actual);
        if (i === nodosFilas.length - 1) cerrar(); else mostrar(i + 1);
      };
      const sig = h("button", { type: "button", class: "boton texto chico cel-sig", onclick: siguiente }, T("sitio.celebra.siguiente"));
      sig.setAttribute("aria-label", T("sitio.celebra.siguiente_aria"));
      pagina.append(cuenta, sig);
      mostrar(0);
      reveladas.push([pagina, llegan ? llegan[llegan.length - 1] : 0]);
    }
    const detalle = h("div", { class: "cel-lineas" }, nodosFilas, nodosFilas.length > 1 ? pagina : null, nodosLineas);
    const enlace = liga ? h("a", { class: "boton texto chico cel-liga", href: liga.href }, liga.texto) : null;   // always visible, outside the reveal
    const cuerpo = h("article", { class: `card cel-tarjeta${e.grande ? " grande" : ""}` },
      DS.botonIco("cerrar", T("sitio.celebra.cerrar"), { onclick: () => cerrar() }),
      masNodo, t, h("div", { class: "cel-escena" }, e.svg), detalle, enlace,
      quieto ? null : h("button", { type: "button", class: "boton texto chico cel-otra", "aria-label": T("sitio.celebra.repetir_aria"), onclick: () => jugar() }, `↻ ${T("sitio.celebra.repetir")}`),
      anuncio);
    const nodo = h("div", { class: "cel-hueco" }, h("div", {}, cuerpo));
    /** «2 más»: how many other celebrations wait for the next page load (hidden at 0). */
    const mas = (n) => { masNodo.hidden = !n; masNodo.textContent = n ? T("sitio.celebra.mas", { n }) : ""; };

    const parar = () => { cancelAnimationFrame(cuadro); clearTimeout(espera); };
    /** With `sale` each row shows when its thing appears (it only depends on `ms`); without it the whole detail waits for `cruzo`. */
    const revela = (ms) => reveladas.forEach(([n, cuando]) => (ms >= cuando ? n.classList.remove("falta") : n.classList.add("falta")));
    const final = () => { e.pinta(e.dura + 2000); detalle.classList.remove("falta"); revela(Infinity); };
    const paginada = filas.length > 1;
    let ultimaVista = false, animada = false;
    // a series counts as seen when its animation ended AND its last page was shown (leaving halfway keeps the rest for next time)
    const talvez = () => { if (!terminada && animada && (!paginada || ultimaVista)) { terminada = true; if (onFin) onFin(); } };
    const fin = () => { animada = true; talvez(); };
    const cruzar = () => {
      detalle.classList.remove("falta");
      t.classList.remove("pop");
      void t.offsetHeight;   // reinicia el pop
      t.classList.add("pop");
      anuncio.textContent = titulo;
    };
    const jugar = () => {
      parar();
      if (quieto) return final();
      e.pinta(0);
      if (llegan) revela(0); else detalle.classList.add("falta");
      t.classList.remove("pop");
      let t0 = null, cruzado = false;
      const paso = (ahora) => {
        if (t0 === null) t0 = ahora;
        const ms = Math.max(ahora - t0, 0);
        e.pinta(ms);
        if (llegan) revela(ms);
        if (!cruzado && ms >= e.cruzo) { cruzado = true; cruzar(); }
        if (ms < e.dura) cuadro = requestAnimationFrame(paso);
        else fin();
      };
      cuadro = requestAnimationFrame(paso);
      // a hidden or throttled tab never runs the frames: the card still ends in its final look (lines and distance visible)
      espera = setTimeout(() => { parar(); final(); fin(); }, e.dura + 800);
    };
    /** Unfolds the card with its entry animation (height + fade + slide). `jugar: false` leaves the scene at its final frame (already played today). */
    const abrir = ({ jugar: juega = true } = {}) => {
      parar();
      if (quieto) { final(); nodo.classList.remove("cerrado"); anuncio.textContent = titulo; return juega ? fin() : undefined; }
      if (juega) {
        e.pinta(0);
        if (llegan) revela(0); else detalle.classList.add("falta");
      }
      nodo.classList.add("cerrado");   // cerrada de golpe (sin transición) y a la siguiente se despliega
      nodo.classList.add("instante");
      nodo.classList.add("entra");     // the card starts transparent, raised and slightly small
      void nodo.offsetHeight;
      nodo.classList.remove("instante");
      nodo.classList.remove("cerrado");
      setTimeout(() => nodo.classList.remove("entra"), 30);   // next tick: the transition runs to the final look
      if (juega) espera = setTimeout(jugar, 450);
    };
    function cerrar() {
      if (cerrada) return;
      cerrada = true;
      parar();
      if (onCerrar) onCerrar();
      const ae = typeof document !== "undefined" ? document.activeElement : null;
      if (ae && ae !== document.body && nodo.contains && nodo.contains(ae) && ae.blur) ae.blur();   // the ✕ is about to go away
      if (quieto) { nodo.classList.add("cerrado"); nodo.remove(); return; }
      nodo.classList.add("sale");   // fade + shrink, then fold the height, then drop the node
      setTimeout(() => {
        nodo.classList.add("cerrado");
        setTimeout(() => nodo.remove(), 450);
      }, 250);
    }
    final();
    return { nodo, jugar, abrir, mas, paginada };
  };

  return { escena, tarjeta, reloj };
})();
