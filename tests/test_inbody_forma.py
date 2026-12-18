"""InBody: catálogo y acomodo único, forma única de una medición (`convertir`), la etiqueta de báscula, migraciones y hoja dorada."""
import json
from pathlib import Path

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from dashboard import basculas
from dashboard.metricas import inbody as m_inbody
from dashboard.basculas.forma import con_pct_de_barras, convertir, pct_de_barras

FIX = Path(__file__).parent / "fixtures"
RAIZ = Path(__file__).parent.parent
PEDRO = json.loads((FIX / "inbody_pedro.json").read_text(encoding="utf-8"))
BLOQUES = ("composicion", "musculo_grasa", "obesidad", "control_peso", "investigacion", "segmental_magra", "segmental_grasa",
           "grasa_visceral_rango")


def _numeros(x, fuera=()):
    """Todos los números de una estructura (sin las escalas y normales fijos, que viven en el acomodo)."""
    if isinstance(x, bool):
        return []
    if isinstance(x, (int, float)):
        return [x]
    if isinstance(x, dict):
        return [n for k, v in x.items() if k not in fuera for n in _numeros(v, fuera)]
    if isinstance(x, (list, tuple)):
        return [n for v in x for n in _numeros(v, fuera)]
    return []


def test_catalogo_y_acomodo_coherentes():
    cat = basculas.catalogo()["claves"]
    for k, c in cat.items():
        assert c["rango"][0] < c["rango"][1] and set(c["etiquetas"]) == {"en", "es"}, k
    a = basculas.acomodo()
    claves = [c["clave"] for c in a["campos"]]
    assert set(claves) == set(cat) and len(claves) == len(set(claves)) and a["contexto_haiku"].strip()   # todo el catálogo se captura
    for g in a["grupos"]:
        assert set(g.get("claves", [])) | {f["clave"] for f in g.get("filas", [])} <= set(cat), g["id"]
    assert [p.name for p in sorted(basculas.DIR.glob("*.yaml"))] == ["catalogo.yaml", "inbody.yaml"]
    assert cat["puntuacion"]["rango"] == [0, 120] and {"masa_libre_grasa_kg", "kcal_recomendadas", "agua_total_masa_magra_pct", "smi",
                                                       "angulo_fase", "area_visceral_cm2", "ecw_tronco"} <= set(cat)


def test_nombres_i18n_de_todas_las_claves():
    from dashboard import i18n
    for idioma in ("es", "en"):
        cat = i18n.cargar(idioma)
        assert all(f"ib.c.{k}" in cat for k in basculas.catalogo()["claves"])


def test_escalas_fijas_iguales_en_las_cuatro_mediciones():
    barras = basculas.barras()
    for med in PEDRO["mediciones"]:
        for bloque in ("musculo_grasa", "obesidad"):
            for i, d in med[bloque].items():
                clave = {"peso": "peso_kg", "mme": "mme_kg", "masa_grasa": "masa_grasa_kg"}.get(i, i)
                assert d["escala"] == barras[clave]["escala"] and (clave == "pgc" or d["normal"] == barras[clave]["normal"]), (med["fecha"], i)
        assert med["grasa_visceral_rango"] == [1, 9]


def test_convertir_idempotente_y_sin_perdida():
    for vieja in PEDRO["mediciones"]:
        nueva = convertir(vieja)
        assert convertir(nueva) == nueva and vieja["fecha"] in nueva["fecha"]
        assert not any(k in nueva for k in BLOQUES) and nueva["bascula"] == "InBody 120"
        assert nueva["hora"] == vieja["hora"] and nueva["peso_kg"] == vieja["peso_kg"]
        assert all(isinstance(v, (int, float)) for k, v in nueva.items() if k not in ("fecha", "hora", "bascula", "rangos", "pct", "estimados"))
        # ningún número se pierde (menos escalas y normales fijos del acomodo, y el rango visceral fijo)
        nuevos = _numeros(nueva)
        for n in _numeros({k: v for k, v in vieja.items() if k != "grasa_visceral_rango"}, fuera=("escala", "normal")):
            assert n in nuevos, (vieja["fecha"], n)
        assert nueva["rangos"]["agua_l"] == vieja["composicion"]["agua_l"][1:] and nueva["rangos"]["tmb_kcal"][0] == vieja["investigacion"]["tmb_kcal"][1]
        assert nueva["pct"]["magra_tronco_kg"] == vieja["segmental_magra"]["tronco"][1] and nueva["pct"]["peso_kg"] == vieja["musculo_grasa"]["peso"]["pct"]
        assert nueva["estimados"] == ["mme_kg"] and nueva["magra_pierna_izq_kg"] == vieja["segmental_magra"]["pierna_izq"][0]
        assert nueva["agua_l"] == vieja["composicion"]["agua_l"][0] and nueva["peso_ideal_kg"] == vieja["control_peso"]["peso_ideal_kg"]
        assert "grasa_visceral" not in nueva["rangos"]   # el [1, 9] es fijo


