# PLAN_VESTUARIO: el monito se viste en cada zona

Estado: **acordado** (2026-12-14): los destinos dan cosa y la más nueva reemplaza a la de su ranura. Siguiente: V0 (muestras). Muestra previa: `docs/muestras/camino_mejoras.html`.

## 1. La idea en una frase

Cada lugar de una zona te da **una cosa que el monito se pone** (nunca en la mano, salvo el bastón del Camino) y se la queda.
Lo que ganas se junta **por zona** (Yucatán, Holanda, Camino de Santiago…), venga de un viaje personal o de uno de grupo.

## 2. Reglas (lo que decide todo lo demás)

1. **Toda cosa tiene una ranura** (una parte del cuerpo) o es una **mejora** de otra cosa (`sobre: <cosa>`).
   Ranuras fijas, las mismas para todas las zonas:

   | ranura | qué va ahí | ejemplo |
   |---|---|---|
   | `cabeza` | sombrero, gorro, gorra, corona | jipi, gorro de Delft |
   | `cuello` | collar, bufanda, paliacate | collar de jade |
   | `hombros` | capa, impermeable | capa del peregrino |
   | `torso` | playera, guayabera | playera amarilla de Izamal |
   | `pecho` | un pin o medalla | pin de molino |
   | `espalda` | mochila, hamaca enrollada | mochila del peregrino |
   | `cintura` | riñonera, faja | riñonera |
   | `muneca` | pulsera (la muñeca **sin** reloj) | pulsera de 7 colores |
   | `pies` | zapatos | botas, zuecos, huaraches |
   | `mano` | solo el bastón del Camino | bastón |

2. **En una ranura cabe una sola cosa puesta.** Si ganas otra para la misma ranura, el monito se pone **la más nueva** y la otra queda
   **guardada** (se ve en «Mi monito»). Así una zona puede tener 10, 20 o 40 lugares y el monito nunca se amontona: como mucho lleva
   11 cosas, más sus mejoras.
3. **Mejoras solo donde siempre llegas a la cosa base antes.** Una mejora (`sobre: baston`) se pinta encima de su cosa base y solo si
   la llevas puesta. La prueba revisa que, en **toda** ruta que pasa por el lugar de la mejora, el lugar de la cosa base venga antes.
   En el Camino (una sola línea) siempre se cumple. En Yucatán y Holanda (rutas que se abren) casi nunca, así que ahí no habrá mejoras:
   cada cosa es independiente. Esto no es una excepción a mano: sale solo de la regla, y una zona futura en línea recta (otro camino)
   también podrá tener mejoras.
4. **Da cosa todo lugar menos la salida**: los de en medio y también los destinos (al llegar ganas el sello, la escena **y** la cosa).
   El regreso no da nada (esos lugares ya los diste en la ida).
5. **Cada quien lleva lo suyo.** En un grupo, cada monito lleva su propio vestuario **de la zona de ese viaje**. Quien tiene lo
   compartido en pausa sale sin nada.
6. **Qué zona se ve lo decide dónde estás mirando**:
   - Tarjeta personal de Hoy y mapa personal: la zona de tu viaje personal.
   - Tarjeta, página y mapa de un grupo: la zona de la ruta del grupo (cada quien con lo suyo de esa zona).
   - Pasaporte: cada hoja, su zona.
   - Grupo sin ruta, o tú sin viaje: monito sin nada.
7. **Nada se guarda por cosa**: lo que tienes sale de la tabla `pasos_lugar` (por dónde pasaste y cuándo), que ya existe y ya trae la
   zona. Por eso **no hay migración de la base** y, si cambiamos el catálogo, el cambio llega solo a todos, también hacia atrás.

## 3. Catálogo: un archivo por zona

`viaje/objetos.yaml` se reemplaza por `viaje/vestuario/<zona>.yaml` (mismo id que el país en `viaje/PAISES`):

