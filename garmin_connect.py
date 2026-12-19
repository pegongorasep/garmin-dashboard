"""Descarga historial de la Garmin Connect Personal API a data/.

Auth: POST con 'Authorization: ApiKey <key>' devuelve un JWT en texto plano
(vive 24h, sin refresh); el resto de llamadas usan 'Authorization: Bearer <jwt>'.
"""
import argparse
import io
import json
import os
import re
import sys
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))   # se corre como archivo: la raíz del repo al path
from dashboard.metricas import carreras as m_carreras  # noqa: E402
from dashboard.metricas import corridas as m_corridas  # noqa: E402
from dashboard.metricas import zonas as m_zonas  # noqa: E402
from dashboard.ajustes import USER_DIR, ConfigError, cargar_config, config_por_defecto  # noqa: E402

load_dotenv(USER_DIR / ".env")
load_dotenv(Path(__file__).parent / ".env")

BASE_URL = "https://personal.connectapi.garmin.com"
TOKEN_URL = f"{BASE_URL}/personalapitoken-service/personal-api/personal-api-key/token"
DATA_DIR = USER_DIR / "data"
try:
    CONFIG = cargar_config()
except ConfigError:
    if (USER_DIR / "config.yaml").exists():   # existe pero está mal: que truene como siempre
        raise
    CONFIG = config_por_defecto()   # repo nuevo que solo es tubo de datos: no hay config.yaml
RUN_TYPES = CONFIG["run_types"]
CROSSFIT_TYPES = [t for t in CONFIG["tipos_con_detalle"] if t not in RUN_TYPES]


RESUMEN: dict = {}   # lo que `scripts/subir.py` anota para el registro técnico (solo números y el camino limpio); `main()` lo reinicia


def _anota(**campos) -> None:
    """Llena RESUMEN. Anotar nunca lanza ni cambia lo que hace la bajada."""
    try:
        RESUMEN.update(campos)
    except Exception:   # noqa: BLE001
        pass


def _suma(campo: str) -> None:
    try:
        RESUMEN[campo] = RESUMEN.get(campo, 0) + 1
    except Exception:   # noqa: BLE001
        pass


def ruta_limpia(path: str) -> str:
    """El camino propio de Garmin sin consulta y con todo dígito vuelto N (ids y fechas), apto para un log."""
    return re.sub(r"[0-9]+", "N", str(path).split("?")[0])


class KeyRechazada(SystemExit):
    """Garmin rechazó la key (SystemExit con mensaje: sale con 1 e imprime el texto, como siempre)."""


ESPERAS_429 = (10, 30, 60, 120)   # segundos entre reintentos cuando Garmin frena (429) o falla un momento (5xx)
ESPERA_MAX = 180                  # tope a lo que pida Garmin en Retry-After
TIMEOUT_TOKEN = 30                # segundos que esperamos la respuesta de Garmin al pedir el token


def _espera(resp, intento: int) -> float:
    try:
        pedida = float(resp.headers.get("Retry-After", ""))
    except (TypeError, ValueError):
        pedida = 0
    return min(ESPERA_MAX, max(pedida, ESPERAS_429[intento]))


def get_access_token(dormir=time.sleep) -> str:
    """Pide el JWT. Un 429, un 5xx, un corte de conexión o un timeout esperan y se reintentan (como `Client.get`);
    400/401/403 son la key rechazada (sale al instante)."""
    resp = None
    for intento in range(len(ESPERAS_429) + 1):
        ultimo = intento >= len(ESPERAS_429)
        try:
            resp = requests.post(TOKEN_URL, headers={"Authorization": f"ApiKey {os.environ['PERSONAL_API_KEY']}"},
                                 timeout=TIMEOUT_TOKEN)
        except (requests.ConnectionError, requests.Timeout) as e:
            if ultimo:
                raise
            espera = ESPERAS_429[intento]
            print(f"[garmin] {type(e).__name__} al pedir el token: espero {espera:.0f} s y reintento", flush=True)
            _suma("esperas_5xx")
            dormir(espera)
            continue
        if (resp.status_code == 429 or resp.status_code >= 500) and not ultimo:
            espera = _espera(resp, intento)
            print(f"[garmin] HTTP {resp.status_code} al pedir el token: espero {espera:.0f} s y reintento", flush=True)
            _suma("esperas_429" if resp.status_code == 429 else "esperas_5xx")
            dormir(espera)
            continue
        break
    if resp.status_code in (400, 401, 403):
        # Mensaje para quien lee el log del workflow (casi siempre: la key expiró o se borró).
        raise KeyRechazada(f"ERROR: Garmin rechazó la key ({resp.status_code}). Probablemente expiró: crea una nueva en "
                           "https://connect.garmin.com/app/settings/personalApiToken y guárdala con "
                           "`gh secret set PERSONAL_API_KEY`.")
    resp.raise_for_status()
    return resp.text.strip()


