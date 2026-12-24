"""Builds one standalone HTML page that shows the REDESIGN (logo, faces on the monitos, Arena light theme, Viajes screen, festejo colour,
the heart-rate question) with the REAL site code (site/*.js, *.css, tokens, generated logos) and the REAL web templates, fed by payloads
that the real Python makes for INVENTED people in an in-memory database. It never reads `data`, `.env`, `secretos/`, `config.yaml`,
`plan/plan.json` or any real database. The page needs no network and no storage, so it also runs inside a sandboxed iframe.

    .venv/bin/python scripts/muestra_rediseno.py [output.html]        (default: docs/muestras/rediseno.html)
"""
import base64
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for extra in (ROOT, ROOT / "scripts"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

from fastapi.testclient import TestClient                                                         # noqa: E402

import muestra_mapas                                                                               # noqa: E402
from web import auth, datos_prueba                                                                 # noqa: E402
from web.app import crear_app                                                                      # noqa: E402
from web.config import Settings                                                                    # noqa: E402
from web.db import crear_motor, crear_sesiones                                                     # noqa: E402
from web.modelos import Base, Consentimiento, DatoGarmin, Grupo, MiembroGrupo, Usuario            # noqa: E402
from web.privacidad import VERSION_AVISO                                                           # noqa: E402

SITE = ROOT / "site"
DEFAULT_OUT = ROOT / "docs" / "muestras" / "rediseno.html"
TITLE = "Muestra: el rediseño"
NOW = datetime(2026, 11, 25, 18, 0, tzinfo=timezone.utc)   # a Wednesday, week 4 of the invented plan
DEFAULT_ROUTE = "progreso"


# ── invented worlds: real Python, real payloads ──
class World:
    """An in-memory app with invented people; `capture` returns what the site fetches for one of them."""

    def __init__(self):
        settings = Settings(database_url="sqlite://", secret_key="muestra-secreta", base_url="https://ahilallevas.test",
                            admin_correo="nadie@example.invalid", exigir_reglas=False)
        self.engine = crear_motor(settings.database_url)
        Base.metadata.create_all(self.engine)
        self.sessions = crear_sesiones(self.engine)
        self.app = crear_app(settings, self.engine, enviar=lambda *args: None, mandar_push=lambda envios: [201 for _ in envios])
        self.app.state.reloj = lambda: NOW
        self.group_ids: dict[str, int] = {}

    def person(self, name: str, with_data: bool = False):
        with self.sessions() as db:
            user = Usuario(correo=f"{name.lower()}@example.invalid", nombre=name, apellido="Muestra")
            db.add(user)
            db.flush()
            db.add(Consentimiento(usuario_id=user.id, version_aviso=VERSION_AVISO))
            if with_data:
                datos_prueba.llenar(db, user, "constante", set(datos_prueba.PARTES), NOW.date(), "Muestra")
            db.commit()
            uid, token = user.id, auth.crear_sesion(db, user)
        client = TestClient(self.app, base_url="https://ahilallevas.test", follow_redirects=False)
        client.cookies.set(auth.COOKIE_SESION, token)
        return uid, client

    def csrf(self, client) -> str:
        return re.search(r'name="csrf" value="([^"]+)"', client.get("/grupos/nuevo").text).group(1)

    def group(self, name: str, admin_uid: int, *others: int) -> int:
        with self.sessions() as db:
            group = Grupo(nombre=name)
            db.add(group)
            db.flush()
            for index, uid in enumerate((admin_uid, *others)):
                db.add(MiembroGrupo(grupo_id=group.id, usuario_id=uid, rol="admin" if index == 0 else "miembro"))
            db.commit()
            return group.id

    def run(self, uid: int, day: int, km: float, key: str) -> None:
        with self.sessions() as db:
            db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave=key, contenido={
                "startTimeLocal": f"2026-11-{day:02d}T07:00:00", "activityType": {"typeKey": "running"}, "distance": km * 1000,
                "duration": 1800}))
            db.commit()

    def trip(self, client, route: str = DEFAULT_ROUTE) -> None:
        reply = client.post("/api/viaje/elegir", data={"csrf": self.csrf(client), "pais": "yucatan", "ruta": route})
        assert reply.status_code == 200, reply.text

    def group_trip(self, client, group_id: int, route: str = DEFAULT_ROUTE) -> None:
        reply = client.post(f"/api/grupos/{group_id}/viaje/elegir", data={"csrf": self.csrf(client), "pais": "yucatan", "ruta": route})
        assert reply.status_code == 200, reply.text

    def say(self, client, group_id: int, text: str) -> None:
        reply = client.post(f"/api/grupos/{group_id}/chat", data={"csrf": self.csrf(client), "texto": text})
        assert reply.status_code == 200, reply.text

    def capture(self, client, group_ids=()) -> dict:
        """The GET answers the site asks for on Viajes, as they are."""
        urls = ["/data.json", "/api/viaje", "/api/grupos", "/api/invitaciones"]
        for gid in group_ids:
            urls += [f"/api/grupos/{gid}", f"/api/grupos/{gid}/viaje"]
        out = {}
        for url in urls:
            reply = client.get(url)
            if reply.status_code == 200 and "json" in reply.headers.get("content-type", ""):
                out[url] = reply.json()
        assert "/data.json" in out and "/api/grupos" in out, list(out)
        return out


