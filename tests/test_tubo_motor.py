"""C4: el motor avisa su avance (garmin_connect.py + scripts/subir.py)."""
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from ayudas import ENTORNO, HttpFalso, RespuestaFalsa

ROOT = Path(__file__).parent.parent
import garmin_connect as gc
from scripts import subir as sub


class ClienteFalso:
    def __init__(self, n=3):
        hoy = date.today().isoformat()
        self.acts = [{"activityId": i, "startTimeLocal": f"{hoy} 07:00:00", "activityType": {"typeKey": "running"}}
                     for i in range(n)]

    def get_bytes(self, path, params=None):
        from ayudas import zip_con_fit
        return zip_con_fit()

    def get(self, path, params=None):
        if path.endswith("search/activities"):
            return self.acts if (params or {}).get("start", 0) == 0 else []
        if "/activity/" in path:
            return {"summaryDTO": {}}
        return None


@pytest.fixture
def aislado(tmp_path, monkeypatch):
    monkeypatch.setattr(gc, "DATA_DIR", tmp_path)
    return tmp_path


def test_garmin_con_y_sin_avance(aislado):
    gc.main([], cliente=ClienteFalso())   # sin callable: igual que siempre
    avisos = []
    gc.main(["--semanas-salud", "4"], cliente=ClienteFalso(), avance=lambda p, hechos=None, total=None, ids=None: avisos.append((p, hechos, total)))
    pasos = [a[0] for a in avisos]
    assert pasos[0] == "busca" and ("encuentra", None, 3) in avisos and "detalles" in pasos and pasos[-1] == "salud"
    assert pasos.index("encuentra") < pasos.index("detalles") < pasos.index("salud")


def test_semanas_salud_opcion_gana(aislado, monkeypatch):
    vistas = []
    monkeypatch.setattr(gc, "pull_daily", lambda c, a, b: vistas.append((b - a).days) or
                        {"daily_summaries": [], "sleep": [], "hrv": [], "body_battery": [], "stress": []})
    gc.main(["8", "--semanas-salud", "3"], cliente=ClienteFalso(0))
    gc.main(["8"], cliente=ClienteFalso(0))
    assert vistas == [21, 56]
    with pytest.raises(SystemExit):
        gc.main(["--semanas-salud", "53"], cliente=ClienteFalso(0))


def _http(estado=200, cuerpo=None):
    return HttpFalso(lambda url, **kw: RespuestaFalsa(estado, cuerpo or {}),
                     lambda url, **kw: RespuestaFalsa(200, {"value": "jwt"}))


def test_instrucciones_manda_version_y_arma_args(monkeypatch):
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://actions.example/t")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "tok")
    http = _http(200, {"vinculado": True, "historial_desde": "2025-11-25", "dias_actividades": 365, "semanas_salud": 26})
    assert sub.instrucciones(http, lambda s: None) == "--dias-actividades 365 --historial-desde 2025-11-25 --semanas-salud 26"
    _, _, kw = [c for c in http.llamadas if c[0] == "post"][0]
    assert json.loads(kw["data"]) == {"motor_version": 3} and kw["headers"]["X-Motor-Version"] == "3"
    viejo = _http(200, {"vinculado": True, "dias_actividades": 30})   # web vieja: sin semanas_salud
    assert sub.instrucciones(viejo, lambda s: None) == "--dias-actividades 30"
    assert sub.ARGS_OK.match("") and sub.ARGS_OK.match("--semanas-salud 4") and sub.ARGS_OK.match("--dias-actividades 9 --semanas-salud 4") and not sub.ARGS_OK.match("--dias-actividades 9--semanas-salud 4;") and not sub.ARGS_OK.match("--semanas-salud 4; ls")


def test_instrucciones_de_un_bloque_del_historial(monkeypatch):
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://actions.example/t")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "tok")
    http = _http(200, {"vinculado": True, "dias_actividades": 30, "semanas_salud": 0, "actividades_hasta": "2026-09-30"})
    assert sub.instrucciones(http, lambda s: None) == "--dias-actividades 30 --semanas-salud 0 --actividades-hasta 2026-09-30"
    raro = _http(200, {"vinculado": True, "actividades_hasta": "2026-09-30; ls"})
    assert sub.instrucciones(raro, lambda s: None) == ""   # otra forma: nunca llega al shell


