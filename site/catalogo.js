await cargarIdioma("es");   // los componentes traen sus textos del catálogo i18n (el /diseno es del admin: en español)
/* Catálogo: cada componente de componentes.js con datos de ejemplo. Aquí no hay lógica: solo se llaman las mismas
   funciones que usa la app (DS.*). Los textos y números son inventados. */

// --- tema claro / oscuro (data-theme en <html>, igual que la app) ---
function ponerTema(t) {
  document.documentElement.setAttribute("data-theme", t);
  document.querySelector('meta[name="color-scheme"]').setAttribute("content", t);
  try { localStorage.setItem("tema", t); } catch (e) { /* sin almacenamiento: vale solo esta visita */ }
  ponerColorBarra();
  pintarTop();
}
function pintarTop() {
  const claro = document.documentElement.getAttribute("data-theme") === "light";
  document.getElementById("cat-top").replaceChildren(
    h("h1", {}, "Sistema de diseño"),
    DS.botonIco(claro ? "luna" : "sol", `Cambiar a tema ${claro ? "oscuro" : "claro"}`, { onclick: () => ponerTema(claro ? "dark" : "light") }));
}
pintarTop();

// --- datos de ejemplo ---
const LPM = { Z1: [112, 137], Z2: [138, 150], Z3: [151, 163], Z4: [164, 176], Z5: [177, 190] };
const NOMBRE_ZONA = { Z1: "Z1 muy suave", Z2: "Z2 base", Z3: "Z3 tempo", Z4: "Z4 umbral", Z5: "Z5 máximo" };
const rep = (k, ...bloque) => Array.from({ length: k }, () => bloque).flat();
/** Rachas con lpm por zona, como las manda Python: una por tramo. */
const rachasDe = (tramos) => tramos.map(([min, zona, opc]) => ({ min, zona, lpm: LPM[zona], opcional: !!opc }));
const leyendaZonas = (tramos) => DS.leyenda(["Z1", "Z2", "Z3", "Z4", "Z5"].filter((z) => tramos.some((t) => t[1] === z))
  .map((z) => [`var(--g${z.slice(1)})`, NOMBRE_ZONA[z]]));
const fechaIso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const semana = (i, desde = new Date(2026, 8, 7)) => { const f = new Date(desde); f.setDate(f.getDate() + 7 * i); return f; };

// --- armado por grupos ---
const GRUPOS = { "Tu viaje": [], "Marca": [], "Contenedores": [], "Controles": [], "Navegación": [], "Datos": [], "Gráficas": [], "Grupo": [], "Celebraciones": [] };   // Tu viaje, arriba: se revisa en el teléfono
/** Un texto como va en la liga: «Navegación» → «navegacion». */
const slugDe = (texto) => texto.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z]+/g, "-").replace(/^-|-$/g, "");
/** Una sección del catálogo: grupo, nombre, función de DS, qué es y los ejemplos. */
function def(grupo, nombre, fn, que, ...ejemplos) {
  let id = `c-${slugDe(fn)}`;
  while (Object.values(GRUPOS).some((l) => l.some((b) => b.id === id))) id += "-b";   // cada liga abre su bloque
  GRUPOS[grupo].push({ id, titulo: h("h3", {}, nombre, h("code", {}, fn), botonLiga(id, nombre)),
    cuerpo: [h("p", { class: "que" }, que), h("div", { class: "muestra" }, ...ejemplos)] });
}
/** El icono junto a un título: al tocarlo copia la liga que abre justo eso. No abre ni cierra nada; cambia un momento a ✓ (o a ✕ si
 *  el navegador no dejó copiar). */
function botonLiga(ancla, nombre) {
  const etiqueta = `Copiar la liga de ${nombre}`;
  let vuelta = 0;
  const b = DS.botonIco("liga", etiqueta, { onclick: async (ev) => {
    ev.preventDefault();   // dentro de un <summary>: el toque no es para abrirlo
    ev.stopPropagation();
    let bien = true;
    try { await navigator.clipboard.writeText(`${location.origin}/diseno?abre=${ancla}`); } catch (e) { bien = false; }
    const pon = (icono, texto) => { b.replaceChildren(DS.ico(icono)); b.setAttribute("aria-label", texto); };
    pon(bien ? "check" : "cerrar", bien ? "Liga copiada" : "No se pudo copiar la liga");
    clearTimeout(vuelta);
    vuelta = setTimeout(() => pon("liga", etiqueta), 1600);
  } });
  b.classList.add("cat-liga");
  return b;
}
const ABIERTOS = 3;   // al abrir un grupo, sus primeros bloques ya vienen abiertos
/** El bloque, que se abre al tocar su nombre; el único de su grupo (`solo`) va a la vista. */
function nodoBloque({ id, titulo, cuerpo }, solo, abierto) {
  if (solo) return h("section", { class: "comp", id }, titulo, ...cuerpo);
  const d = h("details", { class: "comp", id }, h("summary", {}, titulo, DS.ico("flecha-abajo")), h("div", { class: "cat-cuerpo" }, ...cuerpo));
  if (abierto) d.open = true;
  return d;
}
/** Un grupo cerrado con cuántos bloques trae. Su nombre se queda pegado arriba; al cerrarlo desde ahí, la página vuelve a él. */
function nodoGrupo(nombre, bloques) {
  const g = h("details", { class: "cat-grupo" },
    h("summary", {}, h("h2", {}, nombre, botonLiga(slugDe(nombre), nombre)), h("span", { class: "cat-cuenta" }, bloques.length), DS.ico("flecha-abajo")),
    h("div", { class: "cat-cuerpo" }, bloques.map((b, i) => nodoBloque(b, bloques.length === 1, i < ABIERTOS))));
  g.addEventListener("toggle", () => { if (!g.open && g.getBoundingClientRect().top < 0) g.scrollIntoView(); });
  return g;
}
/** La liga compartida (`?abre=`): un grupo, o un bloque (se abren su grupo y él), queda abierto y a la vista. `nodos`: [[nombre, bloques,
 *  nodo]]; lo que no exista no hace nada. */
function abrirPedido(nodos, pedido) {
  for (const [nombre, bloques, g] of nodos) {
    const i = bloques.findIndex((b) => b.id === pedido);
    if (slugDe(nombre) !== pedido && i < 0) continue;
    g.open = true;
    const destino = i < 0 ? g : g.querySelectorAll(".comp")[i];
    if (i >= 0) destino.open = true;
    destino.scrollIntoView();
    return;
  }
}

// Marca
def("Marca", "Marca", "DS.marca()",
  "El monito suelto, sin el cuadro azul (logo-suelto.svg, de scripts/iconos_pwa.py; contorno azul para leerse en claro "
    + "y en oscuro) y el nombre.",
  DS.marca());
def("Marca", "Cargando", "DS.cargando()", "El monito aparece (cabeza, diadema, carita) y saluda mientras llegan los datos. Con { pagina: true } queda al centro de la pantalla (carga inicial).", DS.cargando("Armando tu semana…"));
def("Marca", "Error de carga", "DS.errorCarga()", "Cuando data.json no llega.",
  DS.errorCarga({ texto: "Revisa tu conexión y vuelve a intentar. Si sigue igual, puede que tu repo no haya subido datos hoy.", detalle: "data.json: 404" }));

// Contenedores
def("Contenedores", "Avatar", "DS.avatar()", "Foto de la persona, o un círculo con sus 2 iniciales; el color es estable (seis tokens).",
  ...[0, 1, 2, 3, 4, 5].map((c) => DS.avatar({ iniciales: ["AL", "PG", "MR", "JC", "SV", "LT"][c], color: c })),
  DS.avatar({ iniciales: "AL", color: 1, grande: true }));
def("Contenedores", "Tarjeta", "DS.tarjeta()", "Contenedor base con título.",
  DS.tarjeta({ titulo: "Tu semana" }, h("p", { class: "mu" }, "Todo lo demás se arma dentro de tarjetas.")),
  DS.tarjeta({ titulo: "Carrera de hoy", clase: "carrera" }, h("p", { class: "mu" }, "Con raya de color a la izquierda.")),
  DS.tarjeta({ titulo: "Tus corridas", accion: { href: "#", etiqueta: "Registrar actividad" } }, h("p", { class: "mu" }, "Con «+» en el encabezado: 44 px de toque sin cambiar la altura.")));
def("Contenedores", "Aviso", "DS.aviso()", "Aviso con fondo: atención, bien o problema.",
  DS.aviso({ clase: "warn", titulo: "Duerme un poco más", texto: "Tu recuperación viene baja hace 3 días." }),
  DS.aviso({ clase: "ok", texto: "Plan al día." }), DS.aviso({ clase: "warn", simbolo: "!", texto: "Con botón «Entendido» cuando se puede cerrar.", onEntendido: () => {} }), DS.aviso({ clase: "bad", titulo: "No se pudo guardar", texto: "Intenta otra vez." }));
def("Contenedores", "Confirmación", "DS.confirmacion()", "Antes de una acción que borra o pierde datos.",
  DS.confirmacion({ titulo: "¿Rehacer el plan desde la semana 7?", texto: "Las sesiones de esas semanas que editaste a mano se pierden:",
    lista: ["Semana 7 · Z2 #2 (30 min)", "Semana 8 · Intervalos"], nota: "Puedes deshacerlo desde el historial.", confirmar: "Sí, rehacer" }));
def("Contenedores", "Pie", "DS.pie()", "Aviso médico, fuente de datos, privacidad y selector de idioma.", DS.pie({ idiomas: [{ id: "es", texto: "Español" }, { id: "en", texto: "English" }], actual: "es" }));
def("Contenedores", "Banner de cambio", "DS.bannerCambio()", "Alguien más cambió tu plan: ver o deshacer.",
  DS.bannerCambio({ quien: "Pedro", texto: "cambió tu semana 7", cuando: "hace 2 h" }),
  DS.bannerCambio({ quien: "Tu IA", texto: "agregó la carrera «10K Polanco» y ajustó 3 semanas" }));
def("Contenedores", "Fila de historial", "DS.filaHistorial()", "Un cambio del plan: quién, cuándo, qué y Deshacer.",
  DS.tarjeta({}, DS.filaHistorial([
    { quien: "Pedro", cuando: "hoy 10:42", origen: "COACH", texto: "Cambió la sesión Z2 #2 de la semana 7 a 30 min.", nuevo: true },
    { quien: "Tú", cuando: "ayer 21:05", origen: "WEB", texto: "Agregaste la carrera 10K Polanco (10 ene 2027)." },
    { quien: "Tu IA", cuando: "20 nov", origen: "IA", texto: "Repitió la semana 5.", deshecho: true }])));
