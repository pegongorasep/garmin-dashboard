import io
import zipfile

import requests

import garmin_connect


class _Resp:
    def __init__(self, status):
        self.status_code = status


class _Client:
    def __init__(self, status):
        self.status = status

    def get_bytes(self, path, params=None):
        raise requests.HTTPError(response=_Resp(self.status))


def test_series_404_is_skipped():
    assert garmin_connect.detalle_serie(_Client(404), "1") is None


def test_series_other_errors_still_raise():
    try:
        garmin_connect.detalle_serie(_Client(500), "1")
    except requests.HTTPError:
        return
    raise AssertionError("a 500 must still raise")


def test_missing_series_is_pending_for_a_week():
    from dashboard.metricas import corridas
    sin_serie = {"rpe": 5, "pulso": "banda", "splits": []}
    assert not corridas.detalle_vigente(sin_serie, True, reciente=True)      # asked again
    assert corridas.detalle_vigente(sin_serie, True, reciente=False)         # after 7 days, left as is
    assert not corridas.detalle_vigente({**sin_serie, "serie": []}, True, reciente=True)
    assert corridas.detalle_vigente({**sin_serie, "serie": [[0, 0, 100]]}, True, reciente=True)


def _zip(nombre="a.fit", datos=b"x"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(nombre, datos)
    return buf.getvalue()


class _ClientZip:
    def get_bytes(self, path, params=None):
        assert path == "/download-service/files/activity/7"
        return _zip()


def test_detalle_serie_from_zip(monkeypatch):
    seen = {}

    class FakeDecoder:
        def __init__(self, stream):
            pass

        def read(self, **kw):
            base = __import__("datetime").datetime(2026, 1, 1, tzinfo=__import__("datetime").timezone.utc)
            td = __import__("datetime").timedelta
            recs = [{"timestamp": base + td(seconds=i), "distance": i * 4.0, "heart_rate": 140,
                     "position_lat": 1, "position_long": 2} for i in range(0, 501)]
            seen["kw"] = kw
            return {"record_mesgs": recs}, []

    import garmin_fit_sdk
    monkeypatch.setattr(garmin_fit_sdk, "Decoder", FakeDecoder)
    r = garmin_connect.detalle_serie(_ClientZip(), "7")
    assert r["ritmos_km"] == [250, 250]
    assert len(r["serie"]) == 101 and r["serie"][1] == [5, 20, 140]
    assert "position" not in str(r)


def test_detalle_serie_decode_errors_raise(monkeypatch):
    import pytest
    import garmin_fit_sdk

    class Bad:
        def __init__(self, s):
            pass

        def read(self, **kw):
            return {}, ["boom"]

    monkeypatch.setattr(garmin_fit_sdk, "Decoder", Bad)
    with pytest.raises(ValueError):
        garmin_connect.detalle_serie(_ClientZip(), "7")
