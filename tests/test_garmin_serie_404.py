import requests

import garmin_connect
from ayudas import zip_con_fit
from dashboard.metricas import corridas


class _Resp:
    def __init__(self, status):
        self.status_code = status


class _ClientError:
    def __init__(self, status):
        self.status = status

    def get_bytes(self, path, params=None):
        raise requests.HTTPError(response=_Resp(self.status))


def test_download_errors_propagate_so_the_activity_stays_pending():
    for status in (404, 500):
        try:
            garmin_connect.detalle_serie(_ClientError(status), "1")
        except requests.HTTPError:
            continue
        raise AssertionError("an HTTP error must propagate")


class _ClientZip:
    def get_bytes(self, path, params=None):
        assert path == "/download-service/files/activity/7"
        return zip_con_fit(60, 4.0, 150)


def test_detalle_serie_from_a_real_fit_without_gps():
    r = garmin_connect.detalle_serie(_ClientZip(), "7")
    assert len(r["serie"]) == 13 and r["serie"][1] == [5, 20, 150]
    assert r["ritmos_km"] == []   # 240 m only
    assert "position" not in str(r)


def test_detalle_serie_km_paces():
    class C:
        def get_bytes(self, path, params=None):
            return zip_con_fit(500, 4.0)
    assert garmin_connect.detalle_serie(C(), "7")["ritmos_km"] == [250, 250]


def test_fit_without_heart_rate_gives_empty_series():
    class C:
        def get_bytes(self, path, params=None):
            return zip_con_fit(20, 3.0, None)
    assert garmin_connect.detalle_serie(C(), "7")["serie"] == []


def test_pending_marker_is_asked_again_for_a_week_only():
    marca = {"rpe": 5, "pulso": "banda", "splits": [], "serie": [[0, 0, 1]], "pendiente_desde": "2026-12-18"}
    assert not corridas.detalle_vigente(marca, True, reciente=True)        # asked again in each sync
    assert corridas.detalle_vigente(marca, True, reciente=False)           # after 7 days, left as is
    assert not corridas.detalle_vigente({"pendiente_desde": "2026-12-18"}, False, reciente=True)
    assert corridas.detalle_vigente({"pendiente_desde": "2026-12-01"}, True, reciente=False)
    assert not corridas.detalle_vigente(None, True, reciente=False)        # never fetched: fetched once


def test_old_entries_without_series_are_still_asked_again_when_recent():
    sin_serie = {"rpe": 5, "pulso": "banda", "splits": []}
    assert not corridas.detalle_vigente(sin_serie, True, reciente=True)
    assert corridas.detalle_vigente(sin_serie, True, reciente=False)
    assert not corridas.detalle_vigente({**sin_serie, "serie": []}, True, reciente=True)
    assert corridas.detalle_vigente({**sin_serie, "serie": [[0, 0, 100]]}, True, reciente=True)


def test_paquete_drops_the_pending_marker():
    from dashboard import paquete
    out = paquete._detalles({"1": {"pendiente_desde": "2026-12-18"}, "2": {"rpe": 3, "pendiente_desde": "x"}}, "salt")
    assert all("pendiente_desde" not in v for v in out.values()) and sorted(map(len, out.values())) == [0, 1]
