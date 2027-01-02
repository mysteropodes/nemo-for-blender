# Un calque attaché à un parent qui grandit : son rang dans la pile ne dépend pas de l'image où l'on est, et reste juste une fois le parent à sa taille
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import empile
compo(color=(0, 0, 0))
def pose(kind, color, s, x=0):
    bpy.ops.nemo_kit.add_layer(kind=kind, color=color); o = bpy.context.object; o.scale = (s, s, 1); o.location.x = x; return o
parent = pose("RECT", (0, 0, 1), 1); parent.scale = (1, 1, 1); milieu = pose("RECT", (0, 1, 0), .5); enfant = pose("RECT", (1, 0, 0), .2); dessus = pose("RECT", (1, 1, 1), .1)
bpy.context.view_layer.update(); enfant.parent = parent; enfant.matrix_parent_inverse = parent.matrix_world.inverted()
for f, v in ((0, .05), (10, .8), (16, 1)): parent.scale = (v, v, v); parent.keyframe_insert("scale", frame=f)
Z, P = [], []
for f in (0, 6, 20):
    sc.frame_set(f); empile.sync_stack(sc); Z.append(round(enfant.delta_location.z, 5)); P.append(rendu(f"pile_{f}", 20))
ok("le rang est le même, d'où qu'on vienne", len(set(Z)) == 1, Z)
ok("le calque du dessus reste dessus, l'enfant devant les autres", all(proche(p(240, 135), (255, 255, 255, 255)) and proche(p(240, 105), (255, 0, 0, 255)) and proche(p(240, 75), (0, 255, 0, 255)) for p in P), [(p(240, 135), p(240, 105)) for p in P])
for f, v in ((30, 1), (40, 0)): parent.scale = (v, v, v); parent.keyframe_insert("scale", frame=f)
sc.frame_set(45); empile.sync_stack(sc); ok("même quand le parent finit par disparaître", abs(enfant.delta_location.z - Z[0]) < 1e-4, (enfant.delta_location.z, Z[0]))
fin() if "fin" in globals() else None
