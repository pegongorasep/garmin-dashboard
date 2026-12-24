// Public landing page: mounts the site's real components (DS, VIAJE_MAPA, CORREDOR, VESTUARIO, BAILES, VIAJE_PASAPORTE) with sample data
// (/estaticos/landing_demo_<lang>.json: a real /api/viaje response with made-up km). Texts come from the es/en catalog (T("sitio.landing.*")).
// It never asks the server for anything personal. Animations start when their area scrolls into view and stop when it leaves;
// with prefers-reduced-motion everything stays on a still frame.
(async () => {
  const REDUCIDO = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const $ = (id) => document.getElementById(id);
  const { mapaSVG, cuerpoDe, ponerCorredor, toqueNombre } = VIAJE_MAPA;
  const { selloSVG, giroDe } = VIAJE_PASAPORTE;
  const CICLO = 8200;   // ms between runs of the map animation (runs ~3.4 s, the rest it stays at the stop)

  /** Runs one section; a failure in one never blocks the others. */
  const seccion = (nombre, fn) => { try { fn(); } catch (e) { console.error(`landing ${nombre}:`, e && e.stack || e); } };
  /** `alEntrar` when `el` is at least a third visible, `alSalir` when it leaves. Without IntersectionObserver: starts once. */
  function alVerse(el, alEntrar, alSalir) {
    if (REDUCIDO) return;
    if (typeof IntersectionObserver === "undefined") { alEntrar(); return; }
    new IntersectionObserver((v) => { const e = v[v.length - 1]; if (e.isIntersecting) alEntrar(); else alSalir(); }, { threshold: 0.35 }).observe(el);
  }

  // ── theme button (same as /diseno) ──
  function tema() {
    const caja = $("ld-tema");
    const pinta = () => {
      const claro = document.documentElement.getAttribute("data-theme") === "light";
      caja.replaceChildren(DS.botonIco(claro ? "luna" : "sol", T(claro ? "sitio.ds.tema_oscuro" : "sitio.ds.tema_claro"), { onclick: () => {
        const t = claro ? "dark" : "light";
        document.documentElement.setAttribute("data-theme", t);
        document.querySelector('meta[name="color-scheme"]').setAttribute("content", t);
        try { localStorage.setItem("tema", t); } catch (e) { /* no storage: only this visit */ }
        ponerColorBarra();
        pinta();
      } }));
    };
    pinta();
  }

  // ── a trip map with its runners: the same calls viaje.js makes (mapaSVG + ponerCorredor), without its screen around ──
  /** Paints route `x` of response `d` with `van` = {lista: [{viste, color, yo}], resto, k}. The still frame is the final one; `mapa.repetir(0)` runs it. */
  function pintarMapa(mapa, d, x, van) {
    const v = x.vista;
    const geo = { cuerpo: cuerpoDe(van.lista.length, van.resto || 0, van.k), z: 1, lejos: false, nombres: v.nombres, sin: null, franja: 0, reg: false, datos: v.datos };
    mapa.innerHTML = mapaSVG({ d, rs: [x], ruta: x, km: v.km, todo: false, alt: v.mapa_alt, tramos: null, geo });
    ponerCorredor(mapa, { ...van, u: 1, sigue: geo.sigue, vb: geo.vb, C: geo.C, muestras: geo.muestras, rep: geo.rep, cam: geo.cam, cuerpo: geo.cuerpo, mio: null,
      ruta: x, km: v.km, tramos: null, paso: "sitio.viaje.paso", llave: null });
    // the things that react to a tap, with their counter under the map
    const strip = MAPA_VIDA.strip(d);
    if (strip) mapa.parentNode.after(strip);
    const svg = mapa.querySelector("svg");
    toqueNombre(svg, v.datos, mapa, { d, strip });
    MAPA_VIDA.wire(mapa, svg, strip, d);
  }
  /** Loops the run while the map is in view. `espera`: ms before the first run (so two maps never move in step). */
  function correrMientrasSeVe(mapa, espera = 0) {
    let t1 = 0, t2 = 0;
    const corre = () => { if (mapa.repetir) mapa.repetir(0); };
    alVerse(mapa, () => { if (t1 || t2) return; t1 = setTimeout(() => { corre(); t2 = setInterval(corre, CICLO); }, espera); },
      () => { clearTimeout(t1); clearInterval(t2); t1 = t2 = 0; if (mapa.parar) mapa.parar(); });
  }

  // ── 2. Tus viajes ──
  const VESTE_YUC = ["playera_amarilla", "jade", "huaraches", "jipi"];
  function viajes(DEMO) {
    const d = DEMO.yucatan, x = d.rutas.find((r) => r.id === "chichen");
    const mapa = $("ld-mapa");
    pintarMapa(mapa, d, x, { lista: [{ viste: VESTE_YUC, reloj: true, yo: true }], resto: 0, k: 0.95 });
    $("ld-ruta-t").textContent = `${(IDIOMA === "en" && d.mapa.inicio.nombre_en) || d.mapa.inicio.nombre} → ${x.nombre}`;
    $("ld-ruta-km").textContent = x.vista.resumen;
    correrMientrasSeVe(mapa);

    // passport: four stamps that land one after the other (CSS animation, restarted each cycle)
    const sellos = $("ld-sellos");
    const nombreDe = (id) => d.rutas.find((r) => r.id === id).nombre;
    const fecha = (dia, mes) => T("sitio.landing.fecha", { d: dia, m: MESES[mes], a: 2026 });
    const cuatro = [
      { id: "yucatan/progreso/p", nombre: nombreDe("progreso"), dibujo: "faro", hecho: true, fecha: fecha(28, 10) },
      { id: "yucatan/izamal/p", nombre: nombreDe("izamal"), dibujo: "convento", hecho: true, fecha: fecha(12, 11) },
      { id: "yucatan/chichen/p", nombre: nombreDe("chichen"), dibujo: "piramide", hecho: true, fecha: fecha(20, 11) },
      { id: "yucatan/campeche/p", nombre: nombreDe("campeche"), dibujo: "baluarte", hecho: false },
    ];
    cuatro.forEach((q, i) => {
      const s = document.createElement("span");
      s.className = "ld-sello";
      s.style.setProperty("--i", String(i));
      s.innerHTML = selloSVG({ grupo: false, dorado: false, numero: null, ...q }, giroDe(q.id));
      sellos.append(s);
    });
    let ts = 0;
    alVerse(sellos, () => {
      if (ts) return;
      const vuelta = () => { sellos.classList.remove("on"); void sellos.offsetWidth; sellos.classList.add("on"); };
      vuelta();
      ts = setInterval(vuelta, CICLO);
    }, () => { clearInterval(ts); ts = 0; });

    // the dance (bailes.js) on the real monito, with the zone's outfit
    const svg = $("ld-baile");
    const fig = CORREDOR.figura(svg, { viste: VESTE_YUC, reloj: true });
    fig.coloca(0, 0, 1, 1);
    fig.pose("quieto");
    let tb = 0, cancela = null, activo = false;
    const baila = () => {
      if (!activo) return;
      cancela = BAILES.animar(fig, svg, "yucatan", 2, { base: { x: 0, y: 0, k: 1 }, alTerminar: () => { cancela = null; if (activo) tb = setTimeout(baila, 1600); } });
    };
    alVerse(svg, () => { if (activo) return; activo = true; baila(); },
      () => { activo = false; clearTimeout(tb); if (cancela) { cancela(); cancela = null; } });

    // outfit pieces earned along the route
    const piezas = $("ld-piezas");
    ["jipi", "guayabera", "huaraches", "jade"].forEach((id) => {
      const p = document.createElement("div");
      p.className = "ld-pieza";
      p.innerHTML = CORREDOR.pieza(id);
      const t = document.createElement("span");
      t.textContent = T(`sitio.landing.pieza_${id}`);
      p.append(t);
      piezas.append(p);
    });
  }

  // ── 3. Tu plan ──
  function plan() {
    const sn = (nombre) => h("span", { class: "sn" }, DS.ico("correr"), h("span", {}, nombre));
    const dias = T("sitio.landing.dias_cal").split(",");
    const largo = (i) => DIAS_LARGO[(i + 1) % 7];   // DIAS_LARGO starts on Sunday; i = 0 is Monday
    const titulo = (i, clave, min) => T(clave, { dia: largo(i), n: 14 + i, min });
    const cal = DS.calendario(
      DS.diaCal({ nombre: dias[0], numero: 14, titulo: titulo(0, "sitio.landing.cal_descanso") }),
      DS.diaCal({ nombre: dias[1], numero: 15, numeroEnMarca: true, titulo: titulo(1, "sitio.landing.cal_corrida", 25), hijos: [h("span", { class: "circ" }, "25"), sn("Z2 #1")] }),
      DS.diaCal({ nombre: dias[2], numero: 16, titulo: titulo(2, "sitio.landing.cal_descanso") }),
      DS.diaCal({ nombre: dias[3], numero: 17, hoy: true, titulo: titulo(3, "sitio.landing.cal_hoy", 30), hijos: [sn("30′")] }),
      DS.diaCal({ nombre: dias[4], numero: 18, titulo: titulo(4, "sitio.landing.cal_descanso") }),
      DS.diaCal({ nombre: dias[5], numero: 19, titulo: titulo(5, "sitio.landing.cal_sesion", 40), hijos: [sn("40′")] }),
      DS.diaCal({ nombre: dias[6], numero: 20, titulo: titulo(6, "sitio.landing.cal_descanso") }));
    const sil = (min) => DS.silueta([[min, "Z2"]], { alto: 30, conTip: false });
    const hecha = { clase: "ok", simbolo: "✓", texto: T("sitio.landing.hecha") }, falta = { clase: "nd", simbolo: "—", texto: T("sitio.landing.pendiente") };
    const filas = DS.tarjeta({ clase: "filas" },
      DS.filaSesion({ nombre: T("sitio.landing.ses_suave"), minutos: 25, estado: hecha, silueta: sil(25) }),
      DS.filaSesion({ nombre: T("sitio.landing.ses_trote"), minutos: 30, hoy: true, abierta: true, estado: falta, silueta: sil(30),
        cuerpo: [DS.barraTroteCaminata({ trote: 20, caminata: 10, nota: T("sitio.landing.intervalos") }),
          h("p", { class: "nota" }, T("sitio.landing.arranca"))] }),
      DS.filaSesion({ nombre: T("sitio.landing.ses_larga"), minutos: 40, estado: falta, silueta: sil(40) }));
    $("ld-plan").append(DS.tarjeta({ titulo: T("sitio.landing.tu_semana") }, cal), filas, h("p", { class: "nota" }, T("sitio.landing.repetir")));
  }

  // ── 4. Tu cuerpo ──
  function cuerpo() {
    const lunes = (i) => { const f = new Date(2026, 8, 7); f.setDate(f.getDate() + 7 * i); return `${f.getFullYear()}-${String(f.getMonth() + 1).padStart(2, "0")}-${String(f.getDate()).padStart(2, "0")}`; };
    const SERIES = {
      peso: { nombre: T("sitio.landing.peso"), unidad: "kg", y: [82.4, 82.1, 81.8, 81.9, 81.2, 80.9, 80.7, 80.3, 80.4, 80.0, 79.8, 79.6] },
      musculo: { nombre: T("sitio.landing.musculo"), unidad: "kg", y: [34.1, 34.2, 34.2, 34.4, 34.5, 34.6, 34.8, 34.9, 35.0, 35.1, 35.2, 35.3] },
      grasa: { nombre: T("sitio.landing.grasa"), unidad: "%", y: [24.6, 24.4, 24.1, 24.0, 23.5, 23.2, 22.9, 22.7, 22.4, 22.2, 21.9, 21.7] },
    };
    const zona = h("div", { class: "ld-cuerpo-graf" });
    const dibuja = (id) => {
      const s = SERIES[id];
      zona.replaceChildren(DS.graficaLinea({ alto: 170, etiqueta: T("sitio.landing.por_semana", { nombre: s.nombre }), etiquetaFinal: `${fmt(s.y[s.y.length - 1], 1)} ${s.unidad}`,
        serie: s.y.map((y, i) => ({ fecha: lunes(i), y })), fmtY: (v) => fmt(v, 1),
        texto: (p) => T("sitio.landing.punto", { d: fmt(parseFecha(p.fecha).getDate(), 0), m: MESES[parseFecha(p.fecha).getMonth()], nombre: s.nombre, v: fmt(p.y, 1), u: s.unidad }) }));
    };
    const seg = DS.segmento({ etiqueta: T("sitio.landing.que_medida"), activo: "peso", opciones: Object.entries(SERIES).map(([id, s]) => ({ id, texto: s.nombre })), onCambio: dibuja });
    dibuja("peso");
    const foto = h("div", { class: "ld-foto" }, h("span", { class: "ld-foto-ico" }, DS.ico("foto")),
      h("p", {}, h("b", {}, T("sitio.landing.foto_b")), T("sitio.landing.foto_x")));
    $("ld-cuerpo").append(DS.tarjeta({ titulo: T("sitio.landing.cuerpo_t") }, foto, seg, zona));
  }

  // ── 5. Grupos y chat ──
  function grupos(DEMO) {
    const d = DEMO.holanda, x = d.rutas.find((r) => r.id === "amsterdam");
    const mapa = $("ld-mapa-g");
    const lista = [
      { viste: ["lentes_redondos", "bufanda_delft", "zuecos"], color: "var(--viaje-g1)", reloj: true, yo: true },
      { viste: ["corona_tulipanes", "playera_rayas"], color: "var(--viaje-g4)" },
      { viste: ["mochila_cubo", "playera_naranja"], color: "var(--viaje-g6)" },
    ];
    pintarMapa(mapa, d, x, { lista, resto: 0, k: 0.8 });
    $("ld-g-t").textContent = `${T("sitio.landing.grupo")} · ${d.pais.corto}`;
    $("ld-g-km").textContent = x.vista.resumen;
    correrMientrasSeVe(mapa, 2600);

    const chat = $("ld-chat");
    chat.append(
      DS.tarjeta({}, h("div", { class: "ld-caras" }, DS.avatar({ iniciales: "A", color: 1 }), DS.avatar({ iniciales: "L", color: 3 }), DS.avatar({ iniciales: T("sitio.landing.yo"), color: 0 }), h("span", { class: "ld-caras-t" }, T("sitio.landing.caras"))),
        h("div", { class: "cb-lista" },
          DS.chatDia(T("sitio.landing.hoy")),
          DS.burbujaChat({ nombre: "Ana", iniciales: "A", color: 1, texto: T("sitio.landing.chat1"), hora: T("sitio.landing.hora1"), reacciones: [{ emoji: "🔥", n: 2, mia: true }, { emoji: "👏", n: 1, mia: false }] }),
          DS.burbujaChat({ nombre: "Luis", iniciales: "L", color: 3, texto: T("sitio.landing.chat2"), hora: T("sitio.landing.hora2") }),
          DS.burbujaChat({ yo: true, texto: T("sitio.landing.chat3"), hora: T("sitio.landing.hora3") }),
          DS.chatAuto({ texto: T("sitio.landing.auto") }))));
  }

  // texts and sample data first; without them the page keeps its static HTML (no keys painted)
  const idioma = document.documentElement.lang === "en" ? "en" : "es";
  let demo = null, textos = false;
  try {
    textos = await cargarIdioma(idioma);
    const r = await fetch(`/estaticos/landing_demo_${idioma}.json`);
    if (r.ok) demo = await r.json();
  } catch (e) { /* offline: only the static text shows */ }
  if (!textos) return;
  seccion("tema", tema);
  seccion("plan", plan);
  seccion("cuerpo", cuerpo);
  if (!demo) return;
  seccion("viajes", () => viajes(demo));
  seccion("grupos", () => grupos(demo));
})();
