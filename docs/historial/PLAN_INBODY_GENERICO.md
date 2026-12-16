# Plan: InBody genérico (cada báscula con su template)

Estado: **aprobado** (2026-12-03); G1 a G6 publicadas.
**Los templates por modelo (puntos 4, 6, 13 y 15, y sus archivos) fueron sustituidos por `PLAN_INBODY_UNO.md`.** Siguen vigentes G7 y G8
(en G8, la receta es «dato nuevo del catálogo»).

## Lo acordado con Pedro
1. **Una fuente de verdad: la base de la web.** Nada duplicado: `plan/inbody.json` se va del repo (G7).
2. **Mostrar lo común, guardar todo.** Las gráficas muestran el núcleo; la hoja de cada medición muestra lo que su báscula trajo
   (lo que no vino no se muestra, sin huecos). No hay pantalla de «todos los datos».
3. **Obligatorio en toda medición:** fecha, peso, % de grasa y masa muscular esquelética. La masa grasa se calcula si falta.
   Nada se guarda sin esos tres; una foto o fila que no los traiga abre el formulario para completarlos. Lo mismo vale para el
   conector (Claude/coach).
4. **Un template por báscula** (hoy: InBody120 y 570, más «Genérica»). Lo fijo de la báscula vive en el template, no en la
   medición: sus campos, cuáles traen rango y %, sus escalas (55·70·85·100… de la 120), los rangos normales fijos (IMC 18.5–25,
   barras de músculo-grasa en %), sus unidades y cómo leerla (contexto para Haiku).
5. **Rangos personales** (agua, proteína, minerales, grasa, peso, TMB, % de grasa…): se guardan con cada medición cuando la hoja
   los trae. La app muestra los de la medición más reciente. Si no vinieron (CSV de la 570, captura a mano sin ellos), no se
   muestran. Nunca los calculamos (dependen de sexo, edad y estatura; el sexo no lo tenemos).
6. **Báscula de cada medición:**
   - Prellenada (foto, galería, CSV/Excel): campo «Báscula» arriba, solo lectura, leído solo. Si no se reconoce: «No reconocida».
   - A mano: por defecto «Genérica» (solo lo que mostramos en gráficas). Un selector elige InBody120 o 570 y salen **todos**
     los campos de su template, opcionales, incluidos mínimo y máximo de los que traen rango.
7. **Editar** = la misma pantalla que «Nueva medición», con el cuadro de foto/CSV para volver a leer y prellenar (lo leído pisa;
   lo que la lectura no trae se conserva; si la fecha leída es otra, avisa antes). Al editar salen todos los campos del template
   de esa medición, llenos o vacíos, para completar los que falten.
8. **Nueva medición con una fecha que ya existe:** pantalla «Ya tienes una medición del 13 nov 2026. ¿Sobrescribirla?» con «No»
   marcado de entrada. Hoy reemplaza sin preguntar: se corrige.
9. **Origen** `csv` > `foto` > `manual`. Igual o mejor reemplaza (con la confirmación del punto 8); peor que lo guardado avisa
   aparte («esta medición vino de un CSV; ¿cambiarla por la foto?»), «No» de entrada.
10. **CSV/Excel de varias mediciones de golpe**, con vista previa: «N nuevas, M se reemplazan (fechas)». Nada se guarda hasta
    confirmar; un solo cambio en el historial (deshacer revierte el lote). Dos mediciones el mismo día: se queda la de hora más
    tardía y la vista previa lo dice. También desde la cuenta del coach (`/a/<id>`, permisos de siempre).
11. **Comparar entre básculas sí se vale** (gráficas, diferencias, mejor medición). Para no confundir: la tarjeta dice «Medida en
    InBody 570», el detalle de cada punto de las gráficas dice su báscula y una marquita señala dónde cambió (altura fija).
12. **Historial de cambios:** un renglón por cambio. «InBody 13 nov 2026: peso 93.8 → 93.5 y 3 datos más»; «Importó 10 mediciones
    (3 reemplazadas)».
13. **Formatos nuevos los agregamos nosotros (devs)**, sin pantalla. Cuando llega uno no reconocido:
    - se guarda la medición como «No reconocida» con lo que el catálogo sí entienda (si trae los tres obligatorios);
    - tabla `formatos_vistos` (firma, modelo leído, encabezados del CSV, usuario, veces, última vez; **nunca** valores ni archivo);
    - correo al admin: quién lo subió, modelo leído y encabezados; uno por formato al día;
    - aviso a la persona: «No reconocimos esta báscula; guardamos lo básico y ya le avisamos al equipo»;
    - `/admin` lista la tabla; `cuenta.py` la incluye en la descarga y la borra con la cuenta; un renglón en el aviso de privacidad.
    Agregar un modelo = un archivo de template + un ejemplo inventado + su prueba (receta en AGENTS.md).
14. **El coach por el conector** ve lo que sale en la app (no los extras). Se queda así por ahora.
15. **«Básculas que leemos»** (`/cuerpo/basculas`, liga desde Cuerpo; para todos, solo lectura, armada de los templates): una
    tarjeta por template con cómo se reconoce, la tabla de campos (nombre, unidad, rango válido, si trae rango personal y %),
    escalas, rangos fijos y unidades. La lista de formatos no reconocidos queda solo en `/admin` (tiene usuarios).
