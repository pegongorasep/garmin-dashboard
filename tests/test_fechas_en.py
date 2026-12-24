"""English pages never show a date as 2027-01-03 or a time zone as America/Merida (persona reports: mixed date formats)."""
import re
from datetime import date

from ayudas import csrf_de, nueva, preguntas, respuestas
from web import deps

ISO = re.compile(r"(?<![\w-])\d{4}-\d{2}-\d{2}(?![\w-])")


def _visible(html: str) -> str:
    sin = re.sub(r"<script.*?</script>|<style.*?</style>|<head>.*?</head>", "", html, flags=re.S)
    sin = re.sub(r"<input[^>]*>", "", sin)   # date inputs carry the ISO value; the browser shows them in its own format
    return re.sub(r"\s(value|data-[\w-]+|href|action)=\"[^\"]*\"", "", sin)


def test_fecha_texto_follows_the_language():
    class R:
        class state:
            idioma = "en"
            t = staticmethod(lambda k, **kw: f"{kw['m']} {kw['d']}, {kw['a']}")
    assert deps.fecha_texto(R, "2027-01-03") == "Jan 3, 2027" and deps.fecha_texto(R, "no es fecha") == "no es fecha"


def test_plan_preview_in_english_has_a_readable_start_date(web_ctx):
    uid, cl = nueva(web_ctx)
    cl.headers["Accept-Language"] = "en"
    r = preguntas(cl, "empezando")
    inicio = date.fromisoformat(re.search(r'name="inicio"[^>]*value="(\d{4}-\d{2}-\d{2})"', r.text).group(1))
    p = cl.post("/plan/nuevo/vista", data={"csrf": csrf_de(r.text), "nivel": "empezando", "inicio": inicio.isoformat(), **respuestas(dias="3")})
    texto = _visible(p.text)
    assert "weeks, starting" in texto and not ISO.search(texto), ISO.findall(texto)


def test_plan_wizard_time_zone_shows_the_city_not_the_raw_name(web_ctx):
    uid, cl = nueva(web_ctx)
    html = preguntas(cl, "empezando").text
    assert 'value="America/Merida"' in html and ">Merida<" in html and ">America/Merida<" not in html
