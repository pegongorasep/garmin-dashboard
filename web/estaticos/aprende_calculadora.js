// Aprende › calculadora de zonas: elige el método, escribe tus números y pinta la cuenta que hace Python. No guarda nada.
// Sin JS se leen las dos tablas del ejemplo.
(() => {
  const caja = document.getElementById("inter-calculadora");
  if (!caja || !window.fetch) return;
  const paneles = [...caja.querySelectorAll(".calc-panel")];
  const botones = [...caja.querySelectorAll(".inter-botones button")];

  paneles.forEach((panel) => {
    const metodo = panel.dataset.m;
    const msg = panel.querySelector(".calc-msg");
    const campos = [...panel.querySelectorAll("input")];
    let espera = null, ultima = 0;

    const pintar = (zonas, texto) => {
      panel.querySelectorAll("tbody tr").forEach((tr, i) => {
        const z = zonas[i];
        tr.querySelector("td").textContent = z ? `${z.piso}–${z.techo}` : "—";
      });
      msg.textContent = texto;
    };

    const pedir = async () => {
      const mia = ++ultima;
      const q = new URLSearchParams({ metodo });
      campos.forEach((i) => q.set(i.name, i.value));
      try {
        const resp = await fetch(`${caja.dataset.previa}?${q}`, { headers: { Accept: "application/json" } });
        if (!resp.ok) throw new Error(String(resp.status));
        const r = await resp.json();
        if (mia !== ultima) return;   // una respuesta vieja no pisa a una más nueva
        const error = campos.map((i) => r.errores[i.name]).find(Boolean);
        pintar(r.zonas, error || caja.dataset.tuyas);
      } catch (e) {
        if (mia === ultima) pintar([], caja.dataset.fallo);
      }
    };

    panel.addEventListener("input", () => { clearTimeout(espera); espera = setTimeout(pedir, 250); });
    msg.textContent = caja.dataset.ejemplo || "";
  });

  botones.forEach((b) => b.addEventListener("click", () => {
    botones.forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
    paneles.forEach((p) => p.classList.toggle("on", p.dataset.m === b.dataset.m));
  }));
  caja.classList.add("js");
})();