def("Contenedores", "Estado vacío", "DS.estadoVacio()", "Cuando todavía no hay datos.",
  DS.tarjeta({}, DS.estadoVacio({ icono: "correr", titulo: "Todavía no hay corridas", texto: "Cuando el reloj suba tu primera corrida, aquí vas a ver tu ritmo y tus zonas." })),
  DS.tarjeta({}, DS.estadoVacio({ icono: "plan", titulo: "No tienes plan todavía", texto: "Elige tu nivel y tus días y armamos tus semanas.", accion: { texto: "Armar mi plan", href: "#" } })));
/** Un estado vacío animado con su botón para volver a verlo (en la app sale una vez por apertura). */
const conRepetir = (vacio) => {
  vacio.classList.add("anim");
  return DS.tarjeta({}, vacio, DS.boton("Ver otra vez", { variante: "sec", chico: true, onclick: () => { vacio.classList.remove("anim"); void vacio.offsetWidth; vacio.classList.add("anim"); } }));
};
def("Contenedores", "Estado vacío con dibujo", "DS.estadoVacio({ arte }) · ARTE", "El dibujo reserva su caja y la liga su ranura. Se anima una vez por apertura y pantalla; la espera se repite. Con «reducir movimiento», todo quieto y completo.",
  conRepetir(DS.estadoVacio({ arte: ARTE.anillo(), titulo: "Tu plan empieza aquí", texto: "Contesta unas preguntas y te armamos las semanas según lo que ya corres.",
    accion: { texto: "Armar mi plan", href: "#" }, secundaria: { texto: "Ver un ejemplo", href: "#" } })),
  DS.tarjeta({}, DS.estadoVacio({ arte: ARTE.anillo({ espera: true }), espera: true, titulo: "Tu plan empieza aquí",
    texto: "Para armarlo a tu medida esperamos a que llegue tu historial.", accion: { texto: "Esperando tu historial…", deshabilitado: true } })),
  conRepetir(DS.estadoVacio({ arte: ARTE.personas({ libres: true }), titulo: "Entrena con tu gente", texto: "Arma un grupo, o abre la liga que te mandaron.", accion: { texto: "Crear un grupo", href: "#" } })),
  conRepetir(DS.estadoVacio({ arte: ARTE.personas(), titulo: "Tu grupo está listo", texto: "Aquí aparecerá lo que entrenen. Invita a quien ya tiene cuenta.", accion: { texto: "Crear liga de invitación", href: "#" } })),
  conRepetir(DS.estadoVacio({ arte: ARTE.grafica(), titulo: "Aquí vas a ver cómo avanzas", texto: "Con tus corridas aparecen tus ritmos, tu volumen y tu intensidad.",
    accion: { texto: "Conectar Garmin", href: "#" }, secundaria: { texto: "Registrar actividad", href: "#" } })),
  DS.tarjeta({}, DS.estadoVacio({ arte: ARTE.grafica({ espera: true }), espera: true, titulo: "Tu historial viene en camino", texto: "En cuanto llegue, aquí aparecen tus gráficas." })));
/** Los primeros pasos como en Hoy, con su botón para volver a ver la animación. */
const pasosConRepetir = (props) => {
  const nodo = h("div", { class: "anim" }, DS.primerosPasos(props));
  return h("div", {}, nodo, DS.boton("Ver otra vez", { variante: "sec", chico: true, onclick: () => { nodo.classList.remove("anim"); void nodo.offsetWidth; nodo.classList.add("anim"); } }));
};
const otrosPasos = [{ texto: "Unirme a un grupo", href: "#" }, { texto: "Agregar mi InBody", href: "#" }];
def("Contenedores", "Cuenta regresiva", "DS.cuentaRegresiva()", "La próxima carrera en Hoy. Con más de 7 días, un renglón de altura fija (ícono, nombre, «Faltan N días», fecha); con 7 o menos, una tarjeta con el número grande. Toda la pieza lleva al Plan.",
  DS.cuentaRegresiva({ modo: "renglon", titulo: "Faltan 31 días", nombre: "10K de Mérida", fecha: "Dom 10 ene" }),
  DS.cuentaRegresiva({ modo: "tarjeta", titulo: "Faltan 5 días", nombre: "10K de Mérida", fecha: "Dom 10 ene", linea: "Te quedan 2 sesiones antes de la carrera" }));
def("Contenedores", "Primeros pasos", "DS.primerosPasos() · DS.sellosPasos() · DS.listaPasos()", "Los 5 sellos del pasaporte en Hoy (la única invitación, al final; arriba mientras no haya ni una actividad): uno entintado por paso hecho, los demás con su hueco punteado y el que sigue se asoma. Grande mientras falte Garmin o llegue el historial; después, compacta de altura fija. El sello nuevo se estampa una vez y con 5 de 5 brincan. Con «reducir movimiento», todo quieto.",
  pasosConRepetir({ vista: "garmin", barras: { hechos: 1, desde: 0, sigue: true, etiqueta: "1 de 5 primeros pasos" }, cuenta: "1 de 5 · ya tienes cuenta", titulo: "Conecta tu Garmin",
    texto: "Tus corridas y tu sueño llegan solos. Necesitas una computadora.",
    acciones: [DS.boton("Conectar", { href: "#" }), DS.boton("Enviarme la guía por correo", { variante: "sec" }), DS.boton("No tengo Garmin", { variante: "texto" })],
    nota: h("p", { class: "pi-msg" }, "\u00a0"), lista: [{ texto: "Armar mi plan", href: "#" }, ...otrosPasos] }),
  DS.primerosPasos({ vista: "historial", barras: { etiqueta: "Los sellos se estampan al llegar tu historial" }, titulo: "Estamos trayendo tu último año",
    texto: "Puedes cerrar la app. Esto sigue solo.", mientras: "Mientras tanto:", lista: otrosPasos }),
  pasosConRepetir({ vista: "compacta", barras: { hechos: 2, desde: 1, sigue: true, etiqueta: "2 de 5 primeros pasos" }, titulo: "2 de 5 · Sigue: tu plan",
    acciones: [DS.boton("Armar mi plan", { href: "#" }), DS.boton("Saltar", { variante: "texto" })] }),
  pasosConRepetir({ vista: "completa", barras: { hechos: 5, desde: 4, etiqueta: "5 de 5 primeros pasos" }, titulo: "5 de 5" }),
  DS.tarjeta({ titulo: "Primeros pasos (vista de coach)" }, DS.listaPasos([{ texto: "Armar mi plan", href: "#" }, { texto: "Agregar mi InBody", href: "#" }])));
if (typeof CORREDOR !== "undefined") {
  const escenaHorizonte = (dibujo) => {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "-90 -90 180 102");
    svg.setAttribute("aria-hidden", "true");
    CORREDOR.horizonte(svg, dibujo);
    const monito = CORREDOR.figura(svg, {});
    monito.coloca(0, 0, 1, 1);
    monito.pose("quieto");
    return h("div", { class: "tv-mono", style: "height: 190px" }, svg);
  };
  const queHorizonte = "El escenario del monito grande (Viajes y Mi monito): cielo suave, colinas, suelo y, a la derecha y chico, "
    + "el dibujo del siguiente lugar del viaje (Python da su id en `falta.dibujo`). Sin viaje, el horizonte neutro. Altura fija.";
  def("Tu viaje", "Horizonte del monito", "CORREDOR.horizonte()", queHorizonte,
    h("div", { class: "cat-horizontes" }, escenaHorizonte("faro"), escenaHorizonte("")));
}
def("Contenedores", "Íconos de evento del Plan", "DS.ico()", "Esquina de cada cuadrito de semana: carrera, viaje, enfermedad y prueba.",
  DS.tarjeta({}, h("div", { class: "leyenda" }, ["medalla", "avion", "termometro", "cronometro"].map((n) => h("span", {}, DS.ico(n), n)))));
def("Contenedores", "Fila de ayuda con muestra", "DS.filaMuestra()", "Muestra visual a la izquierda y texto a la derecha; se usa en el «?» de las 12 semanas.",
  DS.tarjeta({}, DS.filaMuestra([h("span", { class: "mini-sem" })], "Relleno sólido: semana de carga."), DS.filaMuestra([h("span", { class: "mini-sem desc" })], "Borde punteado: semana de descarga.")));
def("Contenedores", "Diálogo", "DS.dialogo()", "Ventana nativa con título y botón de cerrar; también cierra con Esc o tocando afuera. Se abre con .showModal(). Entra subiendo desde abajo con el fondo fundiéndose y sale igual (donde el navegador lo permite; si no, al instante; con «reducir movimiento», siempre al instante).",
  (() => { const d = DS.dialogo({ titulo: "Cómo leer las semanas", cuerpo: [h("p", {}, "Relleno sólido: carga. Borde punteado: descarga.")] });
    return h("div", {}, DS.boton("Abrir diálogo", { variante: "sec", onclick: () => d.showModal() }), d); })());
def("Contenedores", "Marcas de semana del Plan", "DS.ico() · anillos", "Anillo exterior (azul actual, rojo carrera, morado prueba), íconos junto al número y marcas ✓✓ / ✓ / –.",
  DS.tarjeta({}, h("div", { class: "leyenda" },
    ...[["anillo-actual", "actual"], ["anillo-carrera", "carrera"], ["anillo-prueba", "prueba"]].map(([c, n]) => h("span", {}, h("i", { class: `sw-anillo ${c}`, "aria-hidden": "true" }), n)),
    h("span", { class: "sem-prog", "data-cump": "completa" }, "✓✓"), h("span", { class: "sem-prog", "data-cump": "casi" }, "✓"), h("span", { class: "sem-prog", "data-cump": "baja" }, "–"))));
def("Contenedores", "Burbuja", "DS.burbuja(el, texto)", "Texto corto al pasar el mouse o enfocar con teclado; absoluta, no cambia el layout y se recorta al viewport. En celular no hay hover.",
  DS.tarjeta({}, h("div", { style: "padding-top:2.5em" }, DS.burbuja(h("span", { class: "sem-ev", "data-ev": "carrera", style: "display:inline-block" }, DS.ico("medalla")), "Semana de carrera: sáb 12 dic"))));
