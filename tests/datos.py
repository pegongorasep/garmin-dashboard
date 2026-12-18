"""Carpetas de datos para las pruebas de regla de oro: los datos falsos (siempre) y los de Pedro (si existen)."""
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
FALSOS = ROOT / "tests" / "datos_falsos"
HAY_PEDRO = (ROOT / "data" / "activities.json").exists() and (ROOT / "config.yaml").exists()

CARPETAS = [pytest.param(FALSOS, id="falsos"), *([pytest.param(ROOT, id="pedro")] if HAY_PEDRO else [])]
