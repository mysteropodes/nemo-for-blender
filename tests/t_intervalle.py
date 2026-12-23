import time
"""Le calcul des intervalles, sans fenêtre : appariement, pliures, attaches, séparation, recalcul automatique."""
import sys, os, time, math; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, inbetween as I, tween as W, paint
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
def lit(o, f): fr = next(q for q in o.data.layers[0].frames if q.frame_number == f); return [np.array([p.position[:2] for p in s.points]) for s in fr.drawing.strokes]
def seg(a, b, n=20): t = np.linspace(0, 1, n)[:, None]; return np.array(a) * (1 - t) + np.array(b) * t
def tour(P, deg, c=(0, 0), d=(0, 0)): r = math.radians(deg); M = np.array([[math.cos(r), math.sin(r)], [-math.sin(r), math.cos(r)]]); return [(np.asarray(p) - c) @ M + c + d for p in P]
def T(o, k=1, e=9, **q): return W.compute(o, k, e, {"step": 1, "live": True, "curve": (0, 0, 1, 1), "arc": 0.0, "sig": 0, **q})
bout = lambda P, Q: min(np.linalg.norm(P[i] - Q[j]) for i in (0, -1) for j in (0, -1))
# un bonhomme qui tourne d'un quart de tour, traits dans le désordre
corps = [seg((0, 0), (0, 1.5)), seg((0, 1.5), (.8, 1)), seg((0, 1.5), (-.8, 1)), seg((0, 0), (.4, -1)), seg((0, 0), (-.4, -1))]; ordre = [3, 0, 4, 1, 2]
o = neuf(); pose(o, 1, corps); B = tour(corps, 60, (0, 0), (1, .3)); pose(o, 9, [B[i] for i in ordre]); r = T(o); M = lit(o, 5)
vrai = tour(corps, 30, (0, 0), (.5, .15)); err = max(np.abs(I.along({"xy": np.c_[m, m[:, :1] * 0], "loop": False}, I.spots({"xy": np.c_[m, m[:, :1] * 0], "loop": False}, 9))[:, :2] - v[np.linspace(0, 19, 9).astype(int)] if 1 else 0).max() for m, v in zip(M, vrai) if len(m) > 9)
ok("tourne d'un bloc, traits retrouves malgre l'ordre", r == (5, 0) and err < .12, (r, round(float(err), 3)))
M = [m for f in range(2, 9) for m in [lit(o, f)]]; ok("les membres restent attaches au corps", max(max(min(np.linalg.norm(m[0] - q[i], axis=1).min() for i in (0, -1)) for q in m[1:]) for m in M) < .01)
# main : trois doigts, les pointes vont aux pointes
def main(L, h=1): 
    P = [(0, 0)]; 
    for i, l in enumerate(L): x = i * .5; P += [(x + .1, h * l), (x + .3, h * l), (x + .4, .2)]
    return np.concatenate([seg(a, b, 9)[:-1] for a, b in zip(P, P[1:])] + [[P[-1]]])
