# Plan: chat del grupo y corridas a la vista

Estado: F1–F6 publicadas (2026-12-14)

Acordado con Pedro el 2026-12-14. Dos cosas: (1) ver las corridas de las personas del grupo sin buscarlas y
(2) un chat por grupo para no necesitar un grupo de WhatsApp.

## Decisiones

**Corridas**
- Página del grupo: tarjeta «Últimas corridas del grupo» (5 filas, una por corrida: «Ana · 5.2 km · 6:10/km · ayer») con «Ver todas ›».
  Solo personas que comparten actividades y no están en pausa en ese grupo (la misma regla de `feed`).
- Perfil de una persona: «Actividades recientes» sube (justo después de la semana) y lleva el selector **Corridas | Todas**, con Corridas de
  entrada. El filtro lo decide Python (`cat == "run"`); el JS solo pinta. Cambiar de filtro no mueve lo de arriba (la lista crece hacia abajo).
- El detalle de cada corrida no cambia (km, minutos, ritmo, FC, zonas, desnivel, cadencia). Nunca mapa ni GPS.

**Chat**
- Un chat por grupo. Texto plano (≤ 500 caracteres) y emojis. Reacciones con emoji a un mensaje (como en las actividades).
- Borrar: cada quien los suyos; quien administra el grupo, cualquiera. Un mensaje borrado deja el renglón gris «Mensaje borrado» (sin texto ni nombre).
- Fuera por ahora: fotos, notas de voz, responder a un mensaje concreto, «escribiendo…».
- **Avisos automáticos** dentro del chat (renglón gris, sin reacciones; tocarlo abre la actividad o el viaje):
  corrida y caminata nuevas (con km), ciudad alcanzada y llegada del viaje del grupo, semana del plan completa, plan terminado, carrera y récord.
  No mandan push propia (ya existe la push «grupo» para eso).
- Dónde vive: la página del grupo tiene dos pestañas **Grupo | Chat** (`#juntos/<id>` y `#juntos/<id>/chat`). Globito de sin leer en la
  pestaña y en la fila del grupo en «Tus grupos». También en modo sencillo (en su tarjeta de grupo).
- En vivo: mientras el chat está a la vista, la página pregunta cada 3 s por mensajes nuevos (cada 6 s tras 2 min sin novedad; nada con la
  app en segundo plano). Si llega una push del chat con la app abierta, el service worker avisa a la página y pide de inmediato.
  Sin conexión abierta permanente (ocupa carriles del único servidor).
- Push «chat» (tipo nuevo con su interruptor en `/notificaciones`) por mensaje de persona; cada grupo se puede silenciar. Una sola notificación
  por grupo en el teléfono (`tag` `chat-<id>`); no se avisa a quien tuvo el chat abierto en los últimos 30 s.
- Pausa: quien pausó lo compartido sigue leyendo y escribiendo (sus avisos automáticos no salen).
- Salir del grupo: sus mensajes se quedan con su nombre; deja de ver el chat. Borrar el grupo borra su chat.
- Borrar la cuenta: sus mensajes quedan como «Mensaje borrado» (se borra el texto y quién lo escribió; así se cumple «al borrar tu cuenta se
  borran tus datos»). Descargar mis datos incluye los mensajes propios.
- Se guardan para siempre. Al abrir, los últimos 50; «Ver anteriores» arriba.
- El coach no ve el chat (no es miembro).

## Fases (un commit por fase)

### F1. Corridas a la vista
- `web/feed.py`: parámetro `solo` (`run` | None) en `feed()` y `/api/juntos/feed`; parámetro `grupo` para limitar a los miembros visibles de
  ese grupo (sin pausa en él).
- `web/persona.py`: `actividades` con `solo="run"` de entrada; manda también si hay otras actividades (para el selector).
- `web/grupos.py` › `GET /api/grupos/<id>`: `corridas` {items (5), siguiente}.
- `site/vista_grupo.js`: tarjeta «Últimas corridas del grupo» tras la del viaje; en el perfil, mover la sección y el selector `DS` de segmentos.
- Textos i18n, `VERSION` de `sw.js`, pruebas (`tests/test_web_feed.py`, `test_web_persona.py`, grupo: privacidad y pausa).

### F2. Chat: base y API
- Migración `0045_chat`: `chat_mensajes` (id, grupo_id, autor_id nullable, tipo `persona|auto`, texto nullable, dato JSON (auto),
  clave única nullable (auto, idempotencia), borrado, creado), `chat_reacciones` (mensaje_id, usuario_id, emoji; única), `chat_leido`
  (grupo_id, usuario_id, ultimo_id, visto), `miembros_grupo.chat_silenciado`.
