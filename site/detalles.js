/* Open/close height animation for native <details> in browsers without `interpolate-size` (Safari / WKWebView). Where the CSS can
   animate it (componentes.css, "Motion (P2)") this does nothing. One shared helper for the app and the server-rendered pages.
   The duration and the curve come from the motion tokens (--dur-normal, --ease-suave). `.act-mas` stays instant. */
(function () {
  var estados = new WeakMap();

  function sinMovimiento() {
    return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  function interpolaPorCss() {
    return typeof CSS !== "undefined" && CSS.supports && CSS.supports("interpolate-size", "allow-keywords");
  }

  function token(nombre, respaldo) {
    var valor = getComputedStyle(document.documentElement).getPropertyValue(nombre).trim();
    return valor || respaldo;
  }

  function duracion() {
    var texto = token("--dur-normal", "");
    var numero = parseFloat(texto);
    if (!numero) return 0;
    return /ms$/.test(texto) ? numero : numero * 1000;
  }

  /** The height the details has with `open` set to `abierto`, measured without painting in between. */
  function altoCon(detalles, abierto) {
    var estaba = detalles.open;
    detalles.open = abierto;
    var alto = detalles.getBoundingClientRect().height;
    detalles.open = estaba;
    return alto;
  }

  function limpiar(detalles) {
    detalles.style.height = "";
    detalles.style.overflow = "";
    detalles.style.boxSizing = "";
  }

  /** Animates from the current height to the open or closed one. A tap in the middle reverses from where it is. */
  function animar(detalles, abrir) {
    var previo = estados.get(detalles);
    var desde = detalles.getBoundingClientRect().height;
    if (previo) previo.animacion.cancel();
    var hasta = altoCon(detalles, abrir);
    detalles.open = true;
    detalles.style.overflow = "hidden";
    detalles.style.boxSizing = "border-box";
    var opciones = { duration: duracion(), easing: token("--ease-suave", "ease") };
    var animacion = detalles.animate({ height: [desde + "px", hasta + "px"] }, opciones);
    estados.set(detalles, { animacion: animacion, abriendo: abrir });
    var terminar = function () {
      if (estados.get(detalles) && estados.get(detalles).animacion !== animacion) return;
      estados.delete(detalles);
      limpiar(detalles);
      detalles.open = abrir;
    };
    animacion.onfinish = terminar;
    animacion.oncancel = function () {
      if (estados.get(detalles) && estados.get(detalles).animacion === animacion) { estados.delete(detalles); limpiar(detalles); }
    };
  }

  function alTocar(evento) {
    var objetivo = evento.target;
    var resumen = objetivo && objetivo.closest ? objetivo.closest("summary") : null;
    var detalles = resumen ? resumen.parentElement : null;
    if (!detalles || detalles.tagName !== "DETAILS" || detalles.firstElementChild !== resumen) return;
    var interactivo = objetivo.closest("a, button, input, select, textarea, label, [role=button]");
    // a button or link inside the summary does its own thing (it must not toggle)
    if (interactivo && interactivo !== resumen && resumen.contains(interactivo)) return;
    if (detalles.classList.contains("act-mas") || sinMovimiento() || interpolaPorCss() || !detalles.animate) return;
    evento.preventDefault();
    var previo = estados.get(detalles);
    var abrir = previo ? !previo.abriendo : !detalles.open;
    animar(detalles, abrir);
  }

  document.addEventListener("click", alTocar, true);
})();
