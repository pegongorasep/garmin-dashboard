// Subir la hoja de InBody con tres botones (sacar foto, escoger de la galería, escoger archivo).
// Cada botón abre su propio selector; al elegir algo, solo ese archivo viaja y el formulario se envía.
// Sin JS queda el selector único de siempre (.subir-sin-js).
(function () {
  "use strict";
  var MAX_WAIT_MS = 90000;   // the server gives up on a reading after 45 s
  document.querySelectorAll("[data-subir-hoja]").forEach(function (caja) {
    var form = caja.closest("form");
    var estado = caja.querySelector(".subir-hoja-estado");
    var campos = caja.querySelectorAll(".subir-con-js input[type=file]");
    var espera = form.querySelector(".subir-espera");
    if (espera) document.body.appendChild(espera);   // fuera de la tarjeta: tapa toda la pantalla
    caja.classList.add("lista");
    caja.querySelectorAll(".subir-sin-js input").forEach(function (c) { c.disabled = true; });   // no viaja vacío
    campos.forEach(function (c) { c.disabled = false; });
    caja.querySelectorAll("button[data-abre]").forEach(function (b) {
      b.addEventListener("click", function () { caja.querySelector("#" + b.dataset.abre).click(); });
    });
    campos.forEach(function (c) {
      c.addEventListener("change", function () {
        if (!c.files || !c.files.length) return;
        if (navigator.onLine === false) {   // nothing would be sent: say so instead of waiting forever
          c.value = "";
          if (estado) estado.textContent = estado.dataset.sinRed;
          return;
        }
        campos.forEach(function (o) { if (o !== c) o.disabled = true; });   // viaja solo el elegido
        if (estado) estado.textContent = estado.dataset.leyendo;
        caja.querySelectorAll("button[data-abre]").forEach(function (b) { b.disabled = true; });
        if (espera) espera.hidden = false;
        setTimeout(function () { form.submit(); }, 50);   // un respiro para que el teléfono pinte la espera
        setTimeout(function () {   // still here: the answer never came
          if (espera) espera.hidden = true;
          campos.forEach(function (o) { o.disabled = false; o.value = ""; });
          caja.querySelectorAll("button[data-abre]").forEach(function (b) { b.disabled = false; });
          if (estado) estado.textContent = estado.dataset.tardo;
        }, MAX_WAIT_MS);
      });
    });
  });
  window.addEventListener("pageshow", function (e) {   // al volver atrás, todo otra vez a mano
    if (!e.persisted) return;
    document.querySelectorAll(".subir-espera").forEach(function (n) { n.hidden = true; });
    document.querySelectorAll("[data-subir-hoja]").forEach(function (caja) {
      caja.querySelectorAll(".subir-con-js input[type=file]").forEach(function (c) { c.disabled = false; c.value = ""; });
      caja.querySelectorAll("button[data-abre]").forEach(function (b) { b.disabled = false; });
      var estado = caja.querySelector(".subir-hoja-estado");
      if (estado) estado.textContent = "";
    });
  });
})();
