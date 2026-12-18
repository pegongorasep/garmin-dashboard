import logging

from web.db import deshacer


class _Falla:
    def rollback(self):
        raise RuntimeError("sin conexión")


def test_deshacer_loggea_y_no_truena(caplog):
    with caplog.at_level(logging.WARNING):
        deshacer(_Falla(), "algo", ValueError("x"))
    assert "algo (ValueError)" in caplog.text


def test_deshacer_sin_error_no_loggea(caplog):
    with caplog.at_level(logging.WARNING):
        deshacer(_Falla(), "algo")
    assert caplog.text == ""
