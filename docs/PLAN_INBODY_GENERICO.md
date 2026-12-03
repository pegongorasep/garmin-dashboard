# Plan: InBody genérico (cada báscula trae lo suyo)

Estado: **por aprobar** (2026-12-03). Lo común se muestra; todo lo demás se guarda sin mostrarse.

## Acordado con Pedro
1. **Mostrar solo lo común** (el núcleo que todas las básculas traen). Nada de pantalla «todos los datos»: así nadie ve huecos
   por lo que su báscula no mide.
2. **Guardar todo lo que la báscula traiga**, en `extras`, para que la cuenta sea el lugar donde se guardan las mediciones
   completas (se ve en «Descargar mis datos»; el coach con MCP lo lee con los mismos permisos de siempre).
3. **Nada a mano:** el modelo de la báscula y los extras se llenan solos desde el CSV/Excel o la foto.
4. **CSV/Excel de varias mediciones de golpe.** Si alguna fecha ya existe, se sobrescribe, y **antes de confirmar** se avisa
   cuántas son nuevas y cuáles se reemplazan (con sus fechas). Nada se guarda hasta confirmar.

## Hallazgos (2026-12-03)
- **Experimento del QR:** en la app de InBody, el QR de la hoja de la InBody120 (Salud Digna) solo abre una página que explica cada campo;
  no trae ni guarda los resultados. Conclusión: **para una InBody120 la hoja impresa (foto) es la fuente completa**; no hay CSV ni app.
  El CSV de LookinBody (formato de la 570) existe para básculas conectadas.
- Los formatos **no son iguales**: comparten ~24 valores (núcleo, segmental en kg, cintura-cadera, agua total, proteína, minerales);
  la 570 suma ICW/ECW, ángulo de fase, SMI, masa celular, área visceral, cintura en cm y mineral óseo; la hoja de la 120 suma rangos, % y
  evaluación segmental, peso ideal, controles, grado de obesidad e impedancias.

## Acordado (2026-12-03, segunda ronda)
- **Báscula usada = campo fijo arriba** cuando la medición se prellena (foto, galería o CSV/Excel): se lee sola, se muestra de solo
  lectura y no se puede cambiar. Si no se reconoce, dice «No reconocida».
- **Captura a mano:** por defecto **«Genérica»**, solo con el núcleo (lo que mostramos). Un selector deja elegir una de las básculas
  que manejamos (hoy: InBody120 y 570) y entonces el formulario muestra los campos de esa báscula, como ya hacemos.
- **Formatos nuevos:** los agregamos nosotros como devs (nada de auto-agregar). Para enterarnos: cuando llegue algo que no
  coincide con ningún formato conocido, se anota (sin valores ni datos personales) y el admin lo ve en `/admin`. Ver G2.
- **`origen`** por medición: `csv` > `foto` > `manual`. Misma fecha: origen igual o mejor reemplaza (con vista previa); uno peor no
  pisa sin preguntar (aviso con «No» marcado de entrada).
- **Registro de formatos** `web/inbody_formatos.py`: una entrada por formato visto (cómo se reconoce, claves del catálogo, unidades,
  fecha, y qué campos pide a mano) con su prueba y un archivo de ejemplo inventado. Código y pruebas, sin pantalla de usuario.
  Formatos iniciales: hoja InBody120 (foto) y CSV de LookinBody (570).
- Se quita del formulario la tarjeta «Datos que no se muestran» (los extras se llenan solos).

## Datos
- Sin migración de Alembic: `InBody.valores` ya es JSON. Claves nuevas de la medición (todas opcionales; las viejas siguen valiendo):
  - `dispositivo`: texto, p. ej. `"InBody120"`, `"570"`.
  - `extras`: `{clave: número}` con claves de un **catálogo** (abajo).
- Núcleo (se muestra, sin cambio): `peso_kg`, `pgc`, `mme_kg`, `masa_grasa_kg`, `grasa_visceral`, `puntuacion`, `imc`.
  Planos y guardados con el núcleo pero sin mostrarse: `agua_l`, `tmb_kcal`, `altura_cm` (ya hechos; la tarjeta «Datos que no se muestran»
  del formulario queda solo para corregir una lectura mala).
- La hoja completa de la InBody120 (`composicion`, `investigacion`, `segmental_*`, etc.) **no se toca**; se unifica más adelante si hace falta.

