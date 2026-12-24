"""Physique 2D : chute exacte, empilement stable, rebond, pente, obstacle animé, clés allégées"""
import sys, os, bpy, math, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import units, cadres, physics as Y, exprs
S = bpy.context.scene; O = bpy.ops.nemo_kit; T = units.T()
def neuf(k="RECT", x=0, y=0, e=.2, c=(1, 1, 1)):
    O.add_layer("EXEC_DEFAULT", kind=k, color=c); o = bpy.context.object; o.scale = (e, e, 1); o.location = (x, y, 0); bpy.context.view_layer.update(); return o
def choisir(*L):
    for o in S.objects: o.select_set(o in L)
    bpy.context.view_layer.objects.active = L[0]
def ou(o, f): return exprs.matrix(o, f).translation
def tour(o, f): M = exprs.matrix(o, f); return math.degrees(math.atan2(M[1][0], M[0][0]))
def nbc(o): return sum(len(fc.keyframe_points) for p in ("location", units.ROT) for fc in T.curves_for(o, p))
def monde(fin=125): compo(800, 600); S.frame_end = fin; S.frame_set(0); return S.ak_physics
q = monde(); F = S.render.fps; q.bounce, q.friction = 0, 40; o = neuf("ELLIPSE", y=2.5, e=.1); choisir(o); O.physics()
z = [ou(o, f).y for f in (0, 5, 10)]; ok("chute libre : ½ g t²", all(abs(2.5 - 9.81 * (f / F) ** 2 / 2 - v) < .02 for f, v in zip((0, 5, 10), z)), z)
ok("posé sur le sol, au pixel", abs(ou(o, 125).y - (-3 + .2)) < .012 and nbc(o) <= 8, (ou(o, 125).y, nbc(o)))
q = monde(); q.bounce = 60; o = neuf("ELLIPSE", y=2, e=.1); choisir(o); O.physics(); H = [ou(o, f).y for f in range(126)]; bas = [f for f in range(1, 125) if H[f] < H[f - 1] and H[f] <= H[f + 1]]; h1 = max(H[bas[0]:bas[1]]); ok("rebond : remonte à e² de la hauteur", abs((h1 + 2.8) / 4.8 - .36) < .04 and min(H) > -2.86, ((h1 + 2.8) / 4.8, min(H), nbc(o)))
q = monde(150); q.bounce, q.friction = 0, 60; L = [neuf(x=.02 * (i % 2), y=-2 + 1.0 * i, e=.2) for i in range(5)]; choisir(*L); t = time.time(); O.physics(); P = [(round(ou(o, 150).x, 2), round(ou(o, 150).y, 2)) for o in L]
ok("pile de 5 carrés, droite et immobile", all(abs(y - (-2.6 + .8 * i)) < .03 and abs(x) < .06 for i, (x, y) in enumerate(P)) and all(abs(tour(o, 150)) < .5 for o in L) and max((ou(o, 150) - ou(o, 120)).length for o in L) < .01, (P, round(time.time() - t, 1)))
q = monde(100); q.bounce, q.friction, q.sides = 0, 80, False; r = neuf(y=-1, e=1); r.scale = (2, .1, 1); r.rotation_euler.z = math.radians(-20); bpy.context.view_layer.update(); choisir(r); O.physics_role(do="STILL"); o = neuf("ELLIPSE", x=-2, y=1.2, e=.15, c=(1, 0, 0)); choisir(o, r); O.physics(); a, b = ou(o, 40), ou(o, 60); d = math.hypot(b.x - a.x, b.y - a.y)
ok("roule sur la pente sans glisser", b.x > a.x + .5 and abs(math.remainder(math.radians(tour(o, 60) - tour(o, 40)) + d / .3, math.tau)) < .05 and r.animation_data is None, (d / .3, math.radians(tour(o, 60) - tour(o, 40)) % -math.tau))
q = monde(80); q.gravity = 0; q.bounce = 20; p = neuf(x=-3, e=.2); p.keyframe_insert("location", frame=0); p.location.x = 0; p.keyframe_insert("location", frame=30); choisir(p); O.physics_role(do="STILL"); o = neuf(x=-1, e=.15); choisir(o); O.physics(); ok("un obstacle animé pousse", ou(o, 80).x > .6 and abs(ou(o, 5).x + 1) < .01, ou(o, 80).x)
q = monde(120); q.gravity, q.bounce, q.friction, q.sides = 100, 25, 40, True; import random; random.seed(3)
L = [neuf(("RECT", "ELLIPSE")[i % 2], x=-3 + 1.1 * (i % 6), y=-1 + .95 * (i // 6), e=.12 + .08 * random.random(), c=(1, i / 24, 0)) for i in range(24)]
for o in L[::3]: o.rotation_euler.z = random.random()
choisir(*L); t = time.time(); O.physics(); t = time.time() - t
def cadre(o, f): M = exprs.matrix(o, f); return [M @ c for c in cadres.box(o)] if o.name.startswith("Rect") else [M.translation + units.Vector((x, y, 0)) * o.scale.x * 2 for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1))]
e = max(max(abs(p.x) - 4, -3 - p.y) for o in L for f in range(0, 121, 5) for p in cadre(o, f)); ok("24 calques : personne ne sort du cadre", e < .06, round(e, 3)); ok("24 calques : temps et nombre de clés", t < 30 and sum(map(nbc, L)) < 24 * 60, (round(t, 1), sum(map(nbc, L))))
rendu("tas", 120); rendu("tas0", 0); a = [tuple(ou(o, 120)) for o in L]; S.frame_set(0); O.physics(); ok("relancée : même départ, même arrivée", max(math.dist(u, ou(o, 120)) for u, o in zip(a, L)) < .02)
O.physics_role(do="CLEAR"); ok("enlever : tout revient en place, sans clé", abs(L[0].location.x + 3) < 1e-4 and nbc(L[0]) == 0)
q = monde(60); m = neuf(x=1, y=1, e=.1); m.rotation_euler.z = .5; bpy.context.view_layer.update(); o = neuf(x=0, y=1, e=.2); mw = o.matrix_world.copy(); o.parent = m; o.matrix_world = mw; bpy.context.view_layer.update(); choisir(o); O.physics(); ok("calque parenté : tombe droit quand même", abs(ou(o, 60).y + 2.6) < .03 and abs(ou(o, 60).x) < .02 and abs(tour(o, 60)) < 1, (tuple(ou(o, 60)), tour(o, 60)))
print("FIN")
