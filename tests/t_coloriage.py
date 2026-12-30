"""Colorier la suite d'après un dessin : un personnage redessiné à la main dans d'autres poses retrouve ses couleurs ; ce qui est posé à la main reste ; le doute se signale ; une fiche couleur sert de modèle"""
import os, sys, time; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, cases, coloriage as K, couleur, fill2d, liens, paint, tween as W
from personnage import *
compo(960, 540); sc.ak_2d = True; sc.frame_end = 60; C = bpy.context; P = sc.ak_pot; P.apart = True
CORPS = {1: corps(), 5: corps(bras=.5, x=.3), 9: corps(bras=1, jambes=.3, tete=.5, x=.6), 13: corps(bras=.4, tete=-.7, angle=.3, x=1), 17: corps(bras=.2, angle=.6, taille=.8, x=1.4)}
def neuf(D, nom="Dessin", main=.02, **k):
    o = paint.new_layer(C, nom); [o.data.layers[0].frames.remove(f) for f in [q.frame_number for q in o.data.layers[0].frames]]
    for f, c in D.items(): pose_traits(o, f, traits(c, main, f, **k))
    choisis(o); return o
def choisis(o):
    for q in C.selected_objects: q.select_set(False)
    C.view_layer.objects.active = o; o.select_set(True)
def vide():
    for q in [q for q in sc.objects if q.type == "GREASEPENCIL"]: bpy.data.objects.remove(q)
def pinceau(c):
    ts = sc.tool_settings
    if ts.gpencil_paint is None or ts.gpencil_paint.brush is None: bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL"); bpy.ops.object.mode_set(mode="OBJECT")
    ts.gpencil_paint.brush.color = c; ts.gpencil_paint.brush.strength = 1
def peint(o, f, corps_, qui=None, ou="ONE"):
    """Le modèle se colorie zone par zone, comme on le ferait au pot, sur ce dessin seulement, ou sur toute la suite"""
    sc.frame_set(f); P.frames = ou; W = bucket.walls(C, o, f, "LAYER"); n = 0
    for nom, q, c in corps_:
        if qui and nom not in qui: continue
        X = [p for p in np.stack(np.meshgrid(np.linspace(*q[:, 0][[q[:, 0].argmin(), q[:, 0].argmax()]], 14)[1:-1], np.linspace(*q[:, 1][[q[:, 1].argmin(), q[:, 1].argmax()]], 14)[1:-1]), -1).reshape(-1, 2) if vraie(corps_, p) == c and dedans(p[None], q)[0]]
        if X: X = np.array(X); E = np.concatenate([w for w, _f, _r in W]); at = X[np.array([np.linalg.norm(E - x, axis=1).min() for x in X]).argmax()]; pinceau(c); n += bucket.pour(C, o, tuple(at))[0]
    P.frames = "ALL"; return n
D = lambda o, f: bucket.shown(couleur.mate(o).data.layers[0], f)
def bilan(o, f, corps_):
    """(part de la surface du corps bien coloriée, part coloriée d'une mauvaise couleur, dehors compris)"""
    A = np.concatenate([q for _n, q, _c in corps_]); lo, hi = A.min(0) - .2, A.max(0) + .2; X = np.stack(np.meshgrid(np.linspace(lo[0], hi[0], 90), np.linspace(lo[1], hi[1], 90)), -1).reshape(-1, 2)
    V = np.full(len(X), -1); T = [c for _n, _q, c in corps_]
    for i, (_n, q, _c) in enumerate(corps_): V[dedans(X, q)] = i
    G = np.full((len(X), 3), -1.0); dr = D(o, f)
    for r in couleur.zones(dr).values(): m = sum(dedans(X, q).astype(int) for q in bucket.outline(dr, r)) % 2 == 1; G[m] = tuple(dr.strokes[r[0]].fill_color)[:3]
    vrai = np.array([T[v] if v >= 0 else (-1, -1, -1) for v in V]); bon = np.abs(G - vrai).max(1) < .02; c = V >= 0
    return round(float(bon[c].mean()), 3), round(float((~bon & (G[:, 0] >= 0)).sum() / c.sum()), 3)
