"""Une forme épaisse garde son épaisseur : à l'ouverture, animée ou non, et si une version d'avant l'a aplatie"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
C, A = bpy.context, bpy.ops.nemo_kit
F = os.path.join(bpy.app.tempdir, "epaisseur.blend")


def haut(n, f=1):
    bpy.context.scene.frame_set(f); o = bpy.data.objects[n]
    m = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); v = [p.co.z for p in m.vertices]
    return round(max(v) - min(v), 2)


def rayons(n): return {round(p.radius, 2) for s in bpy.data.objects[n].data.splines for p in s.bezier_points}


L = {}
for n in ("plate", "epaisse", "animee", "aplatie"):
    A.add_layer(kind="ELLIPSE", color=(1, 0, 0)); L[n] = C.object; L[n].name = n
for n in ("epaisse", "animee"):
    for s in L[n].data.splines:
        for p in s.bezier_points: p.radius = 1
L["epaisse"].data.extrude = L["aplatie"].data.extrude = .5
d = L["animee"].data
for f, v in ((1, 0), (20, .5)): d.extrude = v; d.keyframe_insert("extrude", frame=f)
C.scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=F); bpy.ops.wm.open_mainfile(filepath=F)
ok("épaisseur : posée, elle reste", haut("epaisse") == 1, haut("epaisse"))
ok("épaisseur : animée, elle pousse", (haut("animee", 1), haut("animee", 20)) == (0, 1), haut("animee", 20))
ok("épaisseur : aplatie par une version d'avant, elle revient", haut("aplatie") == 1, haut("aplatie"))
ok("épaisseur : une forme plate garde ses points de rayon nul", rayons("plate") == {0.0}, rayons("plate"))
