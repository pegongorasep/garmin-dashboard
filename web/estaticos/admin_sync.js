/* /admin: «Sincronizar» de cada persona. Abre debajo de su fila la misma franja de arriba (franja.js, Franja.crear),
   que sondea /admin/sync/<id>; cuando la franja se quita (unos segundos después de «Todo en orden»), la fila se cierra. */
(function () {
  "use strict";
  const franjas = {};
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-sync]");
    if (!b || !window.Franja || !window.Franja.crear) return;
    const id = b.getAttribute("data-sync");
    const fila = document.querySelector('[data-sync-fila="' + id + '"]');
    if (!fila) return;
    let f = franjas[id];
    if (!f) {
      f = franjas[id] = window.Franja.crear({
        dentro: fila.querySelector("[data-sync-caja]"),
        url: "/admin/sync/" + id,
        alEsconder: () => { fila.hidden = true; b.disabled = false; },
      });
    }
    if (f.viva()) return;
    fila.hidden = false;
    b.disabled = true;
    f.empezar("normal");
  });
})();