lance = lambda: bpy.ops.nemo_kit.coloriage()
nz = lambda o, f: len(couleur.zones(D(o, f)))
rejoue = lambda o: [bilan(o, f, c) for f, c in CORPS.items()]
PART = os.environ.get("PARTIE", "")
if PART in ("", "suite"):
    # le modèle est un dessin du calque
    o = neuf(CORPS); sc.frame_set(1); r = lance(); ok("sans couleur, rien à reporter : on le dit", r == {"CANCELLED"} and couleur.mate(o) is None)
    n = peint(o, 1, CORPS[1]); ok("le modèle est colorié", n >= 15 and bilan(o, 1, CORPS[1])[0] > .95, (n, bilan(o, 1, CORPS[1]))); ok("lui seul", nz(o, 5) == 0)
    sc.frame_set(1); t = time.time(); r = lance(); t = time.time() - t; B = rejoue(o); ok("écrits comme par le pot", {a.name: (a.data_type, a.domain) for a in D(o, 1).attributes} == {a.name: (a.data_type, a.domain) for a in D(o, 5).attributes}, {a.name for a in D(o, 1).attributes} ^ {a.name for a in D(o, 5).attributes}); ok("un clic : les quatre autres, redessinés dans d'autres poses", r == {"FINISHED"} and min(b[0] for b in B) > .93 and max(b[1] for b in B) < .06, B); print("NOTE quatre dessins :", round(t, 2), "s"); rendu("suite", 9)
    c = couleur.mate(o); Z = {f: set(couleur.zones(D(o, f))) for f in CORPS}; ok("les zones portent le même numéro partout", len({z for z in set.intersection(*Z.values()) if z > 0}) >= 12, {f: len(z) for f, z in Z.items()})
    ok("au repos, rien ne se refait", couleur.check(C, o) == (False, False)); print("NOTE à vérifier :", K.tous_doutes(c))
    # le trait change : la couleur suit, et reste un coloriage automatique
    q = bucket.shown(o.data.layers[0], 5)
    for s in q.strokes:
        for p in s.points: p.position = (p.position[0] + .3, p.position[1], 0)
    q.tag_positions_changed(); anim2d.touch(o); [couleur.check(C, o, None) for _ in range(3)]; b = bilan(o, 5, corps(bras=.5, x=.6)); ok("un dessin déplacé garde ses couleurs", b[0] > .8, b); ok("encore marquées comme automatiques", (bucket.column(D(o, 5), bucket.AUTO) != 0).sum() > 8)
    # recolorer partout, d'un clic
    v = next(z for z, r in couleur.zones(D(o, 1)).items() if np.allclose(D(o, 1).strokes[r[0]].fill_color[:3], HAUT, atol=.01)); at = fill2d.heart(bucket.outline(D(o, 1), couleur.zones(D(o, 1))[v])); pinceau((1, 0, 1)); sc.frame_set(1); r = bucket.pour(C, o, at)
    ok("un clic du pot change le pull partout", all(np.allclose(D(o, f).strokes[couleur.zones(D(o, f))[v][0]].fill_color[:3], (1, 0, 1), atol=.01) for f in CORPS if v in couleur.zones(D(o, f))) and sum(v in couleur.zones(D(o, f)) for f in CORPS) == 5, r)
    # ce qui est posé à la main ne change pas
    P.frames = "ONE"; sc.frame_set(9); at = (CORPS[9][-1][1]).mean(0); pinceau((0, 1, 1)); bucket.pour(C, o, tuple(at)); P.frames = "ALL"; sc.frame_set(1); lance(); dr = D(o, 9); under = [z for z, r in couleur.zones(dr).items() if fill2d.inside(at, bucket.outline(dr, r))]
    ok("relancer garde ce qu'on a colorié soi-même", len(under) == 1 and np.allclose(dr.strokes[couleur.zones(dr)[under[0]][0]].fill_color[:3], (0, 1, 1), atol=.01), under)
    g = lambda f: sorted(tuple(np.round(D(o, f).strokes[r[0]].fill_color[:3], 2)) for r in couleur.zones(D(o, f)).values()); a = g(5); lance(); ok("relancer deux fois donne la même chose, sans empiler", g(5) == a and len(a) == nz(o, 5), (len(a), nz(o, 5)))
