"""Shared pieces of the use-simulation harness: run directory, the sim clock, the e-mail/push recorders and the app factory.

Nothing here touches production: the database is a SQLite file inside the run directory, e-mail and push are written to
files, and the only network the app ever sees is 127.0.0.1. The app itself is never patched on disk; the clock is moved at
run time (see `instalar_reloj`) in the sim processes only.
"""
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

BASE_DEFAULT = "/private/tmp/claude-501/s/483009868295/scratchpad/sim"
PORT_DEFAULT = 8031
ZONA_DEFAULT = "America/Merida"
INICIO_DEFAULT = "2026-12-28T08:00"
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


class SimError(Exception):
    """A readable error for the CLIs (printed without a traceback)."""


def base_dir() -> Path:
    return Path(os.environ.get("SIM_BASE") or BASE_DEFAULT)


def run_dir(nombre: str | None = None) -> Path:
    """The run directory: explicit name > $SIM_RUN > the one `servidor.py iniciar` last used (`<base>/ACTUAL`)."""
    if nombre:
        return Path(nombre) if os.sep in nombre else base_dir() / nombre
    if os.environ.get("SIM_RUN"):
        return run_dir(os.environ["SIM_RUN"])
    puntero = base_dir() / "ACTUAL"
    if puntero.exists():
        return Path(puntero.read_text().strip())
    raise SimError("No hay corrida activa: arranca una con `python scripts/sim/servidor.py iniciar`.")


# ── the sim clock ──

class Reloj:
    """«Now» of the simulation, read from `reloj.json` on every call. Running clock: it ticks in real time from the anchor, so
    rate limits and «hace 3 min» behave; `fijar`/`avanzar` re-anchor it. `corre: false` freezes it (tests)."""

    def __init__(self, archivo: Path, tiempo=time.time):
        self.archivo = Path(archivo)
        self.tiempo = tiempo

    def leer(self) -> dict:
        try:
            return json.loads(self.archivo.read_text())
        except (OSError, ValueError):
            raise SimError(f"No se pudo leer el reloj ({self.archivo}).") from None

    def ahora(self) -> datetime:
        """Aware UTC instant."""
        d = self.leer()
        base = datetime.fromisoformat(d["utc"])
        if not d.get("corre", True):
            return base
        return base + timedelta(seconds=max(0.0, self.tiempo() - d["real"]))

    __call__ = ahora

    def zona(self) -> ZoneInfo:
        return ZoneInfo(self.leer().get("zona") or ZONA_DEFAULT)

    def local(self) -> datetime:
        return self.ahora().astimezone(self.zona())

    def fijar(self, instante: datetime, corre: bool | None = None) -> datetime:
        """Move the clock to `instante` (aware, or naive = local). Returns the aware UTC instant."""
        previo = self.leer() if self.archivo.exists() else {}
        zona = ZoneInfo(previo.get("zona") or ZONA_DEFAULT)
        if instante.tzinfo is None:
            instante = instante.replace(tzinfo=zona)
        utc = instante.astimezone(timezone.utc)
        datos = {"utc": utc.isoformat(), "real": self.tiempo(), "corre": previo.get("corre", True) if corre is None else corre,
                 "zona": zona.key, "local": utc.astimezone(zona).isoformat(timespec="minutes")}
        tmp = self.archivo.with_suffix(".tmp")
        tmp.write_text(json.dumps(datos))
        os.replace(tmp, self.archivo)
        return utc


def iniciar_reloj(carpeta: Path, inicio: str = INICIO_DEFAULT, zona: str = ZONA_DEFAULT, corre: bool = True) -> Reloj:
    carpeta.mkdir(parents=True, exist_ok=True)
    archivo = carpeta / "reloj.json"
    archivo.write_text(json.dumps({"utc": "2000-01-01T00:00:00+00:00", "real": time.time(), "corre": corre, "zona": zona}))
    reloj = Reloj(archivo)
    reloj.fijar(datetime.fromisoformat(inicio), corre)
    return reloj


def abrir_reloj(carpeta: Path) -> Reloj:
    return Reloj(carpeta / "reloj.json")


def describir(reloj: Reloj) -> str:
    t = reloj.local()
    return f"{t:%Y-%m-%d %H:%M} ({DIAS[t.weekday()]}) {t.tzinfo.key}"


_ACTUAL: dict = {"reloj": None}   # the clock the patched classes answer with (the last one installed in this process)
_ORIGINALES: dict = {}   # {(module, name): original object}, so `restaurar_reloj` can undo the patch (tests share their process)


class SimDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        t = _ACTUAL["reloj"].ahora()
        return t.astimezone(tz) if tz is not None else t.replace(tzinfo=None)


class SimDate(date):
    @classmethod
    def today(cls):
        return _ACTUAL["reloj"].local().date()


def instalar_reloj(reloj: Reloj) -> None:
    """Make the app's module-level «now» follow the sim clock inside THIS process (the app files stay untouched).

    - `web.modelos.ahora()` calls `datetime.now(...)` through a module global: swapping that global moves every stored timestamp,
      expiry and rate limit (every module imports the same `ahora` function).
    - A few modules call `date.today()`: their `date` name is swapped for a subclass that answers with the sim local day.
    """
    import importlib

    import web.modelos as modelos

    _ACTUAL["reloj"] = reloj
    if modelos.datetime is not SimDatetime:
        _ORIGINALES[(modelos, "datetime")] = modelos.datetime
    modelos.datetime = SimDatetime
    # The engine's «today» (dashboard/build.py) and the web's computed views: without these the plan week, the profile
    # and «this week» stay on the real date while the stored activities follow the sim clock.
    for ruta in ("dashboard.build", "web.calculo"):
        modulo = importlib.import_module(ruta)
        if getattr(modulo, "datetime", None) is datetime:
            _ORIGINALES[(modulo, "datetime")] = datetime
            modulo.datetime = SimDatetime
    for nombre in ("feed", "onboarding", "ajustes_web", "persona", "fc_perfil", "inbody_fecha"):
        try:
            modulo = importlib.import_module(f"web.{nombre}")
        except ImportError:
            continue
        if getattr(modulo, "date", None) is date:
            _ORIGINALES[(modulo, "date")] = date
            modulo.date = SimDate


