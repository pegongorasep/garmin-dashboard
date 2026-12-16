# Plan: «Uso» — analytics para el admin (2026-12-15)

Pedido por Pedro el 2026-12-15: una pantalla solo para él con cuánto y cómo se usa la app, por persona pero anónima.

## Qué se guarda (U1)

- Tabla `uso_diario` (migración nueva): `usuario_id`, `dia` (fecha local de la persona, `ajustes_web.hoy_de`), `evento`
  (lista blanca), `veces` (contador). Única `(usuario_id, dia, evento)`; se suma con UPDATE … +1 y si no hay fila, INSERT
  (aguanta dos a la vez, como `viaje_lugares.sumar_sello`). Nada más: ni hora exacta, ni IP, ni navegador, ni texto.
- Eventos (lista blanca con `fullmatch`; cualquier otro se ignora):
  - `abrir`: la app se abrió (una vez por carga de página).
  - `p:<pantalla>`: entró a una pantalla, contada una vez por carga de página y pantalla. Pantallas: `hoy`, `plan`,
    `progreso`, `viaje` (el mapa), `pasaporte`, `grupo` (cualquier vista de grupo), `chat`, `monito`, `aprende`, `ajustes`.
  - `push:<tipo>`: tocó una notificación de ese tipo (`push.TIPOS` + `prueba`).
- Envío: `POST /api/uso` con `navigator.sendBeacon` (cuerpo ≤ 256 B, `{"e": "..."}`), solo con sesión (sin sesión no
  guarda nada), sin CSRF (beacon), tope 60 por minuto por persona, nunca lanza, responde 204. La pantalla la decide el JS
  según el hash; el toque de una push: `push.py` mete `tipo` en los datos de la notificación y `sw.js`, en
  `notificationclick`, manda el beacon (`fetch` con `keepalive`) antes de abrir.
- Se borra lo de más de 90 días (al escribir, una vez al día por proceso basta).
- Borrado de cuenta y descarga: `web/cuenta.py` incluye/borra `uso_diario`.
- Privacidad: nueva línea en la página de privacidad (es y en): cuántas veces al día abres la app, qué pantallas y si tocas
  una notificación, contado por día, 90 días, solo para saber qué se usa; sin hora, ubicación ni contenido. Se amplía sin
  pedir aceptar de nuevo (como se hizo con D1).

## Qué se ve (U2): `/admin/uso`

Solo admin (`admin_de`), Jinja, sin JS (barras con CSS/SVG del servidor), liga desde `/admin`. Personas como
«Persona N» (N = su id interno; el admin ve «tú» en la suya). Ningún correo ni nombre en esta página.

1. **Cifras de arriba:** activas hoy · 7 días · 30 días (de cuántas cuentas) · aperturas hoy · aperturas promedio por
   persona activa (7 días).
2. **30 días:** barras por día de personas activas, con las aperturas del día como número.
3. **Pantallas (7 días):** por pantalla, cuántas personas entraron y cuántas veces. Ordenado de más a menos.
4. **Notificaciones (30 días):** por tipo, enviadas (`notificaciones_enviadas` cuando la clave dice el tipo; si no se
   puede saber, solo «tocadas») y tocadas.
5. **Por persona (30 días):** una fila por cuenta activa: días que entró (de 30), aperturas por día que entra, último día,
   pantallas que usa (chips con su número), notificaciones tocadas, última sincronización de Garmin (de `Sincronizacion`,
   o «a mano») y mensajes de chat escritos (de `ChatMensaje`, solo el número). Las cuentas sin nada en 30 días van al final
   en una línea: «Sin entrar en 30 días: N».
6. **Retención:** por semana de alta (últimas 8), cuántas cuentas se crearon y cuántas siguen entrando en la semana 1, 2 y 4
   después (de `uso_diario`; antes de U1 no hay datos y se ve «—»).
7. **Embudo de arranque** (de datos que ya existen, todas las cuentas): invitación usada → cuenta creada → Garmin conectado
   (o actividades a mano) → plan creado → primera corrida registrada → entró en los últimos 7 días.
8. **¿Les sirve?** (30 días, de datos que ya existen): sesiones del plan hechas de las planeadas (todas las personas y por
   persona, una columna más en la tabla 5), corridas por semana (Garmin vs a mano), cuántas tienen viaje en camino
   (personal y de grupo).
9. **Salud:** cuentas con Garmin conectado sin sincronizar hace más de 3 días; cuántas tienen notificaciones activas
   (suscripción vigente) y cuántas apagaron cada tipo; cuántas abren como app instalada (evento `app`) vs navegador; modo
   sencillo; idioma en/es.
10. Selector 7 / 30 / 90 días (liga `?dias=`), lista blanca.

## Fases

U1 (guardar) → publicar → U2 (pantalla) → publicar. `stable` no cambia.
