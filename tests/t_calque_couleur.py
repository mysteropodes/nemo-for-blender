"""Calque de couleur, sans fenêtre : un clic colorie toute la suite, la couleur suit le trait quand il bouge, se tient, se répète, se corrige ou disparaît."""
DIT = {"image 6": ("frame 6", "帧 6")}
import sys, os, time; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, couleur, fill2d, liens, paint, repetes, tween as W
compo(960, 540); sc.ak_2d = True; sc.frame_end = 300; C = bpy.context; P = sc.ak_pot
def rond(cx, cy, rx, ry, n=40): t = np.linspace(0, 2 * np.pi, n, endpoint=False); return np.c_[cx + np.cos(t) * rx, cy + np.sin(t) * ry]
def tete(cx, cy, e=1.0, trou=0):
    q = rond(cx, cy, 1.1 * e, 1.1 / e); return [q[:40 - trou], rond(cx - .4, cy + .2, .2, .2, 16), rond(cx + .4, cy + .2, .2, .2, 16)]
def pose(o, k, L, ferme=True):
    lay = o.data.layers[0]; dr = (next((q for q in lay.frames if q.frame_number == k), None) or lay.frames.new(k)).drawing
    if [len(s.points) for s in dr.strokes] == [len(q) for q in L]:      # corrigé à la main : les traits restent, leurs points bougent
        for s, q in zip(dr.strokes, L):
            for p, v in zip(s.points, q): p.position = (*v, 0)
        dr.tag_positions_changed(); return anim2d.touch(o)
    if len(dr.strokes): dr.remove_strokes(indices=list(range(len(dr.strokes))))
    dr.add_strokes([len(q) for q in L]); dr.set_types(type="POLY", indices=list(range(len(L))))
    for s, q in zip(dr.strokes, L):
        s.material_index, s.cyclic = 0, len(q) in (40, 16)
        for p, v in zip(s.points, q): p.position, p.radius, p.opacity = (*v, 0), .03, 1
    dr.tag_positions_changed(); anim2d.touch(o)
def neuf(poses, pas=0):
    for q in [q for q in sc.objects if q.type == "GREASEPENCIL"]: bpy.data.objects.remove(q)
    o = paint.new_layer(C, "Dessin"); [o.data.layers[0].frames.remove(f) for f in [q.frame_number for q in o.data.layers[0].frames]]
    for k, L in poses.items(): pose(o, k, L)
    F = list(poses)
    for k, e in zip(F, F[1:]) if pas else (): W.compute(o, k, e, {"step": pas, "live": True, "curve": (0, 0, 1, 1), "arc": 0.0, "sig": 0, "pts": None})
    return o
def pinceau(*c):
    ts = sc.tool_settings
    if ts.gpencil_paint is None or ts.gpencil_paint.brush is None: bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL"); bpy.ops.object.mode_set(mode="OBJECT")
    ts.gpencil_paint.brush.color = c; ts.gpencil_paint.brush.strength = 1
def tour(o):
    for _ in range(4): W.check(o); r = couleur.check(C, o, None)
    return r
D = lambda c, f: bucket.shown(c.data.layers[0], f)
def cale(o, f):
    """Écart entre chaque aplat de l'image f et le trait qu'il doit remplir : 0 quand il tombe juste"""
    c = couleur.mate(o); Z = couleur.zones(D(c, f)); T_ = [q for q, cyc, _r in bucket.lines(bucket.shown(o.data.layers[0], f))]; out = []
    for z, r in Z.items():
        h = np.concatenate(bucket.outline(D(c, f), r)[:1]); out.append(min(float(np.abs(np.r_[h.min(0) - t.min(0), h.max(0) - t.max(0)]).max()) for t in T_))
    return round(max(out, default=9), 3)
nz = lambda o: {f: len(couleur.zones(D(couleur.mate(o), f))) for f in anim2d.keys(o)}
juste = lambda o, n=1: all(v == n for v in nz(o).values()) and max(cale(o, f) for f in nz(o)) < .06
teinte = lambda o, f, z=1: tuple(round(v, 1) for v in D(couleur.mate(o), f).strokes[couleur.zones(D(couleur.mate(o), f))[z][0]].fill_color[:3])
def clic(o, x, y, f=0):
    """Un clic du pot. Au bout d'une seconde, le kit rend la main et colorie le reste juste après : sur une machine lente, on le laisse finir avant de regarder"""
    sc.frame_set(f); r = bucket.pour(C, o, (x, y)); l = couleur.line_of(o) or o; c = couleur.mate(l)
    if r[0] and c and any(k not in couleur.book(c) for k in couleur.signs(l)): tour(l)
    return r
