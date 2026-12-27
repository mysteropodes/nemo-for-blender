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

# ---- 9. la poignée d'un millième ne se prend pas, et un tracé retouché ou animé garde ses bouts
from types import SimpleNamespace as N
from bl_ext.user_default.nemo_kit import pen, physique_cles as PC, physique_notes as PN, cadence, pivot_place, workarea
compo(); x = pp.new_layer(C, None); droit = lambda P: [{"closed": False, "pts": [[Vector((*p, 0))] * 3 + [False] for p in P]}]; pp.write(x.data, droit(((-1.5, -.8), (0, .7), (1.2, .6)))); n = calque("RECT", "Suit"); follow_ops.attach(C, n, x, 0)
q = pp.read(x.data)[0]; ok("la poignée avancée d'un millième ne compte pas comme une poignée", [pp.drawn(q, i, h) for i in (0, 2) for h in q["pts"][i][1:3]] == [False] * 4, q["pts"][0])
q["pts"][0][2] = q["pts"][0][0].lerp(q["pts"][1][0], .02); ok("une poignée tirée à la main, si", pp.drawn(q, 0, q["pts"][0][2]))
def penche(): C.view_layer.update(); e = n.matrix_world.to_euler(); return max(abs(math.degrees(e.x)), abs(math.degrees(e.y)))
n[fx_pile.prop(follow.spec(n)[0], "pos")] = 0.; n.update_tag(); pp.write(x.data, droit(((-1.5, -.8), (0, .9), (1.2, .6)))); C.view_layer.update(); follow.settle(sc); ok("retouché, il présente toujours ses calques de face", penche() < 1, penche())
sc.frame_set(1); trace.key(x, 1); pp.write(x.data, droit(((-1.5, .8), (0, -.9), (1.2, .6)))); trace.key(x, 20); R = []
for f in (1, 7, 20): sc.frame_set(f); R.append(penche())
ok("animé aussi, à chaque image", max(R) < 1, R)

def ancien():
    del x.data[follow.ENDS]; sc.frame_set(1); pp.write(x.data, droit(((-1.5, -.8), (0, .9), (1.2, .6)))); C.view_layer.update(); return penche()
compo(); x = pp.new_layer(C, None); pp.write(x.data, droit(((-1.5, -.8), (0, .9), (1.2, .6)))); n = calque("RECT", "Suit"); follow_ops.attach(C, n, x, 0); follow_i = follow.spec(n)[0]; a = penche(); v = ancien(); m = calque("RECT", "Suit aussi"); R = [(a, v)]
for geste in (lambda: follow.settle(sc), lambda: fx.rebuild(n), lambda: [A.fx_edit(do="TOGGLE", i=follow_i) for _ in (T.pick(C, [n]), 0)], lambda: (n.update_tag(), sc.frame_set(5)), lambda: follow_ops.attach(C, m, x, 1), lambda: follow.settle(sc)): geste(); R.append((penche(), all((p.handle_right - p.co).length < 1e-9 for p in x.data.splines[0].bezier_points)))
ok("un tracé déjà suivi dans un vieux projet garde son image, un nouveau est de face", a < 1 and v > 80 and all(abs(p - v) < 1e-3 and q for p, q in R[1:]) and not x.data.get(follow.ENDS) and follow.spec(n), R)
y = pp.new_layer(C, None); pp.write(y.data, droit(((-1.5, -.8), (0, .9), (1.2, .6)))); follow_ops.attach(C, n, y, 0); ok("le même calque, mis sur un nouveau tracé, est de face", penche() < 1, penche())

# ---- 10. la chute, suite : modificateurs, rebonds, prolongement, note qui suit
def lache(pose, a=10):
    compo(); sc.frame_end = 49; o = calque("SOLID", "Balle"); o.scale = (.1, .1, 1); o.location.y = 1; pose(o); fc = lambda i: next(c for c in T.curves_for(o, "location") if c.array_index == i)
    lit = lambda: [(a_l_image(f), round(o.matrix_world.translation.x, 3))[1] for f in range(1, a + 1)]; av, c = lit(), cles(o, "location", 0); a_l_image(a); seul(o); A.physics(); return o, av, lit(), c
def boucle(o):
    for f, v in ((1, -1), (5, 0)): o.location.x = v; o.keyframe_insert("location", index=0, frame=f)
    next(c for c in T.curves_for(o, "location") if c.array_index == 0).modifiers.new("CYCLES")
def rebond(o):
    for f, v in ((1, -1), (20, 1)): o.location.x = v; o.keyframe_insert("location", index=0, frame=f)
    c = next(c for c in T.curves_for(o, "location") if c.array_index == 0); c.keyframe_points[0].interpolation = "BOUNCE"; c.keyframe_points[0].easing = "EASE_OUT"; c.extrapolation = "LINEAR"
for nom, pose in (("une boucle", boucle), ("un rebond", rebond)):
    o, av, ap, c0 = lache(pose); ok(f"avant la chute, {nom} se voit comme avant", max(abs(u - v) for u, v in zip(av, ap)) < 3e-3, (av, ap)); fin = next(c for c in T.curves_for(o, "location") if c.array_index == 0)
    ok("après sa dernière image, il ne bouge plus", abs(fin.evaluate(80) - fin.evaluate(50)) < 1e-6 and fin.extrapolation == "CONSTANT"); A.physics_role(do="CLEAR"); fin = next(c for c in T.curves_for(o, "location") if c.array_index == 0)
    ok("tout revient, modificateurs compris", cles(o, "location", 0) == c0 and len(fin.modifiers) == (nom == "une boucle"), cles(o, "location", 0))
