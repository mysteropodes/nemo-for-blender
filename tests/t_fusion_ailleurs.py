"""Un mode de fusion dans une autre compo du projet ne change rien à celle qu'on exporte sur fond transparent : ses calques à demi transparents gardent leurs couleurs, par le moteur 2D comme par Blender"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fusion_ordre, moteur_2d, rendu_2d, units
O, C = bpy.ops.nemo_kit, bpy.context


def calque(nom, x):
    O.add_layer("EXEC_DEFAULT", kind="RECT"); o = C.object; o.name, o.scale, o.location.x = nom, (.3, .3, 1), x; return o


def exporte(nom, moteur):
    p = os.path.join(OUT, nom + "_" + moteur); O.export("EXEC_DEFAULT", filepath=p, kind="PNG", image="PNG8", moteur=moteur); par = rendu_2d.dernier["par"]
    i = bpy.data.images.load(p + "_0001.png", check_existing=False); i.colorspace_settings.name, i.alpha_mode = "Non-Color", "CHANNEL_PACKED"; w, h = i.size
    a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); return par, a.reshape(h, w, 4)[h // 2, w // 2] * 255


compo(); sc.frame_start, sc.frame_end = 1, 3; calque("rond", 0); b = calque("fondu", 1.4); b.active_material.ak_mode = "SCREEN"
for f in (0, 2):
    sc.frame_set(f); x = exporte(f"tete{f}", "BLENDER")[1]; ok(f"tête de lecture à l'image {f}, un mode de fusion : l'image n'est pas vide", x[3] > 250, x)
if moteur_2d.bibliotheque() is None:
    print("INFO pas de bibliothèque ici : rien à comparer")
else:
    compo(); sc.frame_start = sc.frame_end = 1; o = calque("voile", 0); units.T().prepare_opacity(o); o["ak_opacite"] = 50.0; o.keyframe_insert('["ak_opacite"]', frame=1); o.update_tag(); C.view_layer.update()
    seul = exporte("seul", "BLENDER")[1]; ok("le voile est à demi transparent", 100 < seul[3] < 156, seul)
    autre = bpy.data.materials.new("d'une autre compo"); autre[fusion_ordre.KEY] = "SCREEN"; autre.use_fake_user = True; ok("le kit croit d'abord à un mode de fusion", fusion_ordre.wanted(sc))
    for m in ("BLENDER", "RAPIDE"):
        par, p = exporte("ailleurs", m); ok(f"un mode de fusion ailleurs, {par} : la même couleur", (par == "Blender") == (m == "BLENDER") and np.abs(p - seul).max() < 3, (p, seul))
    b = calque("fondu", 1.4); b.active_material.ak_mode = "SCREEN"; C.view_layer.update(); _q, x = exporte("ici", "BLENDER"); par, y = exporte("ici", "RAPIDE"); ok("un mode de fusion ici : encore l'image de Blender", par != "Blender" and np.abs(x - y).max() < 3, (par, x, y))
print("FIN")
