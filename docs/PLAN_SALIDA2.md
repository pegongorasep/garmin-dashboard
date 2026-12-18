# Plan: salida 2 (acordado con Pedro el 2026-12-18)

Contrato app ↔ web: `CONTRATO_APP.md` (lo nuevo de aquí se anota ahí). Código y comentarios en inglés.

**S1 App: arreglos y salida en curso.** Sin la barra negra de título (tema sin ActionBar, fondo de marca). Ícono: el logo del mismo
tamaño exacto que el de la web; el aro dorado en la mera orilla del círculo visible (`scripts/iconos_pwa.py --variant app`).
Franja nativa arriba del WebView mientras hay salida en curso: «● Salida en curso · 23:41 · 3.2 km · Volver ›» (en vivo; tocarla abre la salida).
`AhiApp.salir()` con una salida en curso la abre, nunca empieza otra. En la pantalla de salida, arriba a la izquierda «← Ir a la app (la salida sigue)».

**S2 App: mapa de la salida.** Semáforo GPS junto al tiempo: verde (precisión ≤ 10 m y punto en los últimos 3 s), amarillo (10–20 m o 3–10 s),
rojo (> 20 m o > 10 s sin punto). Escala abajo a la izquierda (50/100/200/500 m, 1/2 km según el zoom; ranura fija). Ruta coloreada por ritmo,
relativa a la propia salida (lento → rápido, colores de la marca), en vivo y en el resumen con leyenda chica. Tramos sin señal: punteados y grises.

**S3 Web: paquete del monito.** `GET /api/app/monito` (cookie `sesion`): `{hash}` barato; con `?bajar=1` el paquete: página `monito_salida.html` +
`corredor.js`, `vestuario.js`, tokens (los mismos archivos de `site/`, sin copias), foto (data URL), zonas `[{id, nombre, viste}]` (lo puesto en cada
zona con algo ganado, como «Mi monito») y `zona_inicial` (la del viaje personal; si no hay, el primer viaje de grupo). `hash` = dibujos + foto + puesto
por zona. La página expone `AhiMonito.poner({zona, pose: quieto|camina|corre, lado: izq|der})`. Sin consultas de más; pruebas.

**S4 App: el monito en la salida.** Baja el paquete al abrir la app y al tocar ▶ (pregunta el hash; nunca hace esperar la salida; si termina a media
salida, cambia solo). Lo guarda en una carpeta propia y lo reemplaza de un jalón (nunca a medias). Una ventanita WebView transparente sobre el
caminito carga la página **desde el celular** y sigue la posición; la app le manda `poner`. Tocar al monito: lista nativa de zonas (del paquete);
recuerda la última elegida. Sin paquete: el monito nativo de antes.

**S5 App: fondo de Google Maps en el mapa de la salida.** Calles de Google Maps (estilo oscuro apagado, `res/raw/map_style_dark.json`) detrás de lo que ya se dibuja; el mapa es pasivo (sin gestos), la cámara sale de nuestro encuadre en cada cuadro (`MapCamera`: mismo centro y mismos metros por dp) y el pellizco sigue siendo el nuestro. Sin internet o sin llave se ve el fondo oscuro de antes. La llave vive solo en `apps/android/local.properties` (`MAPS_API_KEY`), restringida a paquete + SHA-1; nada nuevo en el servidor ni en la web.

**S6 App: gestos del mapa y pantalla «Listo» directa.** Pellizco que acumula sin brincar (solo se pega al auto al soltar), arrastre con un dedo (zoom de 100 m hasta 2× el cuadro; la ruta nunca sale por completo), en vivo el mapa sigue al corredor hasta que se arrastra y aparece «Centrar» (doble toque también regresa); en el resumen, «Ver todo». Sin pantalla intermedia: ▶ abre la salida ya en estado Listo (permiso de ubicación pedido al abrir, GPS calentando sin guardar nada, ▶ siempre activo con «Buscando GPS…», batería y notificaciones como avisos chicos en esa pantalla).
