# Modes de fusion : fenêtres ouvertes et fermées, espaces de travail, zones, annulations et fichier rouvert, sans jamais tomber
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import fusion_ecran
def debout(): C["B"].active_material.ak_mode = "OVERLAY"; W().view_layer.update()
def ouvre():
    with vue(): bpy.ops.wm.window_new()
def bouge1(): O("Fondu").location.x += .3; W().view_layer.update()
def ferme():
    for w in bpy.context.window_manager.windows[1:]:
        with bpy.context.temp_override(window=w): bpy.ops.wm.window_close()
def espace(n):
    L = list(bpy.data.workspaces); W().workspace = L[n % len(L)]
def retour(): W().workspace = C["espace"]
def note(): C["espace"] = W().workspace
def annule_():
    with vue(): bpy.ops.ed.undo_push(message="x"); O("Fondu").location.x += .1; bpy.ops.ed.undo_push(message="y"); bpy.ops.ed.undo(); bpy.ops.ed.redo(); bpy.ops.ed.undo()
def enregistre(): bpy.ops.wm.save_as_mainfile(filepath=D + "f.blend"); ok("l'écran est caché dans le fichier, pas dans la vue", (fusion_ecran._find(S()) is not None) == fusion.LIVE)
def rouvre(): bpy.ops.wm.open_mainfile(filepath=D + "f.blend")
def fin(): C["B"] = O("Fondu"); cadre(); compare("rouvert"); ok("debout après tout ça", True)
tour = [ouvre, bouge1, rien, ferme, bouge1]
lance([debut, cadre, rien, debout, note, rien, *tour * 6, ouvre, lambda: (ferme(), bouge1()), espace.__get__(0), rien, espace.__get__(1), bouge1, espace.__get__(2), rien, retour, rien, annule_, rien, lambda: compare("apres"), enregistre, rien, rouvre, rien, rien, rien, fin], .3)