def restaurar_reloj() -> None:
    """Undo `instalar_reloj` in this process (the tests call it so the patch never leaks into other tests)."""
    for (modulo, nombre), original in _ORIGINALES.items():
        setattr(modulo, nombre, original)
    _ORIGINALES.clear()
    _ACTUAL["reloj"] = None


# ── recorders ──

def _anexar(archivo: Path, registro: dict) -> None:
    with archivo.open("a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")


def grabador_correo(carpeta: Path, reloj: Reloj):
    """Replaces `app.state.enviar`: appends one JSON line per e-mail to `correo.log`; never sends anything."""
    archivo = carpeta / "correo.log"

    def enviar(settings, para, asunto, texto):
        _anexar(archivo, {"sim": reloj.local().isoformat(timespec="minutes"), "para": para, "asunto": asunto, "texto": texto})
        return True

    return enviar


def grabador_push(carpeta: Path, reloj: Reloj):
    """Replaces `app.state.mandar_push`: appends one JSON line per push to `push.log`; answers 201 for each (delivered)."""
    archivo = carpeta / "push.log"

    def mandar(envios):
        for e in envios:
            registro = {"sim": reloj.local().isoformat(timespec="minutes")}
            try:
                msg = json.loads(e.cuerpo)
                if "message" in msg:   # FCM
                    registro |= {"canal": "fcm", "token": msg["message"]["token"], **msg["message"]["notification"], **msg["message"]["data"]}
                else:
                    registro |= {"canal": "otro", "cuerpo": msg}
            except (ValueError, TypeError, KeyError):
                # Web Push bodies are encrypted (aes128gcm): record where it went; the plain notice is in the FCM line.
                registro |= {"canal": "web", "endpoint": getattr(e, "endpoint", "?"), "cifrado": True}
            _anexar(archivo, registro)
        return [201 for _ in envios]

    return mandar


def leer_log(archivo: Path) -> list[dict]:
    if not archivo.exists():
        return []
    return [json.loads(x) for x in archivo.read_text(encoding="utf-8").splitlines() if x.strip()]


def ultimo_correo(carpeta: Path, direccion: str) -> dict | None:
    """The last e-mail sent to `direccion` with its login `codigo` (6 digits) and `liga` when it has them."""
    for c in reversed(leer_log(carpeta / "correo.log")):
        if c["para"].strip().lower() == direccion.strip().lower():
            codigo = re.search(r"(?<!\d)(\d{6})(?!\d)", c["texto"])
            liga = re.search(r"https?://\S+", c["texto"])
            return {**c, "codigo": codigo.group(1) if codigo else None, "liga": liga.group(0) if liga else None}
    return None


# ── the app ──

def settings_sim(carpeta: Path, puerto: int):
    from web.config import Settings

    @dataclass
    class SimSettings(Settings):
        @property
        def cookie_segura(self) -> bool:
            # Production is https: the group/city notices and stamps on arrival only run when this is True. Chrome accepts
            # Secure cookies on 127.0.0.1, so the sim keeps the production behaviour.
            return True

    return SimSettings(database_url=f"sqlite:///{carpeta / 'sim.db'}", secret_key="sim-solo-local", base_url=f"http://127.0.0.1:{puerto}",
                       fotos_dir=str(carpeta / "fotos"), fcm_proyecto="sim-fcm", admin_correo="admin@sim.invalid")


def migrar(motor) -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(ROOT / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "web" / "alembic"))
    cfg.attributes["connection"] = motor
    command.upgrade(cfg, "head")


def crear_app_sim(carpeta: Path, puerto: int = PORT_DEFAULT):
    """The real app on a fresh (or existing) SQLite inside `carpeta`, with the file clock and the recorders."""
    from web.app import crear_app
    from web.db import crear_motor

    carpeta.mkdir(parents=True, exist_ok=True)
    reloj = abrir_reloj(carpeta)
    instalar_reloj(reloj)
    settings = settings_sim(carpeta, puerto)
    motor = crear_motor(settings.database_url)
    migrar(motor)
    with motor.connect() as conexion:   # several personas write at once: WAL avoids «database is locked» (stays set in the file)
        conexion.exec_driver_sql("PRAGMA journal_mode=WAL")
    app = crear_app(settings, motor, enviar=grabador_correo(carpeta, reloj), reloj=reloj, mandar_push=grabador_push(carpeta, reloj))
    return app


def abrir_db(carpeta: Path):
    """(settings, sessionmaker, reloj) over the sim database for the director's tools. Installs the clock patches."""
    from web.db import crear_motor, crear_sesiones

    db_file = carpeta / "sim.db"
    if not db_file.exists():
        raise SimError(f"No existe {db_file}: arranca el servidor primero.")
    reloj = abrir_reloj(carpeta)
    instalar_reloj(reloj)
    puerto = int((carpeta / "puerto").read_text()) if (carpeta / "puerto").exists() else PORT_DEFAULT
    settings = settings_sim(carpeta, puerto)
    motor = crear_motor(settings.database_url)
    return settings, crear_sesiones(motor), reloj
