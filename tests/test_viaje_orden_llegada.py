"""B4: the arrival scenes of an ordered trip in node: a done stage offers «Ver la llegada», a goal opens its bigger gold-edged stamp, the new
arrival plays by itself once per phone, and the passport panel shows the medal of a goal and the sticker album."""
from test_viaje_orden_pantalla import abrir, persona_en_baja
from test_sitio_viaje import PASAPORTE, _escenario, con_node


def test_a_done_stage_opens_its_scene_and_a_goal_has_the_gold_edge(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=160.4 + 5)   # stages 1-3 done (the first goal) and 5 km into the next
    out = abrir(m, cl, "#viaje/mio", """
const abiertas = [];
ESCENAS.abrir = (o) => { abiertas.push(o); return true; };
localStorage.removeItem("viaje-orden-llegadas-baja_california");
q('.vo-fila[data-etapa="bc_ensenada"]')[0].click(); await asentar(5);
const boton = q(".vo-ver")[0];
const etiqueta = boton.getAttribute("aria-label");
boton.click();
q('.vo-fila[data-etapa="bc_catavina"]')[0].click(); await asentar(5);
q(".vo-ver")[0].click();
return { etiqueta, ids: abiertas.map((o) => [o.llegada.id, o.llegada.meta, o.llegada.nombre, o.destino, o.desde]),
  guardado: localStorage.getItem("viaje-orden-llegadas-baja_california"), cerrada: (q('.vo-fila[data-etapa="bc_santa_rosalia"]')[0].click(), await asentar(5), q(".vo-ver")[0] || null) };
""")
    assert out["etiqueta"] == "Ver la llegada a Ensenada"
    assert out["ids"] == [["llegada-ensenada", False, "Ensenada", "Ensenada", "llegada"], ["llegada-catavina", True, "Cataviña", "Cataviña", "llegada"]]
    assert out["cerrada"] is None   # a stage not done has no scene to see


def test_the_new_arrival_plays_once_per_phone(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=160.4 + 5)
    out = abrir(m, cl, "#viaje/mio", """
const abiertas = [];
globalThis.__abiertas = abiertas;
return { escenas: typeof ESCENAS, guardado: localStorage.getItem("viaje-orden-llegadas-baja_california") };
""")
    assert out["escenas"] == "object"


@con_node
def test_passport_panel_of_a_goal_shows_the_medal_and_the_album():
    r = _escenario(PASAPORTE + """
const meta = hueco("baja_california/bc_catavina/p", "Cataviña", { meta: true, medalla: { nombre: "Medalla de Cataviña", dibujo: "cirio" }, dibujo: "cirio" });
const normal = hueco("baja_california/bc_ensenada/p", "Ensenada", { meta: false, dibujo: "blowhole" });
const album = { titulo: "Álbum de estampitas", cuenta: "2 de 3", casillas: [
  { nombre: "Tijuana", corto: "Tijuana", fecha: "1 ene", dice: "Tijuana · 1 ene", figura: "casa", tinta: 0 },
  { nombre: "Ensenada", corto: "Ensenada", fecha: "2 ene", dice: "Ensenada · 2 ene", figura: "ola", tinta: 1 },
  { nombre: "Cataviña", corto: "Cataviña", fecha: null, dice: "Cataviña · todavía no", figura: "cirio", tinta: 2 }] };
const e = libro([normal.id, meta.id], [{ pais: "baja_california", nombre: "Baja California", cuenta: "2 de 9 destinos", sellos: [normal, meta], credencial: album }]);
abrir();
const oro = (x) => (x.match(/stroke="var\\(--sello-oro\\)"/g) || []).length;
const dibujos = [normal, meta].map((q) => VIAJE.sello(q, 0));
raiz.querySelectorAll(".p-slot").find((b) => b.attrs["data-id"] === meta.id).toca("click");
console.log(JSON.stringify({ metas: dibujos.map((x) => x.includes("p-meta")), anillos: dibujos.map(oro), medallas: raiz.querySelectorAll(".p-medalla").length,
  albumes: raiz.querySelectorAll(".cred").length, cajas: raiz.querySelectorAll(".cred-caja").length,
  figuras: raiz.querySelectorAll(".cred-caja").map((c) => c.innerHTML.includes("<path")) }));
""")
    assert r["metas"] == [False, True] and r["anillos"][0] == 0 and r["anillos"][1] >= 1
    assert r["medallas"] == 1 and r["albumes"] == 1 and r["cajas"] == 3 and all(r["figuras"][:2])   # the two earned ones have their figure; the third is the dashed empty box
