"""Suivi à la souris : ajouter un point, le tirer, agrandir le motif, analyser, appliquer ; l'interface reste en place"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import track, panes, footage, units
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
SEQ = os.environ["S"] + "/vid/seq/a_0001.png"
def pt(src, uv):
    a, r = A("VIEW_3D"), G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(r, a.spaces.active.region_3d, src.matrix_world @ Vector((*track.local(src, uv), 0))); return r.x + q.x, r.y + q.y
def pose():
    with vue(): o = footage.add_image(bpy.context, SEQ, True); o.name = "Vidéo"; o.scale = (4, 4, 1); S().frame_set(o.ak_entree); units.T().pick(bpy.context, [o])
o = lambda: O("Vidéo")
def do(k, **m): return lambda: vue_do(k, **m)
def vue_do(k, **m):
    with vue(): bpy.ops.nemo_kit.track_do(do=k, **m)
def volet(): panes.show(bpy.context, "Suivi", "R")
P = lambda: track.points(o())
def tirer(): 
    k = P()[0].markers[0]; x, y = pt(o(), k.co); u, v = pt(o(), (80 / 320, 60 / 180)); return tire(x, y, u - x, v - y)
def coin():
    c = track.corners(P()[0].markers[0])[2]; x, y = pt(o(), c); return tire(x, y, 40, 40)
def vu(): k = P()[0].markers[0]; ok("le point est là où on l'a tiré", np.abs(np.array(k.co) * (320, 180) - (80, 60)).max() < 1.5, np.array(k.co) * (320, 180))
taille = lambda: float(np.ptp(track.corners(P()[0].markers[0]), 0)[0] * 320)
av = {}
def note(): av["t"] = taille(); av["z"] = [(a.ui_type, a.x, a.y, a.width, a.height) for a in W().screen.areas]; av["nla"] = [a.regions[0].height for a in W().screen.areas]
def analyse():
    with vue(): bpy.ops.nemo_kit.track("INVOKE_DEFAULT")
def fini():
    M = track.marks(P()[0]); e = max(abs(m.co[0] * 320 - P()[0].markers[0].co[0] * 320 - 6 * (k - 1)) for k, m in M.items()); ok("analysé jusqu'au bout", len(M) == 20 and e < .3, (len(M), round(e, 2)))
    ok("l'interface n'a pas bougé", av["z"] == [(a.ui_type, a.x, a.y, a.width, a.height) for a in W().screen.areas]); ok("la compo non plus", (S().frame_start, S().frame_current) == (0, S().frame_current) and S().frame_end > 20, (S().frame_start, S().frame_end, S().frame_current))
def nul(): vue_do("NULL"); ok("le nul devient la cible", S().ak_suivi.target is not None and bpy.context.object == o(), S().ak_suivi.target)
def applique():
    vue_do("APPLY"); c = S().ak_suivi.target; S().frame_set(o().ak_entree + 10); bpy.context.view_layer.update(); p = c.matrix_world.translation; m = track.marks(P()[0])[11]; q = o().matrix_world @ Vector((*track.local(o(), m.co), 0)); ok("le nul suit", (p.xy - q.xy).length < .01, (p[:2], q[:2]))
Q = [pose, rien, volet, rien, rien, shot("vide"), do("ADD"), rien, rien, geste(tirer), rien, rien, vu, note, geste(coin), rien, rien, lambda: ok("coin tiré : motif agrandi", taille() > av["t"] * 1.3, (av["t"], taille())), shot("point"), analyse, *[rien] * 14, fini, shot("analyse"), nul, rien, rien, applique, rien, rien, shot("applique")]
deroule(Q)
