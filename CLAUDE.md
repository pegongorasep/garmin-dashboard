@AGENTS.md

# Garmin dashboard: el motor (repo de Pedro)

Este repo es la **fuente de verdad del código** y además guarda los archivos personales de Pedro (`config.yaml`,
`plan/plan.json`). Las demás personas usan la web (Ahí la Llevas); su repo (creado desde `plantilla_v5/`)
es solo el tubo de datos y corre `motor.yml` con la etiqueta `stable`. Mapa, recetas e invariantes: AGENTS.md.

## Flujo de trabajo

1. **Plan primero**: se aclaran y acuerdan los requisitos antes de construir (ver `docs/PLAN_*.md`).
2. Sonnet ejecuta el plan por fases: un commit local por fase, con el nombre de la fase en el mensaje.
3. Opus revisa, hace push, verifica la página y mueve `stable`.

## Lo personal de Pedro

- `plan/plan.json` es del motor anterior y se queda como está (el sitio lo sigue pintando).
- Reloj (solo Pedro): `.venv/bin/python reloj.py semana` simula; `--si` manda la semana del plan al reloj. Login una vez en la Terminal (`reloj.py login`); en Claude, `/reloj`.
- Pedro corre con `main` (su commit), no con `stable`.
- `deploy.yml` es el tubo de datos de Pedro (corre `motor.yml`: baja Garmin y sube a la web); no publica ningún sitio.

## La etiqueta `stable`

`stable` = el código del motor que usan los repos-tubo de las personas (`motor.yml`, `scripts/subir.py`,
`garmin_connect.py`, `dashboard/paquete.py`). Se mueve **solo después de un despliegue exitoso de la web**, y solo si
cambió alguno de esos archivos:

```sh
git tag -f stable <sha> && git push -f origin stable
```

## Despliegue y producción

- Deploy de la web: pruebas completas en la Mac, push a `main` y `gh workflow run web.yml` (una máquina: revisión, imagen y Cloud Run, Workload Identity Federation; ~2 min de Actions); seguirlo con `gh run watch`. Los arreglos se juntan: un deploy por tanda, no por arreglo. Las pruebas en Linux corren una vez al día en `pruebas.yml`.
- Admin en producción: Cloud Run Job (`gcloud run jobs execute ahi-cli --args=...`), nunca con la cadena de la base en la compu.
  Única excepción (decidida el 2026-11-27, mientras solo exista producción): `./run_web.sh`, que la tiene solo en memoria y
  nunca la imprime ni la guarda. Claude, al probar ahí, solo mira; para guardar algo usa únicamente la cuenta de Pedro y
  pregunta antes.
- Imágenes en Artifact Registry: solo se guardan dos, la actual y la anterior (regla de limpieza del repo `web`, copia en `infra/registry_cleanup_policy.json`; se aplica con `gcloud artifacts repositories set-cleanup-policies`). No agregues etiquetas ni repos que escapen de esa regla.
- Respaldo diario (`respaldo.yml`); cómo restaurar: `docs/RECETAS.md` § Restaurar un respaldo.
- Rutas especiales de la web: `/admin` (invitaciones), `/mcp` (conector del coach para Claude), `/diseno` (catálogo; el admin da permiso de verlo desde `/admin`).

## Cómo usar las herramientas (ahorro de tokens)

- **Esperas largas en segundo plano**: `gh run watch`, `gh workflow run` + seguimiento, la suite completa y builds de apps
  van con `run_in_background: true` (o `Monitor` con un ciclo `until`); mientras, sigue con lo siguiente. Nunca en primer plano.
- **Búsquedas amplias con `Explore`**: si para responder hay que barrer muchos archivos o no sabes dónde está algo tras
  2–3 greps, usa el agente `Explore` y pide solo la conclusión (≤15 líneas). Para algo puntual, grep directo.
- **Modelo por tarea**: arreglos chicos y claros, directo sin plan ni revisión de Opus; Opus solo para planear y revisar.
- **Lee poco**: grep + rangos de líneas, nunca un archivo grande entero; salidas largas siempre con `| tail` (y `pipefail`).
- Una tarea por sesión: al terminar una fase o tema, sugiere a Pedro `/clear`.
