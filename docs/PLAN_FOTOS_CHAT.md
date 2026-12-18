# Fotos en el chat del grupo (2026-12-17)

Pedro: «que se puedan mandar imágenes en el chat, como en WhatsApp» (inscripciones a carreras, capturas de Strava).

## Decisiones (Pedro)
- Una foto por mensaje, con texto opcional. Sin videos, sin varias a la vez.
- Las fotos se quedan para siempre; solo se borran si su autor borra el mensaje, sale/borra su cuenta o se borra el grupo.
- Se guardan en un bucket privado propio: `gs://ahilallevas-fotos-chat` (us-central1, acceso uniforme, acceso público
  bloqueado; solo `servidor-web@` tiene `roles/storage.objectAdmin`). Creado el 2026-12-17. Separado de los respaldos.
- Directo a construir, sin muestra.

## Reglas
- **Privacidad**: el servidor siempre recodifica (Pillow): gira según EXIF, quita TODO metadato (GPS incluido),
  máximo 1600 px del lado largo, JPEG calidad ~80. Nunca se guarda el archivo original.
- Solo los miembros del grupo ven una foto: se sirve por la web (`permisos`/membresía, 404 si no), nunca con liga pública.
- Formatos de entrada: JPEG, PNG, WebP (y HEIC si el teléfono lo manda y Pillow puede abrirlo); máximo 10 MB; el teléfono
  la achica antes de subirla (canvas) para que suba rápido.
- Límite: 30 fotos al día por persona.
- Altura fija: la burbuja reserva el espacio con el ancho/alto que guarda el servidor; tocarla la abre en grande.
- El chat chiquito de la tarjeta muestra una miniatura (3em de alto, toca = visor) y «📷 texto» («📷 Foto» sin texto); los avisos push igual.

## Fases
- **F1 servidor** (hecho 2026-12-17): columnas en `chat_mensajes` (clave de la foto, ancho, alto), migración; `web/fotos_chat.py`
  (guardar/leer/borrar: GCS con `FOTOS_BUCKET`, carpeta local en desarrollo y pruebas); POST del chat acepta la foto;
  GET de la foto con membresía; borrado al borrar mensaje/cuenta/grupo; `FOTOS_BUCKET` en `web.yml`.
- **F2 sitio** (hecho 2026-12-17): botón de adjuntar en la caja del chat, achicar en el teléfono, «subiendo…», foto en la burbuja con su
  espacio reservado, visor en grande, «📷 Foto» en el chat chiquito y en avisos.
- **F3 chat chico** (hecho 2026-12-18): `ultimos` manda `foto` y «📷 texto»; miniatura de altura fija en la fila (`.chc-foto`); adjuntar en la caja del chat chico.