def("Controles", "Botón grande que abre un diálogo", ".boton.grande[data-abre]", "Web: web/estaticos/dialogos.js abre el <dialog id> con showModal; Esc o «Cancelar» (data-cierra) lo cierran, y #id en la URL o data-abierto lo abren al cargar. Sin JS el formulario queda visible en la página.",
  h("div", { class: "botones-grandes" }, h("button", { class: "boton sec grande", type: "button" }, DS.ico("avion"), "Voy de viaje"), h("button", { class: "boton sec grande", type: "button" }, DS.ico("medalla"), "Agregar carrera")));
def("Contenedores", "Formulario", "DS.formulario()", "Grupos de campos con su título y botones.",
  DS.formulario({
    secciones: [
      { leyenda: "Tu carrera", hijos: [DS.campo({ etiqueta: "Nombre", valor: "10K Polanco" }),
        DS.filaCampos(DS.campo({ etiqueta: "Fecha", tipo: "date", valor: "2027-01-10" }), DS.campo({ etiqueta: "Distancia", opciones: ["10 km", "5 km", "21 km"], valor: "10 km" }))] },
      { leyenda: "Objetivo", opciones: true, hijos: [DS.opciones({ tipo: "radio", nombre: "obj", items: [
        { texto: "Terminarla", nota: "El plan cuida que llegues entero.", marcado: true }, { texto: "Un tiempo", nota: "Agrega sesiones de calidad." }] })] }],
    botones: [DS.boton("Agregar carrera", { tipo: "submit" }), DS.boton("Cancelar", { variante: "sec", href: "#" })] }));

// Controles
def("Controles", "Botón", "DS.boton()", "Uno solo principal por pantalla. Peligro solo para borrar, y siempre con confirmación. "
  + "Al tocarlo se hunde y se oscurece apenas (estado presionado); deshabilitado no reacciona.",
  h("div", { class: "botones" }, DS.boton("Guardar"), DS.boton("Cancelar", { variante: "sec" }), DS.boton("Ver historial", { variante: "texto" })),
  h("div", { class: "botones" }, DS.boton("Borrar mi cuenta", { variante: "peligro" }), DS.boton("Guardar", { deshabilitado: true }), DS.boton("Guardando…", { cargando: true })),
  h("div", { class: "botones" }, DS.boton("Editar", { variante: "sec", ico: "editar" }), DS.boton("Deshacer", { variante: "sec", chico: true, ico: "deshacer" }),
    DS.botonIco("ayuda", "Ayuda"), DS.botonIco("sol", "Cambiar a tema claro"), DS.botonIco("menu", "Menú"), DS.botonIco("cerrar", "Cerrar")));
def("Controles", "Campo", "DS.campo()", "Texto, número, fecha, lista, ayuda, error y deshabilitado.",
  DS.campo({ etiqueta: "Título de la página", valor: "Mi entreno", attrs: { maxlength: 60 } }),
  DS.campo({ etiqueta: "FC máxima", opcional: "opcional", tipo: "number", corto: true, ayuda: "Si la dejas vacía se usa 220 − edad y tu reloj la corrige solo.", attrs: { placeholder: "185", inputmode: "numeric" } }),
  DS.campo({ etiqueta: "Nivel", opciones: ["Principiante", "Intermedio", "Avanzado"], valor: "Intermedio" }),
  DS.campo({ etiqueta: "Fecha de inicio (un lunes)", tipo: "date", valor: "2026-11-26", error: "Tiene que ser lunes: el 26 de noviembre es jueves." }),
  DS.campo({ etiqueta: "Correo", tipo: "email", valor: "pedro@ejemplo.com", deshabilitado: true, ayuda: "Para cambiarlo, escríbele a Pedro." }));
def("Controles", "Casilla y opción", "DS.opciones()", "Casillas, opciones de radio y deshabilitada.",
  DS.opciones({ titulo: "¿Qué otras actividades haces?", pista: "(máximo 4)", items: [
    { texto: "Fuerza", marcado: true }, { texto: "CrossFit", nota: "Cuenta como intensa: no pone la larga al día siguiente.", marcado: true },
    { texto: "Natación", nota: "Ya elegiste 4.", deshabilitado: true }] }),
  DS.opciones({ titulo: "Sensor de pulso", tipo: "radio", nombre: "sensor", items: [{ texto: "Banda de pecho", marcado: true }, { texto: "Muñeca" }] }));
def("Controles", "Chip", "DS.chip()", "Mayúsculas cortas: HOY, NUEVO, EN TU PLAN y neutras.",
  h("p", {}, DS.chip("HOY", "festejo"), " ", DS.chip("EN TU PLAN", "suave"), " ", DS.chip("NUEVO", "suave")),
  h("p", {}, DS.chip("CARRERA", "neutro"), " ", DS.chip("OPCIONAL", "neutro"), " ", DS.chip("SUAVE", "borde")),
  h("p", { class: "b-t" }, DS.chip("HOY", "festejo"), "Z2 #2 · 30 min"));
def("Controles", "Copiar", "DS.copiar()", "Texto que se copia con un toque, antes y después.",
  DS.copiar({ etiqueta: "Tu código para vincular el repo", texto: "AHI-7K2Q-94MD" }),
  DS.copiar({ texto: "https://ahilallevas.com/invitacion/9f3c2a1e8b7d4c6f", copiado: true }));
def("Controles", "Estado", "DS.estado() · DS.insignia()", "Insignia redonda con símbolo y texto: el color nunca va solo.",
  DS.estado("ok", "✓", "Hecha"), DS.estado("warn", "!", "Incompleta"), DS.estado("bad", "✕", "No se pudo guardar"), DS.estado("nd", "—", "Pendiente"));

// Navegación
def("Navegación", "Diálogo de versión nueva", "DS.dialogoVersion()", "Diálogo modal cuando hay una versión nueva de la app: «Actualizar» recarga una vez; «Ahora no» (o Esc) lo cierra hasta la próxima apertura.",
  (() => { const d = DS.dialogoVersion(); return [DS.boton("Ver diálogo", { onclick: () => d.showModal() }), d]; })());
def("Navegación", "Encabezado", "DS.encabezado()", "Logo, actualizado hace…, ayuda, tema y menú; y, para el coach, la barra amarilla de «Modo coach» (`DS.avisoCoach`, pegada arriba a todo el ancho).",
  DS.encabezado({ actualizado: "Actualizado hace 2 h", conMenu: true }),
  DS.encabezado({ actualizado: h("span", {}, "Actualizado hace 3 días · ", h("a", { href: "#" }, "Jalar datos de Garmin")), tema: "claro" }),
  DS.avisoCoach({ nombre: "Ana" }));
def("Navegación", "Menú", "DS.menu()", "El desplegable del ☰: Ajustes, Aprende y Salir; solo para admin, un bloque aparte con su letrero.",
  DS.menu({ quien: "pedro@ejemplo.com", items: [
    { texto: "Ajustes", icono: "editar", href: "#", actual: true }, { texto: "Aprende", icono: "ayuda", href: "#" },
    { texto: "Salir", icono: "flecha", href: "#" }, { separador: true }, { titulo: "Solo admin" },
    { texto: "Admin", icono: "personas", href: "#" }, { texto: "Sistema de diseño", icono: "hoy", href: "/diseno" }] }));
def("Navegación", "Menú chico", "DS.menuChico()", "Menú flotante pegado a lo que se toca (como el de iPhone): se abre junto al ancla sin mover nada, queda dentro de la pantalla, se cierra con Escape, tocando fuera o al hacer scroll, y se maneja con flechas. Lo usa tu monito (Ver mi monito · Bailar).",
  DS.boton("Abrir menú chico", { variante: "sec", onclick: (e) => DS.menuChico(e.currentTarget, [{ texto: "Ver mi monito" }, { texto: "Bailar" }], { etiqueta: "Tu monito: opciones" }) }));
def("Navegación", "Pasos", "DS.pasos()", "Avance del onboarding: hechos, actual y pendientes.",
  DS.tarjeta({}, DS.pasos({ pasos: ["Cuenta", "Tu repo", "Llave de Garmin", "Tu plan"], actual: 2, texto: "Paso 3 de 4 · unos 5 min" })));
def("Navegación", "Pestañas (segmento)", "DS.segmento()", "Pestañas secundarias dentro de una tarjeta, o un grupo de opciones.",
  DS.tarjeta({ titulo: "Tus corridas" }, DS.segmento({ etiqueta: "Vista", activo: "corridas", opciones: [{ id: "corridas", texto: "Corridas" }, { id: "km", texto: "Km" }, { id: "cuerpo", texto: "Cuerpo" }] })),
  DS.segmento({ etiqueta: "Periodo", modo: "grupo", activo: "8", opciones: [{ id: "4", texto: "4 sem" }, { id: "8", texto: "8 sem" }, { id: "12", texto: "12 sem" }] }));
def("Navegación", "Selector de versión (viaje)", "DS.segmento() · Corriendo | Caminando",
  "Junto a «Empezar» de Tu viaje (personal y de grupo): elige cómo se hace la ruta al empezar. "
  + "Cambia los km y el renglón «ruta · versión caminata», "
  + "nunca la altura; con el viaje en camino ya no se elige.",
  DS.tarjeta({ titulo: "Camino de Santiago" },
    DS.segmento({ etiqueta: "Cómo la haces", modo: "grupo", clase: "ancha", activo: "correr", id: "cat-version",
      opciones: [{ id: "correr", texto: "Corriendo" }, { id: "caminar", texto: "Caminando" }],
      onCambio: (id) => {
        const t = document.getElementById("cat-version-km");
        if (t) t.textContent = id === "caminar" ? "Salas · 120 km · versión caminata" : "Salas · 480 km";
      } }),
    h("p", { class: "mu", id: "cat-version-km" }, "Salas · 480 km")));
def("Navegación", "Desplegable", "DS.desplegable()", "Abrir más detalle: fila con flecha, liga «Ver pasos» y encabezado de varias líneas (clase cab-d: raya entre encabezado y cuerpo). Abre y cierra con animación de altura donde el navegador lo permite; si no, al instante.",
  DS.tarjeta({ titulo: "Semanas del plan" },
    DS.desplegable({ titulo: "Semana 7", sub: "24 nov – 30 nov", abierto: true }, h("p", { class: "mu" }, "Z2 #1 · 30 min · Z2 #2 · 30 min · Larga · 45 min")),
    DS.desplegable({ titulo: "Semana 8", sub: "1 dic – 7 dic" }, h("p", { class: "mu" }, "…"))),
  DS.tarjeta({}, h("p", { class: "b-t" }, DS.chip("HOY", "festejo"), "Z2 #2 · 30 min"),
    DS.desplegable({ titulo: "Ver pasos", liga: true }, h("p", { class: "mu" }, "5 min calentar · 20 min Z2 138–150 lpm · 5 min enfriar"))));

