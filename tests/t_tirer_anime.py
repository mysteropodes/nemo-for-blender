"""Tirer la valeur d'une propriété déjà animée : elle suit la souris pendant le geste, et la clé garde la valeur tirée"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import fx
FXP = '["fx1_distance"]'; PROPS = [FXP, units.OPA, units.ROT, "scale", "location"]
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = "A"; bpy.ops.nemo_kit.fx_add(kind="shadow")
    T.prepare_opacity(o); o["ak_opacite"] = 50.
    for p in PROPS:
        for f in (0, 50): o.keyframe_insert(p, frame=f)
    S().frame_set(20); touche("U")
def vu(p):
    e = O("A").evaluated_get(bpy.context.evaluated_depsgraph_get()); v = e.path_resolve(p); return v if isinstance(v, (int, float)) else (v[2] if p == units.ROT else v[0])
def lu(p): v = O("A").path_resolve(p); return v if isinstance(v, (int, float)) else (v[2] if p == units.ROT else v[0])
def un(p):
    n = p.strip('["]')
    def tir(): R["v"] = lu(p); x0, y = ligne("A", p); R["xy"] = x0 + T.px(tl_places.VALUE + 8), y; ev(*R["xy"]); ev(*R["xy"], "LEFTMOUSE", "PRESS")
    def bouge(d): return lambda: ev(R["xy"][0] + d, R["xy"][1])
    def pendant(): R["m"] = lu(p); ok(f"{n} : la valeur suit la souris, à l'image aussi", abs(R["m"] - R["v"]) > 1e-3 and abs(vu(p) - R["m"]) < 1e-3, (R["v"], R["m"], vu(p)))
    def fin(): K = sorted({round(k.co.x) for fc in T.curves_for(O("A"), p) for k in fc.keyframe_points}); ok(f"{n} : la clé garde la valeur tirée", K == [0, 20, 50] and abs(lu(p) - R["m"]) < 1e-3, (K, lu(p), R["m"]))
    return [tir, rien, bouge(20), bouge(40), bouge(60), rien, rien, rien, pendant, lambda: ev(R["xy"][0] + 60, R["xy"][1], "LEFTMOUSE", "RELEASE"), rien, rien, fin]
Q = [debut, rien, rien]
for p in PROPS: Q += un(p)
deroule(Q, .12)
