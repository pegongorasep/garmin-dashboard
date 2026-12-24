# PLAN_PULIDO: que se sienta fluida y con carácter

Acordado con Pedro el 2026-12-23, tras la revisión de diseño posterior al rediseño (`docs/PLAN_REDISENO.md`, ya en vivo, sw v369).
Pedro aprobó los 16 puntos y pidió construir todo, publicando por tandas para ir viendo el avance.

## Por qué

La app ya tiene con qué tener carácter (el monito, el viaje, la voz de «ahí la llevas»), pero el personaje vive en cajitas, en
Viajes lo importante es lo más chico y la app se mueve a saltos: nada responde al dedo, las pantallas cambian de golpe y las
cosas aparecen de la nada. Meta: sencilla, pulida y con personalidad; nunca abultada.

No se toca: altura fija (elegir no cambia alturas; solo expandir/colapsar), todo cerrado por defecto, sin rachas ni regaños,
sin librerías de JS, colores y tiempos solo con tokens, lógica en Python, Lexend, el verde como acento y mango solo para festejar.
Toda animación respeta `prefers-reduced-motion` (sin movimiento: el estado final, al instante).

## Cómo se ejecuta

Sonnet ejecuta una fase por commit local (nombre de la fase en el mensaje); Fable revisa. Cada fase que toque `site/` sube
`VERSION` en `site/sw.js` y sus aserciones. Textos en `i18n/es.yaml` y `en.yaml`, regenerando `site/i18n/*.json`.
Se publica (push + `web.yml` en segundo plano) al terminar P2, P4 y P6; las apps salen al final (P7) como 1.1.0.
Cada fase trae sus pruebas; la suite completa pasa antes de cada commit.

## Fases

### P1 · Responde al dedo, y tres tiempos
- Tokens de movimiento en `diseno/tokens.json` (regenerar con `scripts/tokens.py`): tres duraciones (`rapido` ~120 ms para
  presionar, `normal` ~220 ms para abrir/cerrar y cambiar de pantalla, `festejo` ~500 ms) y dos curvas (salida suave y rebote).
  Las duraciones sueltas de `site/*.css` (150, 180, 200, 220, 260, 300 ms…) pasan a esos tokens; los festejos y las escenas
  del mapa (`mv-*`, `cel-*`) conservan sus tiempos propios.
- Estado «presionado» (`:active`) en todo lo que se toca: `.boton` (todas sus variantes), `.boton-ico`, pestañas de abajo,
  `.segmento button`, `summary` de los desplegables, tarjetas que son liga, renglones tocables, `.chc-btn`, `.card-mas`,
  pastillas del selector de viajes. Una sola receta: se hunde un poco (escala ~0.97) y se oscurece apenas, en `rapido`.
  Sin cambiar tamaños ni pesos de letra.
- Huecos de `prefers-reduced-motion`: `.gm-mas.gm-pulso`, `.gm-baila`, `.v-yo-mas.v-pulso`, el retraso de `.cargando.pagina`.

### P2 · Nada aparece de la nada
- Desplegables (`DS.desplegable`, `DS.botonDespliega`, `details` nativos): abrir y cerrar con animación de altura en `normal`
  (misma técnica que `.sn-panel`, `grid-template-rows 0fr→1fr`, o `::details-content` donde exista), sin romper «cerrado por defecto».
- Diálogos (`DS.dialogo`, `dialogoVersion`, el de escenas): entran subiendo desde abajo con el fondo fundiéndose, y salen igual.
- Avisos pasajeros (`avisarAccion`, `aviso-pasajero`, `banner-cambio`): entran y salen deslizándose; nunca se quitan de golpe.
- Contenido que reemplaza una carga: siempre con el fundido corto que ya usa `DS.sustituye`.
- **Publicar** al terminar P2.

### P3 · Cambiar de pantalla sin brincos
- `mostrarVista` (`site/vistas.js`): fundido corto entre vistas (View Transitions donde exista; si no, opacidad), en `normal`.
- Recordar el scroll de cada pestaña principal: volver a Viajes o a Entreno te deja donde ibas; entrar a una pantalla nueva empieza arriba.
- Viajes ya no se rearma en cada visita: `renderSencillo` solo repinta si cambiaron los datos (misma huella), así no parpadean las siluetas.
- La pestaña activa de abajo cambia con transición (color y fondo), no de golpe.

