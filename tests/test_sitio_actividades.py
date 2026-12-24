"""My activities on the site (A2): the card on Entreno › Semana, the #actividades view and the button on one's own profile. The whole
site runs in node (tests/dom_sitio.js) with invented data; a script taps around and reports what it sees."""
import json
import shutil

import pytest

from test_pantallas_node import Mundo, pintar

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sin node")

API = "/api/actividades"


def row(number, day, **extra):
    """An invented activity row, as the server sends it (without heart-rate detail values)."""
    detail = {"duracion_min": 30, "km": None, "ritmo_s": None, "ritmo_unidad": "km", "vel_kmh": None, "fc_prom": None, "fc_max": None,
              "kcal": None, "desnivel_m": None, "zonas": None, "te_aerobico": None, "te_anaerobico": None, "te_etiqueta": None,
              "cadencia": None, "ritmos_km": None, "pulso": None, "curva_fc": None}
    return {"fecha": day, "cat": "run", "nombre": f"Actividad {number}", "icono": "correr", "minutos": 30, "km": 5.0, "fc_prom": None,
            "carrera": False, "sesion": None, "partes": [], "detalle": detail, **extra}


@pytest.fixture
def site(web_ctx):
    """(run, data): `run(script)` paints the site with `data` as data.json (edit it first) and returns what the script returns."""
    world = Mundo(web_ctx)
    _, client = world.persona("Datos", con_datos=True)
    answers = world.capturar(client)
    data = answers["/data.json"]
    data["generado"] = "2026-11-25T12:00:00"
    data["ui"]["editar_manual"] = {"m1": "/actividad/1"}
    data["actividades_recientes"] = [
        row(1, "2026-11-25", manual=True, id="m1", sesion={"nombre": "Rodaje suave", "estado": "hecha"}),
        row(2, "2026-11-24", manual=True, desde_app=True, id="m2", km=None),
        row(3, "2025-12-30"), row(4, "2025-12-29")]

    def run(script, pages=None, route="#hoy"):
        answers.update(pages or {})
        result = pintar(answers, [route], guion=HELPERS + script)
        assert result["errores"] == [], "\n".join(result["errores"])[:3000]
        return result["guion"]
    return run, data


HELPERS = """
const all = (sel) => document.querySelectorAll(sel);
const texts = (sel) => all(sel).map((n) => n.textContent);
const go = async (hash) => {
  location.hash = hash;
  window.dispatchEvent(new Event("hashchange"));
  await asentar(40);
};
const tap = async (node) => {
  node.click();
  await asentar(40);
};
const option = (text) => all("#vista-actividades .segmento button").find((b) => b.textContent === text);
const asked = [];
const served = window.fetch;
const spy = () => { window.fetch = (url, o) => { asked.push(String(url)); return served(url, o); }; };
const answer = (body, status = 200) => ({ ok: status === 200, status, json: async () => body, clone() { return this; } });
"""


def page(items, next_day=None, months=None):
    return {"items": items, "siguiente": next_day, "meses": months or [{"mes": "2026-11", "n": 3}, {"mes": "2025-12", "n": 1}]}


FIRST = page([row(1, "2026-11-25"), row(2, "2026-11-20")], "2026-11-20")
SECOND = page([row(3, "2026-11-10"), row(4, "2025-12-30")])


def test_card_rows_are_closed_and_open_with_the_detail_and_the_edit_link(site):
    run, _ = site
    seen = run("""
const card = document.querySelector("#vista-hoy .ma-card");
const rows = card.querySelectorAll(".ma-b");
const closed = rows.map((b) => b.getAttribute("aria-expanded"));
const before = card.querySelectorAll(".ma-d").map((d) => d.textContent);
await tap(rows[0]);
const box = card.querySelectorAll(".ma-d")[0];
return { title: card.querySelector(".card-t").textContent, dates: texts("#vista-hoy .ma-f"), values: texts("#vista-hoy .ma-v"), closed, before,
  open: rows[0].getAttribute("aria-expanded"), detail: box.textContent, tiles: !!box.querySelector(".act-cuerpo"),
  edit: box.querySelectorAll("a").map((a) => a.getAttribute("href")), all: card.querySelector(".acciones a").getAttribute("href") };
""")
    assert seen["title"] == "Mis actividades" and seen["all"] == "#actividades"
    assert seen["dates"] == ["Hoy, mié 25 · anotada", "Ayer, mar 24", "Mar 30 dic 2025"]   # three rows; «a mano» only outside the app
    assert seen["values"][0] == "5 km30 min" and seen["values"][1].startswith("30 min")
    assert seen["closed"] == ["false"] * 3 and seen["before"] == ["", "", ""] and seen["open"] == "true"
    assert "De tu plan" in seen["detail"] and "Rodaje suave · hecha" in seen["detail"] and seen["tiles"]
    assert seen["edit"] == ["/actividad/1"]


@pytest.mark.parametrize("rows", [[], None])
def test_without_rows_or_in_an_old_data_json_there_is_no_card(site, rows):
    run, data = site
    if rows is None:
        del data["actividades_recientes"]
    else:
        data["actividades_recientes"] = rows
    seen = run('return { cards: all(".ma-card").length, week: all("#hoy-semana > *").length };')
    assert seen["cards"] == 0 and seen["week"] > 0


def test_card_also_shows_without_a_plan(site):
    run, data = site
    data["ui"]["sin_plan"] = True
    data["semana_libre"] = {"actividades": 0, "dias": []}
    data["semanas_libres"] = []
    assert run('return all("#vista-hoy .ma-card .ma-b").length;') == 3