def viajes_worlds() -> dict:
    """The five states of the Viajes screen, one invented person each (`name` is what the page greets)."""
    world = World()
    out = {}

    # with a route (personal): Ana is on her own trip and has no group yet
    ana, cl_ana = world.person("Ana", with_data=True)
    world.trip(cl_ana)
    world.run(ana, 24, 6.0, "a1")
    out["personal"] = ("Ana", world.capture(cl_ana), [])

    # with a route (group): Beto's group walks together and the chat has messages; he is not on a trip of his own
    beto, cl_beto = world.person("Beto")
    caro, cl_caro = world.person("Caro")
    dani, cl_dani = world.person("Dani")
    paseadores = world.group("Los Paseadores", beto, caro, dani)
    world.group_trip(cl_beto, paseadores)
    world.run(beto, 23, 7.0, "b1")
    world.run(caro, 24, 5.0, "c1")
    world.run(dani, 25, 4.0, "d1")
    world.say(cl_caro, paseadores, "¡Hoy salí a caminar con el perro!")
    world.say(cl_dani, paseadores, "Qué padre, yo corro mañana temprano")
    world.say(cl_caro, paseadores, "Les guardo lugar en el desayuno 🥞")
    out["grupo"] = ("Beto", world.capture(cl_beto, [paseadores]), [paseadores])

    # without a route: Eli is in a group that has not chosen one, and has no trip of her own
    eli, cl_eli = world.person("Eli")
    fran, _ = world.person("Fran")
    sin_ruta = world.group("Las Madrugadoras", eli, fran)
    out["sin_ruta"] = ("Eli", world.capture(cl_eli, [sin_ruta]), [sin_ruta])

    # without a group and without a trip
    gabi, cl_gabi = world.person("Gabi")
    out["sin_grupo"] = ("Gabi", world.capture(cl_gabi), [])

    # several trips: Hugo has his own trip and two groups with routes (selector)
    hugo, cl_hugo = world.person("Hugo", with_data=True)
    ines, cl_ines = world.person("Inés")
    world.trip(cl_hugo)
    world.run(hugo, 24, 5.0, "h1")
    amigos = world.group("Los Amigos", hugo, ines)
    colegas = world.group("Vecinos del parque", ines, hugo)
    world.group_trip(cl_hugo, amigos)
    world.group_trip(cl_ines, colegas, "izamal")
    world.run(ines, 24, 5.0, "i1")
    world.say(cl_ines, amigos, "Nos vemos el sábado")
    out["varios"] = ("Hugo", world.capture(cl_hugo, [amigos, colegas]), [amigos, colegas])
    return out