def test_convertir_conserva_lo_distinto_al_acomodo_y_lo_desconocido():
    v = {"fecha": "2026-01-01", "hora": "07:00", "nota": "x", "peso_kg": 80, "raro": "z", "grasa_visceral_rango": [1, 12],
         "musculo_grasa": {"peso": {"valor": 80, "pct": 100, "escala": [1, 2, 3], "normal": [1, 2]}}}
    n = convertir(v)
    assert n["rangos"]["grasa_visceral"] == [1, 12] and n["rangos"]["peso_kg:normal"] == [1, 2] and n["escalas"] == {"peso_kg": [1, 2, 3]}
    assert n["nota"] == "x" and n["raro"] == "z" and n["hora"] == "07:00" and convertir(n) == n
    assert v["musculo_grasa"]["peso"]["pct"] == 100   # no toca la original


def test_convertir_sin_bloques_no_pone_bascula_y_traduce_ids():
    n = convertir({"fecha": "2026-01-01", "peso_kg": 80, "pgc": 20, "mme_kg": 35})
    assert n == {"fecha": "2026-01-01", "peso_kg": 80, "pgc": 20, "mme_kg": 35}
    casos = {"570": "InBody 570", 570: "InBody 570", "inbody120": "InBody 120", "generica": None, "no_reconocida": None,
             "  InBody   270 ": "InBody 270", "": None}
    for antes, despues in casos.items():
        v = convertir({"fecha": "x", "bascula": antes})
        assert v.get("bascula") == despues and ("bascula" in v) == bool(despues) and convertir(v) == v, antes


def test_hoja_dorada_igual_que_antes():
    """La salida de composicion() para las 4 mediciones de Pedro es la de antes del cambio de forma."""
    dorada = json.loads((FIX / "composicion_pedro.json").read_text(encoding="utf-8"))
    assert json.loads(json.dumps(m_inbody.composicion(PEDRO))) == dorada
    nuevas = {"mediciones": [convertir(x) for x in PEDRO["mediciones"]], "prime": PEDRO["prime"]}   # ya en forma nueva
    assert json.loads(json.dumps(m_inbody.composicion(nuevas))) == dorada


def test_hoja_de_la_medicion_mas_reciente_con_hoja():
    meds = [*PEDRO["mediciones"], {"fecha": "2026-12-01", "peso_kg": 90, "mme_kg": 38, "pgc": 25}]
    c = m_inbody.composicion({"mediciones": meds})
    assert c["hoja"]["fecha"] == "2026-11-13" and c["ultima"]["peso_kg"] == 90   # la última no trae hoja


def test_hoja_con_rango_visceral_propio():
    meds = [{**x} for x in PEDRO["mediciones"]]
    meds[-1] = {**meds[-1], "grasa_visceral_rango": [1, 12]}
    assert m_inbody.composicion({"mediciones": meds})["visceral"]["rango"] == [1, 12]


def test_data_json_sin_crudos_nuevos():
    c = m_inbody.composicion(PEDRO)
    textos = json.dumps(c)
    for k in ('"rangos": {', '"pct": {', '"origen"', '"estimados"', '"escalas"'):
        assert k not in textos.replace('"rangos": [', ""), k
    assert all(set(x) <= {"fecha", "peso_kg", "mme_kg", "pgc", "masa_grasa_kg", "puntuacion", "grasa_visceral", "bascula"} for x in c["mediciones"])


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
        assert v == convertir(vieja) and d == {"inbody": [convertir(vieja)]} and v["bascula"] == "InBody 120"
        command.upgrade(cfg, "head")   # idempotente: otra pasada no cambia nada
        assert json.loads(con.execute(sa.text("select valores from inbody")).scalar()) == v
        command.downgrade(cfg, "0038")   # solo la báscula vuelve a ser un id (0043); lo demás no cambia
        assert json.loads(con.execute(sa.text("select valores from inbody")).scalar()) == {**v, "bascula": "inbody120"}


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
        assert "bascula" not in db.query(InBody).one().valores
        assert "bascula" not in c2.despues["inbody"][0] and c2.antes["inbody"] == [convertir(vieja)]
        cambios.deshacer(db, u, c2.id)
        assert db.query(InBody).one().valores == convertir(vieja)