def("Controles", "Tiempos y presionado", "--dur-rapido / --dur-normal / --dur-festejo, --ease-suave / --ease-rebote",
  "Tres tiempos: rápido 120 ms (presionar), normal 220 ms (abrir, cerrar, girar una flecha, cambiar de pantalla) "
  + "y festejo 500 ms. Dos curvas: salida suave y rebote leve. Todo lo que se toca se hunde (escala 0.97, y 0.985 "
  + "en tarjetas y renglones) y se oscurece apenas con :active, sin cambiar tamaño, peso ni altura. "
  + "Con movimiento reducido solo se oscurece.",
  h("div", { class: "botones" },
    DS.boton("Mantén presionado"),
    DS.boton("Y este", { variante: "sec" }),
    DS.botonIco("ayuda", "Ayuda")));
def("Controles", "Botón que despliega acciones", "DS.botonDespliega()", "Un solo botón con varias acciones debajo (Plan: «Cambiar algo»). Lleva aria-expanded; Esc cierra y regresa al botón. Desplegar sí cambia la altura, con animación (al instante con «reducir movimiento»).",
  ...[false, true].map((abierto) => DS.botonDespliega({ texto: "Cambiar algo", abierto },
    DS.boton("Voy de viaje", { variante: "sec", href: "#" }), DS.boton("Agregar carrera", { variante: "sec", href: "#" }), DS.boton("Repetir semanas", { variante: "sec" }))));

// Datos
def("Datos", "Sueño y recuperación", "DS.sleepCard()", "Un renglón con la última noche; al abrirlo, etapas, tus rangos y el detalle.",
  DS.sleepCard({ title: "Sueño y recuperación", view: { open: false }, when: "Anoche",
    values: [{ id: "sleep", value: "7 h 58", tone: "good", state: "alto" },
      { id: "resting_hr", label: "FC", value: "66", tone: "warn", state: "alto" }],
    stages: [{ id: "deep", minutes: 102, name: "Profundo", value: "1 h 42 min" },
      { id: "light", minutes: 249, name: "Ligero", value: "4 h 09 min" },
      { id: "rem", minutes: 127, name: "REM", value: "2 h 07 min" },
      { id: "awake", minutes: 11, name: "Despierto", value: "11 min" }],
    rows: [{ id: "resting_hr", name: "FC en reposo", value: "66 lpm", state: { tone: "warn", text: "alto" },
      bar: { pos: 0.8, tone: "warn", label: "FC en reposo: 66 lpm, alto" }, normal: "Tu normal: 59 lpm a 64 lpm" }],
    detail: { text: "Ver detalle e historial", href: "#" } }));
def("Datos", "Tabla", "DS.tabla()", "Tabla con scroll lateral, números alineados y zona con ícono.",
  DS.tarjeta({ titulo: "Mediciones" }, DS.tabla({ etiqueta: "Mediciones InBody",
    columnas: [{ texto: "Fecha" }, { texto: "Peso", num: true }, { texto: "% grasa", num: true }, { texto: "MME", num: true }, { texto: "Punt.", num: true }, { texto: "Zona" }],
    filas: [{ destacada: true, celdas: ["3 nov 26 ★ prime", "78.4", "17.9", "36.2", "81", { t: "normal", clase: "z-ok" }] },
      { celdas: ["6 oct 26", "79.1", "19.0", "35.8", "79", { t: "alto", clase: "z-alto" }] },
      { celdas: ["1 sep 26", "80.0", "20.2", "35.5", "—", { t: "alto", clase: "z-alto" }] }] }),
  h("p", { class: "nota" }, "— = sin dato. ★ = tu mejor medición.")));
def("Datos", "Ranking", "DS.ranking()", "Mejores marcas y carreras con su detalle.",
  DS.tarjeta({ titulo: "Marcas y carreras" }, DS.ranking({
    marcas: [{ icono: "medalla", nombre: "5 km", valor: "31:12", fecha: "8 nov 2026", nueva: true, etiqueta: "5 km: 31:12, 8 nov 2026, nueva" },
      { icono: "medalla", nombre: "10 km", valor: "1:05:40", fecha: "14 sep 2026" },
      { icono: "correr", nombre: "Más larga", valor: "12.30 km", fecha: "1:22:05 · 2 ago 2026" },
      { icono: "rayo", nombre: "1 km", valor: "5:48", fecha: "20 oct 2026" }],
    carreras: [{ fecha: "8 nov 2026", resumen: "5.02 km · 31:12", abierta: true,
      filas: [["Ritmo promedio", "6:13 /km"], ["FC promedio / máxima", "164 / 181 lpm"], ["Contra tu carrera anterior", "1:05 más rápido"]] },
    { fecha: "14 sep 2026", resumen: "10.01 km · 1:05:40", filas: [["Ritmo promedio", "6:33 /km"]] }] })));
def("Datos", "Hoja InBody", "DS.hojaInBody()", "Barras con su rango normal, tira de zonas arriba, valor y puntuación.",
  DS.tarjeta({ titulo: "Composición corporal · 3 nov 26" }, DS.hojaInBody({
    franja: [{ texto: "Bajo", pct: 30 }, { texto: "Normal", pct: 35, normal: true }, { texto: "Alto", pct: 35 }],
    filas: [
      { nombre: "Peso", unidad: "kg", zona: "normal", zonaColor: "bien", colores: ["aviso", "bien", "mal"], normalTxt: "Normal: 59.9 – 81.1 kg", textoZona: "✓ normal", aria: "Peso: 78.4 kg, 108 % del valor estándar, zona normal", normal: [30, 35], barra: 52, valor: "78.4", ticks: [[0, "55"], [50, "100"], [100, "205"]] },
      { nombre: "Masa grasa", unidad: "kg", zona: "alto", zonaColor: "mal", colores: ["aviso", "bien", "mal"], normalTxt: "Normal: 80 – 160 % de tu estándar", textoZona: "▲ alto", aria: "Masa grasa: 14.0 kg, 140 % del valor estándar, zona alto", normal: [30, 35], barra: 86, dentro: true, valor: "14.0", ticks: [[0, "40"], [50, "160"], [100, "520"]] },
      { nombre: "AEC/ACT", unidad: "", zona: "normal", zonaColor: "bien", colores: ["aviso", "bien", "mal"], normalTxt: "Normal: 0.36 – 0.39", textoZona: "✓ normal", aria: "AEC/ACT: 0.378, zona normal", normal: [20, 20], barra: 38, valor: "0.378", ticks: [[0, "0.32"], [50, "0.4"], [100, "0.45"]] }],
    puntuacion: { valor: 81, delta: "▲ 2" }, visceral: { valor: 7, rango: "1–9", clase: "ok", simbolo: "✓", texto: "Dentro del rango" } })));
const silHoy = [[25, "Z2"]], silInt = [[8, "Z2"], ...rep(4, [3, "Z4"], [2, "Z2"])];
def("Datos", "Fila de sesión", "DS.filaSesion()", "Sesión del plan: cerrada, de hoy y abierta con Editar.",
  DS.tarjeta({ clase: "filas" },
    DS.filaSesion({ nombre: "Z2 #1", minutos: 30, estado: { clase: "ok", simbolo: "✓", texto: "Hecha" }, silueta: DS.silueta([[30, "Z2"]], { alto: 30, conTip: false }) }),
    DS.filaSesion({ nombre: "Z2 #2", minutos: 25, hoy: true, abierta: true, estado: { clase: "nd", simbolo: "—", texto: "Pendiente" },
      silueta: DS.silueta(silHoy, { alto: 30, conTip: false, rachas: rachasDe(silHoy) }),
      cuerpo: [h("p", { class: "nota" }, "Trote: arranca suave; camina si pasas el techo."),
        DS.desplegable({ titulo: "Versión suave (20 min)", liga: true }, h("p", { class: "nota" }, "Lo mismo, 5 minutos menos de Z2.")),
        h("div", { class: "fs-acc" }, DS.boton("Editar", { variante: "sec", chico: true, ico: "editar" }))] }),
    DS.filaSesion({ nombre: "Intervalos", minutos: 40, estado: { clase: "warn", simbolo: "!", texto: "Incompleta" }, silueta: DS.silueta(silInt, { alto: 30, conTip: false, rachas: rachasDe(silInt) }) })));
def("Datos", "Fila de actividad propia", "DS.filaActividadPropia()",
  "Una actividad de «Mis actividades», cerrada por defecto y de alto fijo: ícono, nombre, fecha y distancia sobre minutos.",
  DS.tarjeta({ titulo: "Mis actividades" }, h("div", { class: "ma-l" },
    DS.filaActividadPropia({ icono: "correr", nombre: "Correr", fecha: "Hoy, mar 22", valor: "5 km", sub: "35 min",
      detalle: () => [h("div", { class: "kv" }, h("span", {}, "De tu plan"), h("span", {}, "Rodaje suave · hecha"))] }),
    DS.filaActividadPropia({ icono: "mancuerna", nombre: "Fuerza", fecha: "Sáb 19 · a mano", valor: "50 min" }))));

def("Datos", "Barra trote y caminata", "DS.barraTroteCaminata()", "Minutos trotando contra caminando en una corrida.",
  DS.tarjeta({ titulo: "Trote y caminata" }, DS.barraTroteCaminata({ trote: 22, caminata: 8, nota: "6 caminatas · patrón ≈ 3:40 / 1:20 · ritmo trotando 7:42 /km a 146 lpm" })));

// Hoy: selector de semana, anillo, calendario, números, barra de zonas y pestañas inferiores
def("Datos", "Selector de semana", "DS.selectorSemana()", "Anterior y siguiente con la semana al centro.",
  DS.selectorSemana({ texto: "Semana 7 de 12 · 24–30 nov · carga", sinSiguiente: false }));
def("Datos", "Animaciones", "DS.animar.tema() · DS.animar.entrada()", "Cambio de tema con un círculo que nace en el botón (View Transitions; sin la API cambia al instante) y entrada de Hoy: anillo y barras se llenan solo la primera vez. Sin movimiento si el sistema pide reducirlo. Aquí el botón solo prueba el tema.",
  DS.tarjeta({ titulo: "Probar" }, DS.boton("Cambiar tema", { onclick: (e) => DS.animar.tema(() => { const r = document.documentElement; r.setAttribute("data-theme", r.getAttribute("data-theme") === "light" ? "dark" : "light"); }, e.currentTarget) })));
