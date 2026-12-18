import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
from dashboard import validar

BUENO = {k: {} for k in validar.OBLIGATORIAS}


def test_valido():
    assert validar.problemas(BUENO) == []


def test_faltan_sobran_y_prohibidas():
    assert any("faltan" in p for p in validar.problemas({"generado": "x"}))
    assert any("lista blanca" in p for p in validar.problemas({**BUENO, "extra": 1}))
    malo = {**BUENO, "hoy": {"a": [{"activityName": "Corrida de X"}]}}
    assert validar.problemas(malo) == ["clave prohibida: /hoy/a[0]/activityName"]


def test_urls_solo_la_de_acciones():
    ok = {**BUENO, "ui": {"acciones_url": "https://github.com/a/b/actions/workflows/deploy.yml"}}
    assert validar.problemas(ok) == []
    assert validar.problemas({**BUENO, "hoy": {"x": "https://ejemplo.com"}}) == ["URL en el JSON: /hoy/x"]


def test_cli(tmp_path):
    f = tmp_path / "data.json"
    f.write_text(json.dumps(BUENO))
    py = [sys.executable, str(ROOT / "dashboard" / "validar.py")]
    assert subprocess.run([*py, str(f)], capture_output=True).returncode == 0
    f.write_text("{no es json")
    assert subprocess.run([*py, str(f)], capture_output=True).returncode == 1
    assert subprocess.run([*py, str(tmp_path / "nada.json")], capture_output=True).returncode == 1


def test_main_archivo_ausente_roto_malo_y_bueno(tmp_path, monkeypatch, capsys):
    def correr(ruta):
        monkeypatch.setattr(sys, "argv", ["validar", str(ruta)])
        return validar.main()

    assert correr(tmp_path / "no_existe.json") == 1
    assert "no existe" in capsys.readouterr().out
    roto = tmp_path / "roto.json"
    roto.write_text("{no es json")
    assert correr(roto) == 1
    assert "no es JSON válido" in capsys.readouterr().out
    malo = tmp_path / "malo.json"
    malo.write_text(json.dumps({"generado": "x"}))
    assert correr(malo) == 1
    assert "faltan" in capsys.readouterr().out
    bueno = tmp_path / "bueno.json"
    bueno.write_text(json.dumps(BUENO))
    assert correr(bueno) == 0
    assert "OK" in capsys.readouterr().out
