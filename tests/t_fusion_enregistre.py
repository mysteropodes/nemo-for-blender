# Modes de fusion : enregistrer pendant qu'on travaille, fenêtre ouverte, encore et encore
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import fusion_ordre
C["n"] = 0; P = D + "travail.blend"
def pret():
    C["B"].active_material.ak_mode = "DIFFERENCE"; bpy.ops.object.select_all(action="DESELECT"); ajoute("ADJUST")
    with vue(): bpy.ops.nemo_kit.fx_add(kind="invert")
    t = ajoute("RECT", color=(.2, .8, .4)); t.scale = (.3, .3, 1); t.location = (2.5, 1.5, 0)
def tour():
    k = C["n"] = C["n"] + 1; b = C["B"]; b.location.x = -1 + (k % 7) * .3; b.active_material.ak_mode = ("DIFFERENCE", "SCREEN", "HUE", "OVERLAY")[k % 4]
    if k % 5 == 0: S().frame_set(k % 11)
    with vue(): bpy.ops.wm.save_as_mainfile(filepath=P) if k == 1 else bpy.ops.wm.save_mainfile()
def propre(): ok("rien ne reste après %d enregistrements" % C["n"], not fusion._armed and len([q for q in bpy.data.scenes if fusion_ordre.ASIDE in q]) <= 1 and not [q for q in bpy.data.scenes if q.name.startswith(fusion.TEMP) or fusion_ordre.PACKED in q])
lance([debut, cadre, rien, pret, rien, rien, *[tour] * 60, propre, rien, rien, rien, lambda: compare("après 60 enregistrements")], .15)