o = neuf(); a, b = main((1, 1.2, 1)), main((1, .5, 1.6)); pose(o, 1, [a]); pose(o, 9, [b]); T(o); m = lit(o, 5)[0]
def pointes(P): return [round(float(P[(P[:, 0] > i * .5 + .05) & (P[:, 0] < i * .5 + .35)][:, 1].max()), 2) for i in range(3)]
ok("chaque doigt reste le sien", all(abs(v - w) < .06 for v, w in zip(pointes(m), (1, .85, 1.3))), pointes(m))
# rectangle à 4 points : aucun coin rogné
o = neuf(); R = [(-1, -.5), (1, -.5), (1, .5), (-1, .5)]; pose(o, 1, [R], [0]); pose(o, 9, [[(x * 1.5 + 1, y * 1.5) for x, y in R[2:] + R[:2]]], [0]); T(o); m = lit(o, 5)[0]
ok("rectangle : coins francs", abs(np.ptp(m[:, 0]) - 2.5) < .02 and abs(np.ptp(m[:, 1]) - 1.25) < .02 and all(min(np.linalg.norm(m - c, axis=1)) < .02 for c in ((-.75, -.625), (1.75, .625))), m.round(2).tolist())
# boucle dessinée dans l'autre sens : elle ne s'aplatit pas
t_ = np.linspace(0, 2 * math.pi, 41)[:-1]; C = np.c_[np.cos(t_), np.sin(t_)]; o = neuf(); pose(o, 1, [C], [0]); pose(o, 9, [np.roll(C[::-1], 13, 0) * .6 + (2, 0)], [0]); T(o); m = lit(o, 5)[0]; ra = np.linalg.norm(m - m.mean(0), axis=1); ok("cercle inverse : reste rond", ra.min() > .77 and ra.max() < .83, (round(float(ra.min()), 3), round(float(ra.max()), 3)))
# personnage complet : tete qui penche, bras qui se levent, corps qui se decale, main qui tremble, traits dans le desordre
from importlib import import_module as _im
PR = _im(I.__name__.rsplit(".", 1)[0] + ".pairing")
def rond(c, rx, ry, a0=0, a1=350, n=40): a = np.radians(np.linspace(a0, a1, n)); return np.c_[c[0] + rx * np.cos(a), c[1] + ry * np.sin(a)]
def perso():
    tete = [rond((0, 3), 1.2, 1), rond((-.45, 3.1), .28, .3), rond((.45, 3.1), .28, .3), rond((-.4, 3.1), .06, .06, n=12), rond((.5, 3.1), .06, .06, n=12), seg((-.75, 3.55), (-.2, 3.65)), seg((.2, 3.65), (.75, 3.55)),
            rond((0, 2.55), .4, .15, 180, 360), seg((0, 3), (.12, 2.75)), rond((-.9, 3.95), .35, .4, 20, 200), rond((.9, 3.95), .35, .4, -20, 160), seg((1, 2.9), (1.7, 3)), seg((1, 2.75), (1.7, 2.7)), seg((-1, 2.9), (-1.7, 3)), seg((-1, 2.75), (-1.7, 2.7))]
    corps = [np.r_[seg((-.5, 1.9), (-.7, 0)), seg((-.7, 0), (.7, 0)), seg((.7, 0), (.5, 1.9))], seg((-.3, .9), (.3, .9))]
    main = lambda x, s: np.r_[seg((x, .3), (x + s * .1, .05), 6), seg((x + s * .1, .05), (x + s * .15, .3), 6), seg((x + s * .15, .3), (x + s * .3, .1), 6), seg((x + s * .3, .1), (x + s * .25, .45), 6)]
    bg, bd = [seg((-.55, 1.7), (-1.3, .5)), seg((-.62, 1.3), (-1.1, .4)), main(-1.2, -1)], [seg((.55, 1.7), (1.3, .5)), seg((.62, 1.3), (1.1, .4)), main(1.2, 1)]
    jambes = [np.r_[seg((-.6, 0), (-.6, -1.6)), seg((-.6, -1.6), (-1, -1.6), 8)], seg((-.2, 0), (-.25, -1.5)), np.r_[seg((.6, 0), (.6, -1.6)), seg((.6, -1.6), (1, -1.6), 8)], seg((.2, 0), (.25, -1.5))]
    return tete, corps, bg, bd, jambes
def vers(L, deg, c, d): return tour(L, deg, c, d)
def melange(graine, tete, bg, bd, corps, dep):
    g = np.random.default_rng(graine); G = perso(); A = sum(G, [])
    B = vers(G[0], tete, (0, 2), dep) + vers(G[1], corps, (0, 0), (0, 0)) + vers(G[2], bg, (-.55, 1.6), (0, 0)) + vers(G[3], bd, (.55, 1.6), (0, 0)) + vers(G[4], 0, (0, 0), (0, 0))
    B = [q + np.cumsum(g.normal(0, .004, q.shape), 0) for q in B]; o_ = g.permutation(len(B)); D_ = lambda q: {"loop": False, "cyc": False, "xy": np.c_[q, q[:, :1] * 0].astype(np.float32), "at": {}}
    P, _i = PR.pairs([D_(q) for q in A], [D_(B[k]) for k in o_]); return [i for i in range(len(A)) if i not in P or int(o_[P[i][0]]) != i]
