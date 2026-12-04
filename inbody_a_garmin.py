#!/usr/bin/env python3
"""Pasa mediciones de InBody a un .fit de báscula para subirlo a mano a Garmin Connect.

Solo Pedro (Mac). Fuente: el ZIP de «Descargar mis datos» de la web (--zip; sin él, el
mis-datos-ahi-la-llevas*.zip más nuevo de ~/Downloads); o un CSV con --csv.
Subir: https://connect.garmin.com/modern/import-data

Uso:
  .venv/bin/python inbody_a_garmin.py                      # todas las mediciones del ZIP más nuevo
  .venv/bin/python inbody_a_garmin.py --zip ruta.zip       # un ZIP en particular
  .venv/bin/python inbody_a_garmin.py --desde 2026-11-01   # solo desde esa fecha
  .venv/bin/python inbody_a_garmin.py --separar            # un .fit por medición
  .venv/bin/python inbody_a_garmin.py --csv mediciones_ejemplo.csv
"""
import argparse
import csv
import json
import re
import sys
import zipfile
from datetime import date, datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ZONA = ZoneInfo("America/Mexico_City")
HORA_DEFECTO = time(7, 0)
RAIZ = Path(__file__).resolve().parent
DESCARGAS = Path.home() / "Downloads"
PATRON_ZIP = "mis-datos-ahi-la-llevas*.zip"

# clave: (mínimo, máximo, texto)
RANGOS = {
    "peso_kg": (30, 250, "peso"), "grasa_pct": (3, 60, "grasa"), "musculo_kg": (10, 120, "músculo"),
    "agua_l": (10, 120, "agua"), "hueso_kg": (0.5, 10, "hueso"), "tmb_kcal": (800, 4000, "TMB"),
    "visceral_nivel": (1, 59, "grasa visceral"), "estatura_cm": (120, 230, "estatura"), "imc": (10, 70, "IMC"),
}


class ErrorMedicion(ValueError):
    pass


def parsear_fecha(texto: str, hora_defecto: time = HORA_DEFECTO) -> datetime:
    """'AAAA-MM-DD', 'AAAA-MM-DD HH:MM' o 'DD/MM/AAAA [HH:MM]' (hora de México) -> datetime con zona."""
    t = str(texto).strip()
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2}))?", t)
    if m:
        a, mes, d, hh, mm = m.groups()
    else:
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2}))?", t)
        if not m:
            raise ErrorMedicion(f"fecha «{t}» no válida (usa AAAA-MM-DD [HH:MM] o DD/MM/AAAA [HH:MM])")
        d, mes, a, hh, mm = m.groups()
    try:
        dia = date(int(a), int(mes), int(d))
        hora = time(int(hh), int(mm)) if hh is not None else hora_defecto
    except ValueError:
        raise ErrorMedicion(f"fecha «{t}» no existe") from None
    return datetime.combine(dia, hora, tzinfo=ZONA)


def numero(v, clave: str):
    if v is None or str(v).strip() == "":
        return None
    try:
        return float(str(v).strip().replace(",", "."))
    except ValueError:
        raise ErrorMedicion(f"{clave}: «{v}» no es un número") from None


def calcular_imc(peso_kg: float, estatura_cm: float) -> float:
    return round(peso_kg / (estatura_cm / 100) ** 2, 1)


def agua_a_pct(agua_l: float, peso_kg: float) -> float:
    """1 L ≈ 1 kg -> % del peso."""
    return round(agua_l / peso_kg * 100, 1)


