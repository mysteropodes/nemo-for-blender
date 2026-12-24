"""Dessins liés et aller-retour, sans fenêtre : répéter, corriger un tour, séparer, régler un intervalle chez un jumeau, enregistrer et rouvrir."""
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, jumeaux, liens, pivot_place, repetes, tween as W, tween_lu as TL, paint, ties
compo(480, 270); sc.ak_2d = True; sc.frame_end = 200
H = {0: 0.0, 6: 1.0, 12: 3.0}                             # hauteur du trait à chaque pose
def neuf(poses=H, pas=1, tenue=None):
    for q in [q for q in sc.objects if q.type == "GREASEPENCIL"]: bpy.data.objects.remove(q)
    o = paint.new_layer(bpy.context, "D"); lay = o.data.layers[0]
    for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    for k, h in poses.items():
        dr = lay.frames.new(k).drawing; dr.add_strokes([10])
        for i, p in enumerate(dr.strokes[0].points): p.position, p.radius, p.opacity = (i / 9 - .5, h + i / 40, 0), .03, 1
        dr.tag_positions_changed()
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    if pas:
        F = list(poses)
        for k, e in zip(F, F[1:]): W.compute(o, k, e, {"step": pas, "live": True, "curve": (0, 0, 1, 1), "arc": 0.0, "sig": 0, "pts": None})
    return o
fr = lambda o, f: next(q for q in o.data.layers[0].frames if q.frame_number == f)
y = lambda o, f: round(float(np.mean([p.position[1] for p in fr(o, f).drawing.strokes[0].points])) - .1125, 3)
Y = lambda o: {f: y(o, f) for f, v in anim2d.keys(o).items() if v != "EMPTY"}
K = lambda o, w="FULL": [f for f, v in anim2d.keys(o).items() if v == w]
def leve(o, f, d=.5):
    dr = fr(o, f).drawing
    for p in dr.strokes[0].points: p.position = (p.position[0], p.position[1] + d, 0)
    dr.tag_positions_changed()
