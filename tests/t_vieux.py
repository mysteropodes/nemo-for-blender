"""Un projet de la 0.4.4 s'ouvre dans la version courante : même image, les dossiers deviennent des précomps."""
import os, sys, json; sys.path.insert(0, os.environ["AK_TESTS"])
import bpy; bpy.ops.wm.open_mainfile(filepath=os.environ["AK_OUT"] + "/vieux.blend")
exec(open(os.environ["AK_TESTS"] + "/t_precomp_lot.py").read().split("def place()")[0])
from bl_ext.user_default.nemo_kit import sound
def vieux():
    A = json.load(open(OUT + "/vieux.json")); p = R_("vieux50", 12); N = [p(x, y) for x in range(5, 475, 10) for y in range(5, 265, 10)]; d = [i for i, (a, b) in enumerate(zip(A, N)) if max(abs(u - v) for u, v in zip(a, b)) > 4]; ok("meme image", len(d) <= 3, len(d))
    c = next(x for x in bpy.data.collections if x.get("ak_dossier")); k = precomp.make(sc, c); tri(); ok("dossier utilisable", bool(precomp.ctl(c)) and O["A"].parent == k); fx.add(bpy.context, k, "invert"); q = R_("vieux50b", 12); ok("effet sur ce dossier", any(p(x, 135) != q(x, 135) for x in range(5, 475, 10)))
    x = [s for s in sc.sequence_editor.strips_all]; sound.settle(sc); ok("l'ancien son est toujours la", len(x) == len(sc.sequence_editor.strips_all) == 1)
essai(vieux)
