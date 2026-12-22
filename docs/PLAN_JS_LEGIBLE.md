# Plan: JS legible — 2026-12-21

Problema: el JS de `site/` es muy denso. Hay 322 renglones de más de 200 caracteres (varios de 300 a 500), con
variables de una letra y varios pasos en el mismo renglón. Ejemplo real (`site/viaje.js`):

```js
const cerca = v.cerca && !mira.todo ? v.cerca : null, zz = cerca ? zoomDe(d, x, cerca.ancho_km) : 1, acerca = !!cerca && zz > 1.2 && !mira.lejos, zk = acerca ? zz : 1;
```

Cada cambio ahí cuesta más y rompe más. Aprobado por Pedro el 2026-12-21 («ok, me late, haz un plan»).
Ningún cambio se ve en la app. Un commit por fase.

## La regla (para todo JS nuevo o que se toque)

- Renglones de máximo 140 caracteres.
- Un paso por renglón: una declaración por `const`/`let`, sin encadenar con comas.
- Nombres que digan qué son (`zoom`, `viewBox`, `route`), en inglés; una letra solo para índices de un ciclo corto.
- Comentario arriba del renglón, no al final de uno largo.
- Sin herramientas nuevas en el sitio (nada de librerías). No se usa un formateador automático: no arregla los
  nombres y deja un diff gigante que choca con sesiones en paralelo.

Quedan fuera los **catálogos de dibujos**, que son datos y no lógica: `viaje_dibujos.js`, `vestuario.js`,
`escenas_*.js`, `iconos.js` (generado), `corredor.js` en su parte de trazos.

## Fases

**J1. El candado** — `tests/test_js_estilo.py`: cuenta por archivo de `site/*.js` los renglones de más de 140
caracteres y los compara con `tests/js_estilo_base.json` (la foto de hoy). Falla si un archivo **sube** su cuenta o si
un archivo nuevo trae alguno; al bajar, se actualiza la base en el mismo commit. Los catálogos de dibujos van en una
lista de excepciones dentro de la prueba. La regla de arriba se agrega a AGENTS.md § 4 (dos renglones).

**J2. `viaje_mapa.js`** — se hace dentro de `docs/PLAN_MAPA.md` fase M1 (es el archivo que más se va a tocar).

**J3. `viaje.js` y `viaje_pasaporte.js`** — después de M3 del mapa (ya sin los modos de zoom, queda menos que reescribir).

**J4. `componentes.js`** (1,270 renglones, 25 muy largos) — de paso se parte por tema como se hizo con `viaje.js`
(receta «Archivo nuevo de `site/`»).

**J5. `vista_progreso.js`, `vistas.js`, `vista_grupo.js`, `bailes.js`**.

En cada fase: reescribir sin cambiar lógica, las pruebas de ese archivo pasan **sin tocarlas**, suite completa, subir
`VERSION` de `sw.js`. Si al reescribir aparece un bug, va aparte: primero su prueba, luego el arreglo, en otro commit.

Lo demás se limpia cuando se toque: el candado de J1 impide que empeore.
