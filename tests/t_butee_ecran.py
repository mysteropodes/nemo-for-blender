"""La butée d'un os, à la souris : le bouton du volet, l'éventail autour de l'os, et l'os qui s'arrête quand on tire plus loin. Puis la fenêtre des polices du projet"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import math
from mathutils import Vector
from bl_ext.user_default.nemo_kit import footage, maille_butee as BU, maille_calque as mc, maille_outil as mo, panes, pen
WM = lambda: bpy.context.window_manager; o = lambda: O("Cactus"); x = lambda: mc.armature(o())
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        q = footage.add_image(bpy.context, os.path.dirname(os.path.abspath(__file__)) + "/maille/cactus.png"); q.name = "Cactus"
        bpy.ops.nemo_kit.maille(do="TRACE"); mo.typed(bpy.context, "CHAIN"); bpy.context.view_layer.update(); a, b = Vector(q.bound_box[0]), Vector(q.bound_box[6])
        for y in (.05, .5, .9): mo.add(bpy.context, q, Vector(((a.x + b.x) / 2, a.y + (b.y - a.y) * y, 0)))
        bpy.ops.nemo_kit.tool(tool="SHAPPER"); panes.show(bpy.context, "Shapper", "R")
    WM().ak_rig_mode = "BONE"
def bout(t):
    r, s = G("VIEW_3D", "WINDOW"), A("VIEW_3D").spaces.active; p = x().pose.bones[1]; q = pen.screen(r, s.region_3d, x(), p.head.lerp(p.tail, t)); return r.x + q.x, r.y + q.y
def clic(): q = bout(.6); return [lambda: ev(q[0] - 5, q[1]), lambda: ev(*q), lambda: ev(*q, "LEFTMOUSE", "PRESS"), lambda: ev(*q, "LEFTMOUSE", "RELEASE"), rien]
ang = lambda: math.degrees(x().pose.bones[1].rotation_euler.z)
def pose():
    with vue(): bpy.ops.nemo_kit.bone_limit()
def polices():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="TEXT"); f = bpy.data.fonts.load(os.path.join(bpy.utils.system_resource("DATAFILES"), "fonts", "DejaVuSansMono.woff2")); bpy.context.object.data.font = f; f.name = "Perdue"; f.filepath = "/nulle/part/Perdue.ttf"; ev(900, 700); bpy.ops.nemo_kit.project_fonts("INVOKE_DEFAULT")
Q = [esc, debut, rien, rien, geste(clic), rien, lambda: ok("l'os est choisi", mo.chosen(x()) == x().pose.bones[1]), pose, rien, lambda: ok("sa butée est posée", BU.lue(x().pose.bones[1]) is not None), shot("0_eventail"),
     geste(lambda: tire(*bout(.8), 160, -160)), rien, rien, lambda: ok("tiré loin, il s'arrête à sa butée", abs(abs(ang()) - 45) < .1, ang()), shot("1_arret"),
     geste(lambda: tire(*bout(.8), 0, 40)), rien, lambda: ok("et il en revient", abs(ang()) < 44.9, ang()), polices, rien, rien, shot("2_polices"), esc]
deroule(Q)
