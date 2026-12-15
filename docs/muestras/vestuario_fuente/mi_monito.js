const ORDEN = CORREDOR.ORDEN;
const quieto = !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);
const $ = (id) => document.getElementById(id);
const COLOR = "var(--viaje-g1)";
let zona = "camino", sel = null, anim = 0, fig = null, bailando = 0, tGlobo = 0;
const ELEC = {};   // lo que la persona eligió, por zona y ranura: {cosa: id | null (nada), ultima: la cosa más nueva de esa ranura cuando eligió}

// Lo puesto: en cada ranura la más nueva, salvo que la persona haya elegido otra (o ninguna) y no haya llegado nada más nuevo en esa ranura;
// las mejoras van y vienen con su base.
function calcula(z) {
  const gan = z.items.slice(0, z.n), nueva = {}, e = ELEC[zona] || {}, base = {};
  gan.forEach((x) => { if (x.ranura) nueva[x.ranura] = x.id; });
  Object.keys(nueva).forEach((r) => { base[r] = e[r] && e[r].ultima === nueva[r] ? e[r].cosa : nueva[r]; });
  const puestas = new Set(Object.values(base).filter(Boolean)), lleva = ORDEN.map((r) => base[r]).filter(Boolean);
  gan.forEach((x) => { if (x.sobre && puestas.has(x.sobre)) { puestas.add(x.id); lleva.push(x.id); } });
  return { lleva, puestas, nueva };
}
function pintaMono(entra) {
  const z = ZONAS[zona], { lleva } = calcula(z), s = $("escena"), mapa = Object.fromEntries(z.items.map((x) => [x.id, x]));
  cancelAnimationFrame(anim); clearInterval(bailando); s.replaceChildren();
  s.setAttribute("aria-label", `Tu monito lleva ${lleva.length ? lleva.map((i) => mapa[i].nombre.toLowerCase()).join(", ") : "nada todavía"}. Tócalo y baila.`);
  fig = CORREDOR.figura(s, { color: COLOR, viste: lleva, reloj: true });
  const c = $("chico"); c.replaceChildren();   // el monito chico (tamaño real) refleja lo puesto
  const m = CORREDOR.monito(c, { color: COLOR, viste: lleva, reloj: true }); m.coloca(0, 0, 1, 1); m.pose("quieto");
  const t0 = performance.now();
  if (quieto || !entra) { fig.coloca(0, 0, 1, 1); fig.pose("quieto"); return; }
  const tic = (t) => {
    const k = Math.min(1, (t - t0) / 1100), x = -100 * (1 - k) * (1 - k);
    fig.coloca(x, 0, 1, 1);
    if (k < 1) { fig.pose("corre", (t - t0) / 95); anim = requestAnimationFrame(tic); } else fig.pose("quieto");
  };
  anim = requestAnimationFrame(tic);
}
function baila() {
  if (quieto || !fig) return;
  clearInterval(bailando); cancelAnimationFrame(anim);
  let n = 0; const m = fig;
  bailando = setInterval(() => {
    n++; m.pose(n % 2 ? "festeja" : "gana", n * 0.9); m.coloca(0, n % 2 ? -3 : 0, 1, 1);
    if (n > 8) { clearInterval(bailando); m.coloca(0, 0, 1, 1); m.pose("quieto"); }
  }, 220);
}
function brilla(id) {
  document.querySelectorAll("#escena .brilla").forEach((n) => n.classList.remove("brilla"));
  const nodos = document.querySelectorAll(`#escena [data-pieza="${id}"]`);
  nodos.forEach((n) => { n.classList.remove("brilla"); void n.getBoundingClientRect(); n.classList.add("brilla"); });
  return nodos.length > 0;
}
const CANDADO = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>';
function pintaLista() {
  const z = ZONAS[zona], { puestas } = calcula(z), lista = $("lista");
  const mapa = Object.fromEntries(z.items.map((x) => [x.id, x]));
  const completo = z.n === z.items.length, y = lista.scrollTop;
  lista.replaceChildren();
  $("cuenta").textContent = `${z.n} de ${z.items.length}`;
  $("cuenta").classList.toggle("oro", completo);
  $("completo").textContent = completo ? "Vestuario completo" : "";
  $("zona-nombre").textContent = z.titulo;
  z.items.forEach((x, i) => {
    const ganada = i < z.n, es = ganada && puestas.has(x.id);
    const f = document.createElement("button"); f.type = "button"; f.className = "fila" + (ganada ? "" : " cand"); f.dataset.id = x.id;
    f.setAttribute("aria-pressed", sel === x.id ? "true" : "false");
    const l3 = !ganada ? (z.enCurso && i === z.n ? `Te faltan ${z.faltan} km` : "") : x.sobre ? `Mejora de tu ${(mapa[x.sobre] || {}).corto || "cosa"}` : (es ? "" : "Tienes otra puesta en su ranura");
    f.innerHTML = `<span class="ico">${CORREDOR.pieza(x.id)}</span>`
      + `<span class="txt"><b>${x.nombre}</b><span class="sub">${ganada ? x.lugar + " · " + x.fecha : "Se gana en " + x.lugar}</span><span class="sub l3">${l3}</span></span>`
      + (ganada ? `<span class="chip ${es ? "puesta" : "guardada"}">${es ? "Puesta" : "Guardada"}</span>` : `<span class="candado" aria-label="Por ganar">${CANDADO}</span>`);
    f.addEventListener("click", () => toca(x));
    lista.appendChild(f);
  });
  lista.scrollTop = y;
}
// El renglón de la frase (altura fija) y su botón (el espacio siempre está reservado)
function pintaFrase() {
  const z = ZONAS[zona], x = z.items.find((i) => i.id === sel), b = $("poner"), t = $("frase-txt");
  b.style.visibility = "hidden"; b.onclick = null;
  if (!x) { t.textContent = "Toca una cosa para ver su historia."; return; }
  const idx = z.items.indexOf(x), ganada = idx < z.n, { puestas } = calcula(z);
  if (!ganada) { t.textContent = `Todavía no: se gana en ${x.lugar}.`; return; }
  const es = puestas.has(x.id);
  t.textContent = x.frase;
  if (x.ranura) {
    b.textContent = es ? "Quitártela" : "Ponértela"; b.style.visibility = "visible";
    b.onclick = () => {
      const { nueva } = calcula(z), e = ELEC[zona] || (ELEC[zona] = {});
      e[x.ranura] = { cosa: es ? null : x.id, ultima: nueva[x.ranura] };   // poner guarda la otra de su ranura; quitar la deja vacía
      refresca(x.id);
    };
  } else t.textContent = x.frase + (es ? "" : " (Se pone sola cuando llevas su base.)");
}
function refresca(id) {
  pintaMono(false); pintaLista(); pintaFrase();
  if (id) brilla(id);
}
function toca(x) {
  sel = x.id;
  document.querySelectorAll(".fila").forEach((f) => f.setAttribute("aria-pressed", f.dataset.id === x.id ? "true" : "false"));
  pintaFrase();
  const z = ZONAS[zona], { puestas } = calcula(z);
  if (z.items.indexOf(x) < z.n && puestas.has(x.id)) brilla(x.id);
}
// Llega una cosa nueva: cae sobre la figura, se acomoda con un destello y sale el globito. Se pone sola aunque hubieras elegido otra de su ranura.
function llega() {
  const z = ZONAS[zona];
  if (z.n >= z.items.length) { $("demo-txt").textContent = "Esta zona ya está completa: elige otra zona para ver llegar algo nuevo."; return; }
  const x = z.items[z.n]; z.n++; sel = x.id;
  pintaMono(false); pintaLista(); pintaFrase();
  const nodos = [...document.querySelectorAll(`#escena [data-pieza="${x.id}"]`)];
  nodos.forEach((n) => {
    if (quieto || !n.animate) { brilla(x.id); return; }
    const a = n.animate([{ transform: "translateY(-80px)", opacity: 0 }, { transform: "translateY(0)", opacity: 1, offset: 0.62 }, { transform: "translateY(-4px)", offset: 0.8 }, { transform: "translateY(0)" }], { duration: 760, easing: "cubic-bezier(.5,0,.8,.6)" });
    a.onfinish = () => brilla(x.id);   // al acomodarse, el destello
  });
  if (!nodos.length) brilla(x.id);
  const g = $("globito"); g.textContent = `¡Nuevo: ${x.nombre.toLowerCase()}!`; g.classList.add("ver");
  clearTimeout(tGlobo); tGlobo = setTimeout(() => g.classList.remove("ver"), 3400);
  $("demo-txt").textContent = ELEC[zona] && x.ranura && ELEC[zona][x.ranura] ? "Se puso sola, aunque habías elegido otra de esa ranura." : "Lo nuevo siempre se pone solo: es el premio.";
}
function pideZona(id) {
  zona = id; sel = null;
  document.querySelectorAll(".chips button").forEach((b) => b.setAttribute("aria-selected", b.dataset.z === id ? "true" : "false"));
  $("globito").classList.remove("ver");
  $("demo-txt").textContent = "Demostración: la cosa nueva se pone sola, aunque ya hubieras elegido otra de esa ranura.";
  pintaMono(true); pintaLista(); pintaFrase(); $("lista").scrollTop = 0;
}
document.querySelectorAll(".chips button").forEach((b) => b.addEventListener("click", () => pideZona(b.dataset.z)));
$("escena").addEventListener("click", baila);
$("llega").addEventListener("click", llega);
$("tema").addEventListener("click", () => {
  const r = document.documentElement, oscuro = r.dataset.tema !== "claro";
  r.dataset.tema = oscuro ? "claro" : "oscuro"; r.setAttribute("data-theme", oscuro ? "light" : "dark");
  $("tema").textContent = oscuro ? "Tema: claro" : "Tema: oscuro";
});
pideZona("camino");
