/* Errores de JS de los teléfonos al log: escucha `error` y `unhandledrejection` de scripts de nuestro origen y los manda con
   sendBeacon a POST /api/error (la web escribe UN renglón saneado en Cloud Logging). Una vez por (archivo, línea, mensaje) por
   carga de página y a lo más 5. Nunca lanza. Primer script del <head> junto con pronto.js. */
(function () {
  "use strict";
  var MAX = 5, vistos = {}, enviados = 0;

  function nuestro(url) {
    try { return new URL(url, location.href).origin === location.origin; } catch (e) { return false; }
  }
  function nombre(url) {
    try { return new URL(url, location.href).pathname.split("/").pop().slice(0, 60); } catch (e) { return ""; }
  }
  function pantalla() {
    try { return (location.hash || "").replace(/^#/, "").split(/[/?]/)[0].slice(0, 20); } catch (e) { return ""; }
  }
  function entero(n) { return typeof n === "number" && isFinite(n) ? Math.max(0, Math.floor(n)) : 0; }

  function mandar(archivo, linea, columna, mensaje) {
    try {
      mensaje = String(mensaje == null ? "" : mensaje).slice(0, 300);
      var llave = archivo + "|" + linea + "|" + mensaje;
      if (vistos[llave] || enviados >= MAX) return;
      vistos[llave] = true;
      enviados++;
      var cuerpo = JSON.stringify({ archivo: archivo, linea: entero(linea), columna: entero(columna), pantalla: pantalla(), mensaje: mensaje });
      navigator.sendBeacon("/api/error", new Blob([cuerpo], { type: "application/json" }));
    } catch (e) { /* anotar nunca tumba nada */ }
  }

  window.addEventListener("error", function (ev) {
    try {
      if (!ev.filename || !nuestro(ev.filename)) return;
      mandar(nombre(ev.filename), ev.lineno, ev.colno, ev.message);
    } catch (e) { /* nada */ }
  });

  window.addEventListener("unhandledrejection", function (ev) {
    try {
      var r = ev.reason, pila = r && typeof r.stack === "string" ? r.stack : "";
      var m = /(https?:\/\/[^\s()]+?):(\d+):(\d+)/.exec(pila);
      if (!m || !nuestro(m[1])) return;
      mandar(nombre(m[1]), +m[2], +m[3], r && r.message ? r.message : r);
    } catch (e) { /* nada */ }
  });
})();
