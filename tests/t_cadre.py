"""Déplacer un calque en le tirant par le milieu, quelle que soit sa taille ; les coins redimensionnent toujours."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bpy_extras.view3d_utils import location_3d_to_region_2d
from bl_ext.user_default.nemo_kit import cage
act = lambda: bpy.context.view_layer.objects.active
def op(nom, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(**k)
    return f
def ecr(p):
    g = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, p); return g.x + q.x, g.y + q.y
def essai(ech, u, v):
    E = {}
    def pose(): o = act(); o.location = (0, 0, 0); o.scale = (ech, ech, 1); T.pick(bpy.context, [o])
    def go():
        c = cage.rect([act()]); E["t"] = round(ecr(c(1, 0))[0] - ecr(c(-1, 0))[0]); return tire(*ecr(c(u, v)), 60, 40, True)
    def dit(): o = act(); ok(f"{E['t']} px, tiré en {u}, {v}", o.location.x > .5 and o.location.y > .3 and abs(o.scale.x - ech) < 1e-4, [round(x, 2) for x in (*o.location[:2], o.scale.x / ech)])
    return [pose, rien, rien, geste(go), rien, dit]
def coin(ech):
    def pose(): o = act(); o.location = (0, 0, 0); o.scale = (ech, ech, 1); T.pick(bpy.context, [o])
    def go(): c = cage.rect([act()]); return tire(*ecr(c(1, 1)), 60, 10, True)
    def dit(): o = act(); ok(f"coin, échelle {ech}", o.scale.x / ech > 1.05, [round(x / ech, 2) for x in o.scale[:2]])
    return [pose, rien, rien, geste(go), rien, dit]
def pile(nom, x, y, choisi, z, part):
    """FOND et PETIT superposés ; « part » est celui qui doit bouger"""
    def go(): f, a = O("FOND"), O("PETIT"); a.scale = (.15, .15, 1); a.location = (x, y, z); f.location = (0, 0, 0); f.scale = (1.5, 1.5, 1); T.pick(bpy.context, [O(choisi)])
    def dit(): a, f = O("PETIT").location, O("FOND").location; q = {"PETIT": abs(a.x - x) > .3, "FOND": abs(f.x) > .3}; ok(nom, q[part] and sum(q.values()) == 1 and act().name == part, (q, act().name))
    return [go, rien, rien, geste(lambda: tire(*ecr((x, y, 0)), 60, 40, True)), rien, dit]
def deux():
    def go(): O("PETIT").location = (-2, 0, .02); O("FOND").scale = (.3, .3, 1); O("FOND").location = (0, 0, 0); T.pick(bpy.context, [O("PETIT"), O("FOND")]); bpy.context.view_layer.update(); bpy.ops.ed.undo_push(message='pose')
    def dit(): a, f = O("PETIT").location, O("FOND").location; ok("deux calques choisis partent ensemble", f.x > .3 and abs(a.x + 2 - f.x) < .01, [round(v, 2) for v in (a.x, f.x)])
    return [go, rien, rien, geste(lambda: tire(*ecr((0, 0, 0)), 60, 40, True)), rien, dit]
P = [(0, 0), (.45, .3), (.7, -.5), (0, .6)]
E = [float(v) for v in os.environ.get("ECH", ".06 .15 .4 1.5").split()]
suite = [lambda: setattr(act(), "name", "FOND"), op("add_layer", kind="ELLIPSE"), rien, lambda: setattr(act(), "name", "PETIT"),
  *pile("au centre, le calque du dessus part", 0, 0, "FOND", .02, "PETIT"), *pile("ailleurs aussi", 1, .8, "FOND", .02, "PETIT"), *pile("celui du dessus, déjà choisi", 0, 0, "PETIT", .02, "PETIT"),
  *pile("un calque de derrière ne vole pas le geste", 0, 0, "FOND", -.02, "FOND"), *deux(), lambda: touche("Z", oskey=True), rien, rien, lambda: ok("Cmd+Z annule le déplacement", abs(O("FOND").location.x) < .01, O("FOND").location.x)]
deroule([esc, op("add_layer", kind="RECT"), rien, op("tool", tool="SELECT"), rien, *[q for e in E for p in P for q in essai(e, *p)], *coin(.4), *coin(1.5), *(suite if "SUITE" in os.environ else [])], .1)