def test_bloque_baja_solo_sus_fechas_y_sin_salud(aislado, monkeypatch):
    vistas = []
    monkeypatch.setattr(gc, "pull_daily", lambda *a: vistas.append(a) or {})
    c = ClienteFalso(0)
    c.acts = [{"activityId": i, "startTimeLocal": f"{d} 07:00:00", "activityType": {"typeKey": "yoga"}}
              for i, d in enumerate(("2026-10-05", "2026-09-30", "2026-09-01", "2026-08-31"))]
    gc.main(["--dias-actividades", "29", "--semanas-salud", "0", "--actividades-hasta", "2026-09-30"], cliente=c)
    acts = json.loads((aislado / "activities.json").read_text())
    assert [a["startTimeLocal"][:10] for a in acts] == ["2026-09-30", "2026-09-01"]
    assert vistas == [] and json.loads((aislado / "daily.json").read_text())["daily_summaries"] == []


def test_avance_ignora_404_y_caidas():
    assert sub.avisar("busca", entorno=ENTORNO, http=_http(404)) is False
    assert sub.avisar("busca", entorno=ENTORNO, http=_http(200)) is True
    caido = HttpFalso(lambda u, **kw: (_ for _ in ()).throw(sub.requests.ConnectionError()), lambda u, **kw: RespuestaFalsa(200, {"value": "j"}))
    assert sub.avisar("busca", entorno=ENTORNO, http=caido) is False
    assert sub.main(["avance", "busca"]) == 0   # sin token OIDC: no truena


def _cuerpos(http):
    return [json.loads(kw["data"]) for m, u, kw in http.llamadas if m == "post" and u.endswith("/avance")]


def test_bajar_mapea_errores(tmp_path, monkeypatch):
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    env = {**ENTORNO, "PERSONAL_API_KEY": "x"}
    http = _http()
    assert sub.bajar([], lambda a, avance=None: avance("busca"), env, http) == 0
    assert _cuerpos(http) == [{"paso": "busca"}]

    http = _http()
    def rechazada(a, avance=None):
        raise gc.KeyRechazada("ERROR: Garmin rechazó la key (401)")
    assert sub.bajar([], rechazada, env, http) == 1 and _cuerpos(http)[-1]["error"] == "key_rechazada"

    class E401(Exception):
        response = type("R", (), {"status_code": 401})()
    http = _http()
    def f(a, avance=None):
        raise E401()
    assert sub.bajar([], f, env, http) == 1 and _cuerpos(http)[-1]["error"] == "key_rechazada"

    http = _http()
    def g(a, avance=None):
        raise ValueError("x")
    assert sub.bajar([], g, env, http) == 1 and _cuerpos(http)[-1]["error"] == "otra"

    http = _http()
    assert sub.bajar([], g, ENTORNO, http) == 1 and _cuerpos(http)[-1]["error"] == "sin_key"


def test_fallo_no_duplica(tmp_path, monkeypatch):
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    http = _http()
    sub.fallo(ENTORNO, http)
    sub.fallo(ENTORNO, http)
    assert [c["error"] for c in _cuerpos(http)] == ["otra"]
    # ya hubo un error avisado por bajar -> fallo no manda otro
    (tmp_path / "ahi-error-avisado").unlink()
    http = _http()
    sub.bajar([], lambda a, avance=None: 1 / 0, {**ENTORNO, "PERSONAL_API_KEY": "x"}, http)
    sub.fallo(ENTORNO, http)
    assert len(_cuerpos(http)) == 1


class _Resp:
    def __init__(self, estado, cuerpo=None, cabeceras=None, text=""):
        self.status_code, self._c, self.headers, self.text = estado, cuerpo, cabeceras or {}, text

    def json(self):
        return self._c

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f"{self.status_code}", response=self)


def test_cliente_reintenta_el_429_y_respeta_retry_after():
    esperas = []
    c = gc.Client("jwt", dormir=esperas.append)
    respuestas = iter([_Resp(429, cabeceras={"Retry-After": "45"}), _Resp(503), _Resp(200, {"ok": 1})])
    c.session.get = lambda *a, **k: next(respuestas)
    assert c.get("/x") == {"ok": 1}
    assert esperas == [45, 30]   # pide 45 (más que los 10 de base); luego el segundo escalón


