// Aprende › zonas: tocar una zona muestra cómo se siente. Sin JS, las cinco descripciones se leen como lista.
(() => {
  const caja = document.getElementById("inter-zonas");
  if (!caja) return;
  const notas = [...caja.querySelectorAll(".inter-notas li")];
  const filas = [...caja.querySelectorAll("tbody tr")];
  const grupo = document.createElement("div");
  grupo.className = "inter-botones";
  grupo.setAttribute("role", "group");
  grupo.setAttribute("aria-label", caja.dataset.grupo || "");
  const botones = notas.map((li) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "inter-zona";
    b.dataset.zona = li.dataset.zona;
    b.textContent = li.dataset.zona;
    b.addEventListener("click", () => elegir(li.dataset.zona));
    grupo.appendChild(b);
    return b;
  });
  const elegir = (z) => {
    notas.forEach((li) => li.classList.toggle("on", li.dataset.zona === z));
    botones.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.zona === z)));
    filas.forEach((tr) => tr.classList.toggle("on", tr.dataset.zona === z));
  };
  caja.querySelector(".inter-notas").before(grupo);
  caja.classList.add("js");
  elegir("Z2");
})();