def normalizar(crudo: dict) -> dict:
    """Valida rangos y deja la medición con claves del CSV (floats), `cuando` (datetime) y `imc` calculado."""
    if not str(crudo.get("fecha", "")).strip():
        raise ErrorMedicion("falta la fecha")
    med = {"cuando": parsear_fecha(crudo["fecha"])}
    if numero(crudo.get("peso_kg"), "peso_kg") is None:
        raise ErrorMedicion("falta peso_kg")
    for clave, (lo, hi, nombre) in RANGOS.items():
        v = numero(crudo.get(clave), clave)
        if v is None:
            continue
        if not lo <= v <= hi:
            raise ErrorMedicion(f"{nombre} ({clave}) = {v:g} fuera de rango ({lo:g}–{hi:g})")
        med[clave] = v
    if "imc" not in med and "estatura_cm" in med:
        med["imc"] = calcular_imc(med["peso_kg"], med["estatura_cm"])
    return med


def filas_csv(ruta: Path) -> list[dict]:
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def filas_zip(ruta: Path) -> list[dict]:
    """El `inbody.json` del ZIP de la web (lista plana con las claves del catálogo); lo que falte se omite."""
    try:
        with zipfile.ZipFile(ruta) as z:
            meds = json.loads(z.read("inbody.json").decode("utf-8"))
    except zipfile.BadZipFile:
        raise ErrorMedicion(f"{ruta.name}: no es un ZIP válido") from None
    except KeyError:
        raise ErrorMedicion(f"{ruta.name}: el ZIP no trae inbody.json") from None
    return [{
        "fecha": f"{m['fecha']} {m['hora']}" if m.get("hora") else m["fecha"],
        "peso_kg": m.get("peso_kg"), "grasa_pct": m.get("pgc"), "musculo_kg": m.get("mme_kg"),
        "agua_l": m.get("agua_l"), "tmb_kcal": m.get("tmb_kcal"), "visceral_nivel": m.get("grasa_visceral"),
        "estatura_cm": m.get("altura_cm"), "imc": m.get("imc"),
    } for m in meds]


def zip_mas_nuevo(carpeta: Path | None = None) -> Path:
    carpeta = carpeta or DESCARGAS
    zips = list(carpeta.glob(PATRON_ZIP))
    if not zips:
        raise ErrorMedicion(f"no hay ningún {PATRON_ZIP} en {carpeta}: bájalo en la web con «Descargar mis datos» "
                            "o usa --zip ruta o --csv archivo")
    return max(zips, key=lambda p: p.stat().st_mtime)


def leer(ruta: Path) -> list[dict]:
    """Mediciones de un ZIP de la web (.zip) o de un CSV, validadas y ordenadas."""
    filas = filas_zip(ruta) if ruta.suffix.lower() == ".zip" else filas_csv(ruta)
    meds = []
    for i, fila in enumerate(filas, start=1):
        try:
            meds.append(normalizar(fila))
        except ErrorMedicion as e:
            raise ErrorMedicion(f"fila {i}: {e}") from None
    return sorted(meds, key=lambda m: m["cuando"])


def escribir_fit(meds: list[dict], salida: Path) -> None:
    from fit_tool.fit_file_builder import FitFileBuilder
    from fit_tool.profile.messages.file_id_message import FileIdMessage
    from fit_tool.profile.messages.weight_scale_message import WeightScaleMessage
    from fit_tool.profile.profile_type import FileType, Manufacturer

    ms = lambda m: int(m["cuando"].astimezone(timezone.utc).timestamp() * 1000)  # noqa: E731
    b = FitFileBuilder(auto_define=True, min_string_size=50)
    fid = FileIdMessage()
    fid.type = FileType.WEIGHT
    fid.manufacturer = Manufacturer.DEVELOPMENT.value
    fid.product = 0
    fid.serial_number = 1
    fid.time_created = ms(meds[0])
    b.add(fid)
    for m in meds:
        w = WeightScaleMessage()
        w.timestamp = ms(m)
        w.weight = m["peso_kg"]
        if "grasa_pct" in m:
            w.percent_fat = m["grasa_pct"]
        if "musculo_kg" in m:
            w.muscle_mass = m["musculo_kg"]
        if "agua_l" in m:
            w.percent_hydration = agua_a_pct(m["agua_l"], m["peso_kg"])
        if "hueso_kg" in m:
            w.bone_mass = m["hueso_kg"]
        if "tmb_kcal" in m:
            w.basal_met = m["tmb_kcal"]
        if "visceral_nivel" in m:
            w.visceral_fat_rating = int(round(m["visceral_nivel"]))
        if "imc" in m:
            w.bmi = m["imc"]
        b.add(w)
    b.build().to_file(str(salida))


