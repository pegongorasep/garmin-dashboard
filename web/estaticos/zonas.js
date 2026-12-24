// «Mis zonas»: pinta la vista previa que calcula Python (GET .../previa). Sin JS el formulario sigue sirviendo (guardar recarga).
(() => {
  const form = document.getElementById("zonas-form");
  if (!form || !window.fetch) return;
  const nota = document.getElementById("zonas-nota");
  const vacia = form.dataset.vacia || "";
  let espera = null, ultima = 0;

  const consulta = () => {
    const q = new URLSearchParams();
    const metodo = form.querySelector('input[name="metodo"]:checked');
    q.set("metodo", metodo ? metodo.value : "");
    // Solo se leen los campos del panel del método elegido (los otros paneles repiten nombres, como fc_max)
    const panel = metodo ? form.querySelector(`.zonas-panel[data-m="${metodo.value}"]`) : null;
    if (panel) panel.querySelectorAll("input").forEach((i) => q.set(i.name, i.value));
    return q;
  };

  const pintar = (r) => {
    ["Z1", "Z2", "Z3", "Z4", "Z5"].forEach((z, i) => {
      const td = form.querySelector(`[data-zona="${z}"]`);
      const f = (r.zonas || [])[i];
      if (td) td.textContent = f ? `${f.piso}–${f.techo}` : "—";
    });
    nota.textContent = (r.zonas || []).length ? r.nota : vacia;
  };

  const pedir = async () => {
    const mia = ++ultima;
    try {
      const resp = await fetch(`${form.dataset.previa}?${consulta()}`, { headers: { Accept: "application/json" } });
      if (!resp.ok || mia !== ultima) return;   // una respuesta vieja no pisa a una más nueva
      const r = await resp.json();
      if (mia === ultima) pintar(r);
    } catch (e) { /* sin red: la vista previa se queda como está */ }
  };

  const luego = () => { clearTimeout(espera); espera = setTimeout(pedir, 250); };

  // Max and resting HR live in two forms (the top «pulso» form and the method panels below): one value, kept equal while typing.
  const copias = { fc_max: ["fc_max", "fc_max_m"], fc_reposo: ["fc_reposo"] };
  const sincronizar = (origen) => {
    const nombre = origen.name === "fc_max_m" ? "fc_max" : origen.name;
    (copias[nombre] || []).forEach((destino) => {
      document.querySelectorAll(`input[name="${destino}"]`).forEach((i) => { if (i !== origen) i.value = origen.value; });
    });
  };
  const arriba = document.getElementById("fc-form");
  if (arriba) arriba.addEventListener("input", (e) => { sincronizar(e.target); luego(); });
  form.addEventListener("input", (e) => { sincronizar(e.target); luego(); });
  form.addEventListener("change", luego);
})();
