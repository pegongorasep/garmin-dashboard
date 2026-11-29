// Aprende › tendones: un control que recorre cuatro momentos y mueve tres barras. Sin JS, los cuatro momentos se leen como lista.
(() => {
  const caja = document.getElementById("inter-tendones");
  if (!caja) return;
  const notas = [...caja.querySelectorAll(".inter-notas li")];
  const partes = [["c", "corazon", "--z5"], ["m", "musculo", "--z2"], ["t", "tendon", "--z1"]];
  const barras = document.createElement("div");
  barras.className = "inter-barras";
  const rellenos = partes.map(([k, nombre, color]) => {
    const fila = document.createElement("div");
    fila.className = "inter-barra";
    const et = document.createElement("span");
    et.textContent = caja.dataset[nombre] || "";
    const pista = document.createElement("div");
    pista.className = "inter-pista";
    const lleno = document.createElement("div");
    lleno.style.background = `var(${color})`;
    pista.appendChild(lleno);
    fila.append(et, pista);
    barras.appendChild(fila);
    return [k, lleno];
  });
  const control = document.createElement("input");
  control.type = "range";
  control.min = "0";
  control.max = String(notas.length - 1);
  control.step = "1";
  control.value = "0";
  control.className = "inter-control";
  control.setAttribute("aria-label", caja.dataset.control || "");
  const titulo = (li) => (li.querySelector("strong") || li).textContent.replace(/\.$/, "");
  const poner = () => {
    const i = Number(control.value);
    notas.forEach((li, k) => li.classList.toggle("on", k === i));
    rellenos.forEach(([k, lleno]) => { lleno.style.width = `${notas[i].dataset[k]}%`; });
    control.setAttribute("aria-valuetext", titulo(notas[i]));
  };
  control.addEventListener("input", poner);
  const lista = caja.querySelector(".inter-notas");
  lista.before(barras, control);
  caja.classList.add("js");
  poner();
})();
