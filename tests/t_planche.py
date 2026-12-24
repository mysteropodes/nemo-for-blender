"""La planche, sans fenêtre : une carte par dessin, poser en lié ou en copie, mettre de côté, nommer, poser sur un autre calque, et les compos posées"""
import sys, os, time; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, comp, comp_layer, couleur, liens, paint, planche as P, planche_traits as V, temps_lecture, tween as W, tween_lu
compo(960, 540); sc.ak_2d = True; sc.frame_end = 60; C = bpy.context
def rond(cx, cy, rx, ry, n=30): t = np.linspace(0, 2 * np.pi, n, endpoint=False); return np.c_[cx + np.cos(t) * rx, cy + np.sin(t) * ry]
def calque(poses, nom="Dessin", cote=()):
    o = paint.new_layer(C, nom); L = o.data.layers[0]; [L.frames.remove(f) for f in [q.frame_number for q in L.frames]]
    for k, Q in poses.items():
        dr = L.frames.new(k).drawing; dr.add_strokes([len(q) for q in Q]); dr.set_types(type="POLY", indices=list(range(len(Q))))
        for s, q in zip(dr.strokes, Q):
            s.material_index, s.cyclic = 0, True
            for p, v in zip(s.points, q): p.position, p.radius, p.opacity = (*v, 0), .03, 1
        dr.tag_positions_changed()
    anim2d.touch(o); return o
