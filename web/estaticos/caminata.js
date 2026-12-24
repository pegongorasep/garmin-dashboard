// Anotar caminata: la fecha de «Otro día» se ve siempre (atenuada si no está elegido) y tocarla elige «Otro día»; así no queda un hueco en blanco
// y la altura no cambia. La línea «Tú caminaste X km» sigue lo que se escribe en los kilómetros y no se ve mientras no hay nada escrito.
(function () {
  "use strict";
  var f = document.getElementById("cam-fecha");
  var km = document.querySelector('input[name="km"]');
  var aviso = document.getElementById("cam-aviso");
  var rechazado = aviso && aviso.dataset.rechazado ? km.value : null;   // the server refused this distance: the line does not repeat it
  function poner() {
    var r = document.querySelector('input[name="dia"]:checked');
    if (f) { f.classList.toggle("oculta", !r || r.value !== "otro"); }
  }
  function ejemplo() {
    if (!aviso || !km) { return; }
    var escrito = km.value.trim().replace(",", ".");
    var valido = /^\d+(\.\d+)?$/.test(escrito) && Number(escrito) > 0 && km.value !== rechazado;
    aviso.textContent = aviso.dataset.plantilla.replace("{km}", valido ? escrito : aviso.dataset.ejemplo);
    aviso.style.visibility = valido ? "visible" : "hidden";   // nothing typed: no made-up distance (the slot keeps its height)
  }
  document.querySelectorAll('input[name="dia"]').forEach(function (r) { r.addEventListener("change", poner); });
  var fecha = f && f.querySelector("input");
  if (fecha) {
    fecha.addEventListener("change", function () {
      var otro = document.querySelector('input[name="dia"][value="otro"]');
      if (otro) { otro.checked = true; poner(); }
    });
  }
  if (km) { km.addEventListener("input", ejemplo); }
  poner();
  ejemplo();
})();
