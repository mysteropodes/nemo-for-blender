"""Trajectoire réglée à la main, trait par trait : calcul, arc de l'intervalle, traits accrochés, annuler, intervalle coupé, dessin recopié."""
import sys, os, math; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, inbetween as I, pair_span as P, paint, ties, tween as W
compo(480, 270); sc.ak_2d = True
def neuf(n="D"):
    for q in [q for q in sc.objects if q.type == "GREASEPENCIL"]: bpy.data.objects.remove(q)
    o = paint.new_layer(bpy.context, n)
    for lay in o.data.layers:
        for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    bpy.context.view_layer.objects.active = o; o.select_set(True); return o
def pose(o, f, L, cyc=()):
    dr = o.data.layers[0].frames.new(f).drawing; dr.add_strokes([len(p) for p in L])
    for s, p in zip(dr.strokes, L):
        for q, v in zip(s.points, p): q.position = (v[0], v[1], 0); q.radius = .03; q.opacity = 1
    for i in cyc: dr.strokes[i].cyclic = True
    dr.tag_positions_changed(); return dr
fr = lambda o, f: next(q for q in o.data.layers[0].frames if q.frame_number == f).drawing
lit = lambda o, f: [np.array([p.position[:2] for p in s.points]) for s in fr(o, f).strokes]
def seg(a, b, n=20): t = np.linspace(0, 1, n)[:, None]; return np.array(a) * (1 - t) + np.array(b) * t
G = lambda o, k, e: {i: L[0] for i, L in P.Span(o, k, e).sheets[0].pairs.items()}
bas, haut = seg((-2, -1), (0, -1)), seg((-2, 1), (0, 1)); va = lambda q, x, y=0: q + (x, y)

