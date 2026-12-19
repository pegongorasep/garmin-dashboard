# Fuentes de datos: requisitos (en diseño, 2026-12-19)

Meta: que cualquier reloj alimente la app (Apple Watch, Samsung, Pixel, Garmin...) sin el setup del repo-tubo, y
preparar el terreno para una suscripción futura (lo que se cobra es lo social: monitos, viajes, bailes).

## Decisiones

1. **Dos preguntas separadas.** Qué quiere ver la persona (Viajes / Viajes + Entreno: ya existe, `ui.entreno`) y qué
   datos tenemos (automático). No hay «versión Garmin» y «versión sin Garmin».
2. **Lo que necesita frecuencia cardiaca sale solo si la corrida trajo FC** (tarjeta de zonas y carga). La
   recuperación (HRV, sueño) queda solo para Garmin; no es prioridad.
3. **Fuentes:** Salud de Apple (app de iPhone), Health Connect (app de Android), botón ▶ (GPS del teléfono) y Garmin
   directo (el repo-tubo, como opción avanzada; no se quita). Strava no (sus reglas no dejan mostrar datos al grupo).
4. **Interfaz genérica:** un adaptador por fuente convierte a una **corrida estándar**. Salud y Health Connect se
   convierten en el teléfono (solo él puede leerlos); Garmin en el servidor. El servidor solo recibe y valida el
   formato estándar.

   | Campo | Obligatorio |
   |---|---|
   | inicio (fecha/hora + zona horaria), duración, distancia, tipo (correr/caminar) | sí |
   | fuente + id en la fuente (reenvíos idempotentes) | sí |
   | FC por segundo, FC promedio/máxima, minutos por zona del reloj | no |

5. **Duplicados:** dos corridas que se enciman más de la mitad del tiempo son la misma; se queda la que trae FC; si
   ambas traen, gana Garmin.
6. **Zonas.** Las sesiones del plan dicen solo «Zona N» (+ cómo se siente); cada quien mira las zonas de su reloj.
   Para calcular minutos por zona:
   - Máxima: la que escriba la persona > la de Garmin > estimada por edad (Tanaka: 208 − 0.7 × edad).
   - Reposo: la que escriba > promedio de 7 días de la fuente.
   - Con máxima y reposo: Karvonen; solo máxima: % de la máxima.
   - Si una corrida muestra una máxima claramente mayor (≥ +3, sostenida unos segundos), letrerito una sola vez por
     valor: «Usar 192» / «No».
   - Si la fuente trae zonas configuradas (hoy solo Garmin), se usan esas.
7. **Registro:** año de nacimiento, FC máxima y FC en reposo, opcionales con «Saltar». Sin edad ni máxima, la tarjeta
   de zonas pide el año de nacimiento. El año nunca sale en un `data.json`.
8. **Código aparte:** `web/sources/` (adaptadores, formato estándar, duplicados, zonas), `sources/` en Android y un
   módulo propio en iOS (`AhiCore`).
9. **Cobro (futuro, por pensar):** qué queda gratis, meses de prueba, precio (~1 USD/mes) vs comisiones de Apple/Google.

## Experimentos antes del plan

| # | Qué | Responde |
|---|---|---|
| E1 | Pantalla de prueba (solo build debug) en el Pixel de Pedro que lee Health Connect | ¿Llegan las corridas de Garmin? ¿Con qué datos (distancia, FC por segundo, reposo)? ¿Cuánto tardan? |
| E2 | Igual, con alguien con Galaxy Watch | ¿FC completa o cortada? |
| E3 | Despertar en segundo plano al haber corrida nueva (Android) | ¿Llega sin abrir la app? |
| E4 | Salud con Apple Watch real (requiere la cuenta de Apple pagada) | Datos, retraso, iPhone bloqueado |

### Resultado E1 (2026-12-19, Pixel 9 de Pedro, Garmin → Health Connect)

- Llegan todas las sesiones (correr, HIIT, fuerza) con tipo; sin título (sin nombres: bien para privacidad).
- Distancia, duración, FC promedio y máxima **idénticas** a las del tubo de Garmin (7088 m, 149/158 el 18-dic).
- FC: ~1 lectura cada 12 s (260 en 55 min), hueco máximo 14–33 s. Alcanza para minutos por zona; no es por segundo.
- FC en reposo diaria: sí. Ruta: no (Garmin no la escribe; no la necesitamos).
- Al conectar, Garmin rellenó solo ~5 días hacia atrás: el historial de alguien nuevo depende de la fuente.
- Retraso real (E1b): Garmin escribe ~23 s después de sincronizar.

### Resultado E3 y Pixel Watch (2026-12-19)

- Revisión automática cada ~15 min (WorkManager) con permiso de segundo plano: **funciona sin abrir la app**. El
  permiso de segundo plano no lo dio el diálogo; Pedro lo activó a mano en Health Connect (la app debe guiarlo).
- Changes API trae altas, reescrituras y **borrados** (la corrida borrada en Garmin llegó como `deleted`).
- Pixel Watch (Google Health, `com.fitbit.FitbitMobile`): al principio no escribía ejercicios en Health Connect
  (falla conocida desde abril 2026). Se arregló quitando permisos a Google Health, forzar detención, borrar caché y
  reconectar; entonces escribió hasta la corrida vieja de las 12:58 (detectada 17 min después) y una nueva (4 min).
  La app debe traer una ayuda «¿No aparecen tus entrenos?» con esos pasos (y para Samsung: dar todos los permisos).
