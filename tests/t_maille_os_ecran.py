"""Shapper, geste « Os », à la souris : choisir l'image, poser une chaîne d'os, plier, prolonger, retirer, annuler"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import math, numpy as np
from mathutils import Vector
from bl_ext.user_default.nemo_kit import footage, maille_calque as mc, maille_outil as mo, panes, pen
WM = lambda: bpy.context.window_manager; o = lambda: O("Cactus"); x = lambda: mc.armature(o()); B = {}
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        q = footage.add_image(bpy.context, os.path.dirname(os.path.abspath(__file__)) + "/maille/cactus.png"); q.name = "Cactus"
        bpy.ops.nemo_kit.tool(tool="SHAPPER"); panes.show(bpy.context, "Shapper", "R")
    WM().ak_rig_mode = "BONE"; bpy.ops.ed.undo_push(message="départ")
def boite(): P = np.array([v.co[:2] for v in o().data.vertices]); return P.min(0), P.max(0)
def px(u, v):
    a, b = B["boite"]; r, s = G("VIEW_3D", "WINDOW"), A("VIEW_3D").spaces.active; q = pen.screen(r, s.region_3d, o(), Vector((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * v, 0))); return r.x + q.x, r.y + q.y
def bout(i, t=1.0):
    r, s = G("VIEW_3D", "WINDOW"), A("VIEW_3D").spaces.active; p = x().pose.bones[i]; q = pen.screen(r, s.region_3d, x(), p.head.lerp(p.tail, t)); return r.x + q.x, r.y + q.y
cl = lambda f: geste(lambda: (lambda q: [lambda: ev(q[0] - 5, q[1]), lambda: ev(*q), lambda: ev(*q, "LEFTMOUSE", "PRESS"), lambda: ev(*q, "LEFTMOUSE", "RELEASE"), rien])(f()))
nb = lambda: len(x().pose.bones) if x() else 0
ang = lambda i: x().pose.bones[i].rotation_euler.z
def touche(k, **m): return lambda: (ev(*px(.02, .98)), ev(*px(.02, .98), k, "PRESS", **m), ev(*px(.02, .98), k, "RELEASE", **m))
cles = lambda: sum(len(f.keyframe_points) for f in T.curves_of(x()) if "Os 1" in f.data_path)
Q = [esc, debut, rien, rien, lambda: B.update(boite=boite()), rien, shot("0_depart"),
     cl(lambda: px(.5, .06)), rien, lambda: ok("premier clic : l'image se découpe, pas encore d'os", mc.PLAN in o() and nb() == 0, (mc.PLAN in o(), nb())), cl(lambda: px(.5, .4)), rien, lambda: ok("un os", nb() == 1, nb()), cl(lambda: px(.5, .7)), rien, cl(lambda: px(.5, .94)), rien, lambda: ok("trois os à la suite", nb() == 3 and x().pose.bones[2].parent == x().pose.bones[1], nb()), shot("1_os"),
     lambda: S().frame_set(20), rien, geste(lambda: tire(*bout(0, .7), -70, 0)), rien, lambda: ok("tirer un os le plie, avec sa clé", ang(0) > .15 and cles() == 2 and nb() == 3, (ang(0), cles(), nb())), shot("2_plie"),
     geste(lambda: tire(*bout(1, .6), 60, 0)), rien, lambda: ok("l'os du milieu, dans l'autre sens", ang(1) < -.1 and nb() == 3, (ang(1), nb())), lambda: B.update(a=ang(1)), geste(lambda: tire(*bout(2, .6), 50, 0)), rien, shot("3_plie"),
     touche("Z", oskey=True), rien, rien, lambda: ok("annuler ne rend que le dernier pli", abs(ang(1) - B["a"]) < 1e-4 and abs(ang(2)) < 1e-4, (ang(1), ang(2))),
     lambda: S().frame_set(0), rien, lambda: ok("au départ, l'image est droite", abs(ang(0)) < 1e-4 and abs(ang(1)) < 1e-4, (ang(0), ang(1))), lambda: S().frame_set(20), rien,
     cl(lambda: bout(2)), touche("BACK_SPACE"), rien, lambda: ok("Effacer retire l'os choisi", nb() == 2, nb()), touche("RET"), rien, cl(lambda: px(.2, .5)), cl(lambda: px(.05, .6)), rien, lambda: ok("Entrée : une autre chaîne", nb() == 3 and x().pose.bones[2].parent is None, nb()),
     lambda: setattr(o(), "show_wire", True), lambda: setattr(o().ak_maille, "large", .1), rien, shot("4_maillage"), lambda: ok("os gardés", nb() == 3, nb())]
deroule(Q)
