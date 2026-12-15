import re, json, subprocess
S = "/private/tmp/claude-501/-Users-pedro-antonio-Desktop-garmin/7b4ee549-5c45-407f-9a4f-25ea8a563314/scratchpad/"
R = "/Users/pedro-antonio/Desktop/garmin/"
o = open(R + "site/corredor.js").read().split("\n")
L = lambda a, b: "\n".join(o[a - 1:b]) + "\n"
rd = lambda f: open(S + f).read()
def armar(cajas):
    a = rd("nuevo_A.js").replace("/*@HELPERS@*/", rd("vest_helpers.js")).replace("/*@PIEZAS@*/", rd("vest_piezas.js"))
    c = rd("nuevo_C.js").replace("/*@CAJAS@*/", " ".join(f'{k}: "{v}",' for k, v in cajas.items()))
    return L(1, 57) + a + L(97, 115).replace("function cabeza(padre, r, foto, color)", "function cabeza(padre, r, foto, color, E = 2.4)").replace("r: r + 2.4,", "r: r + E,") + "\n" + rd("nuevo_B.js") + "\n" + L(216, 252) + c
def medir():
    open(S + "corredor_tmp.js", "w").write(armar({}))
    r = subprocess.run(["node", S + "bbox.js", S + "corredor_tmp.js"], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr)
    return json.loads(r.stdout)
if __name__ == "__main__":
    m = medir()
    for k in ("fuera", "encimadas", "grandes"): print(k, json.dumps(m[k], ensure_ascii=False, indent=1))
