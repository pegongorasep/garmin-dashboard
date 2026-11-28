"""Celebraciones C2 (Python): qué sesiones y semanas están a la vista, con sus ids y su orden."""
import json
from datetime import date

from dashboard import validar
from dashboard.celebraciones import celebraciones


def sesion(i, fecha=None, minutos=30, estado=None):
    return {"id": i, "name": f"Sesión {i}", "estado": estado or ("hecha" if fecha else "pendiente"), "fecha": fecha, "minutos": minutos if fecha else None}


def semana(inicio, sesiones, estado="pasada", plan=True):
    hechas = sum(1 for s in sesiones if s["estado"] == "hecha")
    return {"inicio": inicio, "estado": estado, "sesiones": sesiones,
            "plan": {"hechas": hechas, "total": len(sesiones), "incompletas": 0, "pct": 0} if plan else None}


HOY = date(2026, 11, 25)   # miércoles


def hoy_de(semanas, dia=HOY):
    return celebraciones(dia, semanas)["hoy"]


def test_sesion_de_hoy_y_ayer_sale_y_antier_no():
    s = semana("2026-11-23", [sesion("a", "2026-11-23"), sesion("b", "2026-11-24", 41.6), sesion("c", "2026-11-25"), sesion("d")], "actual")
    r = hoy_de([s])
    assert [(x["id"], x["nombre"], x["minutos"]) for x in r] == [("sesion:2026-11-24:0", "Sesión b", 42), ("sesion:2026-11-25:0", "Sesión c", 30)]
    assert {x["tipo"] for x in r} == {"sesion"} and celebraciones(HOY, [s])["cuerpo"] is None


def test_ayer_domingo_cuenta_aunque_caiga_en_la_semana_pasada():
    pasada = semana("2026-11-16", [sesion("a", "2026-11-17"), sesion("b", "2026-11-22"), sesion("c")])
    actual = semana("2026-11-23", [sesion("a")], "actual")
    assert [x["id"] for x in hoy_de([pasada, actual], date(2026, 11, 23))] == ["sesion:2026-11-22:0"]


def test_dos_sesiones_el_mismo_dia_llevan_k_distinta_y_las_incompletas_o_pendientes_no_cuentan():
    s = semana("2026-11-23", [sesion("a", "2026-11-25"), sesion("b", "2026-11-25"), sesion("c", "2026-11-25", estado="incompleta"), sesion("d")], "actual")
    assert [x["id"] for x in hoy_de([s])] == ["sesion:2026-11-25:0", "sesion:2026-11-25:1"]


def test_semana_completa_actual_y_pasada_con_su_prioridad_sobre_las_sesiones():
    pasada = semana("2026-11-16", [sesion("a", "2026-11-17"), sesion("b", "2026-11-22", 50)])
    actual = semana("2026-11-23", [sesion("a", "2026-11-24"), sesion("b", "2026-11-25", 20)], "actual")
    r = hoy_de([pasada, actual])
    assert [x["tipo"] for x in r] == ["semana", "semana", "sesion", "sesion"]
    vieja, nueva = r[:2]
    assert (vieja["id"], vieja["pasada"], vieja["sesiones"], vieja["minutos"]) == ("semana:2026-11-16", True, 2, 80)
    assert vieja["cubre"] == ["sesion:2026-11-17:0", "sesion:2026-11-22:0"] and vieja["fecha"] == "2026-11-22"
    assert (nueva["id"], nueva["pasada"], nueva["cubre"]) == ("semana:2026-11-23", False, ["sesion:2026-11-24:0", "sesion:2026-11-25:0"])


def test_semana_incompleta_en_pausa_sin_sesiones_antigua_o_futura_no_cuenta():
    antigua = semana("2026-11-09", [sesion("a", "2026-11-10")])
    futura = semana("2026-11-30", [sesion("a", "2026-12-01")], "futura")
    pausa = semana("2026-11-23", [], "actual", plan=False)
    vacia = semana("2026-11-16", [])
    a_medias = semana("2026-11-16", [sesion("a", "2026-11-17"), sesion("b")])
    assert hoy_de([antigua, futura, pausa, vacia, a_medias]) == []


def test_semana_repetida_es_otra_semana_por_su_lunes():
    r = hoy_de([semana("2026-11-16", [sesion("a", "2026-11-17")]), semana("2026-11-23", [sesion("a", "2026-11-24")], "actual")])
    assert [x["id"] for x in r if x["tipo"] == "semana"] == ["semana:2026-11-16", "semana:2026-11-23"]


def test_sin_semanas_no_hay_nada_y_lo_que_sale_es_json_sin_datos_de_garmin():
    assert celebraciones(HOY, []) == {"hoy": [], "cuerpo": None}
    s = semana("2026-11-23", [sesion("a", "2026-11-25")], "actual")
    texto = json.dumps(celebraciones(HOY, [s]))
    for prohibida in validar.PROHIBIDAS:
        assert f'"{prohibida}"' not in texto
    assert "celebraciones" in validar.CLAVES and "celebraciones" not in validar.OBLIGATORIAS


def test_huella_del_codigo_incluye_subcarpetas_y_rutas(tmp_path):
    from web.calculo import _huella_codigo
    for c in ("dashboard", "plan", "i18n"):
        (tmp_path / c).mkdir()
    (tmp_path / "dashboard" / "metricas").mkdir()
    (tmp_path / "dashboard" / "a.py").write_text("x = 1")
    inicial = _huella_codigo(tmp_path)
    (tmp_path / "dashboard" / "metricas" / "b.py").write_text("y = 1")
    con_sub = _huella_codigo(tmp_path)
    (tmp_path / "dashboard" / "metricas" / "b.py").write_text("y = 2")
    cambiada = _huella_codigo(tmp_path)
    (tmp_path / "dashboard" / "metricas" / "b.py").rename(tmp_path / "dashboard" / "metricas" / "c.py")
    assert len({inicial, con_sub, cambiada, _huella_codigo(tmp_path)}) == 4   # agregar, editar o renombrar un archivo de una subcarpeta la mueve
    assert _huella_codigo() == __import__("web.calculo", fromlist=["CODIGO"]).CODIGO