```yaml
grado:                  # id fijo del lugar (de viaje/camino_primitivo.yaml)
  cosa: baston          # id de la cosa; único en TODAS las zonas (su dibujo vive en site/vestuario.js)
  ranura: mano          # o bien `sobre: <cosa>` si es una mejora
  dato: Grado es famoso por su mercado de los jueves. Ya tienes con qué apoyarte, tu bastón.
  dato_en: Grado is known for its Thursday market. Now you have something to lean on, your walking stick.
```

El nombre de cada cosa va en i18n: `viaje.cosa.<id>` en `es.yaml` y `en.yaml`.

`viaje/__init__.py` lo valida al leer (`ViajeError` con mensaje en español):
- El lugar es de esa zona y no es su salida. Hay una sola entrada por lugar.
- `cosa` no se repite en ninguna zona.
- Lleva `ranura` (una de la lista) **o** `sobre` (una cosa de la misma zona), no las dos.
- Regla 3 de las mejoras: el lugar de la cosa base va antes en toda ruta, de ida y de grupo.
- Lleva `dato`.

Pruebas que se agregan (`tests/test_vestuario.py`):
- Todo lugar de toda zona (menos la salida) tiene entrada, para que ningún pueblo se quede sin nada.
- Toda `cosa` tiene dibujo en `site/vestuario.js` y nombre en los dos idiomas.
- Toda caja de dibujo cabe dentro de la caja del monito: el monito no crece, así que no cambian ni los mapas ni el pelotón.
- Ningún lugar está en dos zonas.

**Zona nueva = 4 cosas**, y las pruebas avisan si falta alguna:
1. `viaje/<zona>.yaml`
2. `viaje/vestuario/<zona>.yaml`
3. los dibujos en `vestuario.js`
4. los nombres en i18n

## 4. Lo que da cada lugar (borrador; la muestra lo afina)

### Camino de Santiago (16 lugares): 5 piezas y 11 mejoras

Es lo de la muestra, ahora con ranura o base.

| lugar | cosa | ranura / mejora de |
|---|---|---|
| Grado | bastón | mano |
| Salas | cinta roja | bastón |
| Tineo | botas | pies |
| Pola de Allande | empuñadura de cuero | bastón |
| Grandas de Salime | calcetines de lana | botas |
| A Fonsagrada | mochila | espalda |
| O Cádavo | calabaza | bastón |
| Lugo | torrecita de la muralla | mochila |
| San Romao | sombrero | cabeza |
| Melide | capa | hombros |
| Arzúa | concha | mochila |
| Santiago | tubo de la Compostela | mochila |
| Negreira | flor en el sombrero | sombrero |
| Olveiroa | borla | calabaza |
| Cee | estrella de mar | mochila |
| Fisterra | concha dorada | concha |

### Yucatán (13 lugares): todas independientes

| lugar | cosa | ranura |
|---|---|---|
| Dzibilchaltún | collar de jade | cuello |
| Tixkokob | hamaca enrollada | espalda |
| Progreso | lentes de sol colgados | pecho |
| Hoctún | huaraches | pies |
| Izamal | playera amarilla | torso |
| Chichén Itzá | pin de Kukulkán | pecho |
| Uxmal | faja con grecas | cintura |
| Hopelchén | jipi | cabeza |
| Campeche | paliacate pirata | cuello |
| Valladolid | guayabera | torso |
| Cancún | toalla al hombro | hombros |
| Bacalar | pulsera de 7 colores | muneca |
| Tulum | sombrero de playa | cabeza |

### Holanda (18 lugares): todas independientes

