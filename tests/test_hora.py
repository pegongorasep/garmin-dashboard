"""web/hora.py: la zona de la persona y su «hoy»."""
from datetime import date, datetime, timezone

from dashboard.fechas import ZONA_DEFAULT
from web import hora


def test_zona_de_crudo_cfg_ausente_e_invalida():
    assert hora.zona_de({"perfil": {"zona_horaria": "Europe/Madrid"}}) == "Europe/Madrid"
    assert hora.zona_de({"timezone": "Asia/Tokyo"}) == "Asia/Tokyo"
    for raro in (None, {}, {"perfil": {}}, {"perfil": {"zona_horaria": "No/Existe"}}, {"timezone": "xx"}):
        assert hora.zona_de(raro) == ZONA_DEFAULT


def test_local_naive_es_utc():
    assert hora.local(datetime(2026, 1, 5, 12, 0), "Europe/Madrid").hour == 13


def test_hoy_cambia_de_dia_a_medianoche_en_dos_zonas():
    madrid, merida = {"perfil": {"zona_horaria": "Europe/Madrid"}}, {"perfil": {"zona_horaria": "America/Merida"}}
    antes = datetime(2026, 1, 5, 22, 59, tzinfo=timezone.utc)   # Madrid 23:59, Mérida 16:59
    despues = datetime(2026, 1, 5, 23, 0, tzinfo=timezone.utc)   # Madrid 00:00 del 6, Mérida 17:00 del 5
    assert hora.hoy_de(lambda: antes, madrid) == date(2026, 1, 5)
    assert hora.hoy_de(lambda: despues, madrid) == date(2026, 1, 6)
    assert hora.hoy_de(lambda: despues, merida) == date(2026, 1, 5)
    assert hora.hoy_de(despues.replace(tzinfo=None), None) == date(2026, 1, 5)   # instante naive = UTC, zona por defecto


def test_misma_hora_por_desfase():
    ahora = datetime(2026, 1, 5, 12, 0, tzinfo=timezone.utc)
    assert hora.misma_hora("America/Merida", "America/Mexico_City", ahora)
    assert not hora.misma_hora("America/Merida", "Europe/Madrid", ahora)
    verano = datetime(2026, 7, 5, 12, 0)   # naive = UTC; Mérida sigue en -6, Ciudad de México también
    assert hora.misma_hora("America/Merida", "America/Mexico_City", verano)
    assert not hora.misma_hora("Europe/Madrid", "Europe/London", ahora.replace(month=7))   # verano: +2 contra +1