def test_list_joins_a_month_across_pages(site):
    run, _ = site
    seen = run("""
await go("#actividades");
const first = texts("#vista-actividades .ma-mes");
spy();
await tap(document.querySelector("#vista-actividades .ma-mas button"));
return { first, months: texts("#vista-actividades .ma-mes"), rows: all("#vista-actividades .ma-l").map((l) => l.querySelectorAll(".ma-b").length),
  more: all("#vista-actividades .ma-mas").length, asked, back: document.querySelector("#vista-actividades .ma-cab a").getAttribute("href"),
  title: document.querySelector("#vista-actividades h2").textContent };
""", {f"{API}?tipo=todas": FIRST, f"{API}?tipo=todas&antes=2026-11-20": SECOND})
    assert seen["first"] == ["Noviembre3 actividades"]
    assert seen["months"] == ["Noviembre3 actividades", "Diciembre 20251 actividad"] and seen["rows"] == [3, 1]
    assert seen["more"] == 0 and seen["asked"] == [f"{API}?tipo=todas&antes=2026-11-20"]
    assert seen["back"] == "#hoy" and seen["title"] == "Mis actividades"


def test_filter_asks_again_and_a_late_answer_is_dropped(site):
    run, _ = site
    walk = page([row(9, "2026-11-02", nombre="Caminata", cat="caminar")])
    seen = run("""
let release;
window.fetch = (url) => {
  asked.push(String(url));
  if (url.includes("tipo=correr")) return new Promise((ok) => { release = () => ok(answer(%s)); });
  return Promise.resolve(answer(%s));
};
await go("#actividades");
await tap(option("Correr"));
await tap(option("Caminar"));
release();
await asentar(40);
return { asked, names: texts("#vista-actividades .ma-n") };
""" % (json.dumps(FIRST), json.dumps(walk)))
    assert seen["asked"] == [f"{API}?tipo=todas", f"{API}?tipo=correr", f"{API}?tipo=caminar"]
    assert seen["names"] == ["Caminata"]


def test_errors_say_what_happened_and_can_be_retried(site):
    run, _ = site
    seen = run("""
let fail = true;
window.fetch = (url) => Promise.resolve(fail ? answer({ error: "Tus ajustes no son válidos." }, 500) : answer(url.includes("antes") ? %s : %s));
await go("#actividades");
const failed = document.querySelector("#vista-actividades .error-carga").textContent;
fail = false;
await tap(document.querySelector("#vista-actividades .error-carga button"));
const rows = all("#vista-actividades .ma-b").length;
fail = true;
const more = document.querySelector("#vista-actividades .ma-mas button");
await tap(more);
const message = document.querySelector("#vista-actividades .ma-mas").textContent;
const kept = !!document.querySelector("#vista-actividades .ma-mas button") && !more.disabled && all("#vista-actividades .ma-b").length === rows;
fail = false;
await tap(more);
return { failed, rows, message, kept, after: all("#vista-actividades .ma-b").length };
""" % (json.dumps(SECOND), json.dumps(FIRST)))
    assert "No se pudieron cargar las actividades" in seen["failed"] and seen["rows"] == 2
    assert "500" in seen["message"] or "ajustes" in seen["message"]
    assert seen["kept"] and seen["after"] == 4


def test_empty_states_with_and_without_filter(site):
    run, data = site
    data["ui"]["vacios"] = {"progreso": {"estado": "vacio", "conectar": "/conectar", "registrar": "/actividad/nueva"}}
    empty = page([], months=[])
    seen = run("""
await go("#actividades");
const links = all("#vista-actividades .vacio a").map((a) => a.getAttribute("href"));
const nothing = document.querySelector("#vista-actividades .vacio").textContent;
await tap(option("Otras"));
return { links, nothing, filtered: document.querySelector("#vista-actividades .vacio").textContent };
""", {f"{API}?tipo=todas": empty, f"{API}?tipo=otras": empty})
    assert seen["links"] == ["/conectar", "/actividad/nueva"] and "Todavía no hay actividades" in seen["nothing"]
    assert "Nada de este tipo" in seen["filtered"]


def test_back_goes_where_the_person_came_from_and_the_coach_reads_another_title(site):
    run, data = site
    data["ui"]["coach"] = {"nombre": "Ana", "volver": "/coach"}
    seen = run("""
const back = () => document.querySelector("#vista-actividades .ma-cab a").getAttribute("href");
const direct = back();
await go("#plan");
await go("#actividades");
return { direct, after: back(), title: document.querySelector("#vista-actividades h2").textContent };
""", {f"{API}?tipo=todas": FIRST}, route="#actividades")
    assert seen == {"direct": "#hoy", "after": "#plan", "title": "Actividades"}


def test_the_profile_button_is_only_on_your_own(web_ctx):
    world = Mundo(web_ctx)
    uid, client = world.persona("Ana", con_datos=True)
    other, _ = world.persona("Beto")
    world.grupo(uid, other)
    world.personas = [uid, other]
    result = pintar(world.capturar(client), [f"#juntos/persona/{uid}", f"#juntos/persona/{other}"], guion=HELPERS + """
const look = async (id) => {
  await go(`#juntos/persona/${id}`);
  const nodes = document.getElementById("vista-grupo").children;
  return { button: all('#vista-grupo a[href="#actividades"]').length, order: nodes.slice(0, 4).map((n) => n.className.split(" ")[0]) };
};
const own = await look(%d);
await go("#actividades");
const back = document.querySelector("#vista-actividades .ma-cab a").getAttribute("href");
return { own, back, other: await look(%d) };
""" % (uid, other))
    assert result["errores"] == [], result["errores"]
    seen = result["guion"]
    assert seen["own"]["button"] == 1 and seen["own"]["order"][:3] == ["grupo-cab", "card", "acciones"]
    assert seen["back"] == f"#juntos/persona/{uid}" and seen["other"]["button"] == 0
