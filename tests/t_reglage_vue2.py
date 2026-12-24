# Calques d'effets : annuler, enregistrer, rouvrir, remonter tout en haut ; vitesse contre le chemin d'avant
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import fusion_tranches
from bl_ext.user_default.nemo_kit import fusion_ordre
from bl_ext.user_default.nemo_kit import fx, fx_comp
import time
def effet(kind):
    a = ajoute("ADJUST"); sel(a)
    with vue(): bpy.ops.nemo_kit.fx_add(kind=kind)
    W().view_layer.update(); return a
def pose(): C["r"] = effet("invert"); t = ajoute("RECT", color=(.2, .8, .4)); t.name = "Haut"; t.scale = (.3, .3, 1); t.location = (2.5, 1.5, 0); C["nr"] = C["r"].name
def annule_():
    with vue(): bpy.ops.ed.undo_push(message="x"); O("Haut").location.x += .5; bpy.ops.ed.undo_push(message="y"); bpy.ops.ed.undo()
def enleve(): bpy.data.objects.remove(O("Haut")); W().view_layer.update()
def haut(): lisse(); ok("remonté : chemin d'avant, plus de scène à part", not fusion_ordre.cuts(S()) and fx_comp.ours(S()) and not [s for s in bpy.data.scenes if "ak_effets" in s] and "prog" not in fusion_tranches._view, ([s.name for s in bpy.data.scenes], list(fusion_tranches._view)))
def enregistre(): bpy.ops.wm.save_as_mainfile(filepath=D + "r.blend")
def rouvre(): bpy.ops.wm.open_mainfile(filepath=D + "r.blend")
def reprend(): C["B"] = O("Fondu"); C["r"] = O(C["nr"]); cadre()
def c(n, **k): return lambda: compare(n, **k)
P2 = [rien] * 3
lance([debut, cadre, pose, *P2, c("avant"), annule_, *P2, c("annule"), enregistre, *P2, rouvre, *P2, reprend, *P2, c("rouvert"), enleve, *P2, haut, c("tout_en_haut")], .4)
