"""Des poses qui suivent un os, à l'écran : le volet du contrôleur dit quel os et de quel angle à quel angle, le curseur avance quand l'os tourne et ne se tire plus à la main ; lâché, il se tire de nouveau"""
import math, os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d as vers
from bl_ext.user_default.nemo_kit import panes, poses, poses_os as P
B = {}
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        bpy.ops.nemo_kit.add_layer(kind="RECT", color=(.9, .5, .3)); b = bpy.context.object; b.name = "Avant-bras"; b.scale = (.3, .06, 1); b.location = (2, 1, 0)
        bpy.ops.nemo_kit.add_layer(kind="ELLIPSE", color=(.9, .4, .2)); m = bpy.context.object; m.name = "Muscle"; m.location = (-1, 1, 0)
        for f, d, e in ((0, 0, .1), (20, 90, .25)): S().frame_set(f); b.rotation_euler.z = math.radians(d); b.keyframe_insert("rotation_euler", index=2, frame=f); m.scale = (e, e, 1); m.keyframe_insert("scale", frame=f)
        S().frame_set(0); [q.select_set(q == m) for q in S().objects]; bpy.context.view_layer.objects.active = m; bpy.ops.nemo_kit.poses_os(cible=f"ROT\n{b.name}\n"); B["h"] = bpy.context.object.name
        bpy.ops.nemo_kit.tool_show(name="poses")
h = lambda: bpy.data.objects[B["h"]]
def manche():
    r, s = G("VIEW_3D", "WINDOW"), A("VIEW_3D").spaces.active; q = vers(r, s.region_3d, h().parent.matrix_world @ Vector((*poses.spot(h()), 0))); return r.x + q.x, r.y + q.y
def lache():
    with vue(): bpy.ops.nemo_kit.poses_os_free()
Q = [esc, debut, rien, rien, rien, lambda: ok("le curseur suit", P.suit(h()) and abs(h().location.x + 1) < .01, h().location.x), shot("0_debut"), lambda: S().frame_set(10), rien, rien, lambda: ok("l'os tourne, le curseur avance", -.9 < h().location.x < .9, h().location.x), shot("1_milieu"),
     lambda: B.update(x=h().location.x), geste(lambda: tire(*manche(), 60, 0)), rien, rien, lambda: ok("à la souris il ne bouge pas", abs(h().location.x - B["x"]) < 1e-4, h().location.x), lache, rien, geste(lambda: tire(*manche(), 40, 0)), rien, rien, lambda: ok("lâché, il se tire", h().location.x > B["x"] + .05, (B["x"], h().location.x)), shot("2_lache")]
deroule(Q)
