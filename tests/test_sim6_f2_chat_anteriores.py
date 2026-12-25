"""Sim6 F2 item 4a: the small group chat (Viajes) gets «Ver anteriores»: older pages by id cursor, same endpoint and permissions as reading."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from ayudas import listo

SITE = Path(__file__).resolve().parent.parent / "site"
ROOT = SITE.parent


def _helpers() -> str:
    src = (SITE / "vista_viajes.js").read_text(encoding="utf-8")
    return src[src.index("const previosChico"):src.index("function sencilloChatChico")]


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def test_older_pages_merge_without_repeats_and_the_button_knows_when_there_is_more():
    js = f"""
const MAX_CHICO = 20;
{_helpers()}
const ultimos = Array.from({{ length: 20 }}, (_, i) => ({{ id: 100 + i }}));
const previos = {{ msgs: [{{ id: 98 }}, {{ id: 99 }}, {{ id: 100 }}], hay: null }};
console.log(JSON.stringify([
  chicoMensajes(ultimos, previos).map((m) => m.id).slice(0, 4), chicoMensajes(ultimos, undefined).length, chicoMensajes(ultimos, previos).length,
  chicoHayAnteriores(ultimos, undefined), chicoHayAnteriores(ultimos.slice(5), undefined),
  chicoHayAnteriores(ultimos, {{ msgs: [], hay: false }}), chicoHayAnteriores([], {{ msgs: [], hay: true }}),
  chicoUrlAnteriores(7, chicoMensajes(ultimos, previos)),
]));
"""
    r = json.loads(subprocess.run(["node"], input=js, capture_output=True, text=True, check=True).stdout)
    assert r == [[98, 99, 100, 101], 20, 22, True, False, False, True, "/api/grupos/7/chat?antes=98&previa=1"]


def test_the_small_chat_wires_the_button_and_texts_exist_in_both_languages():
    viajes = (SITE / "vista_viajes.js").read_text(encoding="utf-8")
    assert 'anteriores: T("sitio.chat.anteriores")' in viajes and "alAnteriores" in viajes and "chico.verTodos = true" in viajes
    for idioma in ("es", "en"):
        textos = yaml.safe_load((ROOT / "i18n" / f"{idioma}.yaml").read_text(encoding="utf-8"))
        assert textos["sitio.chat.anteriores"]


def test_the_endpoint_pages_by_id_for_members_only(web_ctx):
    from web.modelos import ChatMensaje, Grupo, MiembroGrupo
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        g = Grupo(nombre="Los Pech", creado_por=uid)
        db.add(g)
        db.flush()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid, rol="admin"))
        for n in range(60):
            db.add(ChatMensaje(grupo_id=g.id, autor_id=uid, texto=f"m{n}"))
        db.commit()
        gid = g.id
    ultimos = cl.get(f"/api/grupos/{gid}/chat").json()
    assert len(ultimos["mensajes"]) == 50 and ultimos["anteriores"] is True
    previas = cl.get(f"/api/grupos/{gid}/chat?antes={ultimos['mensajes'][0]['id']}&previa=1").json()
    assert [m["texto"] for m in previas["mensajes"]] == [f"m{n}" for n in range(10)] and previas["anteriores"] is False
    otra, otro = listo(web_ctx, "b@x.com")
    assert otro.get(f"/api/grupos/{gid}/chat?antes=999&previa=1").status_code == 404


def test_group_trip_card_says_the_share_is_of_this_route():
    """Sim6 F2 4c: «Tu parte» restarts with each route; the label says so (both languages, both keys)."""
    from dashboard import i18n
    es, en = i18n.cargar("es"), i18n.cargar("en")
    for clave in ("sitio.viaje.hoy_tu_parte", "sitio.viaje.hoy_tu_parte_tope"):
        assert es[clave].startswith("Tu parte en esta ruta: {km} {u}") and en[clave].startswith("Your share of this route: {km} {u}")
