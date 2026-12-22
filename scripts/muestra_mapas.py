"""Builds one standalone HTML page that previews the trip maps with the REAL site code (site/*.js and *.css inlined) and payloads made by
the real Python (web/viaje.py, web/viaje_grupo.py) for INVENTED people in an in-memory database. It never reads `data`, `.env` or any
real database. The page needs no network and no storage, so it also runs inside a sandboxed iframe.

    .venv/bin/python scripts/muestra_mapas.py <output.html>
"""
import base64
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import web.app                                                                                  # noqa: E402,F401 (import order)
from web import viaje, viaje_estado, viaje_grupo                                                # noqa: E402
from web.db import crear_motor, crear_sesiones                                                      # noqa: E402
from web.modelos import ActividadManual, Base, Grupo, MiembroGrupo, Usuario                         # noqa: E402

SITE = ROOT / "site"
TITLE = "Muestra: los tres mapas con cosas para picar"
DESCRIPTION = "Los mapas de Tu viaje (Yucatán, Holanda y Camino de Santiago) con cosas que reaccionan al tocarlas, con personas inventadas."
TODAY = date(2026, 12, 1)
START = date(2026, 11, 2)
COUNTRIES = (("yucatan", "chichen"), ("holanda", "amsterdam"), ("camino_primitivo", "santiago"))
RUNNING = (("Ana", "yucatan", "chichen", 68), ("Luis", "holanda", "amsterdam", 38), ("Sofía", "camino_primitivo", "santiago", 162))
GROUP_ROUTE = ("yucatan", "cancun")
GROUP_KM = (("Ana", 64), ("Luis", 47), ("Sofía", 36), ("Diego", 21))

# load order of the site: the helpers first, then what draws, then the screens
SCRIPTS = (
    "base.js", "iconos.js", "charts.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js",
    "componentes_chat.js", "vestuario.js", "corredor.js", "mascotas.js", "bailes.js", "viaje_dibujos.js", "viaje_hoy.js", "escenas.js",
    "escenas_yucatan.js", "escenas_holanda.js", "escenas_camino_primitivo.js", "mapa_camara.js", "mapa_vida.js", "mapa_vida_yucatan.js",
    "mapa_vida_holanda.js", "mapa_vida_camino_primitivo.js", "viaje_mapa.js", "viaje_pasaporte.js", "viaje.js",
)
STYLES = ("tokens.css", "componentes.css", "styles.css", "viaje.css")


# ── invented people and their payloads ──
def fake_request() -> SimpleNamespace:
    now = datetime(TODAY.year, TODAY.month, TODAY.day, 18, 0, tzinfo=timezone.utc)
    return SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(reloj=lambda: now)), state=SimpleNamespace(idioma="es"))


def add_person(db, name: str) -> Usuario:
    person = Usuario(correo=f"{len(db.query(Usuario).all())}@example.invalid", nombre=name, apellido="Muestra")
    db.add(person)
    db.commit()
    return person


def add_km(db, person: Usuario, km: float, first_day: date = START) -> None:
    """`km` split in runs of at most 12 km, one per day from `first_day`."""
    day = first_day.toordinal()
    left = km
    while left > 0:
        run = min(left, 12)
        db.add(ActividadManual(usuario_id=person.id, fecha=date.fromordinal(day), tipo="correr", distancia_m=int(run * 1000), duracion_s=3600))
        left -= run
        day += 1
    db.commit()


def clean(payload: dict, route_id: str | None = None) -> dict:
    """Without the passport (its screen is not part of this preview); `route_id` is the one the selector opens with."""
    out = {key: value for key, value in payload.items() if key != "pasaporte"}
    if route_id:
        out["recomendada"] = route_id
    return out


def payloads() -> dict:
    engine = crear_motor("sqlite://")
    Base.metadata.create_all(engine)
    request = fake_request()
    with crear_sesiones(engine)() as db:
        looking = add_person(db, "Caro")
        choosing = {pais: clean(viaje.armar(db, request, looking, pais), route) for pais, route in COUNTRIES}

        running, today_card = {}, None
        for name, pais, route, km in RUNNING:
            person = add_person(db, name)
            viaje_estado.empezar(db, person, pais, route, START)
            add_km(db, person, km)
            running[pais] = clean(viaje.armar(db, request, person))
            if today_card is None:
                today_card = viaje_estado.para_hoy(db, person, TODAY, set(), True, "es")

        group = Grupo(nombre="Los Paseadores")
        db.add(group)
        db.commit()
        members = []
        for index, (name, _km) in enumerate(GROUP_KM):
            person = add_person(db, name)
            db.add(MiembroGrupo(grupo_id=group.id, usuario_id=person.id, rol="admin" if index == 0 else "miembro"))
            members.append(person)
        db.commit()
        viaje_grupo.elegir(db, group.id, *GROUP_ROUTE, START)
        db.commit()
        for person, (_name, km) in zip(members, GROUP_KM):
            add_km(db, person, km)
        together = clean(viaje_grupo.armar(db, request, members[0], group, True))
    return {"choosing": choosing, "running": running, "group": together, "groupId": group.id, "today": today_card}