pres = lambda A, B: list(A) == list(B) and all(abs(A[k] - B[k]) < .02 for k in A)
L = lambda k, e, a, b: {f: a + (b - a) * (f - k) / (e - k) for f in range(k, e + 1)}
calme = lambda o: (W.check(o), W.check(o), W.check(o))
# répéter
o = neuf(); repetes.repeat(o, 0, 12, 2, True); calme(o); v0 = Y(o)
ok("deux tours de plus, posés à la suite", K(o) == [0, 6, 12, 13, 19, 25, 26, 32, 38], K(o))
ok("les poses sont le même dessin", liens.groups(o)[0] == [0, 13, 26] and liens.groups(o)[19] == [6, 19, 32], liens.groups(o).get(0))
ok("les intermédiaires aussi", liens.groups(o)[3] == [3, 16, 29] and pres({f: v0[f] for f in range(13)}, {f: v0[f + 13] for f in range(13)}), liens.groups(o).get(3))
ok("au repos, rien ne se refait en boucle", calme(o) == (0, 0, 0))
leve(o, 19); n = W.check(o); v = Y(o)
ok("corriger un tour corrige tous les autres", pres({f: v[f] for f in range(13)}, {**L(0, 6, 0, 1.5), **L(6, 12, 1.5, 3)}) and all(pres({f: v[f] for f in range(13)}, {f: v[f + d] for f in range(13)}) for d in (13, 26)), v)
ok("et tout reste lié", liens.groups(o)[3] == [3, 16, 29] and calme(o) == (0, 0, 0), liens.groups(o).get(3))
leve(o, 29, .3); W.check(o); v = Y(o)
ok("retoucher un intermédiaire en fait une pose dans tous les tours", all(f in K(o) for f in (3, 16, 29)) and liens.groups(o)[3] == [3, 16, 29], K(o))
ok("les deux moitiés se refont partout", pres({f: v[f] for f in range(7)}, {**L(0, 3, 0, 1.05), **L(3, 6, 1.05, 1.5)}) and pres({f: v[f] for f in range(7)}, {f: v[f + 26] for f in range(7)}) and calme(o) == (0, 0, 0), {f: v[f] for f in range(7)})
# réglages chez un jumeau
o = neuf(); repetes.repeat(o, 0, 12, 1, True); calme(o); W.apply([(o, 13, 19)], {"curve": (.7, 0, .84, 1), "pts": None}); calme(o); v = Y(o)
ok("régler le rythme du deuxième tour règle le premier", TL.read(o, 0)["curve"][:2] == (.7, 0) and pres({f: v[f] for f in range(7)}, {f: v[f + 13] for f in range(7)}) and v[3] < .4, (TL.read(o, 0)["curve"], v[3]))
# un tour change de durée
anim2d.shift(o, 14, 2); calme(o); v = Y(o)
ok("un tour rallongé se sépare, l'autre ne bouge pas", K(o)[:3] == [0, 6, 12] and [f for f in v if 13 <= f <= 21] == list(range(13, 22)) and liens.groups(o)[13] == [0, 13] and 3 not in liens.groups(o), (K(o), liens.groups(o).get(3)))
ok("chacun garde ses réglages, sans se disputer", calme(o) == (0, 0, 0) and TL.read(o, 13)["curve"] == TL.read(o, 0)["curve"])
W.apply([(o, 13, 21)], {"curve": (0, 0, 1, 1), "pts": None}); calme(o); ok("régler l'un ne change plus l'autre", TL.read(o, 0)["curve"][:2] == (.7, 0) and TL.read(o, 13)["curve"][:2] == (0, 0) and calme(o) == (0, 0, 0))
# le premier tour disparaît
o = neuf(); repetes.repeat(o, 0, 12, 2, True); calme(o); anim2d.drop(o, list(range(13))); calme(o); leve(o, 19); W.check(o); v = Y(o)
ok("premier tour effacé : les suivants se suivent encore", K(o) == [13, 19, 25, 26, 32, 38] and pres({f: v[f] for f in range(13, 26)}, {f: v[f + 13] for f in range(13, 26)}) and abs(v[16] - .75) < .02, v)
# rendre indépendant
o = neuf(); repetes.repeat(o, 0, 12, 1, True); calme(o); n = repetes.free(o, 13, 25); calme(o); leve(o, 19); W.check(o); v = Y(o)
ok("rendu indépendant : corriger ce tour ne touche plus l'autre", n == 3 and not liens.groups(o) and pres({f: v[f] for f in range(13)}, {**L(0, 6, 0, 1), **L(6, 12, 1, 3)}) and abs(v[16] - .75) < .02, (n, liens.groups(o), v))
o = neuf(); repetes.repeat(o, 0, 12, 1, True); calme(o); n = repetes.free(o, 19, 19); calme(o); leve(o, 19); W.check(o); v = Y(o)
ok("une seule pose rendue indépendante", n == 1 and liens.groups(o)[13] == [0, 13] and 6 not in liens.groups(o) and abs(v[3] - .5) < .02 and abs(v[16] - .75) < .02 and calme(o) == (0, 0, 0), v)
ok("sans rien de lié : rien à faire", repetes.free(neuf(), 0, 12) == 0)
# aller-retour
o = neuf({0: 0.0, 2: 1.0, 4: 3.0}, 0); repetes.back(o, 0, 5, True); v = Y(o)
ok("1-2-3-2-1", v == {0: 0, 2: 1, 4: 3, 6: 1, 8: 0} and liens.groups(o)[6] == [2, 6] and liens.groups(o)[8] == [0, 8], v)
o = neuf({0: 0.0, 2: 1.0, 4: 3.0}, 0); repetes.back(o, 0, 5, True, 3); ok("aller-retour trois fois : la jonction n'est pas doublée", list(Y(o).values()) == [0, 1, 3, 1] * 3 + [0] and list(Y(o)) == list(range(0, 26, 2)) and len(liens.groups(o)) == 13, Y(o))
o = neuf(); W.apply([(o, 0, 6), (o, 6, 12)], {}); calme(o); repetes.back(o, 0, 12, True, 2); calme(o); v = Y(o); ok("avec des intervalles aussi", pres(v, {f: v[f % 24] for f in range(49)}) and W.check(o) == 0, v)
o = neuf({0: 0.0, 1: 1.0, 4: 3.0}, 0); repetes.back(o, 0, 5, True); ok("chaque dessin garde sa durée", Y(o) == {0: 0, 1: 1, 4: 3, 6: 1, 9: 0}, Y(o))
o = neuf({0: 0.0, 2: 1.0, 4: 3.0, 6: 5.0}, 0); repetes.back(o, 0, 5, True); ok("la suite recule d'autant", Y(o) == {0: 0, 2: 1, 4: 3, 6: 1, 8: 0, 10: 5}, Y(o))
o = neuf(); W.apply([(o, 0, 6)], {"curve": (.7, 0, .84, 1), "pts": None}); calme(o); repetes.back(o, 0, 12, True); n = calme(o); v = Y(o)
ok("avec des intervalles : le retour est l'aller à l'envers", K(o) == [0, 6, 12, 18, 24] and pres(v, {f: v[24 - f] for f in range(25)}) and n == (0, 0, 0), (K(o), n, v))
ok("un seul dessin pour l'aller et le retour", liens.groups(o)[3] == [3, 21] and liens.groups(o)[9] == [9, 15], liens.groups(o).get(3))
ok("la courbe du retour se lit à l'envers", [round(x, 2) for x in TL.read(o, 18)["curve"]] == [.16, 0, .3, 1], TL.read(o, 18)["curve"])
leve(o, 18); W.check(o); v = Y(o); ok("corriger au retour corrige l'aller", abs(v[6] - 1.5) < .02 and pres(v, {f: v[24 - f] for f in range(25)}) and calme(o) == (0, 0, 0), v)
W.apply([(o, 18, 24)], {"curve": (.16, 0, .3, 1), "pts": None}); calme(o); ok("régler le retour règle l'aller à l'envers", [round(x, 2) for x in TL.read(o, 0)["curve"]] == [.7, 0, .84, 1], TL.read(o, 0)["curve"])
leve(o, 21, .4); W.check(o); v = Y(o); ok("un intermédiaire retouché au retour devient une pose à l'aller", {3, 21} <= set(K(o)) and pres(v, {f: v[24 - f] for f in range(25)}) and calme(o) == (0, 0, 0), (K(o), v))
repetes.repeat(o, 0, 24, 1, True); n = calme(o); v = Y(o); ok("puis répété : tout se tient", pres({f: v[f] for f in range(25)}, {f: v[f + 25] for f in range(25)}) and liens.groups(o)[4] == [4, 20, 29, 45] and calme(o) == (0, 0, 0), (n, liens.groups(o).get(4)))
o = neuf(pas=2); repetes.back(o, 0, 14, True); calme(o); ok("dessin tenu au sommet : il l'est autant", K(o)[2:4] == [12, 14] and K(o)[-1] == 26 and Y(o)[14] == 3 and liens.groups(o)[16] == [10, 16] and calme(o) == (0, 0, 0), (K(o), K(o, "TWEEN")))
o = neuf(); repetes.back(o, 0, 12, False); calme(o); v = Y(o); leve(o, 18); W.check(o); ok("sans lien : des copies à part, qui se recalculent seules", not liens.groups(o) and pres(v, {f: v[24 - f] for f in range(25)}) and abs(y(o, 6) - 1) < .02 and abs(y(o, 21) - .75) < .02, (liens.groups(o), Y(o)))
o = neuf(); sc.ak_lies = False; repetes.repeat(o, 0, 12, 1, False); calme(o); leve(o, 19); W.check(o); ok("répéter sans lien : comme avant", not liens.groups(o) and abs(y(o, 6) - 1) < .02 and abs(y(o, 16) - .75) < .02); sc.ak_lies = True
# paires réglées à la main
o = neuf()
for k, n in ((0, ties.LINK), (6, ties.MARKS[1] if ties.MARKS[1] != ties.LINK else ties.MARKS[0])): (fr(o, k).drawing.attributes.get(n) or fr(o, k).drawing.attributes.new(n, "INT", "CURVE")).data[0].value = 1
W.check(o); repetes.back(o, 0, 12, True); calme(o); leve(o, 6); W.check(o); v = Y(o); ok("paires réglées à la main : le retour les suit", pres(v, {f: v[24 - f] for f in range(25)}) and abs(v[21] - .75) < .02, v)
# ce qui modifie tout un calque
o = neuf(); repetes.repeat(o, 0, 12, 1, True); calme(o); a = y(o, 6); from mathutils import Vector; pivot_place._drawing(o, Vector((0, .25, 0))); ok("déplacer l'ancrage ne compte qu'une fois un dessin lié", abs(a - y(o, 6) - .25) < 1e-3 and abs(a - y(o, 19) - .25) < 1e-3, (a, y(o, 6)))
o = neuf({}, 0); lay = o.data.layers[0]
for k in (0, 5):
    dr = lay.frames.new(k).drawing; dr.add_strokes([24]); s = dr.strokes[0]; s.cyclic = True
    for i, p in enumerate(s.points): p.position, p.radius, p.opacity = (np.cos(i / 24 * 6.2832) + k / 20, np.sin(i / 24 * 6.2832), 0), .03, 1
    dr.tag_positions_changed()
