"""Lectura de la hoja de InBody (Excel o PDF con texto): lógica pura, sin rutas ni red.

`detectar_tipo` mira la firma de bytes; `leer_excel`/`leer_pdf` devuelven filas/texto; `extraer_campos` busca las
etiquetas de InBody (es/en) y devuelve solo valores dentro de los rangos de `ajustes_web.TODOS_CAMPOS`.
"""
import io
import re
import unicodedata
import zipfile
from datetime import date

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
        return filas
    except Exception:
        return []


def leer_pdf(datos: bytes) -> str:
    """Texto de todas las páginas (vacío si no tiene texto o no se puede leer)."""
    try:
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(datos)).pages)
    except Exception:
        return ""


def _numero(s) -> float | None:
    if isinstance(s, (int, float)) and not isinstance(s, bool):
        return float(s)
    m = _NUM.search(str(s))
    return float(m.group().replace(",", ".")) if m else None


def extraer_csv(datos: bytes) -> dict:
    """CSV de InBody (una fila de títulos y una o más mediciones; Date = AAAAMMDDhhmmss): la medición más nueva."""
    import csv
    try:
        texto = datos.decode("utf-8-sig")
        sep = ";" if texto.splitlines()[0].count(";") > texto.splitlines()[0].count(",") else ","
        filas = [f for f in csv.reader(io.StringIO(texto), delimiter=sep) if any(c.strip() for c in f)]
    except (UnicodeDecodeError, IndexError, csv.Error):
        return {}
    if len(filas) < 2:
        return {}
    cab, cuerpo = filas[0], filas[1:]
    i_fecha = next((i for i, c in enumerate(cab) if _norm(c) in ("date", "fecha")), None)
    fila = max(cuerpo, key=lambda f: f[i_fecha].strip() if i_fecha is not None and i_fecha < len(f) else "")
    rangos = {c[0]: (c[3], c[4]) for c in TODOS_CAMPOS}
    out: dict = {}
    for i, titulo in enumerate(cab):
        hallado = _clave_de(_norm(titulo))
        if not hallado or hallado[0] in out or i >= len(fila):
            continue
        n = _numero(fila[i]) if _NUM.fullmatch(fila[i].strip().replace(",", ".")) else None
        if n is not None and rangos[hallado[0]][0] <= n <= rangos[hallado[0]][1]:
            out[hallado[0]] = int(n) if hallado[0] in ENTEROS and n == int(n) else n
    if i_fecha is not None and i_fecha < len(fila):
        m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})(?:(\d{2})(\d{2})\d{2})?", fila[i_fecha].strip())
        if m:
            try:
                out["fecha"] = date(int(m[1]), int(m[2]), int(m[3])).isoformat()
                if m[4]:
                    out["hora"] = f"{m[4]}:{m[5]}"
            except ValueError:
                pass
        else:
            fecha, hora = _fecha_hora([[fila[i_fecha]]])
            if fecha:
                out["fecha"] = fecha
            if hora:
                out["hora"] = hora
    return out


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


def _fecha_hora(lineas):
    fecha = hora = None
    for celdas in lineas:
        for c in celdas:
            if isinstance(c, date) and not isinstance(c, str):
                fecha = fecha or (c.date() if hasattr(c, "date") else c).isoformat()
                if hasattr(c, "hour") and (c.hour or c.minute):
                    hora = hora or f"{c.hour:02d}:{c.minute:02d}"
                continue
            t = str(c)
            m = re.search(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})", t)
            if m:
                try:
                    fecha = fecha or date(int(m[1]), int(m[2]), int(m[3])).isoformat()
                except ValueError:
                    pass
            else:
                m = re.search(r"(\d{1,2})[-./](\d{1,2})[-./](\d{4})", t)
                if m:
                    try:  # día/mes/año (InBody en español)
                        fecha = fecha or date(int(m[3]), int(m[2]), int(m[1])).isoformat()
                    except ValueError:
                        pass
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
