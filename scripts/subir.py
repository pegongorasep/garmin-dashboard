"""Lo corre `motor.yml` en el repo de cada persona: pide instrucciones a la web y le sube el paquete de data/.

Solo `requests` y la librería estándar (más dashboard/paquete.py del motor). `instrucciones` nunca falla; `subir`
sale con 1 si la subida falla (se ve en rojo) y con 0 si subió o si el repo aún no está vinculado.

  python subir.py instrucciones   imprime los argumentos para garmin_connect.py (vacío = los de siempre)
  python subir.py avance <paso>   avisa a la web el paso de la corrida (nunca falla)
  python subir.py bajar <args>    corre garmin_connect.py avisando su avance; error -> aviso + salida 1
  python subir.py fallo           avisa `otra` si no se avisó ya un error (nunca falla)
  python subir.py registro        manda a la web el registro técnico de la corrida (nunca falla; sin datos personales)
  python subir.py subir           arma el paquete de <GARMIN_USER_DIR>/data y lo sube

Variables: AHILALLEVAS_URL (la web), ACTIONS_ID_TOKEN_REQUEST_URL/TOKEN (las pone GitHub con `id-token: write`),
GITHUB_REPOSITORY_ID (la sal de los ids), GARMIN_USER_DIR, RESULTADO (job.status, solo para `registro`).
"""
import gzip
import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # se corre como archivo: la raíz del repo al path

URL_POR_DEFECTO = "https://ahilallevas.com"
TIMEOUT = 60
REINTENTOS = 2
ESPERA = 5
SUBIDO, NO_VINCULADO, FALLO = "subido", "no_vinculado", "fallo"
ARGS_OK = re.compile(r"^(?:--dias-actividades [0-9]{1,4})?(?: ?--historial-desde [0-9]{4}-[0-9]{2}-[0-9]{2})?"
                     r"(?: ?--semanas-salud [0-9]{1,2})?(?: ?--actividades-hasta [0-9]{4}-[0-9]{2}-[0-9]{2})?$")
VERSION_MOTOR = 3   # 3: entiende `actividades_hasta` (bloques del historial) y `semanas_salud` 0
TIMEOUT_AVISO = 8
ESPACIO_AVISOS = 2.0   # segundos mínimos entre avisos de `detalles`
RAIZ = Path(__file__).resolve().parent.parent   # el motor: de aquí sale el «lugar» de un error (nunca una ruta completa)


def _ent(minimo: int, maximo: int):
    return lambda v: isinstance(v, int) and not isinstance(v, bool) and minimo <= v <= maximo


def _rx(patron: str, largo: int):
    comp = re.compile(patron)
    return lambda v: isinstance(v, str) and len(v) <= largo and v.isascii() and comp.fullmatch(v) is not None


def _fecha_ok(v) -> bool:
    try:
        return isinstance(v, str) and len(v) == 10 and v.isascii() and date.fromisoformat(v) is not None
    except ValueError:
        return False


# Registro técnico: lista blanca por campo (la web la revisa otra vez). Nunca texto libre, mensajes de excepción, URLs ni ids.
CAMPOS_REGISTRO = {
    "resultado": lambda v: v in ("ok", "error", "cancelado", "garmin_ocupado"),
    "paso": lambda v: v in ("arranca", "prepara", "busca", "encuentra", "detalles", "salud", "sube", "termina"),
    "error": _rx(r"[A-Za-z_][A-Za-z0-9_]{0,39}", 40),
    "http": _ent(100, 599),
    "ruta": _rx(r"(?:/[A-Za-z0-9_.\-]{1,40}){1,8}", 120),
    "lugar": _rx(r"[A-Za-z0-9_]{1,40}\.py:[0-9]{1,5}", 60),
    "actividades": _ent(0, 100000), "detalles": _ent(0, 100000), "faltan": _ent(0, 100000), "pendientes": _ent(0, 100000),
    "esperas_429": _ent(0, 100000), "esperas_5xx": _ent(0, 100000),
    "segundos": _ent(0, 86400), "subida_http": _ent(100, 599),
    "subida": lambda v: v in (SUBIDO, NO_VINCULADO, FALLO),
    "bloque_hasta": _fecha_ok, "dias": _ent(0, 400), "semanas": _ent(0, 60), "motor": _ent(0, 1000),
}


