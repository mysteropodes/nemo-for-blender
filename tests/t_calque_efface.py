"""Un calque d'effets supprimé ne laisse rien derrière lui : ni dans le rendu, ni sous le calque d'effets suivant"""
import os, sys; sys.path.insert(0, os.environ.get("AK_TESTS") or os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx
from bl_ext.user_default.nemo_kit.footage import add_image
C, A = bpy.context, bpy.ops.nemo_kit
W, H = 240, 136
compo(W, H, (.1, .1, .1)); s = C.scene; s.render.compositor_device = "CPU";       # sur la carte graphique, la trace ne se voit pas
photo = np.ones((H, W, 4), np.float32); photo[..., 0] = np.linspace(.2, .9, W); photo[..., 1] = np.linspace(.3, .8, H)[:, None]; photo[..., 2] = .5
i = bpy.data.images.new("photo", W, H, alpha=True); i.pixels.foreach_set(photo.ravel()); i.filepath_raw = f"{OUT}/photo.png"; i.file_format = "PNG"; i.save(); add_image(C, i.filepath_raw)


def vu(nom):
    rendu(nom); i = bpy.data.images.load(f"{OUT}/{nom}.png", check_existing=False); i.colorspace_settings.name = "Non-Color"; p = np.array(i.pixels[:]).reshape(H, W, 4); bpy.data.images.remove(i); return p


def pareil(p, q): return float(np.abs(p - q).max()) < .02


def calque(kind):
    A.add_layer(kind="ADJUST"); o = C.object; fx.add(C, o, kind); C.view_layer.update(); return o


nu = vu("nu")
for kind in ("sphere", "invert"):
    o = calque(kind); ok(f"{kind} : le calque d'effets agit", not pareil(vu(kind), nu))
    A.erase(); ok(f"{kind} : supprimé par la touche, l'image d'avant revient", len(s.objects) == 2 and pareil(vu("efface"), nu), [q.name for q in s.objects])
    o = calque(kind); bpy.data.objects.remove(o); ok(f"{kind} : supprimé par un script, elle revient aussi", pareil(vu("retire"), nu))
    A.add_layer(kind="ADJUST"); ok(f"{kind} : un calque d'effets vide posé ensuite ne change rien", pareil(vu("vide"), nu)); A.erase()
a = calque("invert"); seul = vu("seul"); calque("sphere"); A.erase(); ok("de deux calques d'effets, celui qui reste agit toujours, seul", pareil(vu("reste"), seul) and not pareil(seul, nu))
