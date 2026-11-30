// La tarjeta de Tu viaje en Hoy (objeto `VIAJE_HOY`): el camino en línea con los dibujos de sus ciudades y el corredor (en la de un grupo,
// un pelotón con los colores de cada quien). Con kilómetros nuevos desde lo último visto en este teléfono, corre y festeja (más en la meta),
// solo con la tarjeta a la vista. Python decide estado, lugares, kilómetros y quiénes corren (`ui.viaje`, `ui.viajes_grupo`); aquí solo se
// dibuja. Usa corredor.js y viaje_dibujos.js; se pide solo con viaje en curso.
const VIAJE_HOY = (() => {
  const ALTO = 82, Y = 60, K = 0.7, KD = 0.62, MARGEN = 18;
  // a menos de CHOCA el corredor tapa una ciudad; ORILLA = lo más que se acerca a la salida y a la meta (un pelotón suma su medio ancho de más)
  const CHOCA = 27, ORILLA = 30;
  const ESPERA = 500, CARRERA = 2800, LETRERO = 1400;   // ms: antes de salir, corriendo y lo que se queda «Pasaste…»
  const AVANCE = { dura: 1600, saltos: 3, alto: 7, meta: false };   // el festejo tras avanzar
  const LLEGADA = { dura: 4200, saltos: 6, alto: 14, meta: true };   // el de la meta: más y más alto, con papelitos
  const nodo = (tag, at, padre) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const k in at) n.setAttribute(k, at[k]);
    if (padre) padre.appendChild(n);
    return n;
  };
  const num = (n) => { const r = Math.round(n * 10) / 10; return fmt(r, r % 1 ? 1 : 0); };
  const suave = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const sinMovimiento = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  // lo último visto es de esta tarjeta: el mapa lleva el suyo y no pierde su carrera
  // (el regreso agrega su sentido: no corre «hacia atrás» desde lo visto en la ida)
  // (cada grupo lleva la suya, aparte de la personal)
  const llaveDe = (cuenta, v) => (cuenta === undefined || cuenta === null ? null
    : `viaje-hoy-${cuenta}-${v.grupo_id === undefined ? "" : `g${v.grupo_id}-`}${v.ruta_id}${v.sentido === "regreso" ? "-regreso" : ""}`);
  /** El título mientras se mueve (quieto manda el de la tarjeta). El de un grupo lleva su nombre. */
  const tituloDe = (v, llego) => {
    const regreso = v.sentido === "regreso";
    if (v.corto) return T(llego ? "sitio.viaje.hoy_g_llegaron" : regreso ? "sitio.viaje.hoy_regreso_t" : "sitio.viaje.hoy_gc_t", { ruta: v.ruta });
    if (typeof v.grupo !== "string") return T(llego ? "sitio.viaje.hoy_llego_t" : regreso ? "sitio.viaje.hoy_regreso_t" : "sitio.viaje.hoy_t", { ruta: v.ruta });
    return T(llego ? "sitio.viaje.hoy_g_llego_t" : regreso ? "sitio.viaje.hoy_g_regreso_t" : "sitio.viaje.hoy_g_t", { grupo: v.grupo, ruta: v.ruta });
  };
  const leer = (llave) => {   // número | null (nada guardado o roto) | undefined (el teléfono no deja leer)
    let t;
    try { t = localStorage.getItem(llave); } catch (e) { return undefined; }
    const n = t === null || t === "" ? NaN : Number(t);
    return Number.isFinite(n) ? n : null;
  };
  const guardar = (llave, km) => { try { localStorage.setItem(llave, String(km)); } catch (e) { /* sin almacenamiento: aparece donde va */ } };
  /** Desde dónde corre: lo guardado si va atrás de donde va hoy; si no (nada guardado, roto o por delante), ya está ahí. */
  const desdeDe = (visto, km) => (typeof visto === "number" && visto >= 0 && km - visto >= 0.05 ? visto : km);

  /** El dibujo dentro de la tarjeta. `pinta(k, ms, corre, fiesta, letrero)`: dónde va, qué hace y qué dice. */
  function dibujo(el, v) {
    const caja = el.querySelector(".vr-dib"), titulo = el.querySelector(".vr-t"), falta = el.querySelector(".vr-falta"), kms = el.querySelector(".vr-km");
    const finales = [titulo.textContent, falta.textContent, kms.textContent];   // los de Python, para cuando queda quieto
    let W = 0, svg, hecho, corredor, papeles = null, lugares = [], ultimo = [v.km, 0, false, null, null];
    // en un grupo la lista trae primero a quien mira: se voltea para que vaya al frente (y encima)
    const grupo = v.corredores ? v.corredores.map((c) => ({ foto: c.foto, color: DIBUJOS.col("g" + c.color) })).reverse() : null;
    const extra = grupo ? CORREDOR.caja(grupo.length, 0, K).x1 - CORREDOR.caja(1, 0, K).x1 : 0, orilla = ORILLA + extra, choca = CHOCA + extra;

    function arma() {
      W = caja.clientWidth;
      if (!W) return;   // Hoy escondido: se arma al verse
      caja.replaceChildren();
      papeles = null;
      svg = nodo("svg", { viewBox: `0 0 ${W} ${ALTO}` });
      caja.appendChild(svg);
      const x = (k) => MARGEN + (W - 2 * MARGEN) * (k / v.total);
      // el camino va por debajo de las ciudades, sin cruzarlas: punteado lo que falta, seguido lo recorrido
      const raya = (hasta, color, mas = {}) => nodo("line", { x1: x(0), x2: x(hasta), y1: Y, y2: Y, stroke: color, "stroke-width": 4, "stroke-linecap": "round", ...mas }, svg);
      raya(v.total, "var(--muted)", { "stroke-dasharray": "0.1 8", opacity: 0.7 });
      hecho = raya(0, "var(--accent)");
      lugares = v.lugares.map((s) => {
        const fuera = nodo("g", { transform: `translate(${x(s.km)} ${Y - 7}) scale(${KD})` }, svg), g = nodo("g", { class: "vr-lugar" }, fuera);
        g.innerHTML = DIBUJOS.dib(s.dibujo);
        return { ...s, g, x: x(s.km), texto: null, brinco: false };
      });
      // nombres: primero salida, meta y la que sigue; los demás solo si caben sin encimarse
      const fin = lugares.length - 1, sigue = lugares.findIndex((s) => s.km > v.km), puestos = [];
      new Set([0, fin, sigue < 0 ? fin : sigue, ...lugares.keys()]).forEach((i) => {
        const s = lugares[i];
        const t = nodo("text", { y: ALTO - 3, x: i === 0 ? 0 : i === fin ? W : s.x, "text-anchor": i === 0 ? "start" : i === fin ? "end" : "middle", class: "vr-nom" }, svg);
        t.textContent = s.nombre;
        const w = t.getComputedTextLength(), x0 = i === 0 ? 0 : i === fin ? W - w : s.x - w / 2;
        if (x0 < 0 || x0 + w > W || puestos.some(([a, b]) => x0 < b + 8 && x0 + w > a - 8)) t.remove();
        else { puestos.push([x0, x0 + w]); s.texto = t; }
      });
      corredor = grupo ? CORREDOR.peloton(svg, grupo, 0) : CORREDOR.monito(svg, { foto: v.foto });
      corredor.x = x;
      pinta(...ultimo);
    }

    /** Papelitos que saltan desde el corredor en la meta; `f` = ms desde que llegó. */
    function confeti(x, f) {
      if (!papeles) {
        const colores = ["i3", "i4", "i5", "i7", "rosa"].map(DIBUJOS.col).concat("var(--accent)");
        papeles = nodo("g", {}, svg);
        for (let i = 0; i < 44; i++) nodo("rect", { x: -2.5, y: -1.5, width: 5, height: 3, rx: 0.5, fill: colores[i % colores.length] }, papeles);
      }
      [...papeles.childNodes].forEach((n, i) => {
        const t = (f - (i % 2) * 900) / 1000;   // dos tandas
        const vx = Math.sin(i * 12.9) * 150, vy = -70 - Math.abs(Math.sin(i * 4.7)) * 75, visible = t > 0 && t < 1.8;
        n.setAttribute("opacity", visible ? Math.min(1, (1.8 - t) * 2) : 0);
        if (visible) n.setAttribute("transform", `translate(${x + vx * t * (1 - t * 0.2)} ${Y - 34 + vy * t + 90 * t * t}) rotate(${i * 40 + t * 420})`);
      });
    }

    function pinta(k, ms, corre, fiesta, letrero) {
      ultimo = [k, ms, corre, fiesta, letrero];
      const llego = k >= v.total, quieto = !corre && !fiesta && k === v.km;
      titulo.textContent = quieto ? finales[0] : tituloDe(v, llego);
      const sigue = v.lugares.find((s) => s.km > k);
      falta.textContent = letrero || (quieto ? finales[1] : sigue ? T("sitio.viaje.hoy_falta", { n: num(sigue.km - k), lugar: sigue.nombre }) : "");
      kms.textContent = quieto ? finales[2] : T("sitio.viaje.hoy_km", { km: num(k), total: fmt(v.total, 0) });
      if (!corredor) return;
      hecho.setAttribute("x2", corredor.x(k));
      hecho.setAttribute("visibility", k > 0 ? "visible" : "hidden");
      const donde = Math.min(Math.max(corredor.x(k), MARGEN + orilla), W - MARGEN - orilla);   // en las orillas no tapa salida ni meta
      let salto = corre ? Math.abs(Math.sin(ms / 95)) * 2.5 : 0, lado = 1;
      if (fiesta) {
        const vuelta = (fiesta.f / fiesta.dura) * fiesta.saltos;
        salto = Math.abs(Math.sin(vuelta * Math.PI)) * fiesta.alto;
        if (fiesta.meta && Math.floor(vuelta) % 2) lado = -1;   // en la meta voltea de un lado a otro
      }
      corredor.coloca(donde, Y - 4 - salto, K, lado);
      corredor.pose(corre ? "corre" : fiesta || llego ? "gana" : "quieto", corre ? ms / 95 : fiesta ? fiesta.f / 90 : 0);
      lugares.forEach((s) => {
        const si = k >= s.km, tapado = Math.abs(donde - s.x) < choca;
        s.g.classList.toggle("si", si);
        s.g.classList.toggle("tapado", tapado);
        if (s.texto) s.texto.classList.toggle("si", si);
        if (s.brinco && !tapado) { s.brinco = false; s.g.classList.add("vr-brinca"); }   // brinca cuando el corredor lo deja ver
      });
      if (fiesta && fiesta.meta) confeti(donde, fiesta.f);
      else if (papeles) { papeles.remove(); papeles = null; }
    }

    return {
      arma, pinta,
      ancho: () => W,
      brinca: (km) => { const s = lugares.find((l) => l.km === km); if (s) s.brinco = true; },
      late: () => { const s = lugares[lugares.length - 1]; if (s) s.g.classList.add("vr-late"); },
    };
  }

  /** Pinta la tarjeta `el` (ya en la página) con `v` = `ui.viaje` o una de `ui.viajes_grupo`; `cuenta` = la llave de la cuenta en este teléfono (sin ella, quieto). */
  function pintar(el, v, cuenta) {
    if (!el.isConnected) return;   // Hoy se volvió a pintar mientras llegaba el código: esa tarjeta nueva se pinta aparte
    const d = dibujo(el, v), deGrupo = typeof v.grupo === "string", llave = llaveDe(cuenta, v), visto = llave ? leer(llave) : undefined;
    const miraPantalla = typeof IntersectionObserver !== "undefined";
    const desde = visto === undefined || sinMovimiento() || !miraPantalla ? v.km : desdeDe(visto, v.km);
    const anima = desde < v.km, festejo = v.km >= v.total ? LLEGADA : AVANCE;
    let cuadro = 0, ojo = null, ms = 0, antes = null, paso = -LETRERO, lugar = "", festejando = false;
    const pasados = new Set(v.lugares.filter((s) => s.km <= desde).map((s) => s.km));
    const parar = () => {
      if (cuadro) cancelAnimationFrame(cuadro);
      cuadro = 0;
      if (ojo) ojo.disconnect();
      ojo = null;
    };

    d.pinta(desde, 0, false, null, null);
    d.arma();
    if (typeof ResizeObserver !== "undefined") new ResizeObserver(() => { if (el.querySelector(".vr-dib").clientWidth !== d.ancho()) d.arma(); }).observe(el);
    if (typeof document !== "undefined" && document.fonts) document.fonts.ready.then(d.arma);   // los nombres se miden con la letra puesta
    if (visto === undefined) return;
    if (!miraPantalla) { guardar(llave, v.km); return; }

    function tic(t) {
      cuadro = 0;
      if (!el.isConnected) { parar(); return; }
      ms += antes === null ? 0 : Math.min(t - antes, 64);   // tras una pausa sigue donde iba, sin saltos
      antes = t;
      const u = Math.min(Math.max((ms - ESPERA) / CARRERA, 0), 1), k = u >= 1 ? v.km : desde + (v.km - desde) * suave(u);
      v.lugares.forEach((s) => {
        if (k < s.km || pasados.has(s.km)) return;
        pasados.add(s.km);
        if (s.km < v.total) { paso = ms; lugar = s.nombre; d.brinca(s.km); }
      });
      const f = ms - ESPERA - CARRERA;   // ms festejando
      let fiesta = null, letrero = ms - paso < LETRERO ? T(deGrupo ? "sitio.viaje.hoy_g_paso" : "sitio.viaje.hoy_paso", { lugar }) : null;
      if (f >= 0 && f < festejo.dura) {
        if (!festejando) { festejando = true; guardar(llave, v.km); if (festejo.meta) d.late(); }
        fiesta = { ...festejo, f };
        letrero = festejo.meta ? T(deGrupo ? "sitio.viaje.hoy_g_llegaron" : "sitio.viaje.hoy_llegaste", { ruta: v.ruta })
          : T(deGrupo ? "sitio.viaje.hoy_g_avanzo" : "sitio.viaje.hoy_avanzo", { n: num(v.km - desde) });
      }
      if (f >= festejo.dura) { d.pinta(v.km, 0, false, null, null); parar(); return; }
      d.pinta(k, ms, u > 0 && u < 1, fiesta, letrero);
      cuadro = requestAnimationFrame(tic);
    }

    // «a la vista» = completa y sin quedar bajo las pestañas de abajo; a media pantalla se pausa
    const pestanas = document.querySelector(".tabs");
    const bajo = pestanas && getComputedStyle(pestanas).position === "fixed" ? pestanas.offsetHeight : 0;
    ojo = new IntersectionObserver((vistas) => {
      if (!el.isConnected) { parar(); return; }
      const r = vistas[vistas.length - 1].intersectionRatio;
      if (!anima) { if (r >= 0.95) { guardar(llave, v.km); parar(); } }
      else if (r >= 0.95 && !cuadro) {
        const ya = leer(llave);   // la misma tarjeta sale en Hoy y en «Tus grupos»: si ya corrió en la otra, aquí queda quieta
        if (!festejando && typeof ya === "number" && ya >= v.km) { d.pinta(v.km, 0, false, null, null); parar(); return; }
        antes = null; cuadro = requestAnimationFrame(tic);
      }
      else if (r < 0.5 && cuadro) { cancelAnimationFrame(cuadro); cuadro = 0; }
    }, { rootMargin: `0px 0px -${bajo}px 0px`, threshold: [0, 0.5, 0.95, 1] });
    ojo.observe(el);
  }

  return { pintar };
})();
