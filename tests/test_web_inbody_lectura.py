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
                 "puntuacion": 80, "grasa_visceral": 7, "fecha": "2026-10-28", "hora": "16:16", "bascula": "570"}


ENC_570 = ("Date,Measurement device.,Weight(kg),Skeletal Muscle Mass(kg),Soft Lean Mass(kg),Body Fat Mass(kg),BMI(kg/m²),Percent Body Fat(%),"
           "Basal Metabolic Rate(kcal),InBody Score,Right Arm Lean Mass(kg),Left Arm Lean Mass(kg),Trunk Lean Mass(kg),Right Leg Lean Mass(kg),"
           "Left leg Lean Mass(kg),Right Arm Fat Mass(kg),Left Arm Fat Mass(kg),Trunk Fat Mass(kg),Right Leg Fat Mass(kg),Left Leg Fat Mass(kg),"
           "Right Arm ECW Ratio,Left Arm ECW Ratio,Trunk ECW Ratio,Right Leg ECW Ratio,Left Leg ECW Ratio,Waist Hip Ratio,Waist Circumference(cm),"
           "Visceral Fat Area(cm²),Visceral Fat Level(Level),Total Body Water(L),Intracellular Water(L),Extracellular Water(L),ECW Ratio,"
           "Upper-Lower,Upper,Lower,Leg Muscle Level(Level),Leg Lean Mass(kg),Protein(kg),Mineral(kg),Bone Mineral Content(kg),"
           "Body Cell Mass(kg),SMI(kg/m²),Whole Body Phase Angle(°)")
FILA_570 = ("20261028161629,570,70.5,30.1,60.2,15.3,23.4,21.7,1650,78,3.1,3.0,24.5,9.2,9.1,0.9,0.8,7.1,2.3,2.2,0.380,0.381,0.382,0.383,0.384,"
            "0.85,80.5,-,7,41.2,25.6,15.6,0.379,-,-,-,8,18.3,11.2,3.4,2.9,34.1,8.4,6.1")


def test_csv_570_completo_varias_filas():
    csv = (ENC_570 + "\n" + FILA_570 + "\n" + FILA_570.replace("20261028161629", "20261105073000").replace("70.5", "69.9") + "\n").encode()
    todas = il.mediciones_csv(csv)
    assert [m["fecha"] for m in todas] == ["2026-10-28", "2026-11-05"] and todas[1]["hora"] == "07:30" and todas[1]["peso_kg"] == 69.9
    m = todas[0]
    assert il.extraer_csv(csv) == todas[1]   # varias filas: la más nueva por fecha y hora, no la primera
    assert il.extraer_csv(ENC_570.encode() + b"\n" + FILA_570.encode() + b"\n") == m
    assert m["bascula"] == "570" and m["hora"] == "16:16"
    esperadas = {"peso_kg": 70.5, "mme_kg": 30.1, "masa_magra_blanda_kg": 60.2, "masa_grasa_kg": 15.3, "imc": 23.4, "pgc": 21.7,
                 "tmb_kcal": 1650, "puntuacion": 78, "magra_brazo_der_kg": 3.1, "magra_brazo_izq_kg": 3.0, "magra_tronco_kg": 24.5,
                 "magra_pierna_der_kg": 9.2, "magra_pierna_izq_kg": 9.1, "grasa_brazo_der_kg": 0.9, "grasa_brazo_izq_kg": 0.8,
                 "grasa_tronco_kg": 7.1, "grasa_pierna_der_kg": 2.3, "grasa_pierna_izq_kg": 2.2, "ecw_brazo_der": 0.38,
                 "ecw_brazo_izq": 0.381, "ecw_tronco": 0.382, "ecw_pierna_der": 0.383, "ecw_pierna_izq": 0.384, "cintura_cadera": 0.85,
                 "cintura_cm": 80.5, "grasa_visceral": 7, "agua_l": 41.2, "agua_intra_l": 25.6, "agua_extra_l": 15.6, "razon_ecw": 0.379,
                 "nivel_musculo_pierna": 8, "proteinas_kg": 11.2, "minerales_kg": 3.4, "mineral_oseo_kg": 2.9, "masa_celular_kg": 34.1,
                 "smi": 8.4, "angulo_fase": 6.1, "masa_magra_piernas_kg": 18.3, "fecha": "2026-10-28", "hora": "16:16", "bascula": "570"}
    assert m == esperadas   # `-` = sin dato (area visceral, superior/inferior); Upper y Lower (`-`) son los equilibrios 0/1/2; Leg Lean Mass = masa_magra_piernas_kg


