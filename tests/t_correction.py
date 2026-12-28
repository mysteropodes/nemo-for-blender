"""Corriger un dessin et reporter la correction sur les autres : traits déplacés, gommés, recolorés, ajoutés ; chaque dessin garde sa pose, et un dessin non visé ne change pas"""
import sys, os, math; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import correction as K, paint
from tetes import *
compo(480, 270); sc.ak_2d = True
POSES = [(0, 0, 0, 1), (.9, .3, .35, 1), (1.7, .9, -.4, 1.2), (2.4, 0, .8, .9)]     # place, angle et échelle de la tête à chaque dessin
def neuf(noms=(1, 5, 9, 13)):
    for q in [q for q in sc.objects if q.type == "GREASEPENCIL"]: bpy.data.objects.remove(q)
    o = paint.new_layer(bpy.context, "D")
    for lay in o.data.layers:
        for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    for f, p in zip(noms, POSES): pose(o, f, p)
    bpy.context.view_layer.objects.active = o; o.select_set(True); return o
fr = lambda f: next(q for q in o.data.layers[0].frames if q.frame_number == f).drawing
lit = lambda f: [np.array([p.position[:2] for p in s.points]) for s in fr(f).strokes]
def corrige(geste, f=1, vers=(5, 9, 13), **k):
    """Le geste sur le dessin f, puis le report"""
    dr = fr(f); av = K.copie(dr); K.marque(dr); geste(dr); C, N = K.compare(av[0] and av[1], K.lit(dr)); n = [K.reporte(fr(q), av, C, N, **k) for q in vers]; K.demarque(dr); return C, N, n
def met(dr, i, P):
    for p, v in zip(dr.strokes[i].points, P): p.position = (*v, 0)
    dr.tag_positions_changed()
ecart = lambda f, i, P: float(np.abs(lit(f)[i] - va(P, POSES[(1, 5, 9, 13).index(f)])).max())

o = neuf(); C, N, n = corrige(lambda dr: None); ok("rien de changé : rien de reporté", not C and not N and all(k == (0, 0) for k in n), (len(C), len(N), n))
ok("les repères sont repartis", not any(q.name.startswith("ak_corr") for q in fr(1).attributes))
o = neuf(); avant = lit(9); haut = TETE[1] + (0, .2); C, N, n = corrige(lambda dr: met(dr, 1, haut)); E = [ecart(f, 1, haut) for f in (5, 9, 13)]
ok("un œil monté : il monte partout, dans l'axe de chaque tête", list(C) == [1] and max(E) < .03, [round(e, 3) for e in E]); ok("les autres traits ne bougent pas du tout", all(np.array_equal(x, y) for k, (x, y) in enumerate(zip(avant, lit(9))) if k != 1))
o = neuf(); bosse = TETE[0] * (1 + .25 * np.exp(-((a - 1.2) / .25) ** 2))[:, None]; corrige(lambda dr: met(dr, 0, bosse)); E = [ecart(f, 0, bosse) for f in (5, 9, 13)]
ok("une bosse sculptée sur le contour : au même endroit de la tête", max(E) < .06, [round(e, 3) for e in E])
o = neuf(); C, N, n = corrige(lambda dr: dr.remove_strokes(indices=[4])); ok("un trait supprimé l'est partout", [len(fr(f).strokes) for f in (5, 9, 13)] == [5] * 3 and max(ecart(f, 4, TETE[5]) for f in (5, 9, 13)) < 1e-5, n)
def gomme(dr):
    """Ce que fait la gomme : le milieu de la bouche s'en va, il en reste deux bouts"""
    src = K.take(dr, [3]); m = dict(src["attrs"]); k = list(range(8)), list(range(16, 24)); dr.remove_strokes(indices=[3])
    for w in k: K.add(dr, {"sizes": [8], "attrs": {n: (t, d, v[w] if d == "POINT" else v) for n, (t, d, v) in m.items()}})
