"""Director helper: run N fast simulated days. Each day uploads the scripted walks and runs of every persona (through the
native-app path, `actividad.py`) and closes the day (`dia.py cerrar-dia`). Nobody opens the app on a fast day.

    SIM_RUN=corrida4 .venv/bin/python scripts/sim/rapido.py 12 [--saltar lupe,beto] [--semilla 7]

The personas come from `personas.json` in the run directory (see docs/SIMULACION.md):

    [{"email": "lupe@sim.example", "tipo": "caminar", "km": [2.4, 3.8], "min_por_km": 14.2,
      "dias": [0, 1, 2, 3, 4, 5], "prob": 0.8, "hora": "07:10", "largo": {"dia": 5, "km": [10.5, 13.0]}}]

`dias` are weekdays (0 = Monday). `prob` is the chance of going out on one of those days. `largo` is optional: on that weekday
the distance comes from its own range (a runner's long run). Run it from the repo root.
"""
import argparse
import datetime
import json
import os
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PY = str(ROOT / ".venv" / "bin" / "python")
RESTART_EVERY = 5   # the sign-in limiter is per IP and in memory: restarting the server clears it (the data stays)


def run(*args: str) -> str:
    return subprocess.run([PY, *args], cwd=ROOT, capture_output=True, text=True, env=os.environ).stdout


def run_dir() -> Path:
    """The directory of the current run, resolved like every other tool of the harness (SIM_BASE / SIM_RUN)."""
    sys.path.insert(0, str(ROOT))
    from scripts.sim import comun
    return comun.run_dir(os.environ.get("SIM_RUN"))


def today() -> datetime.date:
    return datetime.date.fromisoformat(run("scripts/sim/dia.py", "ahora").split()[0])


def upload(persona: dict, km: float) -> None:
    out = run("scripts/sim/actividad.py", persona["email"], "--km", f"{km:.1f}", "--min", str(int(km * persona["min_por_km"])),
              "--tipo", persona["tipo"], "--hora", persona.get("hora", "07:00"))
    ok = '"http": 200' in out
    print(f"  {persona['email']:24s} {persona['tipo']:7s} {km:4.1f} km {'ok' if ok else 'FALLO ' + out[-120:]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dias", type=int)
    ap.add_argument("--saltar", default="", help="comma-separated e-mail prefixes that stay home during this stretch")
    ap.add_argument("--semilla", type=int, default=7)
    ap.add_argument("--personas", default="", help="path of personas.json (default: the one in the run directory)")
    args = ap.parse_args()
    if not os.environ.get("SIM_RUN"):
        raise SystemExit("set SIM_RUN=<run name>")
    personas = json.loads(Path(args.personas or run_dir() / "personas.json").read_text())
    skip = {s for s in args.saltar.split(",") if s}
    random.seed(args.semilla)
    for n in range(args.dias):
        if n % RESTART_EVERY == 0:
            run("scripts/sim/servidor.py", "parar")
            run("scripts/sim/servidor.py", "iniciar", "--run", os.environ["SIM_RUN"])
        day = today()
        weekday = day.weekday()
        print(day, "LMXJVSD"[weekday])
        for persona in personas:
            if persona["email"].split("@")[0] in skip or weekday not in persona["dias"]:
                continue
            if random.random() >= persona.get("prob", 1.0):
                continue
            largo = persona.get("largo")
            lo, hi = largo["km"] if largo and largo["dia"] == weekday else persona["km"]
            upload(persona, random.uniform(lo, hi))
        for line in run("scripts/sim/dia.py", "cerrar-dia").splitlines():
            if "avisadas=" in line and "avisadas=0" not in line:
                print("  ", line.strip()[:110])


if __name__ == "__main__":
    main()