class Client:
    def __init__(self, token: str, dormir=time.sleep):
        self.session = requests.Session()
        self.session.headers["Authorization"] = f"Bearer {token}"
        self.dormir = dormir

    def _pide(self, path: str, params: dict | None):
        """GET con reintentos: un 429 (demasiadas peticiones) o un 5xx esperan y se reintentan; devuelve la respuesta."""
        _anota(ruta=ruta_limpia(path))
        for intento in range(len(ESPERAS_429) + 1):
            resp = self.session.get(f"{BASE_URL}{path}", params=params or {}, timeout=60)
            if (resp.status_code == 429 or resp.status_code >= 500) and intento < len(ESPERAS_429):
                espera = _espera(resp, intento)
                print(f"[garmin] HTTP {resp.status_code}: espero {espera:.0f} s y reintento", flush=True)
                _suma("esperas_429" if resp.status_code == 429 else "esperas_5xx")
                self.dormir(espera)
                continue
            break
        return resp

    def get(self, path: str, params: dict | None = None):
        resp = self._pide(path, params)
        if resp.status_code == 204:
            return None
        resp.raise_for_status()
        return resp.json()

    def get_bytes(self, path: str, params: dict | None = None) -> bytes:
        """Igual que `get` (mismos reintentos) pero devuelve el cuerpo crudo (p. ej. el ZIP de un .fit)."""
        resp = self._pide(path, params)
        resp.raise_for_status()
        return resp.content


def es_429(e: Exception) -> bool:
    return getattr(getattr(e, "response", None), "status_code", None) == 429


def date_chunks(start: date, end: date, max_days: int):
    cur = start
    while cur <= end:
        chunk_end = min(cur + timedelta(days=max_days - 1), end)
        yield cur, chunk_end
        cur = chunk_end + timedelta(days=1)


def pull_daily(c: Client, start: date, end: date) -> dict:
    out = {"daily_summaries": [], "sleep": [], "hrv": [], "body_battery": [], "stress": []}
    for s, e in date_chunks(start, end, 28):
        a, b = s.isoformat(), e.isoformat()
        out["daily_summaries"] += (
            c.get("/usersummary-service/v2/dailysummaries", {"startDate": a, "endDate": b})
            or {}
        ).get("data", [])
        out["sleep"] += c.get(
            "/sleep-service/sleep/dailySleepSummariesByDate", {"startDate": a, "endDate": b}
        ) or []
        out["hrv"] += (c.get(f"/hrv-service/hrv/daily/{a}/{b}") or {}).get("hrvSummaries", [])
        out["body_battery"] += c.get(
            "/wellness-service/wellness/bodyBattery/reports/daily",
            {"startDate": a, "endDate": b},
        ) or []
        out["stress"] += c.get(f"/usersummary-service/stats/stress/daily/{a}/{b}") or []
    return out


def pull_activities(c: Client, since: date, hasta: date | None = None, anteriores: list | None = None) -> list:
    """Actividades de `since` a `hasta` (inclusive; sin `hasta`, hasta hoy). La lista viene de la más nueva a la más vieja.
    Si se pasa `anteriores`, se le agregan las fechas (AAAA-MM-DD) de lo paginado que es más viejo que `since`."""
    activities, start, page = [], 0, 100
    while True:
        batch = c.get(
            "/activitylist-service/activities/search/activities",
            {"start": start, "limit": page},
        ) or []
        activities += batch
        if len(batch) < page or batch[-1]["startTimeLocal"][:10] < since.isoformat():
            break
        start += page
    if anteriores is not None:
        anteriores += [a["startTimeLocal"][:10] for a in activities if a["startTimeLocal"][:10] < since.isoformat()]
    tope = hasta.isoformat() if hasta else "9999-12-31"
    return [a for a in activities if since.isoformat() <= a["startTimeLocal"][:10] <= tope]


