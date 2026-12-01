# Plan: entrar sin falso error y fin del historial (aprobado 2026-12-01)

Caso real: una cuenta nueva (Garmin vacío) mandó dos veces su código (el segundo dio «código incorrecto» aunque ya había entrado) y esperó 12 meses vacíos.

## E1 · Entrar sin falso error
- `web/estaticos/un_envio.js`, cargado donde haga falta (bloque `scripts`, CSP sin scripts en línea): formularios con `data-un-envio`; el segundo submit se cancela y
  el botón queda `disabled` hasta que llegue la página siguiente. Se reactiva en `pageshow` (volver atrás) y a los 10 s (falló la red). No cambia la altura.
  Lo llevan el formulario del código (`_codigo.html`), el de `entrar.html`, el de `invitacion.html` y el de `liga.html`.
- `POST /entrar/codigo`: si `gastar_codigo` da None y hay sesión vigente cuya cuenta es la del correo del formulario (`auth.normalizar_correo`),
  303 al mismo destino que al entrar bien (`oauth.destino_login`, borra `COOKIE_VOLVER`), sin crear sesión nueva. Sin sesión o con otro correo: 400, como hoy.
- `POST /invitacion/{token}` no vigente: si hay sesión y el correo del formulario es el de esa cuenta, 303 a `/`. Si no, 400 como hoy.
- `GET /invitacion/{token}`: si ya se usó y la usó la cuenta con sesión (`Invitacion.usada_por`), 303 a `/`. Si no, como hoy.
- El código sigue siendo de un solo uso: nada cambia en `auth.gastar_codigo`.
- Pruebas: doble envío con sesión -> 303; sin sesión -> 400; otro correo -> 400; invitación usada por mí / por otra persona; CSRF igual.

## E2 · El historial termina cuando Garmin ya no tiene más
- `garmin_connect.py`: al bajar la lista se sabe si hay algo más viejo. `historial_fin` es verdadero solo si ninguna actividad de la lista cae en
  [`historial_desde` (sin él: cualquier fecha), inicio del bloque) y tampoco ninguna corrida de `pull_historial` (segunda confirmación).
  La lista viene de la más nueva a la más vieja: la primera más vieja que el bloque ya está en lo paginado. Solo con `--actividades-hasta`. Un mes vacío con
  actividades anteriores dentro del año NO es fin. Se escribe en `data/meta.json` (`historial_fin`), siempre (false si no aplica).
- `scripts/subir.py`: si `meta.json` trae `historial_fin` verdadero, manda la cabecera `X-Historial-Fin: 1` en la subida. El paquete NO cambia (una web vieja ignora la cabecera).
  Nunca lanza por esto.
- Web: `tubo.subida` lee la cabecera (solo «1»), `_cerrar_sinc(..., fin)` -> `sincronizar.terminar(..., fin=False)`: con `ok`, tipo `historial` y `sinc.hasta`,
  `historial_hasta = None`, `historial_pendiente = False` (no se pide el siguiente mes). En otros tipos se ignora.
- Franja: la sincronización que cerró el historial antes del mes 12 se ve al 100 % y con el mismo texto que el último mes hoy; no «mes 1 de 12» ni estado
  «esperando» ni «Falta tu historial». Igual en `/admin` y en Hoy (`meses` None). Se decide en Python (la persona ya no tiene historial pendiente).
  La barra que iba en vivo debe saltar a 100 % sin recargar (revisar `site/franja.js`; cambiarla solo si hace falta).
- Compatibilidad: motor viejo con web nueva (sin cabecera) = como hoy; motor nuevo con web vieja = como hoy. Configs y `meta.json` viejos sin la clave: como hoy.
- Pruebas: cuenta vacía, 3 actividades este mes, 3 meses, hueco de un mes con algo más viejo (sigue), actividad de hace 3 años solamente (fin),
  más de 100 actividades (páginas), cabecera ausente o rara, tipo normal con cabecera, texto y porcentaje de `/api/sync` al cerrar, no se dispara el siguiente mes.
- Publicar: primero la web; luego mover `stable`.
