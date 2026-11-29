(function () {   // /notificaciones: el interruptor de la cuenta y cómo va ESTE dispositivo (site/notif.js); lo que se manda lo decide el servidor
  var raiz = document.getElementById("notif-app");
  if (!raiz) return;
  var yo = document.currentScript;
  var cuenta = { estado: raiz.dataset.estado, clave: raiz.dataset.clave, csrf: yo.dataset.csrf };
  var casilla = document.getElementById("notif-encendidas"), linea = document.getElementById("notif-estado"), boton = document.getElementById("notif-aqui");
  var toque = false, revisando = true, fallo = false;

  function pintar() {
    var a = NOTIF.aparato(), si = casilla.checked, falta = a === "sin_permiso" || (a === "permitido" && toque);
    var texto = fallo ? "error" : !si ? "apagadas" : a === "iphone" ? "iphone" : a === "no_soporta" ? "nosoporta" : a === "bloqueado" ? "bloqueado"
      : falta ? "falta" : revisando ? "cargando" : "aqui";
    linea.textContent = raiz.dataset[texto];
    boton.hidden = !(si && falta);
  }
  function revisar() {
    revisando = true;
    pintar();
    return NOTIF.sincronizar(cuenta).then(function (r) { toque = r === "toque"; revisando = false; pintar(); });
  }
  /* Encender (con el interruptor o con el botón): pide permiso y suscribe este dispositivo; si aquí no se puede, la cuenta queda
     encendida igual (llega a los demás). Apagar: solo la cuenta. */
  function cambiar(si) {
    casilla.disabled = boton.disabled = true;
    fallo = false;
    var a = NOTIF.aparato(), hecho;
    if (si && (a === "sin_permiso" || a === "permitido")) {
      hecho = NOTIF.activar(cuenta).then(function (r) {
        toque = false;
        if (r !== "lista") return NOTIF.poner(cuenta, true);
      }, function () {
        return NOTIF.poner(cuenta, true).then(function () { toque = true; fallo = true; });
      });
    } else hecho = NOTIF.poner(cuenta, si);
    hecho.then(function () { cuenta.estado = si ? "encendidas" : "apagadas"; revisando = false; },
      function () { fallo = true; casilla.checked = cuenta.estado === "encendidas"; })
      .then(function () { casilla.disabled = boton.disabled = false; pintar(); });
  }

  casilla.addEventListener("change", function () { cambiar(casilla.checked); });
  boton.addEventListener("click", function () { cambiar(true); });
  revisar();
})();
