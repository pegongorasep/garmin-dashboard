"""El mapa de Tu viaje se pinta con lo que de verdad manda el servidor (no con datos inventados), en cada país: así un error de JS
que solo sale con campos reales (p. ej. `vista.datos`) truena aquí y no en el teléfono."""
import json

import pytest
from test_sitio_arte import con_node
from test_sitio_viaje import PANTALLA, _node
from test_web_viaje_grupo import Mundo

import viaje as v


@con_node
@pytest.mark.parametrize("pais", ["yucatan", "holanda", "camino_primitivo"])
def test_el_mapa_del_grupo_se_pinta_con_la_respuesta_real(web_ctx, pais):
    m = Mundo(web_ctx)
    rutas = sorted(v.cargar(pais)["rutas"], key=lambda r: r.get("km", 0))
    assert m.elegir(rutas[-1]["id"], pais=pais).status_code < 400
    m.corre("Ana", 21, 30.0)
    m.corre("Beto", 22, 15.0)
    d = m.ver().json()
    assert any(r["vista"].get("datos") for r in d["rutas"])
    r = _node(PANTALLA + f"const d = {json.dumps(d)};\nVIAJE.pintarGrupo(raiz, d, {{}});\n"
              "console.log(JSON.stringify({ tocables: (raiz.querySelector('.v-mapa').innerHTML.match(/vr-tocable/g) || []).length }));")
    assert r["tocables"] > 0
