"""Changer la taille d'un texte en cadre, fenêtre ouverte : l'écoute du réglage remet le haut du cadre en place, aussi après avoir rouvert le projet"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from mathutils import Vector
from bl_ext.user_default.nemo_kit import texte_cadre as tc, texte_poignees as tp
F = OUT + "/cadre.blend"; t = lambda: next(o for o in S().objects if o.type == "FONT")
def pose():
    with vue(): o = tc.new(bpy.context, Vector((-3, 2, 0)), Vector((3, -2, 0)))
    o.data.body = "Un texte en cadre qui passe à la ligne"; W().view_layer.objects.active = o; o.select_set(True)
def taille(v):
    def f():
        with vue(): bpy.ops.wm.context_set_float(data_path="object.data.size", value=v)
    return f
def rouvre(): bpy.ops.wm.save_as_mainfile(filepath=F); bpy.ops.wm.open_mainfile(filepath=F)
def tient(n): return lambda: ok(n, abs(tp.edges(t())[3]) < 1e-5, (tp.edges(t())[3], t().data.size))
deroule([esc, pose, rien, rien, shot("petit"), taille(1.4), rien, rien, rien, tient("taille changée : le haut reste"), shot("grand"), rouvre, rien, rien, rien, taille(.6), rien, rien, rien, tient("après réouverture aussi")])
