"""Un calque d'effets agit à l'export dès son entrée et jusqu'à sa sortie, où que soit la tête de lecture ; dans une compo d'avant la 0.8.8, rien ne change"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import finesse, fx
C, A = bpy.context, bpy.ops.nemo_kit
compo(80, 44); s = C.scene; s.frame_start, s.frame_end = 1, 8; s.render.image_settings.file_format = "PNG"; s[finesse.MARQUE] = 1
A.add_layer(kind="SOLID", color=(1, 0, 0)); A.add_layer(kind="ADJUST"); o = C.object; fx.add(C, o, "invert")
o.ak_duree = True; o.ak_entree, o.ak_sortie = 3, 5


def film(tete, nom):
    """Une lettre par image : X quand l'effet y est"""
    s.frame_set(tete); base = s.render.filepath = os.path.join(os.environ["AK_OUT"], f"effets_entree_{nom}_"); bpy.ops.render.render(animation=True); out = ""
    for f in range(s.frame_start, 9):
        i = bpy.data.images.load(f"{base}{f:04d}.png"); out += "X" if np.array(i.pixels[:]).reshape(-1, 4)[80 * 22 + 40][0] < .5 else "."; bpy.data.images.remove(i)
    return out


for tete in (8, 4, 1):
    r = film(tete, tete); ok(f"tête de lecture sur l'image {tete} : l'effet y est de son entrée à sa sortie", r == "..XXX...", r)
s.frame_start = 3; r = film(8, "coupe"); ok("il y est dès la première image d'un film qui commence avec lui", r == "XXX...", r); s.frame_start = 1
o.ak_visible = False; r = film(4, "oeil"); ok("œil fermé, il n'agit pas", r == "........", r); o.ak_visible = True
o.ak_duree = False; r = film(4, "partout"); ok("sans durée, il agit partout", r == "XXXXXXXX", r); o.ak_duree = True
s.frame_set(4); n = o["ak_vis"]; s.frame_set(7); ok("dans la vue, rien ne s'écrit quand on passe sa sortie", n == o["ak_vis"] == 1.0, (n, o["ak_vis"]))
del s[finesse.MARQUE]; s.frame_set(7); ok("compo d'avant la 0.8.8 : elle garde son image", o["ak_vis"] == 0.0, o["ak_vis"])
