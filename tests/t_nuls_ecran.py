"""Avec fenêtre : clic droit sur un point d'un tracé, le menu des nuls s'ouvre ; ailleurs, le menu du calque comme avant"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import clics_vue, comp, fx_pile, lignes_prises, nuls_points as N, nuls_points_ui as U, pen, traits_points
VU = []; vrai = bpy.ops.wm.call_menu
class Menus:                                            # quel menu s'ouvre, sans l'empêcher de s'ouvrir
    def __getattr__(self, k): return (lambda **a: (VU.append(a["name"]), vrai(**a))[1]) if k == "call_menu" else getattr(bpy.ops.wm, k)
class Ops:
    wm = Menus()
    def __getattr__(self, k): return getattr(bpy.ops, k)
class Bpy:
    ops = Ops()
    def __getattr__(self, k): return getattr(bpy, k)
clics_vue.bpy = Bpy()
def op(f):
    def g():
        with vue(): f()
    return g
def debut():
    S().tool_settings.use_keyframe_insert_auto = False; bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = "Forme"; o.scale = (.6, .6, 1); bpy.ops.nemo_kit.tool(tool="POINTS")
def ou(k):
    s, i = N.spots(O("Forme"))[k]; r = G("VIEW_3D", "WINDOW")
    with vue(): q = traits_points.project(bpy.context, O("Forme"), np.array([O("Forme").data.splines[s].bezier_points[i].co[:2]]) * comp.PX)[0]
    return r.x + q[0], r.y + q[1]
def droit(k): return lambda: clic(*ou(k), "RIGHTMOUSE")
def coeur(): a, b = ou(0), ou(2); clic((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, "RIGHTMOUSE")
def seul(): T.pick(bpy.context, [O("Forme")])
nuls = lambda: [o for o in S().objects if o.type == "EMPTY" and o.select_get()]
at = [rien] * 3
Q = [esc, rien, op(debut), *at, droit(1), *at, shot("nuls_point"), lambda: ok("clic droit sur un point : son menu", VU[-1:] == ["AK_MT_nuls_point"], VU), lambda: ok("le point est choisi", lignes_prises.sel["pts"] == {1}, lignes_prises.sel["pts"]), esc, *at,
     lambda: lignes_prises.sel["pts"].add(2), droit(2), *at, shot("nuls_points"), lambda: ok("un point déjà choisi garde la sélection", lignes_prises.sel["pts"] == {1, 2}, lignes_prises.sel["pts"]), esc, *at,
     op(lambda: bpy.ops.nemo_kit.nuls(how="FOLLOW")), *at, shot("nuls_poses"), lambda: ok("un nul par point choisi", len(nuls()) == 2, [o.name for o in nuls()]),
     op(seul), *at, coeur, *at, shot("nuls_calque"), lambda: ok("au milieu de la forme : le menu du calque", VU[-1:] == ["AK_MT_layer"], VU), esc, *at,
     op(lambda: (seul(), bpy.ops.nemo_kit.tool(tool="PEN"))), *at, droit(3), *at, lambda: ok("à la plume aussi", VU[-1:] == ["AK_MT_nuls_point"] and pen.sel["i"] == 3, (VU, pen.sel)), esc, *at,
     op(lambda: (bpy.ops.nemo_kit.tool(tool="SELECT"), seul(), bpy.ops.nemo_kit.nul_trace())), *at, *at, shot("nuls_trace"), lambda: ok("le nul du tracé a son effet", [k for _i, k, _on in fx_pile.stack(nuls()[0])] == ["follow"])]
deroule(Q)
