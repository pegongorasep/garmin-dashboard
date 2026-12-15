const NS = "http://www.w3.org/2000/svg";
const ORDEN = CORREDOR.ORDEN;
const RANURA = { cabeza: "Cabeza", cuello: "Cuello", hombros: "Hombros", torso: "Torso", pecho: "Pecho", espalda: "Espalda", cintura: "Cintura", muneca: "Muñeca", pies: "Pies", mano: "Mano" };
const svgDe = (vb) => { const s = document.createElementNS(NS, "svg"); s.setAttribute("viewBox", vb); s.setAttribute("aria-hidden", "true"); return s; };
const quieto = !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);
// «foto» de prueba: un círculo con degradado (no hay fotos reales), con colores de tokens
const tok = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim() || "#888";
const FOTO = "data:image/svg+xml;utf8," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><defs><radialGradient id="g" cx=".35" cy=".3" r=".9"><stop offset="0" stop-color="${tok("--viaje-obj-pan")}"/><stop offset="1" stop-color="${tok("--viaje-obj-cuero")}"/></radialGradient></defs><rect width="10" height="10" fill="url(#g)"/></svg>`);
// lo puesto después del lugar i: en cada ranura, la más nueva; sale en el orden de la ranura
function puesto(i) {
  const por = {};
  ZONA.items.slice(0, i + 1).forEach((x) => { por[x[2]] = x[1]; });
  return ORDEN.filter((r) => por[r]).map((r) => por[r]);
}
const final = puesto(ZONA.items.length - 1);
const montajes = [];
let reloj = false, regiones = false, poseGrande = "quieto";
function montar(svg, hacer, { animado = false, reg = false } = {}) { const m = { svg, hacer, animado, reg, obj: null }; montajes.push(m); m.obj = hacer(svg, reloj, reg && regiones); return m; }
function repintar() { montajes.forEach((m) => { m.svg.replaceChildren(); m.obj = m.hacer(m.svg, reloj, m.reg && regiones); }); }
const un = (viste, extra = {}) => (svg, r, reg) => { const m = CORREDOR.monito(svg, Object.assign({ color: "var(--viaje-g1)", viste, reloj: r, regiones: reg }, extra)); m.coloca(0, 0, 1, 1); m.pose("quieto"); return m; };
const fig = (viste, extra = {}) => (svg, r, reg) => { const m = CORREDOR.figura(svg, Object.assign({ color: "var(--viaje-g1)", viste, reloj: r, regiones: reg }, extra)); m.coloca(0, 0, 1, 1); m.pose("quieto"); return m; };

// El monito (nivel normal) en cuatro poses
[["quieto", "Quieto"], ["corre", "Corriendo"], ["festeja", "Festeja"], ["gana", "Gana"]].forEach(([pose, txt]) => {
  const f = document.createElement("figure"); f.style.margin = "0";
  const s = svgDe("-34 -84 68 92"); f.appendChild(s);
  montar(s, (svg, r, reg) => { const o = un(final)(svg, r, reg); o.pose(pose, 0); return o; }, { animado: pose === "corre", reg: true });
  const c = document.createElement("figcaption"); c.textContent = txt; f.appendChild(c);
  document.getElementById("final").appendChild(f);
});
// Tamaño real: solo y en pelotón de 3
(() => {
  const chico = document.getElementById("chico");
  const uno = document.createElement("figure"), f1 = document.createElement("div"); f1.className = "fondo";
  const s1 = svgDe("-30 -80 60 86"); s1.style.width = "42px"; s1.style.height = "60px"; f1.appendChild(s1); uno.appendChild(f1);
  montar(s1, (svg, r) => { const o = un(final)(svg, r); o.pose("corre", 0); return o; }, { animado: true });
  uno.insertAdjacentHTML("beforeend", "<figcaption>Solo</figcaption>"); chico.appendChild(uno);
  const tres = document.createElement("figure"), f3 = document.createElement("div"); f3.className = "fondo";
  const s3 = svgDe("-62 -80 124 86"); s3.style.width = "87px"; s3.style.height = "60px"; f3.appendChild(s3); tres.appendChild(f3);
  montar(s3, (svg, r) => { const p = CORREDOR.peloton(svg, [{ color: "var(--viaje-g2)", viste: final, reloj: r }, { color: "var(--viaje-g1)", viste: final, yo: true, reloj: r }, { color: "var(--viaje-g3)", viste: final }]); p.coloca(0, 0, 1, 1); p.pose("corre", 0); return p; }, { animado: true });
  tres.insertAdjacentHTML("beforeend", "<figcaption>En grupo</figcaption>"); chico.appendChild(tres);
})();
// Pelotón de 6 con 6 colores de grupo (--viaje-g1…g6), uno con «foto»: normal (1:1) y mini (≈22 px de alto, y ampliado ×4)
(() => {
  const lista = (nivel, r) => [1, 2, 3, 4, 5, 6].map((n) => Object.assign({ color: `var(--viaje-g${n})`, viste: final, nivel, reloj: r && n === 2 }, n === 3 ? { foto: FOTO } : {}));
  const pon = (id, w, h, nivel) => {
    const s = svgDe("-77 -80 154 86"); s.style.width = w + "px"; s.style.height = h + "px"; document.getElementById(id).appendChild(s);
    montar(s, (svg, r) => { const p = CORREDOR.peloton(svg, lista(nivel, r)); p.coloca(0, 0, 1, 1); p.pose("corre", 0); return p; }, { animado: true });
  };
  pon("pel-normal", 154, 86, undefined); pon("pel-mini", 39, 22, "mini"); pon("pel-mini-x4", 157, 88, "mini");
})();
// Grande: la FIGURA (otras proporciones, con la capa de detalle); la caja no cambia
(() => {
  const s = document.getElementById("grande");
  const g = montar(s, (svg, r, reg) => { const o = fig(final)(svg, r, reg); o.pose(poseGrande, 0); return o; }, { reg: true });
  document.querySelectorAll("[data-pose]").forEach((b) => b.addEventListener("click", () => {
    poseGrande = b.dataset.pose; g.animado = poseGrande === "corre"; document.querySelectorAll("[data-pose]").forEach((x) => x.setAttribute("aria-pressed", x === b ? "true" : "false")); repintar();
  }));
})();
document.getElementById("reloj").addEventListener("change", (e) => { reloj = e.target.checked; repintar(); });
document.getElementById("regiones").addEventListener("change", (e) => { regiones = e.target.checked; repintar(); });
// Lista
const lista = document.getElementById("lista");
ZONA.items.forEach(([lugar, id, ranura, nombre, frase], i) => {
  const lleva = puesto(i);
  const ultima = ZONA.items.findLastIndex((x) => x[2] === ranura) === i;
  const antes = ZONA.items.slice(0, i).reverse().find((x) => x[2] === ranura);
  const fila = document.createElement("article"); fila.className = "paso";
  const mono = document.createElement("div"); mono.className = "mono";
  const s = svgDe("-30 -82 60 90"); mono.appendChild(s);
  montar(s, (svg, r) => un(lleva)(svg, r));
  const der = document.createElement("div"); der.style.cssText = "display:grid;gap:6px;min-width:0";
  der.innerHTML = `<div class="tit"><b>${lugar}</b><span class="km">${i + 1} de ${ZONA.items.length}</span><span class="chip ranura">${RANURA[ranura]}</span><span class="chip ${ultima ? "puesta" : "guardada"}">${ultima ? "Puesta" : "Guardada"}</span></div>`
    + `<div class="que">${CORREDOR.pieza(id)}<span>${nombre}${antes ? ` <i class="rempl">(reemplaza: ${antes[3].toLowerCase()})</i>` : ""}</span></div>`
    + `<div class="globo">${frase} <span class="n">${frase.length}</span></div>`;
  fila.append(mono, der); lista.appendChild(fila);
});
const animados = () => montajes.filter((m) => m.animado);
if (!quieto) { const t0 = performance.now(); const tic = (t) => { animados().forEach((m) => m.obj.pose("corre", (t - t0) / 95)); requestAnimationFrame(tic); }; requestAnimationFrame(tic); }
// Revisión de regiones (consola): cada cosa dentro de la región de su ranura (las mejoras, en la de su base); las regiones no se enciman
(() => {
  const ids = ZONA.items.map((x) => x[1]);
  const fuera = ["monito", "figura"].flatMap((c) => CORREDOR.revisa(ids, c).map((t) => `[${c}] ${t}`));
  const enc = ["monito", "figura"].flatMap((c) => CORREDOR.regionesEncimadas(c).map((t) => `[${c}] ${t}`));
  if (fuera.length) console.warn("Se salen de su región:\n" + fuera.join("\n")); else console.log("Regiones: todas las cosas de esta zona caben en su región.");
  if (enc.length) console.warn("Regiones que se enciman:\n" + enc.join("\n")); else console.log("Regiones: ninguna se enciman.");
  document.getElementById("revision").textContent = `Revisión de regiones: ${fuera.length} cosa(s) fuera de su región, ${enc.length} par(es) de regiones encimadas (detalle en la consola).`;
})();