def test_cliente_se_rinde_tras_los_reintentos():
    import requests
    c = gc.Client("jwt", dormir=lambda s: None)
    c.session.get = lambda *a, **k: _Resp(429)
    with pytest.raises(requests.HTTPError):
        c.get("/x")


def test_detalles_con_garmin_frenando_siguen_sin_tronar(aislado):
    import requests

    class Frena(ClienteFalso):
        pedidos = 0

        def get(self, path, params=None):
            if "/activity/" in path:
                Frena.pedidos += 1
                if Frena.pedidos > 1:   # la primera actividad pasa; luego Garmin frena
                    raise requests.HTTPError("429", response=_Resp(429))
            return super().get(path, params)

    (aislado / "activity_details.json").write_text(json.dumps({"2": {"rpe": None, "viejo": True}}))
    gc.main([], cliente=Frena(4))   # no truena: sigue con salud, historial y lo demás
    det = json.loads((aislado / "activity_details.json").read_text())
    assert set(det) == {"0", "2"} and det["2"]["viejo"]   # la 0 nueva, la 2 se queda como estaba; 1 y 3 en la siguiente
    assert (aislado / "meta.json").exists()


def test_detalles_otro_error_deja_pendiente_y_sigue(aislado, capsys):
    import requests

    class Truena(ClienteFalso):
        def get(self, path, params=None):
            if path.endswith("/activity/0"):
                raise requests.HTTPError("404", response=_Resp(404))
            return super().get(path, params)

    (aislado / "activity_details.json").write_text(json.dumps({"0": {"rpe": 3, "splits": [], "serie": [[0, 0, 1]]}}))
    gc.main([], cliente=Truena(2))
    det = json.loads((aislado / "activity_details.json").read_text())
    assert det["1"]["serie"] and "pendiente_desde" not in det["1"]          # the next activity went on
    assert det["0"]["rpe"] == 3 and det["0"]["serie"] == [[0, 0, 1]]        # the old entry is kept
    assert det["0"]["pendiente_desde"] == date.today().isoformat()
    assert gc.RESUMEN["pendientes"] == 1 and (aislado / "meta.json").exists()
    assert "one activity detail failed (HTTPError 404): pending" in capsys.readouterr().out


def test_detalle_fallido_sin_cache_es_solo_marca_y_no_trae_nada_parcial(aislado):
    import requests

    class SinFit(ClienteFalso):
        def get_bytes(self, path, params=None):
            raise requests.HTTPError("500", response=_Resp(500))

    gc.main([], cliente=SinFit(1))
    det = json.loads((aislado / "activity_details.json").read_text())
    assert det == {"0": {"pendiente_desde": date.today().isoformat()}}      # not even the rpe or splits (all or nothing)


def test_detalle_con_zip_malo_o_fit_roto_queda_pendiente(aislado):
    class ZipMalo(ClienteFalso):
        def get_bytes(self, path, params=None):
            return b"not a zip"

    gc.main([], cliente=ZipMalo(1))
    assert "pendiente_desde" in json.loads((aislado / "activity_details.json").read_text())["0"]


def test_key_rechazada_si_para_todo(aislado):
    class Rechaza(ClienteFalso):
        def get(self, path, params=None):
            if "/activity/" in path:
                raise gc.KeyRechazada("no")
            return super().get(path, params)

    with pytest.raises(gc.KeyRechazada):
        gc.main([], cliente=Rechaza(1))


def test_un_401_no_es_de_una_actividad_y_truena(aislado):
    import requests

    class SinToken(ClienteFalso):
        def get(self, path, params=None):
            if "/activity/" in path:
                raise requests.HTTPError("401", response=_Resp(401))
            return super().get(path, params)

    with pytest.raises(requests.HTTPError):
        gc.main([], cliente=SinToken(1))


def test_la_lista_de_actividades_fallida_truena(aislado):
    import requests

    class SinLista(ClienteFalso):
        def get(self, path, params=None):
            if path.endswith("search/activities"):
                raise requests.HTTPError("500", response=_Resp(500))
            return super().get(path, params)

    with pytest.raises(requests.HTTPError):
        gc.main([], cliente=SinLista(1))


# --- F2: registro técnico del tubo ---

