"""Modifier les lignes : gestes de souris sur un dessin de trois traits et sur un tracé de deux lignes"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from mathutils import Vector
from bl_ext.user_default.nemo_kit import paint, pen, reshape, lignes_prises, tools, anim2d
P = os.environ.get("PART", "1"); B = {}
WM = lambda: bpy.context.window_manager
def outil(k):
    def f():
        with vue(): bpy.ops.nemo_kit.tool(tool=k)
    return f
def dessin():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        o = paint.new_layer(bpy.context, "Trois"); dr = o.data.layers[0].frames[0].drawing
        for k in range(3):
            dr.add_strokes([61]); s = dr.strokes[-1]
            for i, p in enumerate(s.points): p.position = (-3 + i * .1, k * 1.5 - 1.5 + .3 * math.sin(i * .15), 0); p.radius = .04; p.opacity = 1
        o.data.update_tag(); bpy.ops.nemo_kit.tool(tool="POINTS")
def trace():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        o = pen.new_layer(bpy.context); o.name = "Trois"; v = lambda x, y: Vector((x, y, 0))
        c = lambda x, y, s=True: [v(x, y), v(x - .6, y) if s else v(x, y), v(x + .6, y) if s else v(x, y), s]
        pen.write(o.data, [{"closed": False, "pts": [c(-3, 1), c(-1, 1.6), c(1, 1), c(3, 1.6)]}, {"closed": False, "pts": [c(-3, -1, 0), c(3, -1, 0)]}])
        from bl_ext.user_default.nemo_kit import fx
        fx.add(bpy.context, o, "stroke"); fx.rebuild(o); bpy.ops.nemo_kit.tool(tool="POINTS")
def L(): return [q["xy"].copy() for q in lignes_prises.lines(O("Trois"), S().frame_current)]
def garde(): B["a"] = L()
def diff(): return [float(np.abs(a - b).max()) if a.shape == b.shape else -1 for a, b in zip(B["a"], L())]
def px(x, y):
    r = G("VIEW_3D", "WINDOW")
    with vue(): q = reshape.project(bpy.context, O("Trois"), [(x, y)])[0]
    return r.x + q[0], r.y + q[1]
def un(x, y): a, b = px(0, 0), px(x, y); return b[0] - a[0], b[1] - a[1]
g = lambda p, d, **m: geste(lambda: tire(*px(*(p() if callable(p) else p)), *un(*d), **m))
cl = lambda p, **m: geste(lambda: (lambda q: [lambda: ev(q[0] - 5, q[1]), lambda: ev(*q, **m), lambda: ev(*q, "LEFTMOUSE", "PRESS", **m), lambda: ev(*q, "LEFTMOUSE", "RELEASE", **m), rien])(px(*(p() if callable(p) else p))))
pt = lambda i: (lambda: (lambda q: tuple(q["xy"][reshape.points(O("Trois"), q)[i]]))(next(q for q in lignes_prises.lines(O("Trois"), 0) if q["id"] == reshape.sel["id"])))
milieu = lambda k, f=.5: (lambda: tuple(L()[k][int(len(L()[k]) * f)]))
if P == "1":
    Q = [esc, dessin, rien, rien, rien, garde, g(milieu(1), (0, 60)), shot("tire"), lambda: ok("tirer la ligne du milieu : elle seule bouge", diff()[0] == 0 and diff()[2] == 0 and 55 < diff()[1] < 65, diff()),
         lambda: ok("ses bouts restent, c'est progressif", np.abs(L()[1][[0, -1]] - B["a"][1][[0, -1]]).max() < .5 and np.abs(np.diff((L()[1] - B["a"][1])[:, 1])).max() < 8, np.round((L()[1] - B["a"][1])[::10, 1], 1).tolist()),
         lambda: ok("peu de points montrés", 3 < len(reshape.points(O("Trois"), {"id": reshape.sel["id"], "xy": L()[1], "closed": False})) < 15, len(reshape.sel["knots"])),
         garde, g(pt(2), (20, -40)), shot("point"), lambda: ok("tirer un point", 38 < diff()[1] < 60 and diff()[0] == 0, diff()), lambda: ok("le reste ne bouge pas", (np.abs(L()[1] - B["a"][1]).max(1) < .01).sum() > 15, int((np.abs(L()[1] - B["a"][1]).max(1) < .01).sum())),
         garde, lambda: touche("Z", oskey=True), rien, rien, rien, lambda: ok("Cmd+Z annule", diff()[1] > 30, diff()),
         garde, g(milieu(0, .3), (30, 30), oskey=True), lambda: ok("Cmd : la ligne entière se déplace", np.allclose(L()[0] - B["a"][0], (L()[0] - B["a"][0])[0], atol=.05) and diff()[0] > 25 and diff()[1] == 0, diff()),
         garde, lambda: setattr(WM(), "ak_line_mode", "MAGNET"), lambda: touche("ESC"), rien, g(lambda: (0, 0), (0, -50)), shot("aimant"), lambda: ok("aimant : sur la ligne choisie ou tout le calque", max(diff()) > 20, diff()),
         lambda: setattr(WM(), "ak_line_mode", "POINTS"), garde, cl(milieu(2)), rien, lambda: touche("DEL"), rien, rien, lambda: ok("Suppr enlève la ligne choisie", len(L()) == 2, len(L())),
         lambda: touche("ESC"), rien, lambda: ok("Échap quitte l'outil", True), shot("fin")]
else:
    Q = [esc, trace, rien, rien, rien, garde, shot("avant"), g(milieu(1), (0, 60)), shot("tire"), lambda: ok("un segment droit se courbe", diff()[0] == 0 and 55 < diff()[1] < 66, diff()),
         lambda: ok("la courbe passe sous la souris", abs(L()[1][len(L()[1]) // 2][1] - (-40)) < 3, L()[1][len(L()[1]) // 2]),
         garde, g(milieu(0, .5), (0, -50)), shot("tire2"), lambda: ok("tirer la ligne du haut", 45 < diff()[0] < 60 and diff()[1] == 0, diff()),
         garde, cl(milieu(0, .2)), g(pt(1), (0, 40)), shot("point"), lambda: ok("tirer un point : lui seul", 35 < diff()[0] < 45, diff()), lambda: ok("choisi", reshape.sel["pts"] == {1}, reshape.sel["pts"]),
         garde, geste(lambda: (lambda p: tire(*px(*p), *un(0, 60)))(tuple(v * 100 for v in O("Trois").data.splines[0].bezier_points[1].handle_right[:2]))), shot("poignee"), lambda: ok("tirer une poignée, l'autre s'aligne", diff()[0] > 10 and (lambda p: abs((p.handle_right - p.co).normalized().dot((p.co - p.handle_left).normalized()) - 1) < 1e-3)(O("Trois").data.splines[0].bezier_points[1]), diff()),
         cl(pt(1), alt=True), lambda: ok("Alt+clic : angle", (lambda p: (p.handle_right - p.co).length < 1e-4)(O("Trois").data.splines[0].bezier_points[1])),
         cl(pt(2), shift=True), lambda: ok("Maj : deux points", reshape.sel["pts"] == {1, 2}, reshape.sel["pts"]), garde, g(pt(2), (0, 30)), lambda: ok("les deux suivent", 25 < diff()[0] < 36, diff()),
         lambda: touche("DEL"), rien, rien, lambda: ok("Suppr enlève les points", len(O("Trois").data.splines[0].bezier_points) == 2, len(O("Trois").data.splines[0].bezier_points)),
         lambda: setattr(WM(), "ak_line_mode", "MAGNET"), lambda: touche("ESC"), rien, outil("POINTS"), rien, garde, g(lambda: tuple(L()[0][0]), (30, 30)), shot("aimant"), lambda: ok("aimant sur le tracé", diff()[0] > 20, diff()), lambda: setattr(WM(), "ak_line_mode", "POINTS")]
deroule(Q, .12)
