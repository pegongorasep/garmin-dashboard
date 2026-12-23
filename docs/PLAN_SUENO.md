# Plan: sueño y HRV desde el celular, y soltar el tubo solo (2026-12-22)

Pedido por Pedro el 2026-12-22. El sueño y el HRV llegan por Apple Salud (iPhone) y Health Connect (Android), ya sin tubo.
Probadores: Dani (Apple Watch) y Pedro (Garmin en Android). Primero se ve qué llega de verdad (diagnóstico), ya con todo construido.

## Decisiones

1. **Las apps no deciden nada**: mandan intervalos de sueño y muestras de HRV de una ventana; **Python arma las noches**.
2. **Permisos flexibles**: al conectar se pide todo (se recomienda todo), pero se trabaja con lo que haya. Cada tipo de permiso
   se sincroniza por separado; que falte uno nunca apaga los demás. En «Conecta tu reloj» cada grupo (entrenamientos, pulso,
   sueño, HRV) muestra si está dado y, si no, un botón para darlo después.
3. **Qué se muestra**: una tarjeta chica «Anoche» en Hoy: horas dormidas y HRV. Sin barras de etapas (las etapas se guardan,
   no se pintan). El HRV sale con un rango propio (bajo / normal / alto, contra tus últimas 4 semanas); con menos de 7 noches
   sale solo el número y cuántas noches faltan. Las horas se comparan con tu promedio. Sin calificación inventada.
4. El HRV de Apple (SDNN) y el de Android (RMSSD) no se mezclan: el rango se calcula solo con noches del mismo tipo.
5. El sueño nunca sale a grupos ni a otras personas.
6. **Tubo**: cuando llega una subida buena desde el celular de alguien que todavía tiene el tubo conectado, la web lo
   desconecta sola, intenta apagar el workflow de su repo y le deja un aviso con los pasos para borrar su copia de GitHub.

## Contrato nuevo (apps -> web)

`POST /api/app/sueno` — misma sesión, header `X-Ahi-Conexion`, límites y errores que `POST /api/app/actividades`.

```json
{"fuente": "hc" | "apple",
 "zona": "America/Merida",
 "desde": "2026-12-19T18:00:00Z",
 "sueno": [["ligero", 1766440000, 1766441800, "com.apple.health.XXXX"], ...],
 "vfc":   [[1766445000, 48.2], ...],
 "vfc_tipo": "sdnn" | "rmssd"}
```

- `desde`: inicio de la ventana que la app leyó completa (instante ISO). La app manda **todo** lo que hay de `desde` a ahora,
  cada vez (sin anclas): la primera vez tras tener el permiso, 30 días; después, 3 días. Reenviar lo mismo no cambia nada.
- `sueno`: `[tipo, inicio, fin, app]` con segundos epoch; `tipo` en `cama | despierto | ligero | profundo | rem | dormido`
  (`dormido` = dormido sin etapa). `app` = paquete o bundle de quien lo escribió (máx. 80 caracteres). Máx. 6000 intervalos.
  Apple: `inBed`→cama, `awake`→despierto, `asleepCore`→ligero, `asleepDeep`→profundo, `asleepREM`→rem, `asleepUnspecified`→dormido.
  Health Connect: `LIGHT`→ligero, `DEEP`→profundo, `REM`→rem, `AWAKE`/`AWAKE_IN_BED`/`OUT_OF_BED`→despierto, `SLEEPING`/`UNKNOWN`→dormido;
  una sesión sin etapas = un intervalo `dormido` de toda la sesión.
- `vfc`: `[instante epoch, milisegundos]`, máx. 6000. Sin permiso de uno de los dos, su lista va vacía (o no se manda).
- Respuesta: `{"noches": n}` (noches guardadas o actualizadas). 422 `{error: código}` si algo no es válido.

Reglas de Python (`dashboard/metricas/noches.py`, puro):
- Un intervalo pertenece a la noche de la fecha local (zona `zona`) de `inicio + 6 h`, y solo si empieza entre las 18:00 y las
  12:00 (lo demás son siestas: se ignoran).
- Por noche se usa **una sola app**: la que más tiempo dormido tiene (evita contar doble reloj + teléfono).
- `dormido_s` = ligero + profundo + rem + dormido. Las etapas quedan en `None` si esa app no mandó etapas.
- Solo se recalculan las noches cuya ventana completa (18:00 del día anterior a 12:00) empieza en o después de `desde`.
- HRV de la noche = promedio de las muestras entre el primer y el último intervalo dormido de esa noche; sin sueño esa noche,
  las muestras entre 22:00 y 08:00. Sin muestras = sin HRV.
- Rango del HRV: con al menos 7 noches del mismo `vfc_tipo` en las 28 anteriores (sin contar la de hoy): media ± 1 desviación
  = normal; debajo = bajo; arriba = alto.

## Fases (un commit cada una; Sonnet ejecuta, Fable revisa y publica)

- **S1 web: guardar** — tabla `noches`, `POST /api/app/sueno`, `noches.py`, entrada al motor (`calculo.datos_de`), descarga y
  borrado de cuenta, `ahi-cli sueno-reciente`, CONTRATO_APP, texto de privacidad.
- **S2 web: mostrar** — `anoche` en `data.json` y la tarjeta «Anoche» en Hoy.
- **S3 web: tubo** — desconexión automática, aviso y página con los pasos.
- **S4 iOS** — permisos de sueño y HRV, envío por ventana, filas de permiso en «Conecta tu reloj», diagnóstico.
- **S5 Android** — lo mismo con Health Connect.
- Después: publicar web, iOS a TestFlight (Dani), Android a la prueba cerrada y al Pixel de Pedro, leer el diagnóstico.

Pendiente de Pedro: declarar sueño y HRV en la declaración de salud de Play Console; al mandar iOS a revisión, revisar las etiquetas de privacidad.
