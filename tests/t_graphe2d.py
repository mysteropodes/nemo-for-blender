"""Courbes des intervalles, sans fenêtre : la courbe montrée est celle du calcul, points, copier et coller, plusieurs intervalles, annulation, enregistrement."""
import json, math, os, random, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, cells, cases, ease_curve as C, ease_strip as E, flow, inbetween, kease, skin, tween, units
T = units.T(); S = lambda: bpy.context.scene
compo(480, 270)
# ---- les points, seuls
F = lambda P: tween.ease_of({"curve": (), **C.pack(P)})
X = np.linspace(0, 1, 401)
ecart = lambda P, Q: max(abs(F(P)(x) - F(Q)(x)) for x in X)
SOFT, OVER = C.from_four(tween.SOFT), C.from_four((.34, 0, .5, 1.45))
e = [ecart(C.split(P, x)[0], P) for P in (SOFT, OVER, C.from_four((.87, 0, .13, 1))) for x in (.1, .37, .5, .92)]
ok("un point ajouté ne déforme pas la courbe", max(e) < .05, [f"{v:.4f}" for v in e])
P = SOFT
for x in (.2, .5, .7, .85): P, i = C.split(P, x)
ok("quatre points ajoutés : toujours la même", len(P) == 6 and ecart(P, SOFT) < .003, f"{ecart(P, SOFT):.5f}")
e = [ecart(C.remove(*(lambda q: (q[0], {q[1]}))(C.split(P, x))), P) for P in (SOFT, OVER) for x in (.2, .5, .8)]
ok("ajouté puis retiré : la courbe d'avant", max(e) < .01, f"{max(e):.5f}")
ok("les bouts ne se retirent pas", len(C.remove(P, set(range(6)))) == 2)
ok("deux points : quatre nombres, comme avant", C.pack(SOFT) == {"curve": tween.SOFT, "pts": None} and C.pack(C.split(SOFT, .5)[0])["pts"])
e = [abs(inbetween.points_ease(C.from_four(c))(x) - inbetween.bezier_ease(c)(x)) for c in (tween.SOFT, (.34, 0, .5, 1.45), (1, 0, 0, 1)) for x in X]
ok("mêmes valeurs en deux points qu'en quatre nombres", max(e) < .002, f"{max(e):.5f}")
class Allure: pass
g = max(abs(F(C.from_pace(a, b))(x) - (x + (a - 1) * x * (1 - x) ** 2 + (1 - b) * x * x * (1 - x) if 0 else (lambda t: (t**3 - 2*t*t + t) * a + (3*t*t - 2*t**3) + (t**3 - t*t) * b)(x))) for a, b in ((1, 1), (0, 1.4), (.6, 0)) for x in X)
ok("allure enchaînée écrite en courbe ordinaire", g < 1e-4, f"{g:.6f}")
P, i = C.split(SOFT, .5); Q = C.move(P, {i}, .9, 5)
ok("un point ne passe pas son voisin, ni la limite", P[i + 1][0] - Q[i][0] >= C.GAP * .99 and Q[i][1] == C.HIGH, Q[i])
Q = C.pull(P, i, 1, .7, .9, True); ok("poignée : celle d'en face suit", C.smooth(Q[i]) and Q[i][2:4] != P[i][2:4])
Q = C.pull(P, i, 1, .7, .9, False); ok("poignée à part : celle d'en face reste", Q[i][2:4] == P[i][2:4])
random.seed(4); mal = 0
for _ in range(400):                                    # n'importe quel geste laisse une courbe valable
    P = SOFT
    for _k in range(random.randint(1, 5)): P, i = C.split(P, random.random())
    for _k in range(6):
        i = random.randrange(len(P)); P = random.choice((lambda: C.move(P, {i}, random.uniform(-1, 1), random.uniform(-2, 2)), lambda: C.pull(P, i, random.choice((-1, 1)), random.uniform(-1, 2), random.uniform(-2, 3), random.random() < .5), lambda: C.soften(P, i), lambda: C.corner(P, i), lambda: C.remove(P, {i})))()
    xs = [p[0] for p in P]; ys = [F(P)(x) for x in X[::20]]
    mal += xs != sorted(xs) or P[0][:2] != [0, 0] or P[-1][:2] != [1, 1] or not all(map(math.isfinite, ys)) or not (min(ys) >= C.LOW - .5 and max(ys) <= C.HIGH + .5)
ok("400 suites de gestes au hasard : courbes valables", mal == 0, mal)
# ---- dans un projet
S().ak_2d = True
def calque(nom, cles):
    d = bpy.data.grease_pencils.new(nom); o = bpy.data.objects.new(nom, d); S().collection.objects.link(o); o["ak_calque"] = 1
    lay = d.layers.new("Traits")
    for k, x in cles:
        dr = lay.frames.new(k).drawing
        if x is None: continue
        dr.add_strokes([12])
        for i, p in enumerate(dr.strokes[0].points): p.position = (x, i / 11, 0); p.radius = .01
    return o
