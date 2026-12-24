"""Simulates a watch / phone source for one persona: uploads one run or walk the way the native apps do.

    .venv/bin/python scripts/sim/actividad.py ana@sim.example --km 5 --min 32 [--tipo correr|caminar] [--hora 07:30] [--dia YYYY-MM-DD]

Same path as the apps (docs/CONTRATO_APP.md §3): sign in with `POST /api/app/codigo` + `/api/app/entrar` (the code is read from the
mail recorder), create the connection key with `POST /api/app/conexion`, then `POST /api/app/actividades` with the `sesion` cookie and
the `X-Ahi-Conexion` header. Only talks to 127.0.0.1. The start time is today (simulated) at --hora (default: 30 minutes ago).
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

if str(Path(__file__).resolve().parents[2]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.sim import comun  # noqa: E402

USER_AGENT = "AhiLaLlevasApp/1.0 (android)"


def _post(base: str, path: str, body: dict, headers: dict | None = None) -> tuple[int, dict]:
    request = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": USER_AGENT, **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}


def sign_in(base: str, carpeta: Path, email: str) -> dict:
    """The app's own sign-in: ask for a code, read it from the mail recorder, trade it for a session, then ask for a connection key."""
    antes = len(comun.leer_log(carpeta / "correo.log"))
    _post(base, "/api/app/codigo", {"correo": email, "idioma": "es"})
    for _ in range(20):
        if len(comun.leer_log(carpeta / "correo.log")) > antes:
            break
        time.sleep(0.25)
    mail = comun.ultimo_correo(carpeta, email)
    if mail is None or not mail["codigo"] or len(comun.leer_log(carpeta / "correo.log")) <= antes:
        raise comun.SimError(f"No llegó código para {email}: ¿ya creó su cuenta en el navegador?")
    status, body = _post(base, "/api/app/entrar", {"correo": email, "codigo": mail["codigo"]})
    if status != 200 or "sesion" not in body:
        raise comun.SimError(f"La app no dejó entrar a {email} (HTTP {status}).")
    status, key = _post(base, "/api/app/conexion", {}, {"Cookie": f"sesion={body['sesion']}"})
    if status != 200:
        raise comun.SimError(f"No se pudo crear la llave de conexión (HTTP {status}).")
    return {"sesion": body["sesion"], "conexion": key["conexion"]}


def credentials(base: str, carpeta: Path, email: str, fresh: bool = False) -> dict:
    archivo = carpeta / f"fuente_{email.replace('@', '_at_')}.json"
    if archivo.exists() and not fresh:
        return json.loads(archivo.read_text())
    datos = sign_in(base, carpeta, email)
    archivo.write_text(json.dumps(datos))
    return datos


def build_activity(email: str, start_local: datetime, km: float, minutes: float, kind: str, zone: str) -> dict:
    end_local = start_local + timedelta(minutes=minutes)
    return {"id": f"sim-{email}-{start_local:%Y%m%dT%H%M}", "inicio": start_local.isoformat(timespec="seconds"),
            "fin": end_local.isoformat(timespec="seconds"), "zona": zone, "tipo": kind, "distancia_m": round(km * 1000),
            "duracion_s": round(minutes * 60), "app": "SimWatch"}


def upload(base: str, creds: dict, activity: dict) -> tuple[int, dict]:
    headers = {"Cookie": f"sesion={creds['sesion']}", "X-Ahi-Conexion": creds["conexion"]}
    return _post(base, "/api/app/actividades", {"fuente": "hc", "actividades": [activity], "borradas": [], "reposo": []}, headers)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("email")
    ap.add_argument("--km", type=float, required=True)
    ap.add_argument("--min", type=float, required=True, dest="minutos")
    ap.add_argument("--tipo", choices=("correr", "caminar"), default="correr")
    ap.add_argument("--hora", default=None, help="HH:MM local; por defecto 30 min antes de la hora simulada")
    ap.add_argument("--dia", default=None, help="YYYY-MM-DD local (por defecto, el día simulado de hoy)")
    ap.add_argument("--run", default=None)
    args = ap.parse_args(argv)
    try:
        carpeta = comun.run_dir(args.run)
        reloj = comun.abrir_reloj(carpeta)
        local = reloj.local()
        base = f"http://127.0.0.1:{int((carpeta / 'puerto').read_text())}"
        day = datetime.fromisoformat(args.dia).date() if args.dia else local.date()
        if args.hora:
            hour, minute = (int(x) for x in args.hora.split(":"))
            start = datetime(day.year, day.month, day.day, hour, minute, tzinfo=reloj.zona())
        else:
            start = datetime.combine(day, local.time(), tzinfo=reloj.zona()) - timedelta(minutes=args.minutos + 30)
        activity = build_activity(args.email.lower(), start, args.km, args.minutos, args.tipo, reloj.zona().key)
        creds = credentials(base, carpeta, args.email.lower())
        status, body = upload(base, creds, activity)
        if status in (401, 409):   # the session or the key was lost: sign in again, like the app would
            creds = credentials(base, carpeta, args.email.lower(), fresh=True)
            status, body = upload(base, creds, activity)
        print(json.dumps({"http": status, "id": activity["id"], "inicio": activity["inicio"], **body}, ensure_ascii=False))
        return 0 if status == 200 else 1
    except comun.SimError as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
