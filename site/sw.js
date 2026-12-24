/* Service worker mínimo: datos, textos y código primero de la red y, sin red, la última copia; fuentes e íconos, primero la copia.
   La copia de data.json se borra al salir, al borrar la cuenta, al entrar y cuando la sesión ya no vale (`olvidar`).
   Nunca responde un POST (los de entrar y salir solo los mira), ni toca archivos con `?v=`
   (los guarda el navegador) ni /api, /oauth, /mcp, /admin, ni las páginas (llevan datos de la sesión). Sube VERSION con cada cambio del sitio: así la app que ya estaba abierta ofrece actualizar. */
const VERSION = "v394";
const ESTATICOS = ["/dibujo-github.svg", "/i18n/es.json", "/i18n/en.json", "/fuentes/Lexend-latin.woff2", "/icono-192.png", "/icono-512.png", "/icono-aviso.png", "/logo.svg", "/logo-carga.svg", "/logo-suelto.svg", "/logo-carga-suelto.svg"];   // solo lo que no lleva versión
const PROHIBIDO = /^\/(api|oauth|mcp|admin)(\/|$)/;
const FIJOS = /^\/(fuentes\/|icono-)/;
// Peticiones que cierran o abren una sesión (todas por POST, salvo la vuelta de Google).
const CAMBIA_SESION = /^\/(salir|privacidad\/mis-datos\/borrar|entrar\/codigo|entrar\/liga\/[^/]+|entrar\/google\/vuelta)$/;
let borrados = 0;   // sube con cada borrado: un data.json pedido antes ya no se guarda
// Borra todas las copias de data.json (la propia y las del coach).
function olvidar() {
  borrados++;
  return caches.keys().then((ks) => Promise.all(ks.map((k) => caches.open(k).then((c) => c.keys().then((rs) =>
    Promise.all(rs.filter((x) => new URL(x.url).pathname.endsWith("/data.json")).map((x) => c.delete(x))))))));
}

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => Promise.allSettled(ESTATICOS.map((u) => c.add(u)))).then(() => { /* sin skipWaiting aquí: la versión nueva espera el aviso de la página (actualizar.js) */ }));
});
self.addEventListener("message", (e) => {
  if (e.data === "SKIP_WAITING") self.skipWaiting();
  if (e.data === "VERSION" && e.ports && e.ports[0]) e.ports[0].postMessage(VERSION);   // la página pregunta a qué versión se pasaría (actualizar.js)
  if (e.data === "OLVIDAR") e.waitUntil(olvidar().catch(() => {}));   // lo manda una página sin sesión (actualizar.js)
});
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
  const op = { body: cuerpo, icon: "/icono-192.png", badge: "/icono-aviso.png", data: { url, tipo: typeof d.tipo === "string" ? d.tipo.slice(0, 20) : "" } };
  if (typeof d.tag === "string" && d.tag) op.tag = d.tag.slice(0, 60);
  if (/^chat-\d{1,10}$/.test(op.tag || "")) op.renotify = true;   // una sola notificación por grupo, pero vibra y suena con cada mensaje
  const tareas = [self.registration.showNotification(titulo, op)];   // Chrome exige mostrarla siempre
  const chat = /^chat-(\d{1,10})$/.exec(op.tag || "");
  if (chat) {   // con la app abierta, la página pide los mensajes nuevos de inmediato
    tareas.push(self.clients.matchAll({ type: "window", includeUncontrolled: true })
      .then((ws) => ws.forEach((w) => w.postMessage({ tipo: "chat", grupo: chat[1] }))).catch(() => null));
  }
  e.waitUntil(Promise.all(tareas));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const tipo = e.notification.data && e.notification.data.tipo;
  if (typeof tipo === "string" && /^[a-z]{1,20}$/.test(tipo)) {   // contar el toque (solo el tipo; sin esperar ni fallar)
    try { fetch("/api/uso", { method: "POST", body: JSON.stringify({ e: "push:" + tipo }), keepalive: true, credentials: "same-origin" }).catch(() => {}); } catch (err) { /* nada */ }
  }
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
  if (url.origin === location.origin && CAMBIA_SESION.test(url.pathname) && (r.method === "POST" || url.pathname === "/entrar/google/vuelta")) {
    e.waitUntil(olvidar().catch(() => {}));
    return;   // sin respondWith: la petición sigue tal cual al servidor
  }
  if (r.method !== "GET" || url.origin !== location.origin || PROHIBIDO.test(url.pathname)) return;
  if (url.searchParams.has("v")) return;   // archivo con versión: lo guarda solo el caché del navegador (no se baja dos veces)
  const dato = url.pathname.endsWith("/data.json") || /\/i18n\/\w+\.json$/.test(url.pathname);
  if (!dato && !ESTATICOS.includes(url.pathname)) return;
  if (FIJOS.test(url.pathname)) {   // fuentes e íconos casi no cambian: primero la copia
    e.respondWith(caches.match(r).then((hit) => hit || fetch(r)));
    return;
  }
  // Datos, textos y código: red primero (al abrir o refrescar llega lo último); sin red, la última copia.
  const esData = url.pathname.endsWith("/data.json");
  const antes = borrados;
  e.respondWith(fetch(r).then((resp) => {
    if (resp.ok) {
      const copia = resp.clone();
      const vieja = () => esData && antes !== borrados;   // se borró mientras llegaba o se guardaba
      caches.open(VERSION).then((c) => vieja() ? null : c.put(r, copia).then(() => vieja() ? c.delete(r) : null));
    } else if (esData && resp.status === 401) return olvidar().catch(() => {}).then(() => resp);   // la sesión ya no vale
    else if (esData && (resp.status === 403 || resp.status === 404)) return caches.open(VERSION).then((c) => c.delete(r)).catch(() => {}).then(() => resp);   // ya no puede verlo
    else if (!url.pathname.endsWith("/data.json") && resp.status >= 500) return caches.match(r).then((hit) => hit || resp);   // el servidor falla (p. ej. al desplegar): sirve la copia
    return resp;
  }).catch(() => caches.match(r, esData ? { cacheName: VERSION } : {})));
});