A = calque("A", ((0, 0), (10, 1), (20, 3), (30, None))); B = calque("B", ((0, 0), (12, 2)))
def choisir(o, f):
    for q in S().objects: q.select_set(q == o)
    bpy.context.view_layer.objects.active = o; cases.span = None; S().frame_set(f)
fr = lambda o, f: next(q.drawing for q in o.data.layers[0].frames if q.frame_number == f)
xm = lambda o, f: fr(o, f).strokes[0].points[3].position[0]
TW = lambda o: [f for f, v in anim2d.keys(o).items() if v == "TWEEN"]
tween.apply([(A, 0, 10), (B, 0, 12)], {})
ok("intervalles posés", TW(A) == list(range(1, 10)) and TW(B) == list(range(1, 12)), (TW(A), TW(B)))
def span(o, k):
    L, ks = tween.spans(o); q = next(q for q in L if q[0] == k); return E.Span(o, *q, ks)
def juste(o, k, d):
    """Chaque dessin calculé est à la hauteur que montre la courbe"""
    s = span(o, k); L = np.array(s.shape[0])
    return max(abs(xm(o, f) - (xm(o, s.k) + (xm(o, s.e) - xm(o, s.k)) * np.interp((f - k) / (s.e - k), L[:, 0], L[:, 1]))) / abs(d) for f in s.mid)
choisir(A, 3)
for nom, new in [("Doux", {"curve": tween.SOFT, "pts": None}), ("dépassement", {"curve": (.34, 0, .5, 1.45), "pts": None}), ("plusieurs points", C.pack(C.move(C.split(SOFT, .4)[0], {1}, .05, .8))), ("angle", C.pack(C.corner(C.split(SOFT, .6)[0], 1)))]:
    tween.apply([(A, 0, 10)], new); j = juste(A, 0, 1); ok(f"la courbe montrée est celle des dessins : {nom}", j < .001, f"{j:.6f}")
tween.apply([(A, 0, 10)], {"curve": (.34, 0, .5, 1.45), "pts": None}); ok("au-delà de 100 %", max(xm(A, f) for f in TW(A)) > 1.05, max(xm(A, f) for f in TW(A)))
tween.apply([(A, 0, 10)], C.pack(C.move(C.split(SOFT, .4)[0], {1}, .05, .8)))
ok("volet : plusieurs points", tween.cut_curve(tween.read(A, 0)) == "PTS")
# hauteurs, états
ok("cachée au départ", not S().ak_courbes2d and E.height(bpy.context, A) == 0)
S().ak_courbes2d = True
V = calque("Vide", ((0, 0), (5, 1)))
ok("bande seulement là où il y a des intermédiaires", E.height(bpy.context, A) > 40 and E.height(bpy.context, V) == 0)
ok("états", [span(A, k).kind for k in (0, 10, 20)] == ["OK", "HELD", "EMPTY"], [span(A, k).kind for k in (0, 10, 20)])
# enchaîné
tween.apply([(A, 0, 10), (A, 10, 20)], {"curve": flow.FLOW, "pts": None}); E.learn()
for k, d in ((0, 1), (10, 2)):
    s = span(A, k); E.pace_of(A, k, s.e, s.q); E.learn(); s = span(A, k); j = juste(A, k, d)
    ok(f"enchaîné : l'allure montrée est celle des dessins ({k})", s.kind == "FLOW" and j < .004, f"{s.kind} {j:.5f}")
