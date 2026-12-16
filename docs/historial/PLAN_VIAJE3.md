# Plan Tu viaje 3: escenas de todas las ciudades, regreso y sello con número

Acordado con Pedro el 2026-11-29. Sigue a `docs/historial/PLAN_VIAJE2.md` (V7–V10 publicados; la V11 de ese plan queda absorbida aquí).
Flujo de siempre: una fase = un agente Sonnet nuevo = un commit = se publica; Opus revisa. Nada de una fase empieza sin la anterior publicada.

## Lo que se acordó

1. **Pasar de una escena a la otra**: en el reproductor, un botón «Ver la llegada» / «Ver la salida». En la app solo aparece si la otra está
   desbloqueada (antes de terminar la ruta no hay botón a la llegada). En /diseno siempre.
2. **/diseno**: la lista de escenas pasa a ser una lista de ciudades (dibujo de la ciudad + su nombre, p. ej. «Mérida»). Al tocar una ciudad
   se abre un panel donde se elige Salida o Llegada y Una persona o Grupo, y un botón para verla.
3. **28 escenas**: las 14 ciudades tienen salida y llegada, aunque hoy no se usen todas (las usa el regreso). Salida y llegada se ven
   distintas en la luz y en lo que pasa (tabla abajo). Los lugares de paso (Valladolid, Leiden…) no llevan escena.
4. **Regreso**: se desbloquea al terminar la ida de esa ruta; es opcional. Cuenta desde cero y mide lo mismo; en el mapa el corredor va al
   revés; salida = la ciudad destino, llegada = la ciudad de inicio. Abandonar un regreso guarda sus km aparte de los de la ida. Tras la
   primera ida, cada vez se escoge libremente «Hacer la ida» o «Hacer el regreso». En grupo: el grupo debe haber terminado la ida y elige
   quien administra. Las rutas de vuelta completa (Vuelta a la península, Vuelta a Holanda) no tienen regreso.
5. **Sello**: uno por ruta, que cambia. Normal mientras solo haya idas; **dorado** (doble aro y ⇄) con al menos una ida y un regreso.
   Número: normal ×N = idas; dorado ×N = viajes redondos = el menor entre idas y regresos. El número sale solo desde 2.
   Al tocarlo: «X idas · Y vueltas» y se pueden repetir sus escenas (las cuatro, o dos si no hay regreso). Rutas de vuelta completa: sello
   normal ×N y «Completada N veces».

| Lo que llevas | Sello |
|---|---|
| 1 ida | normal (detalle «1 ida · 0 vueltas») |
| 5 idas | normal ×5 |
| 5 idas + 1 regreso | dorado, sin número |
| 5 idas + 3 regresos | dorado ×3 |

## Las 28 escenas

Regla: **salida = de mañana** (amanecer o luz suave; el lugar despierta y el corredor se va). **Llegada = de tarde o de noche** (atardecer,
luces; el lugar festeja). Cada escena tiene una cosa que se mueve propia del lugar. Hechas: salida de Mérida y llegada a Chichén.

| Ciudad | Salida (mañana) | Llegada (tarde/noche) |
|---|---|---|
| Mérida | ✔ catedral | Paseo de Montejo de noche, faroles y fuegos artificiales |
| Progreso | el muelle largo al amanecer, pelícanos que despegan | faro encendido al atardecer, el haz gira sobre el mar |
| Izamal | convento amarillo de mañana, la calesa pasa | arcos del convento con faroles, papel picado que se mueve |
| Chichén Itzá | pirámide al alba, pájaros que salen volando | ✔ la serpiente de luz baja por la escalera |
| Campeche | murallas y casas de colores de mañana, banderines | baluarte con el mar al atardecer, el sol se mete |
| Cancún | playa turquesa al amanecer, olas suaves | playa de noche con luna y palmeras que se mecen |
| Bacalar | laguna de siete colores de mañana, muelle de madera | laguna al atardecer, hamaca y luciérnagas |
| La Haya | Binnenhof con el estanque y la fuente | playa de Scheveningen al atardecer, muelle y rueda de la fortuna que gira |
| Keukenhof | franjas de tulipanes de mañana, mariposas | tulipanes al atardecer, pétalos que vuelan |
| Kinderdijk | molinos junto al canal con neblina de mañana, aspas que giran | molinos contra el atardecer reflejados en el agua |
| Ámsterdam | casas angostas, puente y bicis de mañana | canal de noche con el puente iluminado y una barca |
| Giethoorn | casas con techo de paja y puentecitos de mañana, patos | barca en el canal al atardecer, faroles en las casas |
| Maastricht | puente de piedra sobre el río de mañana | el puente iluminado de noche, reflejos en el río |
| Groninga | torre Martini y la plaza de mañana, palomas | la torre de noche, campanas que suenan (ondas) |

