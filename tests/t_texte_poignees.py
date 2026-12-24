"""Retailler le cadre d'un texte : le calcul des bords, ce que Blender en fait, et le texte qui dépasse"""
import os
import sys
import bpy
from mathutils import Vector
sys.path.insert(0, os.environ["R"] + "/tests")
from commun import compo, ok
from bl_ext.user_default.nemo_kit import fx, text_range, texte_cadre, texte_poignees as P, units

C = bpy.context
BG, BD, HD, HG, B, D, H, G = range(8)
proche = lambda a, b: all(abs(x - y) < 1e-4 for x, y in zip(a, b))
E = (0, 0, 4, 2)
for nom, args, veut in (("coin bas droit", (BD, (5, -1), .5), (0, -1, 5, 2)), ("coin haut gauche : le coin d'en face ne bouge pas", (HG, (1, 3), .5), (1, 0, 4, 3)), ("côté droit : la hauteur reste", (D, (6, 9), .5), (0, 0, 6, 2)),
                        ("bord du bas", (B, (9, -2), .5), (0, -2, 4, 2)), ("jamais plus petit qu'une lettre, ni retourné", (D, (-3, 0), .5), (0, 0, .5, 2)), ("autour du centre", (D, (5, 0), .5, True), (-1, 0, 5, 2)),
                        ("proportions gardées", (HD, (8, 2.5), .5, False, True), (0, 0, 8, 4)), ("les deux ensemble", (HD, (6, 2), .5, True, True), (-2, -1, 6, 3))):
    ok(nom, proche(P.pulled(E, *args), veut), P.pulled(E, *args))
compo()
o = texte_cadre.new(C, Vector((-2, 1, 0)), Vector((2, -1, 0)))
o.data.body = "Un texte assez long pour passer plusieurs fois à la ligne dans son cadre, et même pour en sortir par le bas"
o.data.size = .4
bpy.context.view_layer.update()


def lettres():
    """Les bords des lettres, telles qu'on les voit"""
    d = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(d)
    me = e.to_mesh()
    X, Y = [v.co.x for v in me.vertices], [v.co.y for v in me.vertices]
    e.to_mesh_clear()
    return min(X), min(Y), max(X), max(Y)


def dedans(L, E):
    return L[0] >= E[0] - .06 and L[1] >= E[1] - .06 and L[2] <= E[2] + .06 and L[3] <= E[3] + .06


E0, L0 = P.edges(o), lettres()
ok("le cadre fait la taille tirée", abs(E0[2] - E0[0] - 4) < 1e-5 and abs(E0[3] - E0[1] - 2) < 1e-5, E0)
ok("ce qui dépasse ne se voit pas", dedans(L0, E0), (L0, E0))
P.write(o, P.pulled(E0, BG, (E0[0] + 1.5, E0[1] - 2), o.data.size))
C.view_layer.update()
E1, L1 = P.edges(o), lettres()
ok("retaillé par le coin bas gauche : le coin d'en face reste", abs(E1[2] - E0[2]) < 1e-5 and abs(E1[3] - E0[3]) < 1e-5 and abs(E1[0] - E0[0] - 1.5) < 1e-5, (E0, E1))
ok("le texte repasse à la ligne dedans, les lettres gardent leur taille", dedans(L1, E1) and L1[1] < L0[1] and abs(o.data.size - .4) < 1e-6 and tuple(o.scale) == (1, 1, 1), (L1, E1))
P.write(o, E0)
C.view_layer.update()
ok("retour au départ exact", proche(P.edges(o), E0) and proche(lettres(), L0))
units.T().pick(C, [o])
bpy.ops.nemo_kit.fx_add("EXEC_DEFAULT", kind="texte")
C.view_layer.update()
ok("les lettres sont animables", text_range.FIRST in o.modifiers, [m.name for m in o.modifiers])
ok("animé, ce qui dépasse reste caché", dedans(lettres(), E0), (lettres(), E0))
libre = texte_cadre.new(C, Vector((0, 0, 0)))
ok("un texte sans cadre n'a pas de poignées, et rien n'y est coupé", P.framed(libre) is None and libre.data.overflow == "NONE", libre.data.overflow)
