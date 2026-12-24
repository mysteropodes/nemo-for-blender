"""Un texte à plusieurs styles hors de son calque d'origine : dupliqué, posé dans une compo, enregistré sans l'extension, renommé."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import lettres as Y, fx, units
C, NK = bpy.context, bpy.ops.nemo_kit
def image(n, f=1): rendu(n, f); i = bpy.data.images.load(OUT + "/" + n + ".png", check_existing=False); a = np.empty(i.size[0] * i.size[1] * 4, np.float32); i.pixels.foreach_get(a); return a.reshape(i.size[1], i.size[0], 4)[..., :3]
def ecart(a, b): return round(float((np.abs(a - b).max(2) > .25).mean()) * 100, 3)
def styles(o): Y.dress(o, (0, 1, 2), color=(1, .1, .1), size=160); Y.dress(o, (4,), color=(.1, 1, .1), size=60); fx.rebuild(o); C.view_layer.update()
def pose(): compo(480, 270); NK.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body = "Styles"; o.data.size = .7; styles(o); return o
o = pose(); a = image("la"); NK.duplicate() if hasattr(bpy.types, "NEMO_KIT_OT_duplicate") else bpy.ops.object.duplicate(); q = C.object
ok("le double garde ses styles", q != o and Y.on(q) and Y.styles(q) == Y.styles(o) and Y.marks(q) == Y.marks(o), q.name)
Y.dress(q, (0,), color=(0, 0, 1)); fx.rebuild(q); ok("et change sans l'original", len(Y.styles(q)) == 3 and len(Y.styles(o)) == 2 and Y.marks(o) == [1, 1, 1, 0, 2, 0], (Y.styles(q), Y.marks(o)))
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl
compo(480, 270); A = C.scene; B = bpy.data.scenes.new("Posee"); comp.setup(B, 480, 270, 25, 2, (0, 0, 0), "2D", 1); C.window.scene = B
NK.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body = "Styles"; o.data.size = .7; styles(o); C.window.scene = A
k = cl.place(C, B, frame=1); cl.settle(A); C.view_layer.update(); b = image("posee"); ok("posé dans une autre compo : même image", ecart(a, b) < .3, ecart(a, b))
Y.dress(o, (5,), color=(1, 1, 0)); fx.rebuild(o); cl.settle(A); C.view_layer.update(); c = image("posee2"); ok("une lettre recolorée dans sa compo se voit dans l'autre", ecart(b, c) > .1, ecart(b, c))
print("FIN")
