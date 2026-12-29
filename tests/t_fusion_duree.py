"""Un mode de fusion et des calques qui commencent ou finissent en route : chacun est dans le film rendu par tranches, à ses images, où que soit la tête de lecture"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
O, C = bpy.ops.nemo_kit, bpy.context
compo(); sc.frame_start, sc.frame_end = 0, 6


def calque(nom, x, a, b):
    O.add_layer("EXEC_DEFAULT", kind="RECT"); o = C.object; o.name, o.scale, o.location.x, o.location.z = nom, (.2, .2, 1), x, .1 * len(sc.objects)
    o.ak_duree, o.ak_entree, o.ak_sortie = True, a, b; return o


calque("tard", -1.5, 3, 6); calque("tôt", 0, 0, 2); calque("fondu", 1.5, 0, 6).active_material.ak_mode = "SCREEN"
for ici in (0, 6):
    sc.frame_set(ici); C.view_layer.update(); O.export("EXEC_DEFAULT", filepath=os.path.join(OUT, f"d{ici}"), kind="PNG", image="PNG8", moteur="BLENDER")
    for f, attendu in ((0, (False, True, True)), (2, (False, True, True)), (3, (True, False, True)), (6, (True, False, True))):
        i = bpy.data.images.load(os.path.join(OUT, f"d{ici}_{f:04d}.png"), check_existing=False); w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); a = a.reshape(h, w, 4)[h // 2, :, 3]
        vu = tuple(bool(a[int(w / 2 + x * 100)] > .5) for x in (-1.5, 0, 1.5)); ok(f"tête de lecture à {ici}, image {f} : les bons calques", vu == attendu, vu)
print("FIN")
