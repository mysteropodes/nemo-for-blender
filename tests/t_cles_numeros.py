"""Numéros des images clés à la place des losanges : mêmes numéros que key(n), réglage gardé, clés serrées"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import keylabels, scripts, exprs
P = units.OPA
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = "A"; R["o"] = o
        for i, f in enumerate((10, 30, 60, 61, 62, 100)): o["ak_opacite"] = 20. + i * 10; o.keyframe_insert(P, frame=f)
        for i, f in ((0, 10), (1, 40), (0, 80)): o.scale[i] = 1 + f / 100; o.keyframe_insert("scale", index=i, frame=f)
        T.pick(bpy.context, [o])
def deplie(): touche("U")
def compare():
    o = R["o"]; r = keylabels.rank_of(o, "scale"); ok("numéros de l'échelle : largeur et hauteur ensemble", r == {10: 1, 40: 2, 80: 3}, r)
    r = keylabels.rank_of(o, P); ok("numéros de l'opacité", list(r.values()) == [1, 2, 3, 4, 5, 6], r)
def bascule(v):
    def f():
        with vue(): bpy.ops.nemo_kit.key_numbers()
        ok("affichés" if v else "masqués", keylabels.numbers is v and scripts.store(keylabels.FILE, {})[1].get("numeros") is v)
    return f
def choisie():
    for fc in T.curves_for(R["o"], P):
        for k in fc.keyframe_points: k.select_control_point = k.co.x == 30
    for fc in T.curves_for(R["o"], P): keylabels.put(fc.keyframe_points[0], 3)
    T.redraw()
deroule([debut, rien, deplie, rien, compare, bascule(True), choisie, rien, rien, shot("numeros"), bascule(False), rien, rien, shot("losanges")], .3)
