# Plan: Aprende nuevo + Ajustes › Mis zonas

Estado: aprobado por Pedro el 2026-11-29. Reemplaza el contenido de `PLAN_APRENDE.md`. El mapa va aparte (`PLAN_VIAJE.md`).
Regla de fondo: módulos aislados; nada de esto entra al motor de planes. Un commit por fase. Sin medallas, niveles, puntos ni quizzes.

## Decisiones

**Mis zonas** (`/ajustes/zonas`, y `/a/<id>/ajustes/zonas` para el coach que puede editar). Una sola entrada.
- Garmin siempre gana: si hay `zonas_garmin`, la página es de solo lectura (tabla de zonas, de dónde salen) más la guía para configurarlas en Garmin.
- Sin zonas de Garmin: tres métodos. **Por edad** (por defecto: 220 − edad, % de la máxima), **Reserva** (Karvonen: FC máxima y de reposo) y **Ya sé mis zonas** (los 5 pisos y la máxima). Vista previa en vivo; la cuenta la hace Python (`GET /ajustes/zonas/previa`), el JS solo pinta.
- Lo guardado a mano se conserva aunque después llegue Garmin; si Garmin se va, vuelve a usarse.
- Los lpm en las sesiones del plan salen con Garmin, Reserva o Ya sé mis zonas; con Por edad no (es una estimación gruesa), solo las zonas.
- `perfil.edad` y `perfil.fc_max` se editan aquí. Clave nueva `perfil.zonas: {metodo: edad|reserva|manual, fc_reposo, fc_max, pisos: [5]}`, toda opcional.
- Sin la clave: igual que hoy, salvo quien no tiene Garmin conectado y sí edad, que pasa a Por edad.
- Validación: edad 10–99; máxima 120–230; reposo 30–110 y menor que la máxima; pisos crecientes y bajo la máxima.
- Quien no tiene `Ajustes`: al guardar se crean con `crudo_desde_respuestas` y `usuario.sin_plan = True` (nunca debe aparecer el plan de ejemplo). `plan_nuevo` sigue pidiendo la edad si no la conoce.
- Se guarda con `cambios.aplicar_cambio` (historial y deshacer).

**Aprende**
- 6 temas plegables y 21 lecturas. Al abrir solo está desplegado «Empieza aquí», o el tema donde se quedó la persona.
- Lectura: 300–400 palabras, un dibujo (`svg` propio, colores por variables), puntos clave, «En tu plan», «Mito», «Siguiente lectura» y fuentes. Una interactiva lleva su JS en `web/estaticos/` (CSP: nada en línea) y funciona sin JS como texto.
- Una lectura = un archivo `aprende/es/<slug>.yaml` + su renglón en `aprende/temas.yaml` (orden y tema). Quitar = borrar ambos. Los slugs viejos redirigen (`reemplaza:`).
- Leída/no leída se guarda en la base: tabla `lecturas (usuario_id, articulo, leida)`, única por persona y artículo. Botón «Ya lo leí» que se puede deshacer. Barra por tema y total. Es privado: ni coach ni grupo.
- «Nueva» (`publicado` de hace 30 días o menos, posterior a la creación de la cuenta y sin leer) y «Actualizada» (`actualizado` posterior a cuando la leyó).
- Errores actuales que se corrigen: zonas como % de la máxima a secas, «dile a la app que algo duele», escalera «sube si salió bien» y la regla de volumen. Todo debe coincidir con `INVESTIGACION_PLANES.md` y con lo que el motor v6 hace de verdad.
- Pogos: solo en lecturas, calentamiento ANTES de correr, 2–3 tandas de 30–60 s; nunca en el motor.
- «¿Por qué?»: ligas discretas desde la app a su lectura. Inglés al final, con el español ya aprobado.

| Tema | Lecturas (★ interactiva, animada o importante) |
|---|---|
| Empieza aquí | ★ Si nunca has corrido · Correr y caminar no es trampa · Por qué ir tan despacio · Dolor normal o de parar |
| Tus zonas | Qué son y de dónde salen las tuyas · ★ Configura tus zonas en Garmin (Importante) · ★ Calcula las tuyas · ★ Cuándo no creerle al reloj |
| Cómo se arma tu plan | ★ 80/20 · La semana · Cuánto sube cada semana y por qué · ★ Tu corazón va más rápido que tus tendones · La salida larga |
| Ir más rápido | ★ VO2 máx e intervalos · Tempo, intervalos y cuestas |
| Cuidarte | El semáforo · ★ Fuerza para no lastimarte · Correr y pesas · ★ Correr con calor |
| Tu carrera | La semana antes · ★ El día de la carrera |

## Fases
- **Z1. Motor.** `dashboard/metricas/zonas.py`: `zonas_de_perfil(perfil)` pura; `ajustes.normalizar_config` valida la clave; `build.py` elige Garmin > perfil > lo de hoy y `zonas_origen` ∈ garmin|edad|reserva|manual|calculadas. Pruebas, incluida config vieja.
- **Z2. Página.** `web/zonas_web.py`, plantilla, vista previa, entrada en Ajustes, textos es/en. Los avisos «configura tus zonas» y los textos que hablan de zonas apuntan aquí.
- **A1. Estructura.** `temas.yaml`, formato nuevo (los 11 viejos caben en él y se acomodan en su tema), índice plegable, tabla `lecturas` (migración, descarga y borrado de cuenta, cuentas de prueba), «Ya lo leí», barras. Corrige ya los errores de los 11 viejos.
- **A2. Tres de muestra:** «Qué son y de dónde salen las tuyas» (muestra tus zonas reales), «Tu corazón va más rápido que tus tendones» (línea de tiempo interactiva) y «Si nunca has corrido». **Alto: Pedro las lee y da su visto bueno antes de A3.**
- **A3–A6.** El resto, por temas: A3 Empieza aquí; A4 Tus zonas (pasos verificados en la ayuda oficial de Garmin; recomendar % de reserva); A5 Cómo se arma tu plan + Ir más rápido; A6 Cuidarte + Tu carrera. Ahí se borran los viejos.
- **A7.** «¿Por qué?». **A8.** Inglés.
