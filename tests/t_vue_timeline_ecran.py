"""La timeline du kit sous une vue 3D : le bouton de l'en-tête l'ouvre en bas de la vue, le clic suivant la referme et rend toute la place"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import reperes, skin, tl_rows, vue_timeline
att = [rien] * 6; Q = []; pas = lambda *F: Q.extend(F)
V = lambda: max((a for a in W().screen.areas if a.type == "VIEW_3D"), key=lambda a: a.width * a.height)
def espace():
    with vue(): bpy.ops.nemo_kit.open_space(name=reperes.space3d().name)
def decor():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT")
    R["c"] = S().name
def compo():
    W().scene = bpy.data.scenes[R["c"]]
def appuie():
    a = V(); R["v"] = (a.x, a.width, a.height, len(W().screen.areas)) if "v" not in R else R["v"]
    R.setdefault("t", petites())
    with bpy.context.temp_override(window=W(), area=a, region=next(r for r in a.regions if r.type == "WINDOW")): bpy.ops.nemo_kit.vue_timeline()
def petites(): return sum(a.ui_type == "TIMELINE" for a in W().screen.areas)        # la petite timeline de Blender, en bas de « Layout »
def dessous(): return vue_timeline.dessous(W(), V())
def ouverte(a):
    with bpy.context.temp_override(window=W(), area=a, region=next(r for r in a.regions if r.type == "WINDOW")): return tl_rows.is_open(bpy.context)
def ouverte_ok():
    d = dessous(); x, w, h, n = R["v"]
    ok("la timeline s'ouvre en bas de la vue, de la même largeur", d is not None and d.x == x and d.width == w and len(W().screen.areas) == n + 1, (d and (d.x, d.width), x, w))
    ok("elle prend à peu près un tiers de la hauteur", d is not None and .2 < d.height / h < .4, d and (d.height, h))
    ok("c'est la timeline du kit", d is not None and ouverte(d) and not reperes.a_blender(d.spaces.active))
def fermee_ok():
    x, w, h, n = R["v"]; a = V()
    ok("le clic suivant la referme", dessous() is None and len(W().screen.areas) == n, len(W().screen.areas))
    ok("la petite timeline de Blender reste là", petites() == R["t"], (petites(), R["t"]))
    ok("la vue 3D retrouve sa place", a.x == x and a.width == w and abs(a.height - h) <= 4, (a.x, a.width, a.height, h))
pas(esc, esc, decor, rien, espace, *att, compo, *att, appuie, *att, *att, ouverte_ok, shot("ouverte"),
    appuie, *att, *att, fermee_ok, shot("fermee"),
    appuie, *att, appuie, *att, lambda: ok("deux allers-retours de suite ne laissent rien", dessous() is None and len(W().screen.areas) == R["v"][3], len(W().screen.areas)),
    lambda: ok("dessin sans erreur", not skin._error, skin._error))
deroule(Q)
