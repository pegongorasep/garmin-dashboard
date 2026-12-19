import requests

import garmin_connect


class _Resp:
    def __init__(self, status):
        self.status_code = status


class _Client:
    def __init__(self, status):
        self.status = status

    def get(self, path, params=None):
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
