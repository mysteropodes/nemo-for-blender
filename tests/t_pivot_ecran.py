"""La grille d'ancrage dans le panneau Propriétés"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import panes, pivot
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.context.object.name = "Carre"; panes.show(bpy.context, "Propriétés", "R")
def coin():
    with vue(): bpy.ops.nemo_kit.anchor("EXEC_DEFAULT", True, spot="TL")
def d3():
    O("Carre")["ak_3d"] = True
deroule([esc, debut, rien, rien, rien, shot("milieu"), coin, rien, rien, shot("coin"), lambda: setattr(O("Carre"), "ak_line_on", True), rien, rien, shot("contour"), lambda: ok("ancrage en haut a gauche", pivot.nearest(O("Carre")) == "TL"), d3, rien, rien, shot("trois_d")], .15)
