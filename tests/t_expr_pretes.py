"""Le menu des expressions : chaque ligne marche telle quelle, et chacune est expliquée"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import exprs, expr_commandes, expr_words as W, units, fx, js
T = units.T(); compo(1920, 1080); ops = bpy.ops.nemo_kit; sc.render.fps = 25; sc.frame_start, sc.frame_end = 1, 100
def neuf(kind, nom): ops.add_layer(kind=kind); o = bpy.context.object; o.name = nom; bpy.context.view_layer.update(); return o
def cles(o, p, *K):
    for f, v in K:
        sc.frame_set(f)
        if p == "location": o.ak_x, o.ak_y = v
        elif p == "scale": o.scale = (v / 100,) * 3
        elif p == units.ROT: o.rotation_euler[2] = -math.radians(v)
        o.keyframe_insert(p, frame=f)
import math
P, S, R, A, X = "location", "scale", units.ROT, units.OPA, exprs.TEXT
t = neuf("TEXT", "Texte"); a = neuf("RECT", "A"); g = neuf("ELLIPSE", "Calque")
bpy.context.view_layer.update(); L = {o.name: o for o in (a, g, t)}
cles(a, P, (1, (300, 300)), (20, (900, 500))); cles(g, P, (1, (200, 800)), (25, (1400, 700))); cles(a, S, (1, 50), (20, 100)); cles(a, R, (1, 0), (20, 90))
def lire(o, p, f):
    sc.frame_set(f)
    return o.data.body if p == X else [round(getattr(o, k), 2) for k in {P: ("ak_x", "ak_y"), S: ("ak_sx", "ak_sy"), R: ("ak_r",), A: ("ak_opacity",)}[p]]
cur = {**{f: P for f in W.MODELS}}; cur.update(dict(zip([f for f in W.MODELS][4:], (R, P, S, A, X)))); print("ordre", [q.name for q in T.layers(bpy.context)])
below = max((a, g), key=lambda o: [q.name for q in T.layers(bpy.context)].index(o.name))
for fam, L_ in W.MODELS.items():
    for i, (nom, dit, code) in enumerate(L_):
        p = cur[fam]; o = t if p == X else below; code = W.commented(code)
        if "parent" in code: o.parent = next(q for q in (a, g) if q != o)
        e = expr_commandes.put(o, p, code); V = [lire(o, p, f) for f in range(1, 101, 3)]; exprs.remove(o, p); o.parent = None; bouge = len({str(v) for v in V}) > 1
        print("VU", fam, nom, V[0], V[8], V[12], V[20], V[-1]); ok(f"prête : {fam}, {nom}", e is None and len(nom) < 25 and len(dit) < 50 and (bouge or "size" in nom or fam in ("Échelle", "Scale")), (e, dit))
ok("les réglages sont expliqués", all("//" in W.commented(c) for L_ in W.MODELS.values() for _n, _t, c in L_ if c.split(" = ")[0] in W.SAYS and c.split(" = ")[1][0] in "-.0123456789"))
for nom, contenu in (("tableau.csv", "Nom,Name,Prix\nThe,Tea,3\nCafe,Coffee,12\n"), ("infos.json", '{"titre": "Bonjour"}')):      # les fichiers que ce vocabulaire nomme
    with open(os.path.join(OUT, nom), "w", encoding="utf-8") as f_: f_.write(contenu)
    ops.import_footage(filepath=os.path.join(OUT, nom))
for k, L_ in W.WORDS.items():
    for code, dit in L_:
        q = code
        for m, v in (("(a, b)", "([0, 0], [3, 4])"), ("(a)", "([3, 4])"), ("(y, x)", "(1, 2)")): q = q.replace(m, v)
        if "marker" in q: ops.marker("EXEC_DEFAULT") if not sc.timeline_markers else None
        if q == 'comp("Compo")': q = f'comp("{sc.name}").width'
        o, p = (below, P)
        if "effect(" in q: fx.add(bpy.context, below, "slider"); q = f'effect("{fx.FX["slider"][0]}")(1)'
        if "text." in q: o, p = t, X
        if q == "parent": below.parent = a if below != a else g; q = "parent.name"
        # une ligne seule ne donne pas toujours une position : on demande seulement qu'elle se calcule
        r = expr_commandes.put(o, p, f"__q = (function () {{ return 1 }})();\n{q.rstrip(';')};\nvalue"); exprs.remove(o, p); below.parent = None
        ok(f"{k} : {code}", r is None and bool(dit) and len(dit) < 36, r)
print("FIN")
