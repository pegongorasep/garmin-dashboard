"""Lectura de la hoja de InBody (Excel o PDF con texto): lógica pura, sin rutas ni red.

`detectar_tipo` mira la firma de bytes; `leer_excel`/`leer_pdf` devuelven filas/texto; `extraer_campos` busca las
etiquetas de InBody (es/en) y devuelve solo valores dentro de los rangos de `ajustes_web.TODOS_CAMPOS`. Las tablas (CSV y Excel con
una fila de títulos) se leen completas con el catálogo de `dashboard/basculas/`: `mediciones_csv`/`mediciones_excel`; las
columnas que el catálogo no conoce salen aparte, solo por nombre (`desconocidos_csv`/`desconocidos_excel`).
"""
import io
import itertools
import re
import unicodedata
import zipfile
from datetime import date, datetime

from dashboard import basculas
from web import inbody_fecha
from web.ajustes_web import ENTEROS, TODOS_CAMPOS

# Etiqueta normalizada (sin acentos, minúsculas) -> clave. Las más largas se prueban primero.
ETIQUETAS = {
    "peso_kg": ["weight", "peso corporal", "peso"],
    "mme_kg": ["skeletal muscle mass", "masa muscular esqueletica", "smm"],
    "pgc": ["percent body fat", "porcentaje de grasa corporal", "porcentaje de grasa", "body fat percentage", "pgc", "pbf"],
    "masa_grasa_kg": ["body fat mass", "masa de grasa corporal", "masa grasa", "bfm"],
    "grasa_visceral": ["visceral fat level", "nivel de grasa visceral", "grasa visceral"],
    "puntuacion": ["inbody score", "puntuacion inbody", "puntuacion de inbody"],
    "imc": ["bmi", "imc", "indice de masa corporal", "body mass index"],
    "agua_l": ["total body water", "agua corporal total", "agua corporal"],
    "tmb_kcal": ["basal metabolic rate", "tasa metabolica basal", "bmr", "tmb"],
    "altura_cm": ["height", "estatura", "altura"],
}
_NUM = re.compile(r"-?\d+(?:[.,]\d+)?")
# columnas de las que sale la etiqueta de la báscula, en orden de preferencia
COLUMNAS_MODELO = ("model", "modelo", "inbody model", "device model", "equipment model", "measurement device", "equipment",
                   "equipo", "device", "dispositivo")
MAX_DESCONOCIDOS = 60


MAX_XLSX_INFLADO = 30 * 1024 * 1024   # bytes of a spreadsheet once unzipped
MAX_FILAS_HOJA = 5000                 # rows read from a spreadsheet
MAX_PAGINAS_PDF = 20


def detectar_tipo(datos: bytes) -> str | None:
    """'xlsx' | 'pdf' | 'png' | 'jpeg' | 'webp' por la firma de bytes; None si no es ninguno."""
    if datos[:5] == b"%PDF-":
        return "pdf"
    if datos[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if datos[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if datos[:4] == b"RIFF" and datos[8:12] == b"WEBP":
        return "webp"
    if datos[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(datos)) as z:
                if sum(member.file_size for member in z.infolist()) > MAX_XLSX_INFLADO:
                    return None   # a few KB that inflate to gigabytes: never handed to the reader
                if "xl/workbook.xml" in z.namelist():
                    return "xlsx"
        except zipfile.BadZipFile:
            return None
    try:
        cab = datos[:4000].decode("utf-8-sig").splitlines()[0]
    except (UnicodeDecodeError, IndexError):
        return None
    return "csv" if cab.count(",") >= 3 or cab.count(";") >= 3 else None


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9%.,:/ ]", " ", s)).strip()


def leer_excel(datos: bytes) -> list[list]:
    """Filas (listas de celdas no vacías) de todas las hojas. [] si no se puede leer."""
    try:
        from openpyxl import load_workbook
        libro = load_workbook(io.BytesIO(datos), read_only=True, data_only=True)
        filas = []
        for hoja in libro.worksheets:
            for fila in hoja.iter_rows(values_only=True):
                celdas = [c for c in fila if c is not None and str(c).strip() != ""]
                if celdas:
                    filas.append(celdas)
                if len(filas) >= MAX_FILAS_HOJA:
                    return filas
        return filas
    except Exception:
        return []


def leer_pdf(datos: bytes) -> str:
    """Texto de todas las páginas (vacío si no tiene texto o no se puede leer)."""
    try:
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(datos)).pages[:MAX_PAGINAS_PDF])
    except Exception:
        return ""