if PART in ("", "cas"):
    # une partie seulement, dessins liés, image vide, intervalles
    o = neuf(CORPS); peint(o, 1, CORPS[1]); sc.frame_set(1); cases.span = ((o.name,), 1, 9); lance(); cases.span = None; ok("cases choisies : elles seules", nz(o, 5) > 10 and nz(o, 9) > 10 and nz(o, 13) == nz(o, 17) == 0, [nz(o, f) for f in CORPS])
    [couleur.check(C, o, None) for _ in range(3)]; ok("les autres ne se colorient pas ensuite toutes seules", nz(o, 13) == 0)
    vide(); o = neuf({1: CORPS[1], 5: CORPS[5]}); liens.put(o, 5, 9); anim2d.blank(o, 13); peint(o, 1, CORPS[1]); sc.frame_set(1); lance(); ok("un dessin lié a la même couleur, liée aussi", nz(o, 9) == nz(o, 5) > 10 and liens.groups(couleur.mate(o)).get(9) == [5, 9], liens.groups(couleur.mate(o))); ok("une image vide reste vide", nz(o, 13) == 0)
    vide(); o = neuf({1: CORPS[1], 5: CORPS[5]}, main=0); W.compute(o, 1, 5, {"step": 1, "live": True, "curve": (0, 0, 1, 1), "arc": 0.0, "sig": 0, "pts": None}); peint(o, 1, CORPS[1]); sc.frame_set(1); lance(); N = {f: nz(o, f) for f in anim2d.keys(o)}; ok("les intervalles aussi", len(N) == 5 and min(N.values()) > 12, N)
    # du milieu vers les deux bouts, et couleurs posées sur le calque de trait
    vide(); P.apart = False; o = neuf(CORPS); peint(o, 9, CORPS[9]); ok("colorié sur le calque de trait", couleur.mate(o) is None); sc.frame_set(9); lance(); B = rejoue(o); ok("ses couleurs passent sur le calque de couleur, puis dans les deux sens", all(not bucket.groups(q.drawing) for q in o.data.layers[0].frames) and min(b[0] for b in B) > .9, B); P.apart = True
    # une zone neuve, une zone ouverte
    vide(); L = {1: corps(), 5: corps(langue=True, x=.4)}; o = neuf(L, main=.008); peint(o, 1, L[1]); sc.frame_set(1); lance(); c = couleur.mate(o); d = K.doutes(c, 5); la = L[5][-1][1].mean(0); ok("une langue que le modèle n'a pas : à vérifier", any(np.linalg.norm(np.subtract(q[:2], la)) < .25 for q in d), d)
    bpy.ops.nemo_kit.coloriage_voir(do="NEXT"); ok("la flèche y mène", sc.frame_current == 5); P.frames = "ONE"; pinceau(VERT); bucket.pour(C, o, tuple(la)); P.frames = "ALL"; ok("un clic du pot la règle", not any(np.linalg.norm(np.subtract(q[:2], la)) < .25 for q in K.doutes(c, 5)), K.doutes(c, 5))
    bpy.ops.nemo_kit.coloriage_voir(do="ALL"); ok("tout est bon : plus rien à vérifier", not K.tous_doutes(c) and K.VIDES not in c.data)
    vide(); o = paint.new_layer(C, "Ouvert"); [o.data.layers[0].frames.remove(f) for f in [q.frame_number for q in o.data.layers[0].frames]]; pose_traits(o, 1, traits(corps(), .02, 1)); pose_traits(o, 5, traits(corps(x=.4), .02, 5, ("bouche",))); choisis(o); peint(o, 1, corps()); sc.frame_set(1); lance(); d = K.doutes(couleur.mate(o), 5); m = corps(x=.4)[-1][1].mean(0)
    ok("une bouche restée ouverte se signale, sans couleur", any(not q[2] and np.linalg.norm(np.subtract(q[:2], m)) < .4 for q in d), d)
