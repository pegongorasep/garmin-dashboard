// Aprende › intervalos: un botón por caso muestra su dibujo y su nota. Sin JS, los tres casos se leen como lista.
(() => {
  const caja = document.getElementById("inter-intervalos");
  if (!caja) return;
  const botones = [...caja.querySelectorAll(".inter-botones button")];
  const casos = [...caja.querySelectorAll(".inter-notas li, svg g[data-caso]")];
  const elegir = (caso) => {
    botones.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.caso === caso)));
    casos.forEach((el) => el.classList.toggle("on", el.dataset.caso === caso));
  };
  botones.forEach((b) => b.addEventListener("click", () => elegir(b.dataset.caso)));
  caja.classList.add("js");
  elegir("plan");
})();