### P4 · Cargas con silueta y chat al instante
- Siluetas (esqueletos con su espacio reservado) en lugar del logo con frase en: panel de chat, Mis actividades, caja de viaje
  en Progreso, página del grupo, feed/persona y monito. El logo de carga queda solo para el arranque de la app.
- Chat (grande y chico): el mensaje aparece al enviarlo, en estado «enviando» (atenuado); al confirmar el servidor queda firme;
  si falla, se marca con «No se envió · Reintentar» y no se pierde el texto. Los mensajes nuevos entran con una animación corta.
- Jalar para actualizar (web): hay una forma de volver a pedir los datos y repintar sin recargar toda la página
  (la usan las apps en P7).
- **Publicar** al terminar P4.

### P5 · Viajes: lo importante, grande
- Tarjeta del avance: el titular es «Te faltan N km para <ciudad>» con el número grande; «Tu viaje a <ruta>» pasa a etiqueta chica.
  El saludo se funde con el avance («Ana, te faltan 17 km para Dzibilchaltún»); sin ruta, el saludo invita a empezar.
  Python arma las frases (`web/viajes_orden.py` / lo que ya calcula `ui.viaje.falta`), el JS solo pinta.
- Una sola acción principal por pantalla. Crear grupo, unirse y empezar el viaje propio salen de un «+ Nuevo viaje» al final del
  selector de viajes (abre un diálogo con las tres opciones); las pastillas sueltas del fondo desaparecen.
  «Anotar caminata» deja de competir como segundo botón verde cuando ya hay una acción principal arriba (pasa a secundaria).
- Huecos: el espacio vacío entre el saludo y el chat, y la media tarjeta en blanco de «primeros pasos», se cierran sin romper
  la altura fija (el espacio reservado debe ser el del contenido real).
- Palabras: «invitación» en todos lados (no «liga»); «Camina o corre con tus amigos»; el «+» junto a «Hoy te toca…» lleva
  texto o etiqueta clara de lo que hace. «Esta semana…», «Tu primer sello…» y «Ver pasaporte» se agrupan en un bloque ordenado.

### P6 · Un solo personaje
- El monito por defecto (sin ropa elegida) se viste como el del logo: cabeza turquesa, banda blanca, playera mango.
  Quien ya eligió ropa o color la conserva; los colores por persona del grupo siguen distinguiendo las cabezas.
- Marca dentro de la app: el monito suelto, sin cuadro azul, en el encabezado, la carga, la landing y las plantillas de `web/`
  (`scripts/iconos_pwa.py` genera la variante suelta para claro y oscuro). El cuadro queda solo para íconos (PWA, tiendas, favicon).
- Primeros pasos: las cinco barras de zonas se van; el avance se cuenta con cinco sellos del pasaporte (o huellas) que se van
  estampando. Misma lógica y mismas alturas.
- El monito grande deja el bloque verde plano: un horizonte sencillo con el dibujo del siguiente lugar del viaje
  (los de `site/viaje_dibujos.js`); sin viaje, un horizonte neutro.
- **Publicar** al terminar P6.

### P7 · Apps nativas y versión 1.1.0
- Android: el splash se queda hasta el primer pintado de la web (`setKeepOnScreenCondition`) y el WebView nace con el color
  de fondo del tema: un solo paso de arranque, sin pantalla lisa ni destello.
- Jalar para actualizar (Android e iOS): pide a la web que refresque sus datos (P4) en vez de recargar toda la página;
  si la web no contesta, recarga como hoy.
- Vibración corta (háptica) al tocar acciones clave y en los festejos: la web avisa por el puente (`AhiApp`), contrato nuevo en
  `docs/CONTRATO_APP.md`; sin app, no pasa nada.
- Capturas nuevas de las dos tiendas (ya con P1–P6), ícono y gráfico de Play, y release 1.1.0 en las dos plataformas:
  TestFlight y App Store (retirar la 1.0 de revisión y mandar la 1.1.0, decidido por Pedro), y prueba cerrada de Play.

## Fuera de este plan
- Rediseñar Entreno, Plan o Progreso (se revisan con las capturas nuevas; lo que salga va a otro plan).
- Tamaño de letra y nuevas rutas o dibujos.
