"""Défauts trouvés en relisant la 0.8.5, partie 2 : traits laissés seuls, dessins liés, calques liés, physique, expressions, tracés"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import math
import numpy as np
from mathutils import Vector
from bl_ext.user_default.nemo_kit import bucket, expr_commandes as EC, exprs, follow, follow_ops, fx, fx_pile, liens, paint, pair_span, pen_points as pp, tlinks, trace, traits_calque, units
T = units.T(); A = bpy.ops.nemo_kit; D = bpy.data; C = bpy.context
def calque(kind, nom, **k): A.add_layer(kind=kind, **k); o = C.object; o.name = nom; C.view_layer.update(); return o
def seul(*L): T.pick(C, list(L)); C.view_layer.update()
def a_l_image(f): sc.frame_set(f); C.view_layer.update()
def cles(o, p, i): return [[*(round(v, 3) for v in (*k.co, *k.handle_left, *k.handle_right)), k.interpolation] for fc in T.curves_for(o, p) if fc.array_index == i for k in fc.keyframe_points]
def dessin(o, f): return bucket.shown(o.data.layers[0], f)
def trait(d, pts):
    d.add_strokes([len(pts)]); s = d.strokes[-1]
    for p, q in zip(s.points, pts): p.position = (*q, 0); p.radius = .02; p.opacity = 1

# ---- 1. laisser tous les traits seuls, dans un intervalle
compo(); sc.ak_2d = True
def deux(n):
    o = paint.new_layer(C, "P"); C.view_layer.objects.active = o; o.data.layers[0].frames.new(10)
    for f, dx in ((0, 0), (10, 1)):
        for j in range(n): trait(dessin(o, f), [(i * .2 + dx, .1 * math.sin(i) + j) for i in range(8)])
    return o
for n in (1, 2, 3):
    s = pair_span.Span(deux(n), 0, 10); h = s.sheets[0]; avant = len(h.pairs); s.act(lambda: [h.free(0, i, -1) for i in range(n)]); ok(f"{n} trait(s) laissé(s) seul(s) : plus aucune paire, sans erreur", (avant, len(h.pairs)) == (n, 0), (avant, len(h.pairs)))

# ---- 2. envoyer les traits d'un dessin lié
def envoi(partout):
    a = paint.new_layer(C, "Lié"); d = dessin(a, 0); trait(d, [(0, 0), (1, 0)]); trait(d, [(0, 1), (1, 1), (2, 1)]); d.strokes[1].material_index = 1; liens.put(a, 0, 10); liens.put(a, 0, 20)
    C.view_layer.objects.active = a; a_l_image(0); T0 = set(sc.objects); A.traits_calque(to="NOUVEAU", what="LINES", every=partout); b = next(iter(set(sc.objects) - T0))
    return [[len(dessin(q, f).strokes) if dessin(q, f) else 0 for f in (0, 10, 20)] for q in (a, b)]
r = envoi(False); ok("ce dessin seul : ses copies liées gardent leurs traits", r == [[1, 2, 2], [1, 0, 0]], r)
r = envoi(True); ok("tous les dessins : aucun trait perdu", r == [[1, 1, 1], [1, 1, 1]], r); sc.ak_2d = False

# ---- 3. un calque rangé dans le dossier qu'il suit
compo(); a = calque("RECT", "A"); a.ak_duree, a.ak_entree, a.ak_sortie = True, 20, 40; seul(a); A.folder(do="NEW"); c = next(q for q in sc.collection.children_recursive if a in list(q.all_objects))
b = calque("RECT", "B"); b.ak_duree, b.ak_entree, b.ak_sortie = True, 5, 10; seul(b); A.time_link(mode="whole", src=c.name, folder=True); tlinks.sync(sc); A.folder(do="INTO", name=c.name); r = [tlinks.sync(sc) for _ in range(4)]
ok("rangé dans son propre modèle : il ne se pousse plus lui-même", b in list(c.all_objects) and not any(r) and tuple(T.span_of(b, sc)) == (5, 10), (r, T.span_of(b, sc)))

# ---- 4. la physique garde les clés d'avant
compo(); sc.frame_end = 49; o = calque("SOLID", "Balle"); o.scale = (.1, .1, 1)
for f, x in ((1, -1), (20, 1), (40, 2)): o.location = (x, 1, 0); o.keyframe_insert("location", frame=f)
avant = [cles(o, "location", i) for i in (0, 1)]; a_l_image(10); ici = o.matrix_world.translation.copy(); a_l_image(15); la = o.matrix_world.translation.copy()
seul(o); A.physics(); P = {}
for f in (10, 15, 40): a_l_image(f); P[f] = o.matrix_world.translation.copy()
ok("avant la chute, le calque bouge comme avant", (P[10] - ici).length < 2e-3 and (P[15] - la).length < 2e-3, (P, ici, la)); ok("puis il tombe", P[40].y < .5, P[40])
a_l_image(30); A.physics(); A.physics_role(do="CLEAR"); ok("enlever deux chutes de suite rend toutes les clés", [cles(o, "location", i) for i in (0, 1)] == avant, [cles(o, "location", i) for i in (0, 1)])

# ---- 5. convertir l'expression de rotation d'un calque en 3D
compo(); o = calque("SOLID", "V"); o["ak_3d"] = True
for f, r in ((1, (0, 0, 0)), (20, (1, .5, 0))): o.rotation_euler = r; o.keyframe_insert("rotation_euler", frame=f)
EC.put(o, units.ROT, "time*90"); a_l_image(10); v = o.matrix_world.to_euler(); EC.freeze(o, units.ROT); a_l_image(1); a_l_image(10); w = o.matrix_world.to_euler()
ok("les clés des deux autres axes restent", max(abs(x - y) for x, y in zip(v, w)) < 1e-3 and abs(v.x) > .3, (v, w))

# ---- 6. adoucissement d'un masque et changement d'ancrage
o = pp.new_layer(C, None); pp.write(o.data, [{"closed": True, "pts": [[Vector((x, y, 0))] * 3 + [False] for x, y in ((-1, -.2), (1, -.2), (1, .2), (-1, .2))]}]); q = pp.read(o.data); q[0]["plume"] = [.02, 0, .02, 0]; pp.write(o.data, q); trace.key(o, 1); seul(o); A.anchor(spot="TL")
r = [p[7:] for p in trace.poses(o)["1"][0][1:]]; ok("l'adoucissement ne bouge pas avec l'ancrage", r == [[.02], [], [.02], []], r)

# ---- 7. un calque au bout d'un tracé à segments droits
compo(); x = pp.new_layer(C, None); pp.write(x.data, [{"closed": False, "pts": [[Vector((*p, 0))] * 3 + [False] for p in ((-1.5, -.8), (0, .7), (1.2, .6))]}]); n = calque("RECT", "Suit"); R = []
for ou, pos in ((0, 0), (1, 0), (2, 0), (2, 50), (2, 99.9), (2, 100)):
    follow_ops.attach(C, n, x, ou); i = follow.spec(n)[0]; n[fx_pile.prop(i, "pos")] = float(pos); fx.rebuild(n); n.update_tag(); C.view_layer.update(); e = n.matrix_world.to_euler(); R.append((ou, pos, *(round(math.degrees(v)) for v in e)))
ok("il reste face à la caméra, début et fin compris", all(abs(q[2]) < 1 and abs(q[3]) < 1 for q in R), R); ok("et tourné dans le sens du tracé", [R[k][4] for k in (0, 1, 3)] == [-135, -5, 45], R)

# ---- 8. expressions : division par zéro, noms du langage réécrits
compo(); a, b, c = (calque("RECT", n) for n in "ABC"); ok("une valeur infinie est refusée, et dite", EC.put(a, units.ROT, "100/time") is not None and math.isfinite(a.rotation_euler.z), a.rotation_euler.z)
ok("« clamp = 3 » marche chez lui", EC.put(a, units.OPA, "clamp = 3; clamp") is None); r = EC.put(b, units.OPA, "clamp(time*100,0,50)"); ok("sans casser « clamp » chez les autres", r is None, r)
EC.put(a, units.OPA, "essai = 7; essai"); r = EC.put(b, units.OPA, "typeof essai == 'undefined' ? 1 : 2"); ok("un nom inventé ne passe pas d'un calque à l'autre", r is None and abs(exprs.post(b, units.OPA, 0) - 1) < 1e-6, (r, exprs.post(b, units.OPA, 0)))
EC.put(c, units.ROT, "k = 4; time*0+k"); EC.put(b, units.ROT, 'k = 10; var v = thisComp.layer("C").rotation; k + v'); r = math.degrees(exprs.post(b, units.ROT, 5)[2]); ok("une expression qui en lit une autre garde ses noms", abs(abs(r) - 14) < 1e-3, r)
