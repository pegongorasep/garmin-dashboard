// Un solo envío por formulario (data-un-envio): el segundo submit se cancela y el botón queda
// desactivado hasta que llegue la página siguiente. Se reactiva al volver atrás (pageshow) o a los 10 s.
(function () {
  "use strict";
  function botones(f) { return f.querySelectorAll('button[type="submit"], button:not([type]), input[type="submit"]'); }
  function reactivar(f) {
    delete f.dataset.enviando;
    botones(f).forEach(function (b) { b.disabled = false; });
  }
  document.querySelectorAll("form[data-un-envio]").forEach(function (f) {
    f.addEventListener("submit", function (e) {
      if (f.dataset.enviando) { e.preventDefault(); return; }
      f.dataset.enviando = "1";
      // desactivar después del submit: un botón desactivado antes no manda su valor
      setTimeout(function () { botones(f).forEach(function (b) { b.disabled = true; }); }, 0);
      setTimeout(function () { reactivar(f); }, 10000);
    });
  });
  window.addEventListener("pageshow", function () {
    document.querySelectorAll("form[data-un-envio]").forEach(reactivar);
  });
})();
