// Pide data.json desde el primer instante (antes de los CSS y del resto de los scripts). Solo index.html lo carga.
// Ruta relativa: en /a/<id>/ resuelve a /a/<id>/data.json. iniciar() (vistas.js) toma este pedido una sola vez.
window.PEDIDO_DATOS = fetch("data.json", { cache: "no-cache" });
window.PEDIDO_DATOS.catch(() => {});   // aparte: evita unhandledrejection sin reemplazar la promesa
