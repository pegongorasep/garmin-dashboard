// Registra el service worker y, si sale una versión nueva con la app ya abierta, la ofrece (sin recargar solo). Lo cargan las páginas de la web y el sitio.
(function () {
  // Selector de idioma del pie: al cambiar envía el mismo formulario (sin JS queda el botón del <noscript>).
  document.addEventListener("change", (e) => {
    const sel = e.target;
    if (sel && sel.matches && sel.matches(".pie-idioma select") && sel.form) sel.form.requestSubmit ? sel.form.requestSubmit() : sel.form.submit();
  });
  const yo = document.currentScript;
  // Página sin sesión (lo dice el servidor con data-olvidar): borra las copias de data.json. Las borra la página misma (vale
  // aunque aún controle un service worker viejo) y avisa al worker para que no guarde las que vengan en camino.
  if (yo && yo.dataset.olvidar) {
    try {
      const sw = navigator.serviceWorker && navigator.serviceWorker.controller;
      if (sw) sw.postMessage("OLVIDAR");
      caches.keys().then((ks) => Promise.all(ks.map((k) => caches.open(k).then((c) => c.keys().then((rs) =>
        Promise.all(rs.filter((r) => new URL(r.url).pathname.endsWith("/data.json")).map((r) => c.delete(r)))))))).catch(() => {});
    } catch (_) {}   // sin Cache Storage no hay copia que borrar
    try { if (window.AhiApp && window.AhiApp.sesionCerrada) window.AhiApp.sesionCerrada(); } catch (_) {}   // dentro de la app nativa: vuelve a su pantalla de entrada
  }
  if (!("serviceWorker" in navigator)) return;
  const texto = yo && yo.dataset.texto, accion = yo && yo.dataset.accion;
  let pidio = false, recargando = false, linea = null;

  const cuerpo = yo && yo.dataset.cuerpo, luego = yo && yo.dataset.luego, haciendo = yo && yo.dataset.actualizando;
  let registro = null;   // el registro del service worker: su .waiting es siempre el worker vigente
  const descartados = new WeakSet();   // «Ahora no»: no se vuelve a mostrar en esta sesión de la página para ese mismo worker

  const cuerpoV = yo && yo.dataset.cuerpoV, accionV = yo && yo.dataset.accionV, buscando = yo && yo.dataset.buscando, alDia = yo && yo.dataset.alDia;
  const marca = () => document.querySelector("[data-version-app]");   // el número del pie: la versión de esta página
  const actual = () => { const m = marca(); return m ? (m.dataset.actual || (m.dataset.actual = m.textContent.trim())) : ""; };
  const llenar = (s, v) => s.replace(/\{(\w+)\}/g, (_, k) => v[k] || "");
  // A qué versión se pasaría: se lo pregunta al worker nuevo (responde su VERSION); sin respuesta en 1 s, el cuadro sale sin números.
  function versionDe(worker) {
    return new Promise((ok) => {
      const fin = setTimeout(() => ok(""), 1000);
      try {
        const canal = new MessageChannel();
        canal.port1.onmessage = (e) => { clearTimeout(fin); ok(typeof e.data === "string" ? e.data : ""); };
        worker.postMessage("VERSION", [canal.port2]);
      } catch (_) { clearTimeout(fin); ok(""); }
    });
  }
  let preguntando = false;
  function ofrecer(worker) {
    if (linea || preguntando || !texto || descartados.has(worker)) return;
    preguntando = true;
    versionDe(worker).then((nueva) => { preguntando = false; mostrar(worker, nueva); });
  }
  /** Removes the closed dialog once its leave transition ends (instant when nothing is running). */
  function retirar(d) {
    const corriendo = typeof d.getAnimations === "function" ? d.getAnimations() : [];
    if (!corriendo.length) { d.remove(); return; }
    Promise.allSettled(corriendo.map((a) => a.finished)).then(() => d.remove());
  }
  function mostrar(worker, nueva) {
    if (linea || descartados.has(worker)) return;
    const a = actual(), con = !!(a && nueva && a !== nueva && cuerpoV && accionV);
    const d = document.createElement("dialog");
    d.className = "dialogo dialogo-version";
    d.setAttribute("aria-labelledby", "dv-titulo"); d.setAttribute("aria-describedby", "dv-cuerpo");
    const t = document.createElement("h3"); t.className = "dl-t"; t.id = "dv-titulo"; t.textContent = texto;
    const p = document.createElement("p"); p.id = "dv-cuerpo"; p.className = "dv-cuerpo"; p.textContent = con ? llenar(cuerpoV, { a, b: nueva }) : (cuerpo || "");
    const si = document.createElement("button"); si.type = "button"; si.className = "boton"; si.textContent = con ? llenar(accionV, { a, b: nueva }) : accion;
    const no = document.createElement("button"); no.type = "button"; no.className = "boton texto"; no.textContent = luego || "";
    const fila = document.createElement("div"); fila.className = "dv-botones"; fila.append(no, si);
    d.append(t, p, fila);
    si.addEventListener("click", () => {
      pidio = true; si.disabled = true; no.disabled = true;
      if (haciendo) si.textContent = haciendo;
      // Al worker que espera AHORA (el capturado pudo quedar redundante si salió otra versión); si no hay, al capturado.
      const vigente = (registro && registro.waiting) || worker;
      try { vigente.postMessage("SKIP_WAITING"); } catch (_) {}
      // Si el cambio de controlador no llega en 3 s, recarga igual (una sola vez).
      setTimeout(recargar, 3000);
    });
    // «Ahora no», Esc (evento close) o tocar afuera: cierra y no vuelve a salir para este worker en esta página.
    const soltar = () => { if (!pidio) descartados.add(worker); if (linea === d) linea = null; retirar(d); };   // idempotente
    no.addEventListener("click", () => { d.close(); soltar(); });
    d.addEventListener("click", (e) => { if (e.target === d) { d.close(); soltar(); } });
    d.addEventListener("close", soltar);
    linea = d;
    document.body.appendChild(d);
    if (d.showModal) d.showModal(); else d.setAttribute("open", "");
    si.focus();   // showModal ya atrapa el foco dentro del diálogo
  }

  // Recién abierta o refrescada, la página ya trae lo último (el service worker pide primero a la red): la versión nueva se
  // activa en silencio. Solo a la app que ya estaba abierta y a la que se regresa se le ofrece actualizar.
  let volvio = false;
  function llego(worker) {
    if (volvio) return ofrecer(worker);
    try { worker.postMessage("SKIP_WAITING"); } catch (_) {}
  }

  // Solo recarga si la persona pidió actualizar (así la primera instalación, que también "toma el control", no recarga) y una sola vez.
  function recargar() {
    if (!pidio || recargando) return;
    recargando = true;
    location.reload();
  }
  navigator.serviceWorker.addEventListener("controllerchange", recargar);

  // El número del pie: al tocarlo busca una versión nueva; si la hay la ofrece, si no dice «Estás al día».
  document.addEventListener("click", (e) => {
    const b = e.target && e.target.closest && e.target.closest("[data-version-app]");
    if (!b || !registro) return;
    const v = actual();
    volvio = true;   // pedido a mano: se ofrece el cuadro, no se activa en silencio
    b.textContent = buscando || v;
    const volver = (ms) => setTimeout(() => { b.textContent = v; }, ms);
    if (registro.waiting) { descartados.delete(registro.waiting); b.textContent = v; return ofrecer(registro.waiting); }
    registro.update().catch(() => {}).then(() => setTimeout(() => {
      if (registro.waiting) { b.textContent = v; return ofrecer(registro.waiting); }
      if (registro.installing) { b.textContent = v; return; }   // al terminar de instalar, el aviso sale solo
      b.textContent = alDia || v; volver(2500);
    }, 400));
  });

  navigator.serviceWorker.register("/sw.js").then((reg) => {
    registro = reg;
    const hayPrevio = () => !!navigator.serviceWorker.controller;   // sin controlador previo = primera instalación: no se avisa nada
    if (reg.waiting && hayPrevio()) llego(reg.waiting);
    reg.addEventListener("updatefound", () => {
      const nuevo = reg.installing;
      if (!nuevo) return;
      nuevo.addEventListener("statechange", () => { if (nuevo.state === "installed" && hayPrevio()) llego(nuevo); });
    });
    // iOS casi nunca revisa solo: al volver a la app, preguntar.
    document.addEventListener("visibilitychange", () => { if (!document.hidden) { volvio = true; reg.update().catch(() => {}); } });
  }).catch(() => {});
})();