def pull_historial(c: Client, desde: str | None = None) -> list:
    """Corridas de la cuenta (todas, o las de `desde` AAAA-MM-DD en adelante), solo con lo necesario para las mejores
    marcas. Sin nombres, IDs ni GPS. Pagina la lista de actividades hasta el final (o hasta pasar de `desde`)."""
    corridas, start, page = [], 0, 100
    while True:
        batch = c.get("/activitylist-service/activities/search/activities", {"start": start, "limit": page}) or []
        for a in batch:
            tipo = (a.get("activityType") or {}).get("typeKey")
            if tipo not in RUN_TYPES or (desde and a["startTimeLocal"][:10] < desde):
                continue
            corridas.append({"startTimeLocal": a["startTimeLocal"], "activityType": {"typeKey": tipo},
                             "distance": a.get("distance"), "duration": a.get("duration"),
                             "eventType": {"typeKey": (a.get("eventType") or {}).get("typeKey")},
                             **{k: v for k, v in a.items() if k.startswith("fastestSplit_")}})
        if len(batch) < page or (desde and batch and batch[-1]["startTimeLocal"][:10] < desde):
            return corridas
        start += page


def detalle_serie(c: Client, key: str) -> dict:
    """Serie de la actividad desde el .fit original (descarga oficial, un ZIP): ritmo de cada km (para carreras) y
    [seg, metros, fc] cada 5 s. Del .fit solo se leen tiempo, distancia y FC: nada de GPS ni lo demás.
    Cualquier fallo (HTTP, ZIP, FIT) se propaga: `pull_activity_details` deja la actividad pendiente."""
    registros = m_corridas.registros_de_fit(_registros_fit(c.get_bytes(f"/download-service/files/activity/{key}")))
    return {"ritmos_km": m_corridas.ritmos_km_de_registros(registros), "serie": m_corridas.serie_de_registros(registros)}


def _registros_fit(zip_bytes: bytes) -> list:
    """[(timestamp, metros, fc)] de los `record` del .fit dentro del ZIP. Se descarta todo lo demás al instante."""
    from garmin_fit_sdk import Decoder, Stream   # lazy: only run syncs need the FIT SDK
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        nombre = next(n for n in z.namelist() if n.lower().endswith(".fit"))
        fit = z.read(nombre)
    mensajes, errores = Decoder(Stream.from_byte_array(bytearray(fit))).read(
        apply_scale_and_offset=True, convert_datetimes_to_dates=True, convert_types_to_strings=False,
        enable_crc_check=False, expand_sub_fields=False, expand_components=False, merge_heart_rates=False)
    if errores:
        raise ValueError(f"FIT decode error ({len(errores)})")
    return [(r.get("timestamp"), r.get("distance"), r.get("heart_rate")) for r in mensajes.get("record_mesgs") or []]