- `web/chat.py` (router): `GET /api/grupos/<id>/chat?despues=&antes=` (también marca `visto`), `POST .../chat` (enviar; tope 20 por minuto),
  `POST .../chat/<mid>/borrar`, `POST .../chat/<mid>/reaccion`, `POST .../chat/leido`, `POST .../chat/silenciar`. Solo miembros (404 si no).
  Lista blanca de claves; los automáticos se escriben en el idioma de quien mira al leer (`dato` + i18n), y se omiten si su autor hoy está
  en pausa o no comparte actividades.
- `GET /api/grupos` trae `sin_leer` por grupo (una consulta).
- `cuenta.py`: descarga (mensajes propios) y borrado (texto y autor a nulo, `borrado`); `grupos._borrar_grupo` borra el chat.
- Pruebas `tests/test_web_chat.py` (permisos, pausa, salir, borrar cuenta, borrar mensaje, admin, tope, paginación).

### F3. Chat: pantalla
- Pestañas Grupo | Chat en la página del grupo; `#juntos/<id>/chat`. Lista con burbujas (propias a la derecha), renglones automáticos
  grises, «Mensaje borrado», reacciones, «Ver anteriores», caja de texto abajo con contador. Globito en la pestaña y en «Tus grupos».
- Preguntar cada 4 s con la página visible (`visibilitychange`), 15 s tras 2 min sin novedad.
- Modo sencillo: entrada al chat desde la tarjeta del grupo.
- Componentes nuevos en `componentes.js`/`.css` y su bloque en `/diseno`. Tokens para los colores.

### F4. Push del chat
- `push.TIPOS` + «chat»; interruptor en `/notificaciones`; «Silenciar este chat» en la pestaña.
- Al enviar: `push.notificar_varios` a los demás miembros sin silencio y sin `visto` en los últimos 30 s; `tag` `chat-<id>`; texto «Ana: hola…»
  (recortado).
- `sw.js`: con una push `chat-<id>` y la app abierta, `postMessage` a la página para que pida ya.

### F5. Avisos automáticos
- `web/chat.auto(db, usuario, tipo, dato, clave)` idempotente (clave única por grupo), solo en grupos donde la persona no está en pausa y
  comparte actividades.
- Corrida y caminata: desde `avisos.avisar_actividad`/`corrida_llegada` (solo actividades de los últimos 2 días: importar 12 meses de
  historial no llena el chat).
- Ciudad y llegada: desde `avisos.ciudades` y la llegada del viaje del grupo.
- Semana completa, plan terminado, carrera y récord: de `celebraciones` del `data.json` que ya calcula `corrida_llegada` (ids estables).
- Tocar un automático: actividad → perfil de la persona en esa actividad; ciudad → `#juntos/<id>/viaje`.

### F6. Documentación
- `AGENTS.md` (mapa: `web/chat.py`, tablas, rutas, sw), `docs/README.md`.

## Después del plan
- Grupo y Chat quedaron en la misma página (encabezado fijo, paneles Grupo | Chat): el chat se pide al abrir la página del grupo, con
  `previa=1` (no cuenta como presencia ni toca `visto`), así la pestaña Chat abre sin espera.
- El sondeo no escribe la presencia (`visto`) en cada pregunta, solo cada 15 s; en modo sencillo la notificación del chat abre el chat.
- Limitación conocida: las reacciones y los borrados de mensajes ya cargados no se ven hasta reabrir el chat (el sondeo solo trae mensajes nuevos).
- Notificaciones (2026-12-15): la push del chat sale urgente (`Urgency: high`, TTL 1 h) para que Android en reposo no la retrase; cada mensaje
  manda la suya (se quitó el tope de una por minuto; la clave de dedupe es `chat:<grupo>:<mensaje>`); `sw.js` la muestra con `renotify` (una sola
  notificación por grupo, pero vibra con cada mensaje).
- Presencia real: al salir del panel Chat (otro panel u otra página, pestaña oculta, `pagehide`) la página manda `POST .../chat/leido` con
  `fuera=1` y `visto` queda en nulo; al volver, la primera pregunta lo escribe de inmediato. `previa=1` sigue sin tocarlo.
- Sondeo: 3 s (6 s tras 2 min sin novedad).
