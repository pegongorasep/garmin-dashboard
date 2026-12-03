"""InBody: catálogo y templates por báscula, forma única de una medición (`convertir`), migración 0039 y hoja dorada."""
import json
from pathlib import Path

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from dashboard import basculas
from dashboard import metrics as m
from dashboard.basculas.forma import convertir

FIX = Path(__file__).parent / "fixtures"
RAIZ = Path(__file__).parent.parent
PEDRO = json.loads((FIX / "inbody_pedro.json").read_text(encoding="utf-8"))
BLOQUES = ("composicion", "musculo_grasa", "obesidad", "control_peso", "investigacion", "segmental_magra", "segmental_grasa",
           "grasa_visceral_rango")


def _numeros(x, fuera=()):
    """Todos los números de una estructura (sin las escalas y normales fijos, que viven en el template)."""
    if isinstance(x, bool):
        return []
    if isinstance(x, (int, float)):
        return [x]
    if isinstance(x, dict):
        return [n for k, v in x.items() if k not in fuera for n in _numeros(v, fuera)]
    if isinstance(x, (list, tuple)):
        return [n for v in x for n in _numeros(v, fuera)]
    return []


def test_catalogo_y_templates_coherentes():
    cat = basculas.catalogo()["claves"]
    assert set(basculas.templates()) == {"generica", "inbody120", "570"}
    for k, c in cat.items():
        assert c["rango"][0] < c["rango"][1] and set(c["etiquetas"]) == {"en", "es"}, k
    for t in basculas.templates().values():
        assert {c["clave"] for c in t["campos"]} <= set(cat), t["id"]
        assert len({c["clave"] for c in t["campos"]}) == len(t["campos"]) and t["contexto_haiku"].strip()
    assert basculas.template("no_reconocida") is None and basculas.template_de({"bascula": "no_reconocida"})["id"] == "generica"
    assert [c["clave"] for c in basculas.template("generica")["campos"]] == ["peso_kg", "pgc", "mme_kg", "masa_grasa_kg", "puntuacion",
                                                                          "grasa_visceral", "imc"]


def test_nombres_i18n_de_todas_las_claves():
    from dashboard import i18n
    for idioma in ("es", "en"):
        cat = i18n.cargar(idioma)
        assert all(f"ib.c.{k}" in cat for k in basculas.catalogo()["claves"])


def test_escalas_fijas_iguales_en_las_cuatro_mediciones():
    t = basculas.template("inbody120")
    barras = {f["clave"]: f for g in t["grupos"] if g["tipo"] == "barras" for f in g["filas"]}
    for med in PEDRO["mediciones"]:
        for bloque in ("musculo_grasa", "obesidad"):
            for i, d in med[bloque].items():
                clave = {"peso": "peso_kg", "mme": "mme_kg", "masa_grasa": "masa_grasa_kg"}.get(i, i)
                assert d["escala"] == barras[clave]["escala"] and d["normal"] == barras[clave]["normal"], (med["fecha"], i)
        assert med["grasa_visceral_rango"] == [1, 9]


def test_convertir_idempotente_y_sin_perdida():
    for vieja in PEDRO["mediciones"]:
        nueva = convertir(vieja)
        assert convertir(nueva) == nueva and vieja["fecha"] in nueva["fecha"]
        assert not any(k in nueva for k in BLOQUES) and nueva["bascula"] == "inbody120"
        assert nueva["hora"] == vieja["hora"] and nueva["peso_kg"] == vieja["peso_kg"]
        assert all(isinstance(v, (int, float)) for k, v in nueva.items() if k not in ("fecha", "hora", "bascula", "rangos", "pct", "estimados"))
        # ningún número se pierde (menos escalas y normales fijos del template, y el rango visceral fijo)
        nuevos = _numeros(nueva)
        for n in _numeros({k: v for k, v in vieja.items() if k != "grasa_visceral_rango"}, fuera=("escala", "normal")):
            assert n in nuevos, (vieja["fecha"], n)
        assert nueva["rangos"]["agua_l"] == vieja["composicion"]["agua_l"][1:] and nueva["rangos"]["tmb_kcal"][0] == vieja["investigacion"]["tmb_kcal"][1]
        assert nueva["pct"]["magra_tronco_kg"] == vieja["segmental_magra"]["tronco"][1] and nueva["pct"]["peso_kg"] == vieja["musculo_grasa"]["peso"]["pct"]
        assert nueva["estimados"] == ["mme_kg"] and nueva["magra_pierna_izq_kg"] == vieja["segmental_magra"]["pierna_izq"][0]
        assert nueva["agua_l"] == vieja["composicion"]["agua_l"][0] and nueva["peso_ideal_kg"] == vieja["control_peso"]["peso_ideal_kg"]
        assert "grasa_visceral" not in nueva["rangos"]   # el [1, 9] es fijo


def test_convertir_conserva_lo_distinto_al_template_y_lo_desconocido():
    v = {"fecha": "2026-01-01", "hora": "07:00", "nota": "x", "peso_kg": 80, "raro": "z", "grasa_visceral_rango": [1, 12],
         "musculo_grasa": {"peso": {"valor": 80, "pct": 100, "escala": [1, 2, 3], "normal": [1, 2]}}}
    n = convertir(v)
    assert n["rangos"]["grasa_visceral"] == [1, 12] and n["rangos"]["peso_kg:normal"] == [1, 2] and n["escalas"] == {"peso_kg": [1, 2, 3]}
    assert n["nota"] == "x" and n["raro"] == "z" and n["hora"] == "07:00" and convertir(n) == n
    assert v["musculo_grasa"]["peso"]["pct"] == 100   # no toca la original


