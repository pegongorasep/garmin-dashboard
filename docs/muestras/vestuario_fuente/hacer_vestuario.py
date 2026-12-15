import re, sys, json, ast
sys.path.insert(0, "/private/tmp/claude-501/-Users-pedro-antonio-Desktop-garmin/7b4ee549-5c45-407f-9a4f-25ea8a563314/scratchpad")
from datos_vest import YUCATAN, HOLANDA
S = "/private/tmp/claude-501/-Users-pedro-antonio-Desktop-garmin/7b4ee549-5c45-407f-9a4f-25ea8a563314/scratchpad/"
R = "/Users/pedro-antonio/Desktop/garmin/"
tok = open(R + "site/tokens.css").read()
base = open(S + "hacer_muestra.py").read()
rd = lambda f: open(S + f).read()

import armar_corredor
medida = armar_corredor.medir()
print("FUERA monito:", medida["fuera"]["monito"]); print("FUERA figura:", medida["fuera"]["figura"]); print("ENCIMADAS:", medida["encimadas"]); print("GRANDES:", medida["grandes"])
cor = armar_corredor.armar(medida["cajas"])
open(S + "corredor_vestuario.js", "w").write(cor)
tree = ast.parse(base)
camino_pasos = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "PASOS"][0]
camino_nombre = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "NOMBRE"][0]

CSS = tok + r'''
body { background: var(--page); color: var(--ink); font: 15px/1.5 var(--font-sans); margin: 0; padding-inline: max(16px, env(safe-area-inset-left, 0px)) max(16px, env(safe-area-inset-right, 0px)); padding-block: 24px 48px; }
main { max-width: 640px; margin: 0 auto; display: grid; gap: 28px; }
h1 { font-size: 24px; margin: 0; text-wrap: balance; } h2 { font-size: 18px; margin: 0; }
p { margin: 0; color: var(--ink-2); }
.tarjeta { background: var(--surface); border-radius: var(--radius-card); padding: 16px; display: grid; gap: 12px; }
.final { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; text-align: center; font-size: 12px; color: var(--muted); }
.final svg { width: 100%; height: auto; background: var(--viaje-tierra); border-radius: var(--radius-inner); }
.chico { display: flex; gap: 24px; align-items: flex-end; flex-wrap: wrap; }
.chico figure { margin: 0; display: grid; gap: 4px; justify-items: center; font-size: 12px; color: var(--muted); }
.chico .fondo { background: var(--viaje-tierra); border-radius: var(--radius-inner); padding: 6px 10px; }
.grande-fila { display: grid; gap: 12px; }
.pelotones { display: flex; gap: 24px; align-items: flex-end; flex-wrap: wrap; }
.pelotones figure { margin: 0; display: grid; gap: 4px; justify-items: center; font-size: 12px; color: var(--muted); }
.pelotones .fondo { background: var(--viaje-tierra); border-radius: var(--radius-inner); padding: 6px 10px; }
.opciones { display: flex; gap: 16px; flex-wrap: wrap; }
#grande { width: 100%; height: min(70vh, 560px); background: var(--viaje-tierra); border-radius: var(--radius-inner); flex: none; }
.poses { display: grid; gap: 8px; align-content: start; }
.poses button { font: inherit; font-size: 13px; padding: 6px 14px; border-radius: var(--radius-pill); border: 1px solid var(--grid); background: transparent; color: var(--ink); cursor: pointer; }
.poses button[aria-pressed="true"] { background: var(--accent-bg); color: var(--accent); border-color: var(--accent); }
.opc { display: flex; gap: 8px; align-items: center; font-size: 13px; color: var(--ink-2); }
.lista { display: grid; gap: 10px; }
.paso { display: grid; grid-template-columns: 96px minmax(0, 1fr); gap: 12px; background: var(--surface); border-radius: var(--radius-inner); padding: 10px; align-items: center; }
.paso .mono { background: var(--viaje-tierra); border-radius: 12px; width: 96px; height: 110px; }
.paso .mono svg { width: 100%; height: 100%; display: block; }
.tit { display: flex; gap: 8px; align-items: baseline; flex-wrap: wrap; }
.tit b { font-size: 16px; } .km { color: var(--muted); font-size: 13px; font-variant-numeric: tabular-nums; }
.que { display: flex; gap: 8px; align-items: center; font-size: 14px; color: var(--ink); }
.que svg { width: 30px; height: 30px; background: var(--viaje-tierra); border-radius: 8px; padding: 2px; flex: none; }
.rempl { color: var(--muted); font-size: 12px; }
.chip { font-size: 11px; font-weight: 600; letter-spacing: .04em; text-transform: uppercase; padding: 1px 8px; border-radius: var(--radius-pill); white-space: nowrap; }
.chip.ranura { background: var(--grid); color: var(--ink-2); }
.chip.puesta { background: var(--accent-bg); color: var(--accent); }
.chip.guardada { background: rgba(255, 210, 87, 0.16); color: var(--viaje-dorado); }
.globo { font-size: 13px; color: var(--ink-2); background: var(--page); border-radius: 12px; padding: 8px 10px; }
.globo .n { color: var(--muted); font-size: 11px; margin-left: 4px; }
'''
HEAD = '<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'