def test_csv_unidades_lb_in_y_bascula_por_encabezados():
    csv = "Date,Weight(lb),Height(in),Skeletal Muscle Mass(lb),Percent Body Fat(%),Intracellular Water(L),Extracellular Water(L),Whole Body Phase Angle(°)\n" \
          "20261101000000,200,70,80,25,25,16,5.5\n"
    m = il.extraer_csv(csv.encode())
    assert m["peso_kg"] == 90.72 and m["altura_cm"] == 178 and m["mme_kg"] == 36.29 and m["pgc"] == 25
    assert m["bascula"] == "570" and m["fecha"] == "2026-11-01"


def test_csv_fuera_de_rango_vacio_y_genérica():
    m = il.extraer_csv(b"Date,Weight(kg),Percent Body Fat(%),Skeletal Muscle Mass(kg),InBody Score\n20261101,80,900,,-\n")
    assert m == {"peso_kg": 80, "fecha": "2026-11-01", "bascula": "generica"}


def test_csv_encabezados_raros():
    assert il.extraer_csv(b"a,b,c,d\n1,2,3,4\n") == {} and il.mediciones_csv(b"x\n1") == []
    raro = b"Date,Measurement device.,Weight(kg),Percent Body Fat(%),Skeletal Muscle Mass(kg)\n20261101000000,Tanita 9,80,20,35\n"
    assert il.extraer_csv(raro)["bascula"] == "no_reconocida"
    otros = b"Weight(kg),Percent Body Fat(%),Skeletal Muscle Mass(kg),Total Body Water(L)\n80,20,35,45\n"
    assert il.extraer_csv(otros)["bascula"] == "no_reconocida"   # trae más que la genérica y ningún template coincide


def test_excel_tabla_como_csv():
    d = _xlsx([ENC_570.split(","), [20261028161629, 570, 70.5, 30.1] + [None] * 5])
    todas = il.mediciones_excel(d)
    assert todas[0]["peso_kg"] == 70.5 and todas[0]["bascula"] == "570" and todas[0]["fecha"] == "2026-10-28"
    assert il.extraer_excel(d) == todas[0]
    # etiqueta y valor por fila: sigue como antes
    assert il.extraer_excel(_xlsx([["Weight", 80.5], ["Percent Body Fat", 18.4]])) == {"peso_kg": 80.5, "pgc": 18.4}


def test_csv_570_equilibrios_enteros_y_masas_nuevas():
    csv = ("Date,Weight(kg),Skeletal Muscle Mass(kg),Percent Body Fat(%),Dry Lean Mass(kg),Lean Body Mass(kg),Lean Body Mass Control(kg),"
           "Upper,Lower,Leg Lean Mass(kg)\n20261101000000,70,30,20,17.2,55.9,-1.5,1,2,18.3\n").encode()
    m = il.extraer_csv(csv)
    assert m["masa_magra_seca_kg"] == 17.2 and m["masa_magra_total_kg"] == 55.9 and m["control_magra_kg"] == -1.5
    assert m["equilibrio_superior"] == 1 and m["equilibrio_inferior"] == 2 and m["masa_magra_piernas_kg"] == 18.3
    assert il.extraer_csv(csv.replace(b",1,2,", b",3,2,"))["equilibrio_inferior"] == 2 and "equilibrio_superior" not in il.extraer_csv(csv.replace(b",1,2,", b",3,2,"))