if PART in ("", "fiche"):
    # la fiche couleur d'un personnage, sur un autre calque, en deux poses, plus grande et ailleurs
    F = {1: corps(taille=1.3, x=-3), 2: corps(bras=1.1, tete=.8, taille=1.3, x=-3)}; m = neuf(F, "Fiche"); peint(m, 1, F[1]); peint(m, 2, F[2]); o = neuf(CORPS); sc.ak_coloriage.modele = m; sc.frame_set(1); r = lance(); B = rejoue(o); ok("une fiche couleur colorie tout le plan", r == {"FINISHED"} and min(b[0] for b in B) > .93 and max(b[1] for b in B) < .06, B)
    ok("la fiche n'a pas bougé", bilan(m, 1, F[1])[0] > .95 and nz(m, 1) == nz(m, 2)); z = [set(q for q in couleur.zones(D(o, f)) if q > 0) for f in CORPS]; ok("mêmes numéros d'un dessin à l'autre", len(set.intersection(*z)) >= 12, len(set.intersection(*z)))
    # le projet enregistré, rouvert, se rend pareil
    sc.ak_coloriage.modele = None; a = rendu("avant", 9); p = os.path.join(OUT, "coloriage.blend"); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p); sc = bpy.context.scene; o = bpy.data.objects["Dessin"]; ok("rouvert : rien à refaire", couleur.check(bpy.context, o) == (False, False) and bilan(o, 9, CORPS[9])[0] > .93)
if PART in ("", "partout"):
    # le pot réglé, comme au départ, sur tous les dessins : ce qu'il a deviné ailleurs se refait, ce qu'on y a versé reste
    CORPS[5] = corps(angle=1.4, x=2, taille=.7, bras=1.3); o = neuf(CORPS); peint(o, 1, CORPS[1], ou="ALL"); [couleur.check(C, o, None) for _ in range(3)]; avant = rejoue(o); sc.frame_set(1); lance(); B = rejoue(o); ok("ce que le pot avait deviné sur les autres dessins se refait", avant[1][0] < .5 and all(b[0] > .85 and b[1] < .15 for b in B) and K.tous_doutes(couleur.mate(o)).get(5), (avant, B))
    ok("le modèle garde ses aplats, versés à la main", not bucket.column(D(o, 1), bucket.AUTO).any()); v = next(z for z, r in couleur.zones(D(o, 9)).items() if z > 0 and np.allclose(D(o, 9).strokes[r[0]].fill_color[:3], HAUT, atol=.01))
    at = fill2d.heart(bucket.outline(D(o, 9), couleur.zones(D(o, 9))[v])); sc.frame_set(9); pinceau((0, 1, 1)); bucket.pour(C, o, tuple(at)); A = {f: int(bucket.column(D(o, f), bucket.AUTO)[couleur.zones(D(o, f))[v][0]]) for f in CORPS}
    ok("recoloré partout depuis un dessin : versé à la main là, pas ailleurs", A[9] == 0 and A[5] and A[13], A); sc.frame_set(1); lance(); ok("relancer : la couleur choisie reste partout", all(np.allclose(D(o, f).strokes[couleur.zones(D(o, f))[v][0]].fill_color[:3], (0, 1, 1), atol=.01) for f in CORPS))
