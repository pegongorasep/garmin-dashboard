"""Start / stop the simulation web server (the real app, a fresh SQLite, a file clock, recorders for e-mail and push).

    .venv/bin/python scripts/sim/servidor.py iniciar [--run NOMBRE] [--nuevo] [--inicio 2026-12-28T08:00] [--puerto 8031]
    .venv/bin/python scripts/sim/servidor.py parar [--run NOMBRE]
    .venv/bin/python scripts/sim/servidor.py estado [--run NOMBRE]
"""
import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

if str(Path(__file__).resolve().parents[2]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.sim import comun  # noqa: E402


def _vivo(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _responde(puerto: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/salud", timeout=2):
            return True
    except urllib.error.HTTPError:
        return True   # it answered (any status)
    except OSError:
        return False


def _pid(carpeta: Path) -> int | None:
    archivo = carpeta / "servidor.pid"
    try:
        pid = int(archivo.read_text())
    except (OSError, ValueError):
        return None
    return pid if _vivo(pid) else None


def iniciar(args) -> int:
    carpeta = comun.run_dir(args.run or "sesion")
    base = comun.base_dir()
    if _pid(carpeta):
        puerto = int((carpeta / "puerto").read_text())
        print(f"Ya estaba corriendo en http://127.0.0.1:{puerto}")
        print(carpeta)
        return 0
    if args.nuevo and carpeta.exists():
        if base.resolve() not in carpeta.resolve().parents:
            raise comun.SimError(f"Me niego a borrar {carpeta}: no está dentro de {base}.")
        shutil.rmtree(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    if not (carpeta / "reloj.json").exists():
        comun.iniciar_reloj(carpeta, args.inicio)
    (carpeta / "puerto").write_text(str(args.puerto))
    log = (carpeta / "servidor.log").open("ab")
    proceso = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "_servir", "--run", str(carpeta), "--puerto", str(args.puerto)],
                               stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True, cwd=comun.ROOT)
    (carpeta / "servidor.pid").write_text(str(proceso.pid))
    for _ in range(120):
        if proceso.poll() is not None:
            raise comun.SimError(f"El servidor se cayó al arrancar; mira {carpeta / 'servidor.log'}")
        if _responde(args.puerto):
            break
        time.sleep(0.5)
    else:
        raise comun.SimError(f"El servidor no respondió en 60 s; mira {carpeta / 'servidor.log'}")
    base.mkdir(parents=True, exist_ok=True)
    (base / "ACTUAL").write_text(str(carpeta))
    print(f"Servidor en http://127.0.0.1:{args.puerto}  (hora simulada: {comun.describir(comun.abrir_reloj(carpeta))})")
    print(carpeta)
    return 0


def parar(args) -> int:
    carpeta = comun.run_dir(args.run)
    pid = _pid(carpeta)
    if pid is None:
        print("No estaba corriendo.")
        return 0
    os.kill(pid, signal.SIGTERM)
    for _ in range(40):
        if not _vivo(pid):
            break
        time.sleep(0.25)
    else:
        os.kill(pid, signal.SIGKILL)
    (carpeta / "servidor.pid").unlink(missing_ok=True)
    print("Servidor detenido.")
    return 0


def estado(args) -> int:
    carpeta = comun.run_dir(args.run)
    pid = _pid(carpeta)
    puerto = int((carpeta / "puerto").read_text()) if (carpeta / "puerto").exists() else comun.PORT_DEFAULT
    print(f"{carpeta}\n{'corriendo' if pid and _responde(puerto) else 'detenido'} (pid {pid}) puerto {puerto}")
    return 0


def servir(args) -> int:
    import uvicorn

    app = comun.crear_app_sim(Path(args.run), args.puerto)
    try:
        uvicorn.run(app, host="127.0.0.1", port=args.puerto, log_level="warning")
    finally:
        app.state.motor.dispose()
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("iniciar")
    p.add_argument("--run", default=None, help="nombre de la corrida (carpeta dentro de la base) o ruta; por defecto «sesion»")
    p.add_argument("--nuevo", action="store_true", help="borra la corrida anterior con ese nombre y empieza de cero")
    p.add_argument("--inicio", default=comun.INICIO_DEFAULT, help="fecha y hora simuladas locales, solo si la corrida es nueva")
    p.add_argument("--puerto", type=int, default=comun.PORT_DEFAULT)
    for nombre in ("parar", "estado"):
        sub.add_parser(nombre).add_argument("--run", default=None)
    p = sub.add_parser("_servir")
    p.add_argument("--run", required=True)
    p.add_argument("--puerto", type=int, required=True)
    args = ap.parse_args(argv)
    try:
        return {"iniciar": iniciar, "parar": parar, "estado": estado, "_servir": servir}[args.cmd](args)
    except comun.SimError as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
