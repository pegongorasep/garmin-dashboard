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


# --- InBody (C5) ---

def med(fecha, pgc, mme, peso=75.0):
    return {"fecha": fecha, "peso_kg": peso, "mme_kg": mme, "pgc": pgc}


def cuerpo(*meds, prime=None):
    return celebraciones(HOY, [], {"nota": None, "prime": prime, "mediciones": list(meds)})["cuerpo"]


BASE = med("2026-10-01", 20.0, 35.0)


def test_cuerpo_umbrales_en_el_borde_y_flotantes():
    prima = med("2026-09-01", 15.0, 40.0)   # un prime lejano: lo que sigue se mide solo contra la medición anterior
    tipo = lambda g, m: cuerpo(prima, BASE, med("2026-11-01", g, m))["tipo"]   # noqa: E731
    assert tipo(19.5, 35.0) == "grasa" and tipo(19.6, 35.0) is None   # 0.5 puntos justos sí, 0.4 no
    assert tipo(20.0, 35.3) == "musculo" and tipo(20.0, 35.2) is None
    assert tipo(19.5, 35.3) == "ambas"
    assert cuerpo(prima, med("2026-10-01", 18.9, 35.4), med("2026-11-01", 18.4, 35.4))["tipo"] == "grasa"   # 18.9 - 18.4 = 0.4999... en flotante
    assert cuerpo(prima, med("2026-10-01", 20.0, 35.1), med("2026-11-01", 20.0, 35.4))["tipo"] == "musculo"   # 35.4 - 35.1 = 0.2999...
    r = cuerpo(BASE, med("2026-11-01", 19.0, 35.0))
    assert r["id"] == "inbody:2026-11-01" and r["fecha"] == "2026-11-01" and r["datos"]["pgc_antes"] == 20.0 and r["datos"]["mejora"] == "grasa"


def test_cuerpo_sin_datos_una_sola_medicion_o_sin_mejora_va_con_la_fecha():
    assert cuerpo() is None and celebraciones(HOY, [], None)["cuerpo"] is None
    assert cuerpo(BASE) == {"id": "inbody:2026-10-01", "fecha": "2026-10-01", "tipo": None, "superado": False, "datos": {}}
    assert cuerpo(BASE, med("2026-11-01", 20.5, 34.0))["tipo"] is None and cuerpo(BASE, med("2026-11-01", 20.5, 34.0))["fecha"] == "2026-11-01"


def test_cuerpo_prime_sin_marca_es_la_de_menos_grasa_y_exige_las_dos_cosas():
    pasado = med("2026-09-01", 17.0, 36.0)   # el prime (menos grasa)
    medio = med("2026-10-01", 19.0, 35.5)
    # más músculo y menos grasa que el prime: superado
    r = cuerpo(pasado, medio, med("2026-11-01", 16.5, 36.5))
    assert (r["tipo"], r["superado"], r["datos"]["prime_pgc"], r["datos"]["prime_mme"]) == ("prime", True, 17.0, 36.0)
    # igual en las dos: alcanzado
    r = cuerpo(pasado, medio, med("2026-11-01", 17.0, 36.0))
    assert (r["tipo"], r["superado"]) == ("prime", False)
    # menos grasa que el prime pero con menos músculo: no es prime, cuenta como mejora de grasa
    r = cuerpo(pasado, medio, med("2026-11-01", 16.0, 35.0))
    assert r["tipo"] == "grasa" and r["datos"]["mejora"] == "grasa"
    # mejora contra la anterior pero sin llegar al prime (17.5 % > 17.0 %): solo mejora
    assert cuerpo(pasado, medio, med("2026-11-01", 17.5, 36.5))["tipo"] == "ambas"


def test_cuerpo_prime_marcado_y_el_prime_anterior_a_la_medicion_nueva():
    marcada = med("2026-09-01", 21.0, 33.0)   # marcada a mano aunque no sea la de menos grasa
    mejor = med("2026-10-01", 17.0, 36.0)
    nueva = med("2026-11-01", 20.0, 33.5)
    r = cuerpo(marcada, mejor, nueva, prime="2026-09-01")
    assert r["tipo"] == "prime" and r["datos"]["prime_pgc"] == 21.0   # contra el prime marcado, no contra el de menos grasa
    assert cuerpo(marcada, mejor, nueva)["tipo"] is None              # sin marca el prime es `mejor`: no lo alcanza
    # sin marca la nueva medición puede volverse el prime sola
    assert cuerpo(mejor, med("2026-11-01", 16.8, 36.0))["tipo"] == "prime"
    # marcar la medición nueva como prime no la compara consigo misma
    assert cuerpo(marcada, mejor, nueva, prime="2026-11-01")["tipo"] is None


def test_cuerpo_varias_mediciones_de_golpe_y_una_vieja_capturada_no_celebran_otra_vez():
    a, b, c = med("2026-09-01", 22.0, 33.0), med("2026-10-01", 21.0, 33.5), med("2026-11-01", 20.0, 34.0)
    r = cuerpo(a, b, c)   # solo la más reciente contra la anterior
    assert r["id"] == "inbody:2026-11-01" and r["datos"]["pgc_antes"] == 21.0
    vieja = med("2026-08-01", 25.0, 31.0)
    assert cuerpo(vieja, a, b, c) == r   # capturar una vieja deja lo mismo: misma fecha, misma tarjeta
    assert cuerpo(c, a, b) == r          # el orden de captura no importa


def test_cuerpo_en_el_data_json_y_con_inbody_apagado_o_viejo(tmp_path):
    texto = json.dumps(cuerpo(BASE, med("2026-11-01", 19.0, 35.0)))
    assert "nota" not in texto and "peso" not in texto   # solo lo que ya se publica
    assert celebraciones(HOY, [])["cuerpo"] is None      # sin el dato (datos viejos o InBody apagado)
