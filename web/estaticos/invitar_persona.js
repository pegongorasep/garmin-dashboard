/* Group page: invite a person found by search (GET /api/personas/buscar?q=&grupo_id= and POST /api/grupos/<id>/invitar-persona).
   Python decides who can be invited and what each row says; this only paints. The results box has a fixed height (no layout jumps). */
(function () {
  const panel = document.getElementById("inv-panel");
  if (!panel) return;
  const caja = document.getElementById("inv-q"), lista = document.getElementById("inv-res"), estado = document.getElementById("inv-estado");
  const T = panel.dataset;
  let espera = null, turno = 0;
  const avatar = (p) => {
    const a = document.createElement("span");
    a.className = "avatar av-" + (p.id % 6);
    a.setAttribute("aria-hidden", "true");
    if (p.foto) { const i = document.createElement("img"); i.src = p.foto; i.alt = ""; i.width = 256; i.height = 256; a.append(i); }
    else a.textContent = ((p.nombre || "").slice(0, 1) + (p.apellido || "").slice(0, 1)).toUpperCase() || "?";
    return a;
  };
  const fila = (p) => {
    const li = document.createElement("li");
    li.className = "inv-fila";
    const quien = document.createElement("span"), n = document.createElement("span"), u = document.createElement("span");
    quien.className = "inv-quien"; n.className = "inv-nombre"; u.className = "inv-usuario";
    n.textContent = ((p.nombre || "") + " " + (p.apellido || "")).trim();
    u.textContent = "@" + p.usuario;
    quien.append(n, u);
    const b = document.createElement("button");
    b.type = "button"; b.className = "boton sec chico";
    const poner = (texto, apagado) => { b.textContent = texto; b.disabled = apagado; };
    if (p.miembro) poner(T.ya, true);
    else if (p.invitada) poner(T.enviada, true);
    else {
      poner(T.invitar, false);
      b.addEventListener("click", async () => {
        poner(T.invitar, true);
        try {
          const r = await fetch("/api/grupos/" + panel.dataset.grupo + "/invitar-persona", { method: "POST", credentials: "same-origin",
            body: new URLSearchParams({ csrf: T.csrf, usuario: p.usuario }) });
          if (r.ok) { poner(T.enviada, true); estado.textContent = T.enviadaX; return; }
          estado.textContent = r.status === 429 ? T.limite : r.status === 409 ? T.lleno : T.error;
        } catch (e) { estado.textContent = T.error; }
        poner(T.invitar, false);
      });
    }
    li.append(avatar(p), quien, b);
    return li;
  };
  const buscar = async () => {
    const q = caja.value.trim(), mi = ++turno;
    if (q.replace(/^@/, "").replace(/[._\s-]/g, "").length < 3) { lista.replaceChildren(); estado.textContent = ""; return; }
    try {
      const r = await fetch("/api/personas/buscar?q=" + encodeURIComponent(q) + "&grupo_id=" + panel.dataset.grupo, { credentials: "same-origin" });
      if (mi !== turno) return;
      if (!r.ok) { estado.textContent = T.error; return; }
      const personas = (await r.json()).personas;
      lista.replaceChildren(...personas.map(fila));
      estado.textContent = personas.length ? "" : T.sin;
    } catch (e) { if (mi === turno) estado.textContent = T.error; }
  };
  caja.addEventListener("input", () => { clearTimeout(espera); espera = setTimeout(buscar, 300); });
})();
