// Run by tests/test_sitio_monito_salida.py: loads site/monito_salida.html's scripts in a tiny fake DOM and calls AhiMonito.poner for each pose and side.
// Usage: node monito_salida.js <site dir>. Output: one JSON line.
const fs = require("fs"), path = require("path"), vm = require("vm");
const site = process.argv[2];
class Nodo {
  constructor(tag) { this.tag = tag; this.attrs = {}; this.hijos = []; this.style = {}; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  appendChild(x) { this.hijos.push(x); return x; }
  removeChild(x) { this.hijos.splice(this.hijos.indexOf(x), 1); }
  get firstChild() { return this.hijos[0] || null; }
  addEventListener() {}
  remove() {}
  set innerHTML(v) { this.html = v; }
}
const svg = new Nodo("svg");
const quedan = [];
const ctx = {
  document: { getElementById: () => svg, createElementNS: (_, t) => new Nodo(t), body: new Nodo("body") },
  matchMedia: () => ({ matches: process.env.REDUCIDO === "1" }), performance: { now: () => 0 },
  requestAnimationFrame: (f) => { quedan.push(f); return quedan.length; }, console,
};
ctx.window = ctx;
vm.createContext(ctx);
const datos = {
  foto: null, reloj: true, zona_inicial: "yucatan",
  zonas: [{ id: "yucatan", nombre: "Yucatán", viste: [] }, { id: "holanda", nombre: "Holanda", viste: [] }],
};
vm.runInContext("window.AHI_MONITO_DATA = " + JSON.stringify(datos) + ";", ctx);
for (const f of ["vestuario.js", "corredor.js", "monito_salida.js"]) vm.runInContext(fs.readFileSync(path.join(site, f), "utf8"), ctx, { filename: f });
const M = ctx.window.AhiMonito;
const hechos = [];
for (const zona of ["yucatan", "holanda", "nada", undefined])
  for (const pose of ["quieto", "camina", "corre"])
    for (const lado of ["izq", "der"]) { M.poner({ zona, pose, lado }); hechos.push([zona, pose, lado]); }
for (let i = 0; i < 3 && quedan.length; i++) quedan.shift()(100 * (i + 1));   // a few animation frames
console.log(JSON.stringify({ hechos: hechos.length, pintado: svg.hijos.length > 0, cuadros: quedan.length }));
