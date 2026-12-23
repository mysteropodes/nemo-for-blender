"""Pot de peinture à la souris : clic, glisser pour le dégradé, Alt+glisser pour fermer, réglages dans Propriétés"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import bucket, anim2d, tools
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
import math
def pt(x, y):
    a, r = A("VIEW_3D"), G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(r, a.spaces.active.region_3d, Vector((x, y, 0))); return r.x + q.x, r.y + q.y
def debut():
    with vue(): bpy.ops.nemo_kit.mode2d(on=True)
def calque():
    with vue(): bpy.ops.nemo_kit.frames(do="LAYER")
def dessin():
    o = bpy.context.object; dr = o.data.layers[0].frames[0].drawing
    for r, n in ((2.2, 60), (.8, 40)):
        dr.add_strokes([n]); s = dr.strokes[-1]
        for i, p in enumerate(s.points): t = i / (n - 1) * (2 * math.pi - (.07 if r > 1 else 0)); p.position, p.radius, p.opacity = (math.cos(t) * r - 1.5, math.sin(t) * r, 0), .05, 1
    dr.add_strokes([4]); s = dr.strokes[-1]
    for p, c in zip(s.points, ((4, 1.5), (1.8, 1.5), (1.8, -1.5), (4, -1.5))): p.position, p.radius, p.opacity = (*c, 0), .05, 1
    for q in dr.strokes: q.material_index = 0
    dr.set_types(type="POLY", indices=[0, 1, 2]); dr.tag_positions_changed(); anim2d.touch(o)
def outil():
    with vue(): bpy.ops.nemo_kit.tool(tool="BUCKET")
    bpy.context.scene.tool_settings.gpencil_paint.brush.color = (1, .25, .1); bpy.context.scene.tool_settings.gpencil_paint.brush.strength = 1
dr = lambda: bpy.context.object.data.layers[0].frames[0].drawing
n = lambda: len(bucket.groups(dr()))
def g(a, b, **m):
    def calc(): (x, y), (u, v) = pt(*a), pt(*b); return tire(x, y, u - x, v - y, **m)
    return geste(calc)
def lin(): S().ak_pot.kind = "LINEAR"; S().ak_pot.color2 = (.1, .1, 1, 1)
def direction():
    G_ = bucket.groups(dr()); i = next(iter(G_.values()))[0]; a, b = bucket.raw(dr(), bucket.D0)[i], bucket.raw(dr(), bucket.D1)[i]; ok("le geste donne la direction", n() == 1 and a[2] == 1 and abs(b[0] - a[0] - 1) < .25 and abs(b[1] - a[1] + 1.4) < .25, (a, b))
Q = [debut, rien, rien, calque, rien, rien, dessin, outil, rien, rien, lambda: ok("outil", tools.current(bpy.context) == "BUCKET" and bpy.context.mode == "PAINT_GREASE_PENCIL"),
     lambda: clic(*pt(0, 0)), rien, rien, rien, lambda: ok("un clic remplit, petit trou fermé", n() == 1, (n(), len(dr().strokes))), rien, shot("clic"),
     lin, g((-3.1, .7), (-2.1, -.7)), rien, rien, direction, shot("degrade"),
     lambda: clic(*pt(3, 0)), rien, rien, lambda: ok("zone ouverte : rien", n() == 1), shot("ouvert"),
     g((4, 1.6), (4, -1.6), alt=True), rien, rien, lambda: ok("Alt+glisser pose une fermeture", bucket.column(dr(), bucket.SHUT).sum() == 1, len(dr().strokes)), rien,
     lambda: clic(*pt(3, 0)), rien, rien, lambda: ok("la zone se remplit", n() == 2, n()), shot("ferme"),
     lambda: touche("Z", oskey=True), rien, rien, lambda: ok("Cmd+Z retire l'aplat", n() == 1, n())]
deroule(Q)