def _archivo_registro() -> Path | None:
    """Donde los pasos (procesos aparte) dejan lo que van anotando; None si no hay dónde (p. ej. fuera del workflow)."""
    base = os.environ.get("RUNNER_TEMP") or (Path(os.environ["GARMIN_USER_DIR"]) / "data" if os.environ.get("GARMIN_USER_DIR") else None)
    return Path(base) / "ahi-registro.json" if base else None


def _limpio(campos) -> dict:
    if not isinstance(campos, dict):
        return {}
    return {k: v for k, v in campos.items() if k in CAMPOS_REGISTRO and CAMPOS_REGISTRO[k](v)}


def anotar(**campos) -> None:
    """Suma campos al registro de la corrida. Nunca lanza, nunca imprime y nunca cambia un código de salida."""
    try:
        f = _archivo_registro()
        if f is None:
            return
        try:
            previo = json.loads(f.read_text())
        except Exception:   # noqa: BLE001  sin archivo o ilegible: se empieza de nuevo
            previo = {}
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({**_limpio(previo), **_limpio(campos)}))
    except Exception:   # noqa: BLE001
        pass


def _lugar(tb) -> str | None:
    """«archivo.py:línea» del último marco del traceback que está dentro del motor (nunca una ruta completa)."""
    ultimo = None
    while tb is not None:
        ruta = Path(tb.tb_frame.f_code.co_filename).resolve()
        if RAIZ in ruta.parents and "site-packages" not in ruta.parts:
            ultimo = f"{ruta.name}:{tb.tb_lineno}"
        tb = tb.tb_next
    return ultimo


def _anota_bajada(inicio: float, reloj, e: BaseException | None = None) -> None:
    """Lo que dejó garmin_connect (RESUMEN) más, si falló, la clase del error, su código HTTP y el lugar. Nunca el mensaje."""
    try:
        g = getattr(sys.modules.get("garmin_connect"), "RESUMEN", None) or {}
        campos = {k: g.get(k) for k in ("paso", "actividades", "detalles", "faltan", "pendientes", "esperas_429", "esperas_5xx", "ruta")}
        campos["segundos"] = int(reloj() - inicio)
        if e is not None:
            campos.update(error=type(e).__name__, http=getattr(getattr(e, "response", None), "status_code", None),
                          lugar=_lugar(e.__traceback__))
        anotar(**{k: v for k, v in campos.items() if v is not None})
    except Exception:   # noqa: BLE001
        pass


def _url() -> str:
    return os.environ.get("AHILALLEVAS_URL", URL_POR_DEFECTO).rstrip("/")


def _avisa(texto: str) -> None:
    print(f"[ahi-la-llevas] {texto}", file=sys.stderr)


