import io
from datetime import datetime

from openpyxl import Workbook

from web import inbody_lectura as il


def _xlsx(filas):
    wb = Workbook()
    ws = wb.active
    for f in filas:
        ws.append(f)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def _pdf(lineas):
    def esc(s):
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    cont = "BT /F1 12 Tf 14 TL 50 750 Td " + " ".join(f"({esc(t)}) Tj T*" for t in lineas) + " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(cont)} >>\nstream\n{cont}\nendstream", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out = b"%PDF-1.4\n"
    pos = []
    for i, o in enumerate(objs, 1):
        pos.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    x = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for p in pos:
        out += f"{p:010d} 00000 n \n".encode()
    return out + f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF".encode()


def test_excel_ingles():
    d = _xlsx([["InBody Score", 78], ["Weight", 80.5], ["Skeletal Muscle Mass", 35.2], ["Percent Body Fat", 18.4],
               ["Body Fat Mass", 14.8], ["Visceral Fat Level", 6], ["Height", 178], ["BMI", 25.4],
               ["Date", datetime(2026, 11, 20, 8, 30)]])
    c = il.extraer_campos(il.leer_excel(d))
    assert c == {"puntuacion": 78, "peso_kg": 80.5, "mme_kg": 35.2, "pgc": 18.4, "masa_grasa_kg": 14.8,
                 "grasa_visceral": 6, "altura_cm": 178, "imc": 25.4, "fecha": "2026-11-20", "hora": "08:30"}


def test_excel_espanol_y_rango():
    d = _xlsx([["Peso", "81,2 kg"], ["Masa Muscular Esquelética", 36], ["Porcentaje de grasa corporal", 500],
               ["Estatura", 175], ["Fecha", "05/11/2026"]])
    c = il.extraer_campos(il.leer_excel(d))
    assert c["peso_kg"] == 81.2 and c["mme_kg"] == 36 and "pgc" not in c
    assert c["fecha"] == "2026-11-05"


def test_pdf_texto():
    d = _pdf(["Weight 79.0 kg", "Skeletal Muscle Mass 34.1 kg", "Percent Body Fat 20.5 %", "Visceral Fat Level 7"])
    assert il.detectar_tipo(d) == "pdf"
    c = il.extraer_campos(il.leer_pdf(d))
    assert c == {"peso_kg": 79.0, "mme_kg": 34.1, "pgc": 20.5, "grasa_visceral": 7}


def test_tipos_y_basura():
    assert il.detectar_tipo(_xlsx([[1]])) == "xlsx"
    assert il.detectar_tipo(b"\x89PNG\r\n\x1a\nxx") == "png"
    assert il.detectar_tipo(b"\xff\xd8\xffxx") == "jpeg"
    assert il.detectar_tipo(b"RIFF\0\0\0\0WEBPxx") == "webp"
    assert il.detectar_tipo(b"hola") is None
    assert il.detectar_tipo(b"PK\x03\x04nada") is None
    assert il.leer_excel(b"x") == [] and il.leer_pdf(b"x") == ""
    assert il.extraer_campos([]) == {}


def test_csv_de_inbody_con_fecha_compacta():
    from web import inbody_lectura as il
    csv = ("﻿Date,Measurement device.,Weight(kg),Skeletal Muscle Mass(kg),Body Fat Mass(kg),BMI(kg/m²),"
           "Percent Body Fat(%),InBody Score,Visceral Fat Area(cm²),Visceral Fat Level(Level)\n"
           "20261028161629,570,64.0,25.3,17.7,24.4,27.7,80,-,7\n").encode()
    assert il.detectar_tipo(csv) == "csv"
    c = il.extraer_csv(csv)
    assert c == {"peso_kg": 64.0, "mme_kg": 25.3, "masa_grasa_kg": 17.7, "imc": 24.4, "pgc": 27.7,
                 "puntuacion": 80, "grasa_visceral": 7, "fecha": "2026-10-28", "hora": "16:16"}