| lugar | cosa | ranura |
|---|---|---|
| Leiden | lentes redondos colgados | pecho |
| Keukenhof | corona de tulipanes | cabeza |
| Delft | bufanda azul de Delft | cuello |
| Róterdam | mochila cubo | espalda |
| Kinderdijk | zuecos | pies |
| Haarlem | gorra con tulipán | cabeza |
| Ámsterdam | playera a rayas | torso |
| Utrecht | riñonera de stroopwafel | cintura |
| Amersfoort | medalla | pecho |
| Zwolle | pulsera | muneca |
| Giethoorn | botas de hule | pies |
| Eindhoven | foquito en la frente | cabeza |
| Maastricht | bufanda | cuello |
| Arnhem | cantimplora | cintura |
| Groninga | playera naranja | torso |
| Leeuwarden | patines colgados | espalda |
| Den Oever | impermeable amarillo | hombros |
| Alkmaar | sombrero de quesero | cabeza |

Lo de hoy desaparece o cambia:
- Se van la torta, la muñeca, el cubo y el waffle en la mano.
- El jipi, el gorro y la gorra pasan a ser cosas de `cabeza`.
- Las frases (`dato`) se revisan una por una en la muestra: cada una con un dato cierto del lugar y la cosa que te llevas.

## 5. Qué manda Python (el JS solo pinta)

Lógica pura en `dashboard/vestuario.py`:
- `coleccion(lugares_con_fecha, catalogo)` = las cosas ganadas, con su fecha.
- `puesto(coleccion)` = lo que lleva, aplicando la regla 2 (en cada ranura la más nueva; si empatan, la que va después en el
  catálogo) y luego las mejoras cuya base va puesta. Sale en el orden en que se pinta.

En la web, `web/vestuario.py`:
- `de_persona(db, uid, zona)`: una consulta.
- `de_varias(db, uids, zona)`: una consulta para todo el grupo, nunca una por persona.

Claves nuevas (la clave sale solo si hay algo):
- `viste`: lista de ids de cosa, la que se pinta. Reemplaza a `piezas` en `ui.viaje`, `/api/viaje`, `ui.viajes_grupo` (una por
  persona dentro de cada cabecita), `monitos`, `peloton.corredores` y `/api/grupos/<id>/viaje`.
- `paso`: queda solo para el globito, `{cosa, dato}` del último lugar cruzado **en este viaje**. En un grupo, solo el de quien mira.

Nunca salen ids de lugar ni fechas de otra persona. De los demás solo se ve lo que llevan puesto (lo acordaste: «cada quien lo suyo»).

`dashboard/validar.py` cambia `_piezas_valen` por `_viste_vale` (ids `[a-z_]{3,16}`, sin repetir, 30 como mucho).
El sitio sigue aguantando datos viejos: sin `viste`, monito sin nada.

## 6. «Mi monito» (pantalla grande)

`#monito` (y `#monito/<zona>`). Ocupa casi toda la pantalla y es solo de quien mira; no existe en el sitio del coach.

- **Arriba**:
  - Chips de las zonas que ya empezaste. Abre en la zona de donde viniste.
  - Tu monito grande (unas 4 veces su tamaño): entra corriendo y, si lo tocas, baila.
  - «7 de 16».
- **Abajo, la lista de todas las cosas de la zona en el orden de la ruta**, cada una con:
  - icono, nombre y lugar;
  - fecha en que la ganaste;
  - si es mejora, «mejora de tu bastón»;
  - estado: «Puesta», «Guardada» (otra de su ranura es más nueva) o candado gris con «Se gana en Lugo». Solo para el siguiente lugar
    de tu ruta en curso sale «te faltan 23 km».
- **Tocar una fila**: esa cosa brilla en el monito y su frase sale en un renglón de altura fija (altura fija: elegir no mueve nada).

API: `GET /api/monito?zona=<id>` (solo la propia persona; lista blanca).

Para llegar ahí (a la vista, no escondido):
1. **Globito de cosa nueva**: «¡Nuevo: cinta roja!» con «Verla en grande ›».
2. **Tarjeta de Tu viaje en Hoy**: el renglón de abajo pasa a «Ver mapa › · Mi monito ›».
3. **Página del grupo**: tocar **tu** monito abre «Mi monito» (los de los demás siguen bailando).
4. **Pasaporte**: en el panel de cada sello, «Ver en grande ›» en lugar de la fila de estampitas. La credencial del Camino se queda.

