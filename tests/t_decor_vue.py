"""Point de vue sur le décor en perspective : le calcul, l'aller-retour, le dessin et ses aplats qui suivent, l'œil tiré, l'enregistrement, la vitesse"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import time, numpy as np
from bl_ext.user_default.nemo_kit import guides2d as g, guides_decor as gd, guides_vue as gv, perspective as pp, perspective_suit as ps, perspective_vue as pv, strokes2d as st
from bl_ext.user_default.nemo_kit.traits_pose import write
near = lambda a, b, e=.05: np.allclose(np.asarray(a, float), np.asarray(b, float), atol=e)
s = bpy.context.scene; compo(1920, 1080); f, d, r = s.ak_flot, s.ak_perspective, s.ak_regard
# le calcul
for sorte, n in (("ROOM", "1"), ("ROOM", "2"), ("ROOM", "3"), ("STREET", "1"), ("BUILD", "2"), ("BUILD", "3")):
    D = pp.croquis(sorte, 1920, 1080, n); mot = f"{sorte} {n}"; a = pv.angles(D); q = pv.pivot(D); E = pv.regarde(D, *a, q)
    ok(mot + " : revu du même endroit, rien ne bouge", near(E.V[:E.n], D.V[:D.n], .01) and near(E.bas, D.bas, 1e-6) and E.n == D.n)
    pire, taille = 0, 0
    for p in (-60, -14, -1, 0, 5, 30, 62, 75):
        for t in (15, 45, 75):
            for c in (0, 20, -45):
                E = pv.regarde(D, p, t, c, q)
                if E is None: pire = 1e9; continue
                b = pv.angles(E); pire = max(pire, abs(b[0] - p) if p else abs(b[0]) - .3, abs(b[2] - c), 0 if n == "1" else abs(b[1] - t)); taille = max(taille, np.abs((E.haut - E.bas) - (D.haut - D.bas)).max())
                R = pv.regarde(E, *a, pv.pivot(E, q)); pire = max(pire, np.abs(R.haut - D.haut).max(), np.abs(R.V[:R.n] - D.V[:R.n]).max() / 100)
    ok(mot + " : 72 points de vue, les angles demandés, et retour au même endroit", pire < .01, pire); ok(mot + " : le décor garde ses mesures", taille < 1e-6, taille)
    H = [pv.regarde(D, p, a[1], 0, q).oeil for p in range(-14, 76, 4)]; ok(mot + " : plus il plonge, plus l'œil est haut ; jamais sous le sol", (np.maximum.accumulate(H) - H).max() < .05 and H[0] > .1, H)
    for p in (-14, 30, 62):
        E = pv.regarde(D, p, a[1], 0, q); C = pp.camera(E); z = pp.lieu(C, E.attache()); ok(f"{mot}, à {p}° : le pied du décor reste dans l'image", z is not None and 0 < z[1] < 1080, z)
        S_ = np.random.default_rng(1).uniform((0, 0), (1920, 1080), (300, 2)); N = pp.faces_sous(E, C, S_); ok("aller-retour des points", (N > 0).any() and near(pp.repose(E, pp.releve(E, S_, N), N)[N > 0], S_[N > 0], 1e-5))
        for i, x in enumerate(pp.coins(E)):
            k = pp.lieu(C, x); G = pp.tire(E, i, k + (12, -9)) if k is not None and i < (4 if n == "1" else 1) else None
            if G is not None: ok(f"le coin {i} suit encore la main", near(pp.lieu(pp.camera(G), pp.coins(G)[i]), k + (12, -9), .05), pp.lieu(pp.camera(G), pp.coins(G)[i]) - k)
E = pv.regarde(D := pp.croquis("ROOM", 1920, 1080), 62, 45, 0, pv.pivot(D)); ok("de plus haut que le plafond, c'est le sol qu'on touche", E.bas[1] > 0 and pp.face(E, pp.camera(E), (960, 900)) == pp.SOL)
E = pv.regarde(D := pp.croquis("BUILD", 1920, 1080), 30, 45, 0, pv.pivot(D)); ok("un immeuble vu d'en haut montre son toit", pp.PLAFOND in pp.faces(E))
# dans la compo
P = lambda: dict((n, np.array(q)) for n, q, _c in g.handles(f)); ok("sans décor : pas d'œil", "oeil" not in P() and r.plongee == 0); d.kind = "ROOM"; ok("la poignée de l'œil", "oeil" in P())
gp = bpy.data.grease_pencils.new("d"); o = bpy.data.objects.new("d", gp); s.collection.objects.link(o); bpy.context.view_layer.objects.active = o; bpy.context.view_layer.update(); lay = gp.layers.new("a"); go, home = st.plane(o, s); [lay.frames.new(k) for k in (1, 9)]; s.frame_set(1)
def trait(dr, Q):
    n = len(dr.strokes); dr.add_strokes([len(Q)]); dr.set_types(type="POLY", indices=[n])
    for p, xy in zip(dr.strokes[n].points, home(np.array(Q, float))): p.position, p.radius, p.opacity = (*xy, 0), .01, 1
    gd.tient(s, o, dr, [n], 1)
lu = lambda dr, i: go(st.flat(dr, i)); mur, sol = [(1000, 400), (1300, 400), (1300, 600), (1000, 600)], [(700, 900), (900, 950), (1000, 1000)]
for k in lay.frames: trait(k.drawing, mur); trait(k.drawing, sol)
D0 = gd.lit(s); dr, d9 = lay.frames[0].drawing, lay.frames[1].drawing; F = [ps.tient(dr)[i] for i in (0, 1)]
att = lambda E, Q, n: pp.repose(E, pp.releve(D0, np.array(Q, float), [n] * len(Q)), [n] * len(Q)); suit = lambda x: near(lu(x, 0), att(gd.lit(s), mur, F[0]), .2) and near(lu(x, 1), att(gd.lit(s), sol, F[1]), .2)
for k, a in (("O_CONTRE", -14), ("O_PLONGEE", 30), ("O_DESSUS", 62), ("O_OEIL", 0)):
    bpy.ops.nemo_kit.point_de_vue(do=k); ok(k + " : l'angle, et tous les dessins suivent", r.plongee == a and suit(dr) and suit(d9), (r.plongee, lu(dr, 0)[0]))
ok("revenu à hauteur d'œil : le décor et le dessin d'avant", near(gd.lit(s).V[:2], D0.V[:2], .05) and f.pmode == "2" and near(lu(dr, 0), mur, .1) and near(d.eye, 1.6, 1e-3), (lu(dr, 0)[0], d.eye))
r.penche = 15; ok("penché : les autres angles restent", (r.plongee, r.penche) == (0, 15) and suit(dr), (r.plongee, r.penche)); t0 = r.tour; r.tour = 60; ok("tourné", (r.tour, r.penche) == (60, 15) and suit(d9)); r.tour, r.penche = t0, 0
old = g.prise(f); [(g.rend(f, old), g.move(f, "oeil", 0, -40 * k)) for k in range(1, 6)]; ok("l'œil tiré vers le haut : il plonge, le dessin visible suit", r.plongee == 24 and suit(dr), r.plongee); g.lache(f, old, False); ok("au relâcher : l'autre dessin aussi", suit(d9))
old = g.prise(f); g.rend(f, old); g.move(f, "oeil", 90, 300); ok("vers le bas : contre-plongée", r.plongee < -8, r.plongee); g.lache(f, old, True); ok("abandon : tout revient", r.plongee == 24 and suit(dr))
g.move(f, "d0", 60, -30); a, v0 = P()["d0"], pv.angles(gd.lit(s));  bpy.ops.nemo_kit.point_de_vue(do="O_CONTRE"); bpy.ops.nemo_kit.point_de_vue(do="O_PLONGEE"); gv.regarde(s, v0[0]); ok("un coin tiré entre-temps reste où on l'a mis", near(P()["d0"], a, .5), (P()["d0"], a))
bpy.ops.nemo_kit.decor2d(do="D_MAN"); n_ = len(d.gens); bpy.ops.nemo_kit.point_de_vue(do="O_CONTRE"); ok("un personnage reste debout sur le sol", n_ == 1 and "g0" in P())
d.kind = "STREET"; ok("un nouveau décor repart à hauteur d'œil", r.plongee == 0 and near(d.eye, 1.6, 1e-3), d.eye); d.eye = 2.5; bpy.ops.nemo_kit.point_de_vue(do="O_DESSUS"); d.kind = "ROOM"; ok("et garde la hauteur choisie", near(d.eye, 2.5, 1e-3), d.eye); d.kind = "STREET"; d.eye = 1.6; bpy.ops.nemo_kit.point_de_vue(do="O_PLONGEE"); r.penche = 10; ok("une rue en plongée, penchée", (r.plongee, r.penche, f.pmode) == (30, 10, "1") and {"d0", "d1", "d2", "d3", "oeil"} <= set(P())); av = [tuple(d.pose), tuple(d.bas), tuple(d.pivot)]
f.lock = True; ok("verrou : plus d'œil", not P()); f.lock = False; g.move(f, "horizon", 0, 30); ok("l'horizon se tire encore, même plongée", r.plongee == 30); g.move(f, "horizon", 0, -30); av = [tuple(d.pose), tuple(d.bas), r.plongee]
p = os.path.join(OUT, "vue.blend"); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p); s = bpy.context.scene; f, d, r = s.ak_flot, s.ak_perspective, s.ak_regard; ok("enregistré et rouvert", av == [tuple(d.pose), tuple(d.bas), r.plongee])
d.kind = "OFF"; ok("sans décor : le dire", bpy.ops.nemo_kit.point_de_vue(do="O_OEIL") == {"CANCELLED"})
# la main ne doit rien attendre
o = bpy.data.objects["d"]; lay = o.data.layers[0]; go, home = st.plane(o, s); d.kind = "ROOM"; rng = np.random.default_rng(3)
for k in range(20, 320):
    dr = lay.frames.new(k).drawing; n = write(dr, 0, [(rng.uniform((0, 0), (1920, 1080)) + np.c_[np.linspace(0, 80, 20), np.zeros(20)], [.01] * 20, [1] * 20) for _ in range(60)], home, [(0, 0, 0)] * 60); gd.tient(s, o, dr, list(n), 1)
s.frame_set(30); old = g.prise(f); T = []
for k in range(8): t = time.perf_counter(); g.rend(f, old); g.move(f, "oeil", 5 * k, -12 * k); T.append(time.perf_counter() - t)
t = time.perf_counter(); g.lache(f, old, False); t = time.perf_counter() - t
vite("tirer l'œil : moins de 20 ms par mouvement", np.median(T[1:]) < .02, f"{np.median(T[1:]) * 1000:.1f} ms"); vite("lâcher : 300 dessins en moins d'une seconde", t < 1, f"{t:.2f} s")
print("FIN")
