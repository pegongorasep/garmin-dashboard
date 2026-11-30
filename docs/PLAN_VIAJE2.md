# Tu viaje 2: escoger ruta y animaciones

Acordado con Pedro el 2026-11-29. Sigue a `PLAN_VIAJE.md` (V1–V6, publicado).

## Decisiones

**Escoger ruta**
- Una fila de botones pegada bajo el mapa, que se desliza de lado (reemplaza la lista de abajo).
- Tocar una ruta solo la **muestra** en el mapa, con sus datos debajo. Para empezar o cambiarse hay un botón aparte.
- Igual en el viaje de grupo; quien no administra puede mirar, sin botón. Altura fija.

**Con una ruta en curso** (V8b; cambia lo anterior)
- Solo se ve tu ruta: sin la fila de rutas ni «Ver todo».
- Tres puntitos (⋯) discretos en una esquina, debajo del mapa, con una sola opción: **Abandonar ruta**. Pide confirmación y aclara que los km se guardan.
- **V8c (cambia lo de V8b):** al confirmar, el viaje queda de verdad **sin ruta**, como al principio: se escoge país y ruta. No hay «Seguir con mi ruta»; volver es escoger la misma.
- Los km de cada ruta se guardan (al volver se sigue donde se iba). Lo que se corre sin ruta no cuenta para ninguna.
- Grupo: igual; los puntitos solo los ve quien administra.

**Animaciones: dos cosas separadas**
- **En el mapa solo se mueve el monito** (un corredor): al abrir el mapa con km nuevos avanza desde donde se vio la última vez (por teléfono) hasta donde va. Sin escenas.
  - Es el «cabezón» de la muestra, con la foto de perfil como cara; sin foto, una cabeza de color con banda. En las escenas sale el mismo.
  - Muestra aprobada por Pedro (código en `docs/muestras/viaje2_pagina.html`, opción `cabezon`). La rodilla se dobla al llevar la pierna adelante.
  - Cuando el corredor está encima de un lugar (sobre todo al salir), el dibujo del lugar se aparta: hoy asoma detrás del pin como un cuadro gris.
- **Grupo: pelotón de cabezones.** Máximo 3 en el mapa y 5 en las escenas, con «+N» por el resto.
  - Tú siempre sales si has aportado ≥ 1 km; los demás lugares, quienes más km llevan. Corren parejos, sin primero ni último (sin clasificación).
  - En la salida con 0 km: tú y otros miembros que comparten, en orden alfabético.
  - El aro de cada cabeza usa el color de su tramo en el mapa; sin foto, la cabeza va de ese color. Quien salió o pausó lo que comparte no aparece.
- **Escenas del lugar, sin mapa**, con el ambiente y la arquitectura del lugar:
  - **Salida:** al inscribirse a la ruta. Una por ciudad de salida (Mérida, La Haya); el letrero dice el destino de la ruta. Se queda aunque cambies a otra.
  - **Llegada:** al terminar. Una por destino (14); aparece el corredor y al final cae el sello. El día que se completa, el monito llega a la meta en el mapa y luego se abre la escena.
- Antes de desbloquearse están escondidas.
- Salen solas una vez por teléfono y se pueden repetir las veces que quieran: en el pasaporte y con un botón junto al mapa.
- Hueco del pasaporte: con candado (sin inscribirse) → «En camino», con salida (inscrito) → sello, con salida y llegada (terminada).
- Grupo: igual; cada miembro las ve una vez en su teléfono. Antes de ganar el sello se repiten desde el mapa del grupo.
- Las rutas ya empezadas o terminadas antes de esta versión salen desbloqueadas.
- Se pueden saltar; con movimiento reducido, quietas.

**Lugares de paso**
- En el mapa, cuando el monito pasa por uno, su punto brinca y aparece su nombre. Igual para todos.
- Cada lugar tiene un id fijo y un espacio para una escena propia (mientras no la tenga, la sencilla).
- **Desde ahora se guarda la fecha en que cada persona pasa por cada lugar**, sin mostrarla. En grupo, a quien aportó ≥ 1 km (como los sellos).
  Para lo anterior a esta versión, la fecha se calcula una vez con las corridas guardadas.

Reglas de siempre: Python decide qué está desbloqueado, el JS solo pinta, sin librerías, se pide solo al abrir Tu viaje.

## Fases
1. **V7. Selector** de rutas bajo el mapa (personal y grupo).
2. **V8. Servidor:** qué está desbloqueado, id de cada lugar, fechas de paso (migración, descarga y borrado de cuenta, cuentas de prueba).
   - **V8b.** Con ruta en curso: solo tu ruta y «Abandonar ruta» en ⋯.
   - **V8c.** Abandonar deja el viaje sin ruta (país y ruta a escoger).
3. **V9. Motor de animaciones** (V9a corredor en el mapa, publicado; V9b reproductor de escenas): corredor cabezón (y pelotón de grupo) en el mapa y lugares de paso; reproductor de escenas (salida, llegada, sello); repetir desde el mapa y el pasaporte; escenas sencillas de respaldo. V9c (pasaporte, 2026-11-29): abre en los sellos ganados, en orden; «Ver todos los sellos» lleva a las hojas por país con candado / en camino.
4. **V10. Escenas de muestra** (salida de Mérida y llegada a Chichén Itzá, primero en una página de prueba). **Alto: Pedro las aprueba.**
5. **V11. Las demás escenas:** salida de La Haya y las otras 13 llegadas.
