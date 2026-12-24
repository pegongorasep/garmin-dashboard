(function () {   // solo muestra u oculta (el espacio se queda) y cambia la unidad; la lógica vive en el servidor
  var f = document.getElementById("act-form"), sel = f.elements.otro;
  function ver() {
    var r = f.querySelector('input[name="tipo"]:checked'), u = r ? r.dataset.unidad : "km";
    document.getElementById("act-otro").classList.toggle("atenuada", u !== "lista");   // always in view (no blank gap), dimmed when not chosen
    if (u === "lista") u = sel.selectedOptions[0].dataset.unidad;
    document.getElementById("act-dist").classList.toggle("oculta", u === "oculta");
    if (u !== "oculta") document.getElementById("act-unidad").textContent = u === "m" ? f.dataset.m : f.dataset.km;
  }
  sel.addEventListener("change", function () {   // picking from the «Otra» list picks «Otra…»
    var otra = f.querySelector('input[name="tipo"][value="otra"]');
    if (otra && !otra.checked) { otra.checked = true; otra.dispatchEvent(new Event("change", { bubbles: true })); }
  });
  // «¿Qué sesión fue?»: solo corridas; las opciones las calcula el servidor para esa fecha y esos minutos
  var ses = document.getElementById("act-sesion"), pedido = 0;
  function minutos() {
    var m = /^(?:(\d+):)?(\d{1,3}):(\d{1,2})$/.exec((f.elements.tiempo.value || "").trim());
    if (!m) return null;
    var partes = f.elements.tiempo.value.trim().split(":").map(Number);
    var s = partes.length === 3 ? partes[0] * 3600 + partes[1] * 60 + partes[2] : partes[0] * 60 + partes[1];
    return s / 60;
  }
  function sesiones() {
    var r = f.querySelector('input[name="tipo"]:checked');
    ses.classList.toggle("oculta", !r || r.value !== "correr");
    var s = f.elements.sesion, fecha = f.elements.fecha.value, m = minutos(), n = ++pedido;
    if (!s || !fecha || m === null) return;
    fetch(ses.dataset.url + "?fecha=" + encodeURIComponent(fecha) + "&minutos=" + encodeURIComponent(m), {credentials: "same-origin"})
      .then(function (x) { return x.ok ? x.json() : null; })
      .then(function (j) {
        if (!j || n !== pedido) return;
        var actual = s.value;
        s.textContent = "";
        var o = document.createElement("option"); o.value = ""; o.textContent = ses.dataset.auto; s.appendChild(o);
        j.sesiones.forEach(function (x) {
          var p = document.createElement("option"); p.value = x.id;
          p.textContent = x.nombre + " · " + ses.dataset.min.replace("%N", x.minutos); s.appendChild(p);
        });
        s.value = j.sesiones.some(function (x) { return x.id === actual; }) ? actual : "";
      })
      .catch(function () {});
  }
  f.addEventListener("change", function (e) { ver(); if (e.target.name !== "sesion") sesiones(); });
  f.elements.tiempo.addEventListener("input", sesiones);
  ver();
  sesiones();
})();
