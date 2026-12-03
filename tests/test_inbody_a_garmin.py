"""inbody_a_garmin.py (solo Pedro): fechas, agua, IMC y que el .fit decodifique con los mismos valores."""
from datetime import timezone
from pathlib import Path

import pytest

import inbody_a_garmin as ig

EJEMPLO = Path(__file__).resolve().parent.parent / "mediciones_ejemplo.csv"


def test_fechas():
    d = ig.parsear_fecha("2026-11-13 08:29")
    assert (d.hour, d.minute) == (8, 29) and d.astimezone(timezone.utc).hour == 14  # México = UTC-6
    assert ig.parsear_fecha("13/11/2026").hour == 7  # sin hora: 07:00
    assert ig.parsear_fecha("13/11/2026 6:05").minute == 5
    assert ig.parsear_fecha("2026-11-13").date().isoformat() == "2026-11-13"
    with pytest.raises(ig.ErrorMedicion):
        ig.parsear_fecha("ayer")
    with pytest.raises(ig.ErrorMedicion):
        ig.parsear_fecha("31/02/2026")


def test_agua_e_imc():
    assert ig.agua_a_pct(49.9, 93.8) == 53.2
    assert ig.calcular_imc(93.8, 179) == 29.3
    m = ig.normalizar({"fecha": "2026-11-13", "peso_kg": "93,8", "estatura_cm": "179"})
    assert m["peso_kg"] == 93.8 and m["imc"] == 29.3


def test_errores_en_espanol_con_fila():
    assert "falta peso_kg" in str(pytest.raises(ig.ErrorMedicion, ig.normalizar, {"fecha": "2026-01-01"}).value)
    with pytest.raises(ig.ErrorMedicion, match="grasa .* fuera de rango"):
        ig.normalizar({"fecha": "2026-01-01", "peso_kg": 90, "grasa_pct": 80})
    malo = Path(__file__).with_name("_malo.csv")
    malo.write_text("fecha,peso_kg\n2026-01-01,90\n2026-01-02,10\n", encoding="utf-8-sig")
    try:
        with pytest.raises(ig.ErrorMedicion, match="fila 2"):
            ig.leer(malo)
    finally:
        malo.unlink()


def test_fit_decodifica_con_los_mismos_valores(tmp_path):
    pytest.importorskip("fit_tool")
    pytest.importorskip("garmin_fit_sdk")
    meds = ig.leer(EJEMPLO)
    assert [m["peso_kg"] for m in meds] == [94.8, 93.8]  # coma decimal y BOM bien
    salida = tmp_path / "x.fit"
    ig.escribir_fit(meds, salida)
    msgs = ig.validar_fit(salida)
    assert len(msgs) == 2
    m = msgs[1]
    assert m["weight"] == pytest.approx(93.8, abs=0.01) and m["percent_fat"] == pytest.approx(27.1, abs=0.1)
    assert m["muscle_mass"] == pytest.approx(39.1, abs=0.1) and m["percent_hydration"] == pytest.approx(53.2, abs=0.1)
    assert m["basal_met"] == pytest.approx(1846, abs=1) and m["visceral_fat_rating"] == 10
    assert m["bmi"] == pytest.approx(29.3, abs=0.1)
    assert ig.fit_a_utc(m["timestamp"]) == meds[1]["cuando"].astimezone(timezone.utc)


def test_inbody_json_de_pedro_se_lee():
    ruta = Path(__file__).resolve().parent.parent / "plan" / "inbody.json"
    if ruta.exists():
        assert ig.leer(ruta)
