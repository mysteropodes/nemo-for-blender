"""La synchro labiale, sans fenêtre : ranger des bouches, écouter une voix fabriquée, poser la suite en dessins liés, corriger, recommencer sur un morceau, ce qui est remplacé reste dans la planche"""
import sys, os, wave; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
exec(open(os.path.join(os.environ["AK_TESTS"], "t_voix.py"), encoding="utf-8").read().split("\nfor qui")[0].split("def ok(")[0]); exec("R = 22050; rng = np.random.default_rng(3)\n" + open(os.path.join(os.environ["AK_TESTS"], "t_voix.py"), encoding="utf-8").read().split("rng = np.random.default_rng(3)\n")[1].split("\nfor qui")[0])
from bl_ext.user_default.nemo_kit import anim2d, bouches as B, cases, couleur, liens, paint, planche, sound
compo(960, 540); sc.ak_2d = True; sc.frame_end = 80; C = bpy.context; OUT = os.environ["AK_OUT"]; os.makedirs(OUT, exist_ok=True)
S_ = ["CLOSED", "WIDE", "ROUND", "SMALL", "OO", "CLOSED"]; x = np.concatenate([vide(.4) if k == "CLOSED" else voyelle(SON[k], .4, 120) for k in S_])
with wave.open(OUT + "/voix.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes((x * 32000).astype(np.int16).tobytes())
def bouche(o, f, h, l=1.0):
    dr = o.data.layers[0].frames.new(f).drawing; dr.add_strokes([24]); s = dr.strokes[0]; s.cyclic = True
    for k, p in enumerate(s.points): p.position, p.radius, p.opacity = (np.cos(k / 12 * np.pi) * l, np.sin(k / 12 * np.pi) * h, 0), .04, 1
    dr.tag_positions_changed()
o = paint.new_layer(C, "Bouches"); [o.data.layers[0].frames.remove(q) for q in [q.frame_number for q in o.data.layers[0].frames]]
F_ = {"CLOSED": (.02, 1), "SMALL": (.3, 1), "WIDE": (1, 1), "ROUND": (.6, .6)}
for i, (h, l) in enumerate(F_.values()): bouche(o, i, h, l)
bouche(o, 4, .1, 2); anim2d.touch(o); C.view_layer.objects.active = o; o.select_set(True)
haut = lambda f: (lambda dr: round(max(p.position[1] for p in dr.strokes[0].points), 2))(next(q.drawing for q in o.data.layers[0].frames if q.frame_number == f)); K = lambda: anim2d.keys(o)
r = bpy.ops.nemo_kit.bouche("EXEC_DEFAULT", do="PROPOSE"); ok("sans voix : rien ne change", r == {"CANCELLED"} and len(K()) == 5)
v = sound.new(C, OUT + "/voix.wav"); sc.frame_set(0); v["ak_start"] = 0.0; C.view_layer.objects.active = o; r = bpy.ops.nemo_kit.bouche("EXEC_DEFAULT", do="PROPOSE"); ok("sans bouches rangées : rien ne change", r == {"CANCELLED"} and len(K()) == 5)
for i, k in enumerate(F_): sc.frame_set(i); bpy.ops.nemo_kit.bouche("EXEC_DEFAULT", do="SLOT", role=k)
T_ = B.table(o); ok("quatre bouches rangées, avec leur nom", list(T_) == ["CLOSED", "SMALL", "WIDE", "ROUND"] and T_["WIDE"].name == "Grande ouverte" and T_["WIDE"].frames == [2], {k: (c.name, c.frames) for k, c in T_.items()})
sc.frame_set(0); r = bpy.ops.nemo_kit.bouche("EXEC_DEFAULT", do="PROPOSE"); Y = {f: haut(f) for f in K()}; attendu = [.02, 1, .6, .3, .6, .02]
ok("la suite suit la voix ; « ou » prend la bouche la plus proche", list(Y.values()) == attendu, Y); t = list(Y); ok("au bon moment, une image avant", r == {"FINISHED"} and all(abs(a - (10 * i - 1)) <= 2 for i, a in enumerate(t) if i), t)
ok("des dessins liés", len({tuple(q) for q in liens.groups(o).values()}) == 2, liens.groups(o)); L = planche.cards(o); ok("le dessin sans rôle est mis de côté", [c.aside is not None for c in L].count(True) == 1 and len(L) == 5, [(c.name, c.frames, c.aside) for c in L])
sc.frame_set(t[3]); bpy.ops.nemo_kit.bouche("EXEC_DEFAULT", do="SLOT", role="WIDE"); ok("corrigé à la main d'un clic", haut(t[3]) == 1.0 and len(K()) == 6, haut(t[3])); ok("la bouche remplacée n'est pas perdue", "SMALL" in B.table(o) and B.table(o)["SMALL"].aside is not None)
cases.span = ([o.name], t[3], t[4] - 1); sc.frame_set(t[3]); avant = {f: haut(f) for f in K() if not t[3] <= f < t[4]}; bpy.ops.nemo_kit.bouche("EXEC_DEFAULT", do="PROPOSE"); cases.span = None; Z = {f: haut(f) for f in K()}
ok("sur des cases choisies : seulement elles", {f: y for f, y in Z.items() if not t[3] <= f < t[4]} == avant and .3 in [y for f, y in Z.items() if t[3] <= f < t[4]], Z); ok("la bouche mise de côté revient, avec son nom", B.table(o)["SMALL"].frames != [] and B.table(o)["SMALL"].name == "Entrouverte")
n = len(planche.cards(o)); bpy.ops.nemo_kit.bouche("EXEC_DEFAULT", do="PROPOSE"); ok("recommencer ne perd ni n'ajoute de dessin", len(planche.cards(o)) == n and list({f: haut(f) for f in K()}.values()) == attendu, (n, len(planche.cards(o)), K()))
v["ak_start"] = 20.0; v.ak_duree = False; bpy.ops.nemo_kit.bouche("EXEC_DEFAULT", do="PROPOSE"); u = [f for f in K() if haut(f) != .02][:1]; ok("la voix déplacée emmène les bouches", u and abs(u[0] - 29) <= 2, K())
bpy.ops.wm.save_as_mainfile(filepath=OUT + "/bouches.blend"); bpy.ops.wm.open_mainfile(filepath=OUT + "/bouches.blend"); o = bpy.data.objects["Bouches"]; ok("enregistré, rouvert : les cases sont encore remplies", list(B.table(o)) == ["CLOSED", "SMALL", "WIDE", "ROUND"], list(B.table(o)))
print("FIN")