def zona_html(archivo, titulo, intro, items, nota):
    z = {"titulo": titulo, "items": items}
    html = f'''<!doctype html><html lang="es"><head>{HEAD}<title>{titulo}</title><style>{CSS}</style></head><body>
<main>
  <header style="display:grid;gap:8px"><h1>{titulo}</h1><p>{intro}</p></header>
  <section class="tarjeta">
    <h2>Así llega al final</h2>
    <div class="final" id="final"></div>
    <p>A tamaño real: como se ve en la tarjeta de Hoy y en el mapa del grupo. {nota}</p>
    <div class="chico" id="chico"></div>
    <h2>En grande</h2>
    <div class="grande-fila"><svg id="grande" viewBox="-50 -90 100 96" aria-hidden="true"></svg>
      <div class="poses"><button data-pose="quieto" aria-pressed="true">Quieto</button><button data-pose="corre" aria-pressed="false">Corre</button><button data-pose="festeja" aria-pressed="false">Festeja</button><button data-pose="gana" aria-pressed="false">Gana</button>
      <div class="opciones"><label class="opc"><input type="checkbox" id="reloj"> Con reloj Garmin</label><label class="opc"><input type="checkbox" id="regiones"> Ver regiones</label></div></div></div>
    <p>La figura (cabeza chica, cuello, brazos y piernas largos) lleva además la capa «detalle». Las regiones punteadas son una caja fija por ranura, en el marco de su parte del cuerpo.</p>
    <p id="revision"></p>
  </section>
  <section class="tarjeta">
    <h2>Pelotón de 6 (identidad y mapa)</h2>
    <div class="pelotones"><figure><div class="fondo" id="pel-normal"></div><figcaption>Normal: 6 colores de grupo (--viaje-g1…g6), el 3.º con «foto»</figcaption></figure>
      <figure><div class="fondo" id="pel-mini"></div><figcaption>Mini (mapa), ≈22 px de alto</figcaption></figure>
      <figure><div class="fondo" id="pel-mini-x4"></div><figcaption>Mini, ampliado ×4: solo cabeza, espalda, hombros y torso</figcaption></figure></div>
    <p>El aro de color y la foto siempre se ven: los sombreros van encima del aro, nunca sobre la cara, y la playera es un estampado que no cambia el color del cuerpo.</p>
  </section>
  <section style="display:grid;gap:12px"><h2>Lugar por lugar</h2><div class="lista" id="lista"></div></section>
</main>
<script>
{cor}
const ZONA = {json.dumps(z, ensure_ascii=False)};
{rd("pagina_zona.js")}
</script></body></html>'''
    open(R + "docs/muestras/" + archivo, "w").write(html)

