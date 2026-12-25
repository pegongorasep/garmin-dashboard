# Simulación de uso: varias personas, varios días, una sesión

Un **director** (tú, o el agente que coordina) mueve el calendario día por día; varias **personas** (agentes distintos) usan la web real
(Ahí la Llevas) en un teléfono simulado. Sirve para encontrar pantallas confusas, errores que solo salen entre días (cambio de semana,
llegadas, premios, sellos, festejos, viajes de grupo, chat, avisos) y ver si los premios llegan muy rápido o muy lento.

**Cómo dirigir una corrida completa** (personas, guion de días, cómo verificar, cómo mandar a arreglar y volver a simular):
`docs/SIMULACION.md`. Días rápidos: `rapido.py` (lee `personas.json` de la corrida). Reglas para cada persona: `REGLAS_PERSONA.md`.

Todo es local: base SQLite nueva dentro de la carpeta de la corrida, correo y push grabados en archivos, solo `127.0.0.1`. No toca producción,
`.env`, `secretos/` ni la base real. No modifica `web/`, `site/` ni las apps: el reloj se mueve en caliente solo en los procesos de la simulación.

Carpeta de la corrida (por defecto): `/private/tmp/claude-501/s/483009868295/scratchpad/sim/sesion/`. Otra base: `SIM_BASE=/ruta`;
otra corrida: `--run NOMBRE` o `SIM_RUN=NOMBRE`. Todos los comandos se corren desde la raíz del repo.

## 1. Arrancar y parar

```sh
.venv/bin/python scripts/sim/servidor.py iniciar --nuevo      # servidor en http://127.0.0.1:8031, lunes 2026-12-28 08:00 hora de Mérida
.venv/bin/python scripts/sim/servidor.py iniciar --nuevo --inicio 2027-01-04T08:00   # otro arranque
.venv/bin/python scripts/sim/servidor.py parar
.venv/bin/python scripts/sim/servidor.py estado
```

`iniciar` imprime la carpeta de la corrida y es idempotente (si ya corre, no hace nada); `--nuevo` borra la corrida anterior con ese nombre.
Archivos de la carpeta: `sim.db`, `reloj.json`, `correo.log` (un JSON por correo), `push.log`, `servidor.log`, `capturas/<persona>/`,
`diario_<persona>.md` (los escriben las personas), `telefonos/<persona>/` (perfil de Chrome con sus cookies).

## 2. Crear personas

Cada persona se registra por el flujo real, en su teléfono (`scripts/sim/telefono.js`, ver `GUIA_PERSONA.md`):

```sh
T="node scripts/sim/telefono.js"
$T abrir ana /entrar
$T escribir ana Correo ana@sim.example
$T tocar ana "Acepto las reglas"
$T tocar ana "Mandar código"
.venv/bin/python scripts/sim/dia.py correo ana@sim.example     # el director lee el código y se lo pasa a la persona
$T escribir ana "Código" 123456 ; $T tocar ana Entrar ; $T tocar ana "Sí, soy nuevo"
# Tu perfil: Nombre, Apellido, bajar, aceptar el aviso de privacidad, «Continuar»; luego «Ahora no» en «Instala la app».
```

Portapapeles: el teléfono no muestra lo copiado, así que cada página lleva un gancho (`navigator.clipboard.writeText`, `execCommand('copy')`,
`navigator.share`) que lo guarda en `telefonos/<persona>/portapapeles.json`. `portapapeles <persona>` devuelve el último texto y
`pegar <persona> <id|etiqueta>` lo escribe en un campo. Un teléfono abierto antes de esto no tiene el gancho (`daemon.json` sin `gancho`):
`cerrar` + `abrir` lo arregla y conserva la sesión (el perfil de Chrome persiste).

Avisos nativos (`confirm`/`alert`/`prompt`, p. ej. «Borrar» una actividad): el demonio atiende `Page.javascriptDialogOpening` al instante, así
ningún comando se queda colgado. `confirm` y `beforeunload` se aceptan, `alert` se descarta y `prompt` se acepta con su texto por defecto.
Cada resultado trae `dialogos: [{tipo, mensaje, respuesta}]` si hubo alguno durante ese comando. `dialogo <persona> aceptar|cancelar` decide
cómo se contesta el siguiente `confirm` (después vuelve a aceptar). Demonios abiertos antes: `cerrar` + `abrir` (la sesión se conserva).

(Los pasos del registro los hace la propia persona: así también se prueba el registro. El director solo pasa el código.)
Opcional, para que a esa persona le lleguen avisos push (se anotan en `push.log`, no salen de la compu):
`.venv/bin/python scripts/sim/dia.py suscribir ana@sim.example` (después de que haya entrado una vez).

