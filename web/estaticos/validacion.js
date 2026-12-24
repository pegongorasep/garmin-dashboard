// Native form validation bubbles follow the browser language, not the page language. This gives the required fields of any
// server-rendered form a message in the page language (texts come from the script tag: data-vacio, data-casilla, data-correo).
(function () {
  "use strict";
  var script = document.currentScript;
  var TEXTO = {
    vacio: (script && script.dataset.vacio) || "Please fill out this field.",
    casilla: (script && script.dataset.casilla) || "Please check this box.",
    correo: (script && script.dataset.correo) || "Please enter a valid email address.",
  };
  function mensaje(campo) {
    var v = campo.validity;
    if (v.valueMissing) return campo.type === "checkbox" ? TEXTO.casilla : TEXTO.vacio;
    if (v.typeMismatch && campo.type === "email") return TEXTO.correo;
    return "";
  }
  document.addEventListener("invalid", function (e) {
    var campo = e.target;
    campo.setCustomValidity("");   // measure the browser's own verdict, not our previous message
    var texto = mensaje(campo);
    if (texto) campo.setCustomValidity(texto);
  }, true);
  function limpiar(e) {
    if (e.target && e.target.setCustomValidity) e.target.setCustomValidity("");
  }
  document.addEventListener("input", limpiar, true);
  document.addEventListener("change", limpiar, true);
})();
