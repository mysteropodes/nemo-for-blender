"""Shapper à la souris"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from mathutils import Vector
from bl_ext.user_default.nemo_kit import pen, rig, rig_tool, reshape
B = {}; WM = lambda: bpy.context.window_manager
def mode(m): return lambda: setattr(WM(), "ak_rig_mode", m)
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        o = pen.new_layer(bpy.context); o.name = "Bras"; v = lambda x, y: Vector((x, y, 0))
        H = [(-3, -.3), (0, -.3), (3, -.3), (3, .3), (0, .3), (-3, .3)]
        pen.write(o.data, [{"closed": True, "pts": [[v(x, y)] * 3 + [False] for x, y in H]}]); bpy.ops.nemo_kit.tool(tool="SHAPPER")
L = lambda: rig.pins(O("Bras"))
def loc(): return np.array([c.location[:2] for c in L()]) * 100
def px(x, y):
    r = G("VIEW_3D", "WINDOW")
    with vue(): q = reshape.project(bpy.context, O("Bras"), [(x, y)])[0]
    return r.x + q[0], r.y + q[1]
def un(x, y): a, b = px(0, 0), px(x, y); return b[0] - a[0], b[1] - a[1]
g = lambda p, d, **m: geste(lambda: tire(*px(*(p() if callable(p) else p)), *un(*d), **m))
cl = lambda p, **m: geste(lambda: (lambda q: [lambda: ev(q[0] - 5, q[1]), lambda: ev(*q, **m), lambda: ev(*q, "LEFTMOUSE", "PRESS", **m), lambda: ev(*q, "LEFTMOUSE", "RELEASE", **m), rien])(px(*(p() if callable(p) else p))))
P = lambda i: (lambda: tuple(loc()[i]))
def survole(): r = G("VIEW_3D", "WINDOW"); ev(r.x + r.width // 2 - 6, r.y + r.height // 2); ev(r.x + r.width // 2, r.y + r.height // 2)
def garde(): B["a"] = loc()
def dd(): return np.round(loc() - B["a"], 1).tolist()
nk = lambda c: sum(len(fc.keyframe_points) for fc in T.curves_of(c) if fc.data_path == "location" and fc.array_index == 0)
def coin():
    q = rig_tool.state["anchor"]; 
    with vue(): f = rig_tool.frame(bpy.context, O("Bras"), rig_tool.picked(O("Bras")))
    return f[2], f[3]
Q = [esc, debut, rien, rien, rien, mode("PIN"), cl((-280, 0)), cl((-100, 0)), cl((90, 0)), cl((280, 0)), rien, lambda: ok("quatre clics, quatre pins, une chaîne", len(L()) == 4 and rig.chains(L()) == [1] * 4, (len(L()), rig.chains(L()) if L() else 0)),
     lambda: ok("là où on a cliqué", np.abs(loc() - [(-280, 0), (-100, 0), (90, 0), (280, 0)]).max() < 2, loc().round(1).tolist()), shot("pose"),
     lambda: S().frame_set(10), rien, garde, g(P(3), (-60, 120)), rien, lambda: ok("tirer un pin, avec sa clé", np.abs(np.array(dd()[3]) - (-60, 120)).max() < 2 and nk(L()[3]) == 2, (dd(), nk(L()[3]))), shot("tire"),
     mode("MOVE"), garde, geste(lambda: (lambda a, b: tire(a[0], a[1], b[0] - a[0], b[1] - a[1]))(px(40, -60), px(300, 200))), rien, lambda: ok("un cadre en choisit deux", len(rig_tool.picked(O("Bras"))) == 2, [c.name for c in rig_tool.picked(O("Bras"))]), shot("cadre"),
     g(P(2), (0, 40)), rien, lambda: ok("les deux bougent ensemble", np.allclose(dd()[2:], [[0, 40]] * 2, atol=2) and dd()[0] == [0, 0], dd()),
     garde, g(coin, (40, 40)), rien, lambda: ok("poignée du cadre : échelle", np.linalg.norm(loc()[3] - loc()[2]) > np.linalg.norm(B["a"][3] - B["a"][2]) + 10, dd()),
     garde, geste(lambda: (lambda c, z: tire(z[0] + 14, z[1] + 14, -60, 60))(coin(), px(*coin()))), rien, lambda: ok("hors du coin : rotation", abs(np.linalg.norm(loc()[3] - loc()[2]) - np.linalg.norm(B["a"][3] - B["a"][2])) < 1 and np.abs(dd()).max() > 5, dd()), shot("tourne"),
     mode("IK"), garde, g(P(3), (-80, -60)), rien, lambda: ok("bras : l'épaule reste, longueurs gardées", dd()[0] == [0, 0] and dd()[1] == [0, 0] and all(abs(np.linalg.norm(loc()[a] - loc()[a + 1]) - np.linalg.norm(B["a"][a] - B["a"][a + 1])) < .5 for a in (1, 2)) and np.abs(dd()[3]).max() > 20, dd()), shot("bras"),
     garde, cl(P(3), alt=True), rien, lambda: ok("Alt : plie dans l'autre sens", np.abs(dd()[2]).max() > 2 and np.abs(dd()[3]).max() < .5, dd()), shot("bras2"),
     mode("MOVE"), cl(P(3)), rien, geste(lambda: (lambda p: tire(*px(*p), 90, 0, oskey=True))(rig.bent(O("Bras"), np.array([(0, 30.)]))[0][0])), rien, lambda: ok("Cmd : influence d'un point", rig.hand(O("Bras")).get(4, {}).get("4", 0) > .3, rig.hand(O("Bras"))), lambda: ev(900, 700, oskey=True), shot("poids"), lambda: ev(910, 700),
     mode("MAGNET"), lambda: B.update(v=np.array([p.co[:2] for p in O("Bras").data.splines[0].bezier_points])), rien, g(lambda: tuple(rig.bent(O("Bras"), np.array([(0, -30.)]))[0][0]), (0, -50)), rien, lambda: ok("aimant : le tracé bouge", np.abs(np.array([p.co[:2] for p in O("Bras").data.splines[0].bezier_points]) - B["v"]).max() > .2, np.round(np.abs(np.array([p.co[:2] for p in O("Bras").data.splines[0].bezier_points]) - B["v"]).max(), 2)), shot("aimant"),
     mode("PIN"), rien, survole, rien, lambda: touche("RET"), rien, rien, cl((-150, 160)), rien, lambda: ok("Entrée : nouvelle chaîne", rig.chains(L())[-1] == 2, rig.chains(L())), survole, rien, lambda: touche("DEL"), rien, rien, lambda: ok("Suppr enlève le pin", len(L()) == 4, len(L())),
     lambda: (setattr(O("Bras").ak_rig, "amount", 100), setattr(O("Bras").ak_rig, "gravity", 50)), rien, rien, rien, rien, rien, rien, rien, lambda: ok("le ressort se calcule tout seul", bool(O("Bras").get("ak_rig_sim")) and np.abs(rig.shift(O("Bras"), L(), 30)).max() > 1, np.abs(rig.shift(O("Bras"), L(), 30)).max()), lambda: S().frame_set(30), rien, shot("ressort"),
     outil := (lambda: [bpy.ops.nemo_kit.tool(tool="SELECT") for _ in [0] if [vue().__enter__()]]), rien, shot("fin")]
deroule(Q, .12)
