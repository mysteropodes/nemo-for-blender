"""Les crayons d'animation et l'encrage, sans fenêtre : les images des mines, la coupe aux demi-tours, les traits qui se croisent, un vieux dessin qui ne change pas, le rendu"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import types, numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, paint, traits_pose as tp, brosses as br, brosse_mines as mi, brosse_motifs as mo, brosse_texture as tx, brosse_trait as bt, brosses_animation as an
C, s = bpy.context, sc; NOIR = (0, 0, 0); LIGNE = lambda y, a=40, b=440: np.c_[np.linspace(a, b, 120), np.full(120, float(y))]; COL = lambda x, a=20, b=250: np.c_[np.full(120, float(x)), np.linspace(a, b, 120)]


def neuf():
    compo(480, 270, (1, 1, 1)); s.view_settings.view_transform = "Standard"; s.frame_set(1); o = paint.new_layer(C); C.view_layer.update(); return o


def geste(o, Q, n, r=12, col=NOIR, a=1.0, f=1.0):
    go, home = tp.plane(o, s); k = abs(o.matrix_world.to_2x2().determinant()) ** .5; d = bucket.shown(o.data.layers[0], 1); i = len(d.strokes)
    g = types.SimpleNamespace(P=list(Q), F=[f] * len(Q), H=list(np.arange(len(Q)) * .01), r=r / tp.PX / k, wide=tp.PX * k, home=home, kind="BRUSH", closed=False)
    t = br.start(types.SimpleNamespace(color=col, strength=a)); t.b, t.seed = bt.modele(n), 7; t.color = col; t.write(d, i, g, True); anim2d.touch(o); C.view_layer.update(); return range(i, len(d.strokes))


def clair(px, x0, x1, y0, y1): return np.array([[px(x, 269 - y)[:3] for x in range(x0, x1)] for y in range(y0, y1)], float)


# ---- les images
for n in mi.MINES:
    e = mo.encre(n); w = np.abs(np.diff(e, axis=1)).mean(0)
    ok(f"{n} : de 0 à 1, sans couture, éteinte aux bords", e.shape == (mi.HAUT, mi.LONG) and e.min() >= 0 and e.max() <= 1 and .15 < e.mean() < .95 and np.abs(e[:, 0] - e[:, -1]).mean() <= w.max() * 1.2 + .01 and e[[0, -1]].mean() * 2 < e[40:56].mean(), (round(float(e.mean()), 2), round(float(e[[0, -1]].mean()), 2)))
# le modèle de base du motif n'a pas bougé : une brosse de la 0.8.4 garde sa texture au bit près
import zlib; ok("le papier de la 0.8.4 est le même", mo._bruit is mi.bruit and "papier" in mo.MATIERES and mo.encre("papier").shape == (256, 1024))
# ---- la coupe
zig = np.array([(40 + 6 * i, 40 if i % 2 else 200) for i in range(12)], float); h = np.linspace(0, 11, 400); Z = np.c_[np.interp(h, range(12), zig[:, 0]), np.interp(h, range(12), zig[:, 1])]; U, V = np.ones(400), np.zeros(400)
L = bt.habille(Z, U, V, 10, 1, bt.modele("Crayon couché"), 3); ok("des hachures larges : un trait par aller", len(L) == 11, len(L)); ok("chaque bout s'éteint", all(a[0] < .3 and a[-1] < .3 and a.max() > .5 for _q, _r, a in L[1:-1]), [round(float(q[2][0]), 2) for q in L])
a = np.linspace(0, 6.2, 400); ok("un rond ne se coupe pas", len(bt.habille(np.c_[200 + 60 * np.cos(a), 150 + 60 * np.sin(a)], U, V, 5, 1, bt.modele("Crayon d'animation"), 3)) == 1); ok("une plume ne se coupe jamais", len(bt.habille(Z, U, V, 10, 1, bt.modele("Plume G"), 3)) == 1)
q = [bt.habille(Z[:k], U[:k], V[:k], 10, 1, {**bt.modele("Crayon d'animation"), "debut": 0, "fin": 0}, 3) for k in (200, 300)]; ok("ce qui est déjà tracé ne bouge plus", all(np.allclose(a[0], b[0]) for a, b in zip(q[0][:-1], q[1])))
ok("le grain ne glisse pas quand la main appuie plus", tx.poses([(LIGNE(60), np.full(120, 5.0))], bt.modele("Mine 6B"), 1 / 32, 4) == tx.poses([(LIGNE(60), np.full(120, 5.4))], bt.modele("Mine 6B"), 1 / 32, 4) != tx.poses([(LIGNE(60), np.full(120, 5.0))], bt.modele("Mine 6B"), 1 / 32, 5))
# ---- un calque sans mine garde son affichage
br.pick(br._word("Encre")); o = neuf(); geste(o, LIGNE(60), "Craie grasse"); ok("une matière de la 0.8.4 garde son affichage", o[paint.ENCRE] == tx.GROUP and not o.material_slots[0].material.use_transparency_overlap)
# ---- les croisements
geste(o, LIGNE(130), "Crayon de rough", 14); m = o.material_slots[0].material; ok("une mine sur ce calque : l'affichage passe à celui des mines", o[paint.ENCRE] == tx.CROISE and tx.CROISE in o.modifiers[paint.MOD].node_group.name and m.use_transparency_overlap)
o = neuf(); geste(o, LIGNE(80), "Encre", 16, (1, 0, 0)); geste(o, LIGNE(180), "Encre", 16, (0, 0, 1), .5); geste(o, COL(120), "Crayon de rough", 16); geste(o, COL(300), "Encre", 16, (0, .8, 0), .5); px = rendu("ba_croise")
A = clair(px, 108, 132, 70, 90); ok("sous le crayon, le trait rouge se voit encore dans les creux", (A[..., 0] > A[..., 2] + 40).mean() > .25 and not (A.min(-1) > 245).any(), ((A[..., 0] > A[..., 2] + 40).mean(), (A.min(-1) > 245).mean()))
B = clair(px, 215, 260, 175, 185); ok("un trait simple à demi transparent reste uni", B.std((0, 1)).max() < 2, B.std((0, 1))); D = clair(px, 295, 305, 175, 185).mean((0, 1)), clair(px, 295, 305, 130, 140).mean((0, 1)); ok("et laisse voir celui d'en dessous", np.abs(D[0] - D[1]).max() > 20, D)
# ---- toutes se voient ; appuyer fonce
o = neuf(); [geste(o, LIGNE(14 + 15 * i, 40, 210), n, 5) for i, n in enumerate(an.MODELES)]; [geste(o, LIGNE(14 + 15 * i, 260, 430), n, 5, f=.35) for i, n in enumerate(an.CRAYONS)]; px = rendu("ba_toutes")
G = {n: (255 - clair(px, 60, 190, 8 + 15 * i, 20 + 15 * i)).mean() for i, n in enumerate(an.MODELES)}; ok("toutes se voient au rendu", min(G.values()) > 4, {k: round(float(v)) for k, v in G.items()})
W = {n: (255 - clair(px, 280, 410, 8 + 15 * i, 20 + 15 * i)).mean() for i, n in enumerate(an.CRAYONS)}; ok("un crayon qui appuie moins est plus clair", all(W[n] < G[n] * .85 for n in W), {n: round(float(W[n] / G[n]), 2) for n in W})
br.pick(br.PLAIN)
print("FIN")
