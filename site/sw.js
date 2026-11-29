/* Service worker mínimo: datos, textos y código primero de la red y, sin red, la última copia; fuentes e íconos, primero la copia.
   Nunca toca POST ni /api, /oauth, /mcp, /admin, ni las páginas (llevan datos de la sesión). Sube VERSION con cada cambio del
   sitio: así la app que ya estaba abierta ofrece actualizar. */
const VERSION = "v103";
const ESTATICOS = ["/tokens.css", "/componentes.css", "/styles.css", "/base.js", "/app.js", "/charts.js", "/iconos.js",
  "/componentes.js", "/arte.js", "/celebraciones.js", "/celebra_hoy.js", "/actualizar.js", "/vista_comun.js", "/vista_plan.js", "/vista_progreso.js", "/vista_grupo.js", "/vistas.js", "/tema.js", "/franja.js", "/dibujo-github.svg", "/i18n/es.json", "/i18n/en.json", "/fuentes/Lexend-latin.woff2", "/icono-192.png", "/icono-512.png"];
const PROHIBIDO = /^\/(api|oauth|mcp|admin)(\/|$)/;
const FIJOS = /^\/(fuentes\/|icono-)/;

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => Promise.allSettled(ESTATICOS.map((u) => c.add(u)))).then(() => { /* sin skipWaiting aquí: la versión nueva espera el aviso de la página (actualizar.js) */ }));
});
self.addEventListener("message", (e) => { if (e.data === "SKIP_WAITING") self.skipWaiting(); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
// Notificaciones (web push). Siempre se muestra algo: un aviso que no se muestra hace que el navegador retire el permiso.
const PROPIA = /^\/(?!\/)[^\\\s]*$/;
self.addEventListener("push", (e) => {
  let d = null;
  try { d = e.data ? e.data.json() : null; } catch (_) { d = null; }
  if (!d || typeof d !== "object") d = {};
  const en = /^en/i.test(self.navigator.language || "");
  const titulo = typeof d.titulo === "string" && d.titulo ? d.titulo.slice(0, 100) : "Ah\u00ed la Llevas";
  const cuerpo = typeof d.cuerpo === "string" && d.titulo ? d.cuerpo.slice(0, 300) : (en ? "You have news" : "Tienes novedades");
  const url = typeof d.url === "string" && d.url.length <= 200 && PROPIA.test(d.url) ? d.url : "/";
  const op = { body: cuerpo, icon: "/icono-192.png", badge: "/icono-192.png", data: { url } };
  if (typeof d.tag === "string" && d.tag) op.tag = d.tag.slice(0, 60);
  e.waitUntil(self.registration.showNotification(titulo, op));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const dato = e.notification.data && e.notification.data.url;
  const url = typeof dato === "string" && dato.length <= 200 && PROPIA.test(dato) ? dato : "/";   // solo rutas propias
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((ws) => {
    const w = ws.find((c) => c.url && new URL(c.url).origin === self.location.origin);
    if (w) return w.focus().then(() => (w.navigate ? w.navigate(url) : null)).catch(() => null);
    return self.clients.openWindow(url);
  }));
});
self.addEventListener("fetch", (e) => {
  const r = e.request;
  const url = new URL(r.url);
  if (r.method !== "GET" || url.origin !== location.origin || PROHIBIDO.test(url.pathname)) return;
  const dato = url.pathname.endsWith("/data.json") || /\/i18n\/\w+\.json$/.test(url.pathname);
  if (!dato && !ESTATICOS.includes(url.pathname)) return;
  if (FIJOS.test(url.pathname)) {   // fuentes e íconos casi no cambian: primero la copia
    e.respondWith(caches.match(r).then((hit) => hit || fetch(r)));
    return;
  }
  // Datos, textos y código: red primero (al abrir o refrescar llega lo último); sin red, la última copia.
  e.respondWith(fetch(r).then((resp) => {
    if (resp.ok) { const copia = resp.clone(); caches.open(VERSION).then((c) => c.put(r, copia)); }
    else if (!url.pathname.endsWith("/data.json") && resp.status >= 500) return caches.match(r).then((hit) => hit || resp);   // el servidor falla (p. ej. al desplegar): sirve la copia
    return resp;
  }).catch(() => caches.match(r)));
});
