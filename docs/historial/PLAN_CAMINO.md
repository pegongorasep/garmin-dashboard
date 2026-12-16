# Plan: Camino de Santiago – Primitivo

Muestra aprobada: https://claude.ai/artifact/HrjTj7FoJnFDR1gg98UU8t (copia en `docs/muestras/camino.html`). Decidido con Pedro
el 2026-12-05.

## Qué es

Un país nuevo de Tu viaje, el primero «especial»: el monito se va vistiendo de peregrino pueblo por pueblo, el pasaporte
trae una credencial con un sello por pueblo y al llegar a Santiago se gana una Compostela de la app. Además, en cualquier
momento se pueden mirar los países y rutas aunque haya un viaje en curso.

## Decisiones

- **Nombre**: país `camino_primitivo` (archivo `viaje/camino_primitivo.yaml`), nombre «Camino de Santiago – Primitivo»,
  corto «Camino Primitivo» (en: «Camino de Santiago – Primitive Way», «Primitive Way»). Otro Camino después = otro archivo.
  Sin la variante de Hospitales.
- **Inicio**: Oviedo. **Rutas personales** (km desde Oviedo, aprox., fuentes públicas):
  - Salas 47 (Grado 25)
  - Pola de Allande 94 (Grado, Salas, Tineo 66)
  - Grandas de Salime 131 (… Pola de Allande)
  - Lugo 212 (… Grandas, A Fonsagrada 157, O Cádavo 182)
  - Santiago 313 (… Lugo, San Romao da Retorta 232, Melide 260, Arzúa 274)
  - Fisterra ≈ 400 (… Santiago, Negreira ≈ 334, Olveiroa ≈ 367, Cee ≈ 386)
  - **Grupo**: una ruta, Oviedo → Santiago. El regreso funciona como en los demás países (automático).
- **Ids de lugar** (fijos para siempre): oviedo, grado, salas, tineo, pola_allande, grandas, fonsagrada, cadavo, lugo,
  san_romao, melide, arzua, santiago, negreira, olveiroa, cee, fisterra. Ids de ruta que no choquen con otros países.
- **Las 7 piezas** (en este orden, cada una al cruzar su pueblo): Grado bastón, Tineo botas, A Fonsagrada mochila,
  O Cádavo calabaza, San Romao sombrero, Melide capa, Arzúa concha. **Fisterra**: concha dorada grande con brillo y
  rayitos al frente del sombrero (la de la mochila se queda). Lo típico de cada pueblo (sidra, queso, pulpo…) va en el
  globito (`dato`), como hoy.
- **Las piezas se suman** (solo en este país; en Yucatán y Holanda sigue un objeto a la vez). Cada pieza tiene su lugar
  y ninguna tapa a otra (como la muestra): mochila atrás con la concha encima; bastón adelante, en la mano, con la
  calabaza colgada; capa solo en los hombros; botas; sombrero. El bastón sigue a la mano en todas las poses.
- **Qué piezas lleva el monito**: en el viaje personal del Camino, todas las que la persona ya ganó en el Camino (de
  `pasos_lugar`, personales o de grupo); en un viaje de grupo del Camino, las de los lugares que cruzó el grupo en ese
  viaje (iguales para todos, como hoy `paso`). Fuera del Camino, el monito vuelve a lo normal.
- **Monito al abrir un sello** (todos los países): arriba del panel del sello, el monito en un lugar de altura fija.
  País normal: lleva lo de la última ciudad ganada de esa ruta; tocar otra estampita ganada se la pone. Camino: cualquier
  sello enseña todas las piezas ganadas y abajo una fila de 7 círculos (ganadas a color, las demás en gris) más la concha
  dorada si ya llegó a Fisterra.
- **Credencial**: en el panel de cualquier sello del Camino, en lugar de la fila de estampitas: una casilla por pueblo
  del Primitivo y de Fisterra (17 o los que defina el yaml) con su sello de tinta y la fecha (`pasos_lugar`; el destino
  de cada ruta por su sello). Tocar una casilla dice pueblo y fecha. «13 de 17».
- **Compostela**: al llegar a Santiago (sello de Santiago, o haber pasado por Santiago en la ruta a Fisterra), botón
  «Ver mi Compostela» en el panel: hoja de la app con nombre de pila y apellido, km (313), fecha de inicio (primer paso
  en Oviedo/Grado) y de llegada. Dice claramente que es un recuerdo de la app y que la oficial se pide en Santiago.
  Con Fisterra, una segunda hoja igual: la **Fisterrana**. En grupo, cada quien con su sello `g<id>` tiene la suya.