t0 = time.time(); faux = {n: melange(k, *v) for k, (n, v) in enumerate({"penche la tete": (20, 0, 0, 3, (.4, .1)), "leve un bras": (-8, 0, 95, 0, (0, .1)), "leve les deux bras": (5, -80, 80, 4, (.1, .2)), "saute de cote": (12, -40, 60, -8, (1.2, .5))}.items())}
ok("personnage de 27 traits : chaque trait retrouve le sien", all(len(v) == 0 for v in faux.values()), faux); ok("personnage : calcul rapide", (time.time() - t0) / 4 < .5, round((time.time() - t0) / 4, 2))
# un trait devient deux
o = neuf(); pose(o, 1, [seg((-2, 0), (2, 0), 40)]); pose(o, 9, [seg((-2, 1), (0, 1)), seg((.4, -1), (2.4, -1))]); r = T(o); m = lit(o, 2); ok("un trait se separe en deux", r == (2, 0) and len(m) == 2 and max(abs(q[:, 1]).max() for q in m) < .2, r)
r = (lambda: (anim2d.drop(o, [1, 9]), pose(o, 1, [seg((-2, 1), (0, 1)), seg((.4, -1), (2.4, -1))]), pose(o, 9, [seg((-2, 0), (2, 0), 40)]), T(o))[-1])(); ok("deux traits se rejoignent", r == (2, 0) and len(lit(o, 8)) == 2, r)
# trait sans pendant : suit son voisin en fondu
o = neuf(); pose(o, 1, [seg((-1, 0), (1, 0)), seg((0, .1), (0, .2), 4)]); pose(o, 9, [seg((2, 0), (4, 0))]); r = T(o); m = lit(o, 5); ok("l'orphelin suit", r == (1, 1) and abs(m[1][:, 0].mean() - 1.5) < .05, (r, [q.mean(0).round(2).tolist() for q in m]))
# réglages : arc, courbe, pas
o = neuf(); pose(o, 1, [seg((0, 0), (0, 1))]); pose(o, 9, [seg((4, 0), (4, 1))]); T(o, arc=.25); ok("arc", abs(lit(o, 5)[0][:, 1].mean() - 1.5) < .02, lit(o, 5)[0][:, 1].mean())
T(o, curve=(.34, 0, .5, 1.45)); ok("depasse", max(lit(o, f)[0][:, 0].mean() for f in range(2, 9)) > 4.02); T(o, step=2); ok("un dessin sur deux", [k for k, v in anim2d.keys(o).items() if v == "TWEEN"] == [3, 5, 7])
q = W.read(o, 1); ok("reglages relus", q["step"] == 2 and q["live"] and q["sig"], q); ok("rien a refaire", W.check(o) == 0)
# recalcul automatique
fr = lambda f: next(q for q in o.data.layers[0].frames if q.frame_number == f).drawing
for p in fr(9).strokes[0].points: p.position = (p.position[0], p.position[1] + 2, 0)
n = W.check(o); ok("dessin d'arrivee retouche : refait", n == 1 and abs(lit(o, 5)[0][:, 1].mean() - 1.5) < .1, (n, lit(o, 5)[0][:, 1].mean())); ok("et une seule fois", W.check(o) == 0)
anim2d.remap(o, {9: 13}); W.check(o); ok("cle deplacee : plus d'intermediaires", [k for k, v in anim2d.keys(o).items() if v == "TWEEN"] == [3, 5, 7, 9, 11], anim2d.keys(o))
anim2d.remap(o, {13: 6}); W.check(o); ok("cle rapprochee : plus rien au-dela", list(anim2d.keys(o)) == [1, 3, 5, 6], anim2d.keys(o))
for p in fr(3).strokes[0].points: p.position = (p.position[0], p.position[1] - 3, 0)
W.check(o); ks = anim2d.keys(o); ok("intermediaire retouche : devient une cle", ks[3] == "FULL" and W.read(o, 3)["live"] and abs(lit(o, 3)[0][:, 1].mean()) > 1, ks)
anim2d.remap(o, {6: 11}); W.check(o); ok("les deux moities se calculent", [k for k, v in anim2d.keys(o).items() if v == "TWEEN"] == [5, 7, 9], anim2d.keys(o))
anim2d.drop(o, [11]); W.check(o); ok("derniere cle enlevee : ses intermediaires aussi", list(anim2d.keys(o)) == [1, 3], anim2d.keys(o))
# paire imposée
o = neuf(); H = [seg((-1, 1), (1, 1)), seg((-1, -1), (1, -1))]; pose(o, 1, H); pose(o, 9, H); T(o); a = lit(o, 5)[0][:, 1].mean(); W.tie(o, 1, 9, (0, 0), (0, 1)); W.check(o); b = [q[:, 1].mean() for q in lit(o, 5)]; ok("paire imposee", abs(a - 1) < .01 and max(map(abs, b)) < .05, (a, b))
W.tie(o, 1, 9, (0, 0), None); W.check(o); ok("trait laisse seul", len(lit(o, 5)) == 3, len(lit(o, 5)))
# un visage qui tourne et un bras qui se plie : chaque trait reste chez lui
from bl_ext.user_default.nemo_kit import pairing as PA
rd = lambda x, y, r, a0=0, a1=360: [(x + r * math.cos(math.radians(a)), y + r * .8 * math.sin(math.radians(a))) for a in np.linspace(a0, a1, 24)]
ligne = lambda *P: [tuple(np.array(P[i]) * (1 - t) + np.array(P[i + 1]) * t) for i in range(len(P) - 1) for t in np.linspace(0, 1, 9, endpoint=i == len(P) - 2)]
def tete(x, y, reg):                                    # yeux ronds, pupilles, trois moustaches de chaque côté
    return [rd(x, y, 2, 20, 370), rd(x - .75, y, .6), rd(x + .75, y, .6), ligne((x - .75 + reg, y + .06), (x - .72 + reg, y - .06)), ligne((x + .75 + reg, y + .05), (x + .77 + reg, y - .08)),
            *[ligne((x + c * 1.7, y - .5 + k * .25), (x + c * 2.5, y - .6 + k * .35)) for c in (-1, 1) for k in range(3)]]