zona_html("vestuario_yucatan.html", "Vestuario de Yucatán",
  "13 lugares, 13 cosas. En cada ranura va una sola: la más nueva. Las otras quedan guardadas. Nada en la mano; el reloj sigue en la otra muñeca y la pulsera va en la de atrás.",
  YUCATAN, "El monito del final lleva 9 de las 13: el collar de jade, los lentes, la playera amarilla y el jipi quedan guardados.")
zona_html("vestuario_holanda.html", "Vestuario de Holanda",
  "18 lugares, 18 cosas. En cada ranura va una sola: la más nueva. Las otras quedan guardadas. Nada en la mano; el reloj sigue en la otra muñeca y la pulsera va en la de atrás.",
  HOLANDA, "El monito del final lleva 9 de las 18.")

# ── Mi monito ──
SOBRE = {"cinta": "baston", "empunadura": "baston", "calcetines": "botas", "torre": "mochila", "calabaza": "baston", "compostela": "mochila", "flor": "sombrero", "borla": "calabaza", "estrella": "mochila", "concha": "mochila", "concha_oro": "concha"}
RANURA_C = {"baston": "mano", "botas": "pies", "mochila": "espalda", "sombrero": "cabeza", "capa": "hombros"}
CORTO = {"baston": "bastón", "botas": "botas", "mochila": "mochila", "calabaza": "calabaza", "sombrero": "sombrero", "concha": "concha"}
NOMBRE_C = {"baston": "Bastón", "cinta": "Cinta roja", "botas": "Botas", "empunadura": "Empuñadura de cuero", "calcetines": "Calcetines de lana", "mochila": "Mochila", "calabaza": "Calabaza", "torre": "Torrecita de la muralla", "sombrero": "Sombrero", "capa": "Capa", "concha": "Concha", "compostela": "Tubo de la Compostela", "flor": "Flor en el sombrero", "borla": "Borla", "estrella": "Estrella de mar", "concha_oro": "Concha dorada"}
fechas = ["4 nov", "7 nov", "10 nov", "13 nov", "17 nov", "20 nov", "24 nov", "28 nov"]
camino = []
for lugar, km, pid, tipo, frase in camino_pasos:
    if not pid: continue
    pid = "calabaza" if pid == "calabaza" else pid
    d = {"id": pid, "lugar": lugar, "nombre": NOMBRE_C[pid], "frase": frase, "corto": CORTO.get(pid, pid)}
    if pid in SOBRE: d["sobre"] = SOBRE[pid]
    else: d["ranura"] = RANURA_C[pid]
    camino.append(d)
for d, f in zip(camino, fechas): d["fecha"] = f
# la calabaza es mejora del bastón; la borla, de la calabaza (ya lo dice SOBRE)
def conv(lista, fechas0):
    out = []
    for i, (lugar, pid, ranura, nombre, frase) in enumerate(lista):
        out.append({"id": pid, "lugar": lugar, "nombre": nombre, "frase": frase, "ranura": ranura, "fecha": fechas0[i] if i < len(fechas0) else ""})
    return out
