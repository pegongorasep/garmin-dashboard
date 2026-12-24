"""Dates of InBody measurements: how text becomes `fecha`, and when two measurements are the same one stored twice.

InBody devices print the year first (yy.mm.dd or yyyy.mm.dd). A two-digit-year date is therefore read year first, never
as dd.mm.yy (that turned 24.05.25 = 2024-05-25 into 2025-05-24). Dates in the future are never accepted."""
import re
from datetime import date, timedelta

_ANIO_PRIMERO = re.compile(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})")
_DIA_PRIMERO = re.compile(r"(\d{1,2})[-./](\d{1,2})[-./](\d{4})")
_DOS_DIGITOS = re.compile(r"(?<!\d)(\d{2})[-./](\d{1,2})[-./](\d{2})(?!\d)")
MARGEN_DIAS = 1   # a device or phone one time zone ahead of the server is not «the future»


def es_futura(d: date, hoy: date | None = None) -> bool:
    return d > (hoy or date.today()) + timedelta(days=MARGEN_DIAS)


def iso_valida(texto, hoy: date | None = None) -> str | None:
    """`texto` (AAAA-MM-DD) normalizado, o None si no es una fecha real o es del futuro."""
    try:
        d = date.fromisoformat(str(texto).strip())
    except ValueError:
        return None
    return None if es_futura(d, hoy) else d.isoformat()


def fecha_en_texto(texto: str, hoy: date | None = None) -> str | None:
    """The first date written in `texto`: yyyy.mm.dd, dd.mm.yyyy or yy.mm.dd (year first, 20yy). None if there is none,
    it is not a real day or it is in the future; a two-digit year is never read day first."""
    for patron, orden in ((_ANIO_PRIMERO, (1, 2, 3)), (_DIA_PRIMERO, (3, 2, 1)), (_DOS_DIGITOS, (1, 2, 3))):
        m = patron.search(texto)
        if not m:
            continue
        a, mes, dia = (int(m[i]) for i in orden)
        try:
            return iso_valida(date(a + 2000 if patron is _DOS_DIGITOS else a, mes, dia).isoformat(), hoy)
        except ValueError:
            return None
    return None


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
