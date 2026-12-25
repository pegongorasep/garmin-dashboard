# Plan: viajes en orden (y Baja California)

Platicado con Pedro el 2026-12-25. **Reglas y distancias acordadas; se construye apagado para todos.** Muestras: los cuatro mapas
(https://claude.ai/artifact/HkDLJxUxpnwijUpnQjg84g) y Baja a detalle (https://claude.ai/artifact/SVcdL729C664aVB41PnJrQ).
Reemplaza a `docs/PLAN_NIVELES_RUTAS.md`: ni niveles ni km por persona × integrantes.

## Problema

- Al terminar cada ruta hay que comparar una lista y decidir; en grupo, ponerse de acuerdo. En la simulación 6 hubo rutas elegidas por error,
  recomendaciones raras y gente que no halló cómo cambiar.
- Quien corre mucho se queda sin rutas largas.

## Reglas

1. **Un viaje = una línea de etapas en orden.** Cada etapa es una ruta de hoy, con su sello.
2. **Abierta** = es la primera o ya se hizo la anterior de ese viaje. Una sola regla, para personas y grupos.
   Cuenta lo hecho por tu cuenta o con cualquier grupo; para un grupo, solo lo hecho por ese grupo.
3. **Todo sigue solo.** Al llegar, festejo, y la siguiente etapa empieza en ese momento. Cuál es:
   1. la que se dejó a medias por hacer otra a mano;
   2. si no, la siguiente sin hacer hacia adelante;
   3. si no hay, la primera sin hacer desde el inicio;
   4. si ya están todas, la que sigue en orden (otra vuelta: el sello marca ×2). Después de la última, la primera.
   Las opciones 2 y 3 siempre dan una etapa abierta. El viaje no cambia solo a otro; al completarlo se ofrece cuál empezar.
4. **A mano, cuando se quiera.** Tocar una etapa en el mapa o la lista:
   - abierta y sin hacer: «Hacer esta etapa»;
   - hecha: «Repetir» (suma al ×N; no da premios nuevos ni abre nada);
   - cerrada: «Termina primero {etapa anterior}».
   Los km de la etapa que se deja se guardan. También se puede cambiar de viaje, y cada uno se queda donde iba.
5. **Entrar a un grupo a medio viaje.** Si la etapa se termina contigo adentro y con al menos una actividad tuya en ella: sello, premios, y se te abre
   la siguiente. Las anteriores que no has hecho siguen cerradas, salvo la primera. Los pueblos piden lo mismo.
   Tu viaje personal no se mueve: sigue en lo que ibas. Si el grupo termina justo la etapa que hacías por tu cuenta, se marca hecha y tus km pasan a la que sigue.
6. **En grupo elige** quien puede hoy: cualquiera los primeros 7 días de la etapa; después, quien administra.
7. **Se va el «regreso»** de una ruta como opción nueva (el viaje va en un solo sentido). Los sellos de regreso ya ganados se quedan.

### Ejemplos (serán las pruebas)

| Tiene hechas | Hace | Sigue sola |
|---|---|---|
| nada | 1 | 2 |
| 4 (con su grupo) | elige 5 | 6, 7 y luego 1 |
| 4 (con su grupo) | elige 1, hace 2 y 3 | 5 |
| 1, 2, 3 | va a media 4 y repite 2 | vuelve a la 4 donde iba |
| todas | repite 3 | 4, otra vuelta |

## Los cuatro viajes

Decidido por Pedro el 2026-12-25: **una distancia de equipo para cada viaje, igual para 2 que para 6; solo, un tercio; caminando, la mitad** (solo y
caminando, un sexto). Nada se multiplica por integrantes ni cambia si alguien entra o sale.

| Viaje | Equipo corriendo | Solo corriendo | Equipo caminando | Solo caminando |
|---|---|---|---|---|
| Camino (su distancia real) | 400 | 133 | 200 | 67 |
| Yucatán | 800 | 267 | 400 | 133 |
| Holanda | 1,200 | 400 | 600 | 200 |
| Baja | 1,638 | 546 | 819 | 273 |

Km de equipo corriendo por etapa (las otras tres columnas salen de aquí; se muestran sin decimales):

- **Yucatán** (circuito desde Mérida): Progreso 60, Izamal 80, Chichén Itzá 110, **Cancún** 150 · Bacalar 140, Campeche 130, **Mérida** 130.
- **Holanda** (circuito desde La Haya): Kinderdijk 90, Maastricht 130, **Giethoorn** 180 · Groninga 190, **Ámsterdam** 210 · Keukenhof 200, **La Haya** 200.
- **Camino** (desde Oviedo): Salas 47, Pola de Allande 47, Grandas 37, **Lugo** 81 · Santiago 101, **Fisterra** 87.
- **Baja California** (1,638):

| # | Etapa | Km | Pueblos | Premio al juntar ese número de sellos |
|---|---|---|---|---|
| 1 | Tijuana a Ensenada | 109 | Rosarito | Baile: taconeo |
| 2 | San Quintín | 192 | San Vicente, Colonet | Paliacate |
| 3 | Cataviña | 180 | El Rosario | Baile: patadas y vuelta |
| 4 | Guerrero Negro | 233 | Punta Prieta | Botas vaqueras |
| 5 | Santa Rosalía | 214 | Vizcaíno, San Ignacio | Mascota: correcaminos |
| 6 | Loreto | 196 | Mulegé | Baile: saltos |
| 7 | Ciudad Constitución | 143 | Ciudad Insurgentes | Cinturón con hebilla |
| 8 | La Paz | 216 | El Centenario | Chaleco |
| 9 | Los Cabos | 155 | Todos Santos | Sombrero, traje completo y sello de oro |

Km de la tabla de carretera del Automobile Club of Southern California (https://math.ucr.edu/~ftm/bajaPages/BajaRoadPages/Route1/DistanceMiles_PrinterFriendly.html),
pasados a km, sin redondear a números cerrados (los km son estimados y no tienen que ser redondos). Falta verificar en B1 las posiciones de los pueblos y los datos curiosos.

## Metas: el viaje en pedazos de unos 400 km

Idea de Pedro (2026-12-25): nadie ve el total; ve lo que falta para su meta. Hay viajes cortos, medianos y largos, para que terminar una zona completa sea realista. Una meta es una etapa marcada (en negritas arriba), no una cosa aparte.

| Viaje | Metas (km de equipo de cada pedazo) |
|---|---|
| Yucatán | Cancún 400, Mérida 400 |
| Holanda | Giethoorn 400, Ámsterdam 400, La Haya 400 |
| Camino | Lugo 212, Fisterra 188 |
| Baja | Cataviña 481, Santa Rosalía 447, Ciudad Constitución 339, Los Cabos 371 |

- **Hoy** enseña dos números: el próximo sello («Izamal: faltan 40 km») y la meta («Meta: Cancún, faltan 300»). El total del viaje solo sale en el mapa grande.
- **El mapa chico enseña solo el pedazo hasta la meta**, no el viaje entero: así el Camino, con 16 lugares, ya no se ve amontonado (por eso se parte en Lugo).
- **El Camino se sugiere como primer viaje**: es el corto y su primera meta llega pronto.
- **Al llegar a la meta**, festejo grande y dos opciones: «Seguir a {siguiente meta}» u «Otro viaje» (desde la 1 o donde se quedó). Si nadie elige, sigue solo en el mismo viaje.
  Lo que se corra antes de elegir ya cuenta en el viaje que sigue; si después eligen otro, esos km se pasan (hasta 7 días, como hoy).
- **Regla para cualquier viaje, de hoy o futuro:** pedazos de más o menos 300 a 400 km (algo más o menos está bien) y los que hagan falta: desde uno; 2,000 km con 5 pedazos
  también vale. Los datos y las pantallas no suponen un número fijo de metas ni de etapas.
- **Un viaje puede crecer** agregando pedazos al final sin tocar lo ya hecho; quien lo tenía completo ve que hay algo nuevo y conserva sus premios y su sello de oro.
- **Cada pedazo termina en un lugar con algo especial** (pedido por Pedro, 2026-12-25), también los de en medio como Lugo: escena propia del lugar, sello grande con borde
  dorado y una medalla del lugar en el pasaporte. Al final del viaje, además, el sello de oro de siempre. Los premios por sellos no cambian.
- **Palabras en la app:** se dice «tu meta» solo para el final del pedazo en que vas; nunca «milestone» ni cuántas metas «intermedias» hay.
- Meses para terminar el viaje completo, un grupo de 4 (lo normal según Pedro son 10 km por semana cada quien):

| Km por semana cada quien | Camino 400 | Yucatán 800 | Holanda 1,200 | Baja 1,640 |
|---|---|---|---|---|
| 8 | 3 | 6 | 8½ | 12 |
| 10 | 2½ | 4½ | 7 | 9½ |
| 15 | 1½ | 3 | 4½ | 6½ |

## Caminar

- **Todo viaje tiene su versión caminando**, con los mismos lugares y premios y la mitad de los km (hoy es ¼; los viajes en curso no cambian).
- Correr y caminar suman km en las dos versiones, como hoy; la versión solo cambia el largo.
- Se elige al empezar el viaje (la app sugiere una según lo que haces) y sigue igual en cada etapa. Se puede cambiar al empezar cualquier etapa.
- Una etapa hecha de una forma **cuenta como hecha**: abre la siguiente y no se repite sola. El sello dice cómo se hizo; repetirla de la otra forma da
  el otro sello, sin premios nuevos.
- En grupo la versión es una para todos.

## Solo o en equipo

- El grupo es lo principal: su viaje sale primero en Hoy. Quien va solo ve una invitación a formar equipo, sin que le estorbe.
- Se anima a ser 3 o más: «Son 2. Con una persona más a su ritmo llegarían unas 5 semanas antes», con el ritmo real y solo si hay datos.
- Una etapa hecha solo o en equipo es la misma etapa: cuenta como hecha en las dos.
- No va: elegir Normal, Doble o Triple. El único «×2» es la marca del sello al repetir.

## Lo que ya existe no se pierde

- Sellos, bailes, mascotas, ropa, lugares y sellos de oro: intactos. Los premios de Yucatán y Holanda ya van por número de sellos sin orden, y los del
  Camino por lugares; esas reglas no cambian.
- Un sello ganado = etapa hecha, en cualquier orden. Quien tiene Progreso y Cancún puede ir a Izamal o a Bacalar.
- Quien va a media ruta la termina con el largo y el mapa con que empezó; al llegar entra al orden nuevo. Vale igual para grupos.
- Se cierran rutas que hoy están abiertas por nivel y nadie ha empezado. Las empezadas se pueden terminar siempre.

## Km de toda la vida

- Todo lo que la app tenga de cada quien, corrido y caminado, con los dos números aparte.
- Una comparación con algo real («más que el Camino Francés entero»); **sin** vuelta al mundo.
- Insignias a los 500, 1,000, 2,500 y 5,000 km, y el total del grupo.

## En paralelo: primero Pedro, luego todos

Decidido por Pedro el 2026-12-25: lo nuevo vive junto a lo de hoy y solo lo ve quien tenga el interruptor prendido.

- **Interruptor por persona y por grupo**, apagado para todos, que se prende desde `/admin`. Apagado = la app de hoy, igual en todo.
- **Mismos datos**: los sellos, premios y km son los mismos en los dos modos. Prender no borra ni convierte nada; lo hecho sale hecho y se salta.
- **Apagar regresa a lo de hoy** sin perder lo ganado mientras tanto. Lo de Baja se guarda aunque el modo viejo no lo muestre.
- Cada tramo recuerda con qué mapa y largo empezó, así una ruta a medias termina igual en cualquier modo.
- **Grupos**: el viaje es de todos, así que el grupo entero va en un modo. Los grupos de hoy de Pedro no se prenden sin que él lo diga; para probar, un grupo nuevo.
  Una persona con lo nuevo en un grupo viejo (o al revés) debe funcionar: lo que gane en el grupo aparece hecho en su viaje.
- **A todos**: cuando Pedro lo vea bien, simulación corta, se prende para todos y se quita lo viejo días después.

## Fases (un commit local por fase, prueba primero)

- **O1 Regla pura** en `dashboard/` (abierta, siguiente, a medias, otra vuelta), con la tabla de ejemplos.
- **O2 Interruptor**: migración, `/admin`, y pruebas de que apagado nada cambia y de que prender y apagar no pierde nada.
- **B1 Datos de Baja**: `viaje/baja_california.yaml`, costa, dibujos, textos es/en, y las listas fijas de zonas (`viaje/__init__.py`, `dashboard/premios.py`,
  `dashboard/validar.py`, `site/mascotas.js`).
- **B2 Baja en la web** con el orden nuevo, personal y grupo, con las distancias de equipo, solo y caminando, y la actividad mínima para sello y pueblos.
- **B3 Pantalla**: mapa grande con etapas, mapa chico, Hoy; «Hacer esta etapa» y «Repetir»; al entrar a un grupo, «Van en la etapa 5 de 9; si llegas con ellos, ganas ese sello».
- **B4 Premios de Baja**: tres bailes, correcaminos y las prendas; escenas de llegada.
- → **Publicar apagado y prender a Pedro** (con su permiso en ese momento). Prueba Baja mientras sigue lo demás.
- **C1 Camino** y **Y1 Yucatán y Holanda** al orden nuevo: mapas en circuito, pueblos en otro orden, escenas revisadas. Solo para quien lo tenga prendido.
- **V1 Km de toda la vida.** No depende de lo demás; también con el interruptor.
- → Pedro prueba todo. Simulación corta con viajes a medias, y se prende para todos.
- **L1 Limpieza**: se quita lo viejo (niveles, recomendaciones, «regreso», arranque automático viejo) y el interruptor.

## Riesgos

- **Prender a alguien que va a media ruta**: se prueba con una base inventada que tenga cada caso, prendiendo y apagando. Nada de datos reales.
- **Dos modos a la vez** cuestan más pruebas; por eso lo viejo se quita en cuanto todos estén en lo nuevo.
- **Mapas de circuito**: el mapa de hoy dibuja cada ruta desde el inicio; hay que probar que una etapa pueda empezar en otra ciudad.
- **Apps nativas ya instaladas**: tienen que seguir funcionando con las rutas nuevas sin actualizarse; se revisa contra `docs/CONTRATO_APP.md` en O1.