def test_inbody_a_garmin_lee_la_forma_nueva_del_zip(tmp_path):
    import zipfile

    import inbody_a_garmin as g
    ruta = tmp_path / "x.zip"
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("inbody.json", json.dumps([convertir(PEDRO["mediciones"][-1])]))
    (fila,) = g.filas_zip(ruta)
    assert fila["agua_l"] == 49.9 and fila["tmb_kcal"] == 1846


def test_obligatorios_pgc_y_mme():
    from web.ajustes_web import CAMPOS_CUERPO
    assert {c[0] for c in CAMPOS_CUERPO if c[2]} == {"peso_kg", "pgc", "mme_kg"}


def test_pgc_normal_es_rango_personal():
    from dashboard.metricas.inbody import hoja_inbody
    assert "normal" not in basculas.barras()["pgc"]
    n = convertir(PEDRO["mediciones"][-1])
    assert n["rangos"]["pgc"] == [10, 20] and "pgc:normal" not in n["rangos"]
    # un `pgc:normal` viejo pasa a `pgc` (y no pisa uno que ya exista); idempotente
    v = convertir({"fecha": "2026-01-01", "peso_kg": 80, "pgc": 20, "mme_kg": 35, "bascula": "inbody120", "rangos": {"pgc:normal": [8, 18]}})
    assert v["rangos"] == {"pgc": [8, 18]} and convertir(v) == v
    assert convertir({"fecha": "x", "pgc": 1, "rangos": {"pgc": [1, 2], "pgc:normal": [3, 4]}})["rangos"] == {"pgc": [1, 2]}
    # la hoja: con el rango, franja; sin él, la barra sin franja ni zona
    fila = next(f for f in hoja_inbody(n)["obesidad"] if f["id"] == "pgc")
    assert fila["normal"] == [10, 20] and fila["zona"] == "alto"
    sin = {k: v for k, v in n.items() if k != "rangos"}
    fila = next(f for f in hoja_inbody(sin)["obesidad"] if f["id"] == "pgc")
    assert "normal" not in fila and "zona" not in fila and fila["valor"] == 27.1


def test_pct_de_barras_exacto():
    casos = [(93.8, [59.9, 81.1], 25.5, [8.5, 16.9], 133, 240), (87.2, [59.2, 80.2], 22.7, [8.4, 16.7], 125, 217)]
    for peso, rp, mg, rg, pp, pg in casos:
        out = pct_de_barras({"peso_kg": peso, "masa_grasa_kg": mg, "rangos": {"peso_kg": rp, "masa_grasa_kg": rg}})
        assert abs(out["peso_kg"] - pp) <= 1 and abs(out["masa_grasa_kg"] - pg) <= 1
    assert pct_de_barras({"mme_kg": 36, "rangos": {"mme_kg": [31.5, 38.5]}}) == {"mme_kg": 103}   # 270/770: el músculo con rango
    # no pisa un % escrito, ni inventa sin rango; un estimado sí se reemplaza y deja de estarlo
    med = {"peso_kg": 90, "pct": {"peso_kg": 130}, "rangos": {"peso_kg": [60, 80]}}
    assert pct_de_barras(med) == {} and pct_de_barras({"peso_kg": 90, "mme_kg": 38}) == {}
    exacta = con_pct_de_barras({**med, "estimados": ["peso_kg", "mme_kg"]})
    assert exacta["pct"]["peso_kg"] == 127 and exacta["estimados"] == ["mme_kg"] and med["pct"]["peso_kg"] == 130


def test_migracion_0040_pgc_normal_a_rango_personal(tmp_path):
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(RAIZ / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(RAIZ / "web" / "alembic"))
    med = {"fecha": "2026-11-13", "peso_kg": 90, "pgc": 25, "mme_kg": 38, "bascula": "inbody120", "rangos": {"pgc:normal": [8, 18]}}
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0039")
        con.exec_driver_sql("PRAGMA foreign_keys=OFF")
        con.execute(sa.text("insert into inbody (id, usuario_id, fecha, valores, actualizado) values (1, 1, :f, :v, '2026-01-01')"),
                    {"f": med["fecha"], "v": json.dumps(med)})
        command.upgrade(cfg, "0040")
        v = json.loads(con.execute(sa.text("select valores from inbody")).scalar())
        assert v["rangos"] == {"pgc": [8, 18]}
        command.upgrade(cfg, "head")
        assert json.loads(con.execute(sa.text("select valores from inbody")).scalar()) == v


