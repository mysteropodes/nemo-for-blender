"""Grille du point d'ancrage et réinitialisation"""
import sys, os, bpy; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
import numpy as np
from mathutils import Vector
from bl_ext.user_default.nemo_kit import pivot, units, cadres, trace, rig, precomp, pen
ops = bpy.ops.nemo_kit
def seul(o):
    for x in bpy.context.scene.objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o
def faire(k): ops.add_layer("EXEC_DEFAULT", kind=k); return bpy.context.object
def ecran(o):
    bpy.context.view_layer.update(); m = o.matrix_world; return np.array([list(m @ v)[:2] for v in cadres.box(o)])
compo(1920, 1080); S = bpy.context.scene
for k in ("RECT", "TEXT", "SOLID"):
    o = faire(k); seul(o); o.ak_x, o.ak_y, o.ak_r, o.ak_scale_free = 700, 300, 30, True; o.ak_sx, o.ak_sy = 150, 60
    for p in ("TL", "BR", "MC", "BC"):
        a = ecran(o); ops.anchor("EXEC_DEFAULT", spot=p); b = ecran(o)
        ok(f"{k} {p} : le calque ne bouge pas, l'ancrage y est", np.abs(a - b).max() < 2e-3 and pivot.nearest(o) == p, (np.abs(a - b).max(), pivot.nearest(o)))
o = faire("RECT"); seul(o)
for f, x in ((1, 200), (30, 1500)):
    S.frame_set(f); o.ak_x = x; o.keyframe_insert("location", frame=f)
A = []
for f in (1, 11, 30): S.frame_set(f); A.append(ecran(o))
ops.anchor("EXEC_DEFAULT", spot="TL")
B = []
for f in (1, 11, 30): S.frame_set(f); B.append(ecran(o))
ok("position animee : toute la trajectoire reste", max(np.abs(a - b).max() for a, b in zip(A, B)) < 2e-3, [np.abs(a - b).max() for a, b in zip(A, B)])
p = faire("RECT"); e = faire("ELLIPSE"); e.parent = p; seul(p); a = ecran(e); ops.anchor("EXEC_DEFAULT", spot="TR"); ok("un enfant ne bouge pas", np.abs(a - ecran(e)).max() < 2e-3)
seul(p); a = ecran(p); ax = p.ak_ax; p.ak_ax = ax + 50; ok("champ X : le calque recule de 50 px, comme After", abs((ecran(p) - a)[0][0] * 100 + 50) < .3 and abs(p.ak_ax - ax - 50) < .1, ((ecran(p) - a)[0], p.ak_ax))
r = faire("RECT"); seul(r)
for f, d in ((1, 0), (20, 1)):
    S.frame_set(f); P = pen.read(r.data); P[0]["pts"][0][0].x += d; pen.write(r.data, P); trace.key(r, f)
S.frame_set(10); a = ecran(r); ops.anchor("EXEC_DEFAULT", spot="BL"); S.frame_set(9); S.frame_set(10); ok("trace anime : ses cles suivent", np.abs(a - ecran(r)).max() < 5e-3, np.abs(a - ecran(r)).max())
v = faire("RECT"); seul(v)
for y in (.5, 0, -.5): rig.add_pin(bpy.context, v, 0, y)
L = rig.pins(v); L[2].location.x += .6; L[2].keyframe_insert("location", frame=S.frame_current); bpy.context.view_layer.update()
def pli(o): d = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = o.matrix_world; return np.array([list(m @ Vector(c))[:2] for c in d.bound_box])
rig.build(v); S.frame_set(S.frame_current); a = pli(v); ops.anchor("EXEC_DEFAULT", spot="TC"); S.frame_set(S.frame_current); ok("calque plie par des pins : l'image ne change pas", np.abs(a - pli(v)).max() < 5e-3, np.abs(a - pli(v)).max())
# réinitialiser
o = faire("RECT"); seul(o); ops.anchor("EXEC_DEFAULT", spot="TL"); o.ak_x, o.ak_y, o.ak_r, o.ak_opacity = 100, 200, 45, 30; o.ak_sx = 220; ops.reset_transform("EXEC_DEFAULT")
ok("reinitialiser : tout revient", [round(v, 2) for v in (o.ak_x, o.ak_y, o.ak_r, o.ak_opacity, o.ak_sx, o.ak_sy)] == [960, 540, 0, 100, 100, 100] and pivot.nearest(o) == "MC", (o.ak_x, o.ak_y, o.ak_r, o.ak_opacity, o.ak_sx, o.ak_sy, pivot.nearest(o)))
S.frame_set(1); o.ak_x = 300; o.keyframe_insert("location", frame=1); S.frame_set(20); o.ak_x = 900; o.keyframe_insert("location", frame=20); S.frame_set(10); S.tool_settings.use_keyframe_insert_auto = True; ops.reset_transform("EXEC_DEFAULT"); S.frame_set(1); x1 = o.ak_x; S.frame_set(10)
ok("propriete animee : une cle ici, les autres restent", round(x1) == 300 and round(o.ak_x) == 960, (x1, o.ak_x))
t = faire("TEXT"); seul(t); x = t.data.offset_x; ops.anchor("EXEC_DEFAULT", spot="MC"); ops.reset_transform("EXEC_DEFAULT"); ok("texte : ancrage sur sa ligne de base", abs(t.data.offset_x) < 1e-4 and abs(t.data.offset_y) < 1e-4)
c1, c2 = faire("RECT"), faire("ELLIPSE"); c2.ak_x = 1300
for x in S.objects: x.select_set(x in (c1, c2))
ops.folder("EXEC_DEFAULT", do="NEW"); k = next(o for o in S.objects if "ak_ctl" in o); seul(k); a = ecran(c2); ops.anchor("EXEC_DEFAULT", spot="TL"); ok("dossier : ses calques ne bougent pas", np.abs(a - ecran(c2)).max() < 2e-3 and pivot.nearest(k) == "TL", pivot.nearest(k))
k.ak_r = 40; ops.reset_transform("EXEC_DEFAULT"); ok("dossier reinitialise", abs(k.ak_r) < 1e-3 and pivot.nearest(k) == "MC")
g = bpy.data.objects.new("D", bpy.data.grease_pencils.new("D")) if hasattr(bpy.data, "grease_pencils") else None
print("FIN")