def("Datos", "Anillo del plan", "DS.anilloPlan()", "Avance de la semana contra el plan.",
  DS.tarjeta({ titulo: "Esta semana" }, DS.anilloPlan({ pct: 62, titulo: "56 / 90 min · 62 %", texto: "Plan: 1 de 3 sesiones" })));
def("Datos", "Curva de FC", "DS.curvaFc()", "Frecuencia cardiaca de una actividad: línea simple con rejilla y minutos. Recibe { seg, fc:[lpm] } con ≤120 puntos ya bajados en Python.",
  DS.tarjeta({}, DS.curvaFc({ seg: 1800, fc: [112, 128, 136, 141, 144, 146, 143, 147, 150, 148, 145, 139, 131, 122] })));
def("Datos", "Calendario", "DS.calendario()", "Los 7 días con la corrida (círculo con los minutos), otras actividades y el día de hoy. Con alTocar cada día es un botón (aria-pressed) y abajo va la tarjeta del día. Elegido = fondo gris (token seleccion) + muesca hacia el detalle, igual que el cuadrito de semana del Plan; con hover: hover, gris más claro (token pasar). Regla de altura: elegir no cambia la altura (la tarjeta del día tiene alto fijo: cabecera + 2 ranuras); solo expandir/colapsar.",
  DS.tarjeta({}, DS.calendario(
    DS.diaCal({ nombre: "lun", numero: 23, titulo: "lunes 23 nov: CrossFit 60 min", hijos: [h("span", { class: "cf" }, DS.ico("rayo"), h("span", {}, "7.5"))] }),
    DS.diaCal({ nombre: "mar", numero: 24, numeroEnMarca: true, titulo: "martes 24 nov: corrida de 24 min", hijos: [h("span", { class: "circ" }, "24"), h("span", { class: "sn" }, DS.ico("correr"), h("span", {}, "Z2 #1"))] }),
    DS.diaCal({ nombre: "mié", numero: 25, hoy: true, titulo: "miércoles 25 nov: sin actividad" }),
    DS.diaCal({ nombre: "jue", numero: 26, numeroEnMarca: true, titulo: "jueves 26 nov: corrida incompleta", hijos: [h("span", { class: "circ incompleta" }, "26")] }),
    DS.diaCal({ nombre: "vie", numero: 27, titulo: "viernes 27 nov: sin actividad", alTocar: () => {}, seleccionado: true }),
    DS.diaCal({ nombre: "sáb", numero: 28, titulo: "sábado 28 nov: sin actividad" }),
    DS.diaCal({ nombre: "dom", numero: 29, titulo: "domingo 29 nov: sin actividad" })),
  h("p", { class: "nota" }, "número = esfuerzo calculado con tu FC (1–10)")));
def("Datos", "Números", "DS.tiles() · DS.tile()", "Cuadros de número con su cambio contra el periodo anterior.",
  DS.tiles({ etiqueta: "Números de las últimas 8 semanas" },
    DS.tile({ k: "Minutos por semana", valor: "50", unidad: "min", delta: "▲ 46 min vs periodo anterior" }),
    DS.tile({ k: "Km por semana", valor: "5.9", unidad: "km", delta: "= igual que el periodo anterior", deltaClase: "neutro" }),
    DS.tile({ k: "Ritmo a 144 lpm", valor: "7:42", unidad: "/km", delta: "▼ 5 s vs inicio", deltaClase: "mal" }),
    DS.tile({ k: "% trote", valor: "71", unidad: "%", delta: "Sin periodo anterior", deltaClase: "neutro" })));
const distEj = { minutos: { Z1: 12, Z2: 70, Z3: 11, Z4: 18, Z5: 0 }, bajo: 73, limbo: 10, alto: 17 };
def("Datos", "Barra de zonas", "DS.barraZonas()", "Minutos por zona con la meta de 80 % bajo; la compacta lleva el % dentro de cada tramo.",
  DS.tarjeta({ titulo: "Intensidad de la semana" }, DS.barraZonas(distEj)),
  DS.tarjeta({ titulo: "Esta semana" }, DS.barraZonas(distEj, { compacta: true, etiquetas: true }), h("p", { class: "nota" }, "Bajo 73 % · meta 80 %")),
  DS.tarjeta({ titulo: "Una actividad (sin meta: la de 80 % es semanal)" }, DS.barraZonas(distEj, { compacta: true, sinMeta: true, leyenda: true })));
def("Navegación", "Pestañas inferiores", "DS.tabs()", "La barra de abajo de la app (aquí sin fijar a la pantalla).",
  h("div", { style: "position:relative" }, DS.tabs({ actual: "plan", items: [{ id: "hoy", texto: "Hoy", icono: "hoy", href: "#" }, { id: "plan", texto: "Plan", icono: "plan", href: "#" }, { id: "progreso", texto: "Progreso", icono: "progreso", href: "#" }] })));
def("Navegación", "Selector de grupos", "DS.selectorGrupos()", "La fila fija de Viajes, cerca del pulgar: una tarjetita por grupo (y Tu viaje al final) con nombre, destino y avance, y las caritas de quienes corren con el grupo (sin ti). Se ve un solo grupo a la vez. La elegida cambia borde y fondo, nunca tamaño ni grosor; desliza a los lados; el puntito avisa de mensajes nuevos.",
  DS.selectorGrupos({ etiqueta: "Tus viajes y grupos", actual: "b", textoMas: (n) => `+${n}`, items: [
    { id: "a", titulo: "Los Fieras", linea: "Oaxaca · 42 %", nuevo: true, caras: [{ color: 1, iniciales: "AB" }, { color: 3, iniciales: "CD" }, { color: 5, iniciales: "EF" }], mas: 2 },
    { id: "b", titulo: "Trotones del parque", linea: "Ya llegaron", caras: [{ color: 2, iniciales: "GH" }] },
    { id: "c", titulo: "Familia", linea: "Sin ruta aún", caras: [] },
    { id: "tu", titulo: "Tu viaje", linea: "Mérida · 10 %", globo: true }] }));

// Gráficas
const una = [[20, "Z2"]];
const piramide = [[1, "Z4"], [1, "Z2"], [2, "Z4"], [1, "Z2"], [3, "Z4"], [2, "Z2"], [2, "Z4"], [1, "Z2"], [1, "Z4"], [4, "Z2"]];
const muchos = [[8, "Z2"], ...rep(10, [1, "Z5"], [1, "Z1"]), [3, "Z2"], ...rep(4, [3, "Z4"], [2, "Z2"]), [6, "Z2", true]];
def("Gráficas", "Silueta · una zona", "DS.silueta()", "Una sola zona: etiquetas completas con minutos, zona y lpm.",
  DS.tarjeta({ titulo: "Silueta · una zona" }, DS.silueta(una, { rachas: rachasDe(una) })));
def("Gráficas", "Silueta · pirámide", "DS.silueta()", "Varios tramos distintos: solo los minutos, con una guía del color del tramo. Si dos etiquetas chocan, una sube de nivel.",
  DS.tarjeta({ titulo: "Silueta · pirámide" }, DS.silueta(piramide, { rachas: rachasDe(piramide) }), leyendaZonas(piramide)));
def("Gráficas", "Silueta · muchos intervalos", "DS.silueta()", "Las repeticiones se juntan en un corchete: «10 × 1′ Z5 + 1′ Z1». Toca un tramo para ver sus lpm. Punteado = opcional.",
  DS.tarjeta({ titulo: "Silueta · muchos intervalos" }, DS.silueta(muchos, { rachas: rachasDe(muchos) }), leyendaZonas(muchos)));
const trote = [22, 24, 26, 20, 28, 30, 32, 34], camina = [10, 9, 8, 10, 7, 6, 6, 5];
def("Gráficas", "Barras apiladas · trote y caminata", "DS.graficaBarras()", "Minutos de trote y de caminata por semana, con la meta del plan en cada barra.",
  DS.tarjeta({ titulo: "Trote y caminata por semana" }, DS.leyenda([["var(--serie-1)", "Trote"], ["var(--caminata)", "Caminata"]]),
    DS.graficaBarras({ alto: 170, clases: ["s1", "walk"], etiquetaFinal: "39 min", etiqueta: "Minutos de trote y caminata por semana",
      semanas: trote.map((t, i) => ({ inicio: fechaIso(semana(i, new Date(2026, 9, 5))), valores: [t, camina[i]], meta: 36 + i })),
      texto: (s) => `Semana del ${fmt(parseFecha(s.inicio).getDate(), 0)} ${MESES[parseFecha(s.inicio).getMonth()]}\nTrote ${s.valores[0]} min\nCaminata ${s.valores[1]} min\nMeta ${s.meta} min` })));
const fc = [58, 57, 57, 56, null, 55, 55, 54, 54, 53, 54, 52];
def("Gráficas", "Línea con cruz", "DS.graficaLinea()", "Tendencia con el último punto marcado. Toca o recorre con las flechas para ver cada semana; el hueco es una semana sin dato.",
  DS.tarjeta({ titulo: "FC en reposo" }, DS.graficaLinea({ alto: 160, etiqueta: "FC en reposo por semana", etiquetaFinal: "52",
    serie: fc.map((y, i) => ({ fecha: fechaIso(semana(i)), y })), fmtY: (v) => fmt(v, 0),
    texto: (p) => `Semana del ${fmt(parseFecha(p.fecha).getDate(), 0)} ${MESES[parseFecha(p.fecha).getMonth()]}\n${p.y} lpm` })));

// Grupo
def("Grupo", "Reacciones", "DS.chipReaccion()", "Reacción recibida: la cuenta solo se ve con más de una; la tuya lleva borde y al tocarla se quita. «＋ Reacción» abre el selector de 8 emojis.",
  h("div", { class: "reacciones" }, DS.chipReaccion({ emoji: "🔥", n: 1, etiqueta: "🔥" }), DS.chipReaccion({ emoji: "👏", n: 3, mia: true, etiqueta: "👏" }), DS.botonReaccion({ onclick: () => {} })),
  DS.selectorReaccion({ emojis: ["👏", "🔥", "💪", "🚀", "❤️", "😂", "🫡", "🏆"] }));
