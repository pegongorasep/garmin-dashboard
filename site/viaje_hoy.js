// La tarjeta de Tu viaje en Hoy (objeto `VIAJE_HOY`): arriba el corredor (en la de un grupo, un pelotón encimado con los colores de cada
// quien) con un piquito que apunta al km exacto; en medio la línea con un punto por ciudad; abajo los dibujos de las ciudades y sus nombres. Con kilómetros nuevos desde lo último visto en este teléfono, corre y festeja (más en la meta),
// solo con la tarjeta a la vista. Python decide estado, lugares, kilómetros y quiénes corren (`ui.viaje`, `ui.viajes_grupo`); aquí solo se
// dibuja. Usa corredor.js y viaje_dibujos.js; se pide solo con viaje en curso.
const VIAJE_HOY = (() => {
  // Y = la línea; arriba los corredores (escala K, pies PIES sobre la línea, SEP entre ellos), abajo los dibujos (base a BASE, escala KD) y nombres (NOM)
  const ALTO_CON = 118, Y_CON = 62, Y_SIN = 26, K = 0.62, PIES = 13, SEP = 27, SEP_MUCHOS = 21, KD = 0.6, BASE = 38, NOM = 53, MARGEN = 18;
  const ESPERA = 500, CARRERA = 2800, LETRERO = 1400;   // ms: antes de salir, corriendo y lo que se queda «Pasaste…»
  const AVANCE = { dura: 1600, saltos: 3, alto: 7, meta: false };   // el festejo tras avanzar
  const LLEGADA = { dura: 4200, saltos: 6, alto: 14, meta: true };   // el de la meta: más y más alto, con papelitos
  const CRECE = 300, QUEDA = 1500;   // ms: la tarjeta sin monitos crece/encoge, y se quedan tras festejar
  const MAX_CABECITAS = 3;   // en un grupo, a lo más 3 corredores en la tarjeta (los de menor turno)
  /** Cuántas cabecitas salen en la tarjeta: a lo más `MAX_CABECITAS` y a lo más `n` (el ancho ya no cuenta). */
  const caben = (n) => Math.max(1, Math.min(n, MAX_CABECITAS));
  /** Las `cuantos` de menor `turno` (sin `turno`: las primeras de la lista), en el orden de la lista. */
  const elegir = (lista, cuantos) => {
    if (lista.length <= cuantos) return lista.slice();
    const t = (q, i) => (typeof q.turno === "number" ? q.turno : i);
    const dentro = new Set(lista.map((q, i) => [t(q, i), i]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, cuantos).map((x) => x[1]));
    return lista.filter((q, i) => dentro.has(i));
  };
  // ordered trip (B3): the drawings never overlap (each one keeps `ANCHO_DIBUJO` * its scale of room) and only two names are guaranteed
  const ANCHO_DIBUJO = 56, ESPACIO_NOMBRES = 8;
  /** Sorted wanted x of the drawings -> x that keep `minimo` between neighbours inside [izq, der] (as near the wanted ones as possible). */
  function espaciar(xs, minimo, izq, der) {
    if (xs.length < 2) return xs.map((x) => Math.min(Math.max(x, izq), der));
    const paso = Math.min(minimo, (der - izq) / (xs.length - 1));
    const fuera = xs.map((x) => Math.min(Math.max(x, izq), der));
    for (let i = 1; i < fuera.length; i++) fuera[i] = Math.max(fuera[i], fuera[i - 1] + paso);
    fuera[fuera.length - 1] = Math.min(fuera[fuera.length - 1], der);
    for (let i = fuera.length - 2; i >= 0; i--) fuera[i] = Math.min(fuera[i], fuera[i + 1] - paso);
    return fuera;
  }
  const nodo = (tag, at, padre) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const k in at) n.setAttribute(k, at[k]);
    if (padre) padre.appendChild(n);
    return n;
  };
  const num = (n) => {   // the same everywhere: whole km from 10 on, one decimal below
    const r = Math.abs(n) >= 10 ? Math.round(n) : Math.round(n * 10) / 10;
    return fmt(r, r % 1 ? 1 : 0);
  };
  const suave = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const sinMovimiento = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  // lo último visto es de esta tarjeta: el mapa lleva el suyo y no pierde su carrera
  // (el regreso agrega su sentido: no corre «hacia atrás» desde lo visto en la ida)
  // (cada grupo lleva la suya, aparte de la personal)
  // (una llegada nueva — `v.llegada`, por llegada y no por ruta — lleva su id: repetir la ruta vuelve a correr hasta la meta)
  const llegadaDe = (v) => (v.estado === "llego" && v.llegada && v.llegada.ruta_id === v.ruta_id && v.llegada.sentido === v.sentido ? String(v.llegada.id) : null);
  const llaveDe = (cuenta, v) => (cuenta === undefined || cuenta === null ? null
    : `viaje-hoy-${cuenta}-${v.grupo_id === undefined ? "" : `g${v.grupo_id}-`}${v.ruta_id}${v.sentido === "regreso" ? "-regreso" : ""}${llegadaDe(v) ? `-${llegadaDe(v)}` : ""}`);
  /** El título mientras se mueve (quieto manda el de la tarjeta). El de un grupo lleva su nombre. */
  const nombreDe = (v) => v.version || v.ruta;   // walking: «<ruta> · versión caminata»
  const tituloDe = (v, llego) => {
    const regreso = v.sentido === "regreso";
    if (v.corto) return T(llego ? "sitio.viaje.hoy_g_llegaron" : regreso ? "sitio.viaje.hoy_regreso_t" : "sitio.viaje.hoy_gc_t", { ruta: nombreDe(v) });
    if (typeof v.grupo !== "string") return T(llego ? "sitio.viaje.hoy_llego_t" : regreso ? "sitio.viaje.hoy_regreso_t" : "sitio.viaje.hoy_t", { ruta: nombreDe(v) });
    return T(llego ? "sitio.viaje.hoy_g_llego_t" : regreso ? "sitio.viaje.hoy_g_regreso_t" : "sitio.viaje.hoy_g_t", { grupo: v.grupo, ruta: nombreDe(v) });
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
  function dibujo(el, v, cajaDada) {
    const caja = cajaDada || el.querySelector(".vr-dib"), titulo = el.querySelector(".vr-t"), falta = el.querySelector(".vr-falta"), kms = el.querySelector(".vr-km");
    const sin = v.monitos === false, Y = sin ? Y_SIN : Y_CON, ALTO = ALTO_CON - (Y_CON - Y);   // sin monitos (tarjeta de un grupo en Viajes) la línea sube y la tarjeta mide menos (.vr-sin)
    const finales = [titulo.textContent, falta.textContent, kms.textContent];   // los de Python, para cuando queda quieto
    let W = 0, svg, hecho, corredor, piquito, marca, papeles = null, lugares = [], ultimo = [v.km, 0, false, null, null];
    let nombresDe = null;   // ordered trip: the next place's name and the goal's name
    let grupo = null, medio = 22 * K;   // quienes corren (en un grupo) y su medio ancho: se calculan en arma(), según el ancho

    function arma() {
      W = caja.clientWidth;
      if (!W) return;   // Hoy escondido: se arma al verse
      // en un grupo salen a lo más 3 (las de menor turno); la lista trae primero a quien mira: se voltea para que vaya al frente (y encima)
      grupo = v.corredores && !sin ? elegir(v.corredores, caben(v.corredores.length)).map((c) => ({ foto: c.foto, reloj: c.reloj, viste: c.viste, mascota: c.mascota, yo: c.yo, color: DIBUJOS.col("g" + c.color) })).reverse() : null;
      medio = CORREDOR.caja ? CORREDOR.caja(grupo ? grupo.length : 1, 0, K, grupo && grupo.length > 3 ? SEP_MUCHOS : SEP).x1 : 22 * K;
      caja.replaceChildren(...[...(caja.children || [])].filter((n) => n.classList.contains("vr-con")));   // la carrera de monitos se queda
      if ((grupo ? grupo.some((c) => c.mascota) : v.mascota) && !sin) medio += 20 * K;   // la mascota va detrás: que no se salga de la tarjeta
      papeles = null;
      svg = nodo("svg", { viewBox: `0 0 ${W} ${ALTO}` });
      caja.appendChild(svg);
      const x = (k) => MARGEN + (W - 2 * MARGEN) * (k / v.total);
      // la línea: punteado lo que falta, seguido lo recorrido
      const raya = (hasta, color, mas = {}) => nodo("line", { x1: x(0), x2: x(hasta), y1: Y, y2: Y, stroke: color, "stroke-width": 4, "stroke-linecap": "round", ...mas }, svg);
      raya(v.total, "var(--muted)", { "stroke-dasharray": "0.1 8", opacity: 0.7 });
      hecho = raya(0, "var(--accent)");
      // cada ciudad: su punto en la línea y su dibujo debajo
      const tamano = v.orden ? Math.min(KD, ((W - 2 * MARGEN) / Math.max(v.lugares.length - 1, 1)) / ANCHO_DIBUJO) : KD;
      const sitios = v.orden ? espaciar(v.lugares.map((s) => x(s.km)), ANCHO_DIBUJO * tamano, MARGEN, W - MARGEN) : null;
      lugares = v.lugares.map((s, i) => {
        const xd = sitios ? sitios[i] : x(s.km);
        const p = nodo("circle", { cx: x(s.km), cy: Y, r: v.orden && s.tipo === "fin" ? 6 : 4, class: "vr-punto" }, svg);
        if (sitios && Math.abs(xd - x(s.km)) > 4) {   // the drawing is not under its point: a thin thread says which is whose
          const hilo = { x1: x(s.km), y1: Y + 5, x2: xd, y2: Y + BASE - 44 * tamano, stroke: "var(--muted)", "stroke-width": 1, opacity: 0.6 };
          nodo("line", hilo, svg);
        }
        const fuera = nodo("g", { transform: `translate(${xd} ${Y + BASE}) scale(${tamano})` }, svg);
        const g = nodo("g", { class: "vr-lugar" }, fuera);
        g.innerHTML = DIBUJOS.dib(s.dibujo);
        if ((s.dato || s.nota) && typeof DS !== "undefined" && DS.globoLugar) {   // tocar la ciudad: su dato (Python lo trae escrito)
          const abre = (e) => { e.stopPropagation(); DS.globoLugar(caja, p, s); };
          const tecla = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); abre(e); } };
          [p, fuera].forEach((n, i) => {
            n.classList.add("vr-tocable");
            n.addEventListener("click", abre);
            if (i === 0) { n.setAttribute("tabindex", "0"); n.setAttribute("role", "button"); n.setAttribute("aria-label", T("sitio.viaje.lugar_ver", { lugar: s.nombre })); n.addEventListener("keydown", tecla); }
          });
        }
        return { ...s, p, g, x: x(s.km), xd, texto: null };
      });
      // nombres: primero salida, meta y la que sigue; los demás solo si caben sin encimarse
      // (ordered trip: only the next place, always, and the goal when it fits beside it; `nombresOrden` places them)
      const fin = lugares.length - 1, sigue = lugares.findIndex((s) => s.km > v.km), puestos = [];
      if (v.orden) {
        nombresDe = ["vr-nom", "vr-nom"].map(() => nodo("text", { y: Y + NOM, class: "vr-nom" }, svg));
        nombresOrden(v.km);
      }
      new Set(v.orden ? [] : [0, fin, sigue < 0 ? fin : sigue, ...lugares.keys()]).forEach((i) => {
        const s = lugares[i];
        const t = nodo("text", { y: Y + NOM, x: i === 0 ? 0 : i === fin ? W : s.x, "text-anchor": i === 0 ? "start" : i === fin ? "end" : "middle", class: "vr-nom" }, svg);
        t.textContent = s.nombre;
        const w = t.getComputedTextLength(), x0 = i === 0 ? 0 : i === fin ? W - w : s.x - w / 2;
        if (x0 < 0 || x0 + w > W || puestos.some(([a, b]) => x0 < b + 8 && x0 + w > a - 8)) t.remove();
        else { puestos.push([x0, x0 + w]); s.texto = t; }
      });
      // el piquito y el punto del km exacto; luego quienes corren (encima)
      piquito = sin ? null : nodo("path", { fill: "var(--ink)", opacity: 0.85 }, svg);
      marca = nodo("circle", { r: 6, fill: "var(--accent)", stroke: "var(--surface)", "stroke-width": 2.5 }, svg);
      if (sin) corredor = { x, coloca() {}, pose() {} };   // nadie corre: solo el punto del km
      else corredor = grupo ? CORREDOR.peloton(svg, grupo, 0, grupo.length > 3 ? SEP_MUCHOS : SEP) : v.mascota ? CORREDOR.peloton(svg, [{ foto: v.foto, reloj: v.reloj, viste: v.viste, mascota: v.mascota }], 0) : CORREDOR.monito(svg, { foto: v.foto, reloj: v.reloj, viste: v.viste });
      corredor.x = x;
      pinta(...ultimo);
    }

    /** Ordered trip: the name of the next place (centered under its drawing) and the goal's (at the right end) when it fits beside it. */
    function nombresOrden(k) {
      if (!nombresDe || !lugares.length) return;
      const [sigueT, metaT] = nombresDe, meta = lugares[lugares.length - 1], sigue = lugares.find((s) => s.km > k + 0.001);
      metaT.textContent = meta.nombre;
      metaT.setAttribute("x", W);
      metaT.setAttribute("text-anchor", "end");
      sigueT.textContent = sigue && sigue !== meta ? sigue.nombre : "";
      const medioS = sigueT.textContent ? sigueT.getComputedTextLength() / 2 : 0;
      const centro = Math.max(medioS, Math.min(W - medioS, sigue ? sigue.xd : 0));
      sigueT.setAttribute("x", centro);
      sigueT.setAttribute("text-anchor", "middle");
      const cabe = !medioS || centro + medioS + ESPACIO_NOMBRES < W - metaT.getComputedTextLength();
      metaT.setAttribute("visibility", cabe ? "visible" : "hidden");
      sigueT.setAttribute("visibility", sigue && sigue !== meta ? "visible" : "hidden");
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
        if (visible) n.setAttribute("transform", `translate(${x + vx * t * (1 - t * 0.2)} ${Y - PIES - 26 + vy * t + 90 * t * t}) rotate(${i * 40 + t * 420})`);
      });
    }

    function pinta(k, ms, corre, fiesta, letrero) {
      ultimo = [k, ms, corre, fiesta, letrero];
      const llego = k >= v.total, quieto = !corre && !fiesta && k === v.km;
      // with Python's headline («te faltan 2.5 km») on the card the texts stay as Python wrote them: the motion lives in the monito and the line,
      // never in a counting «faltan» or «x de y km» that would contradict the headline
      const estatico = !!v.titular;
      const orden = v.orden ? textosOrdenHoy(v, k) : null;   // ordered trip: «{next}: faltan N km» and «Tu meta: {goal}, faltan N km»
      titulo.textContent = quieto || estatico ? finales[0] : orden ? orden.titulo : tituloDe(v, llego);
      const arrived = llego || v.estado === "llego";
      const sigue = arrived ? null : v.lugares.find((s) => s.km > k);   // once arrived there is no «faltan» of any place
      const seguirTexto = sigue ? T("sitio.viaje.hoy_falta", { n: num(U.dist(sigue.km - k, 1)), lugar: sigue.nombre }) : "";
      const faltaTexto = orden ? orden.falta : seguirTexto;
      falta.textContent = estatico ? finales[1] : letrero || (quieto ? finales[1] : faltaTexto);
      const hastaAqui = { km: num(U.dist(k, 1)), total: U.total(v.total) };
      const kmTexto = orden && orden.espera ? "" : T("sitio.viaje.hoy_km", hastaAqui);   // a repeat says it above
      kms.textContent = quieto || estatico ? finales[2] : kmTexto;
      if (orden) nombresOrden(k);
      if (!corredor) return;
      const xk = corredor.x(k);
      hecho.setAttribute("x2", xk);
      hecho.setAttribute("visibility", k > 0 ? "visible" : "hidden");
      marca.setAttribute("cx", xk);
      marca.setAttribute("cy", Y);
      const donde = Math.min(Math.max(xk, medio + 2), W - medio - 2);   // quienes corren no se salen de la tarjeta; el piquito sí apunta al km exacto
      const pb = Math.min(Math.max(xk, donde - medio + 5), donde + medio - 5);
      if (piquito) piquito.setAttribute("d", `M${pb - 5} ${Y - PIES + 2}L${pb + 5} ${Y - PIES + 2}L${xk} ${Y - 7}Z`);
      let salto = corre ? Math.abs(Math.sin(ms / 95)) * 2 : 0, lado = 1;
      if (fiesta) {
        const vuelta = (fiesta.f / fiesta.dura) * fiesta.saltos;
        salto = Math.abs(Math.sin(vuelta * Math.PI)) * fiesta.alto;
        if (fiesta.meta && Math.floor(vuelta) % 2) lado = -1;   // en la meta voltea de un lado a otro
      }
      corredor.coloca(donde, Y - PIES - salto, K, lado);
      corredor.pose(corre ? "corre" : fiesta || llego ? "gana" : "quieto", corre ? ms / 95 : fiesta ? fiesta.f / 90 : 0);
      lugares.forEach((s) => {
        const si = k >= s.km;
        s.p.classList.toggle("si", si);
        s.g.classList.toggle("si", si);
        if (s.texto) s.texto.classList.toggle("si", si);
      });
      if (fiesta && fiesta.meta) confeti(donde, fiesta.f);
      else if (papeles) { papeles.remove(); papeles = null; }
    }

    return {
      arma, pinta,
      ancho: () => W,
      x: (k) => (corredor && corredor.x ? corredor.x(k) : null),
      medio: () => medio,
      brinca: (km) => { const s = lugares.find((l) => l.km === km); if (s) s.g.classList.add("vr-brinca"); },
      late: () => { const s = lugares[lugares.length - 1]; if (s) s.g.classList.add("vr-late"); },
    };
  }

  /** ¿Cae la cosa de `paso` ({cosa, dato, lugar?}) tras correr de `desde` a `km`? La primera vez (`nueva`) siempre; al repetir, si su lugar quedó en (desde, km]
   (un premio sin `lugar`, como los de los bailes, siempre). */
  function aplicaCosa(paso, lugares, desde, km, nueva, repetir) {
    if (!paso || !paso.cosa || !paso.dato) return false;
    if (!repetir) return !!nueva;
    if (!paso.lugar) return true;
    const s = (lugares || []).find((l) => l.nombre === paso.lugar);
    return !!s && s.km > desde && s.km <= km;
  }

  /** Pinta la tarjeta `el` (ya en la página) con `v` = `ui.viaje` o una de `ui.viajes_grupo`; `cuenta` = la llave de la cuenta en este teléfono (sin ella, quieto).
   `opciones.globo` (solo /diseno): el globito de `v.paso` siempre a la vista, sin guardar nada ni irse solo. */
  function pintar(el, v, cuenta, opciones = {}) {
    if (!el.isConnected) return;   // Hoy se volvió a pintar mientras llegaba el código: esa tarjeta nueva se pinta aparte
    const d = dibujo(el, v), deGrupo = typeof v.grupo === "string", llave = llaveDe(cuenta, v), visto = llave ? leer(llave) : undefined;
    const miraPantalla = typeof IntersectionObserver !== "undefined";
    // an arrival this phone has not run yet (nothing saved under its own key) starts from the beginning of the route
    // ordered trip: the phone remembers where it saw the person in the WHOLE trip (`v.base` = km of the earlier pieces), so a run
    // that crossed a goal or changed stage since still plays, from the start of this piece when it began in an earlier one
    const base = v.orden ? v.base || 0 : 0;
    const vistoAqui = typeof visto === "number" ? visto - base : visto;
    const empiezaAntes = v.orden && typeof vistoAqui === "number" && vistoAqui < 0 && v.km >= 0.05;
    let desde = visto === undefined || sinMovimiento() || !miraPantalla ? v.km
      : empiezaAntes ? 0 : (visto === null && llegadaDe(v) ? 0 : desdeDe(vistoAqui, v.km));
    const anima = desde < v.km, festejo = v.km >= v.total ? LLEGADA : AVANCE;
    let repiteCosa = false, cuadro = 0, ojo = null, ms = 0, antes = null, paso = -LETRERO, lugar = "", festejando = false;
    let pasados = new Set(v.lugares.filter((s) => s.km <= desde).map((s) => s.km));
    const parar = () => {
      if (cuadro) cancelAnimationFrame(cuadro);
      cuadro = 0;
      if (ojo) ojo.disconnect();
      ojo = null;
    };

    // «¡Nuevo: <cosa>!» con su frase (`v.paso` = {cosa, nombre, dato}, la cosa del último lugar cruzado; en un grupo, la de quien mira): un globito junto al
    // monito, una sola vez por teléfono y cuenta y cosa, cuando la tarjeta
    // está a la vista y ya terminó de correr. No cambia la altura de la tarjeta (va encima del dibujo) y se queda hasta tocarlo o tocar fuera.
    const hayPaso = !!v.paso && !!v.paso.cosa && !!v.paso.dato;
    const llavePaso = cuenta === undefined || cuenta === null || !hayPaso ? null : `viaje-cosa-${cuenta}-${v.paso.cosa}`;   // la llave vieja (`viaje-paso-…`, por objeto) ya no cuenta
    const fija = !!opciones.globo, sin = v.monitos === false;
    let dg = d;   // el dibujo donde sale el globito: el de la tarjeta, o el de la carrera mientras el mapa chico de un grupo está crecido
    /** `repetir`: tocó al monito, sale otra vez aunque ya lo haya visto. `alCerrar`: se llama al cerrarse. Devuelve si salió. */
    function globito(repetir, alCerrar) {
      if (!hayPaso || !el.isConnected) return false;
      if (!repetir && !fija && (!llavePaso || leer(llavePaso) !== null)) return false;   // visto (o el teléfono no deja recordarlo)
      const tarjetaArriba = typeof CELEBRA_HOY !== "undefined" && CELEBRA_HOY.hayTarjeta();
      if (!repetir && !fija && tarjetaArriba) {   // the celebration card says the same: no second notice
        guardar(llavePaso, 1);
        return false;
      }
      const caja = el.querySelector(".vr-dib"), xk = dg.x(v.km), W = dg.ancho();
      if (!caja || xk === null || !W) return false;
      caja.querySelectorAll(".vr-globo").forEach((x) => x.remove());
      if (llavePaso && !fija) guardar(llavePaso, 1);
      const med = dg.medio(), donde = Math.min(Math.max(xk, med + 2), W - med - 2), izq = donde - med - 8, der = W - donde - med - 8;
      const aDer = der >= izq, ancho = Math.min(190, Math.max(aDer ? der : izq, 110));
      const g = document.createElement("div");
      g.className = "vr-globo " + (aDer ? "vr-globo-der" : "vr-globo-izq");
      g.style.width = ancho + "px";
      g.style.left = Math.max(2, aDer ? donde + med + 4 : donde - med - 4 - ancho) + "px";
      g.setAttribute("role", "status");
      const nuevo = document.createElement("b");
      nuevo.textContent = v.paso.titulo || T("sitio.viaje.cosa_ganaste", { nombre: v.paso.nombre || "" });   // a new prize brings its own title (dances B7)
      const ver = document.createElement("a");   // «Verla en grande ›»: Mi monito, en la zona de este viaje
      ver.className = "vr-globo-ver";
      ver.href = v.paso.zona ? `#monito/${v.paso.zona}` : v.zona ? `#monito/${v.zona}` : "#monito";   // a prize can be from another zone than the viaje
      ver.textContent = T("sitio.monito.ver_grande");
      ver.addEventListener("click", (e) => e.stopPropagation());
      g.append(nuevo, document.createElement("br"));
      if (v.paso.lugar) g.append(T("sitio.viaje.cosa_en", { lugar: v.paso.lugar }), document.createElement("br"));
      g.append(v.paso.dato, ver);
      caja.appendChild(g);
      if (dg !== d && caja.style.overflow === "hidden") {   // grown group map: grow it to fit the globito so its link is not cut off
        const fin = g.offsetTop + g.offsetHeight + 6;
        if (Number.isFinite(fin) && fin > ALTO_CON) caja.style.height = fin + "px";
      }
      // sin temporizador: se queda hasta tocarlo, tocar fuera o Escape (en /diseno, siempre a la vista)
      if (!fija && typeof DS !== "undefined" && DS.globoUno) DS.globoUno(g, alCerrar);
      else g.addEventListener("click", () => { g.classList.add("vr-globo-fuera"); setTimeout(() => g.remove(), 400); if (alCerrar) alCerrar(); });
      return true;
    }

    // «Se la pone» (PLAN_VESTUARIO 6d): con una cosa nueva, el monito se detiene, la cosa cae y se le acomoda con un destello, y luego sale el globito (la misma
    // condición y la misma vez por teléfono que él). Solo `transform` y `opacity`; con «reducir movimiento» no hay nada de esto (la cosa ya puesta y el globito).
    // La cosa se esconde al empezar a correr (`escondida`) y siempre se muestra al terminar: así nunca queda sin ponerse.
    let escondida = false, poniendo = false;
    const nueva = () => hayPaso && !fija && !!llavePaso && leer(llavePaso) === null;
    const cosaNodos = () => {   // la cosa nueva en el monito de quien mira (en un grupo, el marcado `data-yo` por el pelotón; si no, el último pintado: el que va al frente)
      const monos = el.querySelectorAll(".vr-dib .v-corredor"), uno = el.querySelector(".vr-dib .v-corredor[data-yo]") || monos[monos.length - 1];
      return uno ? [...uno.querySelectorAll(`[data-pieza="${v.paso.cosa}"]`)] : [];
    };
    const esconder = () => { if (escondida) cosaNodos().forEach((n) => { n.style.opacity = "0"; }); };
    function sePone(luego) {
      const nodos = cosaNodos(), svg = (nodos[0] && nodos[0].ownerSVGElement) || el.querySelector(".vr-dib svg");   // el svg de ese monito (en un grupo crecido no es el primero)
      escondida = false;
      nodos.forEach((n) => { n.style.opacity = ""; });
      if (!nodos.length || !nodos[0].animate || !svg) { luego(); return; }
      const cae = [{ transform: "translateY(-60px)", opacity: 0 }, { transform: "translateY(0)", opacity: 1, offset: 0.62 }, { transform: "translateY(-3px)", offset: 0.8 }, { transform: "translateY(0)" }];
      nodos.forEach((n) => { n.style.transformBox = "fill-box"; n.style.transformOrigin = "center"; n.animate(cae, { duration: 720, easing: "cubic-bezier(.5,0,.8,.6)" }); });
      setTimeout(() => {   // al acomodarse: un resalte y la chispa
        if (!el.isConnected) { luego(); return; }
        nodos.forEach((n) => n.animate([{ transform: "scale(1)" }, { transform: "scale(1.22)", offset: 0.4 }, { transform: "scale(1)" }], { duration: 420, easing: "ease-out" }));
        const r = nodos[0].getBoundingClientRect(), b = svg.getBoundingClientRect(), x = r.left - b.left + r.width / 2, y = r.top - b.top + r.height / 2;
        const chispa = nodo("path", { d: "M0-9Q1-1 9 0Q1 1 0 9Q-1 1-9 0Q-1-1 0-9Z", fill: "var(--viaje-dorado)", transform: `translate(${x} ${y})`, opacity: 0 }, svg);
        const a = chispa.animate([{ transform: `translate(${x}px, ${y}px) scale(.3)`, opacity: 0 }, { transform: `translate(${x}px, ${y}px) scale(1.3)`, opacity: 1, offset: 0.4 }, { transform: `translate(${x}px, ${y}px) scale(.6)`, opacity: 0 }], { duration: 600, easing: "ease-out" });
        a.onfinish = () => chispa.remove();
        setTimeout(luego, 560);
      }, 740);
    }
    /** La cosa nueva: se la pone y luego el globito (o solo el globito, sin movimiento). Una sola vez a la vez. */
    function anunciar(repetir = false) {   // `repetir`: el ↻ pasó por el lugar de la cosa, cae y sale otra vez aunque ya la haya visto
      // group card in Viajes (no monitos): the fall happens in the grown map. With an unseen thing but no new km (the run already played on this
      // phone, e.g. before the thing existed), it still grows and runs the last stretch from `km_antes` so the thing falls once.
      if (sin) { if (!poniendo && nueva()) carreraMonitos(typeof v.km_antes === "number" ? v.km_antes : v.km, true); return; }
      if (poniendo || !(repetir || nueva())) return;
      poniendo = true;
      sePone(() => { poniendo = false; globito(repetir); });
    }

    // Tarjeta sin monitos (de un grupo en Viajes): con km nuevos, crece a la altura con monitos, ellos corren sobre el mismo camino y vuelve a su altura.
    // «Repetir» (↻, ranura fija en la esquina) la corre otra vez desde `v.km_antes` (los km antes de lo último que se sumó; Python lo trae).
    let activa = false, cuadroM = 0;
    function carreraMonitos(desdeM, guardaVisto) {
      const caja = el.querySelector(".vr-dib");
      if (activa || !el.isConnected || !caja || sinMovimiento()) return;
      const con = document.createElement("div");
      con.className = "vr-con";
      caja.appendChild(con);
      const dc = dibujo(el, { ...v, monitos: true }, con);
      dc.arma();
      if (!dc.ancho()) { con.remove(); return; }
      activa = true;
      const repite = !guardaVisto, aplica = aplicaCosa(v.paso, v.lugares, desdeM, v.km, nueva(), repite);   // la cosa cae al terminar de correr
      if (aplica) { escondida = true; esconder(); dg = dc; }
      const pasadosM = new Set(v.lugares.filter((s) => s.km <= desdeM).map((s) => s.km));
      const inicio = CRECE + 300, fin = inicio + CARRERA + festejo.dura + QUEDA, svgs = () => [...caja.children].filter((n) => n.tagName === "svg");
      let t0 = null, pasoM = -LETRERO, lugarM = "", guardado = !guardaVisto, cierra = false;
      dc.pinta(desdeM, 0, false, null, null);
      caja.style.overflow = "hidden";   // mientras crece, lo que aún no cabe no se ve
      caja.style.height = ALTO_CON + "px";
      con.style.opacity = "1";
      svgs().forEach((n) => { n.style.opacity = "0"; });
      const acaba = () => {
        con.remove();
        caja.style.height = "";
        caja.style.overflow = "";
        svgs().forEach((n) => { n.style.opacity = ""; });
        activa = false;
        cuadroM = 0;
        dg = d;
      };
      const colapsa = () => {   // vuelve a su altura: sin monitos, el punto ya en su km
        if (!el.isConnected) { acaba(); return; }
        d.pinta(v.km, 0, false, null, null);
        con.style.opacity = "0";
        svgs().forEach((n) => { n.style.opacity = ""; });
        caja.style.height = "";
        setTimeout(acaba, CRECE + 40);
      };
      const tm = (t) => {
        cuadroM = 0;
        if (!el.isConnected) { acaba(); return; }
        if (t0 === null) t0 = t;
        const ms = t - t0, m = ms - inicio, u = Math.min(Math.max(m / CARRERA, 0), 1), k = u >= 1 ? v.km : desdeM + (v.km - desdeM) * suave(u), f = m - CARRERA;
        v.lugares.forEach((s) => {
          if (k < s.km || pasadosM.has(s.km)) return;
          pasadosM.add(s.km);
          if (s.km < v.total) { pasoM = ms; lugarM = s.nombre; dc.brinca(s.km); }
        });
        if (ms >= fin) {
          if (!cierra) {
            cierra = true;
            if (!aplica || !el.isConnected) colapsa();
            else sePone(() => { if (!globito(repite, colapsa)) colapsa(); });   // se queda crecida con el globito abierto: se encoge al cerrarlo
          }
          return;
        }
        let fiesta = null, letrero = ms - pasoM < LETRERO ? T("sitio.viaje.hoy_g_paso", { lugar: lugarM }) : null;
        if (f >= 0 && f < festejo.dura) {
          if (!guardado) { guardado = true; guardar(llave, v.km + base); }
          if (f < 40 && festejo.meta) dc.late();
          fiesta = { ...festejo, f };
          const avanzo = T("sitio.viaje.hoy_g_avanzo", { n: num(U.dist(v.km - desdeM, 1)) });
          letrero = festejo.meta ? T("sitio.viaje.hoy_g_llegaron", { ruta: nombreDe(v) }) : avanzo;
        }
        if (f >= festejo.dura) dc.pinta(v.km, 0, false, null, null);
        else dc.pinta(k, ms, m > 0 && u < 1, fiesta, letrero);
        cuadroM = requestAnimationFrame(tm);
      };
      cuadroM = requestAnimationFrame(tm);
    }
    // El ↻ en el renglón del título (ranura fija a la derecha: el título se corta antes de llegar). Sin monitos corre la carrera sobre el mapa que crece;
    // con ellos, la de siempre otra vez desde `v.km_antes`.
    const cab = el.querySelector(".vr-cab"), rep = cab && typeof DS !== "undefined" && DS.repetirViaje ? DS.repetirViaje(v.km_antes, v.km, (k) => { if (sin) carreraMonitos(k, false); else reinicia(k); }) : null;
    if (rep) cab.appendChild(rep);

    if (hayPaso) el.querySelector(".vr-dib").addEventListener("click", (e) => { if (e.target.closest && e.target.closest(".v-corredor")) globito(true); });
    d.pinta(desde, 0, false, null, null);
    const arma = () => { d.arma(); esconder(); if (fija) globito(true); };   // armar borra el dibujo (y el globito): en /diseno vuelve a salir
    arma();
    if (typeof ResizeObserver !== "undefined") new ResizeObserver(() => { if (el.querySelector(".vr-dib").clientWidth !== d.ancho()) arma(); }).observe(el);
    if (typeof document !== "undefined" && document.fonts) document.fonts.ready.then(arma);   // los nombres se miden con la letra puesta
    if (visto === undefined) return;
    if (!miraPantalla) { guardar(llave, v.km + base); return; }

    /** «Repetir»: el monito corre otra vez desde `k` (los km de antes de lo último) con el mismo festejo; solo si no va corriendo ya. */
    function reinicia(k) {
      if (cuadro || !el.isConnected) return;
      parar();
      desde = k;
      ms = 0;
      antes = null;
      paso = -LETRERO;
      festejando = false;
      pasados = new Set(v.lugares.filter((s) => s.km <= desde).map((s) => s.km));
      d.pinta(desde, 0, false, null, null);
      repiteCosa = aplicaCosa(v.paso, v.lugares, k, v.km, false, true);
      if (repiteCosa) { escondida = true; esconder(); }
      cuadro = requestAnimationFrame(tic);
    }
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
        if (!festejando) { festejando = true; guardar(llave, v.km + base); if (festejo.meta) d.late(); }
        fiesta = { ...festejo, f };
        letrero = festejo.meta ? T(deGrupo ? "sitio.viaje.hoy_g_llegaron" : "sitio.viaje.hoy_llegaste", { ruta: nombreDe(v) })
          : T(deGrupo ? "sitio.viaje.hoy_g_avanzo" : "sitio.viaje.hoy_avanzo", { n: num(U.dist(v.km - desde, 1)) });
      }
      if (f >= festejo.dura) { d.pinta(v.km, 0, false, null, null); parar(); anunciar(repiteCosa); repiteCosa = false; return; }
      d.pinta(k, ms, u > 0 && u < 1, fiesta, letrero);
      cuadro = requestAnimationFrame(tic);
    }

    // «a la vista» = completa y sin quedar bajo las pestañas de abajo; a media pantalla se pausa
    const pestanas = document.querySelector(".tabs");
    const bajo = pestanas && getComputedStyle(pestanas).position === "fixed" ? pestanas.offsetHeight : 0;
    ojo = new IntersectionObserver((vistas) => {
      if (!el.isConnected) { parar(); return; }
      const r = vistas[vistas.length - 1].intersectionRatio;
      if (!anima) { if (r >= 0.95) { guardar(llave, v.km + base); parar(); anunciar(); } }
      else if (r >= 0.95 && !cuadro) {
        const ya = leer(llave);   // la misma tarjeta sale en Hoy y en «Tus grupos»: si ya corrió en la otra, aquí queda quieta
        if (!festejando && typeof ya === "number" && ya >= v.km + base) { d.pinta(v.km, 0, false, null, null); parar(); anunciar(); return; }
        if (sin) { parar(); carreraMonitos(desde, true); return; }   // sin monitos: crece y corren en el mapa chico
        antes = null; cuadro = requestAnimationFrame(tic);
        if (!sinMovimiento() && nueva() && !escondida) { escondida = true; esconder(); }   // va a ponérsela al terminar de correr
      }
      else if (r < 0.5 && cuadro) { cancelAnimationFrame(cuadro); cuadro = 0; }
    }, { rootMargin: `0px 0px -${bajo}px 0px`, threshold: [0, 0.5, 0.95, 1] });
    ojo.observe(el);
  }

  return { pintar, caben, elegir, aplicaCosa, llegadaDe };
})();
