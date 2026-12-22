# Plan: rutas de caminata, premios guardados y tres tipos de zona

Estado: **diseño cerrado con Pedro (2026-12-21), sin construir.** Nada de esto depende de cobrar (eso es `PLAN_COBRO.md`).

## Regla número uno (vale para todo)

La app acompaña tu running; no compite por tu atención. Todo se gana **afuera, corriendo o caminando**; adentro solo miras
cómo vas, eliges tu premio, cambias atuendo o baile y escoges ruta. Nada de rachas, cofres, misiones diarias, cosas que
caducan ni avisos para «volver». Nada que dependa de configurar metas.

## Por qué

- Los premios de zona se ganan hoy por km personales (`dashboard/premios.py`): mascota a 400 km (Camino), 536 (Holanda),
  785 (Yucatán). A 15 km/semana son 6 meses a un año; caminando, nunca.
- Rutas de grupo enormes: Yucatán 1300 km, Holanda 825 km.
- Quien camina (p. ej. gente mayor, ~2 salidas de 2 km por semana) no termina nada.

## Decisiones

### Generales (todas las zonas)

1. **Versión caminata de toda ruta** (personal, de grupo y de regreso): **¼ del largo**, redondeado (a 5 km las cortas, a
   10 km las largas; nunca «346»). Mismos lugares, puestos en proporción.
2. La versión se **elige al empezar el viaje** (no al crear el grupo; el grupo es la gente, el viaje es lo que recorren).
   No se cambia a medias: para la otra versión se abandona y se pierde lo que llevabas en ese viaje.
3. **Todo cuenta para todo**: carreras y caminatas avanzan cualquier viaje, en cualquier versión.
4. **En caminata se ven los km reales y la ruta en su tamaño**: el Camino caminando mide ~100 km y nunca se muestra «400».
   Letrero discreto: «<ruta> · versión caminata».
5. **El mérito vive en el pasaporte**: sello distinto corriendo / caminando. Repetir ya se ve con «×N».
   Los premios (bailes, mascota, cosas) **no** dicen cómo se ganaron.
6. **Los premios se guardan y nunca se quitan** (ya es así desde `PLAN_BAILES.md`: `web/premios.py`). La regla nueva
   solo decide los premios nuevos; lo ya ganado se respeta.
7. **Un contador, la misma regla en todas las zonas.** Cada zona tiene sus **puntos que cuentan** (Camino: sus lugares
   importantes; región: cada ruta distinta terminada; secciones: sus puntos marcados). Cada punto **nuevo para ti** suma 1;
   repetir no suma. El premio sale por el contador, siempre en orden: baile 1 → baile 2 → baile 3 → mascota. Nunca
   «el premio de tal lugar».
8. **Cuenta si saliste**: un punto alcanzado en un viaje de grupo te cuenta si aportaste **al menos 1 km** en ese viaje
   desde que entraste (la misma regla que ya da el sello de grupo). Lo de antes de entrar no cuenta. Quien entra a medio
   viaje lleva su contador más atrás y lo repone pasando por los puntos que le faltaron. El grupo decide a quién mete.
9. **A su ritmo**: como máximo **un baile por semana**, y la mascota al menos **2 semanas** después del baile 3. Si
   terminas varias rutas juntas (personal y grupos en paralelo), los premios quedan ganados y te van llegando a ese ritmo.
   Lo más rápido posible: mascota a las ~4 semanas del primer baile.
   (Por qué: hoy, en `web/premios.py`, los km de todo el grupo cuentan como tuyos y varios grupos en la misma zona
   suman varias veces: un grupo de 6 saca la mascota del Camino en ~4½ semanas. La regla nueva no repite eso.)
10. **Grupos de máximo 6 personas** (hoy `web/grupos.MAX_MIEMBROS = 12`). Los grupos que hoy tengan más se quedan; solo no
   entra nadie nuevo hasta bajar de 6.

### Tres tipos de zona (cada zona lo declara en su `viaje/<zona>.yaml`)

