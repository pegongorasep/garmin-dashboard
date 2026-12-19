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
    assert garmin_connect.detalle_serie(_Client(404), "1") == {"ritmos_km": [], "serie": []}


def test_series_other_errors_still_raise():
    try:
        garmin_connect.detalle_serie(_Client(500), "1")
    except requests.HTTPError:
        return
    raise AssertionError("a 500 must still raise")
