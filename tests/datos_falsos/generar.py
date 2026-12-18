"""Genera `tests/datos_falsos/`: la carpeta de una persona inventada (config.yaml, plan/plan.json y data/).

Tiene la misma forma que lo que baja `garmin_connect.py`, con unas 8 semanas que terminan el 2026-12-15, para que las
pruebas de regla de oro (build crudo == paquete == web) corran siempre, también en GitHub, sin los datos de nadie.
La salida se versiona. Semilla fija: correrlo otra vez deja los mismos bytes.

Trae cebos de privacidad (nombres de actividades, ids de Garmin, GPS, nombre y fecha de nacimiento): ninguno puede
salir en un `data.json` ni en un paquete; `test_privacidad_*` y `dashboard/validar.py` lo vigilan.

    .venv/bin/python tests/datos_falsos/generar.py
"""
import json
import random
import shutil
from datetime import date, timedelta
from pathlib import Path

AQUI = Path(__file__).parent
RAIZ = AQUI.parent.parent
INICIO = date(2026, 10, 19)   # lunes
FIN = date(2026, 12, 15)
PLAN_INICIO = date(2026, 11, 9)
NOMBRE_FALSO = "Juanita Pérez"
SEMILLA = 20261215

CONFIG = """# Persona inventada para las pruebas (generado por tests/datos_falsos/generar.py).
perfil:
  titulo: Mi entreno
  zona_horaria: America/Merida
  edad: 31
  fc_max: 189
  fc_max_piso: 183
  fc_max_correa_desde: 2026-10-26
corrida:
  nivel: intermedio
  intensidad: z2_poca_z3
  calidad_tipos: []
  caminatas: false
  inicio: 2026-11-09
  semanas: 12
  base_min: {z2: 20, larga: 40}
  semanas_repetidas: []
  carreras: [2026-11-21]
actividades:
  categorias:
    - {id: crossfit, nombre: CrossFit, letra: CF, tipos: [hiit, strength_training], intensa: true, icono: rayo}
  dias_pierna: []
inbody: true
"""


def _plan() -> dict:
    """12 semanas con la forma del plan de Pedro: las dos semanas de `plan.example.json` alternadas."""
    ejemplo = json.loads((RAIZ / "plan" / "plan.example.json").read_text())
    semanas = []
    for i in range(12):
        s = json.loads(json.dumps(ejemplo["weeks"][i % 2]))
        s["n"], s["block"] = i + 1, i // 2 + 1
        semanas.append(s)
    return {"start": PLAN_INICIO.isoformat(), "weeks": semanas}


def _actividad(i, dia, hora, tipo, minutos, rng, distancia=None, evento="uncategorized", nombre=None, fc=140):
    seg = minutos * 60.0
    zonas = [0.08, 0.72, 0.15, 0.05, 0.0] if tipo != "hiit" else [0.10, 0.30, 0.35, 0.20, 0.05]
    a = {
        "activityId": 2_000_000_000 + i, "activityUUID": f"00000000-0000-4000-8000-{i:012d}",
        "activityName": nombre or f"Corrida con {NOMBRE_FALSO}", "ownerDisplayName": "juanita.perez",
        "ownerFullName": NOMBRE_FALSO, "ownerId": 90_000_001,
        "ownerProfileImageUrlSmall": "https://ejemplo.com/juanita-s.png",
        "ownerProfileImageUrlMedium": "https://ejemplo.com/juanita-m.png",
        "ownerProfileImageUrlLarge": "https://ejemplo.com/juanita-l.png",
        "locationName": "Calle Secreta 123", "startLatitude": 12.3456 + rng.random() / 100,
        "startLongitude": -45.6789 - rng.random() / 100, "endLatitude": 12.3456, "endLongitude": -45.6789,
        "startTimeLocal": f"{dia.isoformat()} {hora}", "startTimeGMT": f"{dia.isoformat()} 13:00:00",
        "activityType": {"typeKey": tipo, "typeId": 1}, "eventType": {"typeKey": evento, "typeId": 9},
        "duration": seg, "elapsedDuration": seg + 20, "movingDuration": seg - 15,
        "averageHR": float(fc + rng.randint(-4, 4)), "maxHR": float(fc + 30 + rng.randint(0, 8)),
        "calories": round(seg / 60 * 9.5), "aerobicTrainingEffect": round(2.0 + rng.random(), 1),
        "anaerobicTrainingEffect": round(rng.random() * 0.6, 1), "trainingEffectLabel": "AEROBIC_BASE",
        "aerobicTrainingEffectMessage": "MENSAJE_DE_GARMIN",
        "privacy": {"typeKey": "private"}, "manufacturer": "GARMIN",
    }
    for z, p in enumerate(zonas, 1):
        a[f"hrTimeInZone_{z}"] = round(seg * p, 1)
    if distancia:
        a["distance"] = float(distancia)
        a["averageRunningCadenceInStepsPerMinute"] = 158.0 + rng.randint(-3, 3)
        a["elevationGain"] = float(rng.randint(8, 30))
        for nombre, metros in (("1000", 1000), ("1609", 1609), ("5000", 5000)):
            if distancia >= metros:
                a[f"fastestSplit_{nombre}"] = round(metros / (distancia / seg) * 0.93, 1)
        a["splitSummaries"] = [{"splitType": "RWD_RUN", "duration": seg * 0.8, "distance": distancia * 0.85, "noOfSplits": 3}]
    return a


