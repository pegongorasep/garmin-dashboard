(function () {
  var fila = document.getElementById("fuentes-fila");
  var boton = document.querySelector('[name="f-reloj"]');
  if (!fila || !boton) return;
  if (!(window.AhiApp && window.AhiApp.conectarReloj)) return;   // plain browser or an older app: the row stays hidden
  fila.hidden = false;
  boton.addEventListener("click", function () {
    try { window.AhiApp.conectarReloj(); } catch (e) {}
  });
})();
