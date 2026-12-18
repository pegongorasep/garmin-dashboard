// The monito of the native app's outing screen (docs/CONTRATO_APP.md, "Local monito page"). Draws the cabezon (CORREDOR.monito, normal level) with the
// person's photo and what they wear in a zone. Data: window.AHI_MONITO_DATA = {foto, reloj, zonas: [{id, nombre, viste}], zona_inicial}, set by
// monito_datos.js (written by the app from the package). API: window.AhiMonito.poner({zona, pose: "quieto"|"camina"|"corre", lado: "izq"|"der"}).
// corredor.js has no walking pose: "camina" is the running pose at a slower pace. With reduced motion everything stays in "quieto".
(() => {
  const SVG = document.getElementById("monito");
  const RITMO = { corre: 11, camina: 5 };   // radians per second of the stride
  const REDUCIDO = !!(typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches);
  let mono = null, zonaActual = null, modo = "quieto", lado = 1, fase = 0, antes = 0, raf = 0;

  const datos = () => window.AHI_MONITO_DATA || { zonas: [], zona_inicial: null };

  function armar(zona) {
    const d = datos(), z = (d.zonas || []).find((x) => x.id === zona);
    while (SVG.firstChild) SVG.removeChild(SVG.firstChild);
    mono = CORREDOR.monito(SVG, { foto: d.foto || null, reloj: !!d.reloj, viste: z ? z.viste : [] });
    zonaActual = zona;
  }

  function pinta() {
    mono.coloca(0, 0, 1, lado);
    mono.pose(modo === "quieto" ? "quieto" : "corre", fase);
  }

  function cuadro(t) {
    raf = 0;
    if (modo === "quieto") return;
    fase += ((t - antes) / 1000) * RITMO[modo];
    antes = t;
    pinta();
    raf = requestAnimationFrame(cuadro);
  }

  function poner(o = {}) {
    const zona = o.zona === undefined ? (zonaActual === null ? datos().zona_inicial : zonaActual) : o.zona;
    if (mono === null || zona !== zonaActual) armar(zona);
    lado = o.lado === "izq" ? -1 : 1;
    modo = REDUCIDO || !RITMO[o.pose] ? "quieto" : o.pose;
    pinta();
    if (modo !== "quieto" && !raf) { antes = performance.now(); raf = requestAnimationFrame(cuadro); }
  }

  window.AhiMonito = { poner };
  poner({ pose: "quieto" });   // something to see as soon as the page loads
})();
