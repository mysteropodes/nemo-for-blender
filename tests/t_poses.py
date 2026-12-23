"""Manette et curseur de poses ; dépassement, rebond, anticipation, étirement, allègement"""
import sys, os, bpy, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import units, poses as Q, trace, bench
from mathutils import Vector
S = bpy.context.scene; O = bpy.ops.nemo_kit
def neuf(k="RECT", x=0, y=0, e=.1):
    O.add_layer("EXEC_DEFAULT", kind=k, color=(1, 1, 1)); o = bpy.context.object; o.scale = (e, e, 1); o.location = (x, y, 0); bpy.context.view_layer.update(); return o
def choisir(*L):
    for o in S.objects: o.select_set(o in L)
    bpy.context.view_layer.objects.active = L[0]
def monde(o): S.frame_set(S.frame_current); bpy.context.view_layer.update(); return [round(v, 3) for v in o.matrix_world.translation[:2]]
T = units.T()
def cles(o, p, i=0): return [(round(k.co.x), round(k.co.y, 3)) for fc in T.curves_for(o, p) if fc.array_index == i for k in fc.keyframe_points]
compo(800, 600); a, b = neuf(), neuf(x=1, e=.5); P = [(0, 0), (1, 0), (-2, .5), (0, 1), (0, -1)]
for f, (x, y) in enumerate(P): a.location.xy = (x, y); a.keyframe_insert("location", frame=f)
for f in range(5):
    d = b.data.splines[0].bezier_points[0]; w = (f == 1) * .6
    for q in (d.co, d.handle_left, d.handle_right): q.x += w
    trace.key(b, f)
    for q in (d.co, d.handle_left, d.handle_right): q.x -= w
choisir(a, b); O.poses(kind="JOY"); h = bpy.context.object
ok("manette : le manche est choisi, limité au cadre", h.get(Q.KIND) == "JOY" and h.constraints[0].type == "LIMIT_LOCATION")
r = []
for x, y in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (.5, .5), (-1, 1)): h.location.xy = (x, y); r.append(monde(a))
ok("manette : cinq poses et leurs mélanges", r == [[0, 0], [1, 0], [-2, .5], [0, 1], [0, -1], [.5, .5], [-2, 1.5]], r)
h.location.xy = (.5, 0); monde(a); v = b.data.splines[0].bezier_points[0].co.x; h.location.xy = (0, 0); monde(a); ok("manette : le tracé suit aussi", abs(v - b.data.splines[0].bezier_points[0].co.x - .3) < .001, v)
ok("pilotes sans Python", all(f.driver.is_simple_expression for w in (a, b.data) for f in w.animation_data.drivers))
h.location = (0, 0, 0); h.keyframe_insert("location", frame=0); h.location = (1, 0, 0); h.keyframe_insert("location", frame=20); S.frame_set(10); m10 = monde(a); im = rendu("j1", 10)
S.frame_end = 40; choisir(h); O.poses_free(do="BAKE"); S.frame_set(10); ok("convertir en clés : même mouvement, peu de clés, manette enlevée", max(abs(u - v) for u, v in zip(monde(a), m10)) < .004 and len(cles(a, "location")) <= 4 and not [o for o in S.objects if Q.KIND in o], (m10, cles(a, "location")))
compo(800, 600); a = neuf(); K0 = []
for f, x in ((0, 0), (10, 2), (20, 1)): a.location.x = x; a.rotation_euler.z = x; a.keyframe_insert("location", frame=f); a.keyframe_insert("rotation_euler", frame=f)
K0 = cles(a, "location"), cles(a, "rotation_euler", 2); choisir(a); O.poses(kind="SLIDER"); h = bpy.context.object; r = []
for x in (-1, -.5, 0, 1): h.location.x = x; r.append(monde(a)[0])
ok("curseur : trois crans", r == [0, 1, 2, 1], r); choisir(h); O.poses_free(do="KEYS"); ok("retrouver les poses : mêmes clés", (cles(a, "location"), cles(a, "rotation_euler", 2)) == K0, cles(a, "location"))
choisir(a); ok("manette sans assez de poses : refus clair", O.poses(kind="JOY") == {"CANCELLED"})
# aides de clés
def trajet(p0=(0, 0), p1=(2, 1), t=(10, 30)):
    compo(800, 600); S.frame_end = 100; o = neuf(); o.location.xy = p0; o.keyframe_insert("location", frame=t[0]); o.location.xy = p1; o.keyframe_insert("location", frame=t[1]); T.smooth([o], "BOTH", 33.33, 33.33); choisir(o); return o
def val(o, i=0): F = next(f for f in T.curves_for(o, "location") if f.array_index == i); return lambda x: F.evaluate(x)
q = S.ak_spring; o = trajet(); q.amount, q.swings, q.time = 10, 2, 15; O.spring(do="OVER"); v = val(o); K = cles(o, "location")
ok("dépassement : 10 % puis retour, arrêt à la bonne valeur", K == [(10, 0), (30, 2), (33, 2.2), (39, 1.91), (45, 2)], K)
Y = [v(x) for x in range(10, 60)]; ok("dépassement : monte sans à-coup, jamais plus que prévu", all(b >= a - 1e-4 for a, b in zip(Y[:23], Y[1:24])) and max(Y) < 2.205 and abs(v(60) - 2) < 1e-5, max(Y))
ok("vitesse continue à l'arrivée", abs((v(30) - v(29.9)) - (v(30.1) - v(30))) < .004, (v(30) - v(29.9), v(30.1) - v(30)))
o = trajet((0, 2), (0, -2), (0, 20)); q.bounce, q.hops = 50, 2; O.spring(do="BOUNCE"); v = val(o, 1); K = cles(o, "location", 1)
ok("rebond : hauteurs au quart, durées à la moitié", K == [(0, 2), (20, -2), (30, -1), (40, -2), (45, -1.75), (50, -2)], K); ok("rebond : chute en parabole, jamais sous le sol", abs(v(10) - 1) < .002 and min(v(x / 4) for x in range(0, 260)) > -2.001, v(10))
o = trajet(); q.wind, q.before = 10, 6; O.spring(do="WIND"); K = cles(o, "location"); ok("anticipation : recule avant de partir", K == [(4, 0), (10, -.2), (30, 2)], K)
o = trajet((0, 0), (4, 0), (0, 20)); q.stretch = 30; O.spring(do="STRETCH"); S.frame_set(10); m = o.scale[:2]; S.frame_set(30); ok("étirement : +30 % au plus vite, repos à la fin", abs(m[0] / .1 - 1.3) < .02 and abs(m[0] * m[1] - .01) < 3e-4 and abs(o.scale.x - .1) < 1e-4, (tuple(m), o.scale[:2]))
o = trajet(); F = [f for f in T.curves_for(o, "location")]; ref = {f.array_index: [f.evaluate(x) for x in range(10, 31)] for f in F}
for f in F[:2]:
    for x in range(10, 31): f.keyframe_points.insert(x, ref[f.array_index][x - 10])
T.curves_for(o, "location"); q.tol = .5; [setattr(k, "select_control_point", False) for f in F for k in f.keyframe_points]; O.spring(do="CLEAN"); v = val(o); K = cles(o, "location"); e = max(abs(v(x) - ref[0][x - 10]) for x in range(10, 31))
ok("alléger : 21 clés → peu, à moins d'un demi-pixel", len(K) <= 5 and e < .006, (len(K), round(e, 4)))
print("FIN")