16. **«Datos guardados»** en cada medición de `/cuerpo` (para todos, con `puede_ver`; también el coach bajo `/a/<id>`), junto a
    Editar y Borrar: «InBody120 · 38 de 45 datos · origen: foto», tabla Campo | Valor | Rango | % con todos los campos del
    template, los que faltan al final como «falta» y aparte lo que esté «fuera del template». Solo lectura.

## Datos (sin migración de estructura: `inbody.valores` ya es JSON)
Una sola forma para toda medición:
```
{"fecha": "2026-11-13", "hora": "09:12", "bascula": "inbody120", "origen": "foto",
 "peso_kg": 93.8, "pgc": 27.1, "mme_kg": 39.1, ...otras claves del catálogo, siempre número...,
 "rangos": {"peso_kg": [59.2, 80.2], "agua_l": [39.2, 47.9], "pgc": [10, 20], ...},
 "pct":    {"magra_brazo_izq_kg": 107.2, "grasa_tronco_kg": 284.2, "peso_kg": 125, ...}}
```
- Valores planos y siempre números: las gráficas y el script de Garmin no cambian de forma de leer.
- `rangos` y `pct` solo con lo que la hoja traiga. Las escalas y los rangos fijos NO se guardan (son del template).
- `bascula`: id del template (`inbody120`, `570`, `generica`, `no_reconocida`).
- **Conversión única** de las mediciones viejas (bloques `composicion`, `musculo_grasa`, `obesidad`, `control_peso`,
  `investigacion`, `segmental_*`, listas `[v, min, max]`) a esta forma: migración de datos de Alembic con una función pura
  `inbody_forma.convertir` probada con tus 4 mediciones. Las impedancias no se guardan.

## Catálogo y templates (`dashboard/basculas/`, lo leen motor y web)
- `catalogo.yaml`: cada clave con unidad, rango válido, si es entera, y etiquetas del CSV/Excel (en/es). Nombres en
  `i18n` (`ib.c.<clave>`, es y en): salen en el formulario y en la hoja. **Una clave nunca se renombra.**
- `generica.yaml`, `inbody120.yaml`, `570.yaml`: nombre, cómo se reconoce (modelo impreso, encabezados del CSV), unidades,
  campos (clave, con rango, con %, grupo y orden en la hoja), escalas, rangos fijos, contexto para Haiku.
- `dashboard/metricas/inbody.hoja_inbody(med, template)` arma la hoja de **la medición más reciente** desde la forma nueva; la
  salida para `site/` queda igual (el JS no cambia salvo la báscula y la marquita). `data.json` sigue con lista blanca:
  `extras`, `origen` y `rangos` crudos no salen; `validar.py` lo prueba.

## Lectura
- **CSV/Excel:** todas las filas; encabezados por catálogo; `-` y vacío = sin dato; unidades del encabezado (`Weight(lb)`,
  `Height(in)`) se convierten a kg/cm antes de validar; `Date` = `AAAAMMDDhhmmss`; reconoce el template por encabezados.
- **Foto/PDF (Haiku):** primera pasada corta para saber la báscula (modelo impreso); segunda con el contexto de su template
  (campos, dónde vienen, qué rangos y % leer, unidad impresa). `max_tokens` ~2000 y más tiempo de espera. Se valida todo con el
  catálogo. Mismo tope de 10 lecturas al mes (una lectura = las dos pasadas).

## Fases (un commit por fase; Sonnet ejecuta, Opus revisa y publica)
- **G1 Forma de datos y templates.** `dashboard/basculas/` (catálogo + 3 templates), `inbody_forma.convertir` + migración de datos,
  `hoja_inbody` desde la forma nueva, obligatorios (peso, grasa, músculo) en formulario y conector. Pruebas: conversión de las 4
  mediciones de Pedro sin pérdida, hoja igual que hoy para la última, `data.json` sin crudos.
- **G2 Formulario y edición.** Báscula fija o selector, todos los campos del template con min/máx opcionales, editar con cuadro de
  foto/CSV, confirmación al sobrescribir, regla de origen. Se quita la tarjeta «Datos que no se muestran».
  «Básculas que leemos» y «Datos guardados» (puntos 15 y 16).
- **G3 Lectura.** CSV/Excel completos con unidades; Haiku en dos pasadas con el template.
- **G4 Importar varias.** Vista previa, mismo día, un solo cambio, ruta `/a/<id>`.
- **G5 Formatos no reconocidos.** Tabla (migración Alembic), `/admin`, correo, aviso, `cuenta.py`, aviso de privacidad.
- **G6 En la app.** Báscula en la tarjeta y en las gráficas (marquita), historial de un renglón. `sw.js` `VERSION`.
- **G7 Una sola fuente.** Comparar `plan/inbody.json` con la base (solo mirar), subir lo que falte con la cuenta de Pedro
  (preguntando antes), borrar `plan/inbody.json` y sus usos (`importar.py`, build local, pruebas con fixture propia, docs);
  `inbody_a_garmin.py` lee el ZIP de «Descargar mis datos».
- **G8 Revisión final.** CI local completo, i18n, receta «báscula nueva» en AGENTS.md, `docs/README.md`.

## Fuera de alcance
Pantalla con todos los datos, gráficas de extras, pantalla de admin para agregar modelos, subir a Garmin automático.