def("Grupo", "Anillo y barra fina", "DS.anilloMini()", "Avance chico: el anillo (sesiones hechas) y la barra fina (semana del plan) más los puntos de la semana.",
  DS.tarjeta({}, h("div", { style: "display:flex;gap:var(--space-14);align-items:center" }, DS.anilloMini({ pct: 66 }), DS.puntosSemana({ dias: ["hecha", "libre", "hecha", "hecha", "futuro", "futuro", "futuro"] })), DS.barraFina({ pct: 25 })));
def("Grupo", "Tarjeta de persona", "DS.tarjetaMiembro()", "Una persona del grupo, cerrada por defecto: avatar, insignias, anillo, resumen de la semana, puntos y reacciones; al abrirla, el detalle. En pausa solo dice que pausó.",
  DS.tarjetaMiembro({ nombre: "Ana López", iniciales: "AL", color: 1, pct: 66, insignias: ["Más constante"], linea: "🏃 12.4 km · 85 min · 🏋️ 2 · 🔥 1",
    dias: ["hecha", "libre", "hecha", "hecha", "futuro", "futuro", "futuro"], reacciones: h("div", { class: "reacciones" }, DS.chipReaccion({ emoji: "🔥", n: 2, etiqueta: "🔥" }), DS.botonReaccion({ onclick: () => {} })),
    detalle: [h("p", {}, "Semana 3 de 12"), DS.barraFina({ pct: 25 }), h("p", {}, "85 % de sesiones en las últimas 4 semanas"), h("p", {}, "🔥 Racha de 4 semanas cumplidas")], abierto: true }),
  DS.tarjetaMiembro({ nombre: "Mario Ruiz", iniciales: "MR", color: 2, pausa: "Pausó lo que comparte" }));

def("Grupo", "Fila de actividad", "DS.filaActividad()", "Una actividad del feed de Juntos, cerrada por defecto: quién, cuándo, tipo, km · min, esfuerzo y la palomita de la sesión del plan; debajo, las reacciones. Al abrirla, el detalle.",
  DS.filaActividad({ nombre: "Ana López", iniciales: "AL", color: 1, cuando: "Ayer", emoji: "🏃", tipo: "Corrida", resumen: "5.2 km · 38 min", esfuerzo: "Esfuerzo 4.1",
    sesion: "✓ Fácil 2, semana 3", reacciones: h("div", { class: "reacciones" }, DS.chipReaccion({ emoji: "🔥", n: 2, etiqueta: "🔥" }), DS.botonReaccion({ onclick: () => {} })),
    detalle: [h("p", {}, "FC promedio 142 · FC máx. 168"), h("p", {}, "82 % trote · 31 min trote · 7 min caminando")], abierto: true }),
  DS.filaActividad({ nombre: "Mario Ruiz", iniciales: "MR", color: 2, cuando: "Hace 3 días", emoji: "🏋️", tipo: "Fuerza", resumen: "45 min", esfuerzo: "Esfuerzo 6.0",
    reacciones: h("div", { class: "reacciones" }, DS.botonReaccion({ onclick: () => {} })) }));

def("Grupo", "Semana de una tarjeta de miembro", "DS.semanaPlanTarjeta() + DS.miniSemana()", "Dentro de la tarjeta de cada persona: minutos contra el objetivo, «le faltan…» o «semana completa ✓», y 7 celdas de tamaño fijo (lun-dom) con el emoji de la categoría de cada día hecho y marco en hoy. Sin datos (pausa, sin plan) reservan el mismo espacio.",
  DS.tarjeta({}, DS.semanaPlanTarjeta({ minutos: "42 de 95 min", faltan: "Le faltan: 1 fácil y la larga" }),
    DS.miniSemana({ letras: ["L", "M", "M", "J", "V", "S", "D"], etiqueta: "Días con actividad: 3",
      celdas: [{ hecha: true, emoji: "🏃" }, {}, { hecha: true, emoji: "🔥" }, { hoy: true, hecha: true }, {}, {}, {}] })),
  DS.tarjeta({}, DS.semanaPlanTarjeta({ minutos: "95 de 95 min", faltan: "Semana completa ✓", completa: true }),
    DS.miniSemana({ letras: ["L", "M", "M", "J", "V", "S", "D"], celdas: [] })));

def("Grupo", "Cabecera de perfil", "DS.cabeceraPersona()", "Arriba del perfil de una persona: foto, nombre, nivel y grupos en común. Cada línea tiene su ranura de alto fijo, falte o no el nivel.",
  DS.tarjeta({}, DS.cabeceraPersona({ nombre: "Ana López", iniciales: "AL", color: 1, nivel: "Base", grupos: "Grupos en común: Corredores del parque" })),
  DS.tarjeta({}, DS.cabeceraPersona({ nombre: "Mario Ruiz", iniciales: "MR", color: 2, grupos: "Grupos en común: Corredores del parque, Oficina" })));

def("Navegación", "Selector min / km", "DS.selectorUnidad()", "Cambia qué valor pintan las gráficas y el bloque del plan: minutos o km. El plan solo tiene minutos; en km se ve lo hecho. Mismo tamaño en las dos opciones; la web lo recuerda por persona.",
  DS.selectorUnidad({ etiqueta: "Unidad", activo: "min" }),
  DS.selectorUnidad({ etiqueta: "Unidad", activo: "km" }));

def("Grupo", "Globito de sin leer", "DS.globito()", "El número de mensajes sin leer (más de 9: «9+»), en la pestaña Chat, en cada fila de «Tus grupos» y en la tarjeta del modo sencillo. Su lugar está siempre reservado: con 0 queda invisible y nada se mueve.",
  h("div", { class: "reacciones" }, DS.globito({ n: 0 }), DS.globito({ n: 3, etiqueta: "3 sin leer" }), DS.globito({ n: 12, etiqueta: "12 sin leer" })),
  DS.segmento({ etiqueta: "Secciones del grupo", activo: "grupo", opciones: [{ id: "grupo", texto: "Grupo" }, { id: "chat", texto: "Chat" }] }));
def("Grupo", "Burbujas del chat", "DS.burbujaChat()", "Mensajes del grupo: los tuyos a la derecha con el color de la marca, los de otras personas a la izquierda con foto y nombre (los consecutivos del mismo autor los muestran una sola vez). Mantener presionado o el botón ⋯ abre el menú; las reacciones van debajo. Los avisos automáticos son renglones grises centrados y un mensaje borrado deja solo su renglón.",
  h("div", { class: "cb-lista" },
    DS.chatDia("Hoy"),
    DS.burbujaChat({ nombre: "Ana", iniciales: "A", color: 1, texto: "¿Salimos mañana a las 6?", hora: "6:41 p. m.", etiquetaMenu: "Opciones", onMenu: () => {} }),
    DS.burbujaChat({ nombre: "Ana", iniciales: "A", color: 1, mostrarAutor: false, texto: "Hace fresco, ojo.", hora: "6:41 p. m.",
      reacciones: [{ emoji: "👏", n: 2, mia: true }, { emoji: "🔥", n: 1, mia: false }], etiquetaMenu: "Opciones", onMenu: () => {} }),
    DS.burbujaChat({ nombre: "Ana", iniciales: "A", color: 1, mostrarAutor: false, texto: "@Luis ¿te sumas? Tú también, @Pedro.", menciones: [[0, 5, false], [26, 33, true]], hora: "6:42 p. m." }),
    DS.burbujaChat({ yo: true, texto: "Va, ahí nos vemos.", hora: "6:44 p. m.", etiquetaMenu: "Opciones", onMenu: () => {} }),
    DS.chatAuto({ texto: "Luis corrió 5.2 km", href: "#" }),
    DS.burbujaChat({ nombre: "Luis", iniciales: "L", color: 3, borrado: true, textoBorrado: "Mensaje borrado" })));
def("Grupo", "Caja del chat", "DS.chatCaja()", "Donde se escribe: crece hasta 4 líneas, el contador «n/500» solo se ve cerca del límite (su lugar está reservado), Enter envía y Mayús+Enter hace un salto (en el teléfono, Enter hace un salto). Si falla el envío el texto se queda y sale un aviso pequeño.",
  DS.chatCaja({ max: 500, etiqueta: "Mensaje para el grupo", placeholder: "Escribe un mensaje", enviarTxt: "Enviar", onEnviar: async () => {} }));
def("Grupo", "Chat chiquito", "DS.chatChico()", "El chat de las tarjetas de Viajes, en una caja con fondo y aro de acento: cerrado mide siempre lo mismo (tres renglones reservados aunque haya de 0 a 2 mensajes; con 0, un texto tenue); la flecha del encabezado lo expande (tocar los mensajes no: reaccionan como en el chat completo) en su sitio con scroll propio, los últimos 20 mensajes y pegado al final, y lo regresa (solo expandir o colapsar cambia la altura). El encabezado trae «Chat del grupo», el globito con el número de nuevos, el botón de ícono que abre el chat completo y la flecha; abajo, la caja para escribir. Los mensajes son burbujas: de otros a la izquierda con su carita y nombre, los tuyos a la derecha con el acento; los avisos automáticos son tarjetitas (DS.chatAuto). Modo compacto (`compacto`): cerrado es un solo renglón con el último mensaje (un botón que expande); la lista y la caja aparecen al expandir."",
  h("div", {},
    (() => { const c = DS.chatChico({ titulo: "Chat del grupo", mensajes: [DS.chatAuto({ texto: "Luis corrió 5.2 km" }), DS.burbujaChat({ nombre: "Ana", iniciales: "A", color: 1, texto: "¿Salimos mañana a las 6? Hace fresco, ojo con la ropa", mostrarAutor: true })],
      vacio: "Aún no hay mensajes", abrir: "Abrir chat", etiqueta: "Últimos mensajes del grupo", alAbrir: () => {}, verMas: "Ver más", verMenos: "Ver menos",
      caja: { max: 500, etiqueta: "Mensaje para el grupo", placeholder: "Escribe un mensaje", enviarTxt: "Enviar", onEnviar: async () => {} } }); c.poner(undefined, "2 mensajes nuevos"); return c; })(),
    h("div", { style: "height: var(--space-10)" }),
    DS.chatChico({ titulo: "Chat del grupo", mensajes: [], vacio: "Aún no hay mensajes", abrir: "Abrir chat", etiqueta: "Últimos mensajes del grupo", alAbrir: () => {}, verMas: "Ver más", verMenos: "Ver menos",
      caja: { max: 500, etiqueta: "Mensaje para el grupo", placeholder: "Escribe un mensaje", enviarTxt: "Enviar", onEnviar: async () => {} } })));
