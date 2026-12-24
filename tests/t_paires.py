"""Paires de traits choisies à la main : marques de chaque côté, groupes, sens, anciens projets, annuler, trait coupé en deux."""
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
def trois():
    o = neuf(); pose(o, 1, [bas, haut]); pose(o, 9, [va(bas, 2), va(haut, 2)]); pose(o, 17, [va(bas, 4), va(haut, 4)]); return o
# une correction par intervalle, sur un dessin commun
o = trois(); ok("sans correction : chacun le sien", G(o, 1, 9) == {0: 0, 1: 1} == G(o, 9, 17))
s = P.Span(o, 1, 9); s.act(lambda: s.sheets[0].join([0], [1])); ok("bas devient haut, et l'autre suit", s.sheets[0].pairs == {0: [1], 1: [0]}, s.sheets[0].pairs)
ok("rien n'est écrit avant la fin", fr(o, 1).attributes.get(ties.LINK) is None and s.changed())
n = P.apply([s]); ok("appliqué : intermédiaires croisés", n == 1 and lit(o, 8)[0][:, 1].mean() > .5 and lit(o, 8)[1][:, 1].mean() < -.5, [q[:, 1].mean() for q in lit(o, 8)])
z = P.Span(o, 9, 17); z.act(lambda: z.sheets[0].join([1], [0])); P.apply([z])
ok("deux intervalles de suite : chacun garde sa correction", G(o, 1, 9) == {0: 1, 1: 0} == G(o, 9, 17), (G(o, 1, 9), G(o, 9, 17)))
z = P.Span(o, 9, 17); z.act(lambda: z.sheets[0].free(0, 0, -1)); P.apply([z])
ok("laissé seul ensuite : l'intervalle d'avant ne bouge pas", G(o, 1, 9) == {0: 1, 1: 0} and 0 not in G(o, 9, 17), (G(o, 1, 9), G(o, 9, 17)))
z = P.Span(o, 9, 17); z.act(lambda: [z.sheets[0].free(0, i) for i in (0, 1)]); P.apply([z]); ok("rendu au calcul", G(o, 9, 17) == {0: 0, 1: 1}, G(o, 9, 17))
W.check(o); ok("rien ne reste à refaire", W.check(o) == 0)
# un ancien projet : la même marque des deux côtés
o = trois()
for f, v in ((1, (1, 2)), (9, (2, 1)), (17, (1, 2))):
    a = fr(o, f).attributes.new(ties.LINK, "INT", "CURVE"); a.data.foreach_set("value", np.array(v, np.int32))
