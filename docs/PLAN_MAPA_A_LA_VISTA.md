# Plan: el mapa, el pasaporte y el video de salida a la vista (2026-12-01)

Muestra aprobada: `docs/muestras/mapa_a_la_vista.html` (v2).

## Requisitos acordados

- Regla única: el mapa lineal es la vista rápida y el mapa completo está siempre a un toque, con un renglón
  «Ver mapa completo ›» al pie de la tarjeta (altura fija).
- **Hoy**: la tarjeta lineal personal y las de grupo llevan ese renglón (sustituye el «Ver mapa ›» chico de arriba).
- **Tus grupos (lista)**: cada grupo es un renglón ligero: caritas (`cabezas`), nombre y una línea corta
  («Rumbo a Mérida · 62 %», o la de hoy sin viaje). Ya no lleva la tarjeta lineal. Tocar abre el grupo.
- **Página del grupo**: primero «Corren juntos», debajo la tarjeta lineal del viaje del grupo con «Ver mapa completo ›»
  (sustituye el renglón con globito). Sin viaje: quien administra ve «Elegir ruta»; los demás, «Todavía no eligen ruta».
- **Mapa completo** (personal y grupo): arriba **Mapa | Pasaporte**. El pasaporte es siempre el de quien mira.
- **Pasaporte**: una sola pantalla con dos partes, siempre las dos:
  - «Mi pasaporte»: los sellos ganados, personales y de grupo mezclados (orden de `pasaporte.orden`); sin sellos, el
    estado vacío «Aún no tienes sellos. Termina una ruta para ganar el primero.».
  - «Sellos por ganar»: por país, los huecos con candado o «En camino».
  - Se quita el botón «Ver todos los sellos» (ya no hace falta). Tocar un sello o hueco sigue diciendo su detalle.
- **Llegada**: la pantalla de llegada lleva el botón principal «Ver mi pasaporte ›» (lleva a Pasaporte).
- **Video de salida**:
  - Llegada y Sello apagados llevan candado y un renglón fijo debajo: «Llegada y Sello se abren cuando llegues a <lugar>».
  - Tocar uno apagado cambia el renglón (misma altura) a «Se abre al llegar a <lugar> · te faltan N km».
  - Al terminar la salida, encima del último cuadro: «¡Ya saliste! Cada km que corras te acerca a <lugar>. Al llegar
    verás la llegada y ganarás tu sello.» con un botón grande «Ver mi mapa» (cierra). Solo cuando el video salió solo
    (la primera vez), una barrita se llena en 8 s sobre el botón y se cierra solo; al repetirlo con los botones, no.
  - Respeta `sinMovimiento` (sin barrita animada: igual se cierra a los 8 s).
- Altura fija en todo; textos por i18n (es y en); lo que se muestra lo decide Python cuando es dato.

## Fases (un commit cada una; cada una sube `sw.js`)

- **A1 · Hoy y grupos**: renglón «Ver mapa completo ›», lista ligera, página del grupo con la tarjeta lineal y el
  estado sin viaje por rol.
- **A2 · Pasaporte**: dos partes en una pantalla, Mapa | Pasaporte también en el mapa del grupo (la API del viaje de
  grupo manda el `pasaporte` de quien mira), botón principal en la llegada.
- **A3 · Video de salida**: candados, renglón de ayuda, km que faltan, cierre «¡Ya saliste!» con cierre solo la primera vez.