def("Grupo", "Comentarios de una actividad", "DS.panelComentarios()", "Dentro del detalle abierto de una actividad: la lista (solo texto plano), la caja con contador de 280 y la línea de quién los ve. `nodo.pintar({ items })` la llena. Va con el botón 💬 de la fila de reacciones (DS.botonComentarios) y, en las pestañas, con el puntito de «nuevo» (item `punto`, `nuevo`).",
  (() => {
    const p = DS.panelComentarios({ ayuda: "Lo ven quienes pueden ver esta actividad.", etiquetaCaja: "Escribe un comentario", placeholder: "Escribe un comentario…", enviarTxt: "Enviar", borrarTxt: "Borrar",
      vacio: "Aún no hay comentarios.", cargandoTxt: "Cargando…", onEnviar: async () => {}, onBorrar: async () => {} });
    p.pintar({ items: [{ id: 1, nombre: "Mario Ruiz", cuando: "Ayer", texto: "¡Qué ritmo! <b>así se ve el texto</b>", puede_borrar: true }, { id: 2, nombre: "Tú", cuando: "Hoy", texto: "Gracias", puede_borrar: true }] });
    return p;
  })(),
  h("div", { class: "reacciones" }, DS.botonReaccion({ onclick: () => {} }), DS.botonComentarios({ n: 2, etiqueta: "Comentarios (2)", onclick: () => {} })));

// The things of the map that react to a tap (a sample of each country): tap one to see its reaction.
const VIDA_MUESTRA = [
  ["flamingos", "fly"], ["jaguar", "jump"], ["hacienda", "walk"], ["train", "horn"], ["toh", "fly"], ["hammock", "hammock_swing"],
  ["cochinita", "steam"], ["turtle", "swim"], ["whaleshark", "swim"], ["pirates", "cannon_smoke"], ["ceiba", "leaves_fall"],
  ["melipona", "fly"], ["alux", "poof"], ["chicxulub", "fire"],
  // Holanda
  ["cow", "jump"], ["kabouter", "poof"], ["barrier", "splash"],
  // Camino de Santiago
  ["horreo", "open_doors"], ["cider", "bottle_pour"], ["queimada", "fire"], ["asturcon", "gallop"], ["wolf", "howl"], ["hospital", "fog"],
  ["meiga", "fly"],
];
const botonVida = ([dibujo, reaccion]) => {
  const arte = h("button", { type: "button", class: `cat-ciudad r-${reaccion}`, onclick: () => MAPA_VIDA.react(arte) });
  arte.innerHTML = `<span class="v-dib" aria-hidden="true">${MAPA_VIDA.preview(dibujo)}</span><span>${dibujo}</span>`;
  return arte;
};
const vidaAyuda = "Lo que está fuera de la ruta: quieto hasta que se toca (2 s). Toca uno para ver su reacción.";
def("Tu viaje", "Cosas tocables del mapa", "MAPA_VIDA", vidaAyuda,
  DS.tarjeta({}, h("div", { class: "cat-ciudades" }, VIDA_MUESTRA.map(botonVida))));

// Escenas de Tu viaje: una lista de ciudades y, al tocar una, un panel para elegir qué escena ver. Datos inventados y sin guardar nada.
// Las ciudades salen de los datos de las rutas (viaje.ciudades(); /diseno las pone en <main data-ciudades>).
const CIUDADES = JSON.parse(document.getElementById("catalogo").dataset.ciudades || "[]");
/** Con quién se ve: una persona, o el pelotón del grupo (5 y «+3»). */
const QUIENES = {
  uno: { grupo: false, corredores: [{}], resto: 0 },
  reloj: { grupo: false, corredores: [{ reloj: true }], resto: 0 },
  grupo: { grupo: true, corredores: ["var(--viaje-g1)", "var(--viaje-g2)", "var(--viaje-g3)", "var(--viaje-g4)", "var(--viaje-g5)"].map((color) => ({ color })), resto: 3 },
};
/** ¿La ciudad tiene sus dos escenas propias? Si no, usa la genérica en la que falte. */
const propia = (c, tipo) => ESCENAS.propias().includes(`${tipo}-${c.id}`);
const generica = (c) => !(propia(c, "salida") && propia(c, "llegada"));
/** El video de la ciudad `i`: arriba su nombre (y «genérica» si la parte que se ve lo es); abajo, flechas con la cuenta y quién lo ve.
 *  Cambiar de ciudad empieza por la salida; cambiar de quién sigue en la misma parte. Nada de eso cambia el alto. */
function verCiudad(i, volver) {
  let n = i, quien = "uno", parte = "salida", video = null;
  const escena = (c, t) => ({ tipo: t, id: `${t}-${c.id}`, nombre: c[t].nombre, km: c[t].km, arte: VIAJE.dib(c[t].dibujo), ...QUIENES[quien] });
  const datos = (desde) => ({ salida: escena(CIUDADES[n], "salida"), llegada: escena(CIUDADES[n], "llegada"), desde });
  const nombre = h("h2", {}), marca = h("span", { class: "cat-generica", id: "cat-generica", role: "status" });
  const cuenta = h("span", { class: "cat-cuenta", id: "cat-cuenta" });
  const flecha = (id, etiqueta, paso) => {
    const b = DS.botonIco("flecha", etiqueta, { onclick: () => { n += paso; rotular(); video.poner(datos("salida")); } });
    b.setAttribute("id", id);
    return b;
  };
  const atras = flecha("cat-ant", "Ciudad anterior", -1), sigue = flecha("cat-sig", "Ciudad siguiente", 1);
  function rotular() {
    nombre.textContent = CIUDADES[n].nombre;
    cuenta.textContent = `${n + 1} de ${CIUDADES.length}`;
    atras.disabled = n === 0;
    sigue.disabled = n === CIUDADES.length - 1;
  }
  const alParte = (p) => { parte = p; marca.textContent = propia(CIUDADES[n], p === "salida" ? "salida" : "llegada") ? "" : "genérica"; };
  rotular();
  video = ESCENAS.abrir({ ...datos("salida"), volver, alParte, arriba: h("div", { class: "cat-vid-cab" }, nombre, marca),
    abajo: h("div", { class: "cat-vid-abajo" }, h("div", { class: "cat-vid-nav" }, atras, cuenta, sigue),
      DS.segmento({ etiqueta: "Quién", modo: "grupo", id: "cat-quien", activo: quien, opciones: [{ id: "uno", texto: "Persona" }, { id: "grupo", texto: "Grupo" }, { id: "reloj", texto: "Con reloj" }],
        onCambio: (id) => { quien = id; video.poner(datos(parte)); } })) });
}
const botonCiudad = (c, i) => {
  const dibujo = h("span", { class: "v-dib", "aria-hidden": "true" });
  dibujo.innerHTML = `<svg viewBox="-30 -52 60 60" focusable="false">${VIAJE.dib(c.dibujo)}</svg>`;
  return h("button", { type: "button", class: `cat-ciudad${generica(c) ? " generica" : ""}`, "data-ciudad": c.id, onclick: (ev) => verCiudad(i, ev.currentTarget) },
    dibujo, h("span", {}, c.nombre), h("small", {}, generica(c) ? "genérica" : ""));
};
def("Tu viaje", "Escenas de Tu viaje", "ESCENAS.abrir()", "Toca una ciudad: su video se abre a pantalla, como en la app, con datos inventados, y corre salida, llegada y sello. Las flechas pasan de ciudad. Las de borde punteado usan la escena genérica. Con «reducir movimiento»: el cuadro final.",
  DS.tarjeta({}, h("div", { class: "cat-ciudades" }, CIUDADES.map(botonCiudad))));

// Sellos del pasaporte: los cuatro que puede haber, con datos inventados.
const selloMuestra = (texto, extra) => {
  const arte = h("span", { class: "p-arte", role: "img", "aria-label": texto });
  const base = { nombre: "Izamal", dibujo: "faro", hecho: true, fecha: "25 nov 2026", grupo: false };
  Object.assign(base, { tinta: "jade", nivel: 1, modo: "correr" });
  arte.innerHTML = VIAJE.sello({ ...base, ...extra }, 0);
  return h("figure", {}, arte, h("figcaption", {}, texto));
};
def("Tu viaje", "Sellos del pasaporte", "VIAJE.sello()", "Normal mientras solo haya idas; dorado (doble aro y ⇄) con al menos un regreso. El «×N» sale desde 2.",
  h("div", { class: "cat-sellos" }, selloMuestra("Normal", {}), selloMuestra("×5", { numero: 5 }), selloMuestra("Dorado", { dorado: true }),
    selloMuestra("Dorado ×3", { dorado: true, numero: 3 })));