ok("ancien projet : lu comme avant", G(o, 1, 9) == {0: 1, 1: 0} == G(o, 9, 17), (G(o, 1, 9), G(o, 9, 17)))
z = P.Span(o, 9, 17); z.act(lambda: z.sheets[0].join([0], [0])); P.apply([z])
ok("puis corrigé d'un côté : l'autre garde sa paire", G(o, 1, 9) == {0: 1, 1: 0} and G(o, 9, 17) == {0: 0, 1: 1}, (G(o, 1, 9), G(o, 9, 17)))
# un groupe : trois moustaches d'un côté du nez à l'autre
M = [seg((-3, y), (-2, y * 1.4)) for y in (-.4, 0, .4)]; Q = [q * (-1, 1) for q in M]; tete = seg((-3, 2), (3, 2.2))
o = neuf(); pose(o, 1, [tete, *M, *Q]); pose(o, 9, [tete, *M, *Q]); s = P.Span(o, 1, 9)
n = s.act(lambda: s.sheets[0].join([1, 2, 3], [4, 5, 6])); p = {i: s.sheets[0].pairs[i][0] for i in (1, 2, 3)}
ok("un groupe devient un autre groupe, dans l'ordre", n == 3 and p == {1: 4, 2: 5, 3: 6}, p); ok("les autres restent justes", s.sheets[0].pairs[0] == [0], s.sheets[0].pairs)
s.undo(); ok("annuler", {i: L[0] for i, L in s.sheets[0].pairs.items()} == {i: i for i in range(7)} and not s.changed(), s.sheets[0].pairs); s.undo(False); ok("rétablir", s.sheets[0].pairs[1] == [4] and s.changed())
n = s.act(lambda: s.sheets[0].join([1, 2, 3], [5])); ok("trois traits pour un seul : une paire", n == 1 and s.sheets[0].mates(1, 5)[0] in (1, 2, 3) and len(s.sheets[0].mates(1, 5)) == 1, s.sheets[0].pairs)
# des formes sans rien en commun, mais demandées ensemble
o = neuf(); a = np.linspace(0, 2 * math.pi, 40, endpoint=False); rond = np.column_stack([np.cos(a), np.sin(a)]); pose(o, 1, [rond * .4 + (-3, 0), seg((0, 0), (4, 3))], cyc=(0,)); pose(o, 9, [seg((3, -2), (3.4, 2)), seg((-4, 0), (-3.9, .1))])
s = P.Span(o, 1, 9); n = s.act(lambda: s.sheets[0].join([0, 1], [0, 1])); ok("traits très différents : appariés quand même", n == 2 and len(s.sheets[0].pairs) == 2, s.sheets[0].pairs)
# le sens
o = neuf(); pose(o, 1, [bas, haut]); pose(o, 9, [va(bas, 2), va(haut, 2)]); s = P.Span(o, 1, 9); s.act(lambda: s.sheets[0].flip(0)); P.apply([s]); L = lit(o, 5)
ok("sens inversé : le trait tourne", s.sheets[0].back[0] and np.ptp(L[0][:, 0]) < 1.2 < np.ptp(L[1][:, 0]), [np.ptp(q, 0) for q in L])
s = P.Span(o, 1, 9); s.act(lambda: s.sheets[0].flip(0)); P.apply([s]); ok("remis à l'endroit", np.ptp(lit(o, 5)[0][:, 0]) > 1.9 and not s.sheets[0].back[0])
o = neuf(); oeil = rond * (.8, .4); pose(o, 1, [oeil], cyc=(0,)); pose(o, 9, [oeil + (2, 0)], cyc=(0,)); s = P.Span(o, 1, 9); s.act(lambda: s.sheets[0].flip(0)); ok("une boucle s'inverse aussi", s.sheets[0].back[0], s.sheets[0].back); P.apply([s]); ok("et arrive au bon endroit", np.isfinite(lit(o, 8)[0]).all() and abs(lit(o, 8)[0].mean(0) - (2, 0)).max() < .1, lit(o, 8)[0].mean(0))
# un trait seul à l'arrivée, un trait coupé en deux, et l'aperçu
o = trois(); s = P.Span(o, 1, 9); s.act(lambda: s.sheets[0].free(1, 1, -1)); ok("seul à l'arrivée", s.sheets[0].singles(1) == [1], s.sheets[0].pairs)
R = s.at(5)[0]; ok("aperçu : chaque trait sait d'où il vient", {(i, j) for i, j, *_ in R} >= {(None, 1)} and len(R) == len(s.sheets[0].todo[0]) + len(s.sheets[0].todo[1]), [q[:2] for q in R])
P.apply([s]); ok("l'aperçu montre ce qui sera calculé", all(np.allclose(a[2][:, :2], b, atol=1e-4) for a, b in zip(R, lit(o, 5))))
o = neuf(); pose(o, 1, [seg((-3, 0), (3, 0), 60)]); pose(o, 9, [seg((-3, 0), (-.2, 0), 30), seg((.2, 0), (3, 0), 30)]); s = P.Span(o, 1, 9); ok("un trait coupé en deux a deux pendants", sorted(s.sheets[0].pairs.get(0, [])) == [0, 1], s.sheets[0].pairs)
# les paires à vérifier
o = neuf(); pose(o, 1, [tete, *M]); pose(o, 9, [tete, *M]); ok("tout est net : rien à vérifier", P.Span(o, 1, 9).sheets[0].doubts() == [])
o = neuf(); pose(o, 1, [tete, seg((-3, 0), (-2, 0))]); pose(o, 9, [tete, seg((-3, .5), (-2, .7)), seg((-3, -.5), (-2, -.72))]); s = P.Span(o, 1, 9); ok("un trait, deux pendants possibles : signalé", s.sheets[0].doubts() == [1], (s.sheets[0].doubt, s.sheets[0].pairs))
s.act(lambda: s.sheets[0].join([1], [2])); ok("choisi à la main : plus signalé", s.sheets[0].doubts() == [] and s.sheets[0].pairs[1] == [2])
# intervalle enchaîné
o = trois(); W.apply([(o, 1, 9), (o, 9, 17)], {"curve": W.FLOW}); s = P.Span(o, 1, 9); s.act(lambda: s.sheets[0].join([0], [1])); R = s.at(5)[0]; P.apply([s])
ok("enchaîné : même aperçu, même résultat", all(np.allclose(a[2][:, :2], b, atol=1e-3) for a, b in zip(R, lit(o, 5))) and W.check(o) == 0, [abs(a[2][:, :2] - b).max() for a, b in zip(R, lit(o, 5))])
# l'aperçu va et vient
from bl_ext.user_default.nemo_kit import pairs_tool as PT
h, L = (0.0, 1, PT.WAIT), []
for _ in range(400): h = PT.swing(*h, .02, 25, 8); L.append(h[0])
ok("l'aperçu ne saute jamais d'un bout à l'autre", max(abs(a - b) for a, b in zip(L, L[1:])) < 1 and min(L) == 0 and max(L) == 8, max(abs(a - b) for a, b in zip(L, L[1:])))
bouts = [sum(1 for _ in g) for v, g in __import__("itertools").groupby(L) if v in (0, 8)]; ok("il s'arrête aux deux bouts", all(19 <= n <= 22 for n in bouts[1:-1]) and len(bouts) >= 8, bouts)
h = PT.swing(3.0, 1, 0, 9, 25, 8); ok("après une longue attente, il repart du bout", h == (8.0, -1, PT.WAIT), h)
print("FIN")
