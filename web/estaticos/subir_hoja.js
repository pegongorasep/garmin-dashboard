// Subir la hoja de InBody con tres botones (sacar foto, escoger de la galería, escoger archivo).
// Cada botón abre su propio selector; al elegir algo, solo ese archivo viaja y el formulario se envía.
// Sin JS queda el selector único de siempre (.subir-sin-js).
(function () {
  "use strict";
  document.querySelectorAll("[data-subir-hoja]").forEach(function (caja) {
    var form = caja.closest("form");
    var estado = caja.querySelector(".subir-hoja-estado");
    var campos = caja.querySelectorAll(".subir-con-js input[type=file]");
    caja.classList.add("lista");
    caja.querySelectorAll(".subir-sin-js input").forEach(function (c) { c.disabled = true; });   // no viaja vacío
    campos.forEach(function (c) { c.disabled = false; });
    caja.querySelectorAll("button[data-abre]").forEach(function (b) {
      b.addEventListener("click", function () { caja.querySelector("#" + b.dataset.abre).click(); });
    });
    campos.forEach(function (c) {
      c.addEventListener("change", function () {
        if (!c.files || !c.files.length) return;
        campos.forEach(function (o) { if (o !== c) o.disabled = true; });   // viaja solo el elegido
        if (estado) estado.textContent = estado.dataset.leyendo;
        caja.querySelectorAll("button[data-abre]").forEach(function (b) { b.disabled = true; });
        form.submit();
      });
    });
  });
  window.addEventListener("pageshow", function (e) {   // al volver atrás, todo otra vez a mano
    if (!e.persisted) return;
    document.querySelectorAll("[data-subir-hoja]").forEach(function (caja) {
      caja.querySelectorAll(".subir-con-js input[type=file]").forEach(function (c) { c.disabled = false; c.value = ""; });
      caja.querySelectorAll("button[data-abre]").forEach(function (b) { b.disabled = false; });
      var estado = caja.querySelector(".subir-hoja-estado");
      if (estado) estado.textContent = "";
    });
  });
})();
