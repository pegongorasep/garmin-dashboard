# Simulación de uso: cómo volver a correrla

Para cuando Pedro diga algo como «corre simulaciones por 30 días con 5 personas y ve corrigiendo los hallazgos».
Aquí está el método, no los hallazgos. Se hizo tres veces el 2026-12-24 (165 días simulados, 12 personas, ocho tandas de arreglos).

## Qué es

Agentes Sonnet independientes usan la app real (servidor local, base SQLite nueva, reloj falso) como personas distintas,
cada uno en un teléfono simulado (Chrome sin ventana, 390×844). Un director (Fable/Opus, tú) mueve el calendario, lee los
reportes, verifica, manda a arreglar con otros agentes Sonnet, publica y vuelve a simular.

Herramientas: `scripts/sim/` (`README.md` explica cada comando, `GUIA_PERSONA.md` es lo que lee cada persona).

## Papeles

- **Director (tú)**: no usa la app como persona ni escribe los arreglos grandes. Planea, llama a cada persona, anota en la
  bitácora, mira capturas con sus propios ojos, revisa la base cuando algo suena raro, integra, corre la suite, publica.
  Arreglos chicos y claros sí los hace directo (prueba que falla primero).
- **Personas**: un agente Sonnet por persona, en segundo plano. Se crea una vez y se le vuelve a llamar con `SendMessage`
  para cada día (conserva su memoria de lo que ya vivió). Nunca lee código ni la base.
- **Arregladores**: un agente Sonnet por tanda, con `isolation: "worktree"`. Uno a la vez (dos a la vez chocan al integrar).

## Preparar una corrida

Todo desde la raíz del repo. La carpeta base vive en el scratchpad de la sesión (es temporal): fíjala siempre.

```sh
export SIM_BASE=<scratchpad de la sesión>/sim
export SIM_RUN=corrida4
.venv/bin/python scripts/sim/servidor.py iniciar --nuevo --run $SIM_RUN      # lunes 2026-12-28 08:00, puerto 8031
```

En la carpeta de la corrida (`$SIM_BASE/$SIM_RUN/`):

1. `REGLAS.md`: copia de `scripts/sim/REGLAS_PERSONA.md` con `<BASE>`, `<CORRIDA>` y `<CARPETA>` cambiados.
2. `whatsapp.md` vacío (ahí se pegan las invitaciones; las personas lo leen y escriben).
3. `personas.json` para los días rápidos (ver abajo).
4. Una bitácora del director, `$SIM_BASE/HALLAZGOS_<corrida>.md`: un renglón por reporte, hallazgos numerados
   (`C4-1`, `C4-2`…), ids de los agentes, lo que tú verificaste y lo que quedó sin verificar. Es lo primero que se relee
   si la sesión se compacta.

Al registrarse cada persona, suscríbela a los avisos o no verás los resúmenes semanales:
`.venv/bin/python scripts/sim/dia.py suscribir <correo>`.

## Elegir personas

Variedad a propósito; con 4–5 basta. Las que más hallazgos dieron:

- Caminante mayor (65–71), poca tecnología, lee despacio, se asusta con palabras raras.
- Organizadora (35–45) que arma el grupo e invita a los demás.
- Corredor o corredora con plan y carrera con fecha (unos con reloj: usa `actividad.py`; otros registran a mano).
- El flojo del grupo: 2 km una o dos veces por semana, entra tarde, solo está por los amigos.
- Alguien desconfiado con sus datos, que lee la privacidad completa.

Cada ficha lleva: nombre, edad, cuánto y cuándo se mueve, paciencia, qué le importa, nombre del teléfono, correo
(`nombre@sim.example`) y si tiene reloj. La primera persona se registra sola; las demás entran por la invitación que la
primera pega en `whatsapp.md`. En cada corrida usa personas nuevas (las viejas ya «saben» usar la app).

Prompt de arranque de una persona (después, un `SendMessage` por día):

```
Lee y sigue al pie de la letra `<carpeta>/REGLAS.md`.
Tu personaje: <ficha>. Teléfono: `lupe`. Correo: `lupe@sim.example`. Dirección de la app: http://127.0.0.1:8031/
Día 1: lunes 28 de diciembre de 2026, 8:00. <qué hace hoy, con números: «anota 3.0 km en 38 min»>.
Diario y respuesta final según las reglas.
```

## El calendario: días completos y días rápidos

- **Día completo**: cada persona usa la app (5–15 min) y escribe su diario. Llama a todas en un solo mensaje (corren en
  paralelo), espera los reportes, anótalos, y cierra con `dia.py cerrar-dia`.
- **Día rápido**: nadie abre la app; entran las caminatas y corridas del guion y se cierra el día.
  `.venv/bin/python scripts/sim/rapido.py 12 [--saltar beto] [--semilla 7]` (lee `personas.json`; reinicia el servidor
  cada 5 días porque el límite de entradas por IP vive en memoria).

`personas.json`:

```json
[{"email": "lupe@sim.example", "tipo": "caminar", "km": [2.4, 3.8], "min_por_km": 14.2,
  "dias": [0, 1, 2, 3, 4, 5], "prob": 0.8, "hora": "07:10"},
 {"email": "dani@sim.example", "tipo": "correr", "km": [5.8, 7.4], "min_por_km": 6.45,
  "dias": [0, 2, 3, 5], "hora": "06:30", "largo": {"dia": 5, "km": [10.5, 13.0]}}]
```

