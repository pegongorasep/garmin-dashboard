/* /perfil: live «available / taken / invalid» check of the @username while typing (GET /api/usuario/disponible).
   Without JS the server still validates on save. The status line has a reserved height (no layout jump). */
(function () {
  const caja = document.getElementById("usuario-campo");
  const campo = caja && caja.querySelector('input[name="usuario"]');
  if (!campo) return;
  const estado = caja.querySelector(".usuario-estado");
  const TEXTO = { ok: caja.dataset.disponible, tomado: caja.dataset.tomado, invalido: caja.dataset.invalido, igual: caja.dataset.igual };
  let espera = null, ultimo = 0;
  const poner = (e) => { estado.textContent = TEXTO[e] || ""; estado.dataset.estado = e || ""; };
  campo.addEventListener("input", () => {
    clearTimeout(espera);
    if (!campo.value.trim()) return poner("");
    espera = setTimeout(async () => {
      const n = ++ultimo;
      try {
        const r = await fetch("/api/usuario/disponible?u=" + encodeURIComponent(campo.value), { credentials: "same-origin" });
        if (!r.ok || n !== ultimo) return;
        poner((await r.json()).estado);
      } catch (e) { poner(""); }
    }, 300);
  });
})();
