# Plan: tarjeta «Sueño y recuperación» en Entreno (2026-12-23)

Pedido por Pedro el 2026-12-23. Hoy el sueño está escondido y es muy general: la tarjeta «Anoche» de Hoy desaparece
si no llegó la noche de hoy (aunque haya noches anteriores), y el historial vive en Progreso › Cuerpo › Recuperación,
que nadie encuentra. Muestra para aprobar antes de construir: `docs/muestras/sueno_tarjeta.html`.

## Decisiones (acordadas con Pedro)

1. **Dónde**: primera tarjeta de **Entreno › Semana**, cerrada por defecto. Sale siempre que haya alguna noche guardada.
2. **Se quita** la tarjeta «Anoche» de Hoy y la tarjeta «Recuperación» de Progreso › Cuerpo: todo queda en la tarjeta nueva.
3. **Qué noche muestra**: la de hoy; si no llegó, la última que exista hasta 3 noches atrás, diciendo de cuándo es
   («Tu última noche con dato: lun 21 dic»). Más vieja que eso: el aviso que ya existe («Hace N noches que no llega tu sueño»).
   La fecha de una noche es la mañana en que termina (como ya se guarda en `noches.fecha`).
4. **Cerrada**: un renglón por dato que sí haya, con su estado y su raya: sueño, HRV, FC en reposo.
   **La raya** (aprobada por Pedro en la muestra): horizontal, gruesa, tres zonas iguales (bajo, normal, alto) y una marca
   vertical donde cayó la noche. Normal en verde; la zona que avisa en ámbar; la otra, que es buena (dormir de más, FC en reposo baja), en un color
   «bueno» propio (azul), nunca ámbar ni gris. La marca y la etiqueta toman el color de la zona donde cae. Abierta, la raya lleva debajo «bajo · normal · alto» y los dos números del rango.
5. **Abierta**:
   - Horas dormidas en grande y barra de etapas (profundo, ligero, REM, despierto) con minutos.
   - «Contra tu rango normal»: sueño, profundo, REM, despierto, FC en reposo y HRV; cada uno con su valor, bajo / normal /
     alto y la raya con su escala.
   - Historial: gráfica de altura fija con selector de dato y de periodo (4 semanas, 12 semanas, 1 año; en 1 año cada
     punto es el promedio de la semana). Franja del rango normal. Los días sin dato son huecos, nunca ceros.
   - Noche por noche: 7 renglones, «Ver 4 semanas» expande a 28.
6. **Lo que no hay, no sale**: sin HRV (Garmin por Health Connect) no hay renglón ni pestaña de HRV. Sin etapas, sin barra.
7. **Rango normal** (por dato, lo decide Python): las 28 noches anteriores con dato, sin contar la que se muestra; mínimo
   7 noches, y antes de eso se dice cuántas faltan.
   - Sueño: promedio ± 45 min (regla actual).
   - HRV: como hoy (rango de Garmin si viene; del celular, media ± 1 desviación, sin mezclar SDNN con RMSSD).
   - Profundo, REM, despierto, FC en reposo: media ± 1 desviación, con un ancho mínimo (10, 10, 5 min y 2 lpm).
   - Qué lado es el que avisa (ámbar): bajo en sueño, profundo, REM y HRV; alto en despierto y FC en reposo. El otro
     lado es el bueno y sale en su color (`good` en el contrato).
8. **Historial hasta 1 año** en el `data.json`. La base ya guarda todo; el costo es solo el tamaño del `data.json`
   (unas 365 filas compactas, del orden de 15 KB). Si pesa, se baja a 12 semanas sin cambiar el diseño.
9. **Sin calificación inventada** de calidad de sueño. Sin hora de dormir ni de despertar (no se guarda; pediría cambiar
   las dos apps y la base): fuera de esta versión.
10. **Privado**: el sueño nunca sale a grupos ni al coach (igual que `anoche` hoy en `web/calculo.py`).

## Qué se toca