Guion que funcionó (ajústalo a los días pedidos; para 30 días, unos 8 completos):

| Día | Qué se prueba |
|---|---|
| 1 | Registro, primer viaje, crear grupo, invitación, primera caminata |
| 2 | Volver al día siguiente: ¿qué cambió, qué entiende? |
| 3–7 rápido | |
| 8 | Primera semana: resumen semanal, avisos, primera llegada, entra alguien tarde |
| 9–14 rápido | |
| 15 | Errores a propósito (52 km por 5.2, 4 km en 4 min), corregir, borrar una actividad |
| 16–21 rápido | |
| 22 | Pausa por lesión, salir de un grupo y volver, ajustes de avisos, foto en el chat |
| rápido hasta el final | Dos o más semanas sin abrir la app |
| último | ¿Qué se encuentra al volver? Carrera del plan. **Balance final** de cada persona |

En cada día completo pide **«ganas de volver (1–5)»**: es el número que compara corridas. En el último, el balance: lo
mejor, lo peor, lo que nunca entendió, si los premios llegaron rápido o lento, si seguiría usándola y tres cambios.

Entre días: `dia.py estado` (viajes y grupos de cada quien), `dia.py premios` (qué ganó cada quien y cuándo), `push.log`
(avisos enviados). Si algo no cuadra, mira `sim.db` con `sqlite3` antes de creerle a la persona.

## Verificar antes de creer

Los reportes de las personas son de un modelo: se equivocan. Antes de mandar a arreglar algo:

- **Mira la captura** que citan (`Read` sobre el PNG). Varias «fallas» eran una animación a medias.
- **Revisa la base o el código** si es de lógica. Falsas alarmas reales: «se perdieron mis km» (estaban guardados),
  «duplicado» (eran dos caminatas), «llegó pero dice que falta» (otra persona registró a la vez).
- **Artefactos de la simulación, no de la app**: la hora de los mensajes del chat (reloj falso), «0 actividades» por la
  diferencia entre reloj real y simulado, días de varias personas que corren a la vez.
- Lo que sí resultó real casi siempre: textos que no se entienden, botones tapados, cifras que no cuadran entre pantallas,
  cosas que se repiten.

## Arreglar

1. Junta los hallazgos reales de uno o dos días completos en una tanda (8–12 puntos, en orden de prioridad).
2. Un agente Sonnet con `isolation: "worktree"`. En el prompt: leer `AGENTS.md`; prueba que falla primero y decir por
   punto si la vio fallar; `git add` explícito; nunca tocar `docs/README.md`, `docs/PLAN_REDISENO.md`, `docs/muestras/`;
   subir `VERSION` de `site/sw.js` una vez; no hacer push; ver las pantallas en el arnés con **su propia corrida y su
   propio puerto** (`--run tandaN --puerto 804N`) y restaurar `$SIM_BASE/ACTUAL` al final (`servidor.py iniciar` lo
   reescribe); reporte de ≤30 renglones con qué vio con sus ojos y qué no.
3. Primer paso del agente: `git log --oneline | head -3` y, si su copia está atrasada, `git merge --no-edit main`
   (pasó dos veces que el worktree salió de un commit viejo).
4. Al reportar: `git merge --no-edit <rama>`, `ruff check .`, suite completa con `pipefail`. Las pruebas de navegador
   (`tests/test_franja.py`, `tests/test_barras_fijas.py`) a veces fallan por tiempo con la máquina cargada: córrelas solas.
5. Reinicia el servidor de la corrida (`servidor.py parar` + `iniciar --run`) para que use el código nuevo y **mira tú**
   dos o tres pantallas de lo arreglado con el teléfono de una persona.
6. Publica por tanda (CLAUDE.md § Despliegue), en segundo plano, y confirma versión y portada con `curl`.
7. Lo que un arreglador «no pudo reproducir»: reprodúcelo tú con la base de la corrida, que tiene el caso real.

Decisiones grandes de producto (ritmo de premios, largo del registro, tamaño de letra, profundidad del plan) no se
arreglan: se anotan para Pedro con una recomendación. Si un arreglo cambia un comportamiento, dilo en el resumen.

## Volver a simular

Después de arreglar, otra corrida con **personas nuevas** y el mismo guion. Compara: ganas de volver por día clave
(2, mitad, final), cuántos hallazgos se repiten, y si lo arreglado se confirma en pantalla. Una corrida corta (una semana)
sirve para comprobar una tanda; una larga (un mes o más) para ver qué pasa cuando alguien deja de abrir la app.

## Al terminar

- `node scripts/sim/telefono.js cerrar-todos` y `servidor.py parar` (por corrida).
- Resumen para Pedro: días y personas, tabla de ganas de volver, qué se arregló, qué decidiste tú, qué le toca decidir a
  él, y qué no se pudo comprobar (producción con cuenta real, avisos en un teléfono real).
- Las bitácoras viven en el scratchpad (temporal): si Pedro las quiere, cópialas a `docs/`.
