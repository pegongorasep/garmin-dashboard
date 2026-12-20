#!/usr/bin/env python3
"""Set the latest published build and the update mode of a native app: `scripts/version_app.py <ios|android> <build> <nada|opcional|obligatorio>`.
Rewrites web/versiones_app.json (never lowers the build). The file ships with the next web deploy (commit, push, `gh workflow run web.yml`)."""
import json
import sys
from pathlib import Path

ARCHIVO = Path(__file__).resolve().parent.parent / "web" / "versiones_app.json"
PLATAFORMAS = ("ios", "android")
MODOS = ("nada", "opcional", "obligatorio")


def actualizar(plataforma: str, build: int, modo: str, archivo: Path = ARCHIVO) -> dict:
    if plataforma not in PLATAFORMAS:
        raise ValueError(f"platform must be one of {PLATAFORMAS}")
    if modo not in MODOS:
        raise ValueError(f"mode must be one of {MODOS}")
    if build < 0:
        raise ValueError("build must be >= 0")
    datos = json.loads(archivo.read_text(encoding="utf-8")) if archivo.exists() else {}
    actual = datos.get(plataforma, {}).get("build", 0)
    if build < actual:
        raise ValueError(f"build {build} is lower than the current {actual}")
    datos[plataforma] = {"build": build, "modo": modo}
    archivo.write_text(json.dumps(datos, indent=2) + "\n", encoding="utf-8")
    return datos


def main(argv: list[str]) -> int:
    if len(argv) != 3 or not argv[1].isdigit():
        print(__doc__, file=sys.stderr)
        return 2
    try:
        actualizar(argv[0], int(argv[1]), argv[2])
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"{argv[0]}: build {argv[1]}, modo {argv[2]}. Falta: commit + push + gh workflow run web.yml")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
