# Plan: pulido de producto y diseño (acordado 2026-12-24, solo local hasta que Pedro diga)

Sale de la revisión con 115 capturas (corrida 4). Pedro aprobó todo con tres ajustes suyos (F1, F2 y el tema). Un commit local por fase.
Nada se publica. Reglas de siempre: lógica en Python, JS solo pinta, textos por i18n es+en, altura fija, tokens, subir `VERSION` de `site/sw.js`.

## F1 Festejos: solo lo reciente
- Solo se festeja solo (sin que la persona lo pida) lo ganado **hoy o ayer** (fecha local de la persona). Lo más viejo se marca visto en silencio
  y se queda en el pasaporte. Vale igual al instalar la app o entrar en un teléfono nuevo: nunca «ganaste 11 cosas» de hace un mes.
- Si hay varios recientes, sale **uno** (el más nuevo); los demás recientes quedan vistos.
- La escena del festejo ocupa la pantalla (sin media pantalla vacía arriba) y al cerrarla la página responde (bug: se quedaba sin responder).

## F2 Registrar a mano, escondido; premio al llegar kilómetros
- La forma correcta de usar la app es con reloj o con el teléfono, no a mano. «Registrar caminata/actividad» deja de ser botón en Hoy, Tu viaje y
  Entreno: queda como entrada del menú («Anotar a mano») y, solo para quien **no tiene ninguna fuente conectada**, una liga chica bajo la tarjeta.
- Para quien no tiene fuente, el botón principal es conectar reloj o teléfono (lo que ya existe para eso).
- Momento de premio: cuando hay kilómetros nuevos desde la última visita (lleguen del reloj, del teléfono o a mano), el monito avanza en la
  línea y sale «+2.5 km» una vez. Respeta `prefers-reduced-motion`. Python decide el dato (`km nuevos`), el JS solo lo anima.
- Guardar en Ajustes/Perfil confirma con el aviso (toast) que ya existe en componentes.

## F3 Pantalla del grupo y navegación
- Título de llegada sin «· versión caminata» (la versión va en el renglón chico). El rótulo de arriba dice el nombre del grupo, no «Ahí la llevas».
- Quitar el renglón «Ve el mapa del grupo · Tu parte…» cortado: queda «Tu parte: 34.7 km» completo y «100 de 100 km»; «Cuenta desde que
  entraste» pasa a la página del viaje.
- Reaccionar desde la lista «Últimas corridas y caminatas» de Hoy (sin pasar por «Ver todas»).
- Tema claro/oscuro: sale de la barra de arriba y va como primer renglón del menú. Iconos del menú que correspondan (campana para
  Notificaciones, descarga para Instalar app, salida para Salir, monito para Mi monito, persona para Tu perfil); si falta un icono se agrega a la
  fuente de iconos y se regenera.
- Textos cortados: botones «Hacer la ida/el regreso…», chip «Mérida → Campec…», «Anotar una medición…», mensaje bajo «← Viajes» en el chat,
  7.º emoji de reacciones.
- Chat: los avisos automáticos del mismo día se juntan en un renglón («Hoy caminaron Maru, Gaby y Toño · 9.8 km»); llegadas y entradas siguen
  aparte. Al tocar, se despliega el detalle.

## F4 Un solo Ajustes
- «Tu perfil» y «Ajustes» se vuelven una pantalla «Ajustes» con lista de renglones por grupo (Tú · Avisos · Entrenamiento · Avanzado), en vez de
  10 pastillas. A quien solo camina no se le muestra Mis zonas, Plan, Coach, InBody ni Conectar IA (siguen existiendo por URL).
- La pastilla «Plan» ya no abre el asistente viejo de GitHub/«Tu key» a quien no tiene tubo.
- Unidades: se cambia en un paso, con el control de segmento de la app. El texto de tamaño de letra dice dónde se cambia de verdad.
- Primer día: la lista de pasos queda en 3 para quien camina (elige tu viaje, conecta reloj o teléfono, únete a un grupo).

## F5 Pasaporte con personalidad
- Cada lugar con su color (paleta de sellos en tokens, clara y oscura), formas variadas como hoy. Nombres completos (texto en arco que se
  ajusta o dos renglones).
- Marcas claras y sin caritas tristes: personal vs grupo (silueta de una persona / varias), corriendo vs caminando (icono de correr / caminar).
  Leyenda corta arriba. El sello de oro lleva su nombre.

## F6 Voz, letra y color
- Pasada de textos fríos: «Caminar · a mano», fechas ISO en frases, saludo de Entreno (una frase; el detalle plegado), estados vacíos de
  Progreso, wordmark en minúsculas en la portada.
- Escala de letra: 5 tamaños de token (sin 12.5/13.5 sueltos); 600 solo para títulos y el dato principal, cuerpo en 400.
- Lo que es premio usa el amarillo de festejo (aviso «Ganaste una mascota»); el verde menta queda para «listo/bien».
- Animaciones: duraciones sueltas de interfaz pasan a los tres tokens (120/220/500 ms); las escenas del mapa no se tocan.

## No entra
Apps nativas, archivos de `stable`, rutas y niveles (plan aparte), tarjeta de sueño (revisión aparte).

## F7 Tarjeta de sueño (revisada en la cuenta de Pedro, 2026-12-24)
- Arriba, **una frase de veredicto** en lenguaje llano decidida en Python con las tres medidas («Dormiste bien y tu cuerpo está descansado»,
  «Noche corta: hoy tómalo suave»…); las tres barras quedan como detalle.
- Si la última noche con datos no es la de anoche, decirlo («Última noche con datos: lunes 21 dic») en vez de mostrarla como si fuera hoy.
- Nombres llanos con la sigla al lado: «Pulso en reposo», «Variabilidad del pulso (HRV)». La etiqueta alto/bajo dice si es bueno o no
  (color y palabra: «bien», «normal», «atención»), no solo la dirección; hoy «alto» y «bajo» salen igual de azules.
- Mismo orden de medidas en la tarjeta y en el detalle. En el detalle, la primera fecha del eje sale cortada («v»).