repetes.repeat(o, 0, 9, 1, True); sc.frame_set(0); sc.ak_pot.frames = "ALL"; bucket.pour(bpy.context, o, (0, 0)); ok("le pot remplit une seule fois un dessin lié", [len(bucket.groups(fr(o, k).drawing)) for k in (0, 5, 10, 15)] == [1] * 4, [len(bucket.groups(fr(o, k).drawing)) for k in (0, 5, 10, 15)]); sc.ak_pot.frames = "ONE"
# copier, coller, cadence, enregistrer
o = neuf(); repetes.back(o, 0, 12, True); calme(o); bpy.ops.wm.save_as_mainfile(filepath=os.environ["AK_OUT"] + "/dessins_lies.blend"); bpy.ops.wm.open_mainfile(filepath=os.environ["AK_OUT"] + "/dessins_lies.blend")
sc = bpy.context.scene; o = bpy.data.objects["D"]; ok("rouvert : toujours liés, et toujours au repos", liens.groups(o)[3] == [3, 21] and calme(o) == (0, 0, 0)); leve(o, 24); W.check(o); ok("et ils se corrigent ensemble", abs(y(o, 0) - .5) < .02 and pres(Y(o), {f: Y(o)[24 - f] for f in range(25)}))
from bl_ext.user_default.nemo_kit import cadence
cadence.set_fps(sc, 50)
calme(o); v = Y(o); m = max(v); ok("changer la cadence garde les liens", len(liens.groups(o)) > 3 and calme(o) == (0, 0, 0), (K(o), len(liens.groups(o))))
