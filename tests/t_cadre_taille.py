"""Texte en cadre : le haut du cadre ne bouge pas quand on change la taille des lettres, et la copie garde le sien"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
from mathutils import Vector
from bl_ext.user_default.nemo_kit import texte_cadre as tc, texte_poignees as tp
C = bpy.context; compo(); o = tc.new(C, Vector((-1, 1, 0)), Vector((1, -1, 0))); d = o.data; d.body = "HHH HHH HHH HHH HHH"
vu = lambda q=None: (C.view_layer.update(), (q or o).evaluated_get(C.evaluated_depsgraph_get()))[1]
haut = lambda q=None: tp.edges(vu(q))[3]
lettres = lambda: max(v.co.y for v in vu().to_mesh().vertices)
def taille(k, q=None): (q or o).data.size *= k; tp.sized()
h, r, s = haut(), lettres(), d.size; ok("cadre posé au point", abs(h) < 1e-5, h)
taille(2); ok("taille doublée : le haut reste", abs(haut() - h) < 1e-5, haut()); ok("les lettres partent toujours du haut", abs(lettres() - r * 2) < .02 * s and lettres() < 1e-4, (r, lettres()))
tp.write(o, (0, -1.5, 2.5, .25)); ok("cadre retaillé", abs(haut() - .25) < 1e-5, haut()); taille(.5); ok("puis taille changée : toujours en place", abs(haut() - .25) < 1e-5, haut())
bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); C.view_layer.objects.active = o; bpy.ops.nemo_kit.duplicate(); q = C.object
if q.data == d: q.data = d.copy()
tp.write(q, (0, -1, 1, .8)); taille(1.5, q); ok("la copie a son cadre à elle", abs(haut(q) - .8) < 1e-5 and abs(haut() - .25) < 1e-5, (haut(q), haut()))
n = bpy.data.objects.new("ancien", bpy.data.curves.new("ancien", "FONT")); y = n.data.text_boxes[0].y; n.data.size = 3; tp.sized(); ok("un texte sans cadre du kit n'est pas touché", n.data.text_boxes[0].y == y)
print("FIN")