def _numero(s) -> float | None:
    if isinstance(s, (int, float)) and not isinstance(s, bool):
        return float(s)
    m = _NUM.search(str(s))
    return float(m.group().replace(",", ".")) if m else None


LB_A_KG = 0.45359237
IN_A_CM = 2.54
_FECHA_COMPACTA = re.compile(r"(\d{4})(\d{2})(\d{2})(?:(\d{2})(\d{2})\d{2})?")


def _etiquetas_catalogo() -> dict[str, str]:
    """{etiqueta normalizada, sin la unidad entre paréntesis: clave} de todas las etiquetas del catálogo (es y en)."""
    out: dict[str, str] = {}
    for clave, d in basculas.catalogo()["claves"].items():
        for idioma in ("en", "es"):
            for e in (d.get("etiquetas") or {}).get(idioma, []):
                out.setdefault(_norm(re.sub(r"\(.*?\)\s*$", "", e)), clave)
    return out


def _encabezado(c) -> tuple[str, str]:
    """(nombre normalizado, unidad normalizada) de un encabezado como `Weight(lb)`; sin unidad, ''."""
    t = str(c if c is not None else "").strip()
    m = re.fullmatch(r"(.*?)\s*\(([^()]*)\)\s*", t)
    nombre, unidad = (m[1], m[2]) if m else (t, "")
    return _norm(nombre).rstrip(". "), unidad.strip().lower()


def _valor_de_celda(c, unidad_celda: str, clave: str) -> float | int | None:
    """El número válido de una celda (`-` y vacío = sin dato), con lb -> kg e in -> cm según la unidad del encabezado."""
    if c is None or isinstance(c, bool):
        return None
    if isinstance(c, (int, float)):
        n = float(c)
    else:
        t = str(c).strip().replace(",", ".")
        if not re.fullmatch(r"-?\d+(?:\.\d+)?", t):
            return None
        n = float(t)
    d = basculas.catalogo()["claves"][clave]
    if unidad_celda == "lb" and d["unidad"] == "kg":
        n = round(n * LB_A_KG, 2)
    elif unidad_celda in ("in", "inch", "inches") and d["unidad"] == "cm":
        n = round(n * IN_A_CM, 1)
    lo, hi = d["rango"]
    if not lo <= n <= hi:
        return None
    return round(n) if d.get("entero") else n


def _fecha_de_celda(c) -> tuple[str | None, str | None]:
    if isinstance(c, datetime):
        return inbody_fecha.iso_valida(c.date().isoformat()), (f"{c.hour:02d}:{c.minute:02d}" if c.hour or c.minute else None)
    if isinstance(c, date):
        return inbody_fecha.iso_valida(c.isoformat()), None
    t = str(c if c is not None else "").strip()
    if t.endswith(".0"):
        t = t[:-2]   # Excel guarda AAAAMMDDhhmmss como número
    m = _FECHA_COMPACTA.fullmatch(t)
    if m:
        try:
            return inbody_fecha.iso_valida(date(int(m[1]), int(m[2]), int(m[3])).isoformat()), (f"{m[4]}:{m[5]}" if m[4] else None)
        except ValueError:
            return None, None
    return _fecha_hora([[t]]) if t else (None, None)


def _titulos(filas: list[list]) -> tuple[int, list, dict] | None:
    """(fila de títulos, [(nombre, unidad)], {columna: clave}) de una tabla de InBody (3 claves conocidas o más); None si no."""
    etq = _etiquetas_catalogo()
    for i, cab in enumerate(filas[:10]):
        cols = [_encabezado(c) for c in cab]
        mapa = {j: etq[n] for j, (n, _u) in enumerate(cols) if n in etq}
        if len(set(mapa.values())) >= 3:
            return i, cols, mapa
    return None


