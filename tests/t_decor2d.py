"""Décor en perspective : le calcul, les coins, les fuites, le dessin et ses aplats qui suivent, les personnages, le calage, l'enregistrement"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import time, numpy as np
from bl_ext.user_default.nemo_kit import bucket, guides2d as g, guides_decor as gd, perspective as pp, perspective_suit as ps, strokes2d as st
s = bpy.context.scene; compo(1920, 1080); f, d = s.ak_flot, s.ak_perspective
near = lambda a, b, e=.05: np.allclose(np.asarray(a, float), np.asarray(b, float), atol=e)
P = lambda: dict((n, np.array(q)) for n, q, _c in g.handles(f))
# le calcul, sans rien toucher à la compo
for sorte, n in (("ROOM", "1"), ("ROOM", "2"), ("ROOM", "3"), ("STREET", "1"), ("BUILD", "2"), ("BUILD", "3")):
    D = pp.croquis(sorte, 1920, 1080, n); C = pp.camera(D); mot = f"{sorte} {n}"
    ok(mot + " : trois directions d'équerre", near(C[2] @ C[2].T, np.eye(3), 1e-9))
    S = np.random.default_rng(1).uniform((0, 0), (1920, 1080), (300, 2)); N = pp.faces_sous(D, C, S)
    ok(mot + " : aller-retour", (N > 0).any() and near(pp.repose(D, pp.releve(D, S, N), N)[N > 0], S[N > 0], 1e-6))
    for i, x in enumerate(pp.coins(D)):
        q = pp.lieu(C, x)
        E = pp.tire(D, i, q + (-30, -25)) if q is not None else None
        if E is not None and D.n < 3 and (D.n == 1 or i == 0): ok(f"{mot} : le coin {i} suit la main", near(pp.lieu(pp.camera(E), pp.coins(E)[i]), q + (-30, -25)))
    V = D.V.copy(); V[:, 1] += 70; E = pp.bouge(D, V); k = pp.lieu(pp.camera(E), E.attache())
    ok(mot + " : l'horizon bouge, le coin reste", near(k, pp.lieu(C, D.attache())))
    ok(mot + " : les lignes de départ disent les mêmes fuites", near(pp.cale(D, pp.lignes(D)).V, D.V, .01))
ok("une fuite impossible est refusée", pp.bouge(pp.croquis("ROOM", 1920, 1080), [(1800, 500), (1850, 500), (0, 0)]) is None)
# les réglages
ok("au départ : pas de décor", d.kind == "OFF" and not gd.allume(s))
d.kind = "ROOM"; ok("Pièce : deux fuites, trait tenu", gd.allume(s) and f.persp and f.pmode == "2" and f.force == 100 and f.done and near(f.s0, (960, 540)))
ok("poignées", {"v1", "v2", "horizon", "d0", "d1"} <= set(P()), sorted(P()))
f.pmode = "1"; ok("1 point : la même pièce de face", d.kind == "ROOM" and {"d0", "d1", "d2", "d3"} <= set(P()))
d.kind = "STREET"; f.pmode = "2"; ok("une rue à deux fuites devient une pièce", d.kind == "ROOM" and f.pmode == "2")
f.lock = True; ok("verrou : plus rien à tirer", not P()); f.lock = False
A = g.axes(f, np.array((770., 900.))); ok("sur le sol, le trait ne monte pas", len(A) == 2 and all(abs(a[0]) > .3 for a in A), A)
ok("sur un mur, il monte ou il fuit", len(g.axes(f, np.array((1300., 500.)))) == 2 and any(abs(a[1]) > .99 for a in g.axes(f, np.array((1300., 500.)))))
# un dessin sur les murs, un aplat, un trait libre
gp = bpy.data.grease_pencils.new("d"); o = bpy.data.objects.new("d", gp); s.collection.objects.link(o); o.location = (.4, -.2, 0); o.scale = (1.5, 1.5, 1); o.rotation_euler.z = .2
bpy.context.view_layer.objects.active = o; bpy.context.view_layer.update()
lay = gp.layers.new("a"); go, home = st.plane(o, s); [lay.frames.new(k) for k in (1, 9)]; s.frame_set(1)
def trait(dr, Q, tient=True):
    n = len(dr.strokes); dr.add_strokes([len(Q)]); dr.set_types(type="POLY", indices=[n])
    for p, xy in zip(dr.strokes[n].points, home(np.array(Q, float))): p.position, p.radius, p.opacity = (*xy, 0), .01, 1
    if tient: gd.tient(s, o, dr, [n], 1)
    return n
lu = lambda dr, i: go(st.flat(dr, i)); D0 = gd.lit(s)
mur = [(1000, 400), (1300, 400), (1300, 600), (1000, 600), (1000, 400)]; sol = [(700, 900), (900, 950), (1000, 1050)]
for k in lay.frames: trait(k.drawing, mur); trait(k.drawing, sol)
dr = lay.frames[0].drawing; trait(dr, [(100, 100), (200, 200)], False)
F = dr.attributes[ps.FACE].data; ok("chaque trait connaît sa face", [F[i].value for i in range(3)] == [pp.face(D0, pp.camera(D0), mur[0]), pp.SOL, 0], [F[i].value for i in range(3)])
old = g.prise(f); g.rend(f, old); g.move(f, "horizon", 0, 60); D1 = gd.lit(s)
C0, C1 = pp.camera(D0), pp.camera(D1); n = F[0].value
att = lambda D0, D1, Q, n: pp.repose(D1, pp.releve(D0, np.array(Q, float), [n] * len(Q)), [n] * len(Q))
ok("pendant le geste : le dessin visible suit", near(lu(dr, 0), att(D0, D1, mur, n), .1) and near(lu(dr, 1), att(D0, D1, sol, 1), .1), lu(dr, 0)[0]); ok("le trait libre ne bouge pas", near(lu(dr, 2), [(100, 100), (200, 200)]))
d9 = lay.frames[1].drawing; ok("l'autre dessin attend", near(lu(d9, 0), mur)); g.lache(f, old, False); ok("au relâcher : lui aussi", near(lu(d9, 0), att(D0, D1, mur, n), .1))
vide = o.data.layers.new("vide"); o.data.layers.active = lay; [vide.frames.new(k) for k in (1, 9)]; ok("un dessin vide ne tient à rien", ps.tient(vide.frames[0].drawing) is None and list(ps.bouts(vide.frames[0].drawing)) == [0])      # un calque de peinture commence souvent ainsi
old = g.prise(f); g.rend(f, old); g.move(f, "d0", -120, 40); ok("le coin emmène le dessin", not near(lu(dr, 0), att(D0, D1, mur, n), 5) and near(P()["d0"], (770 - 120, 790 + 40), .3), P()["d0"]); g.lache(f, old, True)
ok("abandon : tout revient", near(lu(dr, 0), att(D0, D1, mur, n), .1) and near(gd.lit(s).bas, D1.bas, 1e-4))
for k in range(6): old = g.prise(f); g.rend(f, old); g.move(f, "horizon", 0, -10); g.lache(f, old, False)
ok("aller et retour : le dessin est revenu", near(lu(dr, 0), mur, .6) and near(lu(d9, 1), sol, .6), abs(lu(dr, 0) - mur).max())
lay.lock = True; g.move(f, "horizon", 0, 60); ok("sous-calque verrouillé : il reste", near(lu(dr, 0), mur, .6)); g.move(f, "horizon", 0, -60); lay.lock = False
d.suit = False; g.move(f, "horizon", 0, 60); ok("sans « Le dessin suit » : il reste", near(lu(dr, 0), mur, .6)); g.move(f, "horizon", 0, -60); d.suit = True
# un aplat du pot, sur deux murs
bord = trait(dr, [(500, 300), (770, 300), (950, 300), (950, 560), (770, 700), (500, 560), (500, 300)]); ecart = lambda A, B: max(g.touch(B, False, q)[0] for q in A)
s.ak_pot.gap = 24; s.frame_set(1); r = bucket.pour(bpy.context, o, home(np.array([(700., 450.)]))[0]); G = bucket.groups(dr); ok("le pot remplit", len(G) == 1, r)
if G:
    lit = lambda: (lu(dr, next(iter(bucket.groups(dr).values()))[0]), lu(dr, [q for q in range(len(dr.strokes)) if len(dr.strokes[q].points) == 7][0])); a0, b0 = lit()
    g.move(f, "horizon", 0, 70); a1, b1 = lit(); ok("l'aplat suit ses traits", not near(b0, b1, 8) and ecart(a1, b1) < ecart(a0, b0) + 2, (ecart(a0, b0), ecart(a1, b0), ecart(a1, b1)))
    g.move(f, "horizon", 0, -70)
# les intermédiaires d'un intervalle suivent comme les poses clés
from bl_ext.user_default.nemo_kit import inbetween
g2_ = bpy.data.grease_pencils.new("i"); o2 = bpy.data.objects.new("i", g2_); s.collection.objects.link(o2); bpy.context.view_layer.update(); l2 = g2_.layers.new("a"); oo, hh, gg = o, home, go; o = o2; go, home = st.plane(o2, s)
for k, dx in ((1, 0), (9, 80)): trait(l2.frames.new(k).drawing, [(x + dx, y) for x, y in ((900, 400), (1000, 420), (1050, 520), (1000, 600))])
inbetween.fill(o2, 1, 9); dm = lambda: next(k.drawing for k in l2.frames if k.frame_number == 5); a = lu(dm(), 0); D = gd.lit(s); ok("un intermédiaire garde la face", ps.tient(dm()) is not None)
g.move(f, "horizon", 0, 60); ok("l'intermédiaire suit", near(lu(dm(), 0), att(D, gd.lit(s), a, ps.tient(dm())[0]), .2), (a[0], lu(dm(), 0)[0])); g.move(f, "horizon", 0, -60); o, home, go = oo, hh, gg
# un trait parti de l'arête entre le mur et le sol : il monte, et tient au mur
D = gd.lit(s); K = pp.camera(D); C0 = pp.coins(D)[0]; pied, haut_ = (np.array(pp.lieu(K, C0 + np.array(q))) for q in ((-2, 0, 0), (-2, -2, 0)))
for dy in (-6, 0, 6):
    A = g.axes(f, pied + (0, dy)); ok(f"parti de l'arête, à {dy} px : il peut monter", any(abs(a[1]) > .99 for a in A), A)
    n_ = trait(dr, [pied + (0, dy), haut_]); ok("et il tient au mur", ps.tient(dr)[n_] == pp.FOND, ps.tient(dr)[n_])
# personnages, calage, profondeur
bpy.ops.nemo_kit.decor2d(do="D_MAN"); ok("un personnage", len(d.gens) == 1 and "g0" in P(), P().get("g0"))
q = P()["g0"]; g.move(f, "g0", 60, -30); ok("il se promène sur le sol", near(P()["g0"], q + (60, -30), .1)); a = pp.debout(gd.lit(s), pp.camera(gd.lit(s)), *d.gens[0].at)
q = P()["g0"]; g.move(f, "d0", -40, 10); ok("le coin ne l'emmène pas", near(P()["g0"], q, .1)); d.eye = 3.2; b = pp.debout(gd.lit(s), pp.camera(gd.lit(s)), *d.gens[0].at)
ok("œil deux fois plus haut : il est deux fois plus petit", near((a[0] - a[1])[1] / (b[0] - b[1])[1], 2, .12), (a, b)); d.eye = 1.6
v = np.array(f.v1); d.cale = True; H = P(); ok("caler : huit bouts de ligne", len([k for k in H if k[0] == "f"]) == 8 and "d0" not in H and near(f.v1, v, .5))
g.move(f, "f1", 0, 40); ok("une ligne tirée déplace la fuite de son côté", not near(f.v1, v, 5) and near(P()["f1"], H["f1"] + (0, 40), .1)); d.cale = False
d.kind = "STREET"; x = P(); d.f = 900; ok("profondeur : le fond reste, sauf ce qui est devant", near(P()["d0"], x["d0"], .5) and gd.lit(s).f == 900); d.f = 201
ok("les coins restent valides", all(k in P() for k in ("d0", "d1", "d2", "d3")))
# rien au rendu, tout dans le fichier
f.persp = False; ok("éteint : le guide et le décor se taisent", not P()); f.persp = True
p = os.path.join(OUT, "decor2d.blend"); av = [tuple(d.bas), tuple(d.haut), tuple(f.v1), d.kind, len(d.gens)]; bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p); s = bpy.context.scene; d, f = s.ak_perspective, s.ak_flot
ok("enregistré et rouvert", av == [tuple(d.bas), tuple(d.haut), tuple(f.v1), d.kind, len(d.gens)] and gd.allume(s))
# la main ne doit rien attendre : 300 dessins de 60 traits
o = bpy.data.objects["d"]; lay = o.data.layers[0]; go, home = st.plane(o, s); d.kind = "ROOM"; D = gd.lit(s); rng = np.random.default_rng(3)
from bl_ext.user_default.nemo_kit.traits_pose import write
for k in range(20, 320):
    dr = lay.frames.new(k).drawing; n = write(dr, 0, [(rng.uniform((0, 0), (1920, 1080)) + np.c_[np.linspace(0, 80, 20), np.zeros(20)], [.01] * 20, [1] * 20) for _ in range(60)], home, [(0, 0, 0)] * 60); gd.tient(s, o, dr, list(n), 1)
s.frame_set(30); old = g.prise(f); T = []
for k in range(8): t = time.perf_counter(); g.rend(f, old); g.move(f, "horizon", 0, 5 * k); T.append(time.perf_counter() - t)
t = time.perf_counter(); g.lache(f, old, False); t = time.perf_counter() - t
vite("tirer l'horizon : moins de 20 ms par mouvement", np.median(T[1:]) < .02, f"{T[0] * 1000:.1f} puis {np.median(T[1:]) * 1000:.1f} ms"); vite("lâcher : 300 dessins en moins d'une seconde", t < 1, f"{t:.2f} s")
print("FIN")