def test_formulario_calcula_pct_de_peso_y_grasa_sin_marcar_estimado():
    from web import cuerpo_forma as cf
    f = {"fecha": "2026-11-13", "bascula": "inbody120", "peso_kg": "93.8", "peso_kg_min": "59.9", "peso_kg_max": "81.1", "pgc": "27.1",
         "pgc_min": "10", "pgc_max": "20", "mme_kg": "39.1", "mme_kg_pct": "117", "masa_grasa_kg": "25.5", "masa_grasa_kg_min": "8.5",
         "masa_grasa_kg_max": "16.9", "estimados": "mme_kg,peso_kg"}
    med = cf.medicion_desde_form(f)
    assert abs(med["pct"]["peso_kg"] - 133) <= 1 and abs(med["pct"]["masa_grasa_kg"] - 240) <= 1 and med["pct"]["mme_kg"] == 117
    assert med["estimados"] == ["mme_kg"] and med["rangos"]["pgc"] == [10, 20]
    # un % escrito a mano no se pisa; sin el campo `estimados` se conserva lo de la medición previa
    med2 = cf.medicion_desde_form({**f, "peso_kg_pct": "130"} | {"estimados": ""}, None)
    assert med2["pct"]["peso_kg"] == 130 and "estimados" not in med2
    assert cf.medicion_desde_form({k: v for k, v in f.items() if k != "estimados"}, med)["estimados"] == ["mme_kg"]
    leido = cf.leido_a_valores({"peso_kg": 90, "pct": {"mme_kg": 117}, "estimados": ["mme_kg", "peso_kg"], "bascula": "570"})
    assert leido["estimados"] == "mme_kg" and leido["bascula"] == "InBody 570"


def test_restaurar_pgc_normal():
    from dashboard.basculas.forma import restaurar_pgc_normal as r
    base = {"fecha": "x", "bascula": "inbody120", "pgc": 25, "pct": {"peso_kg": 120}}
    assert r(base)["rangos"] == {"pgc": [10, 20]} and "rangos" not in base
    assert r({**base, "rangos": {"peso_kg": [1, 2]}})["rangos"] == {"peso_kg": [1, 2], "pgc": [10, 20]}
    assert r({**base, "bascula": "InBody 120"})["rangos"] == {"pgc": [10, 20]}   # con la etiqueta nueva
    for igual in ({**base, "bascula": "InBody 570"}, {**base, "rangos": {"pgc": [8, 18]}}, {k: v for k, v in base.items() if k != "pct"},
                  {**base, "pct": {"imc": 1}}, {**base, "bascula": "generica"}, {k: v for k, v in base.items() if k != "pgc"}):
        assert r(igual) == igual
    assert r(r(base)) == r(base)


def test_convertir_forma_vieja_deja_pgc_10_20():
    v = {"fecha": "x", "peso_kg": 90, "mme_kg": 38, "obesidad": {"pgc": {"valor": 25, "normal": [10, 20]}}}
    assert convertir(v)["rangos"]["pgc"] == [10, 20]


def test_migracion_0041_restaura_pgc(tmp_path):
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(RAIZ / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(RAIZ / "web" / "alembic"))
    med = {"fecha": "2026-11-13", "peso_kg": 90, "pgc": 25, "mme_kg": 38, "bascula": "inbody120", "pct": {"peso_kg": 120}}
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0040")
        con.exec_driver_sql("PRAGMA foreign_keys=OFF")
        con.execute(sa.text("insert into inbody (id, usuario_id, fecha, valores, actualizado) values (1, 1, :f, :v, '2026-01-01')"),
                    {"f": med["fecha"], "v": json.dumps(med)})
        command.upgrade(cfg, "0041")
        v = json.loads(con.execute(sa.text("select valores from inbody")).scalar())
        assert v["rangos"] == {"pgc": [10, 20]}
        command.upgrade(cfg, "head")
        assert json.loads(con.execute(sa.text("select valores from inbody")).scalar()) == {**v, "bascula": "InBody 120"}