M = lambda o, f: [q.mean(0) for q in lit(o, f)]; pas = lambda o, k, e: [f for f in range(k + 1, e)]; V = lambda *v: np.array(v, float)
def deux(): o = neuf(); pose(o, 1, [bas, haut]); pose(o, 13, [va(bas, 3), va(haut, 3)]); return o
def regle(o, k, e, new): s = P.Span(o, k, e); old = s.save(); s.bend({(0, i): v for i, v in new.items()}); fini = s.bent(old); P.apply([s], s); return s, fini
# un seul trait se courbe
o = deux(); s, fini = regle(o, 1, 13, {1: V((0, 2), (0, 2))}); c = [M(o, f) for f in pas(o, 1, 13)]
ok("réglé : le trait monte, l'autre reste droit", fini and max(m[1][1] for m in c) > 2.3 and max(abs(m[0][1] + 1) for m in c) < 1e-4, [m[1][1] for m in c])
ok("aux deux bouts, rien ne bouge", np.allclose(M(o, 1)[1], (-1, 1), atol=1e-4) and np.allclose(M(o, 13)[1], (2, 1), atol=1e-4))
s = P.Span(o, 1, 13); ok("relu tel quel", np.allclose(s.sheets[0].marks[3], [np.zeros((2, 2)), V((0, 2), (0, 2))]) and not s.changed(), s.sheets[0].marks[3])
ok("l'aperçu montre ce qui est calculé", all(np.allclose(a[2][:, :2], b, atol=1e-4) for a, b in zip(s.at(6)[0], lit(o, 6)))); ok("rien ne reste à refaire", W.check(o) == 0)
s, _f = regle(o, 1, 13, {1: V((0, 2), (0, -2))}); y = [M(o, f)[1][1] - 1 for f in pas(o, 1, 13)]; ok("deux poignées opposées : un S", max(y) > .3 and min(y) < -.3, y)
s = P.Span(o, 1, 13); old = s.save(); s.bend({(0, 1): np.zeros((2, 2))}); s.bent(old); ok("annuler rend la trajectoire", s.changed()); s.undo(); ok("et rien n'a changé", not s.changed() and abs(s.at(4)[0][1][2][:, 1].mean() - 1) > .2, s.at(4)[0][1][2][:, 1].mean())
s, _f = regle(o, 1, 13, {1: np.zeros((2, 2))}); ok("rendue : tout droit", max(abs(M(o, f)[1][1] - 1) for f in pas(o, 1, 13)) < 1e-4)
# l'arc de l'intervalle, et des poignées qui disent la même chose
o = deux(); W.apply([(o, 1, 13)], {"arc": .5}); un = M(o, 7)[1]; s = P.Span(o, 1, 13); g = s.sheets[0].grips(1, .5); s, _f = regle(o, 1, 13, {1: g}); ok("les poignées partent de l'arc de l'intervalle", np.allclose(M(o, 7)[1], un, atol=1e-4) and abs(un[1] - 1) > .5, (un, M(o, 7)[1]))
# une main accrochée au bras : elle suit le bras, ou s'en écarte si on la règle, elle
bras, main = seg((-3, 0), (0, 0), 40), seg((0, 0), (.4, .5), 12)
def membre(): o = neuf(); pose(o, 1, [bras, main]); pose(o, 13, [va(bas, 0) * 0 + seg((-1, 2), (2, 2)), va(main, 2, 2)]); return o
o = membre(); regle(o, 1, 13, {0: V((0, 2), (0, 2))}); d = [np.linalg.norm(lit(o, f)[0][-1] - lit(o, f)[1][0]) for f in pas(o, 1, 13)]; ok("bras réglé : la main reste accrochée", max(d) < .02, d)
o = membre(); regle(o, 1, 13, {0: V((0, 2), (0, 2)), 1: V((0, 2), (0, 2))}); d = [np.linalg.norm(lit(o, f)[0][-1] - lit(o, f)[1][0]) for f in pas(o, 1, 13)]; ok("les deux ensemble : toujours accrochés", max(d) < .02, d)
o = membre(); regle(o, 1, 13, {1: V((0, 2), (0, 2))}); d = [np.linalg.norm(lit(o, f)[0][-1] - lit(o, f)[1][0]) for f in pas(o, 1, 13)]; ok("la main seule : elle s'écarte de ce qu'on a demandé", 1.3 < max(d) < 1.7, d)
# un intermédiaire devient un dessin clé : chaque moitié garde son bout de trajectoire
o = deux(); regle(o, 1, 13, {1: V((0, 2), (0, -1))}); avant = {f: M(o, f)[1] for f in range(1, 14)}; W.promote(o, 6); W.check(o)
trace = np.array([avant[f] for f in sorted(avant)]); t = np.linspace(0, 1, 400); v = V((0, 2), (0, -1)); ligne = np.array([(-1 + 3 * u, 1) + 3 * (1 - u) ** 2 * u * v[0] + 3 * (1 - u) * u * u * v[1] for u in t])
loin = [np.linalg.norm(ligne - M(o, f)[1], axis=1).min() for f in range(1, 14)]; ok("coupé en deux : le trait reste sur sa trajectoire", max(loin) < .02 and len(W.spans(o)[0]) == 3, loin)
ok("les deux moitiés sont réglables", all(P.Span(o, k, e).sheets[0].marks[3][1].any() for k, e in ((1, 6), (6, 13))))
# retouché à la main à deux endroits d'un coup
o = deux(); regle(o, 1, 13, {1: V((0, 2), (0, 2))})
for f in (5, 9): fr(o, f).strokes[0].points[0].position = (-3 + f * .1, -1.3, 0); fr(o, f).tag_positions_changed()
W.check(o); ligne = np.array([(-1 + 3 * u, 1 + 6 * u * (1 - u)) for u in t]); loin = [np.linalg.norm(ligne - M(o, f)[1], axis=1).min() for f in range(1, 14)]; ok("deux retouches d'un coup : la trajectoire tient", max(loin) < .02 and len(W.spans(o)[0]) == 4, loin)
# un dessin recopié ne se promène pas
o = deux(); regle(o, 1, 13, {1: V((0, 2), (0, 2))}); anim2d.copy_key(o, 1, 13); W.check(o); ok("entre deux dessins pareils, rien ne bouge", all(np.allclose(M(o, f)[1], (-1, 1), atol=1e-4) for f in pas(o, 1, 13)), [M(o, f)[1] for f in pas(o, 1, 13)])
# enchaîné
o = deux(); pose(o, 25, [va(bas, 6), va(haut, 6)]); W.apply([(o, 1, 13), (o, 13, 25)], {"curve": W.FLOW}); s = P.Span(o, 1, 13); s.bend({(0, 1): V((0, 2), (0, 2))}); R = s.at(6)[0]; P.apply([s])
ok("enchaîné : même aperçu, même résultat", all(np.allclose(a[2][:, :2], b, atol=1e-3) for a, b in zip(R, lit(o, 6))) and M(o, 6)[1][1] > 1.8 and W.check(o) == 0, M(o, 6))
print("FIN")
