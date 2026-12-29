"""Hachures croisées et craie à l'export : le moteur 2D donne l'image de Blender, ou laisse Blender la faire"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import footage, fx, rendu_2d
from bl_ext.user_default.nemo_kit.moteur_2d import bibliotheque
C, O = bpy.context, bpy.ops.nemo_kit
L_, H_ = 480, 270


def exporte(nom, moteur):
    p = os.path.join(OUT, f"{nom}_{moteur}"); O.export("EXEC_DEFAULT", filepath=p, kind="PNG", moteur=moteur)
    i = bpy.data.images.load(p + "_0001.png", check_existing=False); i.colorspace_settings.name = "Non-Color"
    a = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(a); a = a.reshape(H_, L_, 4) * 255; return a[..., :3] * a[..., 3:] / 255


def image():
    a = np.ones((H_, L_, 4), np.float32); a[..., :3] = (np.arange(L_) // 96 * .2 + .1)[None, :, None]
    i = bpy.data.images.new("tons", L_, H_); i.pixels.foreach_set(a.ravel()); i.filepath_raw, i.file_format = OUT + "/tons.png", "PNG"; i.save(); footage.add_image(C, OUT + "/tons.png"); return C.object


def forme(kind): O.add_layer("EXEC_DEFAULT", kind=kind, color=(.5, .5, .5)); return C.object
def reglage(): image(); bpy.ops.object.select_all(action="DESELECT"); O.add_layer("EXEC_DEFAULT", kind="ADJUST"); return C.object


N = 0
for sur, fait in (("une image", image), ("une forme", lambda: forme("ELLIPSE")), ("un texte", lambda: forme("TEXT")), ("un calque d'effets", reglage)):
    for kind in ("croise", "craie"):
        compo(w=L_, h=H_, color=(.2, .3, .5)); sc.frame_start = sc.frame_end = 1; sc.frame_set(1); N += 1
        o = fait(); C.view_layer.objects.active = o; fx.add(C, o, kind); C.view_layer.update()
        b, r = exporte(f"{kind}{N}", "BLENDER"), exporte(f"{kind}{N}", "RAPIDE"); d = rendu_2d.dernier; e = np.abs(b - r)
        g = lambda x: x[:H_ // 6 * 6].reshape(H_ // 6, 6, L_ // 6, 6, 3).mean((1, 3))
        ok(f"{kind} sur {sur} : l'image de Blender", b.std() > 3 and e.mean() < 1.5 and np.abs(g(b) - g(r)).max() < 14, (d["par"], str(d["raison"])[:90], round(float(e.mean()), 2), round(float(np.abs(g(b) - g(r)).max()), 1)))
print("FIN")