## 6a. Dos cuerpos: el monito y la figura grande

- En «Mi monito» no se agranda el monito: se pinta una **figura** con otras proporciones (cabeza chica, cuerpo, brazos y piernas
  largos, unas 5 cabezas de alto), para que las cosas se vean con detalle. En todo lo demás sigue el monito cabezón de siempre.
- Para que la misma cosa sirva en los dos cuerpos, **cada cosa se dibuja en el marco de su parte del cuerpo** y no en coordenadas del
  monito: cabeza (centro y radio de la cabeza), tronco (de hombros a cadera), cuello, muñeca de atrás, pie. Cada cuerpo dice dónde
  y de qué tamaño está cada marco en cada pose; la cosa se acomoda sola. Una zona nueva dibuja sus cosas una vez y salen bien en ambos.
- Ranura `ojos` eliminada: con foto en la cara los lentes nunca encajan. Los lentes van colgados del cuello de la playera (ranura
  `pecho`).

## 6b. Elegir qué llevas puesto (propuesta)

- Solo en «Mi monito». Tocas una cosa ganada: brilla y en el renglón de la frase sale un botón «Ponértela» (si está guardada) o
  «Quitártela» (si está puesta). Poner una guarda la otra de su ranura. Quitar deja la ranura vacía. El botón vive en el renglón ya
  reservado: nada cambia de altura.
- Las mejoras van siempre con su base: si te quitas el bastón, se van su cinta, su empuñadura y lo que cuelga de él.
- **Lo nuevo siempre se pone solo**, aunque antes hayas elegido otra cosa: es el premio del globito. Para eso cada elección guarda
  cuál era la cosa más nueva de esa ranura al elegir (`ultima`); si después llega otra más nueva, la elección ya no cuenta.
- Lo que eliges se ve en todos lados: tu tarjeta, tu mapa y tus monitos en el grupo.
- Tabla nueva `vestuario_puesto` (usuario, zona, ranura, cosa o nula = nada, ultima), una fila por ranura. Entra en «descargar mis
  datos» y en borrar cuenta. `POST /api/monito/poner` (zona, ranura, cosa) con CSRF; solo la propia persona.
- `dashboard/vestuario.puesto(coleccion, elecciones)` aplica las elecciones vigentes; todo lo demás no cambia.

## 6c. Calidad: que nunca se encime y siempre se vea bien

1. **Cada ranura es una región fija del cuerpo** (en el marco de su parte). Una cosa solo puede dibujarse dentro de la región de su
   ranura, y una mejora dentro de la de su base. Las regiones no se enciman entre sí. Una prueba revisa las cajas: si una cosa se sale,
   falla. Así no se enciman **por construcción**, sin tener que mirar cada combinación.
2. **Tres niveles de detalle según el tamaño**:
   - grande (la figura de «Mi monito»): todo, con detalles;
   - normal (Hoy, grupo, pasaporte): el dibujo simple;
   - mini (mapa, pelotón apretado): solo lo que se lee de lejos (cabeza, espalda, hombros y el color del torso).
   Cada cosa trae su dibujo simple y, si quiere, su capa `detalle` (solo en grande).
3. **La identidad no se tapa**: el aro de color de la cabeza (quién es quién en el grupo) y la foto siempre quedan a la vista; los
   sombreros van encima del aro, nunca sobre la cara. La playera es un estampado sobre el cuerpo y no lo pinta de otro color.
4. **Contraste**: cada cosa se revisa contra los 12 colores de grupo, con foto y sin foto, tema claro y oscuro.
5. **Probador en /diseno**: zona, cuerpo (monito o figura), pose, con o sin foto, reloj, color, nivel de detalle, «todo puesto»
   y pelotón de 6. Es donde se revisa cada zona nueva antes de publicarla.
