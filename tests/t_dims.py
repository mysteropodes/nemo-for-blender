"""Séparer les dimensions : lignes, chronomètres, clés, réunion, réinitialisation, trajectoire courbe"""
import sys, os, bpy; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import dims as D, units, traj
T = units.T(); P = bpy.ops.nemo_kit.prop
compo(400, 300)
bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object
n = lambda p="location", i=None: [sorted(round(k.co.x) for k in fc.keyframe_points) for fc in sorted(T.curves_for(o, p, i), key=lambda f: f.array_index)]
def go(do, p="location", ci=-1): return P(do=do, name=o.name, path=p, ci=ci)
sc.frame_set(1); go("WATCH"); sc.frame_set(20); o.ak_x = 300; o.ak_y = 50
avant = [(sc.frame_set(f), o.ak_x, o.ak_y)[1:] for f in range(1, 30)]
ok("clé commune", len({len(k) for k in n()}) == 1 and len(n()[0]) == 2, n())
go("SPLIT"); ok("séparé", D.divided(o, "location") and "location" in T.shown(o))
ok("le mouvement ne change pas", all(abs(a - b) < .6 for (x, y), f in zip(avant, range(1, 30)) for a, b in zip((x, y), (sc.frame_set(f), o.ak_x, o.ak_y)[1:])))
sc.frame_set(10); o.ak_x = 120; ok("X seul reçoit une clé", 10 in n(i=0)[0] and 10 not in n(i=1)[0], n())
go("WATCH", ci=1); ok("chronomètre de Y éteint", not n(i=1) and len(n(i=0)[0]) == 3, n())
sc.frame_set(15); o.ak_y = 80; ok("Y sans chronomètre : pas de clé", not n(i=1), n())
T.key_if_animated(bpy.context, o, "location", None); ok("tout bouger : seulement les axes animés", not n(i=1) and 15 in n(i=0)[0], n())
sc.frame_set(20); y = o.ak_y; go("JOIN"); ok("réuni", not D.divided(o, "location") and len({tuple(k) for k in n()}) == 1, n()); sc.frame_set(3); ok("Y garde sa valeur", abs(o.ak_y - y) < .1, (o.ak_y, y))
go("KEYS"); ok("clés choisies", all(k.select_control_point for fc in T.curves_for(o, "location") for k in fc.keyframe_points))
go("SPLIT", "scale"); o.ak_sx = 50; ok("échelle séparée", abs(o.ak_sx - 50) < .1 and abs(o.ak_sy - 100) < .1, (o.ak_sx, o.ak_sy)); go("RESET", "scale", 0); ok("réinitialise un axe", abs(o.ak_sx - 100) < .1)
ok("rotation 2D : une seule valeur, rien à séparer", not D.can(o, units.ROT))
o.ak_r = 45; go("RESET", units.ROT); ok("réinitialise la rotation", abs(o.ak_r) < .1)
bpy.ops.nemo_kit.layer_3d(); ok("rotation 3D séparable", D.can(o, units.ROT) and len(units.comps(o, "location")) == 3)
q = o; bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); o = bpy.context.object; q.select_set(True); bpy.context.view_layer.objects.active = o
go("SPLIT"); ok("tous les calques choisis", D.divided(o, "location") and D.divided(q, "location")); q.select_set(False); go("JOIN"); ok("un seul", not D.divided(o, "location") and D.divided(q, "location"))
for f, x, y in ((1, 50, 50), (12, 200, 250), (25, 350, 60)):
    sc.frame_set(f); go("WATCH") if f == 1 else None; o.ak_x = x; o.ak_y = y
traj.adopt(o); traj.smooth(o); traj.settle(o)
if traj.on(o):
    a = [(sc.frame_set(f), o.ak_x, o.ak_y)[1:] for f in range(1, 26)]; go("SPLIT"); b = [(sc.frame_set(f), o.ak_x, o.ak_y)[1:] for f in range(1, 26)]
    ok("trajectoire courbe gardée en séparant", not traj.on(o) and max(abs(u - v) for p, q in zip(a, b) for u, v in zip(p, q)) < 1, max(abs(u - v) for p, q in zip(a, b) for u, v in zip(p, q)))
else: print("traj non essayée")
print("FIN")
