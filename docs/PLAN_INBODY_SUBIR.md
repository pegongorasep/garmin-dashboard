# Plan: subir la hoja de InBody (Excel, PDF o foto)

Aprobado por Pedro 2026-12-01. Un archivo a la vez (sin subir de golpe).

## Idea
En `/cuerpo` un botón «Subir mi hoja de InBody». La web lee el archivo y abre el formulario de siempre
(`cuerpo_form.html`) con los números ya puestos y un aviso «revisa los números». Al guardar usa la ruta
que ya existe (`guardar` -> `cambios.aplicar_cambio`). No se guarda el archivo, solo los números.

## Lectura
1. Excel (.xlsx) y PDF con texto: Python (`openpyxl`, `pypdf`), gratis, no cuenta para el tope.
2. Foto (jpg/png/webp/heic no) o PDF sin texto, o si Python no halló el peso: Claude Haiku 5.5
   (`claude-haiku-5-5`) por HTTP con `httpx` (sin SDK nuevo), llave `ANTHROPIC_API_KEY` en Secret Manager.
3. Si nada lee: «No pude leer esta hoja» y el formulario vacío para escribir a mano.

## Reglas
- Tope: 10 lecturas con Haiku por persona al mes (`LECTURAS_HAIKU_MES`); tabla `lecturas_inbody` (migración 0038).
  Al pasarse: aviso y formulario a mano. Sin llave configurada: igual (la web no se rompe).
- Archivo máx. 8 MB; tipos permitidos por contenido (firma de bytes), no por nombre.
- Todo valor leído pasa por los mismos rangos de `CAMPOS_CUERPO`; lo que no cae en rango se descarta (queda vacío).
- La fecha: la de la hoja si se encuentra; si no, hoy.
- Aviso de privacidad antes de subir: las fotos y PDF sin texto se mandan a Anthropic para leerlas; no se guardan.
- Las rutas repiten bajo `/a/{atleta_id}` (coach) con `resolver`; ninguna `async def`.
- Textos en i18n es/en; `web/cuenta.py` (descarga/borrado) cubre `lecturas_inbody`.

## Fases (un commit cada una, Sonnet)
- F1 `web/inbody_lectura.py` puro: `leer_excel`, `leer_pdf`, `extraer_campos(texto|filas) -> dict`; pruebas con archivos
  generados en la prueba. Dependencias en `web/requirements.txt` (y `requirements-dev.txt` si hace falta).
- F2 `web/inbody_haiku.py`: `leer_imagen(settings, bytes, tipo) -> dict`, tope mensual, tabla + migración 0038,
  `Settings.anthropic_api_key`, secreto opcional en `web.yml`. Pruebas con el cliente sustituido.
- F3 rutas `/cuerpo/subir` (GET aviso+selector no hace falta: el botón es un formulario en `cuerpo.html`) + POST que lee y
  muestra el formulario precargado; i18n; sw VERSION; AGENTS.md; pruebas con `web_ctx`.
