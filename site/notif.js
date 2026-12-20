/* Notificaciones en ESTE navegador (R5). El interruptor es de la cuenta y lo decide el servidor; aquí solo se mira qué puede
   este aparato, se mantiene su suscripción y se pide el permiso tras un toque. Lo usan Hoy (app.js, vistas.js) y /notificaciones.
   `cuenta` = { estado: "sin_elegir" | "encendidas" | "apagadas", clave: llave pública VAPID, csrf }. */
const NOTIF = (function () {
  const iphone = () => /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);   // el iPad se presenta como Mac
  const instalada = () => navigator.standalone === true || !!(window.matchMedia && window.matchMedia("(display-mode: standalone)").matches);
  const soporta = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;

  /** Qué puede este aparato: "iphone" (iPhone o iPad sin instalar) | "no_soporta" | "bloqueado" | "sin_permiso" | "permitido". */
  function aparato() {
    try {
      if (!soporta()) return iphone() && !instalada() ? "iphone" : "no_soporta";
      return window.Notification.permission === "denied" ? "bloqueado" : window.Notification.permission === "granted" ? "permitido" : "sin_permiso";
    } catch (e) { return "no_soporta"; }
  }

  /** Qué tarjeta toca en Hoy: "invitar" | "aqui" («Actívalas en este dispositivo») | "iphone" (cómo instalar) | null.
   *  `toque`: hay permiso, pero el navegador no dejó suscribirse sin que la persona toque algo. */
  function tarjeta(estado, toque) {
    if (!estado || estado === "apagadas") return null;
    const a = aparato();
    if (a === "iphone") return "iphone";
    if (estado === "encendidas") return a === "sin_permiso" || (a === "permitido" && toque) ? "aqui" : null;
    return a === "sin_permiso" ? "invitar" : null;
  }

  function aBytes(b64) {
    const s = (b64 + "=".repeat((4 - (b64.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/"), r = atob(s), a = new Uint8Array(r.length);
    for (let i = 0; i < r.length; i++) a[i] = r.charCodeAt(i);
    return a;
  }
  function igual(buf, a) {
    if (!buf) return false;
    const b = new Uint8Array(buf);
    return b.length === a.length && a.every((x, i) => b[i] === x);
  }

  async function post(url, csrf, campos) {
    const rojo = typeof fetchRed === "function";   // base.js is not loaded on the /notificaciones page
    const r = await (rojo ? fetchRed : fetch)(url, { method: "POST", headers: { Accept: "application/json" }, body: new URLSearchParams({ ...campos, csrf }) });
    if (!r.ok) throw rojo ? await falloHttp(r) : new Error(`${url}: ${r.status}`);
    return r.json();
  }

  let pedido = null;   // el registro del service worker, pedido una vez: así tras el toque ya está listo
  function registro() {
    if (!pedido) {
      pedido = navigator.serviceWorker.register("/sw.js").then(() => navigator.serviceWorker.ready);
      pedido.catch(() => { pedido = null; });
    }
    return pedido;
  }

  /** La suscripción de este navegador con nuestra llave: la reusa o la crea (con otra llave pública hay que volver a suscribir). */
  async function suscripcion(reg, clave) {
    let sub = await reg.pushManager.getSubscription();
    if (sub && !igual(sub.options && sub.options.applicationServerKey, aBytes(clave))) { await sub.unsubscribe(); sub = null; }
    return sub || reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: aBytes(clave) });
  }

  function guardar(sub, csrf, auto) {
    const k = sub.toJSON().keys || {};
    return post("/notificaciones/suscribir", csrf, { endpoint: sub.endpoint, p256dh: k.p256dh || "", auth: k.auth || "", ...(auto ? { auto: "1" } : {}) });
  }

  /** Al abrir la app, sin tocar nada. Encendidas y con permiso: reusa o crea la suscripción y la manda (repara la que quedó con una
   *  sesión vencida o se borró). Sin encender: si el navegador trae una suscripción (quizá de otra cuenta), el servidor la libera.
   *  Resuelve "lista" (recibe aquí) | "toque" (encendidas, pero suscribirse pide un toque) | null. Nunca rechaza. */
  async function sincronizar(cuenta) {
    try {
      if (!cuenta || !cuenta.csrf || !soporta()) return null;
      const reg = await registro();
      if (cuenta.estado !== "encendidas") {
        const vieja = await reg.pushManager.getSubscription();
        if (vieja) await guardar(vieja, cuenta.csrf, true);
        return null;
      }
      if (window.Notification.permission !== "granted") return null;
      let sub;
      try { sub = await suscripcion(reg, cuenta.clave); } catch (e) { return "toque"; }
      return (await guardar(sub, cuenta.csrf, true)).activa ? "lista" : null;
    } catch (e) { return null; }   // sin red o sin sesión: se intenta la próxima vez que abra
  }

  /** Tras un toque: pide el permiso (lo primero, dentro del toque), suscribe y guarda; eso enciende la cuenta.
   *  Resuelve "lista" o "sin_permiso"; rechaza si no se pudo suscribir o guardar. */
  async function activar(cuenta) {
    if (await window.Notification.requestPermission() !== "granted") return "sin_permiso";
    const sub = await suscripcion(await registro(), cuenta.clave);
    await guardar(sub, cuenta.csrf, false);
    return "lista";
  }

  /** El interruptor de la cuenta (no toca ninguna suscripción). */
  const poner = (cuenta, si) => post("/notificaciones/cuenta", cuenta.csrf, { encendidas: si ? "1" : "0" });

  return { aparato, tarjeta, sincronizar, activar, poner };
})();