fy = ["2 sep", "6 sep", "11 sep", "15 sep", "19 sep", "24 sep", "29 sep", "4 oct", "9 oct"]
fh = ["12 oct", "15 oct", "18 oct", "21 oct", "25 oct", "29 oct", "2 nov"]
ZONAS = {
 "camino": {"titulo": "Camino de Santiago", "items": camino, "n": 8, "enCurso": True, "faltan": 20},
 "yucatan": {"titulo": "Yucatán", "items": conv(YUCATAN, fy + ["13 oct", "17 oct"]), "n": 11, "enCurso": True, "faltan": 12},
 "holanda": {"titulo": "Holanda", "items": conv(HOLANDA, fh), "n": 7, "enCurso": False},
}
completo = json.loads(json.dumps(ZONAS["camino"])); completo.update({"titulo": "Camino de Santiago", "n": len(completo["items"]), "enCurso": False})
for d_, f_ in zip(completo["items"], ["4 nov", "7 nov", "10 nov", "13 nov", "17 nov", "20 nov", "24 nov", "28 nov", "1 dic", "4 dic", "7 dic", "10 dic", "13 dic", "16 dic", "19 dic", "22 dic"]): d_["fecha"] = f_
ZONAS["completo"] = completo
MCSS = tok + r'''
html, body { margin: 0; height: 100%; }
body { background: var(--page); color: var(--ink); font: 15px/1.4 var(--font-sans); display: grid; justify-items: center; }
.tel { width: min(100%, 390px); height: 100dvh; max-height: 844px; display: grid; grid-template-rows: 36px 36px min(40vh, 330px) 64px 46px 128px minmax(0, 1fr); gap: 10px; padding: 12px 16px 0; box-sizing: border-box; background: var(--page); overflow: hidden; }
.cab { display: flex; justify-content: space-between; align-items: center; height: 36px; }
.cab h1 { font-size: 20px; margin: 0; }
.cab button { font: inherit; font-size: 12px; border: 1px solid var(--grid); background: transparent; color: var(--ink-2); border-radius: var(--radius-pill); padding: 4px 12px; height: 28px; cursor: pointer; }
.chips { display: flex; gap: 8px; height: 36px; }
.chips button { flex: 1; min-width: 0; font: inherit; font-size: 13px; border-radius: var(--radius-pill); border: 1px solid var(--grid); background: var(--surface); color: var(--ink-2); cursor: pointer; height: 36px; }
.chips button[aria-selected="true"] { background: var(--accent-bg); color: var(--accent); border-color: var(--accent); font-weight: 400; box-shadow: inset 0 0 0 1px var(--accent); }
#escena { width: 100%; height: 100%; background: var(--viaje-tierra); border-radius: var(--radius-card); display: block; cursor: pointer; }
.cuenta { display: grid; grid-template-columns: 44px minmax(0, 1fr) auto; gap: 10px; align-items: center; height: 64px; }
#chico { width: 42px; height: 60px; background: var(--viaje-tierra); border-radius: var(--radius-inner); }
.cuenta .num { display: grid; grid-template-rows: 1.4em 1.2em; min-width: 0; }
.cuenta .num small { font-size: 12px; color: var(--viaje-dorado); }
.cuenta b.oro { color: var(--viaje-dorado); }
.esc { position: relative; min-height: 0; }
.globito { position: absolute; top: 10px; left: 50%; transform: translate(-50%, -6px); background: var(--surface); color: var(--ink); border: 1px solid var(--viaje-dorado); border-radius: var(--radius-pill); padding: 4px 14px; font-size: 14px; opacity: 0; pointer-events: none; transition: opacity .25s, transform .25s; white-space: nowrap; }
.globito.ver { opacity: 1; transform: translate(-50%, 0); }
.demo { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 10px; align-items: center; height: 46px; }
.demo button, #poner { font: inherit; font-size: 13px; padding: 0 14px; height: 34px; border-radius: var(--radius-pill); border: 1px solid var(--accent); background: var(--accent-bg); color: var(--accent); cursor: pointer; }
.demo span { font-size: 11px; line-height: 1.25; color: var(--muted); overflow: hidden; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; }
@media (prefers-reduced-motion: reduce) { .globito { transition: none; } }
.cuenta b { font-size: 22px; font-weight: 400; font-variant-numeric: tabular-nums; } .cuenta span { color: var(--muted); font-size: 13px; }
.frase { font-size: 13px; color: var(--ink-2); background: var(--surface); border-radius: var(--radius-inner); padding: 8px 12px; overflow: hidden; box-sizing: border-box; height: 128px; margin: 0; display: grid; grid-template-rows: minmax(0, 1fr) 34px; gap: 6px; }
.frase p { margin: 0; overflow: hidden; }
.frase .acc { display: flex; justify-content: flex-end; }
.lista { overflow-y: auto; display: grid; gap: 8px; align-content: start; padding-bottom: 16px; }
.fila { display: grid; grid-template-columns: 44px minmax(0, 1fr) auto; gap: 10px; align-items: center; height: 70px; min-height: 70px; padding: 0 12px; background: var(--surface); border: 0; border-radius: var(--radius-inner); color: var(--ink); text-align: left; font: inherit; cursor: pointer; box-shadow: inset 0 0 0 2px transparent; }
.fila[aria-pressed="true"] { box-shadow: inset 0 0 0 2px var(--accent); }
.fila .ico svg { width: 44px; height: 44px; background: var(--viaje-tierra); border-radius: 10px; padding: 3px; box-sizing: border-box; display: block; }
.fila.cand .ico svg { filter: grayscale(1); opacity: .3; }
.fila.cand { color: var(--muted); }
.txt { display: grid; grid-template-rows: 1.4em 1.3em 1.3em; min-width: 0; }
.txt b { font-weight: 400; font-size: 15px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sub { font-size: 12px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sub.l3 { color: var(--viaje-dorado); }
.chip { font-size: 11px; font-weight: 600; letter-spacing: .04em; text-transform: uppercase; padding: 2px 9px; border-radius: var(--radius-pill); white-space: nowrap; }
.chip.puesta { background: var(--accent-bg); color: var(--accent); }
.chip.guardada { background: var(--grid); color: var(--ink-2); }
.candado { color: var(--muted); display: grid; place-items: center; width: 40px; }
.brilla { animation: brilla 1.3s ease-in-out 2; }
@keyframes brilla { 0%, 100% { filter: none; } 50% { filter: drop-shadow(0 0 3px var(--viaje-dorado)) drop-shadow(0 0 6px var(--viaje-dorado)); } }
@media (prefers-reduced-motion: reduce) { .brilla { animation: none; filter: drop-shadow(0 0 4px var(--viaje-dorado)); } }
'''
mm = f'''<!doctype html><html lang="es"><head>{HEAD}<title>Mi monito</title><style>{MCSS}</style></head><body>
<div class="tel">
  <div class="cab"><h1>Mi monito</h1><button id="tema" type="button">Tema: oscuro</button></div>
  <div class="chips" role="tablist"><button data-z="camino" role="tab" aria-selected="true">Camino</button><button data-z="yucatan" role="tab" aria-selected="false">Yucatán</button><button data-z="holanda" role="tab" aria-selected="false">Holanda</button><button data-z="completo" role="tab" aria-selected="false">Camino ★</button></div>
  <div class="esc"><svg id="escena" role="img" viewBox="-50 -90 100 96" aria-label="Tu monito: tócalo y baila"></svg><div class="globito" id="globito" aria-live="polite"></div></div>
  <div class="cuenta"><svg id="chico" viewBox="-30 -80 60 86" aria-hidden="true"></svg><div class="num"><b id="cuenta"></b><small id="completo"></small></div><span id="zona-nombre"></span></div>
  <div class="demo"><button id="llega" type="button">Llega una cosa nueva</button><span id="demo-txt"></span></div>
  <div class="frase" id="frase" aria-live="polite"><p id="frase-txt"></p><div class="acc"><button id="poner" type="button" style="visibility:hidden">Ponértela</button></div></div>
  <div class="lista" id="lista"></div>
</div>
<script>
{cor}
const ZONAS = {json.dumps(ZONAS, ensure_ascii=False)};
{rd("mi_monito.js")}
</script></body></html>'''
open(R + "docs/muestras/mi_monito.html", "w").write(mm)
print("listo")
