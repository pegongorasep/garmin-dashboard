"""Per-account sync orders: one account re-reads N days / sends a diagnostic, nobody else is bothered."""
from ayudas import listo
from web import cli
from web.sources import config
from web.modelos import Usuario

from test_web_sources import act, body, send, send_sleep, sleep_body   # noqa: F401


def _second(web_ctx):
    with web_ctx.sesiones() as db:
        u = Usuario(correo="b@x.com", nombre="Beto", apellido="Prueba")
        db.add(u)
        db.commit()
        return u.id


def _order(web_ctx, uid, **kw):
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        u.fuentes_releer_n = kw.get("releer", 0)
        u.fuentes_dias = kw.get("dias")
        u.fuentes_diag_n = kw.get("diag", 0)
        db.commit()


def test_no_order_is_exactly_the_global_config(web_ctx):
    uid, cl = listo(web_ctx)
    r = send(cl, body(act())).json()
    assert r["fuentes"] == config.fuentes()
    assert r["releer"] == {"id": 1, "dias": 30}   # nobody re-reads because of this change
    assert r["fuentes"]["diagnostico"] == {"id": 0}


def test_order_ids_days_and_other_accounts_untouched(web_ctx):
    uid, cl = listo(web_ctx)
    _order(web_ctx, uid, releer=2, dias=7, diag=1)
    r = send(cl, body(act())).json()
    assert r["fuentes"]["releer"] == {"id": 1 * 100_000 + 2, "dias": 7}
    assert r["releer"] == r["fuentes"]["releer"]
    assert r["fuentes"]["diagnostico"] == {"id": 1}
    other = config.fuentes(counters=(0, None, 0))
    assert other == config.fuentes()
    assert config.fuentes(counters=(0, 7, 0))["releer"] == {"id": 1, "dias": 30}


def test_days_clamped():
    assert config.fuentes(counters=(1, 500, 0))["releer"]["dias"] == config.fuentes()["max_dias_releer"]
    assert config.fuentes(counters=(1, 0, 0))["releer"]["dias"] == 1
    assert config.fuentes(counters=(1, None, 0))["releer"]["dias"] == 30


def test_global_bump_still_reaches_an_account_with_an_order(monkeypatch):
    before = config.fuentes(counters=(3, 7, 2))
    monkeypatch.setattr(config, "RESCAN_ID", 2)
    monkeypatch.setattr(config, "DIAGNOSTIC_ID", 1)
    after = config.fuentes(counters=(3, 7, 2))
    assert after["releer"]["id"] > before["releer"]["id"]
    assert after["diagnostico"]["id"] > before["diagnostico"]["id"]
    assert config.fuentes(counters=(4, 7, 2))["releer"]["id"] > after["releer"]["id"]
    assert config.fuentes()["releer"]["id"] == 2   # without an order: the global id exactly


def test_sleep_upload_answer_carries_account_fuentes(web_ctx):
    uid, cl = listo(web_ctx)
    _order(web_ctx, uid, releer=1, dias=3)
    r = send_sleep(cl, sleep_body()).json()
    assert r["fuentes"]["releer"] == {"id": 100_001, "dias": 3}


def test_cli_dry_run_then_si(web_ctx, capsys):
    uid, cl = listo(web_ctx)
    run = lambda *a: cli.main(["pedir-fuentes", "a@x.com", *a], settings=web_ctx.settings, motor=web_ctx.motor)
    assert run("--releer", "--diagnostico") == 0
    out = capsys.readouterr().out
    assert f"#{uid}" in out and "a@x.com" not in out
    assert send(cl, body(act())).json()["fuentes"] == config.fuentes()   # dry run changed nothing
    assert run("--releer", "--diagnostico", "--si") == 0
    r = send(cl, body(act())).json()["fuentes"]
    assert r["releer"] == {"id": 100_001, "dias": 7} and r["diagnostico"]["id"] == 1
    assert run("--releer", "--dias", "3", "--si") == 0
    r = send(cl, body(act())).json()["fuentes"]
    assert r["releer"] == {"id": 100_002, "dias": 3} and r["diagnostico"]["id"] == 1   # diag untouched
    other = _second(web_ctx)
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, other).fuentes_releer_n == 0
