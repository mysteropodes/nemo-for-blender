"""Changer les réglages d'une compo 3D garde sa caméra"""
import sys, os, bpy; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import comp
compo(400, 300); s = bpy.context.scene; c = comp.place_camera(s, "3D"); c.location = (1, 2, 9); c.data.lens = 80
comp.setup(s, 800, 300, 25, 4, (1, 0, 0), "3D"); ok("camera 3D gardee", tuple(c.location) == (1, 2, 9) and c.data.lens == 80 and s.render.resolution_x == 800)
comp.setup(s, 800, 300, 25, 4, (1, 0, 0), "2D"); d = s.camera; ok("retour en 2D : une caméra à plat, centrée", d != c and d.data.type == "ORTHO" and d.location.x == 0)
comp.setup(s, 800, 300, 25, 4, (1, 0, 0), "3D"); ok("puis en 3D : la même caméra revient, réglages compris", s.camera == c and c.data.type == "PERSP" and c.data.lens == 80 and tuple(c.location) == (1, 2, 9))
compo(400, 300); s = bpy.context.scene; comp.setup(s, 800, 300, 25, 4, (1, 0, 0), "3D"); c = s.camera; ok("une compo à plat passe en 3D : cadre juste", c.data.type == "PERSP" and c.data.lens == 50 and tuple(c.location)[:2] == (0, 0))
print("FIN")