# ── «Aquí puedes picar» ──
def art_names() -> tuple[set, set]:
    """(drawings of the extras, "dibujo:reaccion" of the places) that have art in the site."""
    source = "".join(path.read_text() for path in sorted(SITE.glob("mapa_vida_*.js")))
    drawings = set(re.findall(r"^\s+(\w+): \{ size:", source, re.MULTILINE))
    places = set(re.findall(r'^\s+"(\w+:\w+)": \{', source, re.MULTILINE))
    return drawings, places


def tappable(payload: dict, route: dict) -> dict:
    """{places: [names], things: [names], surprises: n} that the map of `route` shows (whole and close views together)."""
    drawings, places = art_names()
    view = route["vista"]
    life = payload["mapa"].get("vida", [])
    shown = sorted(set(view.get("vida", [])) | set(view.get("vida_cerca", [])))
    painted = [life[i] for i in shown if life[i]["dibujo"] in drawings]
    stops = [payload["mapa"]["inicio"], *route["paradas"]]
    return {
        "places": [s["nombre"] for s in stops if f"{s['dibujo']}:{s.get('reaccion')}" in places],
        "things": [item["nombre"] for item in painted if "sorpresa" not in item],
        "surprises": sum("sorpresa" in item for item in painted),
    }


def tap_lines(data: dict) -> dict:
    """The line under each map, by route id."""
    out = {}
    for payload in [*data["choosing"].values(), *data["running"].values(), data["group"]]:
        for route in payload["rutas"]:
            found = tappable(payload, route)
            names = ", ".join([*found["places"], *found["things"]])
            extra = found["surprises"]
            surprises = f" y {extra} sorpresa{'s' if extra != 1 else ''}" if extra else ""
            out[route["id"]] = f"Aquí puedes picar: {names}{surprises}."
    return out


# ── the page ──
# Before any site script: storage in memory (a sandboxed iframe may throw on the real one), no service worker, and a `fetch` that only
# answers what the page carries. Anchors never navigate.
STUBS = """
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
  if (typeof navigator !== "undefined") replace(navigator, "serviceWorker", undefined);
  const answer = (body, status) => Promise.resolve({
    ok: status === 200, status, headers: { get: () => "application/json" },
    json: async () => body, text: async () => JSON.stringify(body), clone() { return this; },
  });
  window.fetch = (url, options = {}) => {
    const address = String(url);
    if (address.endsWith("i18n/es.json")) return answer(data.texts, 200);
    const country = (address.match(/^\\/api\\/viaje\\?pais=(\\w+)$/) || [])[1];
    if (country && (options.method || "GET") === "GET" && data.choosing[country]) return answer(data.choosing[country], 200);
    return answer({ error: "Es solo una muestra: aquí no se guarda nada." }, 400);
  };
  document.addEventListener("click", (event) => {
    const link = event.target && event.target.closest ? event.target.closest("a") : null;
    if (link) event.preventDefault();
  });
})();
"""

# what the Today card needs from app.js, which is not loaded (it would start the whole app)
APP_STUBS = """
const cargarViajeHoy = () => Promise.resolve();
const hayMascota = () => false;
const ui = () => ({});
"""

MOUNT = """
(async () => {
  const data = JSON.parse(document.getElementById("demo-data").textContent);
  window.RUTA_I18N = "";
  await cargarIdioma("es");
  const box = (id) => document.getElementById(id);

  /** Writes (or updates) under the map the line of the route on screen. */
  function annotate(root) {
    const card = root.querySelector(".v-card");
    const panel = card && card.querySelector(".v-panel.on");
    if (!panel) return;
    let line = card.querySelector(".demo-tap");
    if (!line) {
      line = h("p", { class: "demo-tap" });
      (card.querySelector(".mv-strip") || card.querySelector(".v-mapa")).after(line);
    }
    line.textContent = data.lines[panel.getAttribute("data-ruta")] || "";
  }
  function watch(root) {
    annotate(root);
    root.addEventListener("click", () => { setTimeout(() => annotate(root), 0); setTimeout(() => annotate(root), 300); });
  }
  const section = (id, paint) => {
    try {
      const root = box(id);
      paint(root);
      watch(root);
    } catch (e) {
      console.error(`preview ${id}: ${(e && e.stack) || e}`);
      box(id).textContent = "No se pudo dibujar esta parte.";
    }
  };

  section("demo-today", (root) => {
    const card = tarjetaCamino(data.today);
    root.append(card);
    VIAJE_HOY.pintar(card, data.today, null);
  });
  Object.entries(data.choosing).forEach(([country, payload]) => {
    section(`demo-choose-${country}`, (root) => VIAJE.pintar(root, payload, { url: "/api/viaje/elegir", csrf: "" }));
  });
  Object.entries(data.running).forEach(([country, payload]) => {
    section(`demo-run-${country}`, (root) => VIAJE.pintar(root, payload, { url: "/api/viaje/elegir", csrf: "" }));
  });
  section("demo-group", (root) => VIAJE.pintarGrupo(root, data.group, { url: `/api/grupos/${data.groupId}/viaje/elegir`, csrf: "" }));
})();
"""