def token_oidc(entorno=os.environ, http=requests) -> str:
    """Token OIDC de GitHub Actions con `audience` = la web."""
    url, token = entorno.get("ACTIONS_ID_TOKEN_REQUEST_URL"), entorno.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
    if not url or not token:
        raise RuntimeError("no hay token OIDC (¿falta `id-token: write`?)")
    r = http.get(url, params={"audience": _url()}, headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()["value"]


def _pedir(ruta: str, cuerpo: bytes | None, cabeceras: dict, http=requests, dormir=time.sleep):
    """POST con timeout de 60 s y 2 reintentos (Cloud Run puede estar despertando). Devuelve la respuesta o lanza."""
    ultimo = None
    for intento in range(REINTENTOS + 1):
        try:
            r = http.post(f"{_url()}{ruta}", data=cuerpo, headers=cabeceras, timeout=TIMEOUT)
            if r.status_code < 500:
                return r
            ultimo = RuntimeError(f"la web respondió {r.status_code}")
        except requests.RequestException as e:
            ultimo = e
        if intento < REINTENTOS:
            dormir(ESPERA)
    raise ultimo


def instrucciones(http=requests, dormir=time.sleep) -> str:
    """Argumentos para garmin_connect.py. Cualquier problema -> cadena vacía (los argumentos de hoy)."""
    try:
        r = _pedir("/api/tubo/instrucciones", json.dumps({"motor_version": VERSION_MOTOR}).encode(),
                   {"Authorization": f"Bearer {token_oidc(http=http)}", "Content-Type": "application/json",
                    "X-Motor-Version": str(VERSION_MOTOR)}, http, dormir)
        if r.status_code != 200:
            _avisa(f"la web no vinculó este repo (HTTP {r.status_code}); todo sigue como siempre")
            return ""
        d = r.json()
        args = []
        if d.get("dias_actividades"):
            args.append(f"--dias-actividades {int(d['dias_actividades'])}")
        if d.get("historial_desde"):
            args.append(f"--historial-desde {d['historial_desde']}")
        if d.get("semanas_salud") is not None:
            args.append(f"--semanas-salud {int(d['semanas_salud'])}")
        if d.get("actividades_hasta"):
            args.append(f"--actividades-hasta {d['actividades_hasta']}")
        texto = " ".join(args)
        anotar(dias=d.get("dias_actividades"), semanas=d.get("semanas_salud"), bloque_hasta=d.get("actividades_hasta"))
        return texto if ARGS_OK.match(texto) else ""   # nunca se pasa al shell algo con otra forma
    except Exception as e:   # noqa: BLE001  (nunca falla el workflow)
        _avisa(f"no se pudieron pedir instrucciones a la web ({type(e).__name__}); se usan las de siempre")
        return ""


def _historial_fin(data_dir: Path) -> bool:
    """`historial_fin` de data/meta.json (lo escribe garmin_connect.py). Nunca lanza."""
    try:
        return json.loads((data_dir / "meta.json").read_text()).get("historial_fin") is True
    except Exception:   # noqa: BLE001
        return False


def subir(data_dir: Path, entorno=os.environ, http=requests, dormir=time.sleep) -> str:
    """Sube el paquete. Devuelve SUBIDO, NO_VINCULADO (la persona aún no vincula su repo: no es un fallo) o FALLO."""
    try:
        from dashboard import paquete
        pq = paquete.armar(data_dir, salt=entorno.get("GITHUB_REPOSITORY_ID", ""))
        pers = paquete.personales(data_dir.parent)
        if pers:
            pq["personales"] = pers   # la web los importa solo la primera vez
        problemas = paquete.validar(pq)
        if problemas:
            _avisa("el paquete no pasó la lista blanca, no se sube: " + "; ".join(problemas))
            anotar(subida=FALLO)
            return FALLO
        cuerpo = gzip.compress(json.dumps(pq, separators=(",", ":")).encode())
        cab = {"Authorization": f"Bearer {token_oidc(entorno, http)}",
               "Content-Type": "application/json", "Content-Encoding": "gzip"}
        if _historial_fin(data_dir):
            cab["X-Historial-Fin"] = "1"   # el paquete no cambia; una web vieja ignora la cabecera
        r = _pedir("/api/tubo/subida", cuerpo, cab, http, dormir)
        if r.status_code == 200:
            print(f"[ahi-la-llevas] datos subidos ({len(cuerpo) / 1024:.0f} KB)")
            anotar(subida=SUBIDO, subida_http=r.status_code)
            return SUBIDO
        if r.status_code == 403 and _error_de(r) == "repo no vinculado":
            _avisa("este repo aún no está vinculado a una cuenta de Ahí la Llevas: autoriza la GitHub App desde la web")
            anotar(subida=NO_VINCULADO, subida_http=r.status_code)
            return NO_VINCULADO
        _avisa(f"la web no aceptó el paquete (HTTP {r.status_code})")
        anotar(subida=FALLO, subida_http=r.status_code)
    except Exception as e:   # noqa: BLE001
        _avisa(f"no se pudo subir a la web ({type(e).__name__}: {e})")
        anotar(subida=FALLO, error=type(e).__name__, lugar=_lugar(e.__traceback__))
    return FALLO


MAX_IDS_AVANCE = 400


def _marca() -> Path:
    base = os.environ.get("RUNNER_TEMP") or (Path(os.environ.get("GARMIN_USER_DIR") or ".") / "data")
    return Path(base) / "ahi-error-avisado"


def avisar(paso: str, hechos=None, total=None, error=None, ids=None, entorno=os.environ, http=requests) -> bool:
    """Avisa el avance a la web. Nunca lanza; un 404 (web vieja) se ignora en silencio. True si la web lo recibió."""
    try:
        cuerpo = {"paso": paso}
        if hechos is not None:
            cuerpo["hechos"] = int(hechos)
        if total is not None:
            cuerpo["total"] = int(total)
        if error:
            cuerpo["error"] = error
        if ids is not None and len(ids) <= MAX_IDS_AVANCE:   # con más, no se manda (la web cuenta lo de siempre)
            from dashboard import paquete
            sal = entorno.get("GITHUB_REPOSITORY_ID", "")
            cuerpo["ids"] = [paquete.id_opaco(sal, i) for i in ids]
        r = http.post(f"{_url()}/api/tubo/avance", data=json.dumps(cuerpo).encode(),
                      headers={"Authorization": f"Bearer {token_oidc(entorno, http)}", "Content-Type": "application/json"},
                      timeout=TIMEOUT_AVISO)
        return r.status_code == 200
    except Exception:   # noqa: BLE001
        return False


def _marca_ocupado() -> Path:
    return _marca().with_name("ahi-garmin-ocupado")


def _es_tropiezo(e) -> bool:
    """Garmin falló un momento (429, 5xx, conexión o timeout) aun tras los reintentos de garmin_connect: no es culpa de nadie."""
    if isinstance(e, (requests.ConnectionError, requests.Timeout)):
        return True
    codigo = getattr(getattr(e, "response", None), "status_code", None)
    return isinstance(e, requests.HTTPError) and isinstance(codigo, int) and (codigo == 429 or codigo >= 500)


def avisar_error(codigo: str, entorno=os.environ, http=requests) -> None:
    avisar("termina", error=codigo, entorno=entorno, http=http)
    try:
        m = _marca()
        m.parent.mkdir(parents=True, exist_ok=True)
        m.write_text(codigo)
    except Exception:   # noqa: BLE001
        pass


def bajar(args: list, main_garmin=None, entorno=os.environ, http=requests, reloj=time.monotonic) -> int:
    """Corre garmin_connect.main avisando el avance. Devuelve 0 o 1 (y avisa el error)."""
    if not entorno.get("PERSONAL_API_KEY"):
        _avisa("falta PERSONAL_API_KEY")
        avisar_error("sin_key", entorno, http)
        return 1
    ultimo = {}
    inicio = reloj()
    try:
        _marca_ocupado().unlink()   # una marca de una corrida anterior (fuera de Actions) no debe saltar la subida de esta
    except OSError:
        pass

    def avance(paso, hechos=None, total=None, ids=None):
        t = reloj()
        if paso == "detalles" and t - ultimo.get(paso, -1e9) < ESPACIO_AVISOS and hechos != total:
            return
        ultimo[paso] = t
        avisar(paso, hechos, total, ids=ids, entorno=entorno, http=http)

    try:
        if main_garmin is None:
            import garmin_connect
            main_garmin = garmin_connect.main
        main_garmin(args, avance=avance)
        _anota_bajada(inicio, reloj)
        return 0
    except BaseException as e:   # noqa: BLE001  (SystemExit incluido: así se ve el mensaje de la key)
        if isinstance(e, SystemExit) and not e.code:
            _anota_bajada(inicio, reloj)
            return 0
        _anota_bajada(inicio, reloj, e)
        codigo = "key_rechazada" if (type(e).__name__ == "KeyRechazada" or _es_401(e)) else "otra"
        _avisa(str(e.code) if isinstance(e, SystemExit) and isinstance(e.code, str) else f"{type(e).__name__}: {e}")
        avisar_error(codigo, entorno, http)
        if codigo == "otra" and _es_tropiezo(e):
            # La web ya sabe del error (la sincronización queda en error, con Reintentar). El job termina en verde para no
            # mandar el correo de «falló»; `subir` no sube nada a medias y `registro` manda resultado `garmin_ocupado`.
            try:
                _marca_ocupado().write_text("1")
            except Exception:   # noqa: BLE001
                return 1   # sin marca no se puede saltar la subida: que falle como siempre
            return 0
        return 1


def _es_401(e) -> bool:
    r = getattr(e, "response", None)
    return getattr(r, "status_code", None) in (401, 403)


def fallo(entorno=os.environ, http=requests) -> None:
    """Paso `if: failure()`: avisa `otra` solo si no se avisó ya un error en esta corrida."""
    try:
        if not _marca().exists():
            avisar_error("otra", entorno, http)
    except Exception:   # noqa: BLE001
        pass


RESULTADOS = {"success": "ok", "failure": "error", "cancelled": "cancelado"}   # job.status -> `resultado`


def registro(entorno=os.environ, http=requests, dormir=time.sleep) -> bool:
    """Último paso del workflow: manda a la web lo que se anotó (más el resultado y la versión del motor). Nunca lanza;
    404/403 (web vieja o repo sin vincular) en silencio; un reintento. True si la web lo recibió."""
    try:
        try:
            campos = _limpio(json.loads(_archivo_registro().read_text()))   # sin archivo (falló antes): solo resultado y motor
        except Exception:   # noqa: BLE001
            campos = {}
        resultado = RESULTADOS.get(entorno.get("RESULTADO", ""))
        if resultado == "ok" and _marca_ocupado().exists():
            resultado = "garmin_ocupado"
        if resultado:
            campos["resultado"] = resultado
        campos["motor"] = VERSION_MOTOR
        cuerpo = json.dumps(_limpio(campos)).encode()
        cabeceras = {"Authorization": f"Bearer {token_oidc(entorno, http)}", "Content-Type": "application/json"}
        for intento in range(2):
            try:
                if http.post(f"{_url()}/api/tubo/registro", data=cuerpo, headers=cabeceras, timeout=TIMEOUT_AVISO).status_code < 500:
                    return True
            except requests.RequestException:
                pass
            if intento == 0:
                dormir(2)
    except Exception:   # noqa: BLE001
        pass
    return False


def _error_de(r) -> str:
    try:
        return str(r.json().get("error") or "")
    except Exception:   # noqa: BLE001
        return ""


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    orden = argv[0] if argv else ""
    if orden == "instrucciones":
        print(instrucciones())   # nunca falla: sin respuesta se usan los argumentos de siempre
    elif orden == "subir":
        # Un fallo real (web caída, paquete inválido, token) tumba el job para que se vea; "no vinculado" no.
        if _marca_ocupado().exists():
            _avisa("Garmin no respondió; no se sube nada esta vez")
            return 0
        res = subir(Path(os.environ.get("GARMIN_USER_DIR") or ".") / "data")
        if res == SUBIDO:
            avisar("termina")
        return 1 if res == FALLO else 0
    elif orden == "avance":
        avisar(argv[1] if len(argv) > 1 else "arranca")   # nunca falla
    elif orden == "bajar":
        return bajar(argv[1:])
    elif orden == "fallo":
        fallo()
    elif orden == "registro":
        registro()   # nunca falla
    else:
        print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
