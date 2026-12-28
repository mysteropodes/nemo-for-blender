"""Ce qu'on lit dans la langue de Blender : le menu Langue, la recherche tapée dans cette langue, la première bulle de chaque leçon"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
from parcours_aide import *
from bl_ext.user_default.nemo_kit import finder, fx, langue
FLOU = fx.FX["blur"][0]
def menu(n):
    def f():
        with vue(): bpy.ops.wm.call_menu(name=n)
    return f
def cherche():
    g = G("VIEW_3D", "WINDOW"); ev(g.x + 300, g.y + 300)
    with vue(): bpy.ops.nemo_kit.find("INVOKE_DEFAULT", direct=True)
Q = [rien, lambda: ok("les langues du menu", ("zh_HANS" in dict(langue.offertes())) == os.path.exists(langue._path("zh")), langue.offertes()), menu("AK_MT_langue"), rien, rien, shot("menu"), lambda: touche("ESC"), rien]
Q += [lambda: ok("la recherche connaît le flou", any(FLOU in c[0] for c in finder.CMDS), FLOU), cherche, rien, rien, *[(lambda c=c: simule(W(), type="A", value="PRESS", x=900, y=700, unicode=c)) for c in FLOU], rien, rien, rien, shot("recherche"), lambda: touche("ESC"), rien, lambda: touche("ESC"), rien, rien]          # une fois pour effacer, une fois pour fermer : ouverte, elle fait attendre les leçons
def ouvre(n):
    def f():
        with bpy.context.temp_override(window=W()): bpy.ops.nemo_kit.parcours(name=n)
    return f
def dedans(n):
    b, w = r().bubble if r() else (0, 0, 0, 0), W(); ok(n + " : bulle dans la fenêtre", r() and b[0] >= 0 and b[1] >= 0 and b[2] <= w.width and b[3] <= w.height, b)
for n in COURSES:
    Q += [ouvre(n), quand(lambda: r() and r().phase == "STEP" and r().base is not None and r().still, 2, 80), lambda n=n: dedans(n), shot("lecon_" + n), lambda: r() and r().obey("QUIT"), quand(lambda: r() is None, 1, 80), rien]
deroule(Q)
