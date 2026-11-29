(function () {   // activar o quitar los avisos en ESTE dispositivo; lo que se manda y a quién lo decide el servidor
  var raiz = document.getElementById("notif-app");
  if (!raiz) return;
  var yo = document.currentScript, csrf = yo.dataset.csrf, clave = raiz.dataset.clave;
  function $(id) { return document.getElementById(id); }
  function mostrar(id, si) { $(id).hidden = !si; }
  function aBytes(b64) {
    var s = (b64 + "====".slice(b64.length % 4)).replace(/-/g, "+").replace(/_/g, "/"), r = atob(s), a = new Uint8Array(r.length);
    for (var i = 0; i < r.length; i++) a[i] = r.charCodeAt(i);
    return a;
  }
  function igual(buf, a) {
    if (!buf) return false;
    var b = new Uint8Array(buf);
    if (b.length !== a.length) return false;
    for (var i = 0; i < a.length; i++) if (b[i] !== a[i]) return false;
    return true;
  }
  function post(url, campos) {
    campos.csrf = csrf;
    return fetch(url, { method: "POST", headers: { Accept: "application/json" }, body: new URLSearchParams(campos) });
  }
  function estado(texto) { $("notif-estado").textContent = texto; }
  function falla() { mostrar("notif-error", true); mostrar("notif-activar", true); }

  var iphone = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);   // el iPad se presenta como Mac
  var soporta = "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
  if (!soporta) {
    estado("");
    mostrar(iphone ? "notif-iphone" : "notif-nosoporta", true);
    return;
  }
  var registro = null;

  function refrescar() {
    mostrar("notif-error", false);
    mostrar("notif-bloqueado", Notification.permission === "denied");
    if (Notification.permission === "denied") { estado(yo.dataset.inactiva); mostrar("notif-activar", false); mostrar("notif-desactivar", false); return Promise.resolve(); }
    return registro.pushManager.getSubscription().then(function (sub) {
      if (!sub || !igual(sub.options && sub.options.applicationServerKey, aBytes(clave))) {   // sin suscripción o con otra llave pública: hay que volver a suscribir
        estado(yo.dataset.inactiva); mostrar("notif-activar", true); mostrar("notif-desactivar", false); return;
      }
      return post("/notificaciones/estado", { endpoint: sub.endpoint }).then(function (r) { return r.json(); }).then(function (d) {
        estado(d.activa ? yo.dataset.activa : yo.dataset.inactiva);
        mostrar("notif-activar", !d.activa); mostrar("notif-desactivar", !!d.activa);
      });
    });
  }

  function activar() {
    $("notif-activar").disabled = true;
    mostrar("notif-error", false);
    Notification.requestPermission().then(function (p) {   // solo después de un toque
      if (p !== "granted") return;
      return registro.pushManager.getSubscription().then(function (sub) {
        if (sub && !igual(sub.options && sub.options.applicationServerKey, aBytes(clave))) return sub.unsubscribe().then(function () { return null; });
        return sub;
      }).then(function (sub) {
        return sub || registro.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: aBytes(clave) });
      }).then(function (sub) {
        var k = sub.toJSON().keys || {};
        return post("/notificaciones/suscribir", { endpoint: sub.endpoint, p256dh: k.p256dh || "", auth: k.auth || "" }).then(function (r) { if (!r.ok) throw new Error("x"); });
      });
    }).catch(falla).then(function () { $("notif-activar").disabled = false; return refrescar(); }).catch(falla);
  }

  function desactivar() {
    $("notif-desactivar").disabled = true;
    registro.pushManager.getSubscription().then(function (sub) {
      if (!sub) return;
      return post("/notificaciones/baja", { endpoint: sub.endpoint }).then(function () { return sub.unsubscribe(); });
    }).catch(falla).then(function () { $("notif-desactivar").disabled = false; return refrescar(); }).catch(falla);
  }

  $("notif-activar").addEventListener("click", activar);
  $("notif-desactivar").addEventListener("click", desactivar);
  navigator.serviceWorker.register("/sw.js").then(function () { return navigator.serviceWorker.ready; }).then(function (reg) {
    registro = reg;
    return refrescar();
  }).catch(falla);
})();