# ── the other pieces of the page ──
def pulse_page() -> str:
    """The `<main>` of /fc/inicio as the real template renders it (with an invented person), without scripts or the CSRF value."""
    world = World()
    _, client = world.person("Ivo", with_data=True)
    reply = client.get("/fc/inicio?desde=entreno")
    assert reply.status_code == 200, reply.status_code
    main = re.search(r"<main[^>]*>(.*?)</main>", reply.text, re.DOTALL).group(1)
    main = re.sub(r"<script.*?</script>", "", main, flags=re.DOTALL)
    main = re.sub(r'(name="csrf" value=")[^"]*"', r'\1"', main)
    return main.replace('action="/fc/inicio"', 'action="#"')


def photo_uri() -> str:
    """A generated picture (soft gradient with a lighter blob) to stand in for a profile photo."""
    import io

    from PIL import Image, ImageDraw
    size = 96
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    for y in range(size):
        for x in range(size):
            pixels[x, y] = (60 + x, 120 + y // 2, 200 - x // 2)
    ImageDraw.Draw(image).ellipse((24, 30, 72, 90), fill=(236, 206, 170))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def assets() -> dict:
    """The files the site asks for by absolute path, as data URIs (the page never asks the network for any)."""
    mimes = {".svg": "image/svg+xml", ".png": "image/png"}
    out = {}
    for name in ("logo.svg", "logo-carga.svg", "logo-suelto.svg", "logo-carga-suelto.svg", "favicon.svg", "favicon-32.png", "icono-512.png", "icono-192.png", "icono-maskable-512.png",
                 "apple-touch-icon.png"):
        raw = (SITE / name).read_bytes()
        out["/" + name] = f"data:{mimes[Path(name).suffix]};base64," + base64.b64encode(raw).decode()
    out["photo"] = photo_uri()
    return out


def map_payload() -> dict:
    """One trip in progress (Yucatán, half way) made by the real Python, as the maps sample does."""
    data = muestra_mapas.payloads()
    return data["running"]["yucatan"]


SCRIPTS = (
    "base.js", "iconos.js", "charts.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js",
    "componentes_chat.js", "arte.js", "celebraciones.js", "vestuario.js", "corredor.js", "mascotas.js", "bailes.js", "viaje_dibujos.js",
    "viaje_hoy.js", "escenas.js", "escenas_yucatan.js", "escenas_holanda.js", "escenas_camino_primitivo.js", "mapa_camara.js",
    "mapa_vida.js", "mapa_vida_yucatan.js", "mapa_vida_holanda.js", "mapa_vida_camino_primitivo.js", "viaje_mapa.js", "viaje_pasaporte.js",
    "viaje.js", "celebra_hoy.js", "notif.js", "app.js", "vista_semanas.js", "vista_comun.js", "vista_plan.js", "vista_progreso.js",
    "vista_grupo.js",    "vista_chat.js", "vista_feed.js", "vista_actividades.js", "vista_sueno.js", "vista_viajes.js",
)
STYLES = ("tokens.css", "componentes.css", "styles.css", "viaje.css")
EXTRA_STYLES = (ROOT / "web" / "estaticos" / "paginas.css",)

# Before any site script: storage in memory, no service worker, no navigation, assets as data URIs and a `fetch` that only answers
# what the page carries.
STUBS = r"""
(() => {
  const data = JSON.parse(document.getElementById("demo-data").textContent);
  const memory = new Map();
  const store = {
    getItem: (key) => (memory.has(key) ? memory.get(key) : null),
    setItem: (key, value) => { memory.set(key, String(value)); },
    removeItem: (key) => { memory.delete(key); },
    clear: () => { memory.clear(); },
  };
  const replace = (target, name, value) => {
    try { Object.defineProperty(target, name, { configurable: true, value }); } catch (e) { /* the browser keeps its own */ }
  };
  replace(window, "localStorage", store);
  replace(window, "sessionStorage", store);
  const idle = new Promise(() => {});
  const noWorker = { addEventListener() {}, register: () => idle, getRegistration: () => Promise.resolve(undefined), ready: idle };
  if (typeof navigator !== "undefined") replace(navigator, "serviceWorker", noWorker);
  window.scrollTo = () => {};
  try { history.replaceState = () => {}; history.pushState = () => {}; } catch (e) { /* the browser keeps its own */ }
  // «/logo.svg» and the like: never asked to the network, always the data URI
  const assets = data.assets;
  window.demoAssets = assets;
  const plainSet = Element.prototype.setAttribute;
  Element.prototype.setAttribute = function setAttribute(name, value) {
    const known = this.tagName === "IMG" && name === "src" && assets[value];
    return plainSet.call(this, name, known || value);
  };
  window.demoAnswers = {};
  const answer = (body, status) => Promise.resolve({
    ok: status === 200, status, headers: { get: () => "application/json" },
    json: async () => body, text: async () => JSON.stringify(body), clone() { return this; },
  });
  window.fetch = (url, options = {}) => {
    const address = String(url).split("?")[0];
    const method = options.method || "GET";
    if (address.endsWith("i18n/es.json")) return answer(data.texts, 200);
    if (method === "POST" && address === "/avisos/ocultar") return answer({ ok: true }, 200);
    if (method === "GET" && window.demoAnswers[address]) return answer(window.demoAnswers[address], 200);
    return answer({ error: "Es solo una muestra: aquí no se guarda nada." }, 404);
  };
  document.addEventListener("click", (event) => {
    const link = event.target && event.target.closest ? event.target.closest("a") : null;
    if (link && !(link.getAttribute("href") || "").startsWith("#pulso")) event.preventDefault();
  });
  document.addEventListener("submit", (event) => event.preventDefault());
})();
"""

MOUNT = r"""
(async () => {
  const data = JSON.parse(document.getElementById("demo-data").textContent);
  window.RUTA_I18N = "";
  await cargarIdioma("es");
  const box = (id) => document.getElementById(id);
  const wait = (ms) => new Promise((done) => setTimeout(done, ms));
  const root = document.documentElement;
  const section = (id, paint) => {
    try {
      paint(box(id));
    } catch (e) {
      console.error(`demo ${id}: ${(e && e.stack) || e}`);
      box(id).textContent = "No se pudo dibujar esta parte.";
    }
  };
  const labelled = (label, ...nodes) => h("div", { class: "demo-item" }, h("h3", {}, label), ...nodes);

  // ── light / dark ──
  const themeNow = () => root.getAttribute("data-theme");
  let paintHeader = () => {};
  let paintColors = () => {};
  const setTheme = (theme) => {
    root.setAttribute("data-theme", theme);
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (meta) meta.setAttribute("content", theme);
    paintHeader();
    paintColors();
    box("demo-switch").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.id === theme)));
  };
  window.demoSetTheme = setTheme;
  box("demo-switch").replaceChildren(DS.segmento({
    etiqueta: "Tema", modo: "grupo", activo: themeNow(), onCambio: (id) => setTheme(id),
    opciones: [{ id: "light", texto: "Claro «Arena»" }, { id: "dark", texto: "Oscuro" }],
  }));

  // ── 1. logo ──
  section("demo-logo", (host) => {
    const img = (src, size, extra) => h("img", { src, width: size, height: size, alt: "", class: extra || null });
    const animated = h("img", { src: "/logo-carga-suelto.svg", width: 96, height: 96, alt: "", class: "demo-carga" });
    let round = 0;
    const replay = () => {
      round += 1;
      const text = decodeURIComponent(escape(atob(data.assets["/logo-carga-suelto.svg"].split(",")[1])));
      animated.setAttribute("src", `data:image/svg+xml;base64,${btoa(unescape(encodeURIComponent(`${text}<!-- ${round} -->`)))}`);
    };
    host.append(
      labelled("Grande", h("div", { class: "demo-logo-grande" }, img("/icono-512.png", 512))),
      h("div", { class: "demo-fila" },
        labelled("Suelto (en la app)", img("/logo-suelto.svg", 60)),
        labelled("Con cuadro (solo íconos)", img("/logo.svg", 60)),
        labelled("Chico", img("/favicon.svg", 32)),
        labelled("Pestaña", img("/favicon-32.png", 32)),
        labelled("Ícono de la app", h("span", { class: "demo-mascara" }, img("/icono-maskable-512.png", 64)))),
      labelled("Cuando carga", animated, h("div", {}, DS.boton("↻ Repetir", { variante: "sec", chico: true, onclick: replay }))));
  });

  // ── 2. header ──
  section("demo-header", (host) => {
    paintHeader = () => {
      host.replaceChildren(DS.encabezado({
        nombre: T("sitio.titulo_defecto"), actualizado: "Actualizado hace 2 h", conAyuda: true, conMenu: true,
        tema: themeNow() === "light" ? "claro" : "oscuro", onTema: () => setTheme(themeNow() === "light" ? "dark" : "light"),
      }));
    };
    paintHeader();
  });

  // ── 3. monitos with a face ──
  section("demo-monitos", (host) => {
    // Each figure is drawn the way its real caller does: «Mi monito» as `tuMonitoNodo` (vista_viajes.js: viewBox -50 -90 100 96 filling the
    // `.tv-mono` box, no `alto`); the rest as the Hoy card (viaje_hoy.js: 1 px per unit, scale K = 0.62, SEP 27 / 21, no `alto`).
    const HOY_K = 0.62;
    const HOY_SEP = { 1: 0, 3: 27, 5: 21 };
    const draw = (kind, count, who) => {
      const svg = sv("svg", { "aria-hidden": "true", class: "demo-monito" });
      const crowd = Array.from({ length: count }, (_, i) => ({ ...who, color: `var(--viaje-g${(i % 12) + 1})` }));
      if (kind === "figura") {
        svg.setAttribute("viewBox", "-50 -90 100 96");
        const figure = CORREDOR.figura(svg, { ...who });
        figure.coloca(0, 0, 1, 1);
        figure.pose("quieto");
        return h("div", { class: "tv-mono demo-tv-mono" }, svg);
      }
      const sep = HOY_SEP[count];
      const area = CORREDOR.caja(count, 0, HOY_K, sep || null);
      const pad = 4;
      svg.setAttribute("viewBox", `${area.x0 - pad} ${area.y0 - pad} ${area.x1 - area.x0 + 2 * pad} ${area.y1 - area.y0 + 2 * pad}`);
      svg.style.width = `${area.x1 - area.x0 + 2 * pad}px`;
      svg.style.height = `${area.y1 - area.y0 + 2 * pad}px`;
      const figure = count === 1 ? CORREDOR.monito(svg, { ...who }) : CORREDOR.peloton(svg, crowd, 0, sep);
      figure.coloca(0, 0, HOY_K, 1);
      figure.pose("quieto");
      return svg;
    };
    const plain = { reloj: false, viste: [] };
    const withPhoto = { ...plain, foto: data.assets.photo };
    host.append(
      labelled("«Mi monito», grande", draw("figura", 1, plain)),
      h("div", { class: "demo-fila" },
        labelled("En la tarjeta de Hoy", draw("monito", 1, plain)),
        labelled("Con foto", draw("monito", 1, withPhoto))),
      labelled("Grupo de 3 (Hoy)", draw("peloton", 3, plain)),
      labelled("Grupo de 5 (Hoy, sin cara)", draw("peloton", 5, plain)));
  });

  // ── 4. Viajes: the screen as it paints, one invented person per state ──
  const app = box("app");
  const resetGroups = () => {
    grupoCache.lista = null;
    grupoCache.grupos = {};
    grupoCache.vuelo = null;
    sessionStorage.clear();
  };
  const everyGroup = { lista: [], grupos: {} };
  const loadWorld = (key, reset = true) => {
    const [name, answers] = data.worlds[key];
    window.demoAnswers = answers;
    datos = answers["/data.json"];
    app.dataset.nombre = name;
    app.dataset.grupos = String(Object.keys(answers).filter((url) => /^\/api\/grupos\/\d+$/.test(url)).length);
    app.dataset.entreno = datos.ui.entreno ? "1" : "0";
    if (reset) resetGroups();
    return datos;
  };
  const states = [
    ["personal", "Con ruta, tu viaje"],
    ["grupo", "Con ruta, en grupo"],
    ["sin_ruta", "Sin ruta"],
    ["sin_grupo", "Sin grupo"],
    ["varios", "Varios viajes"],
  ];
  const stages = [];
  for (const [key, label] of states) {
    const stage = h("section", { class: "vista demo-stage", id: "vista-viaje" });
    const selector = h("div", { id: "selector-grupos" });
    box("demo-viajes").append(h("div", { class: "demo-item" }, h("h3", {}, label), stage, selector));
    stages.push([stage, selector]);
  }
  for (const [index, [key]] of states.entries()) {
    const [stage, selector] = stages[index];
    try {
      loadWorld(key);
      renderSencillo();
      await wait(350);
    } catch (e) {
      console.error(`demo viajes ${key}: ${(e && e.stack) || e}`);
      stage.textContent = "No se pudo dibujar esta parte.";
    }
    if (index < states.length - 1) {
      stage.removeAttribute("id");
      selector.removeAttribute("id");
    }
  }
  document.body.classList.remove("con-selector");
  // every group of every state stays known (ids never repeat), so a chat opened in any state still has its messages
  for (const [, answers] of Object.values(data.worlds)) {
    everyGroup.lista.push(...(answers["/api/grupos"] || []));
    for (const [url, body] of Object.entries(answers)) if (/^\/api\/grupos\/\d+$/.test(url)) everyGroup.grupos[url.split("/").pop()] = body;
  }
  grupoCache.lista = everyGroup.lista;
  grupoCache.grupos = everyGroup.grupos;

  // ── 5. map ──
  section("demo-mapa", (host) => {
    VIAJE.pintar(host, data.map, { url: "/api/viaje/elegir", csrf: "" });
  });

  // ── 6. Entreno ──
  const hoyDatos = loadWorld("varios", false);
  const hoy = h("section", { class: "vista demo-stage", id: "vista-hoy" });
  box("demo-entreno").append(hoy);
  try {
    app.dataset.nombre = "Hugo";
    renderHoy(hoyDatos);
    await wait(200);
  } catch (e) {
    console.error(`demo entreno: ${(e && e.stack) || e}`);
    hoy.textContent = "No se pudo dibujar esta parte.";
  }
  hoy.removeAttribute("id");
  const askHost = h("section", { class: "vista demo-stage" });
  box("demo-entreno").append(labelled("La pregunta, una sola vez", askHost));
  const paintAsk = () => {
    const base = JSON.parse(JSON.stringify(hoyDatos));
    base.ui = { ...base.ui, pedir_nacimiento: true, fc_inicio_url: "#pulso", avisos: { ...(base.ui.avisos || {}), pedir_pulso: "demo" } };
    datos = base;
    app.dataset.csrf = "demo";
    const card = tarjetaPedirAnio();
    const ask = card && [...card.querySelectorAll("button")].find((b) => b.textContent === T("sitio.zonas.pedir_boton"));
    if (ask) {   // here «Poner mi año» only shows the page it leads to (section 8)
      const copy = ask.cloneNode(true);
      copy.addEventListener("click", () => box("demo-pulso").scrollIntoView({ behavior: "smooth" }));
      ask.replaceWith(copy);
    }
    askHost.replaceChildren(...(card ? [card] : [DS.boton("↻ Volver a ver la pregunta", {
      variante: "sec", chico: true, onclick: () => { app.dataset.avisosOcultos = "{}"; paintAsk(); } })]));
    datos = hoyDatos;
  };
  window.repintarVistas = () => paintAsk();
  app.dataset.avisosOcultos = "{}";
  paintAsk();

  // ── 7. festejo ──
  section("demo-festejo", (host) => {
    const stamp = { id: "yucatan/progreso/p", nombre: "Progreso", dibujo: "faro", hecho: true, grupo: false, dorado: false, numero: null };
    const arrival = () => CELEBRA.tarjeta({
      titulo: T("sitio.celebra.t_llegaste", { ruta: "Progreso", n: 2 }), lineas: [],
      filas: [
        { id: "sello:p-progreso-ida-1", texto: T("sitio.celebra.l_sello", { ruta: "Progreso" }), sello: stamp,
          href: "#viaje/mio/pasaporte", ver: T("sitio.celebra.ver_pasaporte") },
        { id: "premio_yucatan_baile1", texto: "Baile de Yucatán 1", href: "#monito/yucatan", ver: T("sitio.celebra.ver") },
      ],
      escena: CELEBRA.escena("cosa", { nuevas: ["premio_yucatan_baile1"], nombres: ["Baile de Yucatán 1"], viste: [] }),
      onCerrar: () => setTimeout(() => host.append(arrival().nodo), 900) });
    const session = () => CELEBRA.tarjeta({
      titulo: T("sitio.celebra.t_sesion"),
      lineas: [T("sitio.celebra.l_hecha", { nombre: "Fácil", min: 32 }), T("sitio.celebra.l_llevas", { n: 3, total: 4 })],
      escena: CELEBRA.escena("sesion", {}), onCerrar: () => setTimeout(() => host.append(session().nodo), 900) });
    host.append(arrival().nodo, session().nodo);
  });

  // ── 8. heart-rate question ──
  section("demo-pulso", (host) => { host.innerHTML = data.pulse; });

  // ── 9. colours ──
  section("demo-colores", (host) => {
    const NAMES = ["page", "surface", "ink", "ink-2", "muted", "grid", "accent", "festejo", "festejo-bg"];
    paintColors = () => {
      const style = getComputedStyle(root);
      host.replaceChildren(...NAMES.map((name) => h("div", { class: "demo-color" },
        h("span", { class: "demo-muestra", style: `background: var(--${name})` }),
        h("span", { class: "demo-nombre" }, `--${name}`),
        h("span", { class: "demo-valor" }, style.getPropertyValue(`--${name}`).trim()))));
    };
    paintColors();
  });
  window.demoReady = true;
})();
"""

PAGE_CSS = """
body { display: block; min-height: 0; padding: 0 0 48px; }
body.con-selector { padding-bottom: 48px; }
#app.demo { max-width: 390px; margin-inline: auto; padding-inline: 12px; box-sizing: border-box; }
.demo-top { position: sticky; top: 0; z-index: 30; background: var(--page); padding: var(--space-12) 12px var(--space-8);
  max-width: 390px; margin-inline: auto; box-sizing: border-box; display: grid; gap: var(--space-8); }
.demo-top h1 { font-size: 18px; line-height: 24px; margin: 0; }
.demo h2 { font-size: 17px; line-height: 23px; margin: var(--space-32) 0 var(--space-8); }
.demo h3 { font-size: 13px; line-height: 18px; margin: var(--space-16) 0 var(--space-8); color: var(--ink-2); font-weight: 600; }
.demo-fila { display: flex; flex-wrap: wrap; gap: var(--space-16); align-items: flex-end; }
.demo-item > h3:first-child { margin-top: var(--space-12); }
.demo-logo-grande img { width: 100%; max-width: 512px; height: auto; display: block; }
.demo-mascara { display: inline-block; width: 64px; height: 64px; border-radius: 50%; overflow: hidden; }
.demo-mascara img { display: block; width: 100%; height: 100%; }
.demo-carga { display: block; }
.demo-monito { display: block; overflow: visible; }
.demo-tv-mono { width: min(100%, 320px); }
.demo-stage { margin-top: 0; }
#app.demo #selector-grupos, #app.demo .demo-item > div:not(.vista):not([class]) { position: static; inset: auto; }
.demo-color { display: grid; grid-template-columns: 44px 1fr auto; gap: var(--space-12); align-items: center; padding: var(--space-4) 0; }
.demo-muestra { width: 44px; height: 32px; border-radius: var(--radius-8, 8px); box-shadow: inset 0 0 0 1px var(--ring); }
.demo-nombre { font-weight: 600; }
.demo-valor { color: var(--muted); font-variant-numeric: tabular-nums; }
"""

SECTIONS = (
    ("1. El logo", "demo-logo"), ("2. El encabezado", "demo-header"), ("3. Los monitos con carita", "demo-monitos"),
    ("4. Viajes", "demo-viajes"), ("5. El mapa", "demo-mapa"), ("6. Entreno", "demo-entreno"), ("7. Un festejo", "demo-festejo"),
    ("8. La pregunta del pulso", "demo-pulso"), ("9. Los colores", "demo-colores"),
)

INIT_THEME = """
(() => {
  const forced = /[?&]tema=(claro|oscuro)/.exec(location.search);
  const light = forced ? forced[1] === "claro" : !!(window.matchMedia && matchMedia("(prefers-color-scheme: light)").matches);
  document.documentElement.setAttribute("data-theme", light ? "light" : "dark");
})();
"""


# what the Viajes and Hoy screens call from vistas.js (the boot file, which is not loaded: it would start the whole app)
VISTAS_STUBS = "const pintarPuntoViajes = () => {};\n"
VISTAS_FUNCTIONS = ("conNegritas",)


def function_source(source: str, name: str) -> str:
    """A top-level function of a site script, from its `function` line to the closing brace at column 0."""
    match = re.search(rf"^function {name}\(.*?^}}\n", source, re.MULTILINE | re.DOTALL)
    if match is None:
        raise SystemExit(f"vistas.js: function {name} not found")
    return match.group(0)


def stylesheet() -> str:
    font = base64.b64encode((SITE / "fuentes" / "Lexend-latin.woff2").read_bytes()).decode()
    css = "\n".join([*(((SITE / name).read_text()) for name in STYLES), *(path.read_text() for path in EXTRA_STYLES)])
    return css.replace('url("fuentes/Lexend-latin.woff2")', f'url("data:font/woff2;base64,{font}")') + PAGE_CSS


def inline(code: str) -> str:
    return "<script>\n" + code.replace("</script", "<\\/script") + "\n</script>\n"


def build() -> str:
    worlds = viajes_worlds()
    texts = json.loads((SITE / "i18n" / "es.json").read_text())
    data = {"worlds": {key: [name, answers] for key, (name, answers, _groups) in worlds.items()}, "texts": texts, "assets": assets(),
            "map": map_payload(), "pulse": pulse_page()}
    packed = json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str).replace("</", "<\\/")
    scripts = "".join(inline((SITE / name).read_text()) for name in SCRIPTS)
    boot = (SITE / "vistas.js").read_text()
    scripts += inline(VISTAS_STUBS + "".join(function_source(boot, name) for name in VISTAS_FUNCTIONS))
    body = "".join(f'<section class="demo-sec"><h2>{title}</h2><div id="{box_id}"></div></section>\n' for title, box_id in SECTIONS)
    return (
        '<!DOCTYPE html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n<meta name="color-scheme" content="dark light">\n'
        f"<title>{TITLE}</title>\n{inline(INIT_THEME)}<style>\n{stylesheet()}</style>\n</head>\n<body>\n"
        '<div class="demo-top"><h1>Muestra del rediseño</h1><div id="demo-switch"></div></div>\n'
        f'<main id="app" class="demo">\n{body}</main>\n'
        f'<script type="application/json" id="demo-data">{packed}</script>\n'
        f"{inline(STUBS)}{scripts}{inline(MOUNT)}"
        "</body>\n</html>\n"
    )


def main() -> None:
    import logging
    logging.disable(logging.CRITICAL)
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build())
    print(f"{out}: {out.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
