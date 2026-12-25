"""B4: the nine arrival scenes of Baja California (site/escenas_baja_california.js): they draw, move, stop at the end, use only colours that exist,
and the four goals carry the special touch (pennants and fireworks)."""
import re

from test_sitio_viaje import SITE, _reproductor, con_node

LLEGADAS = ["llegada-ensenada", "llegada-san_quintin", "llegada-catavina", "llegada-guerrero_negro", "llegada-santa_rosalia", "llegada-loreto",
            "llegada-ciudad_constitucion", "llegada-la_paz", "llegada-los_cabos"]
METAS = ["llegada-catavina", "llegada-santa_rosalia", "llegada-ciudad_constitucion", "llegada-los_cabos"]


def correr(js):
    fondos = (SITE / "escenas_baja_california.js").read_text(encoding="utf-8")
    return _reproductor(fondos + """
const mira = (id) => { const e = ESCENAS.armar(o({ id, tipo: "llegada" })); [0, 700, 2500, 3950, 4600, 5300, 6100, e.dura].forEach((ms) => e.pinta(ms)); return e; };
const atributos = (e) => JSON.stringify(todos(e.svg).map((x) => x.attrs));
""" + js)


@con_node
def test_nine_scenes_draw_move_and_stop():
    r = correr("""
const sale = ESCENAS.propias().filter((id) => id.endsWith("-" + id.split("-").slice(1).join("-")) && ESCENAS.propias().includes(id)).map((id) => {
  const e = ESCENAS.armar(o({ id, tipo: "llegada" }));
  e.pinta(900); const a = atributos(e); e.pinta(4800); const b = atributos(e); e.pinta(e.dura); const fin = atributos(e); e.pinta(e.dura);
  const malos = todos(e.svg).flatMap((x) => Object.values(x.attrs || {})).map(String).filter((v) => /NaN|undefined|Infinity/.test(v));
  const colores = todos(e.svg).flatMap((x) => (x.attrs ? [x.attrs.fill, x.attrs.stroke, x.attrs["stop-color"]] : [])).filter(Boolean);
  const gradientes = todos(e.svg).filter((x) => x.attrs && x.attrs.id && String(x.attrs.id).startsWith("v-esc-bc-")).map((x) => x.attrs.id);
  const banderines = todos(e.svg).filter((x) => x.attrs && x.attrs.d === "M-9 0H9V16L0 11L-9 16Z").length;
  return { id, mueve: a !== b, quieta: fin === atributos(e), malos, colores, gradientes, banderines };
});
console.log(JSON.stringify({ propias: ESCENAS.propias().filter((id) => id.includes("-")), sale }));
""")
    baja = [x for x in r["sale"] if x["id"] in LLEGADAS]
    assert [x["id"] for x in baja] == LLEGADAS
    definidas = set(re.findall(r"--([\w-]+):", (SITE / "tokens.css").read_text(encoding="utf-8")))
    for x in baja:
        assert x["mueve"] and x["quieta"] and not x["malos"], x
        assert len(x["gradientes"]) == 1, x
        for c in x["colores"]:
            m = re.fullmatch(r"var\(--([\w-]+)\)|none|url\(#v-esc-bc-[\w-]+\)", c)
            assert m and (not m.group(1) or m.group(1) in definidas), (x["id"], c)
        assert (x["banderines"] == 11) == (x["id"] in METAS), x["id"]
    assert len({x["gradientes"][0] for x in baja}) == 9   # no gradient repeats its id