// Probador del vestuario (docs/PLAN_VESTUARIO.md 6c.5): lo que el monito gana en cada zona (viaje/vestuario/*.yaml; /diseno lo pone en <main data-vestuario>),
// en el monito o en la figura grande, con los controles para revisar cada cosa antes de publicar una zona: pose, foto, reloj, uno de los 12 colores de
// grupo, nivel de detalle, «todo puesto» (una cosa por ranura y todas las mejoras), pelotón de 6 y las regiones del cuerpo. Datos inventados; no guarda nada.
const ZONAS_VESTUARIO = JSON.parse(document.getElementById("catalogo").dataset.vestuario || "[]");
if (typeof CORREDOR !== "undefined" && typeof VESTUARIO !== "undefined" && ZONAS_VESTUARIO.length) {
  const V = (k, vars) => T("sitio.vestuario." + k, vars);
  const st = { zona: ZONAS_VESTUARIO[0].zona, cuerpo: "monito", pose: "quieto", foto: false, reloj: true, color: 1, nivel: "normal", puestas: new Set(), regiones: false, peloton: false };
  const zona = () => ZONAS_VESTUARIO.find((z) => z.zona === st.zona);
  /** Lo que se pinta, en orden: las bases por ranura (en el orden de VESTUARIO.ORDEN) y cada mejora justo después de su base; una mejora sin su base no sale. */
  function puesto() {
    const c = zona().cosas.filter((x) => st.puestas.has(x.id)), bases = c.filter((x) => !x.sobre).sort((a, b) => VESTUARIO.ORDEN.indexOf(a.ranura) - VESTUARIO.ORDEN.indexOf(b.ranura));
    const salida = [], pon = (id) => { salida.push(id); c.filter((x) => x.sobre === id).forEach((x) => pon(x.id)); };
    bases.forEach((x) => pon(x.id));
    return salida;
  }
  /** «Todo puesto»: una cosa por ranura (la última de la lista, la más nueva) y todas las mejoras. */
  function todoPuesto() {
    const por = {};
    zona().cosas.filter((x) => !x.sobre).forEach((x) => { por[x.ranura] = x.id; });
    st.puestas = new Set([...Object.values(por), ...zona().cosas.filter((x) => x.sobre).map((x) => x.id)]);
  }
  todoPuesto();
  const escena = h("div", { class: "cat-prueba-escena", role: "img" });
  const lista = h("div", { class: "cat-prueba-cosas" });
  const mando = h("div", { class: "cat-prueba-mando" });
  function pintarEscena() {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), viste = puesto();
    svg.setAttribute("viewBox", "-84 -98 168 116");
    const nivel = st.nivel === "grande" && st.peloton ? "normal" : st.nivel;
    const quien = (i) => ({ foto: st.foto ? "/icono-192.png" : null, reloj: st.reloj, color: "var(--" + "viaje-g" + i + ")", viste, nivel: nivel === "grande" ? undefined : nivel, regiones: st.regiones });
    if (st.peloton) {
      const p = CORREDOR.peloton(svg, [0, 1, 2, 3, 4, 5].map((i) => quien(((st.color - 1 + i) % 12) + 1)), 0);
      p.coloca(0, 0, 1, 1); p.pose(st.pose, 0);
    } else {
      const m = (st.cuerpo === "figura" ? CORREDOR.figura : CORREDOR.monito)(svg, quien(st.color));
      m.coloca(0, 0, 1, 1); m.pose(st.pose, 0);
    }
    escena.setAttribute("aria-label", `${zona().nombre}: ${viste.length ? viste.map((id) => zona().cosas.find((x) => x.id === id).nombre).join(", ") : V("nada")}`);
    escena.replaceChildren(svg);
  }
  function pintarCosas() {
    lista.replaceChildren(...zona().cosas.map((x) => {
      const b = h("button", { type: "button", class: "chip cat-prueba-cosa", "aria-pressed": String(st.puestas.has(x.id)), title: x.lugar, onclick: () => {
        if (st.puestas.has(x.id)) st.puestas.delete(x.id); else st.puestas.add(x.id);
        b.setAttribute("aria-pressed", String(st.puestas.has(x.id))); pintarEscena();
      } }, x.nombre, x.sobre ? h("small", {}, ` · ${V("mejora_de", { base: zona().cosas.find((y) => y.id === x.sobre).nombre })}`) : null);
      return b;
    }));
  }
  const seg = (etiqueta, id, activo, opciones, onCambio) => DS.segmento({ etiqueta, modo: "grupo", id, activo, opciones: opciones.map(([i, t]) => ({ id: i, texto: t })), onCambio });
  function controles() {
    const colores = h("select", { id: "cat-prueba-color", "aria-label": V("color"), onchange: (e) => { st.color = +e.target.value; pintarEscena(); } },
      Array.from({ length: 12 }, (_, i) => h("option", { value: String(i + 1), ...(st.color === i + 1 ? { selected: "" } : {}) }, `${V("color")} ${i + 1}`)));
    mando.replaceChildren(
      ...(ZONAS_VESTUARIO.length > 1 ? [seg(V("zona"), "cat-prueba-zona", st.zona, ZONAS_VESTUARIO.map((z) => [z.zona, z.nombre]), (id) => { st.zona = id; todoPuesto(); pintarCosas(); pintarEscena(); })] : []),
      seg(V("cuerpo"), "cat-prueba-cuerpo", st.cuerpo, [["monito", V("monito")], ["figura", V("figura")]], (id) => {
        st.cuerpo = id; st.nivel = id === "figura" ? "grande" : st.nivel === "grande" ? "normal" : st.nivel; controles(); pintarEscena();
      }),
      seg(V("pose"), "cat-prueba-pose", st.pose, ["quieto", "corre", "festeja", "gana"].map((p) => [p, V(p)]), (id) => { st.pose = id; pintarEscena(); }),
      seg(V("detalle"), "cat-prueba-detalle", st.nivel, [["grande", V("grande")], ["normal", V("normal")], ["mini", V("mini")]], (id) => {   // grande = la figura con detalle; los otros, el monito
        st.nivel = id; st.cuerpo = id === "grande" ? "figura" : "monito"; controles(); pintarEscena();
      }),
      seg(V("foto"), "cat-prueba-foto", st.foto ? "si" : "no", [["si", V("con_foto")], ["no", V("sin_foto")]], (id) => { st.foto = id === "si"; pintarEscena(); }),
      seg(V("reloj"), "cat-prueba-reloj", st.reloj ? "si" : "no", [["si", V("con_reloj")], ["no", V("sin_reloj")]], (id) => { st.reloj = id === "si"; pintarEscena(); }),
      colores,
      h("div", { class: "cat-prueba-botones" },
        DS.boton(V("todo"), { variante: "sec", chico: true, onclick: () => { todoPuesto(); pintarCosas(); pintarEscena(); } }),
        DS.boton(V("ninguna"), { variante: "sec", chico: true, onclick: () => { st.puestas = new Set(); pintarCosas(); pintarEscena(); } }),
        DS.boton(V("peloton"), { variante: "sec", chico: true, "aria-pressed": String(st.peloton), onclick: (e) => { st.peloton = !st.peloton; e.currentTarget.setAttribute("aria-pressed", String(st.peloton)); pintarEscena(); } }),
        DS.boton(V("regiones"), { variante: "sec", chico: true, "aria-pressed": String(st.regiones), onclick: (e) => { st.regiones = !st.regiones; e.currentTarget.setAttribute("aria-pressed", String(st.regiones)); pintarEscena(); } })));
  }
  controles(); pintarCosas(); pintarEscena();
  def("Tu viaje", V("titulo"), "VESTUARIO · CORREDOR.figura()", V("que"), h("div", { class: "cat-prueba" }, mando, escena, h("p", { class: "que" }, V("cosas")), lista));
}

// Celebraciones: la misma tarjeta que usará la app. Cada una carga en su cuadro final; ↻ Repetir la anima (una a la vez).
const CELEBRACIONES = [
  ["sesion", "Sesión cumplida", {}, [T("sitio.celebra.l_hecha", { nombre: "Fácil", min: 32 }), T("sitio.celebra.l_llevas", { n: 3, total: 4 })]],
  ["semana", "Semana completa", {}, [T("sitio.celebra.l_hecha", { nombre: "Larga", min: 65 }), T("sitio.celebra.l_cumpliste", { n: 4 })]],
  ["plan", "Plan terminado", {}, [T("sitio.celebra.l_plan", { semanas: 12, hechas: 31, total: 36 })]],
  ["record", "Récord personal", { antes_s: 1720, ahora_s: 1675 }, [T("sitio.celebra.l_tiempo", { tiempo: "27:55" }), T("sitio.celebra.l_antes", { tiempo: "28:40" })]],
  ["carrera", "Carrera terminada", {}, [T("sitio.celebra.l_carrera", { km: 10, tiempo: "58:12" }), T("sitio.celebra.l_carreras", { n: 3 })]],
  ["grasa", "InBody: bajó la grasa", {}, [T("sitio.celebra.l_grasa", { antes: "18.9", ahora: "17.6" })]],
  ["musculo", "InBody: subió el músculo", {}, [T("sitio.celebra.l_musculo", { antes: "35.4", ahora: "36.1" })]],
  ["ambas", "InBody: grasa y músculo", {}, [T("sitio.celebra.l_grasa", { antes: "18.9", ahora: "17.6" }), T("sitio.celebra.l_musculo", { antes: "35.4", ahora: "36.1" })]],
  ["prime", "InBody: prime superado", {}, [T("sitio.celebra.l_prime", { ahora: "16.8" }), T("sitio.celebra.l_prime_antes", { antes: "17.2" })]],
  ["cosa", "Viajes: ¡Ganaste!", { nuevas: ["hamaca", "sombrero_playa"], nombres: ["Hamaca", "Sombrero de playa"], viste: [] }, ["Dato de la cosa."], [{ id: "hamaca", texto: "Hamaca · Valladolid · Los del domingo" }, { id: "sombrero_playa", texto: "Sombrero de playa · Izamal" }]],
];
for (const [tipo, nombre, datos, lineas, filas] of CELEBRACIONES) {
  const titulo = T(`sitio.celebra.t_${tipo}`, { dist: "5 km", nombre: "Hamaca" });
  def("Celebraciones", nombre, `CELEBRA.tarjeta() · ${tipo}`, "Se ve en su cuadro final; ↻ Repetir la anima. En la app se abre arriba de Hoy (o de Cuerpo), corre una vez y se recuerda en el teléfono. Con «reducir movimiento»: cuadro final y sin ↻.",
    CELEBRA.tarjeta({ titulo, lineas, filas, escena: CELEBRA.escena(tipo, datos) }).nodo);
}
for (const [nombre, otraVez] of [["Viajes: ¡Llegaste!", false], ["Viajes: ¡Ganaste otra vez el sello!", true]]) {   // the arrival card: the stamp, a prize and a «Ver» button per row
  const sello = { id: "yucatan/progreso/p", nombre: "Progreso", dibujo: "faro", hecho: true, grupo: false, dorado: otraVez, numero: otraVez ? 2 : null };
  def("Celebraciones", nombre, "CELEBRA.tarjeta() · llegada", "El sello y cada cosa ganada con su botón «Ver» (sello → pasaporte, lo demás → Mi monito). Repetir una ruta dice «otra vez» con su ×N.",
    CELEBRA.tarjeta({ titulo: T(otraVez ? "sitio.celebra.t_otra_vez" : "sitio.celebra.t_llegaste", { ruta: "Progreso", n: 2 }), lineas: [],
      filas: [{ id: "sello:p-progreso-ida-1", texto: T("sitio.celebra.l_sello", { ruta: "Progreso" }), sello, href: "#viaje/mio/pasaporte", ver: T("sitio.celebra.ver_pasaporte") },
        { id: "premio_yucatan_baile1", texto: "Baile de Yucatán 1", href: "#monito/yucatan", ver: T("sitio.celebra.ver") }],
      escena: CELEBRA.escena("cosa", { nuevas: ["premio_yucatan_baile1"], nombres: ["Baile de Yucatán 1"], viste: [] }) }).nodo);
}

const raiz = document.getElementById("catalogo");
const nodos = Object.entries(GRUPOS).map(([nombre, bloques]) => [nombre, bloques, nodoGrupo(nombre, bloques)]);
for (const [, , g] of nodos) raiz.append(g);
abrirPedido(nodos, new URLSearchParams(location.search).get("abre"));
