// /admin, cuentas de prueba: la liga de entrada se copia sola al pedirla; si el navegador no deja, queda el botón «Copiar».
(function () {
  const caja = () => document.getElementById("prueba-liga");
  const liga = (de) => de.querySelector("[data-liga]").textContent.trim();

  function pintarBoton(copiada) {
    const b = caja().querySelector("[data-copiar]");
    if (!b) return;
    b.hidden = false;
    if (copiada) b.textContent = b.dataset.copiada;
  }
  document.addEventListener("click", (e) => {
    if (!e.target.closest("[data-copiar]") || !navigator.clipboard) return;
    navigator.clipboard.writeText(liga(caja())).then(() => pintarBoton(true), () => {});
  });

  // El portapapeles solo se deja escribir durante el toque: se pide ya, con la liga como promesa, y solo se cambia su caja.
  document.addEventListener("submit", (e) => {
    const f = e.target;
    if (!f.matches("form[data-copiar-liga]") || !window.ClipboardItem || !(navigator.clipboard && navigator.clipboard.write)) return;
    e.preventDefault();
    const nueva = fetch(f.action, { method: "POST", credentials: "same-origin", body: new URLSearchParams(new FormData(f)) })
      .then((r) => { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then((html) => {
        const c = new DOMParser().parseFromString(html, "text/html").getElementById("prueba-liga");
        liga(c);   // sin liga (p. ej. se cerró la sesión): falla y se envía el formulario normal
        return c;
      });
    let copia;
    try {
      copia = navigator.clipboard.write([new ClipboardItem({ "text/plain": nueva.then((c) => new Blob([liga(c)], { type: "text/plain" })) })])
        .then(() => true, () => false);
    } catch (error) { copia = Promise.resolve(false); }
    nueva.then((c) => {
      caja().replaceWith(c);
      c.scrollIntoView({ block: "nearest" });
      return copia.then(pintarBoton);
    }).catch(() => f.submit());
  });

  // Al crear una cuenta la página ya llega con su liga: se intenta copiar y, si no, está el botón.
  if (caja() && caja().querySelector("[data-liga]")) {
    pintarBoton(false);
    if (navigator.clipboard) navigator.clipboard.writeText(liga(caja())).then(() => pintarBoton(true), () => {});
  }
})();