URL_CON_ID = "https://personal.connectapi.garmin.com/activity-service/activity/123456789?token=SECRETO"


@pytest.fixture
def temporal(tmp_path, monkeypatch):
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    return tmp_path


def _anotado(temporal):
    return json.loads((temporal / "ahi-registro.json").read_text())


def _postear(http):
    return [json.loads(kw["data"]) for m, u, kw in http.llamadas if m == "post" and u.endswith("/registro")]


def test_ruta_limpia_quita_consulta_y_digitos():
    assert gc.ruta_limpia("/activity-service/activity/123456/details?maxChartSize=5000") == "/activity-service/activity/N/details"
    assert gc.ruta_limpia("/hrv-service/hrv/daily/2026-01-01/2026-01-28") == "/hrv-service/hrv/daily/N-N-N/N-N-N"


def test_resumen_de_garmin_cuenta_esperas_y_faltantes(aislado):
    class Frena(ClienteFalso):
        def get(self, path, params=None):
            if "/activity-service/activity/" in path and "details" not in path:
                resp = type("R", (), {"status_code": 429})()
                raise gc.requests.HTTPError("429 " + URL_CON_ID, response=resp)
            return super().get(path, params)
    gc.main([], cliente=Frena(3))
    assert gc.RESUMEN["paso"] == "salud" and gc.RESUMEN["actividades"] == 3 and gc.RESUMEN["faltan"] == 3
    gc.main([], cliente=ClienteFalso(2))   # main reinicia el resumen
    assert "faltan" not in gc.RESUMEN and gc.RESUMEN["actividades"] == 2


def test_bajar_anota_la_clase_http_y_lugar_sin_el_mensaje(temporal):
    class E(Exception):
        response = type("R", (), {"status_code": 500})()
    def g(a, avance=None):
        gc.RESUMEN.clear()
        gc.RESUMEN.update(paso="detalles", ruta=gc.ruta_limpia(URL_CON_ID))
        raise E("boom " + URL_CON_ID + "\nKEY=abc")
    assert sub.bajar([], g, {**ENTORNO, "PERSONAL_API_KEY": "x"}, _http()) == 1
    a = _anotado(temporal)
    assert a["error"] == "E" and a["http"] == 500 and a["paso"] == "detalles" and a["lugar"].startswith("test_tubo_motor.py:")
    assert "SECRETO" not in json.dumps(a) and "123456789" not in json.dumps(a) and "KEY" not in json.dumps(a)


@pytest.mark.parametrize("excepcion,codigo,error", [
    (KeyError("k"), "otra", "KeyError"),
    (gc.KeyRechazada("ERROR: Garmin rechazó la key (401)"), "key_rechazada", "KeyRechazada"),
    (SystemExit("texto"), "otra", "SystemExit"),
])
def test_bajar_conserva_codigos_con_excepciones_reales(temporal, excepcion, codigo, error):
    def g(a, avance=None):
        raise excepcion
    http = _http()
    assert sub.bajar([], g, {**ENTORNO, "PERSONAL_API_KEY": "x"}, http) == 1
    assert _cuerpos(http)[-1]["error"] == codigo and _anotado(temporal)["error"] == error
    assert (temporal / "ahi-error-avisado").read_text() == codigo   # la marca de error avisado sigue igual


def test_bajar_http_error_real_de_requests(temporal):
    def g(a, avance=None):
        r = RespuestaFalsa(429, {})
        raise sub.requests.HTTPError("429 Client Error for url: " + URL_CON_ID, response=r)
    assert sub.bajar([], g, {**ENTORNO, "PERSONAL_API_KEY": "x"}, _http()) == 0   # tropiezo de Garmin: el job queda en verde
    a = _anotado(temporal)
    assert a["error"] == "HTTPError" and a["http"] == 429


def test_bajar_ok_y_systemexit_vacio_siguen_en_cero(temporal):
    assert sub.bajar([], lambda a, avance=None: None, {**ENTORNO, "PERSONAL_API_KEY": "x"}, _http()) == 0
    assert "error" not in _anotado(temporal)
    def sale(a, avance=None):
        raise SystemExit(0)
    assert sub.bajar([], sale, {**ENTORNO, "PERSONAL_API_KEY": "x"}, _http()) == 0