## Catálogo (`web/inbody_catalogo.py`, puro)
Una lista de `(clave, etiquetas en inglés del CSV/Excel, unidad, rango válido)`. Nombres es/en en `i18n/` solo si algún día se muestran.
Primera versión, sacada del CSV de una 570: `agua_intra_l`, `agua_extra_l`, `razon_ecw`, `angulo_fase`, `masa_magra_blanda_kg`,
`masa_celular_kg`, `smi`, `area_visceral_cm2`, `cintura_cm`, `mineral_oseo_kg`, `proteina_kg`, `mineral_kg`, `nivel_musculo_pierna`,
`ecw_<segmento>` (5), `magra_<segmento>_kg` (5), `grasa_<segmento>_kg` (5), `superior_inferior`, `impedancia_<frecuencia>_<segmento>`
(de la foto de la InBody120), `peso_ideal_kg`, `control_peso_kg`, `control_grasa_kg`, `control_musculo_kg`, `cintura_cadera`, `grado_obesidad_pct`.
Lo que no esté en el catálogo se descarta (lista blanca; nunca texto libre). `-` y vacío = sin dato. Rangos fuera de lo lógico se descartan.

## Fases (un commit por fase)
- **G1 Catálogo y guardado.** `inbody_catalogo.py`; `ajustes_web.medicion_desde_form` conserva `extras` y `dispositivo` de la previa;
  `cuenta.py` ya descarga `valores` completo (prueba que salgan). `validar.py`/`data.json`: pruebas de que `extras` y `dispositivo` NO salen.
- **G2 Lectura.**
  - CSV/Excel de LookinBody: lector por encabezado en inglés (`Date` = `AAAAMMDDhhmmss`, `Measurement device.`, `-` = sin dato),
    **todas las filas**; devuelve núcleo + extras + dispositivo por fila (`inbody_lectura.leer_tabla`).
  - Foto/PDF (Haiku): el prompt pide además el modelo impreso arriba a la derecha (`[InBody120]`) y los extras del catálogo que se vean;
    se validan igual (solo catálogo y rangos). Mismo tope de 10 al mes.
  - **Aviso de formato nuevo:** tabla `formatos_vistos` (firma, modelo leído, encabezados del CSV, veces, última vez; **nunca** valores,
    ni usuario, ni archivo); se llena cuando un archivo o foto no coincide con ningún formato del registro. `/admin` la lista (solo admin).
    Esa medición se guarda igual como «No reconocida» con lo que el catálogo sí entienda del núcleo.
  - **Otras básculas y países:** unidades en el encabezado (`Weight(lb)`, `Height(in)`): se convierten a kg y cm antes de validar;
    en foto, el prompt pide la unidad impresa. Si la hoja es de otro modelo, se llena el núcleo y los extras que el catálogo reconozca;
    si no reconoce nada, el formulario sale vacío con el aviso de siempre. Idiomas fuera de es/en: solo por foto (Haiku).
- **G3 Importar varias.** `POST /cuerpo/importar` (multipart, máx. 8 MB, máx. 500 filas) → pantalla de **vista previa**: «N nuevas, M se
  reemplazan» con las fechas que se reemplazan y el modelo; botón «Confirmar» (token en el formulario, sin guardar el archivo) →
  **un solo** `aplicar_cambio` (deshacer lo revierte todo). Reemplazar = los valores importados pisan los de esa fecha y se conserva
  lo que el archivo no trae (hoja completa, etc.). Con una sola fila (o foto) sigue el flujo de hoy: formulario precargado.
- **G4 Garmin.** `inbody_a_garmin.py` toma `mineral_oseo_kg` (hueso), `agua_intra/extra` si hiciera falta y lee `extras`.
- **G5 Revisión final.** Todo el CI local (`pytest -n auto`, `ruff`), `i18n`, `sw.js` `VERSION` si cambia algo de `site/` (no se espera).

## Pruebas
Fixtures con el CSV de una 570 (datos inventados, no el de la amiga) y una foto simulada con `inbody_haiku` falso: núcleo+extras+modelo,
`-` ignorados, fila fuera de rango descartada, importar con repetidos (vista previa no escribe; confirmar sí y avisa fechas),
deshacer del lote, `data.json` sin `extras`, descarga con `extras`, formulario que conserva `extras` al editar.

## Fuera de alcance
Pantalla con todos los datos, gráficas de extras, unificar la hoja de la InBody120 con `extras`, subir a Garmin automáticamente.

## Pendiente antes de construir
- Que Pedro apruebe este plan.
- Subir a `main` lo ya hecho (reemplazo al guardar + 3 campos planos + hoja del 25 oct 2025), que G1 supone.
