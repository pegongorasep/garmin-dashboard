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
  // First sign-up: while the handle is untouched, it follows the name typed (the server proposes a free one).
  const form = campo.form;
  const nombre = form && form.querySelector('input[name="nombre"]');
  const apellido = form && form.querySelector('input[name="apellido"]');
  let tocado = false;
  const sugerir = () => {
    if (tocado) return;
    const url = "/api/usuario/sugerir?n=" + encodeURIComponent(nombre.value) + "&a=" + encodeURIComponent(apellido.value);
    fetch(url, { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((datos) => {
        if (!datos || tocado || !datos.usuario) return;
        campo.value = datos.usuario;
        campo.dispatchEvent(new Event("input"));
      })
      .catch(() => {});
  };
  if (caja.dataset.sugerir && nombre && apellido) {
    nombre.addEventListener("change", sugerir);
    apellido.addEventListener("change", sugerir);
    campo.addEventListener("keydown", () => { tocado = true; });
    campo.addEventListener("input", (e) => { if (e.isTrusted) tocado = true; });   // paste, dictation or autofill fire no keydown; our own event is not trusted
  }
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