o = neuf(); HA, HB = tete(-2, 1, .5), tete(3, .2, -.5); pose(o, 1, HA); pose(o, 9, HB); T(o); r_ = I.plan(*(I.strokes(fr(f)) for f in (1, 9)))[0]
ok("visage : chaque trait retrouve le sien", len(r_) == 11 and max(np.linalg.norm(q.Q.mean(0)[:2] - np.array(HB[q.rank]).mean(0)) for q in r_) < .12, sorted((q.rank, round(float(np.linalg.norm(q.Q.mean(0)[:2] - np.array(HB[q.rank]).mean(0))), 2)) for q in r_))
o = neuf(); pose(o, 1, [ligne((0, 0), (0, -2), (0, -4))]); pose(o, 9, [ligne((0, 0), (-2, 0), (0, -.35))]); T(o); W.tie(o, 1, 9, (0, 0), (0, 0)); W.check(o); L_ = [lit(o, f) for f in range(2, 9)]
long_ = lambda p: float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum()); m_ = [round(long_(q[0]), 2) for q in L_]; ok("bras qui se plie : il garde sa longueur", all(len(q) == 1 for q in L_) and min(m_) > 3.7 and max(m_) < 4.3, m_)
o = neuf(); pose(o, 1, [ligne((0, 3), (0, -3)), ligne((0, 3), (3, 1))]); pose(o, 9, [ligne((.5, 3), (0, -3)), ligne((.42, 2), (4, 2))]); T(o, curve=(.3, -.8, .7, 1))
for k_ in (0, 1): W.tie(o, 1, 9, (0, k_), (0, k_))
W.check(o); m_ = [round(float(np.ptp(lit(o, f)[1][:, 1])), 2) for f in range(2, 9)]; ok("anticipation : l'accroche ne saute pas a l'autre bout", max(m_) < 3, m_)
# temps
rng = np.random.default_rng(3); L = [np.cumsum(rng.normal(0, .05, (60, 2)), 0) + rng.uniform(-3, 3, 2) for _ in range(40)]; o = neuf(); pose(o, 1, L); pose(o, 25, [L[i] + (.4, .2) + rng.normal(0, .01, L[i].shape) for i in rng.permutation(40)])
t0 = time.time(); r = T(o, 1, 25); t1 = time.time(); W.check(o); t2 = time.time(); print("TEMPS 40 traits, 23 dessins : %.2f s ; controle : %.3f s" % (t1 - t0, t2 - t1), r); ok("quarante traits retrouves", r[0] == 40, r)