- `dashboard/construir/` (módulo nuevo, puro): arma la clave nueva de `data.json` con la noche a mostrar, los renglones
  con valor, estado, posición y rango, y el historial compacto. Reemplaza a `construir/anoche.py`. Clave nueva en
  `CLAVES` de `dashboard/validar.py`, con valor por defecto `None`; el sitio tolera que falte.
- Las etapas de las noches del celular hoy se guardan pero no entran al cálculo: `web/calculo.py` las pasa al motor.
  Las noches de Garmin (tubo) conservan prioridad en su fecha, con las etapas que traigan.
- `web/watch_warnings.py`: el aviso de permiso y el de «hace N noches» pasan a la tarjeta nueva.
- `site/`: componente en `componentes.js`/`.css`, tarjeta en la vista de Semana, se quitan `tarjetaAnoche` de Hoy y
  `tarjetaRecuperacion` de Progreso. Colores de etapas como tokens nuevos (generador de `tokens.css`). Textos en
  `i18n/es.yaml` y `en.yaml` (se borran los que queden sin uso). `VERSION` de `site/sw.js`.
- **Altura fija**: cambiar de dato o de periodo no mueve nada; solo abrir/cerrar la tarjeta y «Ver 4 semanas» cambian altura.
- No cambia: apps nativas, contrato app ↔ web, base (sin migración), archivos de `stable`.

## Fases (un commit por fase)

1. **Motor**: módulo nuevo con sus pruebas (noche de hoy, noche atrasada, más de 3 noches, menos de 7 noches, sin HRV,
   sin etapas, huecos, tipos de HRV sin mezclar) y la clave en `validar.py`; `web/calculo.py` pasa etapas y la esconde al coach.
2. **Sitio**: componente y tarjeta en Semana, quitar las dos tarjetas viejas, textos, tokens, `sw.js`,
   `tests/test_pantallas_node.py` y `test_js_estilo.py`.
3. **Revisión y despliegue**: suite completa, `web.yml`, revisar en producción con la cuenta de Pedro (solo mirar).

Pedro aprobó la muestra el 2026-12-23 (cerrada con tres renglones).

## Segunda vuelta (2026-12-23, tras verla Pedro en producción)

La primera versión le quedó muy grande y sin los números del rango a la vista. Muestra nueva aprobada (mismo archivo). Cambia así:

1. **Cerrada: un solo renglón**, sin título: cuándo («Anoche» o «lun 21 dic»), y sueño, HRV y FC en reposo, cada uno con
   su valor corto y un puntito de estado (verde normal, ámbar avisa, azul bueno, gris sin rango). Flecha para expandir.
2. **Expandida** (ahí mismo): barra de etapas con su leyenda; sueño, HRV y FC en reposo con su raya y debajo el texto
   «Tu normal: X a Y» (o cuántas noches faltan); botón «Ver detalle e historial». Profundo, REM y despierto ya no salen aquí.
3. **Pantalla de detalle** (nueva, se entra por el botón; con regreso a Entreno): selector 30 días / 120 días; una tarjeta
   por dato (sueño, profundo, REM, despierto, FC en reposo, HRV) con valor, estado, «Tu normal: X a Y» y su gráfica de
   altura fija con la franja del rango y huecos; al final la lista noche por noche del periodo elegido.
4. **Motor**: `history.days` pasa de 84 a 120 días y se quita `history.weeks` (ya no hay periodo de 1 año). Lo demás del
   contrato no cambia.

## Tercera vuelta (2026-12-23, la vista de 120 días se veía muy apretada)

- Las pastillas son la **ventana** que se ve de un jalón: 7, 30 (por defecto) y 120 días. Cada gráfica se desplaza de lado
  hacia atrás: 60, 120 y 365 días respectivamente. Empieza en hoy; al cambiar de ventana vuelve a hoy.
- **Arrastrar mueve, tocar lee**: el globo sale al tocar un día y se queda al levantar el dedo.
- El eje y no se mueve y su escala es la misma en todo el alcance. Todas las gráficas se desplazan juntas.
- Puntos por día en 7 y 30; solo línea en 120. La franja verde (el rango de hoy) cubre todo el alcance.
- Motor: `history.days` pasa a 365 días.
