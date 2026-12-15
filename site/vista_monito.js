// «Mi monito» (#monito y #monito/<zona>; docs/PLAN_VESTUARIO.md 6): la figura grande con lo que llevas puesto, la cuenta («7 de 16») y la lista de todas las
// cosas de la zona en el orden de la ruta. Python lo decide todo (`GET /api/monito`: estado de cada cosa, fechas, textos); aquí solo se pinta. Se pide al abrir
// la pantalla (vista_progreso.js, `cargarMonito`) junto con vestuario.js y corredor.js. Muestra aprobada: docs/muestras/mi_monito.html.
// Altura fija: el renglón de la frase mide siempre lo mismo y su ranura de botones (Ponértela / Quitártela, V5) está reservada (`.mm-acc`).
const MONITO = (() => {
  const sinMovimiento = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const CANDADO = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>';

  async function pedir(zona) {
    const r = await fetch(`/api/monito${zona ? `?zona=${encodeURIComponent(zona)}` : ""}`, { credentials: "same-origin", headers: { Accept: "application/json" } });
    if (!r.ok) throw new Error(String(r.status));
    return r.json();
  }

  async function poner(zona, ranura, cosa) {   // POST de Ponértela / Quitártela (cosa vacía = quitar); devuelve la respuesta nueva de /api/monito
    const r = await fetch("/api/monito/poner", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
      body: new URLSearchParams({ csrf: ($("app") && $("app").dataset.csrf) || "", zona, ranura, cosa }) });
    if (!r.ok) throw new Error(String(r.status));
    return r.json();
  }

  /** Pinta la pantalla de `d` (la respuesta de la API) dentro de `raiz`. `op` = { volver (hash), vigente() }. `elegida` = la cosa que sigue resaltada al repintar (sin animar la entrada). */
  function pinta(raiz, d, op, elegida) {
    let sel = null, anim = 0, bailando = 0, fig = null;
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
    function detener() { cancelAnimationFrame(anim); clearInterval(bailando); }

    function figura(entra) {
      detener();
      escena.replaceChildren(); chico.replaceChildren();
      escena.setAttribute("aria-label", `${d.lleva}. ${T("sitio.monito.baila")}`);
      fig = CORREDOR.figura(escena, quien);
      const m = CORREDOR.monito(chico, quien); m.coloca(0, 0, 1, 1); m.pose("quieto");   // el monito chico (tamaño real) refleja lo puesto
      if (quieto || !entra) { fig.coloca(0, 0, 1, 1); fig.pose("quieto"); return; }
      const t0 = performance.now();
      const tic = (t) => {
        if (!vive()) return;
        const k = Math.min(1, (t - t0) / 1100);
        fig.coloca(-100 * (1 - k) * (1 - k), 0, 1, 1);
        if (k < 1) { fig.pose("corre", (t - t0) / 95); anim = requestAnimationFrame(tic); } else fig.pose("quieto");
      };
      anim = requestAnimationFrame(tic);
    }
    function baila() {   // tocar la figura: baila un ratito
      if (quieto || !fig) return;
      detener();
      let n = 0;
      bailando = setInterval(() => {
        if (!vive()) { detener(); return; }
        n++; fig.pose(n % 2 ? "festeja" : "gana", n * 0.9); fig.coloca(0, n % 2 ? -3 : 0, 1, 1);
        if (n > 8) { detener(); fig.coloca(0, 0, 1, 1); fig.pose("quieto"); }
      }, 220);
    }
    function brilla(id) {   // esa cosa brilla en la figura
      escena.querySelectorAll(".mm-brilla").forEach((n) => n.classList.remove("mm-brilla"));
      escena.querySelectorAll(`[data-pieza="${id}"]`).forEach((n) => { void n.getBoundingClientRect(); n.classList.add("mm-brilla"); });
    }
    function toca(x, fila) {
      sel = x.id;
      lista.querySelectorAll(".mm-fila").forEach((f) => f.setAttribute("aria-pressed", f === fila ? "true" : "false"));
      frase.textContent = x.estado === "candado" ? [x.gana, x.falta].filter(Boolean).join(". ") : x.dato;
      if (x.estado === "puesta") brilla(x.id);
      acc.replaceChildren();
      if (x.estado === "candado" || x.mejora_de) return;   // por ganar: sin botón; una mejora siempre sigue a su base
      const aviso = h("span", { class: "mm-aviso", role: "alert" });
      const boton = DS.boton(T(x.estado === "puesta" ? "sitio.monito.quitar" : "sitio.monito.poner"), { chico: true, variante: x.estado === "puesta" ? "sec" : undefined, onclick: async () => {
        boton.disabled = true; aviso.textContent = "";
        try {
          const nuevo = await poner(d.zona, x.ranura, x.estado === "puesta" ? "" : x.id);
          if (!vive()) return;
          detener();
          pinta(raiz, nuevo, op, x.id);
        } catch (e) { boton.disabled = false; aviso.textContent = T("sitio.monito.error_poner"); }
      } });
      acc.append(aviso, boton);
    }
    escena.addEventListener("click", baila);

    lista.append(...d.cosas.map((x) => {
      const ganada = x.estado !== "candado";
      const l3 = x.falta || x.mejora_de || (x.estado === "guardada" ? T("sitio.monito.guardada_x") : "");
      const fila = h("button", { type: "button", class: "mm-fila" + (ganada ? "" : " cand"), "data-id": x.id, "aria-pressed": "false", onclick: () => toca(x, fila) },
        h("span", { class: "mm-ico", "aria-hidden": "true" }),
        h("span", { class: "mm-txt" }, h("b", {}, x.nombre), h("span", { class: "mm-sub" }, ganada ? [x.lugar, x.fecha].filter(Boolean).join(" · ") : x.gana), h("span", { class: "mm-sub l3" }, l3)),
        ganada ? h("span", { class: "mm-estado " + x.estado }, T(`sitio.monito.${x.estado}`)) : h("span", { class: "mm-candado", role: "img", "aria-label": T("sitio.monito.candado") }));
      fila.querySelector(".mm-ico").innerHTML = CORREDOR.pieza(x.id);   // dibujo propio (no viene de la API)
      if (!ganada) fila.querySelector(".mm-candado").innerHTML = CANDADO;
      return fila;
    }));

    raiz.replaceChildren(
      h("div", { class: "ancha mm-volver" }, atras, h("h2", { class: "titular" }, T("sitio.monito.titulo"))),
      h("div", { class: "ancha" },
        h("div", { class: "mm-arriba" },
          chips,
          h("div", { class: "mm-esc" }, escena),
          h("div", { class: "mm-cuenta" }, chico, h("div", { class: "mm-num" }, cuenta, completo), h("span", { class: "mm-zona" }, d.titulo)),
          h("div", { class: "mm-frase", "aria-live": "polite" }, frase, acc)),
        lista));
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
