"""Dates of InBody measurements: how text becomes `fecha`, and when two measurements are the same one stored twice.

InBody devices print the year first (yy.mm.dd or yyyy.mm.dd). A two-digit-year date is only read from a whole cell or a
labelled/timed token, never from a number inside free text (a normal range «18.5-24.9» is not a date). Dates before
2010 or in the future are never accepted."""
import re
from datetime import date, timedelta

_ANIO_PRIMERO = re.compile(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})")
_DIA_PRIMERO = re.compile(r"(\d{1,2})[-./](\d{1,2})[-./](\d{4})")
_HORA = r"\d{1,2}:\d{2}(?::\d{2})?"
_TRIPLE = r"(\d{2})([-./])(\d{1,2})\2(\d{2})"
_CELDA_DOS_DIGITOS = re.compile(rf"\s*{_TRIPLE}(?:[ T]+{_HORA})?\s*")
_TOKEN_DOS_DIGITOS = re.compile(rf"(?<![\d./:-]){_TRIPLE}(?![\d./-])")
_TOKEN_CON_HORA = re.compile(rf"(?<![\d./:-]){_TRIPLE}(?=\s+{_HORA})")
MARGEN_DIAS = 1   # a device or phone one time zone ahead of the server is not «the future»
PRIMERA_FECHA = date(2010, 1, 1)   # no InBody measurement is older than this


def es_futura(d: date, hoy: date | None = None) -> bool:
    return d > (hoy or date.today()) + timedelta(days=MARGEN_DIAS)


def iso_valida(texto, hoy: date | None = None) -> str | None:
    """`texto` (AAAA-MM-DD) normalizado, o None si no es una fecha real o es del futuro."""
    try:
        d = date.fromisoformat(str(texto).strip())
    except ValueError:
        return None
    return None if es_futura(d, hoy) else d.isoformat()


def fecha_dos_digitos(a: int, sep: str, b: int, c: int, hoy: date | None = None) -> str | None:
    """Reads the triple `a<sep>b<sep>c` (two-digit numbers) as a measurement date, or None.

    Year first is 20a-b-c, day first is 20c-b-a. Only readings that are real calendar dates between 2010-01-01 and
    tomorrow count. One valid reading: that one. None: no date. Both valid: a CONVENTION, not a certainty: with «.»
    year first (the InBody sheet prints yy.mm.dd), with «/» or «-» day first (the usual written form in exports)."""
    validas = {}
    for nombre, (anio, mes, dia) in (("anio", (a, b, c)), ("dia", (c, b, a))):
        try:
            d = date(2000 + anio, mes, dia)
        except ValueError:
            continue
        if PRIMERA_FECHA <= d and not es_futura(d, hoy):
            validas[nombre] = d
    if len(validas) == 2:
        return validas["anio" if sep == "." else "dia"].isoformat()
    return next(iter(validas.values())).isoformat() if validas else None


def _dos_digitos(m: re.Match, hoy) -> str | None:
    return fecha_dos_digitos(int(m[1]), m[2], int(m[3]), int(m[4]), hoy)


def fecha_en_texto(texto: str, hoy: date | None = None, etiquetada: bool = False) -> str | None:
    """The first date written in `texto`: yyyy.mm.dd or dd.mm.yyyy anywhere (they win), else a two-digit-year date.
    A two-digit-year date counts only when `texto` is entirely that date (optionally plus a time), when it is a
    standalone token followed by a time, or when `etiquetada` (the line is labelled «Fecha»/«Date»). None if there is
    none, it is not a real day, it is before 2010 or in the future."""
    for patron, orden in ((_ANIO_PRIMERO, (1, 2, 3)), (_DIA_PRIMERO, (3, 2, 1))):
        m = patron.search(texto)
        if not m:
            continue
        a, mes, dia = (int(m[i]) for i in orden)
        try:
            d = date(a, mes, dia)
        except ValueError:
            return None
        return None if d < PRIMERA_FECHA else iso_valida(d.isoformat(), hoy)
    m = _CELDA_DOS_DIGITOS.fullmatch(texto) or _TOKEN_CON_HORA.search(texto)
    if not m and etiquetada:
        m = _TOKEN_DOS_DIGITOS.search(texto)
    return _dos_digitos(m, hoy) if m else None


def es_fecha_cruzada(a: str, b: str) -> bool:
    """True when `a` and `b` (AAAA-MM-DD) are the same digits read yy.mm.dd vs dd.mm.yy: 2024-05-25 and 2025-05-24."""
    try:
        da, db = date.fromisoformat(a), date.fromisoformat(b)
    except (TypeError, ValueError):
        return False
    return (da != db and da.month == db.month and da.year // 100 == db.year // 100
            and da.year % 100 == db.day and da.day == db.year % 100)


def _numeros(med: dict) -> dict:
    return {k: v for k, v in med.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}


def mismos_valores(a: dict, b: dict) -> bool:
    """Same weight, body fat % and muscle mass (the required ones), and every other plain number both carry."""
    obligatorios = ("peso_kg", "pgc", "mme_kg")
    na, nb = _numeros(a), _numeros(b)
    if not all(k in na and k in nb and abs(na[k] - nb[k]) < 0.005 for k in obligatorios):
        return False
    return all(abs(na[k] - nb[k]) < 0.005 for k in na.keys() & nb.keys())


def es_gemela(a: dict, b: dict) -> bool:
    """The same measurement stored twice with day and year swapped: same values, dates are each other's yy/dd swap."""
    return es_fecha_cruzada(str(a.get("fecha")), str(b.get("fecha"))) and mismos_valores(a, b)