avant = [xm(A, f) for f in TW(A) if f < 10]
P = span(A, 0).P; tween.apply([(A, 0, 10)], C.pack(P)); d = max(abs(a - xm(A, f)) for f, a in zip(range(1, 10), avant))
ok("enchaîné touché : courbe ordinaire, sans saut", span(A, 0).kind == "OK" and d < .02, f"{d:.5f}")
# commandes
def do(k): return bpy.ops.nemo_kit.ease_do(do=k)
tween.apply([(A, 0, 10)], C.pack(C.move(C.split(SOFT, .4)[0], {1}, .05, .3))); ref = tween.read(A, 0)["pts"]; choisir(A, 3)
presse = "rien"; do("COPY"); choisir(B, 4); do("PASTE")
ok("copier, coller", tween.read(B, 0)["pts"] == ref and juste(B, 0, 2) < .001)
do("RESET"); ok("réinitialiser", tween.read(B, 0)["curve"] == tween.SOFT and not tween.read(B, 0)["pts"])
choisir(B, 4); A.select_set(True); cases.span = (("A", "B"), 0, 15)
L = [(o.name, k) for o, k, _e in tween.chosen(bpy.context)]; do("PASTE")
ok("plusieurs intervalles reçoivent la courbe", len(L) >= 3 and all(tween.read(bpy.data.objects[n], k)["pts"] == ref for n, k in L), L)
choisir(A, 3); E.act = ("A", 0); E.picks = {1}; do("CORNER"); q = tween.read(A, 0)["pts"][1]; ok("point d'angle", q[:2] == q[2:4] == q[4:6], q)
do("SMOOTH"); q = tween.read(A, 0)["pts"][1]; ok("point lisse", C.smooth(q), q)
E.act = ("A", 0); E.picks = {1}; do("DROP"); ok("supprimer le point", tween.read(A, 0)["pts"] is None, tween.read(A, 0))
E.picks = set(); ok("sans point choisi, rien", do("DROP") == {"CANCELLED"})
choisir(A, 3); tween.apply([(A, 0, 10)], {"curve": tween.SOFT, "pts": ref}); fc = tween.lend(bpy.context)[0]; f = tween.ease_of(tween.read(A, 0))
j = max(abs(fc.evaluate(x / 10) - f(x / 100)) for x in range(101)); ok("Kease reçoit la courbe réglée", len(fc.keyframe_points) == 3 and j < .003, f"{j:.5f}")
avant = tween.read(A, 0)["pts"]; tween.take(bpy.context); ok("et la rend telle quelle", max(abs(a - b) for p, q in zip(avant, tween.read(A, 0)["pts"]) for a, b in zip(p[:6], q[:6])) < 2e-4)
# en direct : sur place, sans toucher aux images
tween.apply([(A, 0, 10)], {"curve": tween.SOFT, "pts": None}); av = {f: anim2d.pack(fr(A, f)) for f in anim2d.keys(A)}
new = C.pack(C.move(C.split(SOFT, .5)[0], {1}, 0, .4)); L = E.Live([(A, 0, 10)], 4); L.set(new); L.run(9); d1 = [xm(A, f) for f in range(1, 10)]
ok("pendant le geste : mêmes images", list(anim2d.keys(A)) == list(av))
L.back(); same = all(np.array_equal(a[3], b[3]) for f in av for a, b in zip(sorted(av[f]["attrs"], key=lambda q: q[0]), sorted(anim2d.pack(fr(A, f))["attrs"], key=lambda q: q[0])) if a[0] == b[0] == "position")
ok("Échap : dessins d'avant", same)
L = E.Live([(A, 0, 10)], 4); L.set(new); L.run(9); tween.apply([(A, 0, 10)], new, L.ready); ok("l'aperçu et le calcul final sont les mêmes", max(abs(a - xm(A, f)) for f, a in zip(range(1, 10), d1)) < 1e-5)
# enregistrement
S()["_"] = 1; f = os.path.join(OUT, "graphe2d.blend"); A.ak_courbe_h = 140; tween.apply([(A, 0, 10)], {"pts": ref, "curve": tween.SOFT}); xs = [xm(A, q) for q in TW(A)]
bpy.ops.wm.save_as_mainfile(filepath=f, copy=True); bpy.ops.wm.open_mainfile(filepath=f)
A = bpy.data.objects["A"]; ok("projet rouvert : bande, hauteur, courbe, dessins", S().ak_courbes2d and A.ak_courbe_h == 140 and tween.read(A, 0)["pts"] == ref and max(abs(a - xm(A, q)) for a, q in zip(xs, TW(A))) < 1e-6)
ok("rien de tenu d'un projet à l'autre", E.act is None and not E.picks and not E.now)
# un dessin complexe : 60 traits de 150 points, 24 images
d = bpy.data.grease_pencils.new("Gros"); G_ = bpy.data.objects.new("Gros", d); S().collection.objects.link(G_); G_["ak_calque"] = 1; lay = d.layers.new("Traits")
for k in (0, 25):
    dr = lay.frames.new(k).drawing; dr.add_strokes([150] * 60)
    dr.attributes["position"].data.foreach_set("vector", np.array([(math.cos(i / 24) * (1 + s / 60) + k / 10, math.sin(i / 24) * (1 + s / 60) + s / 9, 0) for s in range(60) for i in range(150)], np.float32).ravel()); dr.tag_positions_changed()
ms = lambda f: (lambda t: (f(), round((time.perf_counter() - t) * 1000, 1))[1])(time.perf_counter())
print("MESURE calcul complet", ms(lambda: tween.apply([(G_, 0, 25)], {})), "ms")
L = E.Live([(G_, 0, 25)], 12); L.set(new); print("MESURE premier dessin (cherche les paires)", ms(lambda: L.run(0)), "ms")
L.set(new); t = [ms(lambda: L.run(0)) for _ in range(20)]; print("MESURE un dessin ensuite", sorted(t)[10], "ms, au pire", max(t))
print("MESURE calcul final, paires déjà cherchées", ms(lambda: tween.apply([(G_, 0, 25)], new, L.ready)), "ms")
# la timeline : place, dessin et survol, sur 10 intervalles de 12 images
H = calque("Long", tuple((k * 12, k % 3) for k in range(11))); tween.apply([(H, k * 12, k * 12 + 12) for k in range(10)], {})
print("MESURE une bande de 10 intervalles", ms(lambda: [E.Lane(H, 0, 92) for _ in range(20)]) / 20, "ms")
