"""Barre flottante, sans fenêtre : perspective, symétrie, règle courbe, trait prédictif, copies de traits, trait d'ombre"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import math, numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, guides2d as g, strokes2d as st, paint
s = bpy.context.scene; f = s.ak_flot; W, H = g.size(s)
near = lambda a, b, e=1e-3: np.allclose(np.asarray(a, float), np.asarray(b, float), atol=e)
# perspective
f.pmode = "1"; g.reset(f, s)
ok("1 point : au centre", near(f.v1, (W / 2, H / 2)))
f.pmode = "2"; ok("2 points : de part et d'autre", near(f.v1, (W / 2 - .65 * W, H / 2), .1) and near(f.v2, (W / 2 + .65 * W, H / 2), .1) and len(g.handles(f)) == 0)
f.persp = True; ok("poignées : deux fuites et l'horizon", [h[0] for h in g.handles(f)] == ["v1", "v2", "horizon"])
a = np.array((W / 2, 200.)); A = g.axes(f, a); v = np.array(f.v2); d = (v - a) / np.linalg.norm(v - a); n = np.array((-d[1], d[0]))
p = a + d * 300 + n * 40; off = lambda q: abs(float((q - a) @ n))
ok("le trait penche vers la fuite", 10 < off(g.lean(A, a, p, .55)) < 32, off(g.lean(A, a, p, .55))); ok("force 100 : droit", off(g.lean(A, a, p, 1)) < 1e-6)
q = a + np.array((1, -1)) * 200.; ok("loin des axes : libre", near(g.lean(g.axes(f, a), a, a + (d + n * .9) * 100, .55), a + (d + n * .9) * 100))
ok("Ligne accrochée", off(g.straight(A, a, a + d * 300 + n * 15, .55)) < 1e-6 and off(g.straight(A, a, a + d * 300 + n * 90, .55)) > 80)
g.move(f, "horizon", 0, 50); ok("l'horizon emporte les fuites", near((f.v1[1], f.v2[1]), (H / 2 + 50,) * 2, .1))
# symétrie
f.smode = "V"; m, t = g.copies(f)[0]; ok("miroir vertical", near(m @ (100, 50) + t, (W - 100, 50)))
f.smode = "H"; m, t = g.copies(f)[0]; ok("miroir horizontal", near(m @ (100, 50) + t, (100, H - 50)))
f.smode = "RADIAL"; f.sectors = 8; ok("mandala : 7 copies", len(g.copies(f)) == 7 and near(g.copies(f)[1][0] @ (100, 0), (0, 100)))
f.smode, f.extend = "V", False; c = g.cut(f, np.array([(W / 2 - 100, 0), (W / 2 - 50, 0), (W / 2 + 50, 0), (W / 2 + 90, 0)], float)); ok("coupé à l'axe", c and c[0] == 3 and near(c[1], (W / 2, 0)), c); f.extend = True
# règle courbe
for k in ("LINE", "ELLIPSE", "CURVE"):
    f.ckind = k; R, closed = g.ruler(f); d_, i, q = g.touch(R, closed, R[20] + (0.1, 0.1)); ok("règle " + k, d_ < .3 and near(q, R[20], .3))
ok("le pistolet passe par ses points", all(min(np.linalg.norm(R - np.array(getattr(f, c)), axis=1)) < 6 for c in ("c0", "c1", "c2", "c3")))
f.ckind = "ELLIPSE"; g.move(f, "c1", -200, 300); u, v = np.array(f.c1) - np.array(f.c0), np.array(f.c2) - np.array(f.c0); ok("rayons d'équerre", abs(u @ v) < 1)
R, closed = g.ruler(f); ok("suivre par le plus court", len(g.follow(R, closed, 158.5, 1.5)) == 3)
# trait prédictif, avec le tremblement d'une main
rng = np.random.default_rng(2); T_ = np.linspace(0, 2 * math.pi, 90)[:, None]
L = np.array((100, 100)) + np.linspace(0, 1, 60)[:, None] * (400, 120) + rng.normal(0, 1.5, (60, 2))
E = np.array((500, 400)) + np.c_[np.cos(T_) * 200, np.sin(T_) * 120] + rng.normal(0, 2, (90, 2))
C = np.array(((0, 0), (300, 0), (300, 180), (0, 180), (0, 0)), float); B = np.concatenate([a + (b - a) * np.linspace(0, 1, 25)[:, None] for a, b in zip(C, C[1:])]) + 200 + rng.normal(0, 1.5, (100, 2))
Z = np.c_[np.linspace(0, 500, 80), 90 * np.sin(np.linspace(0, 9, 80))]
r = g.guess(L); ok("ligne", r and not r[1] and len(r[0]) == 16); r = g.guess(E); ok("ellipse", r and r[1] and len(r[0]) == 64 and near(np.ptp(r[0], 0), (400, 240), 14))
r = g.guess(B); ok("rectangle", r and r[1] and len(r[0]) == 4 and near(np.ptp(r[0], 0), (300, 180), 14), r and np.ptp(r[0], 0)); ok("vague : on n'y touche pas", g.guess(Z) is None); ok("point : rien", g.guess(np.zeros((5, 2))) is None)
def boucle(C, n=9): C = np.array((*C, C[0]), float); return np.concatenate([a + (b - a) * np.linspace(0, 1, n, endpoint=False)[:, None] for a, b in zip(C, C[1:])])
def main_(P, k, rng): return P + np.repeat(rng.uniform(-k, k, (len(P) // 3 + 1, 2)), 3, 0)[:len(P)]
rng = np.random.default_rng(7); R_ = [g.guess(main_(boucle(((0, 0), (w, 0), (w, h), (0, h))), 12, rng)) for w, h in ((480, 420), (300, 300), (500, 220), (420, 400)) * 5]
ok("vingt carrés tremblés : vingt rectangles", all(r and len(r[0]) == 4 for r in R_), [r and len(r[0]) for r in R_])
D_ = np.concatenate((np.c_[200 * np.cos(T_[:46]), 200 * np.sin(T_[:46])], np.c_[np.linspace(-200, 200, 20)[1:], np.zeros(19)])); ok("demi-disque : on n'y touche pas", g.guess(D_) is None); ok("triangle : on n'y touche pas", g.guess(boucle(((0, 0), (400, 0), (150, 300)))) is None)
# copies de traits dans un vrai dessin
gd = bpy.data.grease_pencils.new("d"); o = bpy.data.objects.new("d", gd); s.collection.objects.link(o); o.location = (1, 2, 0); o.scale = (2, 2, 1); o.rotation_euler.z = .4
bpy.context.view_layer.objects.active = o; bpy.context.view_layer.update()
lay = gd.layers.new("a"); D = [lay.frames.new(k).drawing for k in (1, 5, 9)]; s.frame_set(1)
go, home = st.plane(o, s); P = np.array(((100, 100), (300, 160), (500, 90)), float); ok("aller-retour dans le plan du calque", near(go(np.c_[home(P), np.zeros(3)]), P))
dr = lay.frames[0].drawing; dr.add_strokes([3]); q = dr.strokes[0]
for p, xy, r in zip(q.points, home(P), (.01, .05, .02)): p.position, p.radius, p.opacity, p.vertex_color = (*xy, 0), r, .7, (1, .5, 0, 1)
dr.set_types(type="POLY", indices=[0]); f.persp = f.curve = f.predict = False; f.sym, f.smode, f.multi, f.scope = True, "V", True, "ALL"
n = st.finish(bpy.context, o, 0); dr = lay.frames[0].drawing
ok("une copie en miroir", len(dr.strokes) == 2 and near(go(st.flat(dr, 1)), np.c_[W - P[:, 0], P[:, 1]], .1), len(dr.strokes))
ok("épaisseur, opacité, couleur gardées", near([p.radius for p in dr.strokes[1].points], (.01, .05, .02)) and near(dr.strokes[1].points[1].vertex_color, (1, .5, 0, 1), .01) and near(dr.strokes[1].points[0].opacity, .7))
ok("sur les autres dessins", n == 2 and all(len(k.drawing.strokes) == 2 for k in lay.frames))
f.multi = False; f.smode, f.sectors = "RADIAL", 6; dr.add_strokes([2]); dr.set_types(type="POLY", indices=[2]); st.finish(bpy.context, o, 2); ok("mandala : 6 traits", len(lay.frames[0].drawing.strokes) == 8)
f.sym = False; dr = lay.frames[0].drawing; st.shade(dr, 0, 3); ok("trait d'ombre : mur du pot, jamais au rendu", st.shades(dr) == [(0, 3)] and dr.strokes[0].hide_stroke and bucket.column(dr, bucket.SHUT)[0] == 1 and bucket.lines(dr)[0][2] == 0 and len(bucket.lines(dr)) == 8, (st.shades(dr), len(bucket.lines(dr))))
bpy.ops.nemo_kit.shades_clear(); ok("effacer les traits d'ombre", len(lay.frames[0].drawing.strokes) == 7 and not st.shades(lay.frames[0].drawing))
print("FIN")