def test_convertir_sin_bloques_es_generica():
    n = convertir({"fecha": "2026-01-01", "peso_kg": 80, "pgc": 20, "mme_kg": 35})
    assert n == {"fecha": "2026-01-01", "peso_kg": 80, "pgc": 20, "mme_kg": 35, "bascula": "generica"}
    assert convertir({"fecha": "x", "bascula": "570"})["bascula"] == "570"


def test_hoja_dorada_igual_que_antes():
    """La salida de composicion() para las 4 mediciones de Pedro es la de antes del cambio de forma."""
    dorada = json.loads((FIX / "composicion_pedro.json").read_text(encoding="utf-8"))
    assert json.loads(json.dumps(m.composicion(PEDRO))) == dorada
    nuevas = {"mediciones": [convertir(x) for x in PEDRO["mediciones"]], "prime": PEDRO["prime"]}   # ya en forma nueva
    assert json.loads(json.dumps(m.composicion(nuevas))) == dorada


def test_hoja_de_la_medicion_mas_reciente_con_hoja():
    meds = [*PEDRO["mediciones"], {"fecha": "2026-12-01", "peso_kg": 90, "mme_kg": 38, "pgc": 25}]
    c = m.composicion({"mediciones": meds})
    assert c["hoja"]["fecha"] == "2026-11-13" and c["ultima"]["peso_kg"] == 90   # la última no trae hoja


def test_hoja_con_rango_visceral_propio():
    meds = [{**x} for x in PEDRO["mediciones"]]
    meds[-1] = {**meds[-1], "grasa_visceral_rango": [1, 12]}
    assert m.composicion({"mediciones": meds})["visceral"]["rango"] == [1, 12]


def test_data_json_sin_crudos_nuevos():
    c = m.composicion(PEDRO)
    textos = json.dumps(c)
    for k in ('"rangos": {', '"pct": {', '"bascula"', '"origen"', '"estimados"', '"escalas"'):
        assert k not in textos.replace('"rangos": [', ""), k
    assert all(set(x) <= {"fecha", "peso_kg", "mme_kg", "pgc", "masa_grasa_kg", "puntuacion", "grasa_visceral"} for x in c["mediciones"])


def test_migracion_0039_convierte_filas_y_cambios(tmp_path):
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(RAIZ / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(RAIZ / "web" / "alembic"))
    vieja = PEDRO["mediciones"][-1]
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0038")
        con.exec_driver_sql("PRAGMA foreign_keys=OFF")
        con.execute(sa.text("insert into inbody (id, usuario_id, fecha, valores, actualizado) values (1, 1, :f, :v, '2026-01-01')"),
                    {"f": vieja["fecha"], "v": json.dumps(vieja)})
        con.execute(sa.text("insert into cambios (id, atleta_id, via, descripcion, antes, despues, fecha, visto) "
                            "values (1, 1, 'web', 'x', :a, :d, '2026-01-01', 1)"),
                    {"a": json.dumps({"inbody": []}), "d": json.dumps({"inbody": [vieja]})})
        command.upgrade(cfg, "0039")
        v = json.loads(con.execute(sa.text("select valores from inbody")).scalar())
        d = json.loads(con.execute(sa.text("select despues from cambios")).scalar())
        assert v == convertir(vieja) and d == {"inbody": [convertir(vieja)]} and v["bascula"] == "inbody120"
        command.upgrade(cfg, "head")   # idempotente: otra pasada no cambia nada
        assert json.loads(con.execute(sa.text("select valores from inbody")).scalar()) == v
        command.downgrade(cfg, "0038")   # no hace nada con los datos
        assert json.loads(con.execute(sa.text("select valores from inbody")).scalar()) == v


def test_aplicar_cambio_guarda_forma_nueva_y_deshacer_tambien(web_ctx):
    from ayudas import listo
    from web import cambios
    from web.modelos import InBody, Usuario
    uid, _ = listo(web_ctx)
    vieja = PEDRO["mediciones"][-1]
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        cambios.aplicar_cambio(db, u, u, "web", "InBody viejo", {"inbody": [vieja]})
        assert db.query(InBody).one().valores == convertir(vieja)
        c2 = cambios.aplicar_cambio(db, u, u, "web", "InBody otro", {"inbody": [{"fecha": "2026-12-01", "peso_kg": 90, "pgc": 20, "mme_kg": 38}]})
        assert db.query(InBody).one().valores["bascula"] == "generica"
        assert c2.despues["inbody"][0]["bascula"] == "generica" and c2.antes["inbody"] == [convertir(vieja)]
        cambios.deshacer(db, u, c2.id)
        assert db.query(InBody).one().valores == convertir(vieja)


def test_inbody_a_garmin_lee_forma_nueva_y_vieja(tmp_path):
    import inbody_a_garmin as g
    for forma, med in (("vieja", PEDRO["mediciones"][-1]), ("nueva", convertir(PEDRO["mediciones"][-1]))):
        ruta = tmp_path / f"{forma}.json"
        ruta.write_text(json.dumps({"mediciones": [med]}))
        (fila,) = g.filas_json(ruta)
        assert fila["agua_l"] == 49.9 and fila["tmb_kcal"] == 1846, forma


def test_obligatorios_pgc_y_mme():
    from web.ajustes_web import CAMPOS_CUERPO
    assert {c[0] for c in CAMPOS_CUERPO if c[2]} == {"peso_kg", "pgc", "mme_kg"}