def test_anotar_nunca_lanza_aunque_no_se_pueda_leer_ni_escribir(temporal, monkeypatch):
    (temporal / "ahi-registro.json").write_text("{no es json")
    sub.anotar(paso="busca")   # ilegible: se empieza de nuevo
    assert _anotado(temporal) == {"paso": "busca"}
    monkeypatch.setenv("RUNNER_TEMP", str(temporal / "archivo"))
    (temporal / "archivo").write_text("x")   # un archivo donde debería haber carpeta: no se puede escribir
    sub.anotar(paso="salud")
    # la bajada y su código de salida no cambian
    assert sub.bajar([], lambda a, avance=None: None, {**ENTORNO, "PERSONAL_API_KEY": "x"}, _http()) == 0
    def g(a, avance=None):
        raise ValueError("x")
    assert sub.bajar([], g, {**ENTORNO, "PERSONAL_API_KEY": "x"}, _http()) == 1


def test_anotar_descarta_lo_que_no_pasa_la_lista_blanca(temporal):
    sub.anotar(error="Mala\nClase", ruta=URL_CON_ID, lugar="/Users/x/motor.py:3", http=True, paso="otro", segundos=10 ** 9,
               bloque_hasta="2026-13-40", key="abc", correo="a@b.c", subida="subido", dias=31)
    assert _anotado(temporal) == {"subida": "subido", "dias": 31}
    sub.anotar(error="X" * 500, ruta="/a/" + "b" * 500)
    assert _anotado(temporal) == {"subida": "subido", "dias": 31}


def test_instrucciones_anota_el_rango_y_no_ensucia_stdout(temporal, monkeypatch, capsys):
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://actions.example/t")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "tok")
    http = _http(200, {"dias_actividades": 31, "semanas_salud": 0, "actividades_hasta": "2026-10-31"})
    assert sub.main(["instrucciones"]) == 0   # imprime SOLO los argumentos
    capsys.readouterr()
    assert sub.instrucciones(http, lambda s: None) == "--dias-actividades 31 --semanas-salud 0 --actividades-hasta 2026-10-31"
    salida = capsys.readouterr()
    assert salida.out == "" and _anotado(temporal) == {"dias": 31, "semanas": 0, "bloque_hasta": "2026-10-31"}
    monkeypatch.setenv("RUNNER_TEMP", "/proc/no-se-puede")   # no se puede escribir: igual responde lo de siempre
    assert sub.instrucciones(http, lambda s: None) == "--dias-actividades 31 --semanas-salud 0 --actividades-hasta 2026-10-31"


def test_subir_anota_el_resultado(temporal, tmp_path):
    http = HttpFalso(lambda url, **kw: RespuestaFalsa(403, {"error": "repo no vinculado"}),
                     lambda url, **kw: RespuestaFalsa(200, {"value": "jwt"}))
    assert sub.subir(tmp_path, ENTORNO, http, lambda s: None) == sub.NO_VINCULADO
    assert _anotado(temporal)["subida"] == "no_vinculado" and _anotado(temporal)["subida_http"] == 403


def test_registro_manda_solo_la_lista_blanca(temporal):
    sub.anotar(paso="detalles", faltan=4, esperas_429=2, ruta="/activity-service/activity/N")
    (temporal / "ahi-registro.json").write_text(json.dumps({**_anotado(temporal), "correo": "a@b.c", "key": "k", "error": "Mala\nClase"}))
    http = _http()
    assert sub.registro({**ENTORNO, "RESULTADO": "failure"}, http, lambda s: None) is True
    assert _postear(http) == [{"paso": "detalles", "faltan": 4, "esperas_429": 2, "ruta": "/activity-service/activity/N",
                               "resultado": "error", "motor": sub.VERSION_MOTOR}]
    assert http.llamadas[-1][2]["timeout"] == sub.TIMEOUT_AVISO


def test_registro_sin_archivo_manda_resultado_y_motor(temporal):
    http = _http()
    sub.registro({**ENTORNO, "RESULTADO": "cancelled"}, http, lambda s: None)
    assert _postear(http) == [{"resultado": "cancelado", "motor": sub.VERSION_MOTOR}]
    http = _http()
    sub.registro({**ENTORNO, "RESULTADO": "raro"}, http, lambda s: None)
    assert _postear(http) == [{"motor": sub.VERSION_MOTOR}]


