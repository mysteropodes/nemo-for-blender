"""Shapper à la souris : le pinceau d'influence, la carte de couleur, le volet, l'annulation"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from mathutils import Vector
from bl_ext.user_default.nemo_kit import pen, rig, rig_tool, rig_shape as rs, reshape, panes
B = {}; WM = lambda: bpy.context.window_manager; P_ = lambda: O("Perso"); L = lambda: rig.pins(P_())
mode = lambda m: lambda: setattr(WM(), "ak_rig_mode", m)
J = [(-100, -300), (-10, -300), (-5, 100), (5, 100), (10, -300), (100, -300), (100, 300), (-100, 300)]
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        o = pen.new_layer(bpy.context); o.name = "Perso"
        pen.write(o.data, [{"closed": True, "pts": [[Vector((x / 100, y / 100, 0))] * 3 + [False] for x, y in J]}])
        for i, C in enumerate(([(-50, 180), (-52, -60), (-55, -285)], [(50, 180), (52, -60), (55, -285)])):
            for x, y in C: rig.add_pin(bpy.context, o, x / 100, y / 100, i + 1)
        bpy.ops.nemo_kit.tool(tool="SHAPPER"); WM().ak_line_radius = 50; WM().ak_rig_force = 1; bpy.ops.ed.undo_push(message="départ")
def px(x, y):
    r = G("VIEW_3D", "WINDOW")
    with vue(): q = reshape.project(bpy.context, P_(), rig.bent(P_(), np.array([(x, y)], float))[0])[0]
    return r.x + q[0], r.y + q[1]
def un(x, y): a, b = px(0, 0), px(x, y); return b[0] - a[0], b[1] - a[1]
g = lambda p, d, **m: geste(lambda: tire(*px(*p), *(np.array(px(p[0] + d[0], p[1] + d[1])) - px(*p)), **m))
cl = lambda p, **m: geste(lambda: (lambda q: [lambda: ev(q[0] - 5, q[1]), lambda: ev(*q, **m), lambda: ev(*q, "LEFTMOUSE", "PRESS", **m), lambda: ev(*q, "LEFTMOUSE", "RELEASE", **m), rien])(px(*p)))
W = lambda x, y: rig.matrix(P_(), np.array([(x, y)], float))[0]
def garde(k, x=-60, y=-180): return lambda: B.update({k: W(x, y)})
def annule():
    with vue(): bpy.ops.ed.undo()
Q = [esc, debut, rien, rien, rien, rien, rien, mode("PAINT"), rien, cl((52, -60)), rien, lambda: ok("cliquer un pin le choisit", [c[rig.AT] for c in rig_tool.picked(P_())] == [5], [c.name for c in rig_tool.picked(P_())]), shot("carte"),
     garde("a"), g((-60, -200), (0, 40)), rien, rien, garde("b"), lambda: ok("peindre ajoute", B["a"][4] < .02 and B["b"][4] > .9, (B["a"].round(3).tolist(), B["b"].round(3).tolist())), lambda: ev(*px(-60, -180)), rien, shot("peint"),
     g((-60, -200), (0, 40), alt=True), rien, rien, garde("c"), lambda: ok("Alt retire", B["c"][4] < .1, B["c"].round(3).tolist()),
     annule, rien, rien, garde("d"), lambda: ok("une annulation par trait", np.abs(B["d"] - B["b"]).max() < 1e-3, B["d"].round(3).tolist()), annule, rien, rien, garde("e"), lambda: ok("une de plus : comme avant de peindre", np.abs(B["e"] - B["a"]).max() < 1e-3, B["e"].round(3).tolist()),
     cl((52, -60)), g((-60, -200), (0, 40)), rien, rien, lambda: B.update(f=W(-60, -140)), g((-60, -150), (0, 20), shift=True), rien, rien, lambda: ok("Maj adoucit", np.abs(W(-60, -140) - B["f"]).max() > .02, (B["f"].round(3).tolist(), W(-60, -140).round(3).tolist())),
     garde("g"), geste(lambda: tire(*px(-60, -200), 0, 60, fin=False, alt=True)), rien, lambda: ev(*px(-60, -150), "ESC", "PRESS"), rien, rien, garde("h"), lambda: ok("Échap rend tout", np.abs(B["g"] - B["h"]).max() < .02, (B["g"].round(3).tolist(), B["h"].round(3).tolist())),
     lambda: B.update(r=WM().ak_line_radius), lambda: touche("RIGHT_BRACKET"), quand(lambda: WM().ak_line_radius > B["r"] * 1.1, 1, 20), lambda: ok("touche ] : pinceau plus gros", WM().ak_line_radius > B["r"] * 1.1, WM().ak_line_radius),
     lambda: ok("un seul mode, une seule sélection", bpy.context.mode == "OBJECT" and not [o.name for o in S().objects if o.type in {"ARMATURE", "MESH"} and o.name.startswith("Forme")]),
     mode("MOVE"), rien, g((55, -285), (90, 60)), rien, rien, shot("plie"), mode("PAINT"), rien, rien, rien, shot("plie_carte"),
     lambda: [vue().__enter__(), bpy.ops.nemo_kit.rig_do(do="AUTO")], rien, rien, lambda: ok("Influences automatiques : tout oublié", not rs.painted(P_()) and W(-60, -180)[4] < .02, W(-60, -180).round(3).tolist()),
     lambda: setattr(P_().ak_rig, "zone", "LINE"), rien, rien, shot("distance"), garde("l"), g((-60, -200), (0, 40)), rien, rien, lambda: ok("peindre un rig en Distance", rs.painted(P_()) and W(-60, -180)[5] > B["l"][5] + .3, (B["l"].round(3).tolist(), W(-60, -180).round(3).tolist())), shot("distance_peint")]
deroule(Q, .12)
