"""Viajes V8a (docs/historial/PLAN_VIAJES.md): el interruptor de Viajes ya no existe; la barra Viajes | Entreno es para todos."""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
# Referencias al interruptor de Viajes. La palabra suelta se usa para otros interruptores (notificaciones, privacidad), por eso se buscan sus formas.
PROHIBIDO = re.compile(r"interruptor\.viajes|import[^\n]*\binterruptor\b|interruptor de Viajes|(?:con|sin) interruptor\b|data-nav|navViajes")


def test_el_modulo_interruptor_no_existe():
    assert not (RAIZ / "web" / "interruptor.py").exists()


def test_nada_en_web_ni_site_habla_del_interruptor_de_viajes():
    hallados = []
    for carpeta in ("web", "site"):
        for ruta in (RAIZ / carpeta).rglob("*"):
            if not ruta.is_file() or ruta.suffix not in {".py", ".js", ".html", ".css", ".yaml", ".json"} or "__pycache__" in ruta.parts:
                continue
            for n, linea in enumerate(ruta.read_text(errors="ignore").splitlines(), 1):
                if PROHIBIDO.search(linea):
                    hallados.append(f"{ruta.relative_to(RAIZ)}:{n}")
    assert not hallados, hallados