def test_registro_nunca_falla(temporal):
    assert sub.registro({**ENTORNO}, _http(404), lambda s: None) is True   # web vieja: en silencio
    esperas = []
    caido = HttpFalso(lambda u, **kw: (_ for _ in ()).throw(sub.requests.ConnectionError()), lambda u, **kw: RespuestaFalsa(200, {"value": "j"}))
    assert sub.registro(ENTORNO, caido, esperas.append) is False and len(esperas) == 1   # un reintento
    assert len([c for c in caido.llamadas if c[0] == "post"]) == 2
    assert sub.registro({}, _http(), lambda s: None) is False   # sin token OIDC
    assert sub.main(["registro"]) == 0


def test_motor_yml_termina_con_el_registro():
    import yaml
    pasos = yaml.safe_load((ROOT / ".github" / "workflows" / "motor.yml").read_text())["jobs"]["build"]["steps"]
    ultimo = pasos[-1]
    assert "subir.py registro || true" in ultimo["run"] and ultimo["if"] == "always()"
    assert ultimo["env"]["RESULTADO"] == "${{ job.status }}" and "GARMIN_USER_DIR" in ultimo["env"]
    assert pasos[-2]["if"] == "failure()"


# --- E2: el historial termina cuando Garmin ya no tiene más
class ListaFalsa:
    """Lista de actividades de la más nueva a la más vieja, paginada como Garmin."""
    def __init__(self, fechas, tipo="running"):
        self.acts = [{"activityId": i, "startTimeLocal": f"{d} 07:00:00", "activityType": {"typeKey": tipo}, "distance": 5000.0,
                      "duration": 1800.0} for i, d in enumerate(fechas)]

    def get_bytes(self, path, params=None):
        from ayudas import zip_con_fit
        return zip_con_fit()

    def get(self, path, params=None):
        if path.endswith("search/activities"):
            p = params or {}
            return self.acts[p.get("start", 0):p.get("start", 0) + p.get("limit", 100)]
        return {"summaryDTO": {}} if "/activity/" in path else None


def _fin(aislado, fechas, *args):
    gc.main(["--dias-actividades", "30", "--semanas-salud", "0", *args], cliente=ListaFalsa(fechas))
    return json.loads((aislado / "meta.json").read_text())["historial_fin"]


def test_historial_fin_segun_lo_que_queda_atras(aislado):
    bloque = ["--actividades-hasta", "2026-09-30"]   # el bloque cubre 2026-08-31 a 2026-09-30
    assert _fin(aislado, [], *bloque) is True                                   # cuenta vacía
    assert _fin(aislado, ["2026-09-20", "2026-09-10", "2026-09-01"], *bloque) is True   # todo cae en este bloque
    assert _fin(aislado, ["2026-09-20", "2026-08-15"], *bloque) is False        # algo más viejo
    assert _fin(aislado, ["2026-09-20", "2023-01-05"], *bloque) is False        # un mes vacío con algo de hace años: sigue
    assert _fin(aislado, ["2026-09-20", "2026-08-15"], *bloque, "--historial-desde", "2026-09-01") is True   # lo viejo no se pide
    assert _fin(aislado, ["2026-09-20"]) is False                               # sin --actividades-hasta nunca


def test_historial_fin_con_mas_de_100_actividades_y_la_segunda_confirmacion(aislado):
    muchas = [f"2026-09-{1 + i % 28:02d}" for i in range(250)]
    assert _fin(aislado, sorted(muchas, reverse=True), "--actividades-hasta", "2026-09-30") is True
    assert _fin(aislado, sorted(muchas, reverse=True) + ["2020-01-01"], "--actividades-hasta", "2026-09-30") is False
    # la corrida vieja solo la ve pull_historial (segunda confirmación)
    assert gc.historial_fin(date(2026, 9, 30), date(2026, 8, 31), None, [], [{"startTimeLocal": "2025-01-01 07:00:00"}]) is False
    assert gc.historial_fin(date(2026, 9, 30), date(2026, 8, 31), None, [], [{"startTimeLocal": "2026-09-01 07:00:00"}]) is True


