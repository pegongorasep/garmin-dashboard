import json
import re
import subprocess
import sys

from scripts import gps_rules
from web import gps_reglas


def test_endpoint_serves_version_and_values(web_ctx):
    r = web_ctx.cliente().get("/api/app/gps")   # no session needed: just numbers
    assert r.status_code == 200
    d = r.json()
    fuente = json.loads(gps_rules.SOURCE.read_text())
    assert d["version"] == fuente["version"]
    assert d["rules"] == {k: v["value"] for k, v in fuente["rules"].items()}
    assert not (set(d["rules"]) & set(fuente["fixed"]))   # earth radius and split length are never served


def test_every_value_is_inside_its_range_and_commented():
    fuente = json.loads(gps_rules.SOURCE.read_text())
    assert fuente["version"] >= 1
    for clave, regla in fuente["rules"].items():
        assert regla["min"] <= regla["value"] <= regla["max"], clave
        assert regla["comment"].strip(), clave
    assert gps_reglas.cargar()["rules"].keys() == fuente["rules"].keys()


def test_generated_kotlin_is_up_to_date():
    r = subprocess.run([sys.executable, str(gps_rules.ROOT / "scripts" / "gps_rules.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_kotlin_defaults_match_the_json():
    """Parity: the compiled defaults and ranges of OutingRules.kt are the numbers of gps_rules.json."""
    fuente = json.loads(gps_rules.SOURCE.read_text())
    kt = gps_rules.KOTLIN.read_text()
    assert f"val version: Int = {fuente['version']}," in kt
    for clave, regla in fuente["rules"].items():
        nombre = gps_rules.camel(clave)
        valor = gps_rules.number(clave, regla["value"])
        assert re.search(rf"val {nombre}: (Long|Double) = {re.escape(valor)},", kt), clave
        assert f'"{clave}" to {float(regla["min"]):_}..{float(regla["max"]):_}' in kt, clave


def test_swift_defaults_match_the_json():
    """Parity: the compiled defaults and ranges of the iOS OutingRules.swift are the numbers of gps_rules.json."""
    fuente = json.loads(gps_rules.SOURCE.read_text())
    sw = gps_rules.SWIFT.read_text()
    assert f"public var version: Int = {fuente['version']}\n" in sw
    for clave, regla in fuente["rules"].items():
        valor = gps_rules.swift_number(clave, regla["value"])
        assert re.search(rf"public var {gps_rules.camel(clave)}: (Int64|Double) = {re.escape(valor)}\n", sw), clave
        assert f'"{clave}": {float(regla["min"]):_}...{float(regla["max"]):_},' in sw, clave
