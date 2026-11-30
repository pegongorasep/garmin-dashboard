// Franja del historial por meses, sin navegador ni red: la barra no se reinicia entre meses, el tipo nuevo sí la reinicia,
// `franja:mes` sale cuando el mes sube y un fallo de red suelto no mata la franja (el tercero seguido sí).
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const entradas = [], eventos = [], solicitudes = [], pendientes = [];
function nodo() {
  return {dataset: {}, style: {}, hidden: false, classList: {toggle() {}},
    append(...xs) { this.hijos = (this.hijos || []).concat(xs); }, prepend(x) { entradas.push(x); },
    setAttribute() {}, closest() { return null; }};
}
global.window = {dispatchEvent(e) { eventos.push(e); return true; }, matchMedia() { return {matches: true}; }};
global.matchMedia = window.matchMedia;
global.location = {pathname: '/'};
global.document = {currentScript: {dataset: {campo: 'csrf', solicitando: 'SOLICITANDO', fallo: 'ERROR'}},
  body: nodo(), documentElement: {}, createElement: nodo, getElementById() { return null; },
  querySelector() { return null; }, addEventListener() {}, hidden: false};
global.CustomEvent = class { constructor(type, args) { this.type = type; this.detail = args.detail; } };
global.requestAnimationFrame = () => 1; global.cancelAnimationFrame = () => {};
global.setTimeout = (f) => { pendientes.push(f); return pendientes.length; }; global.clearTimeout = () => {};
global.fetch = () => new Promise((resolve, reject) => solicitudes.push({resolve, reject}));
vm.runInThisContext(fs.readFileSync(process.argv[2], 'utf8'));
const tick = () => new Promise(resolve => setImmediate(resolve));
const ancho = () => entradas[0].hijos[1].hijos[0].style.width;
const meses = () => eventos.filter(e => e.type === 'franja:mes').map(e => e.detail.n);
const vivo = (tipo, porcentaje, n) => ({estado: 'corriendo', tipo, texto: 'T', porcentaje, tope: porcentaje + 1, mes: n ? {n, total: 12} : null});
(async () => {
  const p = window.Franja._pintar;
  p(vivo('comprobacion', 60, null));
  assert.equal(ancho(), '60.00%');
  p(vivo('historial', 8.3, 1));   // comprobación -> historial: la barra vuelve a 0 y parte de ahí
  assert.equal(ancho(), '8.30%');
  assert.deepEqual(meses(), []);
  p({estado: 'esperando', tipo: 'historial', texto: 'T', porcentaje: 8.3, tope: 8.7, mes: {n: 2, total: 12}});   // entre meses: sigue viva
  assert.equal(ancho(), '8.30%');
  p(vivo('historial', 9, 2));
  assert.equal(ancho(), '9.00%');   // mismo tipo: no se reinicia
  assert.deepEqual(meses(), [2]);
  p(vivo('historial', 10, 2));
  assert.deepEqual(meses(), [2]);   // el mes no subió
  assert.equal(window.Franja.viva(), true);

  // Fallos de red: los dos primeros siguen sondeando; el tercero pinta el error.
  for (let i = 1; i <= 3; i++) {
    const antes = solicitudes.length;
    pendientes.pop()();   // el sondeo agendado
    assert.equal(solicitudes.length, antes + 1);
    solicitudes[antes].reject(new Error('offline'));
    await tick();
    assert.equal(window.Franja.viva(), i < 3);
  }
  assert.equal(entradas[0].hijos[0].hijos[0].textContent, 'ERROR');

  // Un sondeo bueno pone la cuenta en 0: dos fallos, uno bueno y dos fallos más no llegan a tres seguidos.
  p(vivo('historial', 20, 3));
  const sondeo = async (bien) => {
    const antes = solicitudes.length;
    pendientes.pop()();
    bien ? solicitudes[antes].resolve({ok: true, json: async () => ({sinc: vivo('historial', 21, 3)})}) : solicitudes[antes].reject(new Error('x'));
    await tick();
  };
  await sondeo(false); await sondeo(false); await sondeo(true); await sondeo(false); await sondeo(false);
  assert.equal(window.Franja.viva(), true);
})().catch(e => { console.error(e); process.exitCode = 1; });