**1. Camino de Santiago (especial, se queda como hoy; no se planea otro así)**
- Eliges destino, siempre empiezas desde el inicio, sellos de paso, credencial y Compostela como hoy.
- Puntos que cuentan: **4 lugares** (cualquier viaje: personal o de grupo, corriendo o caminando): el primer destino
  (Salas), los más cerca de ⅓ y ⅔ del camino a Santiago (≈ Pola de Allande y Lugo) y **Santiago**. La mascota = los 4,
  en el orden que sea: quien hace el Camino de una vez la gana en Santiago. Sello dorado solo con todo (Fisterra).
- Ejemplo: un amigo entra al grupo pasando Pola. Con el grupo: Lugo = su baile 1, Santiago = su baile 2 (y su
  Compostela). En su siguiente viaje del Camino (todos empiezan desde el inicio) pasa por Salas = baile 3 y Pola = mascota.
- Prueba: todas sus rutas empiezan en el mismo inicio y siguen el mismo camino.

**2. Carretera por secciones (para zonas futuras; hoy no hay ninguna)**
- Empiezas el viaje y lo recorres **por secciones en orden**; la siguiente empieza donde te quedaste. Nunca vuelves a cero.
- Viaje personal y viaje de grupo son **avances distintos**.
- Puntos que cuentan repartidos por el camino en proporción; el último es el final.

**3. Región (Yucatán, Holanda)**
- Rutas distintas, en el orden que quieras. Cada **ruta distinta terminada** es un punto (personales y de grupo;
  repetir no cuenta; la misma ruta corriendo y caminando cuenta una vez; quien entra a media ruta y aporta 1 km, la cuenta).
- La primera ruta siempre da el baile 1. Mascota = **4 rutas, o todas menos 2 si la zona tiene más de 6**:

  | Rutas en la zona | Bailes en la ruta n.º | Mascota |
  |---|---|---|
  | 4, 5 o 6 | 1, 2, 3 | 4.ª |
  | 7 | 1, 2, 4 | 5.ª |
  | 8 | 1, 2, 4 | 6.ª |

- Todas las rutas = sello dorado de zona (como hoy, `premios.sello_oro`).

### Pruebas automáticas de rutas (ninguna zona entra sin pasarlas; también las de hoy)

- Ruta personal ≤ **400 km**; de grupo ≤ **600 km** (las largas son cosa de grupo).
- Perfil de referencia: corre 15 km/semana; camina 4 km/semana.
- Baile 1 en ≤ 3 semanas para quien corre solo.
- Mascota en ~3–4 meses para un grupo de 3 que corre, y lo mismo para uno de 3 que camina (versión caminata).
- Caso más rápido (6 que corren 30 km/semana, varios grupos en la zona): nunca antes del piso de la regla 9.
- Región: al menos 4 rutas. Camino: rutas que comparten inicio y camino. Secciones: seguidas y sin huecos.
- Versiones caminata bien redondeadas y con los lugares en orden.

Hoy **no pasan**: grupo de Yucatán (1300 km) y de Holanda (825 km). Antes de recortarlas, revisar si algún grupo va en
ellas y respetarle el avance.

## Fases (un commit por fase)

- **A. Premios guardados: ya existe** (`web/premios.py`). Solo falta que los premios pendientes por el ritmo (regla 9)
  se guarden ya ganados con la fecha en que se entregan.
- **B. Pruebas de rutas y tope de grupo.** Simulador de tiempos y pruebas de arriba; recortar o partir las rutas que no
  pasen; `MAX_MIEMBROS = 6`.
- **C. Reglas nuevas de premios.** Tipo en el yaml; Camino por destinos, región por rutas terminadas; siempre en orden.
- **D. Versión caminata.** Elegirla al empezar (personal, grupo, regreso), mapa y km en su tamaño, sello distinto.
- **E. (futuro) Carretera por secciones**, cuando haya una zona de ese tipo.

## Por revisar antes de construir

- Cuántos grupos tienen hoy más de 6 personas y cuáles van en las rutas de 1300/825 km (Cloud Run Job, solo mirar).
- Qué pasa con el «sello de paso» de Yucatán (Chichén vía Cancún) al contar rutas terminadas: cuenta como terminada.