trois = {0: tete(-3, -1), 6: tete(0, 1, .85), 12: tete(3, -1)}
P.apart = True; ok("le réglage vise toute la suite", P.frames == "ALL")
o = neuf(trois); pinceau(1, .5, .1); r = clic(o, -3, -1.6); c = couleur.mate(o)
ok("un clic : un calque de couleur, toute la suite", r[0] and "3 images" in r[1] and juste(o), (r, nz(o), [cale(o, f) for f in nz(o)]))
ok("juste sous le trait, rattaché à lui", c.parent == o and [q.name for q in __import__("bl_ext.user_default.nemo_kit.dossiers_lus", fromlist=["x"]).ordered(sc)][:2] == [o.name, c.name] and c.matrix_world.translation.z < o.matrix_world.translation.z, (c.name, c.matrix_world.translation.z, o.matrix_world.translation.z))
ok("le trait n'a reçu aucun aplat", all(not bucket.groups(q.drawing) for q in o.data.layers[0].frames))
r = clic(o, -3.4, -.8); pinceau(.1, .4, 1); r2 = clic(o, .4, 1.2, 6); ok("les yeux aussi, cliqués sur n'importe quelle image", r[0] and r2[0] and juste(o, 3) and teinte(o, 12, 3) == (.1, .4, 1), (r, r2, nz(o)))
r = clic(o, 3, -1.6, 12); ok("recliquer change la couleur partout", r[0] and [teinte(o, f) for f in (0, 6, 12)] == [(.1, .4, 1)] * 3 and juste(o, 3), (r, [teinte(o, f) for f in (0, 6, 12)]))
P.frames = "ONE"; pinceau(0, 1, 0); clic(o, 0, .3, 6); ok("« Ce dessin » : ici seulement", [teinte(o, f) for f in (0, 6, 12)] == [(.1, .4, 1), (0, 1, 0), (.1, .4, 1)], [teinte(o, f) for f in (0, 6, 12)]); P.frames = "ALL"; pinceau(1, .5, .1)
# les gestes de la timeline
o = neuf(trois); clic(o, -3, -1.6); anim2d.shift(o, 1, 4); tour(o); ok("une image tenue plus longtemps : la couleur suit", list(nz(o)) == [0, 10, 16] == [f.frame_number for f in couleur.mate(o).data.layers[0].frames] and juste(o), nz(o))
anim2d.remap(o, {10: 14, 14: 10} if 14 in nz(o) else {10: 20}); tour(o); ok("un dessin déplacé emmène sa couleur", juste(o) and list(nz(o)) == [0, 16, 20], nz(o))
anim2d.copy_key(o, 0, 5); tour(o); ok("un dessin dupliqué est colorié", juste(o) and 5 in nz(o), nz(o))
anim2d.drop(o, [16]); tour(o); ok("un dessin effacé emporte sa couleur", juste(o) and [f.frame_number for f in couleur.mate(o).data.layers[0].frames] == [0, 5, 20])
anim2d.blank(o, 8); tour(o); ok("image vide : pas de couleur", nz(o)[8] == 0 and nz(o)[20] == 1); pose(o, 8, tete(1, 1)); tour(o); ok("un nouveau dessin se colorie tout seul", juste(o), nz(o))
pose(o, 5, tete(-1, .5, 1.2)); tour(o); ok("un dessin corrigé : sa couleur se refait", juste(o), {f: cale(o, f) for f in nz(o)})
pose(o, 5, tete(3, 1.2)); tour(o); ok("même s'il est parti loin", juste(o), {f: cale(o, f) for f in nz(o)}); ok("au repos, rien ne se refait", couleur.check(C, o) == (False, False))
# intermédiaires
o = neuf(trois, 1); t = time.time(); r = clic(o, -3, -1.6); t = time.time() - t; tour(o); ok("intermédiaires compris", len(nz(o)) == 13 and juste(o), (r, nz(o), {f: cale(o, f) for f in nz(o)})); print("NOTE clic sur 13 images :", round(t, 2), "s")
c = couleur.mate(o); ok("montrés comme des intermédiaires", [f for f, v in anim2d.keys(c).items() if v == "TWEEN"] == [f for f, v in anim2d.keys(o).items() if v == "TWEEN"])
pose(o, 6, tete(1, 1.5, 1.2)); tour(o); ok("une pose corrigée : les intermédiaires et leur couleur se refont", len(nz(o)) == 13 and juste(o), {f: cale(o, f) for f in nz(o)})
W.apply([(o, 0, 6)], {"curve": (.7, 0, .84, 1), "pts": None}); tour(o); ok("le rythme change : la couleur aussi", juste(o)); W.write(o, 0, {**W.read(o, 0), "step": 2, "sig": 0}); tour(o); ok("un dessin sur deux", juste(o) and len(nz(o)) == 10, nz(o))
repetes.back(o, 0, 12, True); tour(o); ok("aller-retour : la couleur revient avec, liée aussi", juste(o) and len(liens.groups(couleur.mate(o))) == len(liens.groups(o)), (nz(o), len(liens.groups(couleur.mate(o))), len(liens.groups(o))))
fr = next(q for q in o.data.layers[0].frames if q.frame_number == 18); pose(o, 18, tete(-1, 1)); tour(o); ok("corriger un dessin lié refait sa couleur partout", juste(o) and liens.groups(couleur.mate(o)).get(18) == [6, 18], (nz(o), liens.groups(couleur.mate(o)).get(18)))
# zone ouverte
o = neuf({0: tete(-3, -1), 6: tete(0, 1)}); r = clic(o, 3.5, 2.4); ok("un premier clic dans le vide ne laisse pas de calque de couleur", not r[0] and couleur.mate(o) is None, r)
o = neuf({0: tete(-3, -1), 6: tete(0, 1, .85, 9), 12: tete(3, -1)}); r = clic(o, -3, -1.6); ok("une zone ouverte en route : on le dit, la suite est coloriée", r[0] and "image 6" in r[1] and nz(o) == {0: 1, 6: 0, 12: 1}, (r, nz(o)))
pose(o, 6, tete(0, 1, .85)); tour(o); ok("refermée, elle se colorie", juste(o), nz(o))
o = neuf({0: tete(-3, -1), 6: tete(0, 1, .85, 9), 12: tete(3, -1)}); clic(o, -3, -1.6); P.gap = 150; r = clic(o, 0, .3, 6); P.gap = 24; ok("ou cliquée avec un trou plus grand : c'est la même zone", r[0] and nz(o) == {0: 1, 6: 1, 12: 1} and set(couleur.zones(D(couleur.mate(o), 6))) == {1}, (r, nz(o)))
r = clic(o, 5, 3); ok("dehors : refusé", not r[0], r)
vite_ = couleur.spread.__defaults__; couleur.spread.__defaults__ = (0.0,); o = neuf(trois); sc.frame_set(0); r = bucket.pour(C, o, (-3, -1.6)); un = sum(1 for v in nz(o).values() if v); tour(o); couleur.spread.__defaults__ = vite_
ok("sans le temps de tout colorier au clic : le reste vient juste après", r[0] and un == 1 and juste(o), (r, un, nz(o)))
# divers
o = neuf(trois); P.apart = False; P.frames = "ALL"; clic(o, -3, -1.6); P.apart = True; pinceau(0, 0, 1); r = clic(o, -3, -1.6); ok("ce qui était peint sur le trait passe sur le calque de couleur", all(not bucket.groups(q.drawing) for q in o.data.layers[0].frames) and juste(o), r)
c = couleur.mate(o); r = clic(c, -3.4, -.8); ok("on peut cliquer avec le calque de couleur choisi", r[0] and couleur.mate(o) == c and juste(o, 2), r)
P.kind = "LINEAR"; r = clic(o, 3.4, -.8, 12); P.kind = "FLAT"; ok("dégradé sur toute la suite", juste(o, 3) and all(bucket.look_of(D(c, f), couleur.zones(D(c, f))[3][0])[bucket.D0][2] == 1 for f in (0, 6, 12)))
bucket.style; couleur.again(C, o, "CLEAR", 6); ok("retirer les aplats d'une image", nz(o) == {0: 3, 6: 0, 12: 3}, nz(o)); n = couleur.again(C, o, "REFRESH_ALL", 0); ok("« Tous les dessins » complète ceux qui manquent", juste(o, 3) and n == 9, (n, nz(o)))
n = couleur.again(C, o, "REFRESH", 6); ok("recalculer une image", n == 3 and juste(o, 3), n)
o.ak_duree = True; __import__("bl_ext.user_default.nemo_kit.reperes", fromlist=["T"]).T().set_span(o, 2, 9); tour(o); ok("même durée que le trait", (c.ak_entree, c.ak_sortie) == (2, 9), (c.ak_entree, c.ak_sortie)); o.ak_duree = False; tour(o)
o.location.x += 1; C.view_layer.update(); ok("elle bouge avec le trait", abs(c.matrix_world.translation.x - o.matrix_world.translation.x) < 1e-5)
bpy.ops.wm.save_as_mainfile(filepath=os.environ["AK_OUT"] + "/couleur.blend"); bpy.ops.wm.open_mainfile(filepath=os.environ["AK_OUT"] + "/couleur.blend"); C = bpy.context; sc = C.scene; P = sc.ak_pot; o = bpy.data.objects["Dessin"]
ok("rouvert : rien à refaire", couleur.check(C, o) == (False, False) and juste(o, 3)); pose(o, 6, tete(1, .5)); tour(o); ok("et la couleur suit toujours", juste(o, 3), {f: cale(o, f) for f in nz(o)})
o = neuf({k * 2: tete(-3 + k * .06, np.sin(k / 9), 1 + .2 * np.sin(k / 5)) for k in range(100)}); sc.frame_set(0); t = time.time(); r = bucket.pour(C, o, (-3, -.6)); a = time.time() - t; tour(o); ok("cent dessins", juste(o), (r, sum(nz(o).values()))); print("NOTE cent dessins :", round(a, 2), "s puis", round(time.time() - t - a, 2), "s", r[1])
t = time.time(); couleur.check(C, o); print("NOTE vérifier cent dessins :", round((time.time() - t) * 1000, 1), "ms")
