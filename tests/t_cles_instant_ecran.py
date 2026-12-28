"""Les deux boutons de la barre des clés, à la souris : caler sur l'instant courant, inverser ; Maj et Alt"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import keybar, tools
N = ("Rectangle", "Ellipse", "Texte"); att = (rien,) * 4
def cree():
    with vue():
        for k in ("TEXT", "ELLIPSE", "RECT"): bpy.ops.nemo_kit.add_layer(kind=k)
    for i, n in enumerate(N):
        o = O(n)
        for f, x in ((10 + 8 * i, 200), (40 + 8 * i, 1500)): S().frame_set(f); o.ak_x = x; o.keyframe_insert("location", frame=f)
        T.show(o, {"location"})
    T.pick(bpy.context, [O(n) for n in N])
    for n in N:
        for fc in T.curves_of(O(n)):
            for k in fc.keyframe_points: k.select_control_point = True
    S().frame_set(60); T.redraw()
F = lambda: [[round(k.co.x) for k in T.curves_for(O(n), "location")[0].keyframe_points] for n in N]
def ou(i):
    """Milieu d'un des boutons, compté depuis « Séparer les dimensions », le dernier"""
    def lit():
        r, u = G("DOPESHEET_EDITOR", "HEADER"), bpy.context.preferences.system.ui_scale; return r.x + r.width - i * u, r.y + r.height / 2
    return lit
TOUCHE = {"shift": "LEFT_SHIFT", "alt": "LEFT_ALT"}
def clique(i, tenue):
    """Un clic, une touche tenue"""
    m = {tenue: True}
    def pas():
        x, y = ou(i)()
        return [lambda: ev(x + 2, y), lambda: ev(x, y, TOUCHE[tenue], "PRESS", **m), lambda: ev(x, y, **m), lambda: ev(x, y, "LEFTMOUSE", "PRESS", **m), lambda: ev(x, y, "LEFTMOUSE", "RELEASE", **m), rien, lambda: ev(x, y, TOUCHE[tenue], "RELEASE")]
    return geste(pas)
HERE, FLIP = 327, 307
pas = []
pas += [cree, *att, shot("ci_0"), geste(lambda: presse(*ou(HERE)())), *att, lambda: ok("un clic : chaque calque part de la tête de lecture", F() == [[60, 90]] * 3, F()), shot("ci_1")]
pas += [lambda: S().frame_set(120), *att, clique(HERE, "shift"), *att, lambda: ok("avec Maj : chacun y finit", F() == [[90, 120]] * 3, F())]
def etale():
    for i, n in enumerate(N):
        for fc in T.curves_of(O(n)):
            for k in fc.keyframe_points: k.co.x += 8 * i
            fc.update()
    S().frame_set(30); T.redraw()
pas += [etale, *att, clique(HERE, "alt"), *att, lambda: ok("avec Alt : d'un bloc, les décalages restent", F() == [[30, 60], [38, 68], [46, 76]], F())]
pas += [geste(lambda: presse(*ou(FLIP)())), *att, lambda: ok("inverser : le dernier parti part en premier", F() == [[46, 76], [38, 68], [30, 60]], F()), shot("ci_2")]
pas += [clique(FLIP, "alt"), *att, lambda: ok("avec Alt : chacun à sa place", F() == [[46, 76], [38, 68], [30, 60]], F())]
def annule():
    with bpy.context.temp_override(window=W(), area=A("VIEW_3D")): bpy.ops.ed.undo(); bpy.ops.ed.undo()
pas += [annule, *att, lambda: ok("annuler deux fois : comme avant d'inverser", F() == [[30, 60], [38, 68], [46, 76]], F())]
deroule(pas, .15)
