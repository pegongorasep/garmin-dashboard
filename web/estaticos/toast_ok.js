// A save confirmation drawn by the server as a banner («Guardado») is shown as the app's own toast instead, at the bottom of the screen
// where it cannot be missed. Without JS the banner stays where it is.
(() => {
  const banner = document.querySelector(".aviso-fondo.ok[data-toast]");
  if (!banner) return;
  const toast = document.createElement("div");
  toast.className = "toast bien";
  toast.setAttribute("role", "status");
  toast.textContent = banner.textContent.trim();
  banner.remove();
  document.body.append(toast);
  setTimeout(() => toast.remove(), 4000);
})();
