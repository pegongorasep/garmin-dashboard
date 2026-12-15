// Lo corre tests/test_vestuario_sitio.py: mide cada cosa de site/vestuario.js sin navegador (evaluador mínimo de SVG) y revisa que quede dentro de la región de su
// ranura, que las regiones no se enciman y que las poses se arman. Uso: node vestuario_regiones.js vestuario.js corredor.js. Salida: JSON.
const fs = require("fs"), vm = require("vm");
const src = process.argv.slice(2).map((f) => fs.readFileSync(f, "utf8")).join("\n");
const dummy = () => ({ setAttribute() {}, appendChild() {}, addEventListener() {}, remove() {}, style: {} });
const ctx = { document: { createElementNS: dummy, body: dummy() }, matchMedia: () => ({ matches: false }), console };
vm.createContext(ctx);
const C = vm.runInContext(src + "\n;CORREDOR", ctx);
const { COSAS: PIEZAS, CUERPOS, REGIONES, huesos, marcos, dibujo } = C.datos;
const mul = (a, b) => [a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3], a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5]];
const num = (s) => (s.match(/-?\d*\.?\d+(?:e-?\d+)?/g) || []).map(Number);
function trans(t) {
  let M = [1, 0, 0, 1, 0, 0];
  (t || "").replace(/(\w+)\(([^)]*)\)/g, (_, f, a) => {
    const n = num(a); let T = [1, 0, 0, 1, 0, 0];
    if (f === "translate") T = [1, 0, 0, 1, n[0], n[1] || 0];
    else if (f === "scale") T = [n[0], 0, 0, n.length > 1 ? n[1] : n[0], 0, 0];
    else if (f === "rotate") { const c = Math.cos(n[0] * Math.PI / 180), s = Math.sin(n[0] * Math.PI / 180); T = [c, s, -s, c, 0, 0]; if (n.length > 2) T = mul(mul([1, 0, 0, 1, n[1], n[2]], T), [1, 0, 0, 1, -n[1], -n[2]]); }
    M = mul(M, T);
  });
  return M;
}
function bboxSvg(str, base = [1, 0, 0, 1, 0, 0]) {
  const bb = [1e9, 1e9, -1e9, -1e9], st = [base], re = /<(\/?)(\w+)([^>]*?)(\/?)>/g; let m;
  const add = (x, y) => { const t = st[st.length - 1]; const X = t[0] * x + t[2] * y + t[4], Y = t[1] * x + t[3] * y + t[5]; bb[0] = Math.min(bb[0], X); bb[1] = Math.min(bb[1], Y); bb[2] = Math.max(bb[2], X); bb[3] = Math.max(bb[3], Y); };
  while ((m = re.exec(str))) {
    const [, cierra, tag, attrs, auto] = m, at = {}; attrs.replace(/([\w-]+)="([^"]*)"/g, (_, k, v) => (at[k] = v));
    if (cierra) { st.pop(); continue; }
    const t = mul(st[st.length - 1], trans(at.transform));
    if (tag === "g") { if (!auto) st.push(t); else { st.push(t); st.pop(); } continue; }
    st.push(t);
    if (tag === "circle") { const x = +at.cx || 0, y = +at.cy || 0, r = +at.r; add(x - r, y - r); add(x + r, y + r); }
    else if (tag === "ellipse") { const x = +at.cx || 0, y = +at.cy || 0; add(x - at.rx, y - at.ry); add(+x + +at.rx, +y + +at.ry); }
    else if (tag === "rect") { const x = +at.x || 0, y = +at.y || 0; add(x, y); add(x + +at.width, y + +at.height); }
    else if (tag === "path") {
      let cx = 0, cy = 0, sx = 0, sy = 0;
      (at.d.match(/[a-zA-Z][^a-zA-Z]*/g) || []).forEach((seg) => {
        const c = seg[0], n = num(seg.slice(1)), rel = c === c.toLowerCase(), C = c.toUpperCase(), ox = rel ? cx : 0, oy = rel ? cy : 0;
        const q = (p0, p1, p2) => { for (let i = 0; i <= 12; i++) { const s = i / 12, a = (1 - s) * (1 - s), b = 2 * (1 - s) * s, e = s * s; add(a * p0[0] + b * p1[0] + e * p2[0], a * p0[1] + b * p1[1] + e * p2[1]); } };
        if (C === "Z") { cx = sx; cy = sy; return; }
        if (C === "H") { n.forEach((v) => { cx = ox + v; add(cx, cy); }); return; }
        if (C === "V") { n.forEach((v) => { cy = oy + v; add(cx, cy); }); return; }
        const paso = { M: 2, L: 2, T: 2, Q: 4, S: 4, C: 6, A: 7 }[C];
        for (let i = 0; i + paso <= n.length; i += paso) {
          const a = n.slice(i, i + paso), bx = rel ? cx : 0, by = rel ? cy : 0;
          if (C === "Q") { q([cx, cy], [bx + a[0], by + a[1]], [bx + a[2], by + a[3]]); cx = bx + a[2]; cy = by + a[3]; }
          else if (C === "C") { for (let k = 0; k <= 12; k++) { const s = k / 12, u = 1 - s; add(u * u * u * cx + 3 * u * u * s * (bx + a[0]) + 3 * u * s * s * (bx + a[2]) + s * s * s * (bx + a[4]), u * u * u * cy + 3 * u * u * s * (by + a[1]) + 3 * u * s * s * (by + a[3]) + s * s * s * (by + a[5])); } cx = bx + a[4]; cy = by + a[5]; }
          else if (C === "A") { cx = bx + a[5]; cy = by + a[6]; add(cx, cy); }
          else { cx = bx + a[paso - 2]; cy = by + a[paso - 1]; add(cx, cy); if (C === "M" && i === 0) { sx = cx; sy = cy; } }
        }
      });
    }
    st.pop(); if (!auto) { /* etiqueta abierta rara: ignorar */ }
  }
  return bb[0] > bb[2] ? null : bb;
}
const out = { cajas: {}, fuera: { monito: [], figura: [] }, encimadas: { monito: C.regionesEncimadas("monito"), figura: C.regionesEncimadas("figura") }, grandes: [] };
const tol = 1;
for (const cual of ["monito", "figura"]) {
  const d = CUERPOS[cual], F = marcos(d, huesos(d.M, "quieto", 0));
  for (const id of Object.keys(PIEZAS)) {
    const reg = REGIONES[C.ranuraDe(id)], [x0, y0, x1, y1] = reg.caja(d); let U = null;
    PIEZAS[id].partes.forEach((x) => {
      const b = bboxSvg(dibujo(x, d)); if (!b) return;
      if (!([].concat(reg.marco)).includes(x.marco)) out.fuera[cual].push(`${id}: marco ${x.marco} (región ${reg.marco})`);
      else if (b[0] < x0 - tol || b[1] < y0 - tol || b[2] > x1 + tol || b[3] > y1 + tol) out.fuera[cual].push(`${id}${x.detalle ? " (detalle)" : ""} [${b.map((v) => v.toFixed(1))}] fuera de ${C.ranuraDe(id)} [${x0},${y0},${x1},${y1}]`);
      if (cual === "monito" && !x.detalle) { const w = bboxSvg(dibujo(x, d), trans(C.datos.tf(F[x.marco]))); U = U ? [Math.min(U[0], w[0]), Math.min(U[1], w[1]), Math.max(U[2], w[2]), Math.max(U[3], w[3])] : w; }
    });
    if (cual === "monito") {
      const p = 0.5, x = Math.floor(U[0] - p), y = Math.floor(U[1] - p), X = Math.ceil(U[2] + p), Y = Math.ceil(U[3] + p);
      out.cajas[id] = `${x} ${y} ${X - x} ${Y - y}`;
      if (x < -22 || X > 22 || y < -75 || Y > 5) out.grandes.push(`${id}: ${x} ${y} ${X} ${Y}`);
    }
  }
}
// Las poses: cada cuerpo con todas las cosas, en las cinco poses (y el nivel mini) sin tronar; al animar solo cambian atributos de las partes.
out.poses = [];
for (const cual of ["monito", "figura"]) for (const nivel of ["normal", "mini"]) {
  if (cual === "figura" && nivel === "mini") continue;
  const c = C[cual](ctx.document.body, { reloj: true, color: "x", foto: "f.png", viste: Object.keys(PIEZAS), nivel, regiones: true });
  ["quieto", "mira", "corre", "festeja", "gana"].forEach((p) => { c.pose(p, 1.3); c.coloca(0, 0, 1, 1); out.poses.push(`${cual}/${nivel}/${p}`); });
}
console.log(JSON.stringify(out));
