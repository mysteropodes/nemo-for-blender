"""Des poses qui suivent un os : le curseur se place d'après l'angle, exactement sur chaque pose, et revient ; l'os choisi, les pins, la rotation d'un calque ; lâcher, convertir en clés, rouvert"""
import sys, os, math; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from mathutils import Vector
from bl_ext.user_default.nemo_kit import finder, footage, maille_calque as mc, maille_outil as mo, poses_faites as F, poses_os as P, units
C, ICI, N, T = bpy.context, os.path.dirname(os.path.abspath(__file__)), bpy.ops.nemo_kit, units.T()
def seul(*L): [x.select_set(x in L) for x in list(C.view_layer.objects)]; C.view_layer.objects.active = L[0]
def monde(o): C.view_layer.update(); return round(o.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation.x, 3)
compo(480, 270); o = footage.add_image(C, ICI + "/maille/cactus.png"); seul(o); N.maille(do="TRACE"); mo.typed(C, "CHAIN"); C.view_layer.update(); lo, hi = Vector(o.bound_box[0]), Vector(o.bound_box[6])
for y in (.05, .5, .9): mo.add(C, o, Vector(((lo.x + hi.x) / 2, lo.y + (hi.y - lo.y) * y, 0)))
x = mc.armature(o); b = x.pose.bones[1]
def plie(d): b.rotation_euler.z = math.radians(d); x.update_tag()
for f, d in ((0, 0), (10, 30), (30, 90)): plie(d); b.keyframe_insert("rotation_euler", index=2, frame=f)
N.add_layer(kind="RECT", color=(1, 0, 0)); r = C.object; r.scale = (.1, .1, 1)
for f, v in ((0, 0), (10, 1), (30, -1)): r.location.x = v; r.keyframe_insert("location", frame=f)
N.add_layer(kind="RECT", color=(0, 1, 0)); t = C.object; t.scale = (.1, .1, 1)
seul(r); L = P._cibles(None, C); cle = next(k for k, n, _d in L if k.startswith("OS") and k.endswith(b.name)); ok("le calque à corriger ne se propose pas lui-même", not [k for k, _n, _d in L if k == f"ROT\n{r.name}\n"] and [k for k, _n, _d in L if k == f"ROT\n{t.name}\n"], [q[1] for q in L])
res = N.poses_os(cible=cle); h = C.object; ok("un seul geste : le curseur est fait, choisi, et suit l'os", res == {"FINISHED"} and P.suit(h) and h[F.KIND] == "SLIDER" and abs(h[P.DE]) < .1 and abs(abs(h[P.A]) - 90) < .1, (res, h.get(P.DE), h.get(P.A)))
V = []
for f in (0, 10, 30): sc.frame_set(f); V.append(monde(r))
ok("aux mêmes images, les mêmes poses", all(abs(u - v) < .005 for u, v in zip(V, (0, 1, -1))), V)
x.animation_data_clear(); V = [(plie(d), monde(r))[1] for d in (0, 15, 30, 60, 90, 30)]; ok("à la main : chaque pose à son angle, un mélange entre deux", all(abs(u - v) < .005 for u, v in zip(V, (0, .5, 1, 0, -1, 1))), V)
V = [(plie(d), monde(r))[1] for d in (140, -50, 390)]; ok("au-delà de la plage il s'arrête, un tour de plus ne change rien", all(abs(u - v) < .005 for u, v in zip(V, (-1, 0, 1))), V)
h[P.A] = h[P.A] / 2; h.update_tag(); ok("la plage se règle", abs((plie(45), monde(r))[1] + 1) < .005); h[P.A] = h[P.A] * 2; h.update_tag()
ok("pilotes sans Python", all(d.driver.is_simple_expression or d.driver.type != "SCRIPTED" for q in (h, r) for d in q.animation_data.drivers))
plie(30); v = monde(r); n, m = r.name, h.name; bpy.ops.wm.save_as_mainfile(filepath=OUT + "/poses_os.blend", copy=True)
seul(h); ok("lâcher : il reste où il est, et se tire à la main", N.poses_os_free() == {"FINISHED"} and not P.suit(h) and abs(monde(r) - v) < .005 and (setattr(h.location, "x", 1), monde(r))[1] == -1, monde(r))
kr = next(k for k, _n, _d in P._cibles(None, C) if k.startswith("ROT") and t.name in k); N.poses_os(cible=kr); h[P.DE], h[P.A] = 0, 90; h.update_tag(); t.rotation_euler.z = -math.radians(90); ok("la rotation d'un calque aussi", abs(monde(r) + 1) < .005, monde(r))
sc.frame_end = 20; t.rotation_euler.z = 0; t.keyframe_insert("rotation_euler", frame=0); t.rotation_euler.z = -math.radians(90); t.keyframe_insert("rotation_euler", frame=20); sc.frame_set(10); v = monde(r); seul(h); N.poses_free(do="BAKE"); sc.frame_set(10); ok("converti en clés : le même mouvement, sans curseur", abs(monde(r) - v) < .02 and m not in bpy.data.objects, (monde(r), v))
seul(t); t.animation_data_clear(); ok("sans clés, un refus clair", N.poses_os(cible=cle) == {"CANCELLED"}); ok("la recherche le trouve", any(q[2] == "nemo_kit.poses_os" for q in finder.CMDS))
bpy.ops.wm.open_mainfile(filepath=OUT + "/poses_os.blend"); r = bpy.data.objects[n]; x = next(q for q in bpy.data.objects if q.type == "ARMATURE"); b = x.pose.bones[1]; V = [(plie(d), monde(r))[1] for d in (0, 30, 90)]; ok("rouvert, il suit toujours", all(abs(u - v) < .005 for u, v in zip(V, (0, 1, -1))), V)
print("FIN")