PAGE_CSS = """
body { display: block; min-height: 0; padding: 16px 12px 48px; }
.demo { max-width: 390px; margin-inline: auto; }
.demo h1 { font-size: 20px; line-height: 26px; margin: 0 0 var(--space-8); }
.demo h2 { font-size: 17px; line-height: 23px; margin: var(--space-32) 0 var(--space-4); }
.demo h3 { font-size: 14px; margin: var(--space-20) 0 var(--space-8); }
.demo .demo-where { color: var(--ink2); margin: 0 0 var(--space-12); }
.demo-tap { color: var(--ink2); font-size: 12.5px; line-height: 17px; margin: var(--space-4) var(--space-12); }
"""

SECTIONS = (
    ("1. Tarjeta de Hoy / Viajes", "Sale en Hoy y en Viajes mientras vas en una ruta. No cambia: va aquí solo como contexto.",
     (("demo-today", ""),)),
    ("2. Al escoger ruta", "Sale en Tu viaje antes de empezar (o al terminar una ruta). Toca otra ruta para ver su mapa.",
     (("demo-choose-yucatan", "Yucatán"), ("demo-choose-holanda", "Holanda"), ("demo-choose-camino_primitivo", "Camino de Santiago"))),
    ("3. Tu ruta en curso", "Sale en Tu viaje cuando ya vas en camino. El Camino abre acercado: arrastra el mapa hacia cualquier lado o toca «Ver todo».",
     (("demo-run-yucatan", "Yucatán, a media ruta"), ("demo-run-holanda", "Holanda, a media ruta"),
      ("demo-run-camino_primitivo", "Camino Primitivo completo"))),
    ("4. Viaje de grupo", "Sale en Juntos, dentro del grupo, en Viaje. Cada quien pinta su tramo con su color.",
     (("demo-group", ""),)),
)


def function_source(source: str, name: str) -> str:
    """A top-level function of a site script, from its `function` line to the closing brace at column 0."""
    match = re.search(rf"^function {name}\(.*?^}}\n", source, re.MULTILINE | re.DOTALL)
    if match is None:
        raise SystemExit(f"app.js: function {name} not found")
    return match.group(0)


def stylesheet() -> str:
    font = base64.b64encode((SITE / "fuentes" / "Lexend-latin.woff2").read_bytes()).decode()
    css = "\n".join((SITE / name).read_text() for name in STYLES)
    return css.replace('url("fuentes/Lexend-latin.woff2")', f'url("data:font/woff2;base64,{font}")') + PAGE_CSS


def inline(code: str) -> str:
    return "<script>\n" + code.replace("</script", "<\\/script") + "\n</script>\n"


def body_sections() -> str:
    out = []
    for title, where, boxes in SECTIONS:
        out.append(f'<h2>{title}</h2>\n<p class="demo-where">{where}</p>\n')
        for box_id, subtitle in boxes:
            heading = f"<h3>{subtitle}</h3>\n" if subtitle else ""
            out.append(f'{heading}<div id="{box_id}"></div>\n')
    return "".join(out)


def build() -> str:
    data = payloads()
    texts = json.loads((SITE / "i18n" / "es.json").read_text())
    data["texts"] = {key: value for key, value in texts.items() if "http" not in value}
    data["lines"] = tap_lines(data)
    packed = json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str).replace("</", "<\\/")
    app = (SITE / "app.js").read_text()
    today = APP_STUBS + function_source(app, "renglonPie") + function_source(app, "tarjetaCamino")
    scripts = "".join(inline((SITE / name).read_text()) for name in SCRIPTS)
    return (
        '<!DOCTYPE html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<meta name="claude:search" content="{DESCRIPTION}">\n<title>{TITLE}</title>\n'
        f"<style>\n{stylesheet()}</style>\n</head>\n<body>\n"
        '<main class="demo">\n<h1>Los tres mapas</h1>\n'
        '<p class="demo-where">Las personas y los kilómetros son inventados. Toca los dibujos y los lugares de los mapas.</p>\n'
        f"{body_sections()}</main>\n"
        f'<script type="application/json" id="demo-data">{packed}</script>\n'
        f"{inline(STUBS)}{scripts}{inline(today)}{inline(MOUNT)}"
        "</body>\n</html>\n"
    )


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: muestra_mapas.py <output.html>")
    out = Path(sys.argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build())
    print(f"{out}: {out.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