def test_migracion_0043_bascula_de_id_a_etiqueta(tmp_path):
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(RAIZ / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(RAIZ / "web" / "alembic"))
    # las mediciones de Pedro como están hoy en la base (forma única con el id del template), más los otros ids
    pedro = [{**convertir(m), "bascula": "inbody120"} for m in PEDRO["mediciones"]]
    extra = [{"fecha": f"2027-01-0{i}", "peso_kg": 80, "pgc": 20, "mme_kg": 35, "bascula": b, "escalas": {"pgc": [1, 2, 3, 4, 5]}}
             for i, b in enumerate(("570", "generica", "no_reconocida"), 1)]
    meds = [*pedro, *extra]
    leer = lambda con: [json.loads(f[0]) for f in con.execute(sa.text("select valores from inbody order by id"))]  # noqa: E731
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0042")
        con.exec_driver_sql("PRAGMA foreign_keys=OFF")
        for i, v in enumerate(meds, 1):
            con.execute(sa.text("insert into inbody (id, usuario_id, fecha, valores, actualizado) values (:i, 1, :f, :v, '2026-01-01')"),
                        {"i": i, "f": v["fecha"], "v": json.dumps(v)})
        con.execute(sa.text("insert into cambios (id, atleta_id, via, descripcion, antes, despues, fecha, visto) "
                            "values (1, 1, 'web', 'x', :a, :d, '2026-01-01', 1)"),
                    {"a": json.dumps({"inbody": []}), "d": json.dumps({"inbody": meds})})
        command.upgrade(cfg, "0043")
        v = leer(con)
        assert [x.get("bascula") for x in v] == ["InBody 120"] * 4 + ["InBody 570", None, None]
        sin = lambda x: {k: n for k, n in x.items() if k != "bascula"}  # noqa: E731
        assert [sin(x) for x in v] == [sin(x) for x in meds] and v == [convertir(x) for x in meds]   # nada más cambia
        assert json.loads(con.execute(sa.text("select despues from cambios")).scalar()) == {"inbody": v}
        assert json.loads(json.dumps(m_inbody.composicion({"mediciones": v[:4], "prime": PEDRO["prime"]}))) == json.loads(
            (FIX / "composicion_pedro.json").read_text(encoding="utf-8"))
        command.downgrade(cfg, "0042")
        assert [x["bascula"] for x in leer(con)] == ["inbody120"] * 4 + ["570", "generica", "generica"]


def test_limpiar_bascula():
    limpiar = basculas.limpiar_bascula
    assert limpiar("  InBody   270 ") == "InBody 270" and limpiar("Tanita BC-418/MA v.2") == "Tanita BC-418/MA v.2"
    assert limpiar("<b>In\nBody</b> \"770\"; ñandú!") == "bIn Body/b 770 ñandú"
    assert len(limpiar("InBody " + "x" * 80)) == 40
    for nada in ("", "   ", "..-/", "<>!", None, 570, ["InBody"]):
        assert limpiar(nada) is None, nada
    assert basculas.es_inbody("inbody 770") and basculas.es_inbody("InBody270") and not basculas.es_inbody("Tanita") and not basculas.es_inbody(None)
    assert basculas.modelo_a_etiqueta("570") == "InBody 570" and basculas.modelo_a_etiqueta("INBODY270s") == "InBody 270S"
    assert basculas.modelo_a_etiqueta("Tanita 9") == "Tanita 9" and basculas.modelo_a_etiqueta(None) is None


def test_hoja_con_y_sin_rangos_exacto_o_estimado():
    from dashboard.metricas.inbody import hoja_inbody
    base = {"fecha": "2026-11-13", "bascula": "InBody 270", "peso_kg": 90, "pgc": 25, "mme_kg": 36, "pct": {"peso_kg": 120, "mme_kg": 104},
            "estimados": ["peso_kg", "mme_kg"]}
    sin = {f["id"]: f for f in hoja_inbody(base)["musculo_grasa"]}
    assert sin["peso"]["pct"] == 120 and sin["peso"]["estimado"] and sin["mme"]["estimado"]
    con = {f["id"]: f for f in hoja_inbody({**base, "rangos": {"peso_kg": [60, 80], "mme_kg": [31.5, 38.5]}})["musculo_grasa"]}
    assert con["peso"]["pct"] == 127 and con["mme"]["pct"] == 103 and "estimado" not in con["peso"] and "estimado" not in con["mme"]
    solo_rango = hoja_inbody({"fecha": "x", "peso_kg": 90, "rangos": {"peso_kg": [60, 80]}})   # sin etiqueta ni %: el rango basta
    assert [f["pct"] for f in solo_rango["musculo_grasa"]] == [127] and solo_rango["composicion_corporal"] == {"peso_kg": [90, 60, 80]}


