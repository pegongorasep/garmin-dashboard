"""U5: Tu viaje speaks the viewer's unit (km or mi). Routes stay in km in the YAML; the percentage is the same in both units."""
import json
import re

from ayudas import listo
from test_web_viaje import corrida, elegir
from web.modelos import Usuario

KM_FIJO = re.compile(r"\bkm\b", re.I)


def en_millas(ctx, uid, cl):
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        u.unidades, u.idioma = "mi", "en"
        db.commit()
    cl.cookies.set("idioma", "en")


def textos(d):
    """Every string of the viaje answer that is text for a person (no ids)."""
    return [s for s in _cadenas(d["textos"])] + [d.get("siguiente", {}).get("texto", "")]


def _cadenas(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _cadenas(v)
    elif isinstance(x, list):
        for v in x:
            yield from _cadenas(v)


def test_personal_trip_texts_use_miles(web_ctx):
    uid, cl = listo(web_ctx)
    en_millas(web_ctx, uid, cl)
    d = elegir(cl, "chichen").json()
    corrida(web_ctx, uid, "a", "2026-11-25", 15)
    d = cl.get("/api/viaje").json()
    assert d["km"] == 15 and d["faltan"] == 35        # the numbers stay metric
    todo = "\n".join(textos(d))
    assert "9.3 of 31.1 mi" in todo or "of 31.1 mi" in todo
    assert not KM_FIJO.search(todo), todo
    assert all(not KM_FIJO.search(x["resumen"]) for x in d["rutas"] if x.get("resumen"))
    assert "3.1 mi until Hoctún" in todo or "mi until" in todo


def test_same_progress_percent_in_both_units(web_ctx):
    uid, cl = listo(web_ctx)
    elegir(cl, "chichen")
    corrida(web_ctx, uid, "a", "2026-11-25", 15)
    en_km = cl.get("/api/viaje").json()
    en_millas(web_ctx, uid, cl)
    en_mi = cl.get("/api/viaje").json()
    assert en_km["pct"] == en_mi["pct"] and en_km["km"] == en_mi["km"]
    assert json.dumps(en_km["textos"]) != json.dumps(en_mi["textos"])


# --- group trip, chat lines, push texts, Today -------------------------------------------------------------------------------

from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: E402,F401,F811  (the fixture rounds the trips of that file)

from dashboard import i18n  # noqa: E402
from web import chat  # noqa: E402


def test_group_trip_texts_come_out_in_the_viewers_unit(web_ctx, viajes_redondos):  # noqa: F811
    m = Mundo(web_ctx)
    with web_ctx.sesiones() as db:
        for nombre in ("Ana", "Beto"):
            u = db.get(Usuario, m.ids[nombre])
            u.idioma = "en"
            u.unidades = "mi" if nombre == "Ana" else None
        db.commit()
    for quien in ("Ana", "Beto"):
        m.cl[quien].cookies.set("idioma", "en")
    m.elegir("progreso")
    m.corre("Beto", 21, 10)
    ana, beto = (list(_cadenas({k: v for k, v in m.ver(q).json().items() if k in ("textos", "rutas")})) for q in ("Ana", "Beto"))
    # trivia about a place (the pier «reaches over 6 km») is fixed catalog prose: it stays as written
    assert [x for x in ana if KM_FIJO.search(x) and "pier" not in x] == [], ana
    assert any("21.7 mi" in x for x in ana)        # the 35 km trip
    assert any("35 km" in x for x in beto) and not any(" mi" in x for x in beto)
    assert m.ver("Ana").json()["km"] == m.ver("Beto").json()["km"] == 10   # the data stays metric


def test_texts_with_km_follow_the_unit_of_whoever_reads_them():
    assert i18n.t("chat.auto.corrida", "en", nombre="Ana", km="5.0") == "Ana ran 5.0 km"
    with i18n.usar_unidad("mi"):
        assert i18n.t("chat.auto.corrida", "en", nombre="Ana", km="5.0") == "Ana ran 3.1 mi"
        assert i18n.t("notif.semana_cerca_x", "es", km=10, lugar="Izamal") == "Te faltan 6.2 mi para Izamal."
        assert i18n.t("web.manual.ritmo", "en", r="9:00", u="min") == "Pace: 9:00 per min"   # another `{u}`: untouched
    assert i18n.t("chat.auto.corrida", "en", nombre="Ana", km="5.0", u="mi") == "Ana ran 5.0 mi"   # explicit unit: numbers are already in it


def test_chat_system_lines_render_per_viewer(web_ctx):
    """The stored line holds km; each reader sees their unit (rendered when read, like the language)."""
    dato = {"tipo": "corrida", "km": 8.0}
    assert chat.texto_auto(dato, "en", "Ana") == "Ana ran 8.0 km"
    with i18n.usar_unidad("mi"):
        assert chat.texto_auto(dato, "en", "Ana") == "Ana ran 5 mi"
        assert chat.juntar_actividades([{"id": 1, "nombre": "Ana", "km": 8.0, "dia": 1, "texto": "x"},
                                        {"id": 2, "nombre": "Beto", "km": 8.0, "dia": 1, "texto": "y"}], "en", 1)[2]["texto"].endswith("9.9 mi in total")


def test_motor_texts_follow_the_unit_of_the_build():
    from dashboard import unidades
    from dashboard.metricas import corridas
    with i18n.usar("en"):
        assert corridas.frase_ritmo(450, 480, 144, "now", "before") == "at 144 bpm: 8:00 → 7:30 /km"
        with i18n.usar_unidad("mi"):
            assert corridas.frase_ritmo(450, 480, 144, "now", "before") == "at 144 bpm: 12:52 → 12:04 /mi"
            assert i18n.tt("motor.fin.carrera", tiempo="1:00:00", km="10") == "Your race: 1:00:00 · 6.2 mi"
    assert unidades.text(10, "mi") == "6.2"


def test_texts_that_carry_a_distance_never_hard_code_km():
    """The catalog texts that go through `{u}` (trip, chat lines, pushes, race lines, progress) have no literal km left in them."""
    import yaml
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent / "i18n"
    for idioma in ("es", "en"):
        cat = yaml.safe_load((raiz / f"{idioma}.yaml").read_text(encoding="utf-8"))
        con_u = {k: v for k, v in cat.items() if isinstance(v, str) and "{u}" in v and k.split(".")[0] in ("viaje", "notif", "chat", "monito", "sitio")}
        assert len(con_u) > 60
        assert [k for k, v in con_u.items() if re.search(r"(?<![{\w])km\b", v)] == [], idioma


def test_sim6_b2_settings_and_leave_group_texts_name_the_readers_unit():
    from dashboard import i18n
    with i18n.usar_unidad("mi"):
        assert "(mi and time)" in i18n.t("aj.comp_a", "en") and "your mi stay" in i18n.t("grupos.salir_conf", "en", nombre="G")
    assert "(km y tiempo)" in i18n.t("aj.comp_a", "es") and "tus km se quedan" in i18n.t("grupos.salir_conf", "es", nombre="G")
