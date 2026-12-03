"""U2: las cinco hojas (120, 270 métrica y US, 570, 770) leídas en una sola pasada, otras marcas y columnas del CSV."""
import json

import httpx

from dashboard import basculas
from web import inbody_haiku as h, inbody_lectura as il
from web.config import Settings

LB = 0.45359237
REGLA_H = [0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50]
REGLA_M = [8, 13, 18, 23, 28, 33, 38, 43, 48, 53, 58]


def _leer(hoja):
    vistas = []

    def f(req):
        vistas.append(req)
        return httpx.Response(200, json={"content": [{"type": "text", "text": json.dumps(hoja)}]})
    out = h.leer_imagen(Settings(anthropic_api_key="k"), b"x", "jpeg", httpx.Client(transport=httpx.MockTransport(f)))
    assert len(vistas) == 1   # una sola llamada por lectura
    return out


def _exacto(valor, minimo, inicio_normal):
    return round(valor / (minimo / (inicio_normal / 100)) * 100)


def test_120_con_rangos_pct_exacto():
    out = _leer({"modelo": "InBody120", "unidad": "kg", "peso_kg": 80.0, "mme_kg": 33.0, "masa_grasa_kg": 17.0, "pgc": 21.3,
                 "rangos": {"peso_kg": [59.9, 81.1], "mme_kg": [28.8, 35.2], "masa_grasa_kg": [8.5, 16.9], "pgc": [10, 20]},
                 "pct": {"peso_kg": 100}, "estimados": ["peso_kg"], "escalas": {"pgc": REGLA_H}})
    assert out["bascula"] == "InBody 120" and "estimados" not in out and "desconocidos" not in out
    assert out["pct"] == {"peso_kg": _exacto(80, 59.9, 85), "mme_kg": _exacto(33, 28.8, 90), "masa_grasa_kg": _exacto(17, 8.5, 80)}


def test_270_metrica():
    historial = [{"fecha": f"2026-10-{d:02d}", "peso_kg": 70 + d / 10, "mme_kg": 30, "pgc": 22} for d in range(1, 11)]
    out = _leer({"modelo": "InBody270", "unidad": "kg", "peso_kg": 70.2, "mme_kg": 31.5, "masa_grasa_kg": 14.1, "pgc": 20.1,
                 "puntuacion": 66, "cintura_cadera": 0.86, "smi": 7.9, "masa_libre_grasa_kg": 56.1, "kcal_recomendadas": 2150,
                 "rangos": {"peso_kg": [55.3, 74.9], "mme_kg": [26.1, 31.9], "masa_grasa_kg": [7.8, 15.6], "cintura_cadera": [0.8, 0.9]},
                 "escalas": {"pgc": REGLA_H}, "historial": historial, "fecha": "2026-11-20"})
    assert out["bascula"] == "InBody 270" and out["puntuacion"] == 66 and out["smi"] == 7.9
    assert out["masa_libre_grasa_kg"] == 56.1 and out["kcal_recomendadas"] == 2150
    assert out["cintura_cadera"] == 0.86 and out["rangos"]["cintura_cadera"] == [0.8, 0.9]
    assert out["pct"]["peso_kg"] == _exacto(70.2, 55.3, 85) and "estimados" not in out
    assert len(out["historial"]) == h.MAX_HISTORIAL


def test_270_us_en_libras_sin_rangos():
    out = _leer({"modelo": "InBody 270", "unidad": "lb", "peso_kg": 176.4, "mme_kg": 79.4, "masa_grasa_kg": 35.3, "pgc": 20.0,
                 "altura_ft": 5, "altura_in": "08.0", "pct": {"peso_kg": 112, "mme_kg": 108, "masa_grasa_kg": 130},
                 "estimados": ["peso_kg", "mme_kg", "masa_grasa_kg"], "escalas": {"pgc": REGLA_H}})
    assert out["peso_kg"] == round(176.4 * LB, 2) and out["mme_kg"] == round(79.4 * LB, 2) and out["altura_cm"] == 173
    assert out["estimados"] == ["peso_kg", "mme_kg", "masa_grasa_kg"] and out["pct"]["masa_grasa_kg"] == 130
    assert out["rangos"] == {"pgc": [10, 20]} and out["escalas"] == {"pgc": REGLA_H}