fr = lambda o: [(c.frames, c.aside, c.name) for c in P.cards(o)]
pts = lambda o, f: [len(s.points) for s in bucket.shown(o.data.layers[0], f).strokes]
A, B, D = [rond(-2, 0, 1, 1)], [rond(0, 0, 1, .5, 20)], [rond(2, 0, .5, 1, 16)]
# l'image d'une vignette
im = V.picture([("FILL", [rond(0, 0, 1, 1), rond(0, 0, .4, .4)], (1, 0, 0, 1)), ("LINE", rond(0, 0, 1, 1), np.full(30, .05), True, (1, 1, 1, 1))], (-1.2, -1.2, 2.4), 60)
ok("aplat rouge, trou au milieu, trait blanc, dehors vide", tuple(im[30, 47].round(2)) == (1, 0, 0, 1) and im[30, 30, 3] == 0 and im[30, 55].min() > .8 and im[2, 2, 3] == 0, (im[30, 47], im[30, 30], im[30, 55]))
aire = float(V.picture([("FILL", [rond(0, 0, 1, 1, 200)], (1, 1, 1, 1))], (-1.2, -1.2, 2.4), 100)[..., 3].mean()) * 2.4 ** 2; ok("la surface est juste", abs(aire - np.pi) < .01, aire)
# les cartes
o = calque({0: A, 8: B, 16: D}); W.apply([(o, 0, 8)], {}); ok("trois dessins, les intermédiaires ne comptent pas", fr(o) == [([0], None, ""), ([8], None, ""), ([16], None, "")], fr(o))
L = P.cards(o); ok("poser un dessin lié", P.put(o, 24, o, L[0]) and 24 in liens.groups(o)[0] and fr(o)[0][0] == [0, 24], (fr(o), liens.groups(o))); ok("il ne lance pas d'intervalle à lui", tween_lu.read(o, 24)["step"] == 0 and tween_lu.read(o, 0)["step"] == 1, (tween_lu.read(o, 24), tween_lu.read(o, 0)))
ok("déjà là : rien", not P.put(o, 24, o, P.cards(o)[0]))
P.put(o, 30, o, P.cards(o)[1], False); ok("poser une copie : une seule carte, pas de lien", fr(o)[1][0] == [8, 30] and 30 not in liens.groups(o), fr(o))
P.put(o, 16, o, P.cards(o)[0]); ok("le dessin remplacé est mis de côté", pts(o, 16) == [30] and fr(o)[-1] == ([], 0, ""), fr(o))
P.put(o, 24, o, P.cards(o)[1]); ok("un dessin encore posé ailleurs ne l'est pas", len([c for c in P.cards(o) if not c.frames]) == 1, fr(o))
P.rename(o, P.cards(o)[-1], "Bouche O"); ok("nommer un dessin mis de côté", fr(o)[-1][2] == "Bouche O", fr(o))
P.put(o, 40, o, P.cards(o)[-1]); ok("le reposer : son nom vient avec lui, la carte n'est plus de côté", pts(o, 40) == [16] and fr(o)[-1] == ([40], None, "Bouche O"), fr(o))
P.rename(o, P.cards(o)[0], "A"); ok("nommer un dessin lié", fr(o)[0][2] == "A" and P.name_of(o.data, P.at(o.data, 16)) == "A", fr(o))
f = 4; P.put(o, f, o, next(c for c in P.cards(o) if c.name == "Bouche O")); W.check(o); q = tween_lu.spans(o)[0]
ok("dans un intervalle : il se coupe en deux", (0, 4) == q[0][:2] and (4, 8) == q[1][:2] and len(q[0][2]) == 3 and len(q[1][2]) == 3, q)
P.rename(o, P.cards(o)[0], ""); ok("retirer un nom", fr(o)[0][2] == "", fr(o))
# un autre calque
b = calque({0: B}, "Autre"); P.put(b, 5, o, next(c for c in P.cards(o) if c.name == "Bouche O")); ok("poser sur un autre calque, avec son nom", pts(b, 5) == [16] and fr(b) == [([0], None, ""), ([5], None, "Bouche O")] and pts(b, 0) == [20], fr(b))
g = P.gather([anim2d.pack(P.at(o.data, 0)[0]), anim2d.pack(P.at(o.data, 40)[0])]); b2 = calque({0: B}, "Trois"); anim2d.blank(b2, 3); anim2d.unpack(P.at(b2.data, 3)[0], g); ok("plusieurs sous-calques en un dessin", pts(b2, 3) == [30, 16], pts(b2, 3))
o2 = o.copy(); o2.data = o.data.copy(); C.scene.collection.objects.link(o2); ok("dupliquer le calque : sa réserve se sépare", P.shelf(o2, True) != P.shelf(o) and P.shelf(o2) is not None)
bpy.data.objects.remove(o2)
# la couleur se voit dans la vignette
sc.ak_pot.apart = True; h = calque({0: A, 8: B}, "Tête"); n0 = P.cards(h)[0].look; r = bucket.pour(C, h, (-2, 0)); n = P.cards(h)[0]; ok("la couleur est dans la vignette", n.look != n0 and [s[0] for s in n.shapes()] == ["FILL", "LINE"], (r, n.shapes()[:1])); ok("elle ne change pas la carte", len(P.cards(h)) == 2)
# enregistrer et rouvrir
nom = o.name; p = OUT + "/planche.blend"; avant = fr(o); P.put(o, 30, o, P.cards(o)[0]); P.put(o, 8, o, P.cards(o)[0]); avant = fr(o); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p); sc = bpy.context.scene; C = bpy.context; o = sc.objects[nom]; ok("rouvert : la même planche", fr(o) == avant and any(c.aside is not None for c in P.cards(o)), (avant, fr(o)))
k = next(c for c in P.cards(o) if c.aside is not None); P.forget(o, k); ok("enlever de la planche", all(c.aside is None for c in P.cards(o)))
# une compo posée
bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT"); sc = bpy.context.scene; sc.frame_end = 60; C = bpy.context; m = calque({0: A, 5: B, 10: D}, "Bouche"); bouche = sc
bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT"); sc = bpy.context.scene; sc.frame_end = 60; C = bpy.context; k = comp_layer.place(C, bouche, frame=0); ok("une carte par dessin de la compo", [c.frames for c in P.comp_cards(k)] == [[0], [5], [10]], [c.frames for c in P.comp_cards(k)])
im = lambda: [temps_lecture.image(k, f, sc) for f in (0, 3, 7, 8, 12, 19, 20, 40)]; P.hold(k, sc, 8, 0); ok("à partir de l'image 8, la première bouche ; avant, rien ne change", im() == [0, 3, 7, 0, 0, 0, 0, 0], im())
P.hold(k, sc, 20, 10); ok("tenue jusqu'au changement suivant", im() == [0, 3, 7, 0, 0, 0, 10, 10], im()); P.hold(k, sc, 12, 5); ok("un changement entre deux", im() == [0, 3, 7, 0, 5, 5, 10, 10], im())
sc.frame_set(12); L = P.comp_cards(k); ok("la carte affichée", P.now(k, L, sc) is L[1])
q = [x for x in sc.objects if anim2d.drawn(x)][0]; dg = C.evaluated_depsgraph_get()
z = calque({f: [rond(f * .01, 0, 1, 1, 60) for _ in range(12)] for f in range(100)}, "Cent"); t0 = time.time(); L = P.cards(z); t1 = time.time(); S = [c.shapes() for c in L]; t2 = time.time(); [V.picture(s, (-1.2, -1.2, 2.4), 112) for s in S[:20]]; t3 = time.time()
T_ = V; noir, blanc = [[("LINE", [], [], False, (.05, .05, .06, 1))]], [[("LINE", [], [], False, (1, 1, 1, 1))]]
ok("encre noire sur papier : le fond de la compo", T_.ground((.98, .96, .9, 1), noir)[:3] == (.98, .96, .9), T_.ground((.98, .96, .9, 1), noir))
ok("encre noire sur fond foncé : un papier clair", T_.ground((.16, .16, .16, 1), noir) == T_.PAPER); ok("encre blanche sur fond foncé : il reste foncé", max(T_.ground((.16, .16, .16, 1), blanc)[:3]) < .2)
ok("encre blanche sur papier : un fond foncé", T_.ground((.98, .96, .9, 1), blanc) == T_.DARK); ok("rien de dessiné : foncé", max(T_.ground((0, 0, 0, 1), [])[:3]) < .2)
print("NOTE cent dessins de douze traits : lus en", round((t1 - t0) * 1e3), "ms, formes", round((t2 - t1) * 1e3), "ms, une vignette", round((t3 - t2) / 20 * 1e3, 1), "ms")
print("FIN")