o = lache(rebond)[0]; m = next(PN.notes(o)); from bl_ext.user_default.nemo_kit import anchor; a_l_image(1); o.rotation_euler.z = m["r"]; C.view_layer.update(); anchor.move(o, Vector((.5 / o.scale.x, 0, 0))); k = next(PN.notes(o)); ok("changer l'ancrage décale aussi les clés notées", abs(k["p"][0] - m["p"][0] - .5) < 1e-6 and all(abs(u[1] - v[1] - .5) < 1e-6 for p, q in zip(k["k"], m["k"]) if p["i"] == 0 and p["p"] == "location" for u, v in zip(p["k"], q["k"])))
T.move_keys([o], 5); k = next(PN.notes(o)); ok("déplacer le calque dans le temps aussi", (k["a"], [v[0] for v in k["k"][0]["k"]]) == (15, [6, 25]), k); cadence.set_fps(sc, (sc.render.fps / sc.render.fps_base) * 2); k = next(PN.notes(o)); ok("et changer la cadence", [v[0] for v in k["k"][0]["k"]] == [sc.frame_start + (v - sc.frame_start) * 2 for v in (6, 25)], k)

o = lache(rebond)[0]; m = next(PN.notes(o)); T.pick(C, [o]); from bl_ext.user_default.nemo_kit import anchor, remap
o.rotation_euler.z = math.pi / 2; C.view_layer.update(); coin = lambda: o.matrix_world @ Vector((o.data.vertices[0].co.x, o.data.vertices[0].co.y, 0)); a_l_image(1); compte = Vector((.4, .2, 0)); anchor.move(o, compte); k = next(PN.notes(o)); d_ = [k["p"][i] - m["p"][i] for i in (0, 1)]
ok("l'ancrage changé sur un calque que la chute a tourné : la note le compte à son angle à elle", all(abs(u - v * w) < 1e-4 for u, v, w in zip(d_, compte, o.scale)), (d_, list(o.scale)))
m = next(PN.notes(o)); z = T.span_of(o, sc)[0]; remap.stretch(C, [o], 2.0); k = next(PN.notes(o)); ok("étirer le calque étire les clés notées", [v[0] for v in k["k"][0]["k"]] == [round(z + (v[0] - z) * 2) for v in m["k"][0]["k"]], (k, z))
def droit_(o):
    for f, v in ((4, -1), (7, 0)): o.location.x = v; o.keyframe_insert("location", index=0, frame=f)
    c_ = next(c for c in T.curves_for(o, "location") if c.array_index == 0); c_.extrapolation = "LINEAR"
o, av, ap, _c = lache(droit_); ok("un calque qui arrive tout droit avant sa première clé aussi", max(abs(u - v) for u, v in zip(av, ap)) < 3e-3 and av[0] < av[1], (av, ap))

def apres_(o):
    for f, v in ((14, -1), (20, 0)): o.location.x = v; o.keyframe_insert("location", index=0, frame=f)
    c_ = next(c for c in T.curves_for(o, "location") if c.array_index == 0); c_.extrapolation = "LINEAR"
o, av, ap, _c = lache(apres_); ok("même si sa première clé vient après la chute", max(abs(u - v) for u, v in zip(av, ap)) < 3e-3 and av[0] < av[1], (av, ap))

for nom, bouge in (("rogner la compo sur son contenu", lambda o_: A.comps(do="CROP")), ("déplacer le calque et ses clés", lambda o_: bench.shift(o_, (-.4, .3)))):
    from bl_ext.user_default.nemo_kit import bench
    o = lache(rebond)[0]; k = calque("RECT", "Repère"); k.location = (1, .5, 0); a_l_image(1); T.pick(C, [o]); A.physics_role(do="CLEAR"); a_l_image(1); v = o.matrix_world.translation - k.matrix_world.translation
    o = lache(rebond)[0]; k = calque("RECT", "Repère"); k.location = (1, .5, 0); a_l_image(1); bouge(o); T.pick(C, [o]); A.physics_role(do="CLEAR"); a_l_image(1); w = o.matrix_world.translation - k.matrix_world.translation
    ok(f"{nom} puis enlever la chute : il est à sa place", (w - v - Vector((0, 0, 0) if "rogner" in nom else (-.4, .3, 0))).length < 1e-3, (v[:], w[:]))

# ---- 11. des liens qui se suivent en rond
compo(); a, b = calque("RECT", "A"), calque("RECT", "B")
for o_, u, v in ((a, 1, 10), (b, 5, 20)): o_.ak_duree, o_.ak_entree, o_.ak_sortie = True, u, v
seul(a); A.folder(do="NEW"); c = next(q for q in sc.collection.children_recursive if a in list(q.all_objects)); seul(b); A.time_link(mode="whole", src=c.name, folder=True); l = a.ak_tl_in; l.obj, l.edge, l.off, l.whole = b, "out", 3, True; r = [tlinks.sync(sc) for _ in range(5)]; e = tuple(T.span_of(a, sc)), tuple(T.span_of(b, sc)); [tlinks.sync(sc) for _ in range(5)]
ok("deux calques qui se suivent l'un l'autre ne s'en vont pas", e == (tuple(T.span_of(a, sc)), tuple(T.span_of(b, sc))) and e[0][0] < 60, (e, T.span_of(a, sc)))

# ---- 12. expressions : les outils du langage réécrits
compo(); a, b = calque("RECT", "A"), calque("RECT", "B"); EC.put(a, units.OPA, "Object.is = 5; Object.getOwnPropertyNames = 3; Function.prototype.apply = 1; 50"); r = EC.put(b, units.OPA, "clamp(time*100,0,50)"); ok("réécrits par un calque, ils servent encore aux autres", r is None, r)
