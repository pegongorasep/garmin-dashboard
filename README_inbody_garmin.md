# InBody → Garmin Connect (solo Pedro)

Genera un `.fit` de báscula con tus mediciones de `plan/inbody.json` para subirlo **a mano** a Garmin Connect
(el login automático lo bloquea Cloudflare desde marzo de 2026).

## Uso
```sh
.venv/bin/pip install -r requirements-inbody-garmin.txt      # una vez
.venv/bin/python inbody_a_garmin.py --desde 2026-11-01       # lo nuevo desde esa fecha
```
Opciones: `--salida`, `--desde AAAA-MM-DD`, `--separar` (un .fit por medición), `--csv archivo` (en vez de `inbody.json`;
ver `mediciones_ejemplo.csv`: solo `fecha` y `peso_kg` son obligatorias; fechas `AAAA-MM-DD [HH:MM]` o `DD/MM/AAAA [HH:MM]`,
sin hora = 07:00 de México; coma decimal vale).

Luego súbelo en <https://connect.garmin.com/modern/import-data>. Usa `--desde` para no duplicar lo que ya subiste.

## Qué viaja
peso, % grasa, músculo (MME), % agua (litros ÷ peso), TMB, grasa visceral (nivel), IMC y hueso (solo en CSV: InBody da
«minerales» totales, no hueso). El análisis segmental, ICW/ECW y la puntuación InBody no existen en Garmin.
Mediciones viejas sin hoja completa (2025) suben solo con peso, grasa y músculo.

Pruebas: `.venv/bin/python -m pytest -q tests/test_inbody_a_garmin.py`