def test_meta_nueva_no_sale_en_el_paquete_y_subir_manda_la_cabecera(tmp_path):
    from dashboard import paquete
    (tmp_path / "meta.json").write_text(json.dumps({"pulled_at": "2026-11-01", "pulled_at_utc": "x", "historial_fin": True}))
    assert "historial_fin" not in json.dumps(paquete.armar(tmp_path, salt="s")["archivos"]["meta"])
    visto = []
    http = HttpFalso(lambda url, **kw: visto.append(kw["headers"]) or RespuestaFalsa(200, {}),
                     lambda url, **kw: RespuestaFalsa(200, {"value": "jwt"}))
    assert sub.subir(tmp_path, ENTORNO, http, lambda s: None) == sub.SUBIDO
    assert visto[-1].get("X-Historial-Fin") == "1"
    (tmp_path / "meta.json").write_text(json.dumps({"pulled_at": "2026-11-01", "historial_fin": False}))
    sub.subir(tmp_path, ENTORNO, http, lambda s: None)
    assert "X-Historial-Fin" not in visto[-1]
    (tmp_path / "meta.json").write_text("no es json")   # roto o viejo: como siempre
    assert sub._historial_fin(tmp_path) is False and sub._historial_fin(tmp_path / "no-existe") is False


class _Post:
    def __init__(self, *respuestas):
        self.it, self.n = iter(respuestas), 0

    def __call__(self, url, **kw):
        self.n += 1
        assert kw.get("timeout")
        r = next(self.it)
        if isinstance(r, Exception):
            raise r
        return r


def test_token_reintenta_5xx_429_y_cortes(monkeypatch):
    monkeypatch.setenv("PERSONAL_API_KEY", "x")
    gc.RESUMEN.clear()
    esperas = []
    post = _Post(_Resp(504), _Resp(429, cabeceras={"Retry-After": "50"}), gc.requests.ConnectionError("x"),
                 gc.requests.Timeout("t"), _Resp(200, text=" jwt \n"))
    monkeypatch.setattr(gc.requests, "post", post)
    assert gc.get_access_token(dormir=esperas.append) == "jwt"
    assert esperas == [10, 50, 60, 120] and gc.RESUMEN["esperas_5xx"] == 3 and gc.RESUMEN["esperas_429"] == 1


def test_token_se_rinde_y_levanta_el_error_transitorio(monkeypatch):
    monkeypatch.setenv("PERSONAL_API_KEY", "x")
    monkeypatch.setattr(gc.requests, "post", lambda *a, **k: _Resp(504))
    with pytest.raises(gc.requests.HTTPError) as e:
        gc.get_access_token(dormir=lambda s: None)
    assert e.value.response.status_code == 504
    monkeypatch.setattr(gc.requests, "post", lambda *a, **k: (_ for _ in ()).throw(gc.requests.Timeout("t")))
    with pytest.raises(gc.requests.Timeout):
        gc.get_access_token(dormir=lambda s: None)


@pytest.mark.parametrize("codigo", [400, 401, 403])
def test_token_rechazado_no_reintenta(monkeypatch, codigo):
    monkeypatch.setenv("PERSONAL_API_KEY", "x")
    post = _Post(_Resp(codigo))
    monkeypatch.setattr(gc.requests, "post", post)
    with pytest.raises(gc.KeyRechazada):
        gc.get_access_token(dormir=lambda s: pytest.fail("no debe esperar"))
    assert post.n == 1


def test_bajar_tropiezo_de_garmin_avisa_a_la_web_y_sale_en_verde(temporal):
    for e in (sub.requests.HTTPError("504", response=RespuestaFalsa(504, {})), sub.requests.ConnectionError("x"),
              sub.requests.Timeout("t")):
        def g(a, avance=None, e=e):
            raise e
        http = _http()
        assert sub.bajar([], g, {**ENTORNO, "PERSONAL_API_KEY": "x"}, http) == 0
        assert _cuerpos(http)[-1]["error"] == "otra"           # la web ve el error y ofrece Reintentar
        assert (temporal / "ahi-garmin-ocupado").exists()
        assert _anotado(temporal)["error"] == type(e).__name__


