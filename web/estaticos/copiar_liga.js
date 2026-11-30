// Ligas que se copian (invitación al grupo; en /admin, invitación nueva y entrada a cuentas de prueba). Al pedirla se copia sola; si el navegador
// no deja, queda el botón «Copiar». Cada caja [data-caja] tiene su liga en [data-liga] y su botón [data-copiar].
(function () {
  const liga = (de) => de.querySelector("[data-liga]").textContent.trim();

  function pintarBoton(caja, copiada) {
    const b = caja && caja.querySelector("[data-copiar]");
    if (!b) return;
    b.hidden = false;
    if (copiada) b.textContent = b.dataset.copiada;
  }
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-copiar]");
    const caja = b && b.closest("[data-caja]");
    if (!caja || !navigator.clipboard) return;
    navigator.clipboard.writeText(liga(caja)).then(() => pintarBoton(caja, true), () => {});
  });

  // El portapapeles solo se deja escribir durante el toque: se pide ya, con la liga como promesa, y solo se cambia su caja.
  // Sin recargar la página, tampoco se crea otra invitación al refrescar.
  document.addEventListener("submit", (e) => {
    const f = e.target;
    if (!f.matches("form[data-copiar-liga]") || !window.ClipboardItem || !(navigator.clipboard && navigator.clipboard.write)) return;
    const id = f.dataset.copiarLiga || "prueba-liga";
    if (!document.getElementById(id)) return;
    e.preventDefault();
    const nueva = fetch(f.action, { method: "POST", credentials: "same-origin", body: new URLSearchParams(new FormData(f)) })
      .then((r) => { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then((html) => {
        const c = new DOMParser().parseFromString(html, "text/html").getElementById(id);
        liga(c);   // sin liga (p. ej. se cerró la sesión): falla y se envía el formulario normal
        return c;
      });
    let copia;
    try {
      copia = navigator.clipboard.write([new ClipboardItem({ "text/plain": nueva.then((c) => new Blob([liga(c)], { type: "text/plain" })) })])
        .then(() => true, () => false);
    } catch (error) { copia = Promise.resolve(false); }
    nueva.then((c) => {
      document.getElementById(id).replaceWith(c);
      c.scrollIntoView({ block: "nearest" });
      return copia.then((ok) => pintarBoton(c, ok));
    }).catch(() => f.submit());
  });

  // Si la página ya llega con una liga (sin JS de por medio): se intenta copiar y, si no, está el botón.
  document.querySelectorAll("[data-caja]").forEach((caja) => {
    if (!caja.querySelector("[data-liga]")) return;
    pintarBoton(caja, false);
    if (navigator.clipboard) navigator.clipboard.writeText(liga(caja)).then(() => pintarBoton(caja, true), () => {});
  });
})();
