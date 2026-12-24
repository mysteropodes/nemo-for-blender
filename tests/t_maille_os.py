"""Maillage et os d'une image, par les réglages du volet : contour, points, élargissement, chaîne d'os posée sur l'image pliée, os retiré, duplication, enregistrement, retour à l'image"""
import sys, os, math; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from mathutils import Vector
from bl_ext.user_default.nemo_kit import footage, maille_calque as mc, maille_outil as mo
C, ICI = bpy.context, os.path.dirname(os.path.abspath(__file__))
do = lambda k: bpy.ops.nemo_kit.maille(do=k)
def seul(o): [x.select_set(x == o) for x in list(C.view_layer.objects)]; C.view_layer.objects.active = o
def plie(o): C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()); me = e.to_mesh(); P = np.array([v.co[:2] for v in me.vertices]); e.to_mesh_clear(); return P
compo(640, 800); o = footage.add_image(C, ICI + "/maille/cactus.png"); seul(o); n0 = len(o.data.vertices)
ok("une image transparente se découpe", mc.able(o) and mo.layer(C) == o); do("TRACE"); n = len(o.data.vertices); ok("découpée", n > 60, n)
q = o.ak_maille; q.dedans = 0; a = len(o.data.vertices); q.dedans = 3; ok("points à l'intérieur", a < n < len(o.data.vertices), (a, n, len(o.data.vertices))); q.dedans = 2
q.detail = .9; ok("détail : plus de points", len(o.data.vertices) > n, len(o.data.vertices)); q.detail = .5; ok("retour au même maillage", len(o.data.vertices) == n, len(o.data.vertices))
w = np.ptp(plie(o), 0); q.large = .2; ok("élargir", (np.ptp(plie(o), 0) > w * 1.05).all(), (w, np.ptp(plie(o), 0))); q.large = 0; ok("sans élargir : revenu", np.allclose(np.ptp(plie(o), 0), w, atol=1e-5))
P = plie(o); lo, hi = P.min(0), P.max(0); m = (lo + hi) / 2; h = hi[1] - lo[1]; V = lambda x, y: Vector((m[0] + x, lo[1] + h * y, 0))
mo.typed(C, "CHAIN"); ok("premier clic : le départ", mo.add(C, o, V(0, .05)) is None and mc.armature(o) is None); b = mo.add(C, o, V(0, .5)); x = mc.armature(o); ok("deuxième clic : un os", b and len(x.pose.bones) == 1); c = mo.add(C, o, V(0, .95)); ok("le clic suivant prolonge", c.parent == x.pose.bones[0] and (c.head - x.pose.bones[0].tail).length < 1e-5)
ok("sans plier, rien ne bouge", np.allclose(plie(o), P, atol=1e-4), np.abs(plie(o) - P).max()); c = x.pose.bones[1]; c.rotation_euler.z = .7; c.keyframe_insert("rotation_euler", index=2, frame=sc.frame_current); Q = plie(o); d = np.linalg.norm(Q - P, axis=1); y = (P[:, 1] - lo[1]) / h; ok("plier le haut bouge le haut", d[y > .9].min() > .1 and d[y < .2].max() < .02, (d[y > .9].min(), d[y < .2].max()))
C.view_layer.update(); x.data.bones.active = c.bone; mo.state["next"] = True; t = c.tail.copy(); vu = x.matrix_local @ (t + (c.tail - c.head) * .4); e = mo.add(C, o, vu); C.view_layer.update(); x = mc.armature(o); bout = x.matrix_local @ e.tail; ok("os ajouté sur l'image pliée : son bout est sous la souris", (bout - vu).length < 1e-3, tuple(bout - vu))
K = len({f.data_path for f in __import__("bl_ext.user_default.nemo_kit.reperes", fromlist=["T"]).T().curves_of(x)}); ok("une clé par os", K == 3, K); milieu = x.pose.bones[1].name; x.data.bones.active = x.data.bones[milieu]; seul(o); mo.typed(C, "DROP"); x = mc.armature(o)
ok("os retiré : l'enfant passe au parent", len(x.pose.bones) == 2 and x.pose.bones[1].parent == x.pose.bones[0] and milieu not in o.vertex_groups); s = np.array([sum(g.weight for g in v.groups) for v in o.data.vertices]); ok("les poids font toujours 1", abs(s - 1).max() < 1e-4, (s.min(), s.max()))
mo.typed(C, "REST"); C.view_layer.update(); print("DIT", [b.rotation_euler.z for b in x.pose.bones]); ok("pose de repos", np.allclose(plie(o), P, atol=1e-4))
x.pose.bones[0].rotation_euler.z = .5; x.pose.bones[0].keyframe_insert("rotation_euler", index=2, frame=1); sc.frame_set(1); q.large = .1; e = np.abs(plie(o) - np.array([v.co[:2] for v in o.data.vertices])).max(); q.large = 0; ok("élargi, l'image suit toujours ses os", e > .3 and [g.name for g in o.vertex_groups] == [b.name for b in x.pose.bones], e)
fx = __import__("bl_ext.user_default.nemo_kit.fx", fromlist=["add"]); fx.add(C, o, "bright"); ok("un effet ajouté garde les os", mc.armature(o) == x and o.modifiers[0].name == mc.MOD, [m.name for m in o.modifiers]); r1 = plie(o); rendu("maille_os"); f = OUT + "/maille_os.blend"; bpy.ops.wm.save_as_mainfile(filepath=f, copy=True)
seul(o)
try:
    bpy.ops.nemo_kit.duplicate(); D = C.view_layer.objects.active; ok("copie : ses os à elle", D != o and mc.armature(D) not in (None, x), (D.name, mc.armature(D))); y = mc.armature(D); y.pose.bones[0].rotation_euler.z = -.5; y.pose.bones[0].keyframe_insert("rotation_euler", index=2, frame=1); sc.frame_set(1); ok("plier la copie laisse l'original", np.allclose(plie(o), r1, atol=1e-5) and np.abs(plie(D) - r1).max() > .1)
    seul(o); y.select_set(False); bpy.ops.nemo_kit.folder("EXEC_DEFAULT", do="NEW"); N = {q for q in bpy.data.objects}; bpy.ops.nemo_kit.duplicate(); N = [q for q in bpy.data.objects if q not in N]; I = [q for q in N if mc.PLAN in q]; X = [q for q in N if q.type == "ARMATURE"]
    ok("dossier copié : l'image copiée suit les os copiés", len(I) == 1 and len(X) == 1 and mc.armature(I[0]) == X[0], ([q.name for q in N], I and mc.armature(I[0])))
except AttributeError as e: ok("copie", False, e)
bpy.ops.wm.open_mainfile(filepath=f); o = next(q for q in bpy.data.objects if mc.PLAN in q); ok("rouvert pareil", np.allclose(plie(o), r1, atol=1e-5) and o.ak_maille.dedans == 2); seul(o); do("UNDO"); ok("image rendue", len(o.data.vertices) == n0 and mc.armature(o) is None and mc.PLAN not in o and not any(a.name.startswith("Os") for a in bpy.data.objects))
print("FIN")
