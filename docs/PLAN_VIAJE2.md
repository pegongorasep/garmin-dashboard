# Tu viaje 2: escoger ruta y animaciones

Acordado con Pedro el 2026-11-29. Sigue a `PLAN_VIAJE.md` (V1–V6, publicado).

## Decisiones

**Escoger ruta**
- Una fila de botones pegada bajo el mapa, que se desliza de lado (reemplaza la lista de abajo).
- Tocar una ruta solo la **muestra** en el mapa, con sus datos debajo. Para empezar o cambiarse hay un botón aparte.
- Igual en el viaje de grupo; quien no administra puede mirar, sin botón. Altura fija.

**Animaciones**
- **Salida:** se desbloquea al inscribirse a la ruta (y se queda aunque cambies a otra). La línea se dibuja desde el inicio y aparecen los lugares.
- **Llegada:** se desbloquea al terminar. El corredor recorre la ruta, sale la escena del destino y cae el sello.
- Antes de desbloquearse están escondidas.
- Salen solas una vez por teléfono y se pueden repetir las veces que quieran: en el pasaporte y con un botón junto al mapa.
- Hueco del pasaporte: con candado (sin inscribirse) → «En camino», con salida (inscrito) → sello, con salida y llegada (terminada).
- Grupo: igual; cada miembro las ve una vez en su teléfono. Antes de ganar el sello se repiten desde el mapa del grupo.
- Las rutas ya empezadas o terminadas antes de esta versión salen desbloqueadas.
- Una escena propia por destino (14). Se pueden saltar; con movimiento reducido, quietas.

**Lugares de paso**
- En la llegada, al pasar por cada uno su punto brinca y aparece su nombre. Igual para todos.
- Cada lugar tiene un id fijo y un espacio para una escena propia (mientras no la tenga, la sencilla).
- **Desde ahora se guarda la fecha en que cada persona pasa por cada lugar**, sin mostrarla. En grupo, a quien aportó ≥ 1 km (como los sellos).
  Para lo anterior a esta versión, la fecha se calcula una vez con las corridas guardadas.

Reglas de siempre: Python decide qué está desbloqueado, el JS solo pinta, sin librerías, se pide solo al abrir Tu viaje.

## Fases
1. **V7. Selector** de rutas bajo el mapa (personal y grupo).
2. **V8. Servidor:** qué está desbloqueado, id de cada lugar, fechas de paso (migración, descarga y borrado de cuenta, cuentas de prueba).
3. **V9. Motor de animaciones:** salida, recorrido, lugares de paso, sello; repetir desde el mapa y el pasaporte; escena sencilla de respaldo.
4. **V10. Dos escenas de muestra** (Chichén Itzá y Kinderdijk). **Alto: Pedro las aprueba** (primero en una página de prueba).
5. **V11. Las otras 12 escenas.**
