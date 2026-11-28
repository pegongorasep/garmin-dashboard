# Requisitos: celebraciones de logros

Fecha: 2026-11-28. Estado: **requisitos escritos; plan aprobado en `PLAN_CELEBRACIONES.md`; construido (C1 a C6), pendiente de publicar C3 a C6.**

Marcas:
- **[P]** lo decidió Pedro.
- **[S]** propuesta de Claude que Pedro no ha confirmado. Hay que confirmarla antes de construir (lista al final).

## 0. Antes de planear

- `git pull --rebase` en la carpeta principal (al escribir esto estaba 8 commits atrás de `origin/main`).
- Prototipo aprobado [P] («me gustan así»): `docs/prototipos/celebraciones.html` (abrir en el navegador). Es la referencia de dibujo,
  tiempos y colores; el código es de maqueta (colores propios, textos fijos, sin i18n) y hay que adaptarlo a las reglas del repo.
  La misma página: https://claude.ai/artifact/DK83YJHw5ZBmtpZbFhrfAi
- En `.claude/worktrees/animaciones` (rama `sesion-y-500`) hay un cambio sin commit y sin publicar: la animación actual espera a que
  el anillo se vea. **Queda reemplazado por este documento; no integrarlo.**

## 1. Qué se celebra

| Logro | Animación (clave del prototipo) | Dónde sale |
|---|---|---|
| Sesión cumplida [P] | `sesion`: el monito llega a la meta y salta, destellos | Hoy |
| Semana completa [P] | `semana`: más grande; rompe un listón rojo, dos saltos, confeti, 🎉 🥳 | Hoy |
| Plan terminado [P] | `plan`: sube al podio, trofeo, confeti, 🏆 | Hoy |
| Récord personal [P] | `record`: esprinta y el cronómetro baja del tiempo anterior al nuevo | Hoy [S] |
| Carrera terminada [P] | `carrera`: le cae la medalla, salta, confeti | Hoy [S] |
| InBody: bajó grasa [P] | `grasa`: se le desinfla la panza | Progreso › Cuerpo [P] |
| InBody: subió músculo [P] | `musculo`: le salen músculos | Progreso › Cuerpo |
| InBody: ambas [P] | `ambas` | Progreso › Cuerpo |
| InBody: prime alcanzado o superado [P] | `prime`: levanta pesas, estrella y confeti | Progreso › Cuerpo |

## 2. Cómo se comporta la tarjeta

- [P] Carga la pantalla, espera ~1 s, la tarjeta se abre arriba (el contenido baja suave) y la animación corre **una sola vez**.
- [P] La tarjeta tiene **↻ Repetir** (las veces que quiera) y **✕**.
- [P] Solo existe en esa primera carga: si sale de la app y regresa, ya no está. No hay regla de «se quita al día siguiente».
- [S] Cambiar de pestaña dentro de la app no la quita.
- [S] Si sale antes de que termine la animación, vuelve a salir la próxima vez.
- [S] Se revisa al abrir la app y al terminar una sincronización. Si llega un logro con la tarjeta abierta, se actualiza y se anima.
- [P] Se recuerda por teléfono/navegador; en otro navegador se vuelve a ver y no importa.
- [S] «Reducir movimiento»: la tarjeta sale en su estado final.
- [S] El coach no ve celebraciones de su atleta (regla actual).
- [S] La primera vez que un teléfono ve una cuenta solo registra: no celebra el historial (récords, carreras o InBody viejos).
- [S] Reemplaza la animación actual de «Esta semana» (anillo, palomitas, ondas, logo); esa tarjeta queda quieta.

## 3. Cuándo sale cada una

- [P] Un logro viejo ya no se muestra. Excepción [P]: la semana anterior completada.
- [P] Sesión, récord y carrera: solo si son de **hoy o ayer** (incluye ayer porque quien corre de noche puede abrir la app hasta la
  mañana siguiente).
- [S] Semana y plan: la primera apertura en esa semana o en la siguiente. Semana anterior: «¡Completaste la semana pasada!».
- [S] InBody: la primera vez que entra a Cuerpo después de **registrar** la medición (aunque la medición sea de días antes).
- [P] InBody: aunque registre varias mediciones, **una sola animación** (se compara la más reciente). [S] Capturar una vieja no celebra.
- [S] Varias sesiones nuevas sin completar la semana: una sola tarjeta chica «¡2 sesiones cumplidas!» con la lista.
- [P] Si coinciden varios logros, el orden es **plan > carrera > semana > récord > sesión**.
- [S] Una tarjeta por pantalla: sale la del logro mayor y los demás van como línea de texto (en InBody, prime > mejora). Semana anterior
  completa + sesión nueva: una tarjeta con una línea para la otra.
