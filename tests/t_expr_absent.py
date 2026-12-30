"""Un antivirus a retiré un fichier du calcul des expressions : le projet s'ouvre, garde ses valeurs, et le kit dit ce qui manque au lieu de tomber en erreur"""
import os, sys, tempfile; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import expr_commandes, exprs, js

compo(320, 180); S = bpy.context.scene
bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.context.object.name = "A"
P, D = "location", tempfile.mkdtemp()


def relance(files):
    js.FICHIERS = files; js._entier = None; exprs._engine = None
    for d in (exprs._res, exprs._sig, exprs._deps, exprs._data):
        d.clear()


def images():
    r = []
    for f in (1, 10, 20):
        bpy.context.scene.frame_set(f); bpy.context.view_layer.update()
        r.append([round(x, 4) for x in bpy.data.objects["A"].matrix_world.translation])
    return r


e = expr_commandes.put(bpy.data.objects["A"], P, "[time * 100, 20]"); avant, vrais = images(), js.FICHIERS
ok("l'expression bouge le calque", e is None and avant[0] != avant[2], (e, avant))
F = os.path.join(D, "a.blend"); bpy.ops.wm.save_as_mainfile(filepath=F)
relance((*vrais[:2], "absent.js"))
bpy.ops.wm.open_mainfile(filepath=F)
ok("sans le fichier, pas de calcul", not js.available())
exprs.settle(); ok("le projet garde ses valeurs", images() == avant, (images(), avant))
o = bpy.data.objects["A"]
m = expr_commandes.put(o, P, "[1, 2]") or ""
ok("une nouvelle expression : le kit dit ce qui manque, l'ancienne reste", ("manque" in m or "missing" in m) and exprs.recs(o)[P]["t"] == "[time * 100, 20]", (m, exprs.recs(o)[P]["t"]))
ok("un tableau se lit encore", exprs.wrong("lignes", "[[1, 2], [3, 4]]") is None and exprs.data("[1, 2]") == [1, 2])
relance(vrais); exprs.settle()
ok("le fichier revenu, le calcul reprend", js.available() and expr_commandes.put(o, P, "[time * 200, 20]") is None and images() != avant)
print("FIN")
