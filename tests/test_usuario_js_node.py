"""web/estaticos/usuario.js: a handle the person typed or pasted is never replaced by the suggestion that arrives late."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

HARNESS = r"""
const fs = require("fs");
const listeners = new Map();
const mk = (extra = {}) => ({ value: "", dataset: {}, listeners: {}, textContent: "",
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); },
  dispatchEvent(e) { (this.listeners[e.type] || []).forEach((f) => f(e)); }, ...extra });
const campo = mk(), nombre = mk(), apellido = mk(), estado = mk();
const form = { querySelector: (s) => (s.includes("nombre") ? nombre : apellido) };
campo.form = form;
const caja = { dataset: { sugerir: "1" }, querySelector: (s) => (s.includes("usuario-estado") ? estado : campo) };
global.document = { getElementById: () => caja };
let responder;
global.fetch = (url) => new Promise((ok) => { if (url.includes("sugerir")) responder = () => ok({ ok: true, json: async () => ({ usuario: "rosi.hernandez" }) });
  else ok({ ok: true, json: async () => ({ estado: "ok" }) }); });
global.Event = class { constructor(t) { this.type = t; this.isTrusted = false; } };
eval(fs.readFileSync(process.argv[2], "utf8"));
(async () => {
  nombre.value = "Rosi"; apellido.value = "Hernandez";
  apellido.dispatchEvent({ type: "change" });              // blur of the surname asks for a suggestion
  campo.value = "rosi";                                      // the person pastes / dictates: no keydown at all
  campo.dispatchEvent({ type: "input", isTrusted: true });
  responder();                                               // the suggestion arrives late
  await new Promise((r) => setTimeout(r, 20));
  console.log(JSON.stringify(campo.value));
})();
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_un_usuario_pegado_o_dictado_no_se_pisa_con_la_sugerencia(tmp_path):
    arch = tmp_path / "harness.js"
    arch.write_text(HARNESS)
    out = subprocess.run(["node", str(arch), str(ROOT / "web" / "estaticos" / "usuario.js")], capture_output=True, text=True, timeout=30)
    assert json.loads(out.stdout.strip()) == "rosi", out.stderr