## Etapas y fases

### Etapa 1: botón entre escenas y /diseno nuevo
- **V11**: botón para pasar entre salida y llegada (reproductor `site/escenas.js`: opción para la otra escena; `viaje.js` solo la pasa si
  está desbloqueada, en el mapa y en el pasaporte). /diseno: lista de las 14 ciudades con su dibujo y nombre; panel con Salida/Llegada y
  Una persona/Grupo. Los datos de muestra de las 14 ciudades salen de los yaml (no a mano). sw +1.

### Etapa 2: los dibujos (aquí se detiene para que Pedro los vea en /diseno)
Cada fase registra sus escenas, sus colores en `diseno/tokens.json` y se publica; las escenas nuevas también salen en la app donde ya se
usan (las llegadas de hoy). Ritmo, zonas libres y reproductor iguales a V10.
- **V12a**: Yucatán 1: llegada de Mérida, salida y llegada de Progreso e Izamal, salida de Chichén (6).
- **V12b**: Yucatán 2: salida y llegada de Campeche, Cancún y Bacalar (6).
- **V12c**: Holanda 1, archivo nuevo `site/escenas_holanda.js`: salida y llegada de La Haya, Keukenhof y Kinderdijk (6).
- **V12d**: Holanda 2: salida y llegada de Ámsterdam, Giethoorn, Maastricht y Groninga (8).
- **Alto**: Pedro revisa las 28 en /diseno. Se corrige lo que pida antes de seguir.

### Etapa 3: sello con número
- **V13**: migración 0032: `sellos.idas` (por defecto 1; las de hoy se llenan contando las vueltas terminadas de sus tramos) y
  `sellos.regresos` (0). Cada llegada suma (personal y grupo). Python decide `dorado`, `numero` (solo desde 2) y el texto del detalle; el
  pasaporte lo pinta (doble aro y ⇄ cuando es dorado). Sin regreso todavía, todos salen normales.

### Etapa 4: el regreso
- **V14a** (Python, sin pantalla): migración 0034: `viaje_tramos.sentido` y `viajes.sentido` («ida» | «regreso»; nulo = ida). Los km
  previos, la llegada, abandonar y los lugares van por ruta y sentido. `POST /api/viaje/elegir` y el de grupo aceptan `sentido`; el
  regreso solo con la ida terminada y nunca en rutas de vuelta completa. Escenas del regreso: salida-<destino> y llegada-<inicio>. La
  llegada de un regreso suma `regresos` en el sello. La API manda la posición del corredor y hacia dónde mira ya calculadas.
- **V14b** (pantalla): en la ruta con la ida hecha, «Hacer la ida» y «Hacer el regreso»; en camino se ve «Regreso a Mérida»; el mapa con el
  corredor al revés; escenas del regreso que salen solas igual que las de ida (una vez por teléfono, con su propia llave); abandonar en ⋯;
  grupo: solo admin; la tarjeta de Hoy también va al revés. Pasaporte: repetir las cuatro escenas.

En el código se usa **«regreso»** (no «vuelta», que ya significa «ruta completada una vez» en `dashboard/viaje.py`). En pantalla se dice
«regreso» al escoger y «vueltas» en el detalle del sello, como lo pidió Pedro.

## Cómo se comprueba
Pruebas de cada fase; Chrome sin pantalla a 320 y 500 px, claro y oscuro, sin errores de consola; sin capturas. No se verifica: cómo se ven
en un teléfono real ni Safari (lo prueba Pedro).
