/* Uso de la app: cuenta, con sendBeacon a POST /api/uso, que se abrió (`abrir`, y `app` si está instalada) y a qué pantalla se entró
   (`p:<pantalla>`, una vez por pantalla por carga de página). Solo contadores por día; sin hora ni contenido. Nunca lanza.
   Aprende y Ajustes son páginas del servidor y se cuentan allá. Otras vistas llaman `window.usoPantalla("chat")`. */
(function () {
  "use strict";
  var vistos = {};

  function mandar(e) {
    try {
      if (vistos[e]) return;
      vistos[e] = true;
      if (typeof navigator === "undefined" || typeof navigator.sendBeacon !== "function") return;
      navigator.sendBeacon("/api/uso", new Blob([JSON.stringify({ e: e })], { type: "application/json" }));
    } catch (err) { /* contar nunca tumba nada */ }
  }

  function instalada() {
    try { return !!((window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) || navigator.standalone); } catch (e) { return false; }
  }

  function deHash() {
    try {
      var h = (location.hash || "").replace(/^#/, "").split("?")[0].split("/");
      var n = h[0], sub = h[1];
      var simple = typeof sencillo === "function" ? sencillo() : false;
      if (n === "") return simple ? "viaje" : "hoy";
      if (n === "progreso") return sub === "viaje" ? "viaje" : "progreso";
      if (n === "juntos" || n === "grupo") return "grupo";
      if (n === "hoy" || n === "plan" || n === "viaje" || n === "monito") return n;
    } catch (e) { /* nada */ }
    return "";
  }

  window.usoPantalla = function (p) { mandar("p:" + p); };
  mandar("abrir");
  if (instalada()) mandar("app");
  function ahora() { var p = deHash(); if (p) mandar("p:" + p); }
  window.addEventListener("hashchange", ahora);
  window.addEventListener("load", function () { setTimeout(ahora, 0); });
  // La app instalada casi nunca se recarga: al volver a primer plano tras 30 min o más oculta cuenta otra apertura y deja contar otra vez cada pantalla.
  var ocultaDesde = 0;
  try {
    document.addEventListener("visibilitychange", function () {
      try {
        if (document.visibilityState === "hidden") { ocultaDesde = Date.now(); return; }
        if (document.visibilityState !== "visible" || !ocultaDesde || Date.now() - ocultaDesde < 30 * 60 * 1000) return;
        ocultaDesde = 0;
        vistos = {};
        mandar("abrir");
        if (instalada()) mandar("app");
        ahora();
      } catch (err) { /* nada */ }
    });
  } catch (err) { /* sin document */ }
})();
