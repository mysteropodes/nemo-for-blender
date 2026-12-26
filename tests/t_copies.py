"""Copies en grille, ligne, cercle, tracé ; rangement ; traits entre calques ; nuls sur les points"""
import sys, os, bpy, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import units, fx, layers, connect as K
from mathutils import Vector
S = bpy.context.scene; O = bpy.ops.nemo_kit
def neuf(k="RECT", x=0, y=0, e=.1):
    O.add_layer("EXEC_DEFAULT", kind=k, color=(1, 1, 1)); o = bpy.context.object; o.scale = (e, e, 1); o.location = (x, y, 0); bpy.context.view_layer.update(); return o
def pos(L): bpy.context.view_layer.update(); return [tuple(round(v, 3) for v in o.matrix_world.translation[:2]) for o in L]
def choisir(*L):
    for o in S.objects: o.select_set(o in L)
    bpy.context.view_layer.objects.active = L[0]
compo(800, 600); q = S.ak_copies; o = neuf(); o.keyframe_insert("location", frame=5); o.location.y += 1; o.keyframe_insert("location", frame=15); S.frame_set(5)
q.mode, q.cols, q.rows, q.dx, q.dy, q.time = "GRID", 3, 2, 20, 10, 4; O.copies(); L = sorted(bpy.context.selected_objects, key=lambda o: (len(o.name), o.name)); T = units.T()
f0 = [[k.co.x for k in T.curves_for(x, "location")[0].keyframe_points] for x in L]
ok("grille : 6 calques indépendants, noms en suite", len(L) == 6 and len({x.data for x in L}) == 6 and [x.name for x in L] == ["Rectangle"] + [f"{'Rectangle'} {i}" for i in range(2, 7)], [x.name for x in L])
ok("grille : clés décalées de 4 images", f0 == [[5 + 4 * i, 15 + 4 * i] for i in range(6)], f0)
S.frame_set(100); P = pos(L); ok("grille : pas = 40 + 20 et 40 + 10 px, centrée sur le calque", P == [(-.6, 1.25), (0, 1.25), (.6, 1.25), (-.6, .75), (0, .75), (.6, .75)], P)
compo(800, 600); q = S.ak_copies; o = neuf(e=.1); q.mode, q.n, q.radius, q.turn, q.time, q.scale, q.opacity = "RING", 4, 200, True, 0, 50, 20; O.copies(); L = sorted(bpy.context.selected_objects, key=lambda o: o.name)
ok("cercle : quatre places", pos(L) == [(0, 2), (2, 0), (0, -2), (-2, 0)], pos(L)); ok("cercle : tournent, rétrécissent, s'effacent", [round(math.degrees(x.rotation_euler.z)) for x in L] == [0, -90, -180, -270] and [round(x.scale.x, 3) for x in L] == [.1, .083, .067, .05] and [round(x[units.OPA[2:-2]]) for x in L] == [100, 73, 47, 20], [x[units.OPA[2:-2]] for x in L])
compo(800, 600); q = S.ak_copies; r = neuf("RECT", e=.5); o = neuf("ELLIPSE"); q.mode, q.n, q.path, q.scale, q.opacity = "PATH", 8, r, 100, 100; O.copies(); L = bpy.context.selected_objects; P = pos(L)
ok("tracé : 8 places à distance égale sur le carré", len(L) == 8 and all(abs(max(abs(x), abs(y)) - 1) < .001 for x, y in P) and len(set(P)) == 8, P)
q.mode = "LINE"; q.gap = False; q.dx, q.dy = 50, 0; choisir(*L); O.lay_out(); P = sorted(pos(L)); ok("ranger en ligne, au centre près", all(abs(b[0] - a[0] - .5) < .002 and abs(b[1] - a[1]) < .002 for a, b in zip(P, P[1:])), P)
choisir(r); q.mode = "PATH"; ok("tracé sur soi-même refusé", O.copies() == {"CANCELLED"})
# traits
compo(800, 600); a, b, c = neuf(x=-2, y=-1), neuf(x=0, y=1.5), neuf(x=2, y=-1); choisir(a, b, c); O.connect(how="CHAIN"); l = bpy.context.object; l.ak_line_width = 10; l.ak_line_color = (1, 0, 0, 1); p = rendu("l1")
ok("trait à la suite, dessous", p(300, 325)[0] > 200 and p(300, 325)[1] < 40 and p(400, 200)[0] < 30 and p(400, 450)[1] > 200 and S.objects[l.name].ak_ordre > max(x.ak_ordre for x in (a, b, c)), (p(300, 325), p(400, 450)))
b.location = (0, -1, 0); b.keyframe_insert("location", frame=10); b.location = (0, 1.5, 0); b.keyframe_insert("location", frame=1); p = rendu("l2", 10); ok("le trait suit une clé, au rendu", p(300, 200)[0] > 200 and p(300, 325)[0] < 30, (p(300, 200), p(300, 325)))
d = bpy.context.evaluated_depsgraph_get(); ok("pilotes simples, sans Python", all(f.driver.is_simple_expression and f.driver.is_valid for f in l.data.animation_data.drivers))
choisir(l); O.unhook(); b.location.y = 3; b.animation_data_clear(); b.location.y = 3; ok("détaché : il ne suit plus", K.KEY not in l and rendu("l3", 10)(300, 200)[0] > 200)
compo(800, 600); a, b = neuf(x=-2, y=-1), neuf(x=2, y=1); choisir(a, b); O.connect(how="CHAIN", bend="X"); l = bpy.context.object; l.ak_line_width = 8; p = rendu("l4"); ok("courbe horizontale : part à plat, passe au milieu", p(230, 203)[0] > 150 and p(400, 300)[0] > 150 and p(300, 250)[0] < 30, (p(230, 203), p(400, 300), p(300, 250)))
compo(800, 600); L = [neuf(x=math.cos(i), y=math.sin(i)) for i in range(5)]; choisir(*L); O.connect(how="ALL"); ok("tous entre eux : 10 traits", len(bpy.context.object.data.splines) == 10)
# nuls sur les points
compo(800, 600); r = neuf(e=.5); r.rotation_euler.z = math.radians(90); r.location = (1, 0, 0); bpy.context.view_layer.update(); p0 = rendu("n0"); choisir(r); O.point_nulls(); N = bpy.context.selected_objects; p1 = rendu("n1")
pt = [(x, y) for x in range(0, 800, 13) for y in range(0, 600, 13)]; ok("quatre nuls, rien ne bouge", len(N) == 4 and max(abs(p0(*u)[0] - p1(*u)[0]) for u in pt) < 3)
n = max(N, key=lambda e: e.location.x + e.location.y); n.location += Vector((1, 1, 0)); p = rendu("n2"); ok("tirer un nul tire son point", p(660, 440)[0] > 200 and p(640, 500)[0] < 30 and p1(660, 440)[0] < 30, (p(660, 440), p(640, 500), pos([n])))
r.ak_line_on = True; r.ak_line_color = (1, 0, 0, 1); p = rendu("n3"); ok("le contour suit le point tiré", max(p(x, x - 200)[0] - p(x, x - 200)[1] for x in range(685, 712)) > 150, [p(x, x - 200)[:2] for x in range(685, 712, 5)])
choisir(r); O.unhook(); p = rendu("n4"); ok("détaché : la forme garde ce tracé", p(660, 440)[0] > 200 and not [m for m in r.modifiers if m.type == "HOOK"])
print("FIN")
