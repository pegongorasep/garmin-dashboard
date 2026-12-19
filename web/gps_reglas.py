"""The GPS numbers of an outing, read from apps/shared/gps_rules.json (the single source; see scripts/gps_rules.py).
Served at GET /api/app/gps; the apps keep a compiled copy of the same file as defaults."""
import json
from functools import lru_cache
from pathlib import Path

ARCHIVO = Path(__file__).resolve().parent.parent / "apps" / "shared" / "gps_rules.json"


@lru_cache(maxsize=1)
def cargar() -> dict:
    """The file as `{version, rules: {key: number}}` (what the apps get). Raises ValueError if a value is outside its range."""
    datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
    reglas = {}
    for clave, regla in datos["rules"].items():
        if not regla["min"] <= regla["value"] <= regla["max"]:
            raise ValueError(f"gps_rules.json: {clave} is outside its range")
        reglas[clave] = regla["value"]
    return {"version": int(datos["version"]), "rules": reglas}
