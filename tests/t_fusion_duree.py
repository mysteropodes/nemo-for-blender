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

sc.frame_start = 1; sc.frame_set(0); C.view_layer.update(); O.export("EXEC_DEFAULT", filepath=os.path.join(OUT, "h"), kind="PNG", image="PNG8", moteur="BLENDER")      # la tête de lecture avant le début de la compo : tout y est caché
i = bpy.data.images.load(os.path.join(OUT, "h_0001.png"), check_existing=False); w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); a = a.reshape(h, w, 4)[h // 2, :, 3]
vu = tuple(bool(a[int(w / 2 + x * 100)] > .5) for x in (-1.5, 0, 1.5)); ok("tête de lecture hors de la compo : les bons calques", vu == (False, True, True), vu); sc.frame_start = 0

# un dossier qui commence en route, et un jeu de dessins dont un calque a une durée : le montage du film les suit aussi
from bl_ext.user_default.nemo_kit import folders, jeu, jeu_dessin, precomp, timeline as T
a, b, z = calque("a", -.75, 0, 6), calque("b", .75, 0, 6), calque("z", 2.1, 0, 6); a.ak_duree = b.ak_duree = z.ak_duree = False
k = precomp.ctl(folders.new(C, [a], "Dossier")); k.ak_duree, k.ak_entree, k.ak_sortie = True, 2, 4
c = folders.new(C, [b, z], "Jeu"); folders.settle(sc); T.refresh_visibility(sc); m, dit = jeu_dessin.faire(C, c); ok("un vrai jeu de dessins", jeu.VIEW in b, dit); jeu_dessin.montre(C, m, 1 + jeu.noms(m).index("b")); b.ak_duree, b.ak_entree, b.ak_sortie = True, 3, 5
def tient(): return {(o.name, d.data_path) for o in sc.objects if o.animation_data for d in o.animation_data.drivers if d.data_path == "hide_render" or jeu.PRINT in d.data_path}


avant = tient()
for ici in (0, 6):
    sc.frame_set(ici); C.view_layer.update(); O.export("EXEC_DEFAULT", filepath=os.path.join(OUT, f"e{ici}"), kind="PNG", image="PNG8", moteur="BLENDER")
    for f in (0, 2, 3, 5, 6):
        i = bpy.data.images.load(os.path.join(OUT, f"e{ici}_{f:04d}.png"), check_existing=False); w, h = i.size; p = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(p); p = p.reshape(h, w, 4)[h // 2, :, 3]
        vu = tuple(bool(p[int(w / 2 + x * 100)] > .5) for x in (-.75, .75)); ok(f"dossier et jeu, tête de lecture à {ici}, image {f}", vu == (2 <= f <= 4, 3 <= f <= 5), vu)
ok("rien ne reste après l'export", not any("ak_retard" in o for o in sc.objects) and tient() == avant, tient())
print("FIN")