- **Ver otras rutas**: un botón «Ver otras rutas» en el mapa (personal y de grupo, también en modo sencillo), aun con un
  viaje en curso: abre el modo «solo mirar» de `?pais=` (país y rutas de cualquier país, sin botón de elegir; un texto
  dice que para cambiar hay que terminar o abandonar la ruta) y un botón para volver a tu ruta. Nada se guarda.
- Sin migraciones. Sin tocar `stable`. Colores solo con tokens (`diseno/tokens.json`).

## Fases (un commit por fase; se publica cada una)

### C1. Ver otras rutas
- `web/viaje.py` (`armar` con `?pais=` en camino → `previa: true`, sin elegir) y `web/viaje_grupo.py` igual.
- `site/viaje.js`: botón «Ver otras rutas» junto al mapa con viaje en curso; en previa, selector de país y fila de rutas
  como «sin empezar» pero sin botón de elegir, con el texto de por qué y «Volver a mi ruta». Altura fija.
- i18n, `sw.js`, pruebas (`tests/test_web_viaje*.py`): en camino con `?pais=` no cambia nada ni deja elegir.

### C2. El país Camino Primitivo
- `viaje/camino_primitivo.yaml` (inicio, rutas, grupo, costa/agua/deco/mar de Asturias y Galicia, datos en/es).
- Dibujos nuevos en `site/viaje_dibujos.js` para los que no existan (catedral, muralla de Lugo, embalse, faro…).
- Tokens nuevos si hacen falta. Escenas: las genéricas por ahora.
- Pruebas: carga, ids únicos entre países, km crecientes, `buscar_ruta`, escenas genéricas.

### C3. Las piezas que se suman
- `viaje/objetos.yaml`: las 7 piezas y la concha dorada (formato nuevo para piezas acumulables, sin romper los objetos de
  hoy). `dashboard/viaje.py`: `piezas_de(...)` → lista en orden. `ui.viaje.piezas`, `/api/viaje` › `piezas`,
  `ui.viajes_grupo`, `monitos` y `/api/grupos/<id>/viaje` (solo en el Camino; ausente fuera). `validar.py`.
- `site/corredor.js`: `quien.piezas` (capas atrás/medio/frente/arriba como la muestra; bastón pegado a la mano en
  quieto, mira, corre, festeja y gana). Tokens `--viaje-obj-*` nuevos. Globito al ganar una pieza.
- Muestra `docs/muestras/camino.html` (la del artifact). Pruebas Python de `piezas_de`.

### C4. El monito al abrir un sello
- `viaje.pasaporte()`: cada sello trae `monito` {paso} (país normal, la última estampita ganada de su ruta) o {piezas}
  (Camino). `site/viaje.js`: lugar fijo arriba del panel; tocar una estampita ganada cambia lo que lleva; en el Camino,
  fila de 7 círculos. Pruebas.

### C4b. Mapa con muchos pueblos (decidido el 2026-12-05)
- **Nombres**: en el mapa grande (todos los países) siempre se ven el inicio, el destino de la ruta que se ve, el último
  lugar pasado y el siguiente; los demás quedan como punto con su dibujo y al tocarlos sale su nombre un momento.
  Python decide cuáles van con nombre (en la `vista` de cada ruta), el JS solo pinta.
- **De cerca**: en rutas largas (umbral en el yaml o por km/número de paradas; el Camino sí, Holanda y Yucatán no si
  ya caben) el mapa abre acercado alrededor del monito (~100 km) y se mueve con el dedo (arrastrar; sin pellizcar,
  sin librerías; `touch-action` que no atrape el scroll vertical de la página). Altura fija.
- **Botón «Ver todo» / «Acercar»**: «Ver todo» = la zona completa con dibujos más chicos y solo los nombres de arriba;
  «Acercar» regresa al monito. Pellizcar queda fuera por ahora.

### C5. Credencial y Compostela
- `viaje.pasaporte()`: `credencial` {cuenta, casillas[{nombre, fecha|None, figura}]} en la hoja del Camino;
  `compostela`/`fisterrana` {nombre, km, desde, hasta} solo para la propia persona. Lista blanca de la API.
- `site/viaje.js` + `viaje.css`: credencial en el panel, diálogo de la Compostela (papel con tokens nuevos). Pruebas.

### C6. Escenas propias
- `site/escenas_camino_primitivo.js`: salida y llegada de Oviedo, Salas, Pola de Allande, Grandas, Lugo, Santiago y
  Fisterra (14). Darlo de alta como `escenas_holanda.js` (`ESTATICOS_SITE`, `<link rel="x-diferido">`, `cargarViaje`,
  `catalogo.html`).

### C7. Revisión y documentación
- AGENTS.md, `docs/README.md`, pruebas completas, `ruff`, `validar.py`.