o = neuf(); C, N, n = corrige(gomme); L = lit(9); p = POSES[2]; ok("un trait gommé au milieu : deux bouts partout", [len(fr(f).strokes) for f in (5, 9, 13)] == [7] * 3 and not N, ([len(fr(f).strokes) for f in (5, 9, 13)], len(N)))
D = [np.abs(np.array([q[0], q[-1]]) - va(TETE[3][[x, y]], p)).max() for q, (x, y) in zip(L[3:5], ((0, 7), (16, 23)))]; ok("coupés au même endroit, et à leur rang", max(D) < .04, np.round(D, 3))
def ouvre(dr):
    """Un quart du contour fermé s'en va, à cheval sur son départ"""
    src = K.take(dr, [0]); w = list(range(6, 42)); dr.remove_strokes(indices=[0]); r = K.add(dr, {"sizes": [36], "attrs": {n: (t, d, v[w] if d == "POINT" else v) for n, (t, d, v) in src["attrs"].items()}}); dr.strokes[r[0]].cyclic = False
o = neuf(); C, N, n = corrige(ouvre); s = fr(9).strokes[0]; L = lit(9)[0]; e = np.abs(L[[0, -1]] - va(rond[[6, 41]], POSES[2])).max(); ok("un contour ouvert à la gomme s'ouvre au même endroit", not s.cyclic and len(fr(9).strokes) == 6 and e < .06, (len(L), round(float(e), 3)))
def rouge(dr):
    for q in dr.strokes[3].points: q.vertex_color, q.radius = (1, 0, 0, 1), .06
o = neuf(); corrige(rouge); s = fr(13).strokes[3]; ok("couleur et épaisseur", all(abs(q.radius - .06) < 1e-3 and tuple(np.round(q.vertex_color, 2)) == (1, 0, 0, 1) for q in s.points) and tuple(fr(13).strokes[0].points[0].vertex_color)[0] == 0, (tuple(s.points[3].vertex_color), round(s.points[3].radius, 4), round(s.points[0].radius, 4), tuple(fr(13).strokes[0].points[0].vertex_color)))
NEZ = seg((0, .1), (.1, -.1), 9)
def nez(dr):
    dr.add_strokes([9]); met(dr, len(dr.strokes) - 1, NEZ)
    for q in dr.strokes[-1].points: q.radius, q.opacity = .03, 1
o = neuf(); C, N, n = corrige(nez); E = [ecart(f, 6, NEZ) for f in (5, 9, 13)]; ok("un trait ajouté prend sa place dans chaque pose", len(N) == 1 and max(E) < .05, [round(q, 3) for q in E])
o = neuf(); base = lit(5)[1]; corrige(lambda dr: met(dr, 1, haut), force=.5); d = np.linalg.norm((lit(5)[1] - base).mean(0)); ok("à moitié", abs(d - .1) < .01, round(float(d), 3))
o = neuf(); av = lit(13); corrige(lambda dr: met(dr, 1, haut), vers=(5,)); ok("un dessin non visé ne change pas", all(np.array_equal(x, y) for x, y in zip(av, lit(13))))
# des dessins refaits à la main : tremblés, dans un autre ordre, avec d'autres points, un trait dessiné à l'envers
g = np.random.default_rng(4); ORDRE = [3, 0, 5, 1, 4, 2]
def main(q, n, boucle):
    """Le même trait, redessiné par une autre main"""
    q = np.r_[q, q[:1]] if boucle else q; t = np.linspace(0, len(q) - 1, n, endpoint=not boucle); q = np.c_[[np.interp(t, range(len(q)), q[:, k]) for k in (0, 1)]].T
    s = np.linspace(0, 2 * math.pi, n); return q + .018 * np.c_[np.sin(3 * s + g.uniform(0, 6)), np.sin(4 * s + g.uniform(0, 6))]
def refaits(f, p):
    L = [main(TETE[i], n, i < 3) for i, n in zip(ORDRE, (17, 61, 15, 30, 40, 33))]; L[4] = L[4][::-1]
    lay = o.data.layers[0]; lay.frames.remove(f); dr = lay.frames.new(f).drawing; dr.add_strokes([len(q) for q in L]); dr.set_types(type="POLY")
    for s, q, i in zip(dr.strokes, L, ORDRE):
        for k, v in zip(s.points, va(q, p)): k.position, k.radius, k.opacity = (*v, 0), .03, 1
        s.cyclic = i < 3
