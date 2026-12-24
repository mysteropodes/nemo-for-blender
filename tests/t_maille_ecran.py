"""Maillage souple, à la souris : tirer un point, en choisir plusieurs, Alt, annuler, et sa ligne dans les options d'effet"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import fx_maille as M, fx_maille_ui as U, fx_points
from bpy_extras.view3d_utils import location_3d_to_region_2d
act = lambda: bpy.context.view_layer.objects.active


def scr(n):
    g, o = G("VIEW_3D", "WINDOW"), act()
    p = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, fx_points.place(o, fx_points.points(o)[n]))
    return g.x + p.x, g.y + p.y


def un():
    g, r = G("VIEW_3D", "WINDOW"), A("VIEW_3D").spaces.active.region_3d
    return (location_3d_to_region_2d(g, r, (1, 0, 0)).x - location_3d_to_region_2d(g, r, (0, 0, 0)).x) / 100


def gl(n, dx, dy, **m): return geste(lambda: tire(*scr(n), dx * un(), -dy * un(), **m))


def monde():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); act().scale = (1.5, 1.5, 1)
        bpy.ops.nemo_kit.fx_add(kind="maille"); bpy.ops.nemo_kit.show_effects(); bpy.ops.ed.undo_push(message="p")


P = lambda: M.pose(act(), 1)
pres = lambda a, b, e=5: all(abs(x - y) <= e for x, y in zip(a, b))
deroule([esc, monde, rien, rien, rien, shot("grille"), gl(5, -60, -45), lambda: ok("un point tiré, lui seul", pres(P()[1, 1], (-40, -30)) and not P()[1, 2].any(), P()[1].round().tolist()), rien, shot("tire"),
         lambda: touche("Z", oskey=True), rien, rien, lambda: ok("Cmd+Z", not P().any(), P()[1].tolist()),
         lambda: clic(*scr(5)), rien, lambda: clic(*scr(6), shift=True), rien, lambda: ok("Maj+clic : deux points choisis", U.chosen(act(), 1) == {5, 6}, U.chosen(act(), 1)),
         gl(6, 0, 60), lambda: ok("les points choisis bougent ensemble", pres(P()[1, 1], (0, 40)) and pres(P()[1, 2], (0, 40)), P()[1].round().tolist()), rien, shot("deux"),
         gl(15, 60, 60, alt=True), lambda: ok("Alt : les voisins suivent", P()[3, 3, 0] > 30 and 5 < P()[3, 2, 0] < P()[3, 3, 0], P()[..., 0].round().tolist()), rien, shot("alt"),
         geste(lambda: (lambda g: tire(g.x + g.width * .5, g.y + g.height * .5, 60, 0))(G("VIEW_3D", "WINDOW"))), lambda: ok("le calque se déplace encore par son milieu", act().location.x > .2, act().location.x), rien, shot("fin")])
