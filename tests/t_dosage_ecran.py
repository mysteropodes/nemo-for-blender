"""Doser un effet depuis sa carte, le limiter à une ellipse, et tirer cette zone dans la vue. Les captures se regardent"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *; import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
from bl_ext.user_default.nemo_kit import fx, fx_cartes as K, fx_dosage_lu as lu, fx_dosage_ui, fx_points, fx_zone_vue, panes
o = lambda: O("Rectangle")
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="RECT", color=(.95, .45, .1))
        for k in ("invert", "stroke", "trim"): bpy.ops.nemo_kit.fx_add(kind=k)
    panes.show(bpy.context, "Effets", "L")
def pan(): return next(r for a in W().screen.areas if panes.side_of(a) == "L" for r in a.regions if r.type == "UI")
def bouton(do, i=1, **k):
    """Un bouton de la carte, appuyé dans son volet"""
    def f():
        a = next(a for a in W().screen.areas if panes.side_of(a) == "L")
        with bpy.context.temp_override(window=W(), area=a, region=pan(), object=o()): R["b"] = bpy.ops.nemo_kit.fx_dosage("INVOKE_DEFAULT", do=do, i=i, **k)
    return f
def ecran_de(k):
    """La poignée de ce réglage, en pixels de la fenêtre"""
    r = G("VIEW_3D", "WINDOW"); q = next(q for q in fx_zone_vue.points(o()) if q[1] == k); p = location_3d_to_region_2d(r, A("VIEW_3D").spaces.active.region_3d, o().matrix_world @ q[3]); return r.x + p.x, r.y + p.y
def tire(k, dx, dy):
    """Prendre la poignée, la mener ailleurs, la lâcher"""
    P = {}
    def prend(): P["a"] = ecran_de(k); ev(*P["a"]); ev(*P["a"])
    def appuie(): ev(*P["a"], "LEFTMOUSE", "PRESS")
    def va(t): return lambda: ev(P["a"][0] + dx * t, P["a"][1] + dy * t)
    def lache(): ev(P["a"][0] + dx, P["a"][1] + dy, "LEFTMOUSE", "RELEASE")
    return [prend, rien, appuie, va(.3), va(.7), va(1), rien, lache, rien, rien]
def note(): R["v"] = {k: o()[lu.cle(1, k)] for k in lu.CLES}
bouge = lambda k: o()[lu.cle(1, k)] - R["v"][k]
def champs():
    import math
    o().ak_w1_0 = 40; o().ak_w1_5 = math.radians(20); ok("le champ de la force et celui de l'angle", o()["fx1_effet"] == 40 and abs(o()["fx1_z_angle"] - 20) < .01, (o()["fx1_effet"], o()["fx1_z_angle"]))
    ok("clic droit : le champ mène à son réglage", K.aimed(o(), "ak_w1_0") == '["fx1_effet"]' and K.aimed(o(), "ak_f2_0") != K.aimed(o(), "ak_w1_0"), K.aimed(o(), "ak_w1_0")); o().ak_w1_0 = 100
def chrono():
    with vue(): S().frame_set(1); bpy.ops.nemo_kit.fx_cle(do="WATCH", paths='["fx1_effet"]'); S().frame_set(15); o().ak_w1_0 = 25
    ok("la force s'anime", [round(k.co.y) for c in T.curves_for(o(), '["fx1_effet"]') for k in c.keyframe_points] == [100, 25], [k.co[:] for c in T.curves_for(o(), '["fx1_effet"]') for k in c.keyframe_points])
Q = [esc, cree, *[rien] * 6, shot("sans"), bouton("POSE"), *[rien] * 4, lambda: ok("dosé : 100 %, sans zone", lu.on(o(), 1) and o()["fx1_effet"] == 100 and lu.genre(o(), 1) == 0), lambda: ok("rognage : pas de dosage", not fx_dosage_ui.pose.peut(o(), "trim")), shot("force"), bouton("ZONE", genre=1), *[rien] * 4, shot("ellipse"), champs, rien, shot("angle"), lambda: o().__setattr__("ak_w1_5", 0), rien, note,
     *tire("z_l", 40, 0), lambda: ok("la poignée de largeur : la largeur suit, le centre non", bouge("z_l") > 20 and abs(bouge("z_h")) < .01 and abs(bouge("z_x")) < .01, {k: round(bouge(k), 1) for k in lu.CLES}), note, *tire("z_h", 0, -30), lambda: ok("la poignée de hauteur", bouge("z_h") > 20 and abs(bouge("z_l")) < .01, {k: round(bouge(k), 1) for k in lu.CLES}), note,
     *tire("z_x", 60, -40), lambda: ok("le centre : la zone se déplace avec sa taille", bouge("z_x") > 20 and bouge("z_y") > 15 and abs(bouge("z_l")) < .01, {k: round(bouge(k), 1) for k in lu.CLES}), shot("tiree"), bouton("ENVERS"), rien, rien, shot("envers"), chrono, rien, rien, shot("animee"), bouton("ZONE", genre=-1), rien, rien, shot("menu"), esc, rien,
     bouton("RETIRE"), rien, rien, lambda: ok("enlevé : plus rien du dosage", not [k for k in o().keys() if k in {lu.cle(1, q) for q in lu.TOUT}] and not T.curves_for(o(), '["fx1_effet"]')), shot("enleve")]
deroule(Q)