def desconocidos_de_tabla(filas: list[list]) -> list[str]:
    """Los nombres (normalizados, sin unidad) de las columnas con algún dato que el catálogo no conoce; nunca valores."""
    t = _titulos(filas)
    if t is None:
        return []
    i_cab, cols, mapa = t
    con_dato = {j for fila in filas[i_cab + 1:] for j, c in enumerate(fila) if str(c if c is not None else "").strip() not in ("", "-")}
    return basculas.nombres_desconocidos([n for j, (n, _u) in enumerate(cols) if j not in mapa and j in con_dato], MAX_DESCONOCIDOS)


def _filas_excel_tabla(datos: bytes) -> list[list]:
    """La primera hoja de un Excel con las celdas vacías en su lugar; [] si no se puede leer."""
    try:
        from openpyxl import load_workbook
        libro = load_workbook(io.BytesIO(datos), read_only=True, data_only=True)
        filas = next(iter(libro.worksheets)).iter_rows(values_only=True)
        return [list(f) for f in itertools.islice(filas, MAX_FILAS_HOJA)]
    except Exception:
        return []


def desconocidos_csv(datos: bytes) -> list[str]:
    return desconocidos_de_tabla(_filas_csv(datos))


def desconocidos_excel(datos: bytes) -> list[str]:
    return desconocidos_de_tabla(_filas_excel_tabla(datos))


def _modelo_de_fila(fila: list, columnas: list[int]) -> str | None:
    for j in columnas:
        t = str(fila[j]).strip() if j < len(fila) and fila[j] is not None else ""
        if t.endswith(".0"):
            t = t[:-2]
        if t and t != "-" and (e := basculas.modelo_a_etiqueta(t)):
            return e
    return None


def mediciones_de_tabla(filas: list[list]) -> list[dict]:
    """Todas las mediciones de una tabla de InBody (CSV o Excel: una fila de títulos y una medición por fila). Cada una trae
    las claves del catálogo con valor válido (todas las columnas con etiqueta; unidades del encabezado convertidas), `fecha`,
    `hora` y, si hay columna de equipo o modelo, `bascula` (etiqueta). [] si no parece una tabla de InBody."""
    t = _titulos(filas)
    if t is None:
        return []
    i_cab, cols, mapa = t
    nombres = [n for n, _u in cols]
    i_fecha = next((j for j, n in enumerate(nombres) if n in ("date", "fecha")), None)
    i_modelo = [nombres.index(n) for n in COLUMNAS_MODELO if n in nombres]
    out = []
    for fila in filas[i_cab + 1:]:
        if not any(str(c or "").strip() for c in fila):
            continue
        med: dict = {}
        for j, clave in mapa.items():
            if clave in med or j >= len(fila):
                continue
            n = _valor_de_celda(fila[j], cols[j][1], clave)
            if n is not None:
                med[clave] = n
        if i_fecha is not None and i_fecha < len(fila):
            fecha, hora = _fecha_de_celda(fila[i_fecha])
            if fecha:
                med["fecha"] = fecha
            if hora:
                med["hora"] = hora
        etiqueta = _modelo_de_fila(fila, i_modelo)
        if etiqueta:
            med["bascula"] = etiqueta
        out.append(med)
    return out


def _filas_csv(datos: bytes) -> list[list]:
    import csv
    try:
        texto = datos.decode("utf-8-sig")
        primera = texto.splitlines()[0]
        sep = ";" if primera.count(";") > primera.count(",") else ","
        return [f for f in csv.reader(io.StringIO(texto), delimiter=sep) if any(c.strip() for c in f)]
    except (UnicodeDecodeError, IndexError, csv.Error):
        return []


def mediciones_csv(datos: bytes) -> list[dict]:
    """Todas las mediciones de un CSV de InBody (ver `mediciones_de_tabla`)."""
    return mediciones_de_tabla(_filas_csv(datos))