- [P] **Semana completa = todas las sesiones.** La racha se queda en al menos 2/3 (`semanal.racha`).
- [S] Sesión cumplida = la asignación actual (`estado == "hecha"`, ≥ 70 % de los minutos); extras e incompletas no celebran.
- [P] InBody mejora: al menos 0.5 puntos menos de grasa o 0.3 kg más de músculo contra la medición anterior.
- [S] Sin mejora, sin festejo. Se anima solo lo que mejoró.
- [P] Prime alcanzado o superado exige **las dos cosas**: % de grasa igual o menor que el del prime **y** músculo igual o mayor. Si baja la
  grasa del prime pero con menos músculo, no es prime (cuenta, si aplica, como mejora de grasa).
- [S] El prime es la medición marcada como tal o, sin marca, la de menor % de grasa (`metricas/inbody.composicion`). Se compara contra el
  prime **anterior** a la medición nueva (sin marca, la nueva puede volverse prime sola). Títulos «¡Alcanzaste tu prime!» /
  «¡Superaste tu prime!».
- [P] Plan terminado cuenta con al menos 2/3 de las sesiones. Hoy `plan_terminado` se cumple solo porque llegó la fecha.
- Récords: ya se calculan (`metricas/carreras.mejores_marcas`: mejor tiempo por distancia y corrida más larga, desde Garmin).

## 4. Carreras: cómo se reconocen

- [P] Automático, si: Garmin la tiene como evento de tipo carrera, **o** corrió el día de una carrera que agregó como meta con la misma
  distancia o una muy parecida ([P] hasta ±10 %). [S] Falta definir qué pasa si la meta no tiene distancia o hay dos corridas ese día.
- [P] **Sin detección por nombre** (hoy `es_carrera` usa una expresión sobre el nombre).
- [P] Se puede marcar a mano desde un menú **⋯** poco visible (no un botón en cada corrida): «Marcar como carrera» / «Quitar como carrera»
  ([S] en el detalle de la corrida).
- [S] Las fechas ya anotadas en `corrida.carreras` se respetan. Carreras pasadas reconocidas solo por nombre dejarán de aparecer.
- Datos: `historial_corridas` no trae nombre (las viejas ya dependen de la marca de Garmin o de la fecha); las actividades a mano van con
  `es_carrera: False`. `es_carrera` se calcula en `dashboard/paquete.py`: si cambia ese archivo, **hay que mover `stable`**.

## 5. Logros y contadores

- [P] Contar semanas completas y carreras terminadas. [S] También planes terminados.
- [S] Registro persistente en la base (tipo, fecha, detalle) para no perder la cuenta al cambiar de plan. Migración nueva; incluirlo en
  descargar y borrar cuenta (`web/cuenta.py`) y en reiniciar cuentas de prueba (`web/datos_prueba.py`).
- [S] Tarjeta «Tus logros» en Progreso («12 semanas completas · 3 carreras · 1 plan»).
- [P] Los ven el dueño y su grupo, **solo si comparte su información**. [S] Semanas y planes siguen «compartir plan»; carreras, «compartir
  actividades».
- [S] Hacia atrás se recuperan las semanas del plan actual y las carreras del historial de Garmin; las semanas de planes anteriores no.
- InBody y récords ya se miden; no necesitan contador.

## 6. Sistema de diseño (`/diseno`, solo admin)

- [P] Las animaciones también aparecen en el catálogo del sistema de diseño (`site/catalogo.html` y `catalogo.js`).
- [S] Las nueve, usando los mismos componentes que la app (no una copia), cada una con su ↻ Repetir y datos de ejemplo.

## 7. Reglas del repo que aplican

- Sin librerías de JS; CSP sin scripts en línea. Python decide qué se celebra y con qué datos; el JS solo pinta.
- Textos por i18n (es/en). Colores con variables de `tokens.css`. Altura fija: ranuras reservadas; solo abrir y cerrar cambian la altura.
- Subir `VERSION` de `site/sw.js` y su aserción. Motor compatible con configs y datos viejos.
- Pruebas automáticas. [P] No probar en el navegador (gasta muchos tokens): Pedro revisa en su celular.

## 8. Para el plan

- Orden sugerido [S]: (1) tarjeta, sesión y semana + catálogo; (2) carreras; (3) logros y contadores; (4) InBody; (5) récord, carrera y plan.
- Falta definir cómo disparar cada logro para probarlo (p. ej. botones en las cuentas de prueba; hoy existen «Llenar de datos» y
  «Llega una corrida»).

## 9. Por confirmar con Pedro

Confirmado el 2026-11-28: «hoy o ayer», prime con grasa y músculo, umbrales de InBody y distancia de carrera, plan terminado con 2/3
y el orden de prioridad.

Falta:
1. Lo que sigue marcado [S] (Opus lo confirma al presentar el plan).
2. Carrera: meta sin distancia, o dos corridas el día de la carrera.
