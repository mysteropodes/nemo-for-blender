"""À l'écran : volet Options de tracé, texte sur une ellipse et sur une courbe, choix du tracé par la liste"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import fx, text_path, text_suivi, panes
P = {}
def pose():
    c = bpy.context
    with vue():
        bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="ELLIPSE", color=(.1, .25, .6)); P["x"] = x = bpy.context.object; x.name = "Rond"; x.location.x = -4; x.scale = (.9, .9, 1)
        bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="TEXT", color=(1, 1, 1)); P["o"] = o = bpy.context.object; o.data.body, o.data.size, o.data.align_x = "LE TEXTE SUIT LE TRACÉ • ", .62, "LEFT"
        text_suivi.attach(bpy.context, o, x)
        bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="ELLIPSE", color=(.7, .2, .1)); y = bpy.context.object; y.name = "Vague"; s = y.data.splines[0]; s.use_cyclic_u = False
        for p, (a, b) in zip(s.bezier_points, ((0, 0), (2, 1.2), (4, 0), (6, 1.2))): p.handle_left_type = p.handle_right_type = "AUTO"; p.co = (a, b, 0)
        bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="TEXT", color=(1, .8, .2)); q = bpy.context.object; q.data.body, q.data.size = "Forcé d'un bout à l'autre", .5; text_suivi.attach(bpy.context, q, y); i = text_path.mine(q)[0]; fx.set_param(q, i, text_path.SPEC["c_force"], 1.0)
        for z in S().objects: z.select_set(z == o)
        bpy.context.view_layer.objects.active = o
def volet():
    panes.show(bpy.context, "Texte", "R")
    for a in W().screen.areas:
        for r in a.regions:
            if r.type == "UI" and panes.side_of(a) == "R": print("VOLET", a.type, r.active_panel_category)
def monte():
    r = next(r for a in W().screen.areas if a.type == "PROPERTIES" for r in a.regions if r.type == "WINDOW"); print("ZONE", r.x, r.y, r.width, r.height)
def fini(): ok("texte pose a l'ecran", text_path.spec(P["o"]) is not None)
deroule([pose, *[rien] * 4, shot("avant"), volet, rien, rien, volet, *[rien] * 8, shot("un"), volet, *[rien] * 5, volet, shot("trace"), fini])
