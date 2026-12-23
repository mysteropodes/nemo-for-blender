"""L'onglet « Outils » en fenêtre : chaque volet ouvert, avec un calque qui le concerne"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import panes, units, workshop
def calque(k, x, y, e, c):
    bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind=k, color=c); o = bpy.context.object; o.scale = (e, e, 1); o.location = (x, y, 0); return o
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        for i, (k, c) in enumerate((("RECT", (.9, .2, .1)), ("ELLIPSE", (.1, .5, .9)), ("RECT", (.95, .7, .1)), ("TEXT", (1, 1, 1)))): calque(k, -6 + 4 * i, 1 - i * .4, .4 if k != "TEXT" else 1, c)
        for o in S().objects: o.select_set(False)
        bpy.ops.nemo_kit.palette(do="COMP")
        for o in S().objects: o.select_set(o.type == "CURVE")
        bpy.context.view_layer.objects.active = next(o for o in S().objects if o.type == "CURVE")
        bpy.ops.nemo_kit.connect(how="CHAIN", bend="X"); S().ak_names.find, S().ak_names.to, S().ak_names.where = "Rect", "Carte", "ALL"
        panes.show(bpy.context, "Outils", "R")
from bl_ext.user_default.nemo_kit import poses
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
from bpy.props import StringProperty
def seuls(*L):
    """Ces outils seuls, dépliés"""
    def f():
        for k in workshop.TOOLS: setattr(bpy.context.window_manager, "ak_open_" + k, k in L)
        panes.show(bpy.context, "Outils", "R"); [a.tag_redraw() for a in W().screen.areas]
    return f
def fenetre():
    """Choisi dans le menu Fenêtre : l'onglet vient devant, cet outil est déplié, les autres repliés"""
    with vue(): bpy.ops.nemo_kit.tool_show(name="physics")
def fenetre_vu():
    w = bpy.context.window_manager; r = next(q for a in W().screen.areas if panes.side_of(a) == "R" for q in a.regions if q.type == "UI")
    ok("Fenêtre > Physique 2D : onglet devant, outil déplié", r.active_panel_category == "Outils" and [k for k in workshop.TOOLS if getattr(w, "ak_open_" + k)] == ["physics"], r.active_panel_category)
def manette():
    with vue():
        o = O("Ellipse"); T.pick(bpy.context, [o])
        for f, d in enumerate(((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))): o.location.xy = (-2 + d[0], .6 + d[1]); o.keyframe_insert("location", frame=f)
        bpy.ops.nemo_kit.poses(kind="JOY"); R["h"] = bpy.context.object; o.select_set(False)
def curseur():
    with vue():
        o = O("Rectangle.001"); T.pick(bpy.context, [o])
        for f in range(3): o.rotation_euler.z = -.5 * f; o.keyframe_insert("rotation_euler", index=2, frame=f)
        bpy.ops.nemo_kit.poses(kind="SLIDER"); s = bpy.context.object; s.parent.location.x -= 4; s.location.x = 0; T.pick(bpy.context, [R["h"]])
def point(x, y):
    a, r = A("VIEW_3D"), G("VIEW_3D", "WINDOW"); p = location_3d_to_region_2d(r, a.spaces.active.region_3d, R["h"].parent.matrix_world @ Vector((x, y, 0))); return r.x + p.x, r.y + p.y
def glisse():
    (x, y), (u, v) = point(0, 0), point(.6, .5); return tire(x, y, u - x, v - y)
def vu():
    h = R["h"]; bpy.context.view_layer.update(); ok("manche tiré à la souris", abs(h.location.x - .6) < .06 and abs(h.location.y - .5) < .06, tuple(h.location)); ok("la forme suit", abs(O("Ellipse").matrix_world.translation.x - (-2 + h.location.x)) < .02, tuple(O("Ellipse").matrix_world.translation)); ok("sans chronomètre, pas de clé", not T.curves_of(h))
    h.keyframe_insert("location", frame=0); S().frame_set(20)
def cle():
    h = R["h"]; ok("chronomètre allumé : le geste pose une clé", [fc.keyframe_points[-1].co.x for fc in T.curves_of(h)][:2] == [20, 20], [(fc.data_path, len(fc.keyframe_points)) for fc in T.curves_of(h)])
def retour():
    (x, y), (u, v) = point(*poses.spot(R["h"])), point(-.7, 0); return tire(x, y, u - x, v - y)
deroule([esc, debut, rien, rien, fenetre, rien, rien, shot("fenetre"), fenetre_vu, seuls("palette", "explode", "copies"), rien, rien, shot("outils1"), seuls("connect", "poses", "spring"), rien, rien, shot("outils2"), manette, curseur, rien, rien, geste(glisse), rien, vu, rien, geste(retour), rien, cle, rien, shot("manette"), seuls("names", "comps"), rien, rien, shot("outils3"), seuls("physics", "web"), rien, rien, shot("outils4")], .15)
