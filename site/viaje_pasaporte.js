// Tu viaje, el pasaporte y las escenas (objeto `VIAJE_PASAPORTE`): los sellos de tinta, la credencial y la Compostela, lo ya visto en
// este teléfono,
// cuándo salen las escenas solas y los botones para repetirlas. Se pide con Tu viaje después de viaje_mapa.js y antes de viaje.js.
const VIAJE_PASAPORTE = (() => {
  const { col, r, p, c, linea, dib } = DIBUJOS;   // viaje_dibujos.js, que se pide antes que este
  const { esc, camino, leerKm, deSentido, llaveKm } = VIAJE_MAPA;   // viaje_mapa.js
  // ── pasaporte: sellos con el dibujo de su ruta (una tinta, como un sello de goma) ──
  const MONO = [28, 55, 42, 75, 62, 14, 50, 88]
    .map((q, i) => `--viaje-i${i + 1}:color-mix(in srgb,currentColor ${q}%,transparent)`).join(";");
  let sid = 0;
  // el nombre en renglones de 13 letras como máximo
  const lineas = (t) => {
    const lines = [""];
    t.toUpperCase().split(" ").forEach((word) => {
      const last = lines[lines.length - 1];
      if ((last + " " + word).length > 13 && last) lines.push(word);
      else lines[lines.length - 1] = (last + " " + word).trim();
    });
    return lines.slice(0, 3);
  };
  const FORMA = {
    c: (q) => `<circle cx="60" cy="60" r="${q}"/>`,
    h: (q) => {
      const corners = [0, 1, 2, 3, 4, 5, 6, 7].map((i) => {
        const angle = ((i + 0.5) * Math.PI) / 4;
        return (60 + (q + 3) * Math.cos(angle)).toFixed(1) + " " + (60 + (q + 3) * Math.sin(angle)).toFixed(1);
      });
      return `<path d="M${corners.join("L")}Z"/>`;
    },
  };
  /** Una pastilla a un lado del sello (el «×N» a la derecha, el «⇄» del dorado a la izquierda): lo que va dentro no gira ni tapa el
   *  dibujo. */
  const pastilla = (clase, x, texto, tam) =>
    `<g class="${clase}"><circle cx="${x}" cy="66" r="14" fill="var(--viaje-tierra)" stroke="currentColor" stroke-width="2"/>`
    + `<text x="${x}" y="66" dy=".35em" text-anchor="middle" font-size="${tam}" font-weight="700" `
    + `fill="currentColor">${esc(texto)}</text></g>`;
  /** The walking mark of a stamp earned walking (bottom left): two footprints; never moves or covers the drawing. */
  const pie = `<g class="p-camina"><circle cx="20" cy="92" r="13" fill="var(--viaje-tierra)" stroke="currentColor" stroke-width="2"/>`
    + `<ellipse cx="16.5" cy="94" rx="3" ry="5" fill="currentColor"/><ellipse cx="23.5" cy="89" rx="3" ry="5" fill="currentColor"/></g>`;
  /** The group mark of a group stamp (top right): two heads and shoulders, so it never reads as a duplicate of the personal one. */
  const gente = `<g class="p-grupo"><circle cx="100" cy="20" r="13" fill="var(--viaje-tierra)" stroke="currentColor" stroke-width="2"/>`
    + `<circle cx="96" cy="16" r="3" fill="currentColor"/><circle cx="104" cy="16" r="3" fill="currentColor"/>`
    + `<path d="M90 28Q96 20 100 26M100 26Q104 20 110 28" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></g>`;
  /** El sello (o su hueco): redondo si es personal, de ocho lados si es de grupo. Pendiente = silueta punteada y tenue. Con `dorado`: oro,
   *  fondo, doble aro grueso y «⇄». Con `numero`: «×N». Lo decide Python; sin esas claves sale el sello normal. */
  function selloSVG(x, giro) {
    const on = x.hecho;
    const oro = !!(on && x.dorado);
    const forma = FORMA[x.grupo ? "h" : "c"];
    // earned walking: its own color (the walking stamp) and mark
    const camina = !!(on && x.caminata);
    const tinta = !on ? "var(--muted)"
      : oro ? "var(--viaje-dorado)" : camina ? "var(--ok)" : x.grupo ? "var(--morado)" : "var(--accent)";
    const aros = oro
      ? `<g fill="var(--viaje-dorado-fondo)" stroke="currentColor" stroke-width="4">${forma(54)}</g>`
        + `<g fill="none" stroke="currentColor" stroke-width="2.5">${forma(47)}</g>`
      : `<g fill="none" stroke="currentColor" stroke-width="${on ? 3 : 1.8}"${on ? "" : ' stroke-dasharray="4 5"'}>${forma(52)}</g>`
        + (on ? `<g fill="none" stroke="currentColor" stroke-width="1">${forma(46)}</g>` : "");
    const marcas = (oro ? pastilla("p-vaiven", 18, "⇄", 17) : "") + (on && x.numero ? pastilla("p-veces", 102, `×${x.numero}`, 12) : "")
      + (camina ? pie : "") + (on && x.grupo ? gente : "");
    const rows = lineas(x.nombre);
    const firstY = rows.length > 1 ? 27 : 32;
    const txt = rows.map((q, i) =>
      `<text x="60" y="${firstY + i * 10}" text-anchor="middle" font-size="9" font-weight="700" letter-spacing=".3" `
      + `fill="currentColor">${esc(q)}</text>`).join("");
    const fecha = on && x.fecha
      ? `<text x="60" y="${x.grupo ? 98 : 100}" text-anchor="middle" font-size="8.5" font-weight="600" `
        + `fill="currentColor">${esc(x.fecha)}</text>`
      : "";
    // the gold zone stamp has no route drawing
    const estrella = '<path d="M0-12L3.5-4L12-3L5.5 3L7.5 12L0 7.5L-7.5 12L-5.5 3L-12-3L-3.5-4Z" fill="currentColor" opacity=".85"/>';
    const arte = `<g transform="translate(60 ${rows.length > 2 ? 90 : 88}) scale(.7)" style="${MONO}" opacity="${on ? 1 : 0.5}">`
      + `${x.zona_oro ? estrella : dib(x.dibujo)}</g>`;
    const clases = `p-sello${on ? "" : " p-hueco"}${oro ? " p-dorado" : ""}${camina ? " p-caminata" : ""}`;
    return `<svg class="${clases}" viewBox="0 0 120 120" focusable="false" aria-hidden="true" `
      + `style="color:${tinta};transform:rotate(${on ? giro : 0}deg)">`
      + `${aros}<g opacity="${on ? 1 : 0.7}">${txt}</g>${arte}${fecha}${marcas}</svg>`;
  }
  const GIROS = [-8, 5, -3, 7, -6, 4];
  const giroDe = (id) => GIROS[[...id].reduce((a, ch) => a + ch.charCodeAt(0), 0) % GIROS.length];

  const CANDADO = '<svg viewBox="0 0 24 24" focusable="false">'
    + '<path d="M8 11V8a4 4 0 0 1 8 0v3" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>'
    + '<rect x="5" y="11" width="14" height="9" rx="2.5" fill="currentColor"/></svg>';

  /** El pasaporte, una sola pantalla con dos partes siempre a la vista: «Mi pasaporte» (los sellos ganados, personales y de grupo, en el
   *  orden en que se ganaron; sin ninguno, el texto de vacío) y, debajo, «Sellos por ganar» (los que faltan de cada país, con candado o
   *  «En camino»). Tocar un hueco dice cómo se gana o cuándo se ganó (y cuántas veces) y deja repetir sus escenas (ida y regreso).
   *  `o`: { quien {foto, reloj} (el monito de cada panel), repetir(tipo, hueco, ruta en ese sentido, boton) }.
   *  Altura fija: la hoja, cada parte y el pie miden siempre lo mismo (los sellos se desplazan si son muchos). */
  function pasaporteNodo(pas, est, o) {
    const hojas = pas.hojas;
    const ganados = {};
    hojas.forEach((x) => x.sellos.forEach((q) => { if (q.hecho) ganados[q.id] = q; }));
    // the gold zone stamps go after the route ones
    const mios = [...pas.orden.map((id) => ganados[id]).filter(Boolean), ...hojas.map((x) => x.oro).filter((q) => q && q.hecho)];
    // id de sello -> la hoja de su país si trae credencial (el Camino) / la hoja de su país (para «Ver en grande»)
    const credDe = {};
    const hojaDe = {};
    hojas.forEach((x) => [...x.sellos, ...(x.oro ? [x.oro] : [])].forEach((q) => {
      hojaDe[q.id] = x;
      if (x.credencial) credDe[q.id] = x;
    }));
    // Un solo panel abierto a la vez, justo debajo de lo que se tocó: tocarlo otra vez lo esconde y la hoja crece hacia abajo.
    let abierto = null;   // {boton, panel}
    const nuevoPanel = () => h("div", { class: "p-panel", "aria-live": "polite", hidden: true });
    function cerrar() {
      if (!abierto) return;
      abierto.boton.setAttribute("aria-expanded", "false");
      abierto.panel.replaceChildren();
      abierto.panel.hidden = true;
      abierto = null;
    }
    function alternar(boton, panel, contenido) {
      const era = abierto && abierto.boton === boton;
      cerrar();
      if (era) return;
      panel.replaceChildren(...contenido());
      panel.hidden = false;
      boton.setAttribute("aria-expanded", "true");
      abierto = { boton, panel };
    }

    /** El monito de arriba del panel (`q.monito`): lugar fijo de 92 × 106 px con su texto a la derecha, vestido con lo que lleva en la
     *  zona de esa hoja (`m.viste`; sin él, sin nada). */
    function monitoNodo(m, completo) {
      const NS = "http://www.w3.org/2000/svg";
      const svg = document.createElementNS(NS, "svg");
      svg.setAttribute("viewBox", "-40 -84 80 92");
      svg.setAttribute("aria-hidden", "true");
      const texto = h("p", {},
        h("b", {}, m.titulo),
        ...(m.texto ? [h("br"), m.texto] : []),
        ...(completo ? [h("br"), h("span", { class: "p-completo" }, T("sitio.viaje.pas_completo"))] : []));
      if (typeof CORREDOR !== "undefined") CORREDOR.monito(svg, { ...(o.quien || {}), viste: m.viste || [] });
      return { nodos: [h("div", { class: "p-mono" }, svg, texto)] };
    }
    // lo que se dice de un sello, su monito y sus videos
    function delSello(q) {
      const zona = hojaDe[q.id] || null;
      const mono = q.monito ? monitoNodo(q.monito, !!(zona && zona.completo)) : null;
      // Mi monito, en la zona de esta hoja
      const grande = zona ? h("a", { class: "p-grande", href: `#monito/${zona.pais}` }, T("sitio.monito.ver_en_grande")) : null;
      const det = h("p", { class: "p-det" });
      const dichos = [
        h("span", { class: "p-dice" }, q.detalle),
        q.cuentas ? h("span", { class: "p-cuentas" }, q.cuentas) : null,
        q.version ? h("span", { class: "p-cuentas" }, q.version) : null,
      ];
      det.replaceChildren(...dichos.filter(Boolean));
      // the gold zone stamp: only what it says
      if (q.zona_oro) return [det, grande].filter(Boolean);
      // en el Camino, además, la credencial
      const hoja = credDe[q.id] || null;
      // las de ida y, si las hay, las del regreso
      const reps = h("div", { class: "v-rep" }, ["ida", "regreso"].flatMap((s) => {
        if (s === "regreso" && !q.inicio) return [];
        const x = lado({ ...q, id: q.ruta }, s, q.inicio);
        return botonesRepetir(x, (t, boton) => o.repetir(t, q, x, boton), s === "regreso");
      }));
      const compos = hoja ? ["compostela", "fisterrana"].filter((k) => hoja[k]).map((k) =>
        h("button", { type: "button", class: "boton oro", onclick: () => verCompostela(k, hoja[k]) }, T("sitio.viaje.ver_" + k))) : [];
      return [
        ...(mono ? mono.nodos : []),
        det,
        grande,
        hoja ? credencialNodo(hoja.credencial) : null,
        compos.length ? h("div", { class: "p-compos" }, compos) : null,
        reps,
      ].filter(Boolean);
    }
    function hueco(q, panel) {
      const camino = q.estado === "en_camino";
      const enCamino = camino ? T("sitio.viaje.pas_en_camino") : "";
      const abajo = h("span", { class: q.grupo ? "p-grupo" : "p-estado" },
        q.grupo ? `${T(camino ? "sitio.viaje.pas_en_camino" : "sitio.viaje.pas_grupo")} · ${q.grupo_nombre}` : enCamino);
      if (q.estado === "candado") abajo.innerHTML = CANDADO;
      const b = h("button", {
        type: "button", class: "p-slot", "data-id": q.id, "aria-expanded": "false",
        "aria-label": [q.detalle, q.version, q.cuentas, camino ? T("sitio.viaje.pas_en_camino") : ""].filter(Boolean).join(" "),
      }, h("span", { class: "p-arte" }), abajo);
      b.firstChild.innerHTML = selloSVG(q, giroDe(q.id));
      b.addEventListener("click", () => alternar(b, panel, () => delSello(q)));
      return b;
    }
    /** Los sellos de dos en dos y, tras cada par, el lugar de su panel. */
    const pares = (lista) => lista.flatMap((q, i) => {
      if (i % 2) return [];
      const panel = nuevoPanel();
      return [...lista.slice(i, i + 2).map((x) => hueco(x, panel)), panel];
    });
    const cab = (titulo, cuenta, id) => h("div", { class: "p-cab" }, h("h3", { id }, titulo), cuenta ? h("span", {}, cuenta) : null);
    const parte = (id, hijos) => h("div", { class: "p-sellos", role: "group", "aria-labelledby": id }, hijos);

    const faltan = hojas.map((x) => ({ x, falta: [...x.sellos, ...(x.oro ? [x.oro] : [])].filter((q) => !q.hecho) }))
      .filter((y) => y.falta.length);
    const mias = mios.length ? parte("p-t-mio", pares(mios))
      : h("div", { class: "p-centro", role: "group", "aria-labelledby": "p-t-mio" }, h("p", {}, T("sitio.viaje.pas_vacio")));
    const nombrePais = (x) => [h("div", { class: "p-pais" },
      `${x.nombre} · ${x.cuenta}`,
      x.variante ? h("small", {}, x.variante) : null,
      x.completo ? h("small", { class: "p-completo" }, T("sitio.viaje.pas_completo")) : null)];
    const lista = (grupos) => grupos.flatMap(({ x, falta }) => [...nombrePais(x), ...pares(falta)]);
    // Con la barra nueva (Viajes): «Por ganar» solo trae lo que va en camino; el resto de sellos, plegado debajo (Python marca
    // `por_ganar`).
    const nuevo = hojas.some((x) => x.sellos.some((q) => "por_ganar" in q));
    const keepOnly = (keep) => faltan.map(({ x, falta }) => ({ x, falta: falta.filter(keep) })).filter((y) => y.falta.length);
    const enCamino = nuevo ? keepOnly((q) => q.por_ganar) : faltan;
    const resto = nuevo ? keepOnly((q) => !q.por_ganar) : [];
    const nResto = resto.reduce((n, y) => n + y.falta.length, 0);
    const porGanar = enCamino.length || !nuevo
      ? [cab(T("sitio.viaje.pas_por_ganar"), "", "p-t-falta"), parte("p-t-falta", lista(enCamino))] : [];
    const todos = nResto ? [DS.desplegable(
      { titulo: T("sitio.viaje.pas_ver_todos", { n: nResto }), liga: true, clase: "p-todos" }, parte("p-t-todos", lista(resto)))] : [];
    const hoja = h("div", { class: "p-hoja" }, cab(T("sitio.viaje.pas_mio"), pas.texto_total, "p-t-mio"), mias, ...porGanar, ...todos);
    return h("section", { class: "v-card p-card" }, hoja);
  }

  // ── credencial y Compostela (el Camino) ──
  const FIG = {   // la figura de cada sello de tinta (Python elige cuál por lugar)
    cruz: '<path d="M0-9V9M-6-3H6" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/>',
    torre: '<path d="M-5 9V-4L0-10L5-4V9ZM-2 9V3H2V9" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
    catedral: '<path d="M-10 9V-2L-7-8L-4-2V9M4 9V-2L7-8L10-2V9M-4 9V1Q0-4 4 1V9" fill="none" stroke="currentColor" stroke-width="1.7" '
      + 'stroke-linejoin="round"/>',
    concha: '<g transform="scale(1.25)">'
      + '<path d="M0 4.5L-6.3-1.8Q-6.6-7.4 0-7.6Q6.6-7.4 6.3-1.8Z" fill="none" stroke="currentColor" stroke-width="1.2" '
      + 'stroke-linejoin="round"/><path d="M0 4.5L-4.4-5.6M0 4.5L-1.5-7.3M0 4.5L1.5-7.3M0 4.5L4.4-5.6M-2.6 4.6h5.2" '
      + 'stroke="currentColor" stroke-width=".9" fill="none"/></g>',
  };
  const TINTAS = ["var(--viaje-tinta-azul)", "var(--viaje-tinta-roja)", "var(--viaje-tinta-verde)", "var(--viaje-tinta-morada)"];
  const GIRO_SELLO = [-12, 8, -4, 14, -9, 5];
  const escSvg = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  /** El sello de tinta de una casilla (rotado, de una de 4 tintas) o, sin fecha, un círculo punteado con el nombre. */
  function casillaSVG(c, i) {
    if (!c.fecha) {
      return '<svg viewBox="0 0 80 80" aria-hidden="true"><circle cx="40" cy="38" r="25" fill="none" stroke="var(--viaje-cred-borde)" '
        + 'stroke-width="1.4" stroke-dasharray="3 4"/><text x="40" y="42" text-anchor="middle" font-size="9" '
        + `fill="var(--viaje-cred-tenue)">${escSvg(c.corto)}</text></svg>`;
    }
    const oval = i % 3 === 1;
    const borde = oval ? '<ellipse rx="30" ry="22" fill="none" stroke="currentColor" stroke-width="2"/>'
      : '<circle r="27" fill="none" stroke="currentColor" stroke-width="2.2"/>'
        + '<circle r="23" fill="none" stroke="currentColor" stroke-width=".8"/>';
    return '<svg viewBox="0 0 80 80" aria-hidden="true">'
      + `<g transform="translate(40 40) rotate(${GIRO_SELLO[i % 6]})" style="color:${TINTAS[c.tinta % 4]}" opacity=".9">`
      + `${borde}<g transform="translate(0 -4)">${FIG[c.figura] || FIG.concha}</g>`
      + `<text y="${oval ? 13 : 15}" text-anchor="middle" font-size="7.5" font-weight="700" letter-spacing=".4" `
      + `fill="currentColor">${escSvg(c.corto.toUpperCase())}</text></g></svg>`;
  }
  /** La credencial: una casilla por lugar; tocar una escribe su `dice` en un renglón de altura fija. */
  function credencialNodo(c) {
    const dice = h("p", { class: "cred-dice", "aria-live": "polite" }, T("sitio.viaje.cred_toca"));
    const caja = c.casillas.map((x, i) => {
      const b = h("button", { type: "button", class: "cred-caja", "aria-label": x.dice, onclick: () => dice.replaceChildren(x.dice) });
      b.innerHTML = casillaSVG(x, i);
      return b;
    });
    const header = h("header", {}, h("b", {}, T("sitio.viaje.cred_t")), h("span", {}, c.cuenta));
    return h("div", { class: "cred" }, header, h("div", { class: "cred-rejilla" }, caja), dice);
  }
  /** La hoja de la Compostela (o la Fisterrana): un recuerdo de la app, no el documento oficial. */
  function verCompostela(clave, x) {
    const fis = clave === "fisterrana";
    const concha = h("span", { class: "compo-concha", "aria-hidden": "true" });
    concha.innerHTML = typeof CORREDOR !== "undefined" ? CORREDOR.pieza("concha_oro") : "";
    const hoja = h("div", { class: "compo" },
      h("span", { class: "s" }, T("sitio.viaje.compo_marca")),
      h("span", { class: "t" }, T(fis ? "sitio.viaje.fister_t" : "sitio.viaje.compo_t")),
      h("span", { class: "s" }, T("sitio.viaje.compo_ruta")),
      h("p", {}, T("sitio.viaje.compo_consta")),
      h("span", { class: "n" }, x.nombre),
      h("p", {}, x.texto),
      concha,
      h("small", {}, T(fis ? "sitio.viaje.fister_leyenda" : "sitio.viaje.compo_leyenda")));
    const dialog = DS.dialogo({ titulo: T(fis ? "sitio.viaje.fister_t" : "sitio.viaje.compo_t"), cuerpo: [hoja] });
    dialog.classList.add("dialogo-compo");
    const onLeave = () => dialog.close();
    window.addEventListener("hashchange", onLeave);
    dialog.addEventListener("close", () => {
      window.removeEventListener("hashchange", onLeave);
      dialog.remove();
    });
    document.body.append(dialog);
    dialog.showModal();
  }

  // ── escenas: cuáles salen solas (una vez por teléfono) y repetirlas ──
  /** ids de los sellos que este teléfono no ha visto Y que Python marca como de hoy o ayer (`reciente`): lo más viejo nunca sale solo,
   *  tampoco en un teléfono nuevo (queda en el pasaporte). `visto`: arreglo guardado o null. `slots`: {id: sello}. */
  const nuevos = (orden, slots, visto) =>
    orden.filter((id) => slots[id] && slots[id].reciente && (visto === null || !visto.includes(id)));
  const llaveCuenta = () => {
    const boot = (typeof ui === "function" ? ui() : {}).primer_inicio || {};
    const llave = (boot.barras || {}).llave;
    return llave === undefined ? null : llave;
  };
  const llaveSellos = () => (llaveCuenta() === null ? null : `viaje-sellos-${llaveCuenta()}`);
  // arreglo | null (no hay o está roto) | undefined (el teléfono no deja leer)
  const leerVistos = (llave) => {
    let raw;
    try { raw = localStorage.getItem(llave); } catch (e) { return undefined; }
    try {
      const saved = JSON.parse(raw);
      return Array.isArray(saved) ? saved : null;
    } catch (e) { return null; }
  };
  const guardarVistos = (llave, ids) => {
    try { localStorage.setItem(llave, JSON.stringify(ids)); } catch (e) { /* sin almacenamiento: no salen solas */ }
  };
  /** Una escena de una ruta y sentido en un viaje (`quien` = "p" el personal, "g<id>" el de un grupo), en este teléfono. */
  const llaveEscena = (quien, ruta, tipo, sentido, veces) => {
    if (llaveCuenta() === null) return null;
    // repeating a route (2nd time on) is a new arrival
    const again = veces >= 2 ? `-${veces}` : "";
    return `viaje-escena-${llaveCuenta()}-${quien}-${ruta}${deSentido(sentido)}-${tipo}${again}`;
  };
  /** La ruta (o el hueco del pasaporte) `x` como se ve en ese sentido: en el regreso la meta es la ciudad de inicio (`ini`) y las escenas
   *  son las suyas; el sello que cae es el de la ruta (`sello`), que es uno solo. */
  function lado(x, sentido, ini) {
    const way = sentido === "regreso" ? "regreso" : "ida";
    const y = { ...x, sentido: way, vista: (x.sentidos || {})[way] || x.vista };
    return way === "ida" ? y : { ...y, nombre: ini.nombre, dibujo: ini.dibujo, sello: x.dibujo, escenas: x.escenas_regreso || {} };
  }
  const REGRESO = "#regreso";   // en lo visto del pasaporte, el regreso de un sello se anota aparte
  /** The id of one arrival in what the phone has seen: the stamp (and way) for the first time, `#<n>` from the n-th time on (n = idas
   *  or regresos). */
  const idVisto = (sid, sentido, veces) => sid + (sentido === "regreso" ? REGRESO : "") + (veces >= 2 ? `#${veces}` : "");
  /** ¿Puede salir sola? No se ha visto y el teléfono sí puede recordarlo (si no deja leer o escribir, nunca salen solas). */
  const sinVer = (llave) => {
    if (!llave) return false;
    try {
      if (localStorage.getItem(llave) === "1") return false;
      localStorage.setItem(llave, "0");
      return true;
    } catch (e) { return false; }
  };
  const anotarEscena = (llave) => { try { if (llave) localStorage.setItem(llave, "1"); } catch (e) { /* sin almacenamiento */ } };

  /** La llegada del pasaporte que este teléfono todavía no ha visto: {sello (el más reciente), sentido, anotar()} o null (y entonces anota
   *  los sellos que no necesitan escena). `anotar` deja vistos todos los nuevos: nunca salen en cadena. Lo ya visto en el mapa de un
   *  grupo no cuenta. El regreso de un sello se anota aparte y, en un teléfono nuevo, no sale (el sello no dice cuándo fue). */
  function llegadaPendiente(pas) {
    const llave = llaveSellos();
    if (!llave || !pas) return null;
    const vistos = leerVistos(llave);
    if (vistos === undefined) return null;
    const slots = {};
    // sello id -> the id of its «ida» slot
    const porSello = {};
    pas.hojas.forEach((x) => x.sellos.forEach((q) => {
      if (q.hecho && !q.de_paso) {
        porSello[q.id] = idVisto(q.id, "ida", q.idas);
        slots[porSello[q.id]] = { sello: q, sentido: "ida", veces: q.idas, escenas: q.escenas, reciente: q.reciente };
      }
    }));
    const idas = pas.orden.filter((id) => porSello[id]).map((id) => porSello[id]);
    const regresos = idas.filter((id) => (slots[id].sello.escenas_regreso || {}).llegada).map((id) => {
      const q = slots[id].sello;
      const rid = idVisto(q.id, "regreso", q.regresos);
      slots[rid] = { sello: q, sentido: "regreso", veces: q.regresos, escenas: q.escenas_regreso, reciente: !!q.reciente_regreso };
      return rid;
    });
    const orden = [...idas, ...regresos];
    const deSello = (id) => {
      const { sello, sentido, veces } = slots[id];
      return llaveEscena(sello.id.split("/")[2], sello.ruta, "llegada", sentido, veces);
    };
    const faltan = nuevos(orden, slots, vistos).filter((id) => (slots[id].escenas || {}).llegada && sinVer(deSello(id)));
    if (!faltan.length) {
      if (vistos === null || orden.some((id) => !vistos.includes(id))) guardarVistos(llave, orden);
      return null;
    }
    const { sello, sentido, veces } = slots[faltan[faltan.length - 1]];
    const anotar = () => {
      guardarVistos(llave, orden);
      faltan.forEach((id) => anotarEscena(deSello(id)));
    };
    return { sello, sentido, veces, anotar };
  }

  /** Abre el video de la ruta `x` ({id, nombre, km, dibujo, escenas, sentido}, ya vista en su sentido: `lado`) desde la parte `tipo`; al
   *  verla (terminar o cerrar) queda anotada. Solo trae lo desbloqueado: de lo demás el botón sale apagado. `o`: { quien, grupo, lista y
   *  resto (los corredores), volver, hasta y auto (ver ESCENAS.abrir), alVer(), alCerrar() }. false si no se pudo abrir. */
  function verEscena(tipo, x, o) {
    const datos = (t) => (x.escenas[t] ? {
      tipo: t, id: x.escenas[t], nombre: x.nombre, km: x.km, arte: dib(x.dibujo), sello: dib(x.sello || x.dibujo),
      grupo: !!o.grupo, corredores: o.lista, resto: o.resto,
    } : null);
    // a dónde llega (en el regreso, `nombre` ya es a dónde se regresa) y cuántos km faltan según lo que se ve de esa ruta
    const falta = x.vista && typeof x.vista.km === "number" && x.km > 0 && x.vista.km < x.km
      ? Math.max(1, Math.ceil(x.km - x.vista.km)) : null;
    const onSeen = () => {
      anotarEscena(llaveEscena(o.quien, x.id, tipo, x.sentido, tipo === "llegada" ? o.veces : undefined));
      // one seen-marker for both places: the arrival card of Hoy (`ui.*.llegada.id`) does not open again after this scene
      if (tipo === "llegada" && typeof CELEBRA_HOY !== "undefined") {
        CELEBRA_HOY.marcarLlegada([o.quien, x.id, x.sentido || "ida", o.veces || 1].join("-"));
      }
      if (o.alVer) o.alVer();
    };
    return typeof ESCENAS !== "undefined" && !!ESCENAS.abrir({
      salida: datos("salida"), llegada: datos("llegada"), desde: tipo, hasta: o.hasta, destino: x.nombre, falta_km: falta, auto: !!o.auto,
      volver: o.volver, onCerrar: o.alCerrar, onVisto: onSeen,
    });
  }
  /** La que sale sola en esta pintada (nunca más de una). `s`: { tipo, x (la ruta), quien, grupo, lista, resto, enMapa (antes corre en el
   *  mapa hasta la meta), alVer }. `listo`: ya se cerró (o no hizo falta) y el mapa queda como siempre. */
  const salioSola = new Set();   // scenes that already opened by themselves in this page load: a repaint never opens one again
  const escenaSola = (s) => Object.assign(s, {
    lanzada: false,
    listo: false,
    lanzar(alCerrar) {
      if (s.lanzada) return;
      s.lanzada = true;
      const cerrar = () => {
        s.listo = true;
        if (alCerrar) alCerrar();
      };
      const llave = llaveEscena(s.quien, s.x.id, s.tipo, s.x.sentido, s.tipo === "llegada" ? s.veces : undefined);
      if (salioSola.has(llave) || !sinVer(llave)) { cerrar(); return; }
      salioSola.add(llave);
      if (!verEscena(s.tipo, s.x, { ...s, auto: s.tipo === "salida", alCerrar: cerrar })) cerrar();
    },
  });
  const hayEscenas = () => typeof ESCENAS !== "undefined" && !ESCENAS.abierta();
  /** La salida de la ruta en curso, si este teléfono no la ha visto. */
  function salidaSola(d, de) {
    const r = d.estado === "en_camino" && d.ruta ? d.rutas.find((q) => q.id === d.ruta.id) : null;
    const x = r ? lado(r, r.sentido, d.mapa.inicio) : null;
    const unseen = x && (x.escenas || {}).salida && sinVer(llaveEscena(de.quien, x.id, "salida", x.sentido));
    return unseen ? escenaSola({ tipo: "salida", hasta: "salida", x, ...de, ...de.quienes(x) }) : null;
  }
  /** Tu viaje: primero una llegada nueva de tu pasaporte (aunque ya vayas en otra ruta o sea de un grupo); si no, la salida. */
  function solaPersonal(d, quienes) {
    if (!hayEscenas()) return null;
    const p = llegadaPendiente(d.pasaporte);
    if (!p) return salidaSola(d, { quien: "p", grupo: false, quienes });
    const q = p.sello;
    const aqui = d.estado === "llego" && !!d.ruta && q.id === `${d.pais.id}/${d.ruta.id}/p` && (d.ruta.sentido || "ida") === p.sentido;
    // an arrival only plays by itself on its own «llegaste» screen: never on top of the route picker (or of another route's map);
    // from there it opens only when the person taps the stamp
    if (!aqui) return salidaSola(d, { quien: "p", grupo: false, quienes });
    const x = aqui ? lado(d.rutas.find((r) => r.id === d.ruta.id), p.sentido, d.mapa.inicio)
      : lado({ ...q, id: q.ruta }, p.sentido, q.inicio);
    return escenaSola({
      tipo: "llegada", x, quien: q.id.split("/")[2], grupo: !!q.grupo, veces: p.veces, ...quienes(x), enMapa: aqui, alVer: p.anotar,
    });
  }
  /** El viaje del grupo: la llegada de la ruta recién terminada (o de una que este teléfono venía siguiendo y ya cambiaron); si no, la
   *  salida. */
  function solaGrupo(d, quien, quienes) {
    if (!hayEscenas()) return null;
    // un sello de grupo ya visto en el viaje personal no se repite
    const vistos = (llaveSellos() && leerVistos(llaveSellos())) || [];
    // the passport stamps by id: how many times each way was done (a repeat is a new arrival)
    const sellos = {};
    ((d.pasaporte || {}).hojas || []).forEach((hoja) => (hoja.sellos || []).forEach((q) => { sellos[q.id] = q; }));
    const idSello = (x) => `${d.pais.id}/${x.id}/${quien}`;
    const vecesDe = (x) => {
      const q = sellos[idSello(x)];
      return q ? (x.sentido === "regreso" ? q.regresos : q.idas) : 1;
    };
    const reciente = (x) => {
      const sello = sellos[idSello(x)] || {};
      return !!(x.sentido === "regreso" ? sello.reciente_regreso : sello.reciente);
    };
    const nueva = (x) => !!(x.escenas || {}).llegada && reciente(x) && !vistos.includes(idVisto(idSello(x), x.sentido, vecesDe(x)))
      && sinVer(llaveEscena(quien, x.id, "llegada", x.sentido, vecesDe(x)));
    const todas = d.rutas.flatMap((r) => ["ida", "regreso"].map((s) => lado(r, s, d.mapa.inicio)));
    const actual = (x) => !!d.ruta && x.id === d.ruta.id && x.sentido === (d.ruta.sentido || "ida");
    const aqui = d.estado === "llego" ? todas.find(actual) : null;
    const seguida = (x) => {
      const llave = llaveKm(quien, x.id, x.sentido);
      const km = llave ? leerKm(llave) : null;
      return typeof km === "number" && km < x.km;
    };
    const x = aqui && nueva(aqui) ? aqui : todas.find((r) => !actual(r) && seguida(r) && nueva(r));
    if (!x) return salidaSola(d, { quien, grupo: true, quienes });
    return escenaSola({ tipo: "llegada", x, quien, grupo: true, veces: vecesDe(x), ...quienes(x), enMapa: x === aqui });
  }
  /** Llama `fn` una vez cuando `nodo` se ve (si ya te fuiste a otra pantalla, al regresar). Devuelve cómo cancelarlo. */
  function cuandoSeVea(nodo, fn) {
    if (typeof IntersectionObserver === "undefined") {
      const t = setTimeout(() => { if (nodo.isConnected !== false) fn(); });
      return () => clearTimeout(t);
    }
    const observer = new IntersectionObserver((entries) => {
      if (entries[entries.length - 1].isIntersecting && nodo.isConnected) {
        observer.disconnect();
        fn();
      }
    });
    observer.observe(nodo);
    return () => observer.disconnect();
  }
  const ICONO_ESCENA = { salida: '<path d="M8 5.5v13l10.5-6.5z" fill="currentColor"/>',
    llegada: '<path d="M6 21V4M6 5h12l-3 4 3 4H6" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
      + 'stroke-linejoin="round"/>' };
  /** Los botones para repetir lo desbloqueado de la ruta `x` (de lo bloqueado no hay botón). `marcado`: los del regreso cuando salen
   *  junto a los de ida (el pasaporte): llevan «⇄». */
  function botonesRepetir(x, alTocar, marcado) {
    const fin = marcado ? "_regreso" : "";
    return ["salida", "llegada"].filter((t) => typeof ESCENAS !== "undefined" && (x.escenas || {})[t]).map((t) => {
      const icono = h("span", { "aria-hidden": "true" });
      icono.innerHTML = `<svg viewBox="0 0 24 24" focusable="false">${ICONO_ESCENA[t]}</svg>`;
      const b = h("button", {
        type: "button", class: "v-rep-b", id: "v-rep-" + t + (marcado ? "-regreso" : ""), "data-tipo": t,
        "aria-label": T("sitio.viaje.esc_rep_" + t + fin), onclick: () => alTocar(t, b),
      }, icono, h("small", {}, (marcado ? "⇄ " : "") + T("sitio.viaje.esc_corto_" + t)));
      return b;
    });
  }
  // lo que usa viaje.js
  return {
    botonesRepetir, cuandoSeVea, giroDe, lado, llegadaPendiente, nuevos, pasaporteNodo, selloSVG, solaGrupo, solaPersonal, verEscena,
  };
})();