def validar_fit(ruta: Path) -> list[dict]:
    """check_integrity y decodifica de vuelta con el SDK oficial; devuelve los weight_scale."""
    from garmin_fit_sdk import Decoder, Stream

    dec = Decoder(Stream.from_file(str(ruta)))
    if not dec.is_fit() or not dec.check_integrity():
        raise ErrorMedicion(f"{ruta.name}: el SDK de Garmin dice que el archivo no es válido")
    mensajes, errores = Decoder(Stream.from_file(str(ruta))).read(convert_datetimes_to_dates=False)
    if errores:
        raise ErrorMedicion(f"{ruta.name}: errores al decodificar: {errores}")
    return mensajes.get("weight_scale_mesgs", [])


FIT_EPOCA = 631065600  # segundos entre 1970-01-01 y 1989-12-31 (cero del formato FIT)


def fit_a_utc(seg: int) -> datetime:
    return datetime.fromtimestamp(seg + FIT_EPOCA, timezone.utc)


def tabla(mensajes: list[dict]) -> str:
    cols = [("timestamp", "fecha MX"), ("weight", "peso"), ("percent_fat", "grasa%"), ("percent_hydration", "agua%"),
            ("muscle_mass", "músc"), ("bone_mass", "hueso"), ("basal_met", "TMB"), ("visceral_fat_rating", "visc"), ("bmi", "IMC")]

    def celda(k, v):
        if v is None:
            return "-"
        if k == "timestamp":
            return fit_a_utc(v).astimezone(ZONA).strftime("%Y-%m-%d %H:%M")
        return f"{v:.0f}" if k in ("basal_met", "visceral_fat_rating") else f"{v:.1f}"

    filas = [[n for _, n in cols]] + [[celda(k, m.get(k)) for k, _ in cols] for m in mensajes]
    anchos = [max(len(f[i]) for f in filas) for i in range(len(cols))]
    return "\n".join("  ".join(c.rjust(anchos[i]) for i, c in enumerate(f)) for f in filas)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    fuente = p.add_mutually_exclusive_group()
    fuente.add_argument("--zip", type=Path, help="ZIP de «Descargar mis datos»; por defecto el más nuevo de ~/Downloads")
    fuente.add_argument("--csv", type=Path, help="fuente CSV")
    p.add_argument("--salida", type=Path, default=RAIZ / "inbody_garmin.fit", help="archivo .fit (con --separar, prefijo)")
    p.add_argument("--desde", help="solo mediciones desde esta fecha (AAAA-MM-DD)")
    p.add_argument("--separar", action="store_true", help="un .fit por medición")
    a = p.parse_args(argv)
    try:
        ruta_fuente = a.csv or a.zip or zip_mas_nuevo()
        print(f"Fuente: {ruta_fuente}")
        meds = leer(ruta_fuente)
        if a.desde:
            corte = parsear_fecha(a.desde, time(0, 0))
            meds = [m for m in meds if m["cuando"] >= corte]
        if not meds:
            print("No hay mediciones que subir.")
            return 0
        lotes = [(a.salida.with_name(f"{a.salida.stem}_{m['cuando']:%Y-%m-%d_%H%M}.fit"), [m]) for m in meds] \
            if a.separar else [(a.salida, meds)]
        for ruta, lote in lotes:
            escribir_fit(lote, ruta)
            print(f"\n{ruta}  ({ruta.stat().st_size} bytes, {len(lote)} medición/es)")
            print(tabla(validar_fit(ruta)))
    except (ErrorMedicion, OSError, KeyError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    print("\nSúbelo en https://connect.garmin.com/modern/import-data")
    return 0


if __name__ == "__main__":
    sys.exit(main())
