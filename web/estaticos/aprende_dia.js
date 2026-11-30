// Aprende › dia: un botón por momento muestra su nota y mueve la marca por la línea del día. Sin JS, los cinco se leen como lista.
(() => {
  const caja = document.getElementById("inter-dia");
  if (!caja) return;
  const figura = caja.querySelector(".dia-fig");
  const botones = [...caja.querySelectorAll(".inter-botones button")];
  const notas = [...caja.querySelectorAll(".inter-notas li")];
  const elegir = (caso) => {
    botones.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.caso === caso)));
    notas.forEach((el) => el.classList.toggle("on", el.dataset.caso === caso));
    figura.dataset.en = caso;   // la posición de la marca la pone el CSS
  };
  botones.forEach((b) => b.addEventListener("click", () => elegir(b.dataset.caso)));
  caja.classList.add("js");
  elegir("vispera");
})();