def load_json(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def tramos(summary: dict) -> list:
    """Tramos de trote/caminata (RWD_*) del detalle: solo tiempos, distancias y FC, sin GPS."""
    return [{"tipo": t.get("splitType"), "seg": t.get("duration"), "m": t.get("distance"),
             "fc": t.get("averageHR"), "n": t.get("noOfSplits")}
            for t in summary.get("splitSummaries") or []]


def _avisa_detalles(avance, i: int, n: int, ultimo, ahora=time.monotonic):
    """Avisa `detalles` (i de n) como mucho cada 3 s o cada 10 %; devuelve (t, i) del último aviso."""
    t = ahora()
    if ultimo is None or t - ultimo[0] >= 3 or i - ultimo[1] >= max(1, n // 10) or i == n:
        avance("detalles", i - 1, n)
        return (t, i)
    return ultimo


def pull_activity_details(c: Client, activities: list, avance=None) -> dict:
    """Pide RPE y sensación (y tramos de trote/caminata y serie de FC en corridas); reusa lo ya completo.
    Una actividad de los últimos 7 días sin RPE se vuelve a pedir (Pedro puede ponerlo después).
    Si Garmin sigue frenando (429) aun con reintentos, deja de pedir detalles: los que faltan (de las más viejas)
    se piden en la siguiente corrida, y el resto de la descarga sigue."""
    tipos = RUN_TYPES + CROSSFIT_TYPES
    path = DATA_DIR / "activity_details.json"
    cache = load_json(path)
    out = {}
    hoy = date.today()
    con_detalle = [a for a in activities if a["activityType"]["typeKey"] in tipos]
    def _vigente(a) -> bool:
        tipo = a["activityType"]["typeKey"]
        es_corrida = tipo in RUN_TYPES
        carrera = es_corrida and m_carreras.es_carrera(a, CONFIG)
        reciente = (hoy - date.fromisoformat(a["startTimeLocal"][:10])).days <= 7
        return m_corridas.detalle_vigente(cache.get(str(a["activityId"])), es_corrida, carrera, reciente)

    # solo las que de verdad se van a pedir cuentan en el aviso `detalles` (las de la caché salen al instante)
    por_pedir = {a["activityId"] for a in con_detalle if not _vigente(a)}
    n, ultimo, frenado, k = len(por_pedir), None, False, 0
    for i, a in enumerate(con_detalle, 1):
        if a["activityId"] in por_pedir:
            k += 1
            if avance:
                ultimo = _avisa_detalles(avance, k, n, ultimo)
        tipo = a["activityType"]["typeKey"]
        key, es_corrida = str(a["activityId"]), tipo in RUN_TYPES
        carrera = es_corrida and m_carreras.es_carrera(a, CONFIG)
        reciente = (hoy - date.fromisoformat(a["startTimeLocal"][:10])).days <= 7
        if m_corridas.detalle_vigente(cache.get(key), es_corrida, carrera, reciente):
            out[key] = cache[key]
            continue
        if frenado:
            _suma("faltan")
            if key in cache:
                out[key] = cache[key]   # lo que ya había, aunque esté incompleto
            continue
        try:
            nuevo = _detalle(c, key, es_corrida, carrera)
        except Exception as e:   # noqa: BLE001 - one activity must not stop the sync (KeyRechazada is SystemExit: passes)
            if not es_429(e):
                _pendiente(e, key, cache, out, hoy)
                continue
            frenado = True
            _suma("faltan")
            print(f"[garmin] Garmin sigue frenando: faltan detalles de {len(con_detalle) - i + 1} actividades, van en la siguiente corrida", flush=True)
            if key in cache:
                out[key] = cache[key]
            continue
        out[key] = nuevo
    path.write_text(json.dumps(out, separators=(",", ":")))   # compacto: la serie de FC es larga
    return out


def _pendiente(e: Exception, key: str, cache: dict, out: dict, hoy: date) -> None:
    """A failed fetch of one activity: all or nothing. Keeps what was cached (never a partial detail), marks it pending
    (asked again for 7 days, `detalle_vigente`) and logs only the error class: no ids, names or messages."""
    estado = getattr(getattr(e, "response", None), "status_code", None)
    if estado == 401:
        raise e   # the token itself is bad: not an activity problem, the sync fails loudly
    _suma("pendientes")
    print(f"[garmin] one activity detail failed ({type(e).__name__}{f' {estado}' if estado else ''}): pending", flush=True)
    out[key] = {**cache.get(key, {}), "pendiente_desde": hoy.isoformat()}


def _detalle(c: Client, key: str, es_corrida: bool, carrera: bool) -> dict:
    """Detalle de una actividad: RPE, sensación y pulso; en corridas, tramos y serie (y ritmos por km si es carrera)."""
    detalle = c.get(f"/activity-service/activity/{key}") or {}
    s = detalle.get("summaryDTO", {})
    rpe = s.get("directWorkoutRpe")
    out = {"rpe": rpe / 10 if rpe is not None else None,
           "feel": s.get("directWorkoutFeel"),
           "pulso": m_zonas.pulso_de_detalle(detalle)}   # solo "banda"/"muñeca": nada del dispositivo
    if es_corrida:
        out["splits"] = tramos(detalle)
        extra = detalle_serie(c, key)
        out["serie"] = extra["serie"]
        if carrera:
            out["ritmos_km"] = extra["ritmos_km"]
    return out


def historial_fin(hasta, inicio_bloque: date, desde: str | None, anteriores: list, historial: list) -> bool:
    """True solo si Garmin ya no tiene nada más viejo que el bloque (solo con --actividades-hasta): ninguna actividad
    de la lista ni ninguna corrida del historial cae en [`desde` (sin él, cualquier fecha), inicio del bloque)."""
    if hasta is None:
        return False
    ini = inicio_bloque.isoformat()
    fechas = list(anteriores) + [str(h.get("startTimeLocal") or "")[:10] for h in historial]
    return not any(f and f < ini and (not desde or f >= desde) for f in fechas)


def main(argv=None, cliente=None, avance=None) -> None:
    ap = argparse.ArgumentParser(description="Baja los datos de Garmin a data/")
    ap.add_argument("semanas_salud", nargs="?", type=int, default=16, help="semanas de salud (por defecto 16)")
    ap.add_argument("dias_posicional", nargs="?", type=int, help="días de actividades (igual que --dias-actividades)")
    ap.add_argument("--semanas-salud", dest="semanas_salud_opcion", type=int, choices=range(0, 53), metavar="N",
                    help="semanas de salud (0-52; 0 = no pedir salud, para los bloques viejos del historial)")
    ap.add_argument("--dias-actividades", type=int, help="días de actividades (por defecto 120)")
    ap.add_argument("--historial-desde", metavar="AAAA-MM-DD", help="solo las corridas del historial desde esta fecha")
    ap.add_argument("--actividades-hasta", metavar="AAAA-MM-DD",
                    help="bloque del historial: solo actividades hasta esta fecha (con --dias-actividades contados desde ella)")
    args = ap.parse_args(argv)
    health_weeks = args.semanas_salud if args.semanas_salud_opcion is None else args.semanas_salud_opcion
    activity_days = args.dias_actividades or args.dias_posicional or 120
    if args.historial_desde:
        date.fromisoformat(args.historial_desde)   # falla claro si no es fecha
    hasta = date.fromisoformat(args.actividades_hasta) if args.actividades_hasta else None

    RESUMEN.clear()
    _anota(paso="arranca")
    today = date.today()
    aviso = avance or (lambda *a, **k: None)
    c = cliente or Client(get_access_token())
    DATA_DIR.mkdir(exist_ok=True)

    aviso("busca")
    _anota(paso="busca")
    inicio_bloque = (hasta or today) - timedelta(days=activity_days)
    anteriores: list = []
    activities = pull_activities(c, inicio_bloque, hasta, anteriores)
    aviso("encuentra", total=len(activities), ids=[a["activityId"] for a in activities])
    _anota(paso="detalles", actividades=len(activities))
    details = pull_activity_details(c, activities, avance)
    aviso("salud")
    _anota(paso="salud", detalles=len(details))
    historial = pull_historial(c, args.historial_desde)
    fin = historial_fin(hasta, inicio_bloque, args.historial_desde, anteriores, historial)
    (DATA_DIR / "historial_corridas.json").write_text(json.dumps(historial, indent=1))
    datasets = {
        "daily": pull_daily(c, today - timedelta(weeks=health_weeks), today) if health_weeks else
        {"daily_summaries": [], "sleep": [], "hrv": [], "body_battery": [], "stress": []},
        "activities": activities,
        "hr_zones": c.get("/biometric-service/heartRateZones/v2"),
        "profile": c.get("/userprofile-service/userprofile/settings"),
    }
    for name, payload in datasets.items():
        (DATA_DIR / f"{name}.json").write_text(json.dumps(payload, indent=2, default=str))

    (DATA_DIR / "meta.json").write_text(json.dumps({
        "pulled_at": today.isoformat(),
        "pulled_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "historial_fin": fin,
    }))
    print(f"OK: {len(datasets['activities'])} actividades, "
          f"{len(details)} detalles, {len(historial)} corridas en el historial, "
          f"{len(datasets['daily']['daily_summaries'])} días de salud -> {DATA_DIR}")


if __name__ == "__main__":
    main()
