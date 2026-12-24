// Confirmación antes de una acción que borra: el diálogo del sitio (<dialog class="dialogo">, como DS.dialogo), nunca el cuadro nativo del navegador.
// Los textos de los botones vienen del <script> (data-si, data-no, data-titulo) para que salgan en el idioma de la persona.
(function () {
  "use strict";
  var script = document.currentScript;
  var textos = { si: script.dataset.si, no: script.dataset.no, titulo: script.dataset.titulo };

  function boton(texto, clase, alPulsar) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = clase;
    b.textContent = texto;
    b.addEventListener("click", alPulsar);
    return b;
  }

  function preguntar(mensaje, siAcepta) {
    var dialogo = document.createElement("dialog");
    dialogo.className = "dialogo";
    dialogo.setAttribute("aria-labelledby", "conf-t");
    var titulo = document.createElement("h3");
    titulo.id = "conf-t";
    titulo.className = "dl-t";
    titulo.textContent = textos.titulo;
    var cuerpo = document.createElement("p");
    cuerpo.textContent = mensaje;
    var acciones = document.createElement("div");
    acciones.className = "acciones";
    acciones.append(
      boton(textos.si, "boton", function () { dialogo.close(); siAcepta(); }),
      boton(textos.no, "boton sec", function () { dialogo.close(); })
    );
    dialogo.append(titulo, cuerpo, acciones);
    dialogo.addEventListener("click", function (e) { if (e.target === dialogo) { dialogo.close(); } });
    dialogo.addEventListener("close", function () { dialogo.remove(); });
    document.body.appendChild(dialogo);
    dialogo.showModal();
  }

  document.querySelectorAll("form[data-confirmar]").forEach(function (f) {
    f.addEventListener("submit", function (e) {
      if (f.dataset.confirmado) { return; }
      e.preventDefault();
      preguntar(f.dataset.confirmar, function () { f.dataset.confirmado = "1"; f.requestSubmit(); });
    });
  });
})();