6. **Rendimiento**: al animar solo cambian los `transform` de cada parte; las cosas no se vuelven a dibujar en cada cuadro
   (6 monitos con 15 cosas cada uno en el mapa).
7. **Movimiento secundario**: capa, bufanda, borla y lo que cuelga se mecen un poco al correr; nada con «reducir movimiento».

## 6d. El momento de ganar (lo que más se siente)

- **Se la pone**: en la tarjeta de Hoy, con una cosa nueva, el monito se detiene, la cosa cae y se le acomoda con un destello, y
  luego sale el globito «¡Nuevo: guayabera!» con «Verla en grande ›». Una vez por teléfono.
- **Vestuario completo**: con todas las cosas de una zona, la hoja de esa zona en el pasaporte lo marca («Vestuario completo»), y en
  «Mi monito» la cuenta se pone dorada.
- **Accesible**: en «Mi monito», el monito dice qué lleva («Tu monito lleva jipi, guayabera y huaraches»).
- «Compartir mi monito» como imagen: por ahora no (Pedro, 2026-12-14).

## 7. Fases (Sonnet ejecuta una por commit; Opus revisa y publica cada una)

- **V0. Muestras** (antes de código):
  - `docs/muestras/vestuario_yucatan.html` y `vestuario_holanda.html`: las cosas en el monito, cada lugar con su frase, el monito
    completo con las 11 ranuras puestas, solo y en pelotón de 3.
  - `docs/muestras/mi_monito.html`.
  - Tú las apruebas o cambias cosas.
- **V1. Catálogo y reglas** (solo Python): `viaje/vestuario/*.yaml`, el lector y sus validaciones, `dashboard/vestuario.py`, pruebas.
  No cambia nada en pantalla.
- **V2. Dibujos**:
  - `site/vestuario.js` (objeto `VESTUARIO`: cada ranura con su capa y su punto de anclaje; cada cosa con su dibujo y su caja).
    `corredor.js` pinta `quien.viste`.
  - Las cosas actuales del Camino se mudan ahí.
  - /diseno muestra el vestuario de cada zona.
- **V3. Datos y globito**:
  - `viste` y el nuevo `paso` en Hoy, mapa, grupo y pasaporte (cada quien lo suyo).
  - Se quitan `piezas`, `objeto`/`donde`, `objetos.yaml` y las estampitas.
  - Pruebas de privacidad y de número de consultas.
- **V4. Mi monito**: la pantalla, su API y las 4 entradas.
  - También queda para V4 la animación «se la pone» (6d): el monito se detiene, la cosa cae y se le acomoda con un destello (V3 solo dejó el globito «¡Nuevo: …!»).
- **V4 hecha** (`web/monito.py`, `site/vista_monito.js`, entradas y «se la pone»; ver AGENTS.md).
- **V5 hecha**: elegir qué llevas puesto (sección 6b): tabla `vestuario_puesto` (0047), `dashboard/vestuario.puesto` con `ultima`, `POST /api/monito/poner` y el botón Ponértela / Quitártela en `.mm-acc`. Una consulta más (lo elegido) donde ya había `viste`.

En cada fase del sitio sube `VERSION` en `sw.js` (y las pruebas que la revisan), con textos es/en y las pruebas completas antes de publicar.

## 8. Decidido

1. Los destinos también dan cosa (sí, Pedro 2026-12-14).
2. En Yucatán y Holanda la más nueva reemplaza a la de su ranura y la otra queda guardada (sí).
3. Muestras V0 en `docs/muestras/` (commit a99cfa0). La concha dorada va sobre la concha de la mochila. El Camino no tiene
   ranura con dos cosas. Torso, hombros, mano y muñeca son capas sobre el cuerpo y no cuentan en el revisor de cajas encimadas.
   Las frases de cada lugar salen de la muestra (generador `datos_vest.py`).
