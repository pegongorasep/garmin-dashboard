# Plan: la corrida cae en la sesión que hiciste (2026-12-01)

Caso de Pedro: semana con fáciles de 20 y 25 min y larga de 50. Corrió 27 min y la app la puso en la de 20 (la primera
de la lista), aunque hizo la de 25.

## Requisitos acordados

- **Fáciles con autodetección** (`metricas/semana.assign_sessions`): cada corrida que no es larga ni calidad, en orden
  cronológico, va a la sesión fácil pendiente **más larga que alcanzó** (minutos + 2 ≥ minutos de la sesión;
  tolerancia `tolerancia_facil_min: 2` en `defaults.yaml`). Si no alcanza ninguna más larga, a la primera pendiente
  (como hoy). Empate de minutos: la primera del orden.
- Larga y calidad no cambian (la larga: la corrida más larga con ≥ 70 %; la calidad: ≥ 50 % de sus minutos rápidos en Z3+).
- **Corridas a mano: «¿Qué sesión fue?»** en el formulario de actividad (solo tipo correr). Opciones: «Que la app decida»
  (por omisión) y las sesiones de la semana del plan de esa fecha que alcanzó con la misma tolerancia (incluye calidad y
  larga). Lo elegido manda sobre la autodetección; si esa sesión ya no existe (plan cambiado) o ya la tomó otra corrida
  elegida, decide la app.
- Se guarda en `actividades_manuales.sesion` (texto, nulo = la app decide; migración nueva). Entra al motor como
  `sesion_elegida` de la actividad; nunca sale en `data.json`. Descarga de mis datos la incluye.
- Cambia el acomodo de semanas pasadas de todos; el total de hechas casi siempre sale igual.

## Fases (un commit cada una)

### S1 · Motor: fáciles por minutos
- `assign_sessions` con la regla de arriba + `tolerancia_facil_min` en `defaults.yaml`/`normalizar_config`.
- Pruebas: 27 → 25; 23 → 25; 22 → 20; 20 → 20; dos corridas que pelean; con larga y calidad igual que antes.

### S2 · A mano: elegir la sesión
- Migración + columna; `manual.py` valida y la pasa como `sesion_elegida`; `week_runs` la lleva; `assign_sessions` la
  respeta primero.
- Formulario (`actividad_web.py` + plantilla): el selector con las opciones que calcula Python para esa fecha; textos es/en.
- Pruebas de formulario, de motor y de privacidad (no sale en data.json).
