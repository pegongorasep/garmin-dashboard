// Every POST form on a server-rendered page (loaded by base.html): on submit the buttons are disabled (no repeat taps), the pressed button
// shows a spinner (class `en-espera`: same size, same weight, no layout jump) and, if the browser is offline, the submit is cancelled with an inline
// message. Buttons come back on pageshow (back button / bfcache) and, if the next page never arrives, after a timeout with a message.
// Opt out with data-sin-envio on the form. Texts come from the script tag (data-offline, data-timeout).
(function () {
  "use strict";
  var script = document.currentScript;
  var TEXTO = {
    offline: (script && script.dataset.offline) || "No internet connection.",
    timeout: (script && script.dataset.timeout) || "It took too long to respond. Try again.",
  };
  var LIMITE_MS = 25000, LIMITE_ARCHIVO_MS = 120000;

  function botones(f) { return f.querySelectorAll('button[type="submit"], button:not([type]), input[type="submit"]'); }
  function aviso(f) {
    var p = f.querySelector(".error-envio");
    if (!p) { p = document.createElement("p"); p.className = "error-envio"; p.setAttribute("role", "alert"); f.append(p); }
    return p;
  }
  function limpiarAviso(f) { var p = f.querySelector(".error-envio"); if (p) p.remove(); }
  function reactivar(f) {
    delete f.dataset.enviando;
    clearTimeout(f._limite);
    botones(f).forEach(function (b) { b.disabled = false; b.classList.remove("en-espera"); b.removeAttribute("aria-busy"); });
  }
  function aplica(f) {
    return f.method === "post" && !f.hasAttribute("data-sin-envio") && !f.closest("dialog[data-sin-envio]");
  }
  document.addEventListener("submit", function (e) {
    var f = e.target;
    if (!f || f.tagName !== "FORM" || !aplica(f)) return;
    if (f.dataset.enviando) { e.preventDefault(); return; }
    limpiarAviso(f);
    if (navigator.onLine === false) { e.preventDefault(); aviso(f).textContent = TEXTO.offline; return; }
    var pulsado = e.submitter || null;
    // Wait one tick: another handler (a confirm dialog) may cancel the submit. A disabled button before the submit would not send its value.
    setTimeout(function () {
      if (e.defaultPrevented) return;
      f.dataset.enviando = "1";
      botones(f).forEach(function (b) { b.disabled = true; });
      var el = pulsado || botones(f)[0];
      if (el && el.tagName === "BUTTON") { el.classList.add("en-espera"); el.setAttribute("aria-busy", "true"); }
      var archivo = f.querySelector('input[type="file"]');
      f._limite = setTimeout(function () {
        if (document.visibilityState === "hidden") { reactivar(f); return; }   // a download or an app switch: nothing to report
        reactivar(f);
        aviso(f).textContent = navigator.onLine === false ? TEXTO.offline : TEXTO.timeout;
      }, archivo ? LIMITE_ARCHIVO_MS : LIMITE_MS);
    }, 0);
  });
  window.addEventListener("pageshow", function () {
    document.querySelectorAll("form[data-enviando]").forEach(reactivar);
  });
})();