def _detalle(a, rng, con_serie, trote_min=None, camina_min=None):
    seg = a["duration"]
    trote = (trote_min * 60.0) if trote_min else seg * 0.8
    camina = (camina_min * 60.0) if camina_min else seg - trote
    d = {"rpe": float(rng.choice([3, 4, 5, 6])), "feel": rng.choice([25, 50, 75]), "pulso": "banda"}
    if a["activityType"]["typeKey"] in ("running", "treadmill_running"):
        m = a.get("distance", 0.0)
        d["splits"] = [{"tipo": "RWD_RUN", "seg": trote, "m": round(m * 0.88), "fc": 148.0, "n": 3},
                       {"tipo": "RWD_WALK", "seg": camina, "m": round(m * 0.12), "fc": 124.0, "n": 3}]
        if con_serie:
            d["serie"] = [[t, round(t * m / seg), 120 + (t * 7) % 35] for t in range(0, int(seg), 5)]
    return d


def generar() -> None:
    rng = random.Random(SEMILLA)
    dias = [INICIO + timedelta(days=i) for i in range((FIN - INICIO).days + 1)]
    acts, detalles, n = [], {}, 0
    semana_del_escenario = (date(2026, 11, 9), date(2026, 11, 15))   # una sola corrida (jueves), para el escenario del 12 nov
    for dia in dias:
        w = dia.weekday()
        en_escenario = semana_del_escenario[0] <= dia <= semana_del_escenario[1]
        if w in (0, 2, 4) and rng.random() < 0.9:   # CrossFit
            n += 1
            a = _actividad(n, dia, "19:00:00", "hiit", 55, rng, nombre="CrossFit con Juanita", fc=135)
            acts.append(a)
            detalles[str(a["activityId"])] = _detalle(a, rng, False)
        if dia == date(2026, 11, 12):   # el jueves del escenario: 25 min de trote y 10 de caminata
            n += 1
            a = _actividad(n, dia, "06:30:00", "running", 35, rng, 4360, fc=141)
            acts.append(a)
            detalles[str(a["activityId"])] = _detalle(a, rng, True, 25, 10)
            continue
        if en_escenario:
            continue
        carrera = dia == date(2026, 11, 21)
        if w in (1, 3, 5) and (carrera or rng.random() < 0.85):
            n += 1
            minutos = 40 + rng.randint(0, 20) if w == 5 else 25 + rng.randint(0, 8)
            tipo = "treadmill_running" if w == 1 and rng.random() < 0.2 else "running"
            metros = round(minutos * 60 * (2.7 + rng.random() * 0.4))
            if carrera:
                minutos, metros = 31, 5000
            a = _actividad(n, dia, "06:30:00", tipo, minutos, rng, metros,
                           evento="race" if carrera else "uncategorized",
                           nombre="Carrera 5K de la Calle Secreta" if carrera else None, fc=145 if carrera else 140)
            acts.append(a)
            detalles[str(a["activityId"])] = _detalle(a, rng, len(acts) % 7 == 0 or carrera)
    antes = [a for a in acts if a["startTimeLocal"] < "2026-11-01"]
    n += 1
    acts.append(_actividad(n, date(2026, 10, 24), "08:00:00", "indoor_cycling", 40, rng, nombre="Bici de casa", fc=125))
    detalles[str(acts[-1]["activityId"])] = _detalle(acts[-1], rng, False)
    acts.sort(key=lambda a: a["startTimeLocal"], reverse=True)

    resumenes, sueno, hrv = [], [], []
    for dia in dias:
        d = dia.isoformat()
        resumenes.append({"uuid": f"dia-{d}", "userProfilePk": 90_000_001, "calendarDate": d, "displayName": "juanita.perez",
                          "heartRate": {"restingValue": 58 + rng.randint(-3, 4), "minValue": 48, "maxValue": 160},
                          "stress": {"avg": 30}, "movement": {"steps": rng.randint(3000, 12000)}})
        sueno.append({"calendarDate": d, "userProfilePK": 90_000_001, "sleepTimeSeconds": rng.randint(21000, 29500),
                      "deepSleepSeconds": 5000, "sleepNeed": {"baseline": 480}})
        hrv.append({"calendarDate": d, "weeklyAvg": 40, "lastNightAvg": 36 + rng.randint(-6, 8), "status": "BALANCED",
                    "baseline": {"lowUpper": 30, "balancedLow": 32, "balancedUpper": 46, "markerValue": 0.5},
                    "feedbackPhrase": "HRV_BALANCED_1", "createTimeStamp": f"{d}T12:00:00"})
    del sueno[10]["sleepTimeSeconds"]   # un dato que faltó (el reloj no midió)
    sueno[10]["sleepTimeSeconds"] = None
    hrv[12]["lastNightAvg"] = None

    historial = []
    for i in range(24):
        dia = date(2026, 10, 1) - timedelta(days=14 * i + rng.randint(0, 3))
        metros = rng.choice([3000.0, 4000.0, 5000.0, 6000.0, 8000.0])
        seg = metros * (0.36 + rng.random() * 0.06)
        h = {"startTimeLocal": f"{dia.isoformat()} 07:00:00", "activityType": {"typeKey": "running"}, "distance": metros,
             "duration": round(seg, 1), "eventType": {"typeKey": "uncategorized"}}
        for nombre, m in (("1000", 1000), ("1609", 1609), ("5000", 5000)):
            if metros >= m:
                h[f"fastestSplit_{nombre}"] = round(m * seg / metros * 0.95, 1)
        historial.append(h)

    destino = AQUI
    for sub in ("data", "plan"):
        shutil.rmtree(destino / sub, ignore_errors=True)
        (destino / sub).mkdir()
    esc = lambda ruta, o: (destino / ruta).write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")) + "\n")  # noqa: E731
    esc("data/activities.json", acts)
    esc("data/activity_details.json", detalles)
    esc("data/daily.json", {"daily_summaries": resumenes, "sleep": sueno, "hrv": hrv, "body_battery": [], "stress": []})
    esc("data/hr_zones.json", [{"sport": "DEFAULT", "trainingMethod": "HR_RESERVE", "restingHeartRateUsed": 58,
                                "lactateThresholdHeartRateUsed": None, "maxHeartRateUsed": 189, "zone1Floor": 125,
                                "zone2Floor": 138, "zone3Floor": 151, "zone4Floor": 164, "zone5Floor": 177,
                                "restingHrAutoUpdateUsed": True}])
    esc("data/historial_corridas.json", historial)
    esc("data/meta.json", {"pulled_at": "2026-12-15 08:00:00", "pulled_at_utc": "2026-12-15T14:00:00+00:00", "historial_fin": True})
    esc("data/profile.json", {"displayName": "juanita.perez", "fullName": NOMBRE_FALSO, "emailAddress": "juanita@ejemplo.com",
                              "birthDate": "1995-03-14", "timeZone": "America/Merida", "preferredLocale": "es"})
    (destino / "config.yaml").write_text(CONFIG)
    (destino / "plan" / "plan.json").write_text(json.dumps(_plan(), ensure_ascii=False, indent=1) + "\n")
    assert antes   # hay actividades antes de noviembre
    print(f"{len(acts)} actividades, {len(dias)} días, {sum(f.stat().st_size for f in destino.rglob('*') if f.is_file()) // 1024} KB")


if __name__ == "__main__":
    generar()
