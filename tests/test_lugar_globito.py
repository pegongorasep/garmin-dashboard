"""El globito de cada ciudad (dato y nota al tocarla): lo que arma Python (idioma, ida y regreso, sin consultas) y que el sitio no lo esconde solo."""
import re
from pathlib import Path

from dashboard import vestuario
from test_web_viaje import corrida, elegir
from ayudas import listo

SITE = Path(__file__).resolve().parent.parent / "site"


def test_lugar_info_ida_gano_y_falta_en_cada_idioma():
    ya = vestuario.lugar_info("yucatan", "dzibilchaltun", 17, 20)
    assert ya["nota"] == "Aquí ganaste: Collar de jade" and "Dzibilchaltún" in ya["dato"]
    falta = vestuario.lugar_info("yucatan", "progreso", 35, 20.04, "en")
    assert falta["nota"] == "You get there in 15 km" and falta["dato"].startswith("Progreso's pier")
    assert vestuario.lugar_info("yucatan", "dzibilchaltun", 17, 20, "en")["nota"] == "You earned here: Jade necklace"


def test_la_salida_no_lleva_nota_y_el_regreso_no_da_cosa():
    assert "nota" not in vestuario.lugar_info("yucatan", "merida", 0, 5)
    assert "nota" not in vestuario.lugar_info("yucatan", "dzibilchaltun", 10, 20, "es", "regreso")
    assert vestuario.lugar_info("yucatan", "progreso", 30, 20, "es", "regreso")["nota"] == "Llegas en 10 km"


def test_el_mapa_trae_datos_por_lugar_sin_ids(web_ctx):
    uid, cl = listo(web_ctx)
    corrida(web_ctx, uid, "a", "2026-11-25", 20)
    elegir(cl, "progreso")
    d = cl.get("/api/viaje").json()
    x = next(r for r in d["rutas"] if r["id"] == "progreso")
    datos = x["vista"]["datos"]
    assert len(datos) == len(x["paradas"]) + 1
    assert "nota" not in datos[0] and datos[1]["nota"].startswith("Aquí ganaste: ")
    assert datos[2]["nota"] == "Llegas en 10 km"
    assert "dzibilchaltun" not in str(datos)


def test_el_sitio_no_esconde_el_globito_solo():
    hoy = (SITE / "viaje_hoy.js").read_text(encoding="utf-8")
    assert "setTimeout(quita, 7000)" not in hoy and "7000" not in hoy
    assert "DS.globoLugar(caja, p, s)" in hoy and "DS.globoUno(g, alCerrar)" in hoy
    comp = "".join((SITE / f"componentes{part}.js").read_text(encoding="utf-8") for part in ("", "_nav", "_datos", "_grupo", "_chat"))
    cuerpo = comp[comp.index("const globoUno"):comp.index("const globoLugar")]
    assert "setTimeout(cierra" not in cuerpo and not re.search(r"setTimeout\([^)]*\d{4}", cuerpo) and '"Escape"' in cuerpo
    mapa = "".join((SITE / n).read_text(encoding="utf-8") for n in ("viaje_mapa.js", "viaje_pasaporte.js", "viaje.js"))
    assert "DS.globoLugar(host" in mapa and "> 6) return" in mapa and 'data-i="${idx}"' in mapa
