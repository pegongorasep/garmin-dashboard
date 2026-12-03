# Plan: una sola InBody (sin template por modelo)

Estado: **aprobado** (2026-12-03). Báscula obligatoria con texto libre. Sustituye las partes de templates de `PLAN_INBODY_GENERICO.md` (G1–G6 publicados);
G7 (una sola fuente) y G8 (revisión final) siguen después de esto.

## Por qué
Con las hojas de la 120, 270 (dos versiones), 570 y 770 vimos que:
- Las reglas de las barras y sus % normales son las mismas en todos los modelos (peso 55–205 / 85–115, músculo 70–170 /
  90–110, masa grasa 40–520 / 80–160, IMC 10–55 / 18.5–25). Solo la regla del % de grasa cambia, y depende del sexo, no del
  modelo (ya se lee de cada hoja).
- El mismo modelo imprime hojas distintas (con o sin rangos, kg o lb). Lo que manda es lo que trae cada hoja.
- Entre modelos solo cambian secciones de más o de menos; con «lo que venga se guarda, lo que no, no se muestra» basta.

## Lo que queda
1. **Una forma de leer y mostrar InBody**: el catálogo (todas las claves conocidas) + un solo acomodo de la hoja con las
   reglas comunes de las barras. Cada sección sale solo si la medición trae datos.
2. **% de cada barra por medición**: con su rango en kg (mín–máx impreso) → exacto; sin él → Haiku lo estima de la barra
   («aprox»). Los % normales fijos viven en el acomodo único. `pgc`: franja normal de la regla impresa en cada hoja.
3. **El modelo es solo una etiqueta** (`bascula`: «InBody 270», leída de la hoja o escrita a mano, obligatoria al guardar; texto corto y limpio,
   lista blanca de caracteres). Sale en la tarjeta («Medida en InBody 270») y la marquita de cambio en las gráficas.
   Otras marcas (Tanita, Omron…): solo valores, sin barras.
4. **Haiku en una sola pasada** (más barato y rápido): instrucciones armadas desde el catálogo (etiquetas en/es, unidades),
   «saca todo lo que encuentres; rango si viene, si no estima la barra; lb→kg; historial si lo trae». Mismo tope de 10 al mes.
5. **CSV/Excel**: columnas por las etiquetas del catálogo; el modelo, de una columna de equipo si existe.
6. **Formatos vistos** cambia de sentido: se anota cuando una hoja o CSV trae datos que el catálogo no conoce (solo los
   nombres de las columnas o etiquetas, nunca valores). Mismo correo al admin, uno por día por firma.
7. **Formulario a mano**: obligatorios (fecha, peso, % de grasa, músculo) + «Más datos» cerrado de entrada con el resto
   del catálogo por secciones (min/máx donde aplique) + «Báscula» **obligatoria**, texto libre (con sugerencias de las ya
   usadas; la foto o el CSV la prellenan si la leen). Sin selector de báscula.
   Editar = la misma pantalla. Se quita `/cuerpo/basculas`.
8. **Puntuación InBody** 0–120. Claves nuevas del catálogo vistas en 270/770: SMI, masa libre de grasa, kcal recomendadas,
   área de grasa visceral, agua total/masa magra, ángulo de fase, ECW/TBW por segmento (nunca se renombran claves).
9. **Datos guardados**: migración 0043 que pasa `bascula` de id a etiqueta (`inbody120` → «InBody 120», `570` →
   «InBody 570», `generica`/`no_reconocida` → sin etiqueta). Valores, rangos, pct y escalas no cambian.

## Fases (un commit cada una; Sonnet ejecuta, Opus revisa y publica)
- **U1 Motor**: acomodo único + catálogo con las claves nuevas, `bascula` como etiqueta + migración 0043, `hoja_inbody`
  universal, `pct_de_barras` por medición, se quitan los templates por modelo; `data.json` con la etiqueta limpia.
- **U2 Lectura**: Haiku de una pasada desde el catálogo (pruebas con las 5 hojas descritas: 120, 270 métrica y US, 570,
  770), CSV por catálogo + columna de modelo, formatos vistos por datos desconocidos.
- **U3 Formulario**: sin selector, «Más datos», báscula obligatoria (texto libre), se quita `/cuerpo/basculas`; `sw.js` `VERSION`.
- **U4 Limpieza**: AGENTS.md (receta «dato nuevo del catálogo» en lugar de «báscula nueva»), `docs/README.md`, pruebas.

## Fuera de alcance
Pantalla con todos los datos, gráficas de extras, barras para marcas que no son InBody.
