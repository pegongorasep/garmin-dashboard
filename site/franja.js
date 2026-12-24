/* Franja de sincronización: fija hasta arriba, sin cerrar, misma altura en todos los estados. Sin librerías.
   La lógica (textos, porcentaje, acción) la manda Python en GET /api/sync; aquí solo se pinta y se sondea.
   Expone window.Franja.empezar(tipo) y emite `franja:lista` (al terminar bien lo que se vio correr), `franja:estado` {viva} y
   `franja:mes` {n, total} (el historial pasó al mes siguiente: ya llegó el anterior).
   `Franja.crear({dentro, url, alEsconder})` arma otra igual dentro de un elemento (el admin sincronizando a otra persona en /admin):
   sondea y pide en `url`, no emite eventos y llama `alEsconder` cuando se quita. */
(function () {
  if (window.Franja || /^\/a\//.test(location.pathname)) return;   // un coach viendo a su atleta no sincroniza por él
  const script = document.currentScript;
  const CSRF = (script && script.dataset.campo) || "";
  const OK_MS = 4000, ERROR_MS = 10000, FALLOS_SEGUIDOS = 3;   // un error se ve 10 s (salvo «Falta tu historial», que sigue hasta reintentar)
  const TAU_CORRE = 100, TAU_GATEA = 5000;
  const quieto = () => window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  function crear(op = {}) {
    const url = op.url || "/api/sync", global = !op.dentro;
    // Dos modos, un solo componente: en la página del sitio (con `.encabezado .act`) el texto ocupa la ranura de «Actualizado hace…»
    // y una barra de 3 px absoluta pega al borde de abajo del encabezado; en las demás páginas, una franja fija que flota sin empujar nada.
    let flota = null, enc = null, pend = null, temporizador = null, ocultar = null, vistaViva = false, viva = false, ultimo = null, visible = false, enviando = false, generacion = 0;
    let tipoVivo = null, ultimoMes = null, fallos = 0;   // tipo del último estado vivo, último mes visto y sondeos fallidos seguidos

    // Avance fluido: Python manda `porcentaje` (donde va) y `tope` (donde empieza el paso siguiente). Entre avisos la barra gatea de forma
    // asintótica hacia el tope sin llegar; con un aviso nuevo corre a él en ~300 ms. Nunca retrocede; sin animación con la pestaña oculta.
    let mostrado = 0, base = 0, meta = 0, raf = 0, antes = 0, terminal = true, actual = null;

    function ancho() { if (actual) actual.relleno.style.width = mostrado.toFixed(2) + "%"; }
    function reiniciar() { cancelAnimationFrame(raf); raf = 0; mostrado = base = meta = 0; ancho(); }

    function cuadro(t) {
      raf = 0;
      if (document.hidden) return;
      const dt = Math.min(250, Math.max(0, t - (antes || t))); antes = t;
      if (mostrado < base - 0.2) mostrado += (base - mostrado) * (1 - Math.exp(-dt / TAU_CORRE));
      else if (mostrado < base) mostrado = base;
      else if (!terminal && meta > mostrado) mostrado = Math.min(meta - 0.5, mostrado + (meta - mostrado) * (1 - Math.exp(-dt / TAU_GATEA)));
      ancho();
      if (mostrado < base || (!terminal && meta - 0.5 > mostrado + 0.01)) raf = requestAnimationFrame(cuadro);
    }

    function avanzar(m, s, fin) {
      actual = m;
      const pct = Math.max(0, Math.min(100, s.porcentaje || 0));
      const tope = Math.max(pct, Math.min(100, s.tope == null ? pct : s.tope));
      if (!fin && terminal) reiniciar();   // empieza otra sincronización: la barra parte de 0
      terminal = fin;
      base = Math.max(base, pct); meta = fin ? base : Math.max(meta, tope);
      if (quieto()) { mostrado = Math.max(mostrado, base); ancho(); return; }
      if (!raf) { antes = 0; raf = requestAnimationFrame(cuadro); }
    }

    function armar(clase) {
      const mk = (tag, c) => { const n = document.createElement(tag); n.className = c; return n; };
      const texto = mk("span", "franja-t"), boton = mk("button", "franja-b"), enlace = mk("a", "franja-b"), relleno = mk("i", "");
      boton.type = "button"; boton.hidden = enlace.hidden = true;
      const fila = mk("div", "franja-fila"); fila.append(texto, boton, enlace);
      const barra = mk("div", "franja-barra"); barra.append(relleno);
      return { texto, boton, enlace, relleno, fila, barra };
    }

    function destino() {
      if (op.dentro) {   // dentro de un elemento: la misma franja, sin flotar
        if (!flota) {
          flota = armar();
          flota.raiz = document.createElement("div"); flota.raiz.className = "franja franja-dentro"; flota.raiz.hidden = true;
          flota.raiz.setAttribute("role", "status"); flota.raiz.setAttribute("aria-live", "polite");
          flota.raiz.append(flota.fila, flota.barra);
          op.dentro.append(flota.raiz);
        }
        return { m: flota, cab: null };
      }
      const act = document.querySelector(".encabezado .act");
      if (act) {
        if (!enc) {
          enc = armar();
          enc.raiz = document.createElement("span"); enc.raiz.className = "franja-enc"; enc.raiz.setAttribute("role", "status"); enc.raiz.setAttribute("aria-live", "polite");
          enc.raiz.append(enc.texto, enc.boton, enc.enlace);
          enc.barra.className = "franja-enc-barra";
        }
        const cab = act.closest(".encabezado");
        if (enc.raiz.parentNode !== act) act.append(enc.raiz);
        if (enc.barra.parentNode !== cab) cab.append(enc.barra);
        return { m: enc, cab };
      }
      if (document.getElementById("encabezado")) {   // página del sitio con el encabezado aún sin pintar: nada flota; se cuelga en `reponer`
        if (!pend) { pend = armar(); pend.raiz = document.createElement("span"); }
        return { m: pend, cab: null };
      }
      if (!flota) {
        flota = armar();
        flota.raiz = document.createElement("div"); flota.raiz.className = "franja"; flota.raiz.hidden = true;
        flota.raiz.setAttribute("role", "status"); flota.raiz.setAttribute("aria-live", "polite");
        flota.raiz.append(flota.fila, flota.barra);
        document.body.prepend(flota.raiz);
      }
      return { m: flota, cab: null };
    }

    function mostrar(si) {
      visible = si;
      const { m, cab } = destino();
      if (cab) cab.classList.toggle("sync-on", si); else if (m !== pend) m.raiz.hidden = !si;
      if (!si) { actual = m; reiniciar(); terminal = true; tipoVivo = ultimoMes = null; if (op.alEsconder) op.alEsconder(); }   // al esconderse, el ancho vuelve a 0 (sin animación) para la próxima vez
    }

    function reponer() { if (visible && ultimo) pintar(ultimo); }   // el sitio repinta el encabezado: la franja se vuelve a colgar

    function emitir(nombre, detalle) { if (global) window.dispatchEvent(new CustomEvent(nombre, { detail: detalle })); }

    function ponerViva(v) {
      if (viva !== v) { viva = v; emitir("franja:estado", { viva: v }); }
    }

    function pintar(s) {
      clearTimeout(ocultar); clearTimeout(temporizador); temporizador = null;
      ultimo = s;
      if (!s) { ponerViva(false); mostrar(false); return; }
      const { m } = destino();
      const termino = s.estado === "ok" || s.estado === "error";
      // Una sola pasada para todo el año: entre meses no llega un estado terminal, así que la barra no se reinicia;
      // solo cuando cambia el tipo (la comprobación de un día da paso al historial) vuelve a 0.
      if (!termino && tipoVivo && s.tipo && s.tipo !== tipoVivo) reiniciar();
      if (!termino && s.tipo) tipoVivo = s.tipo;
      if (s.mes && typeof s.mes.n === "number") {
        if (ultimoMes !== null && s.mes.n > ultimoMes) emitir("franja:mes", { n: s.mes.n, total: s.mes.total });
        ultimoMes = s.mes.n;
      }
      m.texto.textContent = s.texto || "";
      m.raiz.dataset.estado = s.estado;
      if (m.barra) m.barra.dataset.estado = s.estado;
      avanzar(m, s, termino);
      m.boton.hidden = m.enlace.hidden = true;
      if (s.estado === "error" && s.accion) {
        if (s.accion.url) { m.enlace.href = s.accion.url; m.enlace.textContent = s.accion.texto; m.enlace.hidden = false; }
        else if (s.accion.post) { m.boton.textContent = s.accion.texto; m.boton.onclick = () => empezar(s.accion.post.tipo); m.boton.hidden = false; }
      }
      if (!termino) {
        vistaViva = true; ponerViva(true); mostrar(true);
        temporizador = setTimeout(sondear, document.hidden ? 5000 : 2000);
        return;
      }
      ponerViva(false);
      if (s.estado === "ok") {
        const resta = OK_MS - (s.terminada_hace_s || 0) * 1000;
        if (resta <= 0) { mostrar(false); vistaViva = false; return; }
        mostrar(true);
        if (vistaViva) { vistaViva = false; emitir("franja:lista", { nuevas: s.nuevas }); }
        ocultar = setTimeout(() => mostrar(false), Math.min(resta, OK_MS));
        return;
      }
      vistaViva = false;
      if (s.tipo === "historial") { mostrar(true); return; }   // «Falta tu historial»: sigue mientras el servidor lo traiga, con [Reintentar]
      const resta = ERROR_MS - (s.terminada_hace_s || 0) * 1000;
      if (resta <= 0) { mostrar(false); return; }
      mostrar(true);
      ocultar = setTimeout(() => mostrar(false), Math.min(resta, ERROR_MS));
    }

    async function sondear() {
      const version = generacion;
      try {
        const r = await fetch(url, { cache: "no-store", credentials: "same-origin" });
        if (!r.ok) throw new Error("sync");
        const j = await r.json();
        fallos = 0;
        if (version === generacion && !enviando) pintar(j.sinc);
      } catch (e) {
        // Un tropiezo suelto de red o un 5xx no mata la franja: se sigue preguntando; solo al tercero seguido se pinta el error.
        if (version !== generacion || !viva || enviando) return;
        if (++fallos >= FALLOS_SEGUIDOS) { fallos = 0; pintar({ estado: "error", texto: script.dataset.fallo, porcentaje: 0 }); return; }
        clearTimeout(temporizador);
        temporizador = setTimeout(sondear, document.hidden ? 5000 : 2000);
      }
    }

    async function empezar(tipo) {
      if (enviando || viva) return;
      enviando = true;
      generacion++;
      pintar({ estado: "esperando", texto: script.dataset.solicitando, porcentaje: 0, tope: 5 });
      clearTimeout(temporizador);
      try {
        const r = await fetch(url, { method: "POST", credentials: "same-origin",
          headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: new URLSearchParams({ csrf: CSRF, tipo: tipo || "normal" }) });
        const j = await r.json().catch(() => ({}));
        if (global && r.status === 409 && j.url) {   // sin app: el sitio repinta el encabezado (que ya ofrece autorizar); sin sitio, se va a autorizar
          pintar(null);
          if (window.dispatchEvent(new CustomEvent("franja:sin_app", { cancelable: true, detail: { url: j.url } }))) location.href = j.url;
          return;
        }
        if (r.status === 429 || (!r.ok && j.texto)) { pintar({ estado: "error", texto: j.texto || "", porcentaje: 0, accion: null }); return; }
        if (r.ok && j.sinc) { vistaViva = true; pintar(j.sinc); return; }
        throw new Error("sync");
      } catch (e) {
        pintar({ estado: "error", texto: script.dataset.fallo, porcentaje: 0, terminada_hace_s: 0 });
      } finally { enviando = false; }
    }

    document.addEventListener("visibilitychange", () => { if (viva && !document.hidden) { clearTimeout(temporizador); sondear(); } });
    return { empezar, viva: () => viva, reponer, _pintar: pintar, sondear };
  }

  const pagina = crear();
  window.Franja = { empezar: pagina.empezar, viva: pagina.viva, reponer: pagina.reponer, _pintar: pagina._pintar, crear };
  const iniciar = () => { if (!(script && script.dataset.sinSesion)) pagina.sondear(); };   // no session: /api/sync would only answer 401
  if (document.body) iniciar(); else document.addEventListener("DOMContentLoaded", iniciar);
})();
