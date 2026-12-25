// «Mi monito» (#monito y #monito/<zona>; docs/PLAN_VESTUARIO.md 6): la figura grande con lo que llevas puesto, la cuenta («7 de 16») y la lista de todas las
// cosas de la zona en el orden de la ruta. Python lo decide todo (`GET /api/monito`: estado de cada cosa, fechas, textos); aquí solo se pinta. Se pide al abrir
// la pantalla (vista_progreso.js, `cargarMonito`) junto con vestuario.js y corredor.js. Muestra aprobada: docs/muestras/mi_monito.html.
// Altura fija: el renglón de la frase mide siempre lo mismo y su ranura de botones (Ponértela / Quitártela, V5) está reservada (`.mm-acc`).
// Premios de la zona (docs/PLAN_BAILES.md B4): el renglón «Baile» (3 niveles; tocar uno libre lo elige y lo baila una vez con bailes.js) y, si ya ganó la mascota,
// la tarjeta «Elige tu compañero» (altura fija, para siempre) o la mascota (mascotas.js) junto al monito. Python decide estados y textos; aquí solo se pinta.
const MONITO = (() => {
  const sinMovimiento = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const CANDADO = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>';

  async function pedir(zona) {
    const r = await fetch(`/api/monito${zona ? `?zona=${encodeURIComponent(zona)}` : ""}`, { credentials: "same-origin", headers: { Accept: "application/json" } });
    if (!r.ok) throw new Error(String(r.status));
    return r.json();
  }

  async function enviar(ruta, campos) {   // POST de un premio (baile / mascota); devuelve la respuesta nueva de /api/monito
    const r = await fetchRed(ruta, { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
      body: new URLSearchParams({ csrf: ($("app") && $("app").dataset.csrf) || "", ...campos }) });
    if (!r.ok) throw await falloHttp(r);
    return r.json();
  }
  const SVG = (tag, at = {}, padre) => { const n = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const k in at) n.setAttribute(k, at[k]); if (padre) padre.appendChild(n); return n; };
  // Dónde se para la figura grande y su mascota en la escena (viewBox -50..50): la bici va a la derecha, caminada; las demás, a la izquierda.
  const LUGAR = { bici: { fig: -18, pet: 22 }, iguana: { fig: 16, pet: -14 } }, LUGAR_X = { fig: 14, pet: -24 };

  async function poner(zona, ranura, cosa) {   // POST de Ponértela / Quitártela (cosa vacía = quitar); devuelve la respuesta nueva de /api/monito
    const r = await fetchRed("/api/monito/poner", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
      body: new URLSearchParams({ csrf: ($("app") && $("app").dataset.csrf) || "", zona, ranura, cosa }) });
    if (!r.ok) throw await falloHttp(r);
    return r.json();
  }

  /** Pinta la pantalla de `d` (la respuesta de la API) dentro de `raiz`. `op` = { volver (hash), vigente() }. `elegida` = la cosa que sigue resaltada al repintar (sin animar la entrada). */
  function pinta(raiz, d, op, elegida) {
    let sel = null, anim = 0, bailando = 0, fig = null, pet = null, cancelaBaile = null, mascLoop = 0, eligeLoop = 0;
    const quieto = sinMovimiento();
    const vive = () => raiz.isConnected && op.vigente();
    const atras = DS.boton(T("sitio.monito.volver"), { variante: "texto", chico: true, onclick: () => { location.hash = op.volver || "#"; } });
    if (!d.zona) {   // sin nada ganado ni viaje: un estado vacío
      raiz.replaceChildren(h("div", { class: "ancha" }, atras), DS.estadoVacio({ icono: null, titulo: T("sitio.monito.vacio"), texto: T("sitio.monito.vacio_x") }));
      return;
    }
    const escena = document.createElementNS("http://www.w3.org/2000/svg", "svg"), chico = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    escena.setAttribute("viewBox", "-50 -90 100 96"); escena.setAttribute("class", "mm-escena"); escena.setAttribute("role", "img");
    chico.setAttribute("viewBox", "-30 -80 60 86"); chico.setAttribute("class", "mm-chico"); chico.setAttribute("aria-hidden", "true");
    const cuenta = h("b", { class: "mm-cuenta-n" + (d.completo ? " oro" : "") }, d.cuenta), completo = h("small", {}, d.completo ? T("sitio.monito.completo") : "");
    const frase = h("p", { class: "mm-frase-txt" }, T("sitio.monito.toca"));
    const lista = h("div", { class: "mm-lista" });
    const acc = h("div", { class: "mm-acc" });   // el lugar reservado de Ponértela / Quitártela
    const quien = { foto: d.foto || null, reloj: !!d.reloj, viste: d.viste };
    const hayMascotas = typeof MASCOTAS !== "undefined", mascotaId = d.mascota && d.mascota.elegida, nombreMascota = (id) => ((d.mascota && d.mascota.opciones.find((o) => o.id === id)) || {}).nombre || "";
    const lugar = hayMascotas && mascotaId && MASCOTAS.LISTA[mascotaId] ? (LUGAR[mascotaId] || LUGAR_X) : null, X0 = lugar ? lugar.fig : 0;

    const chips = h("div", { class: "mm-chips", role: "tablist", "aria-label": T("sitio.monito.zonas") },
      d.zonas.map((z) => h("button", { type: "button", role: "tab", "aria-selected": z.id === d.zona ? "true" : "false", "data-zona": z.id, onclick: () => cambiar(z.id) }, z.nombre)));
    async function cambiar(z) {
      if (z === d.zona) return;
      try {
        const nuevo = await pedir(z);
        if (!vive()) return;
        detener();
        history.replaceState(null, "", `#monito/${z}`);
        pinta(raiz, nuevo, op);
      } catch (e) { /* sin red: se queda como estaba */ }
    }
    // `conservaElige`: the figure restarts (drawing it, tapping it, a dance) but the pet chooser keeps playing; if it were cancelled
    // here the two pets would stay forever as they are first drawn (head on the ground, body floating above it)
    function detener(conservaElige) {
      cancelAnimationFrame(anim); clearInterval(bailando); cancelAnimationFrame(mascLoop);
      if (!conservaElige) cancelAnimationFrame(eligeLoop);
      if (cancelaBaile) { cancelaBaile(); cancelaBaile = null; if (pet) pet.paso(performance.now(), "quieto"); }
    }

    function figura(entra) {
      detener(true);
      escena.replaceChildren(); chico.replaceChildren();
      CORREDOR.horizonte(escena);   // the neutral horizon behind the figure
      escena.setAttribute("aria-label", `${d.lleva}. ${lugar ? T("sitio.monito.mascota_tuya", { nombre: nombreMascota(mascotaId) }) + ". " : ""}${T("sitio.monito.baila")}`);
      pet = lugar ? MASCOTAS.dibujar(escena, mascotaId, { x: lugar.pet, y: 0 }) : null;   // detrás de la figura
      if (pet) pet.paso(0, "quieto");
      fig = CORREDOR.figura(escena, quien);
      const m = CORREDOR.monito(chico, quien); m.coloca(0, 0, 1, 1); m.pose("quieto");   // el monito chico (tamaño real) refleja lo puesto
      if (quieto || !entra) { fig.coloca(X0, 0, 1, 1); fig.pose("quieto"); return; }
      const t0 = performance.now();
      const tic = (t) => {
        if (!vive()) return;
        const k = Math.min(1, (t - t0) / 1100);
        fig.coloca(X0 - 100 * (1 - k) * (1 - k), 0, 1, 1);
        if (k < 1) { fig.pose("corre", (t - t0) / 95); anim = requestAnimationFrame(tic); } else fig.pose("quieto");
      };
      anim = requestAnimationFrame(tic);
    }
    function baila() {   // tocar la figura: baila un ratito
      if (quieto || !fig) return;
      detener(true);
      let n = 0;
      bailando = setInterval(() => {
        if (!vive()) { detener(); return; }
        n++; fig.pose(n % 2 ? "festeja" : "gana", n * 0.9); fig.coloca(X0, n % 2 ? -3 : 0, 1, 1);
        if (n > 8) { detener(); fig.coloca(X0, 0, 1, 1); fig.pose("quieto"); }
      }, 220);
    }
    function brilla(id) {   // esa cosa brilla en la figura
      escena.querySelectorAll(".mm-brilla").forEach((n) => n.classList.remove("mm-brilla"));
      escena.querySelectorAll(`[data-pieza="${id}"]`).forEach((n) => { void n.getBoundingClientRect(); n.classList.add("mm-brilla"); });
    }
    function toca(x, fila) {
      sel = x.id;
      lista.querySelectorAll(".mm-fila").forEach((f) => f.setAttribute("aria-pressed", f === fila ? "true" : "false"));
      frase.textContent = x.estado === "candado" ? frases([x.gana, x.falta]) : x.dato;
      if (x.estado === "puesta") brilla(x.id);
      acc.replaceChildren();
      lista.querySelectorAll(".mm-aqui").forEach((n) => n.remove());   // the action lives on the tapped row, never far from it
      lista.querySelectorAll(".mm-par.con-accion").forEach((n) => n.classList.remove("con-accion"));
      if (x.estado === "candado" || x.mejora_de) return;   // por ganar: sin botón; una mejora siempre sigue a su base
      const aviso = h("span", { class: "mm-aviso", role: "alert" });
      const boton = DS.boton(T(x.estado === "puesta" ? "sitio.monito.quitar" : "sitio.monito.poner"), { chico: true, variante: x.estado === "puesta" ? "sec" : undefined, onclick: async () => {
        boton.disabled = true; boton.classList.add("en-espera"); aviso.textContent = "";
        try {
          const nuevo = await poner(d.zona, x.ranura, x.estado === "puesta" ? "" : x.id);
          if (!vive()) return;
          detener();
          pinta(raiz, nuevo, op, x.id);
        } catch (e) { boton.disabled = false; boton.classList.remove("en-espera"); aviso.textContent = textoError(e, "sitio.monito.error_poner"); }
      } });
      acc.append(aviso);
      boton.classList.add("mm-aqui");
      fila.parentNode.classList.add("con-accion");
      fila.parentNode.append(boton);
    }
    escena.addEventListener("click", baila);

    // ── Baile: tres niveles de la zona (estado y textos vienen de Python). Libre o elegido: se elige (POST) y se baila una vez; por ganar: solo dice cuánto falta. ──
    function bailar(nivel) {
      if (!fig || typeof BAILES === "undefined") return;
      detener(true);
      const aVista = { block: "nearest", behavior: quieto ? "auto" : "smooth" };   // the stage may be off screen
      if (typeof escena.scrollIntoView === "function") escena.scrollIntoView(aVista);
      const fin = () => { cancelaBaile = null; cancelAnimationFrame(mascLoop); if (pet) pet.paso(performance.now(), "quieto"); };
      cancelaBaile = BAILES.animar(fig, escena, d.zona, nivel, { quieto, base: { x: X0, y: 0, k: 1 }, alTerminar: fin });
      if (pet && !quieto) {   // la mascota festeja mientras dura el baile
        const tic = (ms) => { if (!vive() || !cancelaBaile) return; pet.paso(ms, "festeja"); mascLoop = requestAnimationFrame(tic); };
        mascLoop = requestAnimationFrame(tic);
      }
    }
    // «Ver bailar»: replays the chosen dance on demand (hidden, not removed, while none is chosen: the line keeps its height)
    const verBailar = h("button", { type: "button", class: "boton texto chico mm-ver-bailar", onclick: () => {
      const elegido = (d.bailes || []).find((b) => b.estado === "elegido");
      if (elegido) { acc.replaceChildren(); bailar(elegido.nivel); }
    } }, `▶ ${T("sitio.monito.ver_bailar")}`);
    const baileRow = h("div", { class: "mm-baile", role: "group", "aria-label": T("sitio.monito.baile") });
    function pintaBaile() {
      verBailar.style.visibility = (d.bailes || []).some((b) => b.estado === "elegido") ? "visible" : "hidden";
      baileRow.replaceChildren(...(d.bailes || []).map((b) => {
        const cand = b.estado === "candado";
        const libre = b.estado === "libre";   // won and not chosen: says how to use it instead of an empty card
        const boton = h("button", { type: "button", class: "mm-baile-b" + (cand ? " cand" : ""), "data-nivel": String(b.nivel), "aria-pressed": b.estado === "elegido" ? "true" : "false", onclick: () => tocaBaile(b) },
          h("span", { class: "mm-baile-n" }, h("b", {}, b.nombre), cand ? h("span", { class: "mm-candado-c", role: "img", "aria-label": T("sitio.monito.candado") }) : null),
          h("span", { class: "mm-baile-f" + (libre ? " libre" : "") }, libre ? T("sitio.monito.baile_libre") : b.falta || ""),
          h("span", { class: "mm-baile-e" }, b.estado === "elegido" ? T("sitio.monito.baile_elegido") : ""));
        const c = boton.querySelector(".mm-candado-c"); if (c) c.innerHTML = CANDADO;
        return boton;
      }));
    }
    async function tocaBaile(b) {
      if (b.estado === "candado") { frase.textContent = b.falta || T("sitio.monito.baile_candado"); return; }
      acc.replaceChildren();
      bailar(b.nivel);
      if (b.estado === "elegido") return;
      try {
        const nuevo = await enviar("/api/monito/baile", { zona: d.zona, nivel: String(b.nivel) });
        if (!vive()) return;
        d.bailes = nuevo.bailes; d.baile = nuevo.baile;
        pintaBaile();
      } catch (e) { if (vive()) frase.textContent = textoError(e, "sitio.monito.baile_error"); }
    }
    pintaBaile();

    // ── «Elige tu compañero»: la mascota ganada y sin elegir. Elegir pide confirmar (es para siempre); altura fija, nada se mueve al elegir. ──
    function tarjetaElige() {
      let pick = -1;
      const msg = h("span", { class: "mm-elige-msg" }, T("sitio.monito.mascota_msg", { zona: d.titulo })), pregunta = h("span", { class: "mm-elige-q", role: "alert" });
      const si = DS.boton(T("sitio.monito.mascota_si"), { chico: true, onclick: async () => {
        si.disabled = no.disabled = true; si.classList.add("en-espera");
        try {
          const nuevo = await enviar("/api/monito/mascota", { zona: d.zona, opcion: d.mascota.opciones[pick].id });
          if (!vive()) return;
          detener();
          pinta(raiz, nuevo, op);
          window.scrollTo(0, 0);   // the chooser card is gone: do not leave the page scrolled mid-height, show the monito with its pet
          // Hoy drops its «pick your pet» line at once
          window.dispatchEvent(new CustomEvent("viaje:cambio", { detail: { llegada: false } }));
        } catch (e) { si.classList.remove("en-espera"); if (vive()) { pregunta.textContent = textoError(e, "sitio.monito.mascota_error"); no.disabled = false; } }
      } });
      const no = DS.boton(T("sitio.monito.mascota_no"), { chico: true, variante: "sec", onclick: () => marca(-1) });
      si.disabled = no.disabled = true;
      const ops = d.mascota.opciones.map((o, i) => {
        const svg = SVG("svg", { viewBox: "-50 -84 110 94", role: "img", "aria-label": o.nombre });
        const tag = h("span", { class: "mm-op-tag" }, T("sitio.monito.mascota_elegida"));
        const boton = DS.boton(T("sitio.monito.mascota_elegir"), { chico: true, onclick: () => marca(i) });
        return { o, svg, boton, caja: h("div", { class: "mm-op" }, svg, h("b", { class: "mm-op-nom" }, o.nombre), tag, boton) };
      });
      function marca(i) {
        pick = i;
        ops.forEach((x, j) => { x.caja.classList.toggle("sel", j === i); x.boton.disabled = j === i; });
        pregunta.textContent = i < 0 ? "" : T("sitio.monito.mascota_confirma", { nombre: ops[i].o.nombre });
        si.disabled = no.disabled = i < 0;
      }
      if (hayMascotas) {
        const parejas = ops.map((x) => {
          SVG("ellipse", { cx: 5, cy: 2.5, rx: 17, ry: 2.8, fill: "var(--ink)", opacity: 0.12 }, x.svg);
          return MASCOTAS.pareja(x.svg, x.o.id, quien);
        });
        if (quieto) parejas.forEach((p) => p.paso(0, "quieto"));
        else {
          const tic = (ms) => { if (!vive()) return; parejas.forEach((p) => p.paso(ms, "ciclo")); eligeLoop = requestAnimationFrame(tic); };
          eligeLoop = requestAnimationFrame(tic);
        }
      }
      return h("div", { class: "mm-elige" }, h("b", { class: "mm-elige-t" }, T("sitio.monito.mascota_titulo")), msg,
        h("div", { class: "mm-ops" }, ops.map((x) => x.caja)), pregunta, h("div", { class: "mm-elige-acc" }, no, si));
    }
    // why the chooser is open: one plain line above it (the person may arrive here from a notice, with no context)
    const textoPorque = T("sitio.monito.mascota_porque", { zona: d.titulo });
    const porque = d.mascota && !mascotaId ? h("p", { class: "mm-elige-porque" }, textoPorque) : null;
    const premios = h("div", { class: "mm-premios" }, porque, d.mascota && !mascotaId ? tarjetaElige() : null,
      h("div", { class: "mm-baile-cab" }, h("p", { class: "mm-baile-t" }, T("sitio.monito.baile")), verBailar), baileRow);

    lista.append(...d.cosas.map((x) => {
      const ganada = x.estado !== "candado";
      const l3 = x.falta || x.mejora_de || x.sustituye || (x.estado === "guardada" ? T("sitio.monito.guardada_x") : "");
      const fila = h("button", { type: "button", class: "mm-fila" + (ganada ? "" : " cand"), "data-id": x.id, "aria-pressed": "false", onclick: () => toca(x, fila) },
        h("span", { class: "mm-ico", "aria-hidden": "true" }),
        h("span", { class: "mm-txt" }, h("b", {}, x.nombre), h("span", { class: "mm-sub" }, ganada ? [x.lugar, x.fecha].filter(Boolean).join(" · ") : x.gana), h("span", { class: "mm-sub l3" }, l3)),
        ganada ? h("span", { class: "mm-estado " + x.estado }, T(`sitio.monito.${x.estado}`)) : h("span", { class: "mm-candado", role: "img", "aria-label": T("sitio.monito.candado") }));
      fila.querySelector(".mm-ico").innerHTML = CORREDOR.pieza(x.id);   // dibujo propio (no viene de la API)
      if (!ganada) fila.querySelector(".mm-candado").innerHTML = CANDADO;
      return h("div", { class: "mm-par" }, fila);
    }));

    raiz.replaceChildren(
      h("div", { class: "ancha mm-volver" }, atras, h("h2", { class: "titular" }, T("sitio.monito.titulo"))),
      h("div", { class: "ancha" },
        h("div", { class: "mm-arriba" },
          chips,
          h("div", { class: "mm-esc" }, escena),
          h("div", { class: "mm-cuenta" }, chico, h("div", { class: "mm-num" }, cuenta, completo), h("span", { class: "mm-zona" }, d.titulo)),
          h("div", { class: "mm-frase", "aria-live": "polite" }, frase, acc)),
        premios, lista));
    figura(!elegida);
    const x = elegida && d.cosas.find((c) => c.id === elegida);
    if (x) toca(x, lista.querySelector(`.mm-fila[data-id="${elegida}"]`));
  }

  /** Pide `/api/monito` y pinta. Lanza si falla (quien llama muestra el error con «Reintentar»). */
  async function abrir(raiz, zona, op) {
    const d = await pedir(zona);
    if (!op.vigente()) return;
    pinta(raiz, d, op);
  }

  return { abrir, pinta };
})();