o = neuf()
for f, p in zip((5, 9, 13), POSES[1:]): refaits(f, p)
base = {f: lit(f) for f in (5, 9, 13)}
def tout(dr): met(dr, 1, haut); met(dr, 0, bosse); dr.remove_strokes(indices=[5]); src = K.take(dr, [4]); dr.remove_strokes(indices=[4]); K.add(dr, {"sizes": [12], "attrs": {n: (t, d, v[:12] if d == "POINT" else v) for n, (t, d, v) in src["attrs"].items()}})
corrige(tout); D = []
for f, p in zip((5, 9, 13), POSES[1:]):
    L = lit(f); c, s = math.cos(-p[2]) / p[3], math.sin(-p[2]) / p[3]; chez = lambda P: np.c_[(P[:, 0] - p[0]) * c - (P[:, 1] - p[1]) * s, (P[:, 0] - p[0]) * s + (P[:, 1] - p[1]) * c]
    oeil = chez(L[2]).mean(0) - chez(base[f][3]).mean(0); r = np.linalg.norm(chez(L[1]), axis=1); k = np.argmax(r); w = chez(L[1])[k]; o_ = chez(L[3]); D.append((len(L), np.abs(oeil - (0, .2)).max(), r.max(), abs(math.atan2(w[1], w[0]) - 1.2), np.abs(np.sort(o_[[0, -1], 1]) - (.75, .75 + .75 * 11 / 23)).max()))
ok("dessins refaits à la main : cinq traits, l'œil monté", all(d[0] == 5 and d[1] < .03 for d in D), np.round(D, 3)); ok("la bosse au même endroit de la tête", all(1.2 < d[2] < 1.3 and d[3] < .12 for d in D)); ok("l'oreille coupée au même endroit, même tracée à l'envers", all(d[4] < .06 for d in D))
# par la commande : les intervalles suivent, un dessin lié n'est corrigé qu'une fois, et le mode édition de Blender convient
from bl_ext.user_default.nemo_kit import cases, correction_ui as U, liens, tween
def do(k, **q):
    try: return bpy.ops.nemo_kit.correction(do=k, **q)
    except RuntimeError as e: return str(e)
o = neuf(); cases.span = None; tween.apply([(o, 1, 5)], {"step": 1, "live": True}); milieu = len(fr(3).strokes); liens.put(o, 13, 17); sc.frame_end = 20; sc.frame_set(3)
r = do("START"); ok("sur un intervalle : refusé", r != {"FINISHED"} and not U.en_cours(o), r)
sc.frame_set(1); do("START"); ok("sans cases choisies : tout le calque, un dessin lié une fois", U.en_cours(o)["vers"] == [5, 9, 13], U.en_cours(o)["vers"])
bpy.ops.object.mode_set(mode="EDIT"); s = fr(1).strokes
for i, q in enumerate(s): q.select = i in (4, 5)
bpy.ops.grease_pencil.delete(); nez(fr(1)); r = do("APPLY"); mode = bpy.context.mode; bpy.ops.object.mode_set(mode="OBJECT"); L = [len(fr(f).strokes) for f in (1, 5, 9, 13, 17)]
ok("en mode édition : oreilles effacées et nez ajouté partout", r == {"FINISHED"} and mode == "EDIT_GREASE_PENCIL" and L == [5] * 5, (r, mode, L)); tween.check(o); ok("les intervalles sont refaits d'après les dessins corrigés", milieu == 6 and len(fr(3).strokes) == 5, (milieu, len(fr(3).strokes)))
ok("aucun repère ne reste", not any(a.name.startswith("ak_corr") for f in o.data.layers[0].frames for a in f.drawing.attributes))
sc.frame_set(5); do("START"); met(fr(5), 0, va(rond * 1.2, POSES[1])); do("APPLY", fondu=True); R = [np.linalg.norm(lit(f)[0] - lit(f)[0].mean(0), axis=1).mean() / p[3] for f, p in zip((9, 13), POSES[2:])]; ok("de moins en moins loin", 1.2 > R[0] > R[1] + .04 > 1.04, np.round(R, 3))
