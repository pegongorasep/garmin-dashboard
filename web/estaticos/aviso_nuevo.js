/* El aviso de privacidad nuevo: modal que no se cierra sin aceptar (o salir). */
(function () {
  const d = document.getElementById("aviso-nuevo");
  if (!d || !d.showModal) return;
  d.close();
  d.showModal();
  d.addEventListener("cancel", (e) => e.preventDefault());   // Esc
  d.addEventListener("close", () => { if (!d.open) d.showModal(); });   // un segundo Esc cierra aunque se cancele
})();
