# Plan: mejoras tras la revisión del 2026-11-29

Estado: aprobado por Pedro el 2026-11-29 («Si»); R1 a R7 publicadas el 2026-11-29 (SW v111). Marcas: **[P]** decidido por Pedro, **[S]** detalle que fijó Claude (se puede cambiar).
Reglas: AGENTS.md (Python decide, i18n es/en, altura fija, CSP sin scripts en línea, `VERSION` del SW, lista blanca).
Un commit y un despliegue por fase. No se toca nada de `stable`.

## R1. Textos y detalles
- [P] En «Ajustar mi plan», «Descargar plan para el reloj» y las instrucciones de `reloj.py` solo las ve el admin (`es_admin` de quien mira).
- [S] Pestaña Plan: se quita la mención a `fc_max_correa_desde` (no hay dónde ponerla en la web). Queda «La FC máx sale del reloj».
- [S] Fechas legibles en eventos y en «Hoy es …» (nada de `2026-12-27`), en es y en.
- [S] «dashboard» pasa a «la app» en los textos que ve la persona (no en el aviso de privacidad).
- [S] Íconos del sistema en vez de emojis en viaje, enfermo y carrera; «Editar» de las sesiones con al menos 44 px de toque.

## R2. Progreso
- Volumen: una corrida sin desglose de trote y caminata (p. ej. anotada a mano) se pinta como «Corrida». Python manda esos minutos
  aparte; la barra, el texto al tocar y la tabla suman el total.
- [P] Se quita el cuadro de arriba «Ritmo a N lpm»; queda el de «Cómo vas mejorando». [S] En modo trote, el cuadro «% trote» se queda.

## R3. Velocidad
- `dashboard/i18n.idiomas()` se guarda en memoria (medido: cálculo de 73 a 34 ms, misma salida).
- Las rutas `async` que hacen red o trabajo pesado lo corren en un hilo, para no frenar a los demás: entrar e invitación (correo),
  sincronizar y comprobar (GitHub), liga por correo, subida y avance del tubo, plan nuevo, y las que guardan con `aplicar_cambio`.
- Prueba: con un correo lento, `/salud` responde de inmediato. [S] Revisar que el pool de 5 conexiones no se agote con peticiones a la vez.

## R4. Al salir se borra la copia
- [P] Al salir, al borrar la cuenta y cuando la sesión ya no vale, se borra el `data.json` que guardó el service worker.
  (`Clear-Site-Data: "cache"` no lo borra; no usar `"storage"`: quitaría la suscripción a notificaciones.)
- [P] Sin señal la app sigue como hoy (no se construye «pintar lo último visto»).

## R5. Notificaciones por cuenta
- [P] «Quiero notificaciones» se guarda en la cuenta (migración 0026) al encenderlas en cualquier dispositivo. Llegan a todos los
  dispositivos con la sesión abierta. [S] Tres estados: nunca elegido (Hoy invita, como ahora), encendidas, apagadas.
- [P] Al salir dejan de llegar a ese dispositivo. Al volver a entrar se reactivan solas si ahí ya se había dado permiso.
- Límite del navegador: en un dispositivo sin permiso, Hoy muestra «Actívalas en este dispositivo» (un toque). En iPhone sin instalar,
  [S] la tarjeta explica cómo agregar la app a inicio.
- [P] Un solo interruptor «Notificaciones», de la cuenta: reemplaza «Activar en este dispositivo» y «Desactivar aquí». Apagado no llega
  a ningún aparato; encendido llega a todos los que tengan sesión y permiso. No se puede silenciar uno solo. [S] No se borran las suscripciones al apagar:
  solo no se manda; así no se guarda nada por aparato. Apagadas, Hoy no invita a activarlas.
- [S] Las cuentas que hoy tienen una suscripción quedan marcadas como que sí quieren. Nunca para el coach viendo a su atleta.
- [S] Descarga y borrado de cuenta (`cuenta.py`) incluyen la preferencia.
- [S] El aviso de corrida agrega «sesión cumplida» cuando aplica (estaba en el plan N3 y no quedó).

## R6. Hoy
- [P] Orden: saludo, sesión de hoy, esta semana y días, otras corridas, carrera, semana pasada, una invitación.
- [P] Una sola invitación a la vez. [S] Primero los primeros pasos; al terminarlos o saltarlos, notificaciones.
- [S] Los avisos urgentes (Garmin rechazó la key, repetir semana, retomar) siguen arriba de la sesión.
- [S] Las sesiones no son por día: arriba va la siguiente pendiente de la semana, con las mismas etiquetas y recomendaciones de hoy
  (suave, descanso, «ya la hiciste hoy»). Solo si la semana está completa (o el plan en pausa) no hay tarjeta arriba y va directo la semana.
- [S] El «+ Registrar actividad» grande (sin Garmin) va bajo la sesión.
- [S] Sin plan: la semana sube arriba y las invitaciones quedan al final.
- Se enseñan capturas antes de publicar.

## R7. Plan
- [P] Un solo botón «Cambiar algo» arriba que despliega las opciones de hoy; el plan se ve de inmediato.
- Se enseñan capturas antes de publicar.

## Después de publicar
- [P] 2026-11-29: en Hoy y en Plan las sesiones llegan cerradas, también la de «Lo que sigue», y se abren a mano. En Plan la silueta
  se ve al abrir. [S] El aviso de hoy queda a la vista debajo de la fila.

## Cierre
`AGENTS.md` (última migración, `VERSION`), `docs/README.md`, `docs/DUDAS.md`. Probar en teléfono: salir y entrar con notificaciones.

## Fuera por ahora
- Recortar lo que se lee en cada recálculo (todo el historial; sin urgencia).
- Abrir sin señal.
