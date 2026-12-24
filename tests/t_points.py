"""Points d'effet tirés dans la vue, et panneau des nouveaux effets."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import cadres
from bl_ext.user_default.nemo_kit import fx, fx_points
from bpy_extras.view3d_utils import location_3d_to_region_2d
act = lambda: bpy.context.view_layer.objects.active
def scr(n):
    g = G("VIEW_3D", "WINDOW"); o = act(); q = fx_points.points(o)[n]; p = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, fx_points.place(o, q)); return g.x + p.x, g.y + p.y
def un(): 
    g, r = G("VIEW_3D", "WINDOW"), A("VIEW_3D").spaces.active.region_3d; a = location_3d_to_region_2d(g, r, (0, 0, 0)); b = location_3d_to_region_2d(g, r, (1, 0, 0)); return (b.x - a.x) / 100
def gl(n, dx, dy, **m): return geste(lambda: tire(*scr(n), dx * un(), -dy * un(), **m))
def pose(kind, k="RECT"):
    def f():
        with vue(): bpy.ops.object.select_all(action="DESELECT"); bpy.ops.nemo_kit.add_layer(kind=k); act().scale = (.5, .5, 1); bpy.ops.nemo_kit.fx_add(kind=kind); bpy.ops.ed.undo_push(message="p")
    return f
v = lambda *k: [round(act().get(f"fx1_{q}", 0)) for q in k]
pres = lambda a, b, e=6: all(abs(x - y) <= e for x, y in zip(a, b))
Q = [esc, pose("pin"), rien, rien, rien, shot("coins"), gl(0, 100, 50), lambda: ok("coin haut gauche tiré (échelle 50 %)", pres(v("hgx", "hgy"), (200, 100)) and v("hdx", "bdx") == [0, 0], v("hgx", "hgy")), rien, shot("coins2"),
  lambda: touche("Z", oskey=True), rien, rien, lambda: ok("Cmd+Z", v("hgx", "hgy") == [0, 0], v("hgx", "hgy")),
  gl(2, 100, 30, shift=True), lambda: ok("Maj : un axe", pres(v("bdx", "bdy"), (200, 0), 6), v("bdx", "bdy")), rien, shot("avant"), lambda: print("ETAT", [tuple(round(x, 2) for x in c) for c in cadres.box(act())], T.px(1), un()),
  geste(lambda: (lambda g: tire(g.x + g.width * .5, g.y + g.height * .5, 60, 0))(G("VIEW_3D", "WINDOW"))), lambda: ok("le calque se déplace encore par son milieu", act().location.x > .2, (act().name, act().location.x, [round(x, 2) for x in act().scale], v("hgx", "hgy", "hdx", "bdx", "bgx"))), rien, shot("milieu"),
  geste(lambda: (lambda g: tire(g.x + g.width * .5 + 90, g.y + g.height * .5 - 20, 60, 0))(G("VIEW_3D", "WINDOW"))), lambda: print("ETAT", act().name, act().location.x, act().scale),
  pose("twirl", "ELLIPSE"), rien, rien, gl(0, 40, 0), lambda: ok("centre du tourbillon", pres(v("x", "y"), (80, 0)), v("x", "y")), rien, shot("tourbillon"),
  pose("pin", "TEXT"), rien, rien, gl(1, -60, 60), rien, shot("texte"), lambda: ok("coins d'un texte", v("hdx")[0] < -80, v("hdx", "hdy")),
  pose("echo"), rien, rien, shot("echo"), pose("disp"), rien, rien, shot("carte"), pose("poster"), rien, rien, shot("poster")]
deroule(Q)
