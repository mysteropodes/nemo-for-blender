"""Verr. Maj suspend l'actualisation de la vue : l'image reste, rien ne se recalcule, les poignées suivent, et tout revient"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import lu, photo, zone, dessine
from bl_ext.user_default.nemo_kit import apercu_image as AI, hors_cadre, verr_maj, vue_figee as VF, vue_figee_etat as E
from bl_ext.user_default.nemo_kit.fusion_ordre import LIVE
touche_ = [False]; verr_maj.enfoncee = lambda: touche_[0]
VUE = lambda: A("VIEW_3D"); GENRE = lambda: VUE().spaces.active.shading.type
n = {"prend": 0}; _vrai = AI.prend
def compte(*a): n["prend"] += 1; return _vrai(*a)
AI.prend = compte
def monte():
    compo(n=20, w=1280, h=720); ajoute("SOLID", "Fond", color=(.1, .12, .3)); ajoute("RECT", "Carré", color=(.9, .3, .1), s=.5, x=-4, y=1); ajoute("ELLIPSE", "Rond", color=(.1, .8, .5), s=.4, x=4, y=-1).active_material.ak_mode = "SCREEN" if LIVE else "NORMAL"      # en 5.2, la vue vivante reste en Normal : seule l'image calculée a le mode
    bouge(O("Carré"), "location", (0, (-4, 1, 0)), (10, (4, 1, 0))); bpy.ops.object.select_all(action="DESELECT"); S().frame_set(0)      # les clés viennent d'être posées : le carré est encore à la dernière
def loin():
    with vue(): bpy.ops.nemo_kit.viewer(do="zoom", value="50")
def press(v): return lambda: touche_.__setitem__(0, v)
def image(f): return lambda: S().frame_set(f)
def voit(q): return lambda: (dessine(3), photo(q))
def points(a, b):
    """Part des points de la compo qui changent nettement, en %"""
    return float((np.abs(zone_(a) - zone_(b)).max(2) * 255 > 24).mean() * 100)
def zone_(q):
    r = G("VIEW_3D", "WINDOW"); i = lu(q); k = i.shape[1] / W().width; x0, y0, x1, y1 = [int(v) for v in VF.frame(type("C", (), dict(scene=S())), r, VUE().spaces.active.region_3d)]
    return i[int((r.y + y0 + 3) * k):int((r.y + y1 - 3) * k), int((r.x + x0 + 3) * k):int((r.x + x1 - 3) * k)]
def fige(): ok("la touche fige la vue", E.figee(VUE()) and GENRE() == "WIREFRAME", GENRE()); ok("la vue connaît son vrai réglage", E.genre(VUE()) == "MATERIAL"); d = points("vive", "figee"); ok("l'image figée est celle qu'on voyait", d < 1, round(d, 2))
def reste(): d = points("figee", "figee10"); ok("à une autre image, rien ne bouge", d == 0, round(d, 3)); ok("rien ne s'est recalculé", n["prend"] == 1, n)
def suit(): d = points("vive", "apres"); ok("relâchée, la vue montre la bonne image", d > 3 and GENRE() == "MATERIAL" and not E.figee(VUE()), (round(d, 2), GENRE()))
ecrit = []
def enregistre():
    q = lambda *_a: ecrit.append((GENRE(), any(E.CLE in s for s in bpy.data.screens))); bpy.app.handlers.save_pre.append(q)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "fige.blend"), copy=True); bpy.app.handlers.save_pre.remove(q)
    ok("le fichier garde le vrai réglage", ecrit == [("MATERIAL", False)], ecrit); ok("après l'enregistrement, la vue reste figée, sans rien recalculer", E.figee(VUE()) and n["prend"] == 2, n)
def points_(): bpy.context.view_layer.objects.active = O("Carré"); O("Carré").select_set(True); bpy.ops.object.mode_set(mode="EDIT")
def eveillee(): ok("en déplaçant des points, la vue se réveille", not E.figee(VUE()) and GENRE() == "MATERIAL"); bpy.ops.object.mode_set(mode="OBJECT")
def menu(v):
    def f():
        with vue(): bpy.ops.nemo_kit.vue_figee(do=v)
    return f
def par_menu(): ok("la commande du menu fige aussi", E.figee(VUE()))
def libre(): VUE().spaces.active.region_3d.view_perspective = "PERSP"
def vue_libre(): ok("une vue libre reste vivante", not E.figee(VUE()) and GENRE() == "MATERIAL"); VUE().spaces.active.region_3d.view_perspective = "CAMERA"
def qualite():
    with vue(): bpy.ops.nemo_kit.viewer(do="fast", value="WIRE")
def fil(): ok("le fil de fer choisi pendant la suspension reste au réveil", GENRE() == "WIREFRAME" and not E.figee(VUE())); VUE().spaces.active.shading.type = "MATERIAL"
def eteint(): VF._oublie(); ok("il ne reste aucune marque", not any(E.CLE in s for s in bpy.data.screens))
R4 = [rien] * 3
lance([monte, rien, rien, loin, *R4, voit("vive"), press(True), *R4, voit("figee"), fige, image(10), *R4, voit("figee10"), reste, press(False), *R4, *R4, voit("apres"), suit, press(True), *R4, enregistre, *R4,
       points_, *R4, eveillee, press(False), *R4, menu("ON"), *R4, par_menu, libre, *R4, vue_libre, *R4, qualite, rien, menu("OFF"), *R4, fil, rien, eteint], .25)
