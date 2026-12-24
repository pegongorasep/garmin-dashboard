"""InBody dates: two-digit years are read year first, the future is never accepted, day/year swapped twins are not stored twice."""
import json
from datetime import date, timedelta

import pytest
from ayudas import nuevo

from web import cambios, cli, inbody_haiku, inbody_lectura as il
from web import cuerpo_forma as cf
from web import cuerpo_importar as ci
from web import inbody_fecha as fe
from web.modelos import Cambio, InBody

HOY = date(2026, 12, 23)


@pytest.mark.parametrize("texto", ["24.05.25", "24/05/25", "24-05-25", "Fecha 24.05.25 13:45", "2024.05.25", "25.05.2024"])
def test_two_digit_year_is_year_first(texto):
    assert fe.fecha_en_texto(texto, HOY) == "2024-05-25"


def test_two_digit_year_never_falls_back_to_day_first():
    assert fe.fecha_en_texto("30.02.25", HOY) is None   # 2030-02-25 is the future; dd.mm.yy would give 2025-02-30, invalid anyway
    assert fe.fecha_en_texto("27.01.05", HOY) is None   # 2027-01-05 is the future; 05.01.27 (day first) is NOT silently used
    assert fe.fecha_en_texto("20.13.05", HOY) is None


def test_future_is_rejected_everywhere():
    manana = date.today() + timedelta(days=30)
    assert fe.fecha_en_texto(manana.isoformat()) is None
    assert fe.iso_valida(manana.isoformat()) is None
    assert inbody_haiku._validar({"fecha": manana.isoformat(), "peso_kg": 80}).get("fecha") is None
    assert inbody_haiku._validar({"fecha": "24.05.25", "peso_kg": 80}).get("fecha") == "2024-05-25"
    assert il._fecha_hora([[manana.isoformat()]]) == (None, None)
    with pytest.raises(Exception, match="fecha"):
        cf.medicion_desde_form({"fecha": manana.isoformat(), "peso_kg": "80", "pgc": "20", "mme_kg": "35", "bascula": "InBody 270"})


def test_csv_with_two_digit_year_dates():
    enc = "Date,Weight(kg),Skeletal Muscle Mass(kg),Percent Body Fat(%)\n"
    meds = il.mediciones_csv((enc + "24.05.25 08:30,80,35,20\n").encode())
    assert [m["fecha"] for m in meds] == ["2024-05-25"]


def test_photo_text_two_digit_year():
    assert il._fecha_hora([["Fecha de la prueba", "24.05.25 08:30"]]) == ("2024-05-25", "08:30")


def test_swapped_twin_pure_comparison():
    a = {"fecha": "2025-05-24", "peso_kg": 80, "pgc": 20, "mme_kg": 35}
    b = {"fecha": "2024-05-25", "peso_kg": 80, "pgc": 20, "mme_kg": 35}
    assert fe.es_gemela(a, b) and fe.es_gemela(b, a)
    assert not fe.es_gemela(a, {**b, "fecha": "2023-01-02"})                  # same values, unrelated date
    assert not fe.es_gemela(a, {**b, "peso_kg": 81})                          # different values, swapped date
    assert not fe.es_gemela(a, a)                                             # the same date is not a «swap»
    assert fe.es_gemela({**a, "masa_grasa_kg": 16}, b)                        # a value only one carries does not break it
    assert not fe.es_gemela({**a, "masa_grasa_kg": 16}, {**b, "masa_grasa_kg": 17})   # a shared one that differs does


def test_agregar_keeps_new_date_and_best_origin():
    vieja = {"fecha": "2025-05-24", "peso_kg": 80, "pgc": 20, "mme_kg": 35, "origen": "csv", "bascula": "InBody 270"}
    nueva = {"fecha": "2024-05-25", "peso_kg": 80, "pgc": 20, "mme_kg": 35, "origen": "manual", "bascula": "InBody 270"}
    otra = {"fecha": "2024-01-01", "peso_kg": 82, "pgc": 21, "mme_kg": 34, "origen": "manual"}
    res = cf.agregar([vieja, otra], nueva)
    assert [(m["fecha"], m["origen"]) for m in res] == [("2024-01-01", "manual"), ("2024-05-25", "csv")]
    assert [m["fecha"] for m in ci.fusionar([vieja, otra], [nueva])] == ["2024-01-01", "2024-05-25"]


def _guardar(web_ctx, uid, meds):
    with web_ctx.sesiones() as db:
        u = db.get(cli.Usuario, uid)
        cambios.aplicar_cambio(db, u, None, "sistema", "prueba", {"inbody": meds})


def _med(fecha, **extra):
    return {"fecha": fecha, "peso_kg": 80, "pgc": 20, "mme_kg": 35, "origen": "manual", "bascula": "InBody 270", **extra}


def test_inbody_cli_lists_marks_twins_and_removes(web_ctx, capsys):
    uid, _cl = nuevo(web_ctx)
    _guardar(web_ctx, uid, [_med("2024-05-25"), _med("2025-05-24"), _med("2026-01-02", peso_kg=79)])
    run = lambda *a: cli.main(list(a), settings=web_ctx.settings, motor=web_ctx.motor)   # noqa: E731
    assert run("inbody-reciente", "--correo", "c@x.com", "--n", "10") == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert "3 mediciones" in lines[0]
    por_fecha = {json.loads(x)["fecha"]: json.loads(x) for x in lines[1:]}
    assert por_fecha["2025-05-24"]["gemela"] == ["2024-05-25"] and por_fecha["2024-05-25"]["gemela"] == ["2025-05-24"]
    assert "gemela" not in por_fecha["2026-01-02"] and por_fecha["2026-01-02"]["peso_kg"] == 79
    # dry run changes nothing
    assert run("inbody-quitar", "--correo", "c@x.com", "--fecha", "2025-05-24") == 0
    assert "agrega --si" in capsys.readouterr().out
    with web_ctx.sesiones() as db:
        assert db.query(InBody).filter_by(usuario_id=uid).count() == 3
    # a date that does not exist (or is not stored) is refused
    assert run("inbody-quitar", "--correo", "c@x.com", "--fecha", "2025-02-30", "--si") == 1
    assert run("inbody-quitar", "--correo", "c@x.com", "--fecha", "2020-01-01", "--si") == 1
    assert run("inbody-quitar", "--correo", "nadie@x.com", "--fecha", "2025-05-24", "--si") == 1
    capsys.readouterr()
    assert run("inbody-quitar", "--correo", "c@x.com", "--fecha", "2025-05-24", "--si") == 0
    out = capsys.readouterr().out
    with web_ctx.sesiones() as db:
        assert sorted(m.fecha for m in db.query(InBody).filter_by(usuario_id=uid)) == ["2024-05-25", "2026-01-02"]
        cambio = db.query(Cambio).order_by(Cambio.id.desc()).first()
        assert f"cambio #{cambio.id}" in out and cambio.via == "sistema"
    assert run("deshacer-cambio", str(cambio.id)) == 0
    with web_ctx.sesiones() as db:
        assert db.query(InBody).filter_by(usuario_id=uid).count() == 3
