// Anotar caminata: la fecha de «Otro día» solo se ve con ese botón; su lugar se queda reservado (no mueve nada).
(function () {
  "use strict";
  var f = document.getElementById("cam-fecha");
  if (!f) { return; }
  function poner() {
    var r = document.querySelector('input[name="dia"]:checked');
    f.classList.toggle("oculta", !r || r.value !== "otro");
  }
  document.querySelectorAll('input[name="dia"]').forEach(function (r) { r.addEventListener("change", poner); });
  poner();
})();
