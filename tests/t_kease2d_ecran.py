"""Kease et Animation 2D dans l'interface : bouton du volet Intervalle, puis la coche de Kease"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import anim2d, tween, panes, kease, paint
def pose():
    with vue():
        bpy.ops.nemo_kit.mode2d(on=True); o = next((q for q in S().objects if anim2d.drawn(q)), None) or paint.new_layer(bpy.context, "Dessin"); lay = o.data.layers[0]
        for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
        for f, x in ((0, -4), (16, 4)):
            dr = lay.frames.new(f).drawing; dr.add_strokes([24]); import math
            for i, p in enumerate(dr.strokes[0].points): p.position = (x + math.cos(i / 24 * 6.283), math.sin(i / 24 * 6.283), 0); p.radius = .06; p.opacity = 1
            dr.strokes[0].cyclic = True; dr.tag_positions_changed()
        S().frame_set(6); bpy.context.view_layer.objects.active = o; o.select_set(True); globals()["D"] = o
def bouton():
    with vue(): bpy.ops.nemo_kit.ease2d(kind="KEASE")
q = lambda: tween.read(D, 0)
def rebond():
    M = {n.rsplit(".kease.", 1)[-1]: m for n, m in sys.modules.items() if ".kease." in n and m}; p = M["ui.panel"].get()
    p.set_curve([[(0., 100.)], [(20., 100.), (40., 10.), (50., 0.)], [(55., 30.), (65., 30.), (70., 0.)], [(80., 10.), (90., 10.), (100., 0.)]]); ok("la coche de Kease", p.request("apply_curve", curve=p.curve, section=None)); ok("rebond sur l'intervalle", q()["pts"] and len(q()["pts"]) == 4)
Q = [pose, rien, rien, lambda: panes.show(bpy.context, "Propriétés", "R"), rien, bouton, rien, rien, lambda: ok("bouton du volet", q()["live"] and len(anim2d.keys(D)) == 17, q()), rebond, rien, rien, rien, shot("kease2d")]
deroule(Q)
