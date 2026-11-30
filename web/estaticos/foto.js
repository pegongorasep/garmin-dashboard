/* Foto de perfil: escoger, acomodar dentro del círculo (arrastrar y zoom) y recortar en el teléfono.
   Lo que se sube es solo el recorte (512×512 JPEG, unas decenas de KB) y se guarda hasta enviar el formulario.
   La imagen se lee como data: (la CSP no deja blob:). Si el navegador no puede, queda el selector de archivo normal. */
(function () {
  const SALIDA = 512, CALIDAD = 0.85;
  const CIRCULO = 0.84;   // diámetro del círculo dentro del lienzo (igual que .recorte-circulo: inset 8%)
  const fila = document.getElementById("foto-fila"), dlg = document.getElementById("recorte");
  if (!fila || !dlg || !dlg.showModal || typeof DataTransfer !== "function") return;
  const destino = fila.querySelector('input[name="foto"]'), quitar = fila.querySelector('input[name="quitar_foto"]');
  try { destino.files = new DataTransfer().files; } catch (e) { return; }

  const vista = fila.querySelector(".foto-vista"), estado = fila.querySelector(".foto-estado");
  const elegir = fila.querySelector('[data-foto="elegir"]'), otra = fila.querySelector('[data-foto="otra"]');
  const original = vista.innerHTML, teniaFoto = !!vista.querySelector("img");
  const lienzo = dlg.querySelector("canvas"), ctx = lienzo.getContext("2d"), barra = dlg.querySelector('input[type="range"]');
  const picker = document.createElement("input");
  picker.type = "file"; picker.accept = destino.accept; picker.hidden = true;
  fila.appendChild(picker);
  let cambio = "";   // "" | "nueva" | "quitada"
  let img = null, cx = 0, cy = 0, zoom = 1, maximo = 4;

  function pinta() {
    const tieneFoto = cambio === "nueva" || (cambio === "" && teniaFoto);
    elegir.textContent = tieneFoto ? elegir.dataset.cambiar : elegir.dataset.subir;
    otra.textContent = cambio ? otra.dataset.deshacer : otra.dataset.quitar;
    otra.hidden = !cambio && !teniaFoto;
    estado.textContent = cambio === "nueva" ? fila.dataset.pendiente : cambio === "quitada" ? fila.dataset.quitada : "";
  }

  /* Lado, en pixeles de la imagen, de lo que cabe en el círculo; el centro nunca deja huecos. */
  const lado = () => Math.min(img.naturalWidth, img.naturalHeight) / zoom;
  function dibuja() {
    const l = lado(), mitad = l / 2;
    cx = Math.min(Math.max(cx, mitad), img.naturalWidth - mitad);
    cy = Math.min(Math.max(cy, mitad), img.naturalHeight - mitad);
    const p = lienzo.width, escala = (p * CIRCULO) / l;
    ctx.fillStyle = "white";   // fondo de las imágenes con transparencia
    ctx.clearRect(0, 0, p, p);
    const x = p / 2 - cx * escala, y = p / 2 - cy * escala, w = img.naturalWidth * escala, h = img.naturalHeight * escala;
    ctx.fillRect(x, y, w, h);
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(img, x, y, w, h);
  }
  function acerca(z) {
    zoom = Math.min(Math.max(z, 1), maximo);
    barra.value = zoom;
    dibuja();
  }
  /* dx, dy en pixeles de pantalla: la foto sigue al dedo. */
  function mueve(dx, dy) {
    const porPixel = lado() / (lienzo.getBoundingClientRect().width * CIRCULO);
    cx -= dx * porPixel; cy -= dy * porPixel;
    dibuja();
  }

  function abre(archivo) {
    const lector = new FileReader();
    const falla = () => { estado.textContent = fila.dataset.error; };
    lector.onerror = falla;
    lector.onload = () => {
      const nueva = new Image();
      nueva.onerror = falla;
      nueva.onload = () => {
        if (!nueva.naturalWidth || !nueva.naturalHeight) { falla(); return; }
        img = nueva; cx = img.naturalWidth / 2; cy = img.naturalHeight / 2;
        maximo = Math.min(Math.max(Math.min(img.naturalWidth, img.naturalHeight) / 128, 1), 4);   // sin pixelear de más
        barra.max = maximo; barra.disabled = maximo === 1;
        pinta();   // quita un error anterior
        dlg.showModal();
        acerca(1);
        lienzo.focus();
      };
      nueva.src = lector.result;
    };
    lector.readAsDataURL(archivo);
  }

  function usa() {
    const c = document.createElement("canvas"), l = lado();
    c.width = c.height = Math.max(1, Math.min(SALIDA, Math.round(l)));   // nunca se agranda
    const g = c.getContext("2d");
    g.fillStyle = "white"; g.fillRect(0, 0, c.width, c.height);
    g.imageSmoothingQuality = "high";
    g.drawImage(img, cx - l / 2, cy - l / 2, l, l, 0, 0, c.width, c.height);
    c.toBlob((blob) => {
      dlg.close();
      if (!blob) { estado.textContent = fila.dataset.error; return; }
      const dt = new DataTransfer();
      dt.items.add(new File([blob], "foto.jpg", { type: "image/jpeg" }));
      destino.files = dt.files;
      if (quitar) quitar.checked = false;
      const muestra = fila.querySelector(".foto-iniciales").content.firstElementChild.cloneNode(false);
      const foto = document.createElement("img");
      foto.src = c.toDataURL("image/jpeg", CALIDAD); foto.alt = "";
      muestra.appendChild(foto);
      vista.replaceChildren(muestra);
      cambio = "nueva"; pinta();
    }, "image/jpeg", CALIDAD);
  }

  elegir.addEventListener("click", () => { picker.value = ""; picker.click(); });
  picker.addEventListener("change", () => { if (picker.files[0]) abre(picker.files[0]); });
  otra.addEventListener("click", () => {
    destino.value = "";
    if (cambio) {   // deshacer: como estaba al abrir la página
      if (quitar) quitar.checked = false;
      vista.innerHTML = original; cambio = "";
    } else {
      if (quitar) quitar.checked = true;
      vista.replaceChildren(fila.querySelector(".foto-iniciales").content.cloneNode(true)); cambio = "quitada";
    }
    pinta();
    if (otra.hidden) elegir.focus();
  });

  dlg.querySelector('[data-recorte="cancelar"]').addEventListener("click", () => dlg.close());
  dlg.querySelector('[data-recorte="usar"]').addEventListener("click", usa);
  dlg.addEventListener("close", () => { dedos.clear(); elegir.focus(); });
  barra.addEventListener("input", () => acerca(Number(barra.value)));
  lienzo.addEventListener("wheel", (e) => { e.preventDefault(); acerca(zoom * Math.exp(-e.deltaY * 0.002)); }, { passive: false });
  lienzo.addEventListener("keydown", (e) => {
    const paso = { ArrowLeft: [-12, 0], ArrowRight: [12, 0], ArrowUp: [0, -12], ArrowDown: [0, 12] }[e.key];
    if (paso) mueve(paso[0], paso[1]);
    else if (e.key === "+" || e.key === "=") acerca(zoom * 1.1);
    else if (e.key === "-") acerca(zoom / 1.1);
    else return;
    e.preventDefault();
  });

  /* Un dedo (o el mouse) arrastra; dos dedos pellizcan y arrastran. */
  const dedos = new Map();
  const centroYAncho = () => {
    const [a, b] = [...dedos.values()];
    return b ? { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, d: Math.hypot(a.x - b.x, a.y - b.y) } : { x: a.x, y: a.y, d: 0 };
  };
  lienzo.addEventListener("pointerdown", (e) => {
    if (dedos.size >= 2) return;
    lienzo.setPointerCapture(e.pointerId);
    dedos.set(e.pointerId, { x: e.clientX, y: e.clientY });
  });
  lienzo.addEventListener("pointermove", (e) => {
    if (!dedos.has(e.pointerId)) return;
    const antes = centroYAncho();
    dedos.set(e.pointerId, { x: e.clientX, y: e.clientY });
    const ahora = centroYAncho();
    if (antes.d && ahora.d) acerca(zoom * (ahora.d / antes.d));
    mueve(ahora.x - antes.x, ahora.y - antes.y);
  });
  ["pointerup", "pointercancel", "lostpointercapture"].forEach((n) => lienzo.addEventListener(n, (e) => dedos.delete(e.pointerId)));

  fila.classList.add("lista");
  pinta();
})();