def test_570_lb_ecw_segmental_e_historial():
    out = _leer({"modelo": "InBody570", "unidad": "lb", "peso_kg": 154.0, "mme_kg": 70.5, "pgc": 21.5, "razon_ecw": 0.376,
                 "magra_brazo_izq_kg": 7.1, "grasa_tronco_kg": 15.2, "pct": {"magra_brazo_izq_kg": 101.5, "grasa_tronco_kg": 130},
                 "escalas": {"pgc": REGLA_M}, "historial": [{"fecha": "2026-11-13", "peso_kg": 156.0, "mme_kg": 70, "pgc": 22, "razon_ecw": 0.378}]})
    assert out["razon_ecw"] == 0.376 and out["magra_brazo_izq_kg"] == round(7.1 * LB, 2) and out["grasa_tronco_kg"] == round(15.2 * LB, 2)
    assert out["pct"] == {"magra_brazo_izq_kg": 101.5, "grasa_tronco_kg": 130} and out["rangos"]["pgc"] == [18, 28]
    assert out["historial"] == [{"fecha": "2026-11-13", "peso_kg": round(156 * LB, 2), "mme_kg": round(70 * LB, 2), "pgc": 22, "razon_ecw": 0.378}]


def test_770_area_angulo_ecw_por_segmento_y_desconocidos():
    nombres = ["Edad metabólica: 33", "TBW/FFM Reactance", "Nombre", "Leg Index 4.5", "Leg Index", "Weight(kg)", "x" * 90, 7, ""]
    out = _leer({"modelo": "InBody770", "unidad": "kg", "peso_kg": 82, "mme_kg": 37, "pgc": 18, "area_visceral_cm2": 78.4,
                 "angulo_fase": 6.3, "agua_total_masa_magra_pct": 73.4, "ecw_brazo_izq": 0.376, "ecw_brazo_der": 0.377,
                 "ecw_tronco": 0.378, "ecw_pierna_izq": 0.379, "ecw_pierna_der": 0.38, "desconocidos": nombres})
    assert out["area_visceral_cm2"] == 78.4 and out["angulo_fase"] == 6.3 and out["agua_total_masa_magra_pct"] == 73.4
    assert [out[f"ecw_{s}"] for s in basculas.catalogo()["segmentos"]] == [0.376, 0.377, 0.378, 0.379, 0.38]
    assert out["desconocidos"] == ["Edad metabólica", "Leg Index", "x" * basculas.MAX_NOMBRE]
    assert len(_leer({"peso_kg": 80, "desconocidos": [f"Dato {chr(65 + i)}" for i in range(26)]})["desconocidos"]) == h.MAX_DESCONOCIDOS


def test_otra_marca_solo_valores():
    out = _leer({"modelo": "Tanita BC-418", "peso_kg": 80, "mme_kg": 35, "pgc": 20, "rangos": {"peso_kg": [60, 81]},
                 "pct": {"mme_kg": 110, "magra_tronco_kg": 101}, "estimados": ["mme_kg"], "escalas": {"pgc": REGLA_H}})
    assert out == {"peso_kg": 80, "mme_kg": 35, "pgc": 20, "rangos": {"peso_kg": [60, 81]}, "pct": {"magra_tronco_kg": 101},
                   "bascula": "Tanita BC-418"}


def test_csv_columna_de_modelo_y_desconocidas():
    for columna in ("Equipment", "Model", "Device", "Measurement device.", "Equipo"):
        csv = (f"Date,{columna},Weight(kg),Percent Body Fat(%),Skeletal Muscle Mass(kg),Metabolic Age,Empty,Name\n"
               "20261101000000,InBody770,80,20,35,33,-,Ana\n").encode()
        assert il.mediciones_csv(csv)[0]["bascula"] == "InBody 770", columna
        assert il.desconocidos_csv(csv) == ["metabolic age"], columna
    assert il.desconocidos_csv(b"a,b,c,d\n1,2,3,4\n") == [] and il.desconocidos_excel(b"x") == []