def test_con_tropiezo_no_se_sube_y_el_registro_dice_garmin_ocupado(temporal, monkeypatch):
    def g(a, avance=None):
        raise sub.requests.HTTPError("429", response=RespuestaFalsa(429, {}))
    http = _http()
    assert sub.bajar([], g, {**ENTORNO, "PERSONAL_API_KEY": "x"}, http) == 0
    antes = len(http.llamadas)
    monkeypatch.setenv("GARMIN_USER_DIR", str(temporal))
    assert sub.main(["subir"]) == 0 and len(http.llamadas) == antes   # nada de subir ni de «termina»
    sub.registro({**ENTORNO, "RESULTADO": "success"}, http, lambda s: None)
    r = _postear(http)[-1]
    assert r["resultado"] == "garmin_ocupado" and r["http"] == 429


def test_errores_reales_siguen_en_rojo(temporal):
    def key(a, avance=None):
        raise gc.KeyRechazada("ERROR: Garmin rechazó la key (401)")
    def r400(a, avance=None):
        raise sub.requests.HTTPError("404", response=RespuestaFalsa(404, {}))
    for g in (key, r400, lambda a, avance=None: (_ for _ in ()).throw(ValueError("bug"))):
        assert sub.bajar([], g, {**ENTORNO, "PERSONAL_API_KEY": "x"}, _http()) == 1
        assert not (temporal / "ahi-garmin-ocupado").exists()
    assert sub.bajar([], lambda a, avance=None: None, {**ENTORNO, "PERSONAL_API_KEY": "x"}, _http()) == 0


def test_resultado_garmin_ocupado_en_las_dos_listas_blancas():
    from web import registro as reg
    assert sub.CAMPOS_REGISTRO["resultado"]("garmin_ocupado") and reg.CAMPOS["resultado"]("garmin_ocupado")
    assert not sub.CAMPOS_REGISTRO["resultado"]("otro") and not reg.CAMPOS["resultado"]("otro")


def test_encuentra_manda_ids_y_detalles_cuenta_solo_las_pedidas(aislado):
    hoy = date.today().isoformat()
    # 5 corridas, 4 con detalle completo en la caché (viejas, con RPE): solo 1 se pide
    c = ClienteFalso(0)
    c.acts = [{"activityId": i, "startTimeLocal": f"{date.today() - timedelta(days=12)} 07:00:00", "activityType": {"typeKey": "running"}} for i in range(4)]
    c.acts.append({"activityId": 9, "startTimeLocal": f"{hoy} 07:00:00", "activityType": {"typeKey": "running"}})
    cache = {str(i): {"rpe": 3.0, "feel": 50, "pulso": "banda", "splits": [], "serie": []} for i in range(4)}
    (aislado / "activity_details.json").write_text(json.dumps(cache))
    avisos = []
    gc.main([], cliente=c, avance=lambda p, hechos=None, total=None, ids=None: avisos.append((p, hechos, total, ids)))
    assert ("encuentra", None, 5, [0, 1, 2, 3, 9]) in avisos
    assert [a for a in avisos if a[0] == "detalles"] == [("detalles", 0, 1, None)]
    # todo en caché: no se avisa `detalles`
    avisos.clear()
    gc.main([], cliente=c, avance=lambda p, hechos=None, total=None, ids=None: avisos.append((p, hechos, total, ids)))
    assert [a for a in avisos if a[0] == "detalles"] == [("detalles", 0, 1, None)]   # la de hoy (sin RPE, reciente) se vuelve a pedir
    c.acts = c.acts[:4]
    avisos.clear()
    gc.main([], cliente=c, avance=lambda p, hechos=None, total=None, ids=None: avisos.append((p, hechos, total, ids)))
    assert not [a for a in avisos if a[0] == "detalles"]   # todo en caché: no se avisa `detalles`


def test_avisar_ids_opacos_y_tope():
    from dashboard import paquete
    env = {**ENTORNO, "GITHUB_REPOSITORY_ID": "77"}
    http = _http(200)
    assert sub.avisar("encuentra", total=2, ids=[1, 2], entorno=env, http=http)
    assert _cuerpos(http)[-1] == {"paso": "encuentra", "total": 2, "ids": [paquete.id_opaco("77", 1), paquete.id_opaco("77", 2)]}
    sub.avisar("encuentra", total=401, ids=list(range(401)), entorno=env, http=http)
    assert "ids" not in _cuerpos(http)[-1]   # más de 400: no se mandan
    sub.avisar("busca", entorno=env, http=http)
    assert _cuerpos(http)[-1] == {"paso": "busca"}   # tubo sin ids: igual que siempre
