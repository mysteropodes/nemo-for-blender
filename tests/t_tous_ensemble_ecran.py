"""Le volet Propriétés, trois calques choisis : on tire puis on tape dans un vrai champ, Cmd+Z défait tout d'un coup"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import geste_champ, skin, tous_ensemble

X = lambda: [round(O(n).ak_x) for n in "ABCD"]


def prep():
    S().tool_settings.use_keyframe_insert_auto = False
    for n, x in (("A", 300), ("B", 800), ("C", 1300), ("D", 1600)):
        with vue():
            bpy.ops.nemo_kit.add_layer(kind="TEXT" if n in "AB" else "RECT")
        o = bpy.context.object
        o.name, o.ak_x, o.ak_y = n, x, 400
    with vue():
        T.pick(bpy.context, [O(n) for n in "ABC"])
        bpy.context.view_layer.objects.active = O("A")
    bpy.ops.ed.undo_push(message="Essai")


def ecrit(v):
    """Ce que fait un champ qu'on règle, puis l'étape d'annulation que Blender pose après"""
    def f():
        setattr(O("A"), "ak_ens_ak_x", v)
        with vue():
            bpy.ops.ed.undo_push(message="Position")
    return f


def defait():
    with vue():
        bpy.ops.ed.undo()


def volets():
    return [r for a in W().screen.areas if a.type == "NLA_EDITOR" for r in a.regions if r.type == "UI"]


deroule([esc, prep, rien, rien, rien, lambda: ok("trois calques réglés ensemble", tous_ensemble.several(bpy.context), [o.name for o in tous_ensemble.picked(bpy.context)]), shot("trois"),
         lambda: setattr(geste_champ, "tire", lambda: False), ecrit(500), rien, lambda: ok("taper : les trois y vont", X() == [500, 500, 500, 1600], X()),
         defait, rien, lambda: ok("Cmd+Z : un seul pas pour les trois", X() == [300, 800, 1300, 1600], X()),
         lambda: ok("les volets sont là", len(volets()) > 0, len(volets())), lambda: ok("dessin sans erreur", not skin._error, skin._error)])