def la_mas_nueva(meds: list[dict]) -> dict:
    """La medición de fecha y hora más recientes (sin fecha, la última de la lista); {} si no hay."""
    return max(enumerate(meds), key=lambda p: (p[1].get("fecha", ""), p[1].get("hora", ""), p[0]))[1] if meds else {}


def extraer_csv(datos: bytes) -> dict:
    """La medición más nueva del CSV (G4 usa `mediciones_csv` para todas). {} si no se reconoce."""
    return la_mas_nueva(mediciones_csv(datos))


def mediciones_excel(datos: bytes) -> list[dict]:
    """Todas las mediciones de un Excel en forma de tabla (como el CSV); [] si es una hoja de etiqueta y valor."""
    return mediciones_de_tabla(_filas_excel_tabla(datos))


def extraer_excel(datos: bytes) -> dict:
    """Excel: la medición más nueva de la tabla; si no es tabla, etiqueta y valor por fila (`extraer_campos`)."""
    return la_mas_nueva(mediciones_excel(datos)) or extraer_campos(leer_excel(datos))


def _lineas(fuente) -> list[list]:
    """Cada línea como lista de celdas: filas de Excel tal cual; texto de PDF por renglón."""
    if isinstance(fuente, str):
        return [[r] for r in fuente.splitlines() if r.strip()]
    return [list(f) for f in fuente]


def _clave_de(texto: str) -> tuple[str, int] | None:
    """Clave cuya etiqueta aparece al inicio de `texto` (la más larga gana); devuelve (clave, largo)."""
    mejor = None
    for clave, etqs in ETIQUETAS.items():
        for e in etqs:
            if re.match(rf"{re.escape(e)}(?![a-z])", texto) and (mejor is None or len(e) > mejor[1]):
                mejor = (clave, len(e))
    return mejor


_ETIQUETA_FECHA = re.compile(r"\b(fecha|date)\b", re.I)   # «Fecha», «Date», «Test Date», «Fecha de la prueba»


def _fecha_hora(lineas):
    fecha = hora = None
    for celdas in lineas:
        etiquetada = any(_ETIQUETA_FECHA.search(str(c)) for c in celdas if not isinstance(c, date))
        for c in celdas:
            if isinstance(c, date) and not isinstance(c, str):
                fecha = fecha or inbody_fecha.iso_valida((c.date() if hasattr(c, "date") else c).isoformat())
                if hasattr(c, "hour") and (c.hour or c.minute):
                    hora = hora or f"{c.hour:02d}:{c.minute:02d}"
                continue
            t = str(c)
            fecha = fecha or inbody_fecha.fecha_en_texto(t, etiquetada=etiquetada)
            h = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", t)
            if h and fecha:
                hora = hora or f"{int(h[1]):02d}:{h[2]}"
    return fecha, hora


def extraer_campos(fuente) -> dict:
    """`fuente` = filas de `leer_excel` o texto de `leer_pdf`. Devuelve claves de TODOS_CAMPOS válidas (+ fecha, hora)."""
    lineas = _lineas(fuente)
    rangos = {c[0]: (c[3], c[4]) for c in TODOS_CAMPOS}
    out: dict = {}
    for celdas in lineas:
        for i, c in enumerate(celdas):
            if isinstance(c, (int, float)):
                continue
            hallado = _clave_de(_norm(c))
            if not hallado:
                continue
            clave, largo = hallado
            if clave in out:
                continue
            resto = _norm(c)[largo:]
            # el valor va en la misma celda tras la etiqueta, o en las siguientes celdas de la fila
            candidatos = ([resto] if _NUM.search(resto) else []) + celdas[i + 1:]
            for cand in candidatos:
                n = _numero(cand)
                if n is None:
                    continue
                lo, hi = rangos[clave]
                if lo <= n <= hi:
                    out[clave] = int(n) if clave in ENTEROS and n == int(n) else n
                break
    fecha, hora = _fecha_hora(lineas)
    if fecha:
        out["fecha"] = fecha
    if hora:
        out["hora"] = hora
    return out
