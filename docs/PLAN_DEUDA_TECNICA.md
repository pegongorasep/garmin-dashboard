# Plan: deuda técnica (después de Limpieza 2)

Aprobado por Pedro el 2026-12-17 («haz las 5»). Ningún cambio se ve en la app. Un commit por fase; se publica por fase.

## T1 · Las pruebas de regla de oro corren siempre (también en GitHub)

Problema: `test_web_dashboard`, `test_web_tubo` y `test_paquete` usan `data/` y `config.yaml` de Pedro (no están en
el repo) y se saltan con `HAY_DATOS`. En CI nunca corren: nadie vigila que la web y el build den el mismo `data.json`
ni que el tubo filtre lo privado.

- `tests/datos_falsos/`: `config.yaml`, `plan/plan.json` y `data/` sintéticos con la misma forma que los de Garmin
  (unas 8 semanas: corridas con FC por segundo y splits, CrossFit, sueño, HRV, peso…), generados por
  `tests/datos_falsos/generar.py` (semilla fija; se versiona la salida). Deben traer cebos de privacidad: nombres de
  actividades, ids de Garmin, GPS, nombre y fecha de nacimiento, para probar que nunca salen.
- Las pruebas que hoy dependen de `HAY_DATOS` corren con los datos falsos siempre; si además existen los de Pedro,
  corren también con ellos (parametrizar). Cero `skip` por datos personales en CI.

## T2 · Simulacro semanal de restaurar el respaldo

- `.github/workflows/prueba_respaldo.yml` (lunes 10:00 UTC + manual): misma autenticación que `respaldo.yml`; baja el
  respaldo más reciente del bucket, lo carga en un Postgres 18 desechable (servicio del runner; nunca la base real) y
  revisa: carga sin errores, existe `alembic_version` con la revisión del código (`alembic heads`), y las tablas
  principales (`usuarios`, `ajustes`, `datos_garmin`) tienen filas. Solo imprime conteos, nunca filas.
- Si falla, el run falla (GitHub avisa por correo). Correrlo una vez a mano. Si la cuenta de servicio no puede leer
  el bucket, se le pregunta a Pedro antes de tocar permisos.

## T3 · Dependencias al día

- Subir las versiones fijas de `requirements.txt` (motor: lo instalan los repos-tubo desde `stable`),
  `web/requirements.txt` y `requirements-dev.txt` a lo último compatible. Leer el changelog de las que cambian de
  versión mayor o menor (fastapi, cryptography, httpx, garminconnect, curl_cffi).
- Pruebas completas, `pip-audit`, y después de desplegar: correr `deploy.yml` (el tubo de Pedro) antes de mover `stable`.

## T4 · Código muerto, cobertura y TODO

- `vulture` (una vez, sin agregarlo al CI) sobre `web dashboard plan scripts`: borrar lo que de verdad nadie usa.
- `pytest-cov` una vez: lista de módulos importantes con poca cobertura; agregar pruebas a lo que proteja datos,
  permisos o el plan (no perseguir porcentajes).
- Los TODO/FIXME del código: resolver o borrar cada uno.

## T5 · Partir los JS más grandes

- `site/viaje.js` (1,200 líneas) y `site/vista_grupo.js` (1,100) en archivos por tema, como `vista_semanas.js`:
  mover tal cual, sin cambiar lógica. Receta «Archivo nuevo de `site/`» de AGENTS.md (ESTATICOS_SITE, index.html,
  plantillas que los carguen, VERSION de `sw.js`).