## 3. Un día

1. El director dice la hora: `dia.py ahora`. (El reloj sigue corriendo en tiempo real desde donde lo dejaste, así que los límites de
   velocidad del chat, «hace 3 min», etc. se comportan normal. Mover la hora: `dia.py avanzar --horas 3`, `dia.py fijar 2026-12-30T18:00`.)
2. Cada persona (un agente) vive su día con `GUIA_PERSONA.md` y escribe su diario.
3. Actividades: quien no tiene reloj usa «Anotar caminata» / «Registrar» en la app. Para simular un reloj o el teléfono de otra persona:

```sh
.venv/bin/python scripts/sim/actividad.py ana@sim.example --km 5 --min 32 --tipo correr --hora 07:30
```

Usa el mismo camino que las apps nativas (`POST /api/app/codigo` + `entrar`, `POST /api/app/conexion`, `POST /api/app/actividades`,
docs/CONTRATO_APP.md §3) a la hora simulada (`--dia YYYY-MM-DD` para otro día).

## 4. Cerrar el día

```sh
.venv/bin/python scripts/sim/dia.py cerrar-dia
```

Avanza al día siguiente a las 07:00 locales, hora por hora, y en cada hora corre los trabajos que producción tiene programados (mismas
funciones que `web/cli.py`, contra la base de la simulación, con el reloj simulado): `limpiar-cuentas` (diario 10:00 UTC),
`notificar-semana` (jueves 16:00 UTC), `notificar-domingo` (cada hora del domingo y 00–06 UTC del lunes). Imprime qué corrió. No simula
`deploy.yml` (el tubo de Garmin, apagado), respaldos ni CI. Muchas cosas (llegadas, sellos, premios, festejos) la app las calcula al
abrirla o al guardar una actividad; por eso cada persona debe abrir la app cada día.

## 5. Mirar cómo va

```sh
.venv/bin/python scripts/sim/dia.py estado            # por cuenta: km de la semana, viaje, grupos, chat sin leer, sellos, premios, avisos push
.venv/bin/python scripts/sim/dia.py premios           # todo lo que la app puede dar, su regla, y el día simulado en que cada cuenta lo ganó
.venv/bin/python scripts/sim/dia.py premios --json    # igual, para procesarlo
```

`premios` contesta «muy rápido o muy lento»: cada fila es un premio de baile, mascota, sello de oro, sello de ruta (personal o `g:` de grupo)
o prenda; cada columna una cuenta; la celda dice el día (`MM-DD`) o `—`; `pendiente` = ya cumple la regla pero la app todavía no lo guarda.
Lo leen directo de la base con las funciones de la app, sin escribir nada. Los diarios están en `diario_<persona>.md`; las capturas en `capturas/`.

## 6. Terminar

```sh
node scripts/sim/telefono.js cerrar-todos
.venv/bin/python scripts/sim/servidor.py parar
```

## Qué no puede hacer una persona (límites)

- No usa la app nativa (GPS, Health Connect, jalar para actualizar, notificaciones del sistema): solo la web en un Chrome móvil simulado.
  Los avisos push se ven con `dia.py estado` / `push.log`, no en pantalla; el correo, en `correo.log`.
- `Date` del navegador sigue la hora simulada; los temporizadores y el service worker usan tiempo real. Una persona no ve «mañana» hasta
  que el director cierra el día.
- Los números que suben contando (km, porcentaje) tardan ~1 s: un `ver` justo después de guardar puede leer un valor a medias; pide `ver` otra vez.
- Chat con foto: `subir-foto` pone un archivo en el campo; el recorte lo hace la app. Sin cámara, sin mapa interactivo (arrastrar, acercar).
- Sin Garmin (tubo apagado), sin Google/Apple al entrar, sin pagos. Todo correo es del recorder.
- Para que las llegadas y avisos de grupo (que solo corren con cookies seguras, como en producción) funcionen, la simulación fuerza
  `cookie_segura=True` en su propia configuración; Chrome acepta esas cookies en `127.0.0.1`.

## Bots (grupos grandes sin abrir la app)

`bots.py crear bot01 bot02 ... [--nombre-base Corredor]` registra botNN@sim.example por HTTP real (código del correo grabado, «soy nuevo», perfil con aviso);
`bots.py unir <liga o token> bot01 ...` los mete a un grupo por `/grupos/unirse/<token>`. Sesión en `bot_<nombre>.json` de la corrida (si venció, vuelve a entrar).
Después, `actividad.py bot01@sim.example --km 8 --min 48` y `dia.py estado` funcionan. Un 429 = límite de entradas por IP: reinicia el servidor.
