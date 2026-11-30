# Tu viaje 2: escoger ruta y animaciones

Acordado con Pedro el 2026-11-29. Sigue a `PLAN_VIAJE.md` (V1–V6, publicado).

## Decisiones

**Escoger ruta**
- Una fila de botones pegada bajo el mapa, que se desliza de lado (reemplaza la lista de abajo).
- Tocar una ruta solo la **muestra** en el mapa, con sus datos debajo. Para empezar o cambiarse hay un botón aparte.
- Igual en el viaje de grupo; quien no administra puede mirar, sin botón. Altura fija.

**Animaciones: dos cosas separadas**
- **En el mapa solo se mueve el monito** (un corredor): al abrir el mapa con km nuevos avanza desde donde se vio la última vez (por teléfono) hasta donde va. Sin escenas.
  - Es el «cabezón» de la muestra, con la foto de perfil como cara; sin foto, una cabeza de color con banda. En las escenas sale el mismo.
  - Muestra aprobada por Pedro (código en `docs/muestras/viaje2_pagina.html`, opción `cabezon`). La rodilla se dobla al llevar la pierna adelante.
  - Pendiente de decidir: qué corredor sale en el mapa de grupo (propuesta: pelotón con las fotos de quienes han aportado km).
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
3. **V9. Motor de animaciones:** monito en el mapa y lugares de paso; reproductor de escenas (salida, llegada, sello); repetir desde el mapa y el pasaporte; escenas sencillas de respaldo.
4. **V10. Escenas de muestra** (salida de Mérida y llegada a Chichén Itzá, primero en una página de prueba). **Alto: Pedro las aprueba.**
5. **V11. Las demás escenas:** salida de La Haya y las otras 13 llegadas.