def test_hoja_otra_marca_solo_valores():
    from dashboard.metricas.inbody import hoja_inbody
    med = {"fecha": "x", "bascula": "Tanita BC-418", "peso_kg": 90, "pgc": 25, "mme_kg": 36, "imc": 28, "tmb_kcal": 1700, "agua_l": 45,
           "pct": {"peso_kg": 120, "magra_tronco_kg": 101}, "magra_tronco_kg": 30, "grasa_tronco_kg": 12, "rangos": {"peso_kg": [60, 80]}}
    h = hoja_inbody(med)
    assert not {"musculo_grasa", "obesidad", "agua"} & set(h) and h["bascula"] == "Tanita BC-418"
    assert h["composicion_corporal"] == {"peso_kg": [90, 60, 80]} and h["composicion_valores"] == {"agua_l": 45}
    assert h["segmental_magra"] == {"tronco": [30, 101]} and h["investigacion_valores"] == {"tmb_kcal": 1700}
    nombres = [o["nombre"] for o in h["otros"]]
    assert {"IMC", "Grasa corporal", "Tasa metabólica basal", "Masa grasa, tronco"} <= set(nombres)
    inbody = hoja_inbody({**med, "bascula": "InBody 770"})
    assert [f["id"] for f in inbody["musculo_grasa"]] == ["peso"] and [f["id"] for f in inbody["obesidad"]] == ["imc", "pgc"]


def test_hoja_secciones_nuevas_solo_con_dato():
    from dashboard.metricas.inbody import hoja_inbody
    minima = {"fecha": "x", "peso_kg": 90, "pgc": 25, "mme_kg": 36, "masa_grasa_kg": 22, "imc": 28, "puntuacion": 110}
    assert hoja_inbody(minima) == {"fecha": "x"}   # capturada a mano sin báscula: sin hoja
    h = hoja_inbody({**minima, "razon_ecw": 0.376, "bascula": "InBody 770", "ecw_tronco": 0.38, "smi": 8.2, "kcal_recomendadas": 2400,
                     "control_magra_kg": 1.0})
    assert h["agua"][0]["id"] == "ecw" and h["segmental_ecw"] == {"tronco": 0.38} and h["control_peso"] == {"control_magra_kg": 1.0}
    assert h["investigacion_valores"] == {"smi": 8.2, "kcal_recomendadas": 2400} and "composicion_valores" not in h
    assert "segmental_magra" not in h and "rangos" not in h
    c = m_inbody.composicion({"mediciones": [{**minima, "bascula": "InBody 270"}]})
    assert c["ultima"]["puntuacion"] == 110 and c["mediciones"][0]["bascula"] == "InBody 270"


def test_puntuacion_110_aceptada_y_data_json_valido():
    from dashboard import build, validar
    from web import cuerpo_forma as cf
    from web.inbody_haiku import _validar
    med = cf.medicion_desde_form({"fecha": "2026-11-13", "peso_kg": "80", "pgc": "12", "mme_kg": "42", "puntuacion": "110",
                                  "bascula": " InBody  770 "})
    assert med["puntuacion"] == 110 and med["bascula"] == "InBody 770" and _validar({"puntuacion": 110}) == {"puntuacion": 110}
    assert "bascula" not in cf.medicion_desde_form({"fecha": "2026-11-13", "peso_kg": "80", "pgc": "12", "mme_kg": "42", "bascula": " "}, med)
    from test_build import AHORA, CONFIG_FIXTURE, ROOT, fixture
    tanita = {**med, "fecha": "2026-11-20", "bascula": "Tanita BC-418", "smi": 9.1}
    out = build.build({**fixture(), "inbody": {"mediciones": [med, tanita]}}, build.load(ROOT / "plan" / "plan.example.json"),
                      CONFIG_FIXTURE, AHORA)
    c = out["composicion"]
    assert validar.problemas(out) == [] and [x["bascula"] for x in c["mediciones"]] == ["InBody 770", "Tanita BC-418"]
    assert c["historial"][1]["cambia_bascula"] is True and c["hoja"]["bascula"] == "Tanita BC-418"
