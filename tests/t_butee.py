"""La butée d'un os : l'allumer ne change rien, l'os s'arrête aux deux angles à l'image comme à la souris, la copie et le fichier rouvert la gardent"""
import sys, os, math; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from mathutils import Vector
from bl_ext.user_default.nemo_kit import finder, footage, maille_butee as B, maille_calque as mc, maille_outil as mo
C, ICI, N = bpy.context, os.path.dirname(os.path.abspath(__file__)), bpy.ops.nemo_kit
def seul(o): [x.select_set(x == o) for x in list(C.view_layer.objects)]; C.view_layer.objects.active = o
def plie(o): C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()); me = e.to_mesh(); P = np.array([v.co[:2] for v in me.vertices]); e.to_mesh_clear(); return P
compo(320, 400); o = footage.add_image(C, ICI + "/maille/cactus.png"); seul(o); N.maille(do="TRACE")
P = plie(o); lo, hi = P.min(0), P.max(0); V = lambda y: Vector(((lo[0] + hi[0]) / 2, lo[1] + (hi[1] - lo[1]) * y, 0))
mo.typed(C, "CHAIN"); ok("sans os, pas de butée", not N.bone_limit.poll()); mo.add(C, o, V(.05)); mo.add(C, o, V(.5)); mo.add(C, o, V(.9)); x = mc.armature(o); a, b = x.pose.bones
b.rotation_euler.z = math.radians(80); b.keyframe_insert("rotation_euler", index=2, frame=1); b.rotation_euler.z = math.radians(-20); b.keyframe_insert("rotation_euler", index=2, frame=11)
sc.frame_set(1); un = plie(o); sc.frame_set(11); deux = plie(o); x.data.bones.active = b.bone
r = N.bone_limit(); c = B.lue(b); sc.frame_set(1); ok("l'allumer ne change rien à ce que l'os fait déjà", r == {"FINISHED"} and c and np.allclose(plie(o), un, atol=1e-5) and abs(math.degrees(c.max_z) - 80) < .01 and abs(math.degrees(c.min_z) + 45) < .01, c and (c.min_z, c.max_z))
sc.frame_set(11); ok("toutes ses clés comprises", np.allclose(plie(o), deux, atol=1e-5))
c.min_z, c.max_z = math.radians(-10), math.radians(30); x.animation_data_clear(); tourne = lambda d: (setattr(b.rotation_euler, "z", math.radians(d)), plie(o))[1]
ok("au-delà du plus : l'os s'arrête", np.allclose(tourne(30), tourne(75), atol=1e-4) and not np.allclose(tourne(30), tourne(20), atol=1e-3)); ok("en deçà du moins aussi", np.allclose(tourne(-10), tourne(-90), atol=1e-4))
ok("à la souris, la valeur s'arrête aussi", abs(math.degrees(B.tient(b, 2)) - 30) < 1e-3 and B.tient(b, .1) == .1 and B.tient(a, 5) == 5)
seul(o); N.duplicate(); y = mc.armature(C.object); ok("la copie garde sa butée", y != x and B.lue(y.pose.bones[1]) is not None and abs(B.lue(y.pose.bones[1]).max_z - c.max_z) < 1e-6)
tourne(75); plein = plie(o); n = o.name; bpy.ops.wm.save_as_mainfile(filepath=OUT + "/butee.blend", copy=True); bpy.ops.wm.open_mainfile(filepath=OUT + "/butee.blend"); o = bpy.data.objects[n]; ok("rouvert pareil", np.allclose(plie(o), plein, atol=1e-5))
seul(o); x = mc.armature(o); b = x.pose.bones[1]; x.data.bones.active = b.bone; N.bone_limit(); ok("l'éteindre rend l'os libre", B.lue(b) is None and not np.allclose(plie(o), plein, atol=1e-3))
b.rotation_euler.z = 7; B.met(x, b); c = B.lue(b); ok("un os qui fait plus d'un tour : la plus large", abs(c.max_z - math.pi) < 1e-5 and abs(c.min_z + math.pi) < 1e-5); ok("la recherche la trouve", any(q[2] == "nemo_kit.bone_limit" for q in finder.CMDS))
