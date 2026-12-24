"""Maillage souple : un point entraîne la matière, une clé garde la pose entière, changer la grille garde la déformation"""
import sys, os, time, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_clip, fx_maille as M, fx_maille_ui as U, fx_pile, units
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T()
W_, H_ = 480, 270
yy, xx = np.mgrid[0:H_, 0:W_]


def png(nom, a):
    i = bpy.data.images.new(nom, W_, H_); i.pixels.foreach_set(a.astype(np.float32).ravel()); i.filepath_raw = OUT + f"/{nom}.png"; i.file_format = "PNG"; i.save()


def tout(nom, f=1):
    rendu(nom, f); i = bpy.data.images.load(f"{OUT}/{nom}.png", check_existing=False); i.colorspace_settings.name = "Non-Color"
    p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i)
    return p.reshape(H_, W_, 4) * 255


def image(n):
    from bl_ext.user_default.nemo_kit.footage import add_image
    add_image(C, f"{OUT}/{n}.png"); return C.object


def lieu(p):
    """Le milieu du disque blanc, en pixels, y vers le bas"""
    Y, X = np.where(p[..., 1] > 200); return (round(float(X.mean()), 1), round(float(H_ - 1 - Y.mean()), 1)) if len(X) else (-1, -1)


ecart = lambda p, q: float(np.abs(p[..., :3] - q[..., :3]).mean())
q_ = {q[0]: q for q in fx.FX["maille"][3]}
# une photo : un disque blanc au tiers de l'image, là où tombe le deuxième point de la deuxième rangée
a = np.zeros((H_, W_, 4)); a[..., 3] = 1; a[..., 0] = .3 + .5 * (xx // 30 + yy // 30 & 1); a[(xx - 160) ** 2 + (H_ - 1 - yy - 90) ** 2 < 14 ** 2] = 1; png("photo", a)
compo(W_, H_); o = image("photo"); ref = tout("m0"); i = fx.add(C, o, "maille"); C.view_layer.update()
ok("au repos, l'image est la même", ecart(tout("m1"), ref) < .6, ecart(tout("m1"), ref)); ok("seize points", len(U.points(o, i)) == 16 and M.sides(o, i) == (4, 4))
U.pick(o, i, 5, False); U.move(o, i, M.pose(o, i), 50, 30, False); C.view_layer.update(); p = tout("tire"); a, b = lieu(ref), lieu(p)
ok("le point tiré emporte ce qui est dessous", abs(b[0] - a[0] - 50) < 4 and abs(b[1] - a[1] - 30) < 4, (a, b)); ok("les coins n'ont pas bougé", ecart(p[:20, -60:], ref[:20, -60:]) < 6 and ecart(p[-12:, -60:], ref[-12:, -60:]) < 6)
v = M.pose(o, i); U.move(o, i, v * 0, 40, 0, True); w = M.pose(o, i)[..., 0]; ok("Alt : les voisins suivent, de moins en moins", w[1, 1] == 40 and 10 < w[1, 2] < 30 and w[3, 3] < 1, w.round(1).tolist())
U.write(o, i, v)
# clés : une pose par clé
T.show(o, [fx_pile.path(i, "points")]); o.keyframe_insert(fx_pile.path(i, "points"), frame=1); C.scene.frame_set(20); U.write(o, i, v * -1); C.view_layer.update(); marks = [f for f, _s in T.key_marks(o, fx_pile.path(i, "points"))]
ok("bouger un point pose une clé à la tête de lecture", marks == [1, 20], marks); L = [s for s in T.shown(o) if "points" in s]; ok("une seule ligne dans la timeline", len(L) == 1 and T.value_cells(o, L[0]) == [], L)
av = [tout(f"k{f}", f) for f in (1, 7, 20)]; ok("la pose passe d'une clé à l'autre", ecart(av[0], av[1]) > 1 and ecart(av[1], av[2]) > 1); C.scene.frame_set(7); P7 = M.pose(o, i)
t = np.linspace(0, 1, 7); fin = lambda: np.einsum("rj,cg,jgk->rck", M.weights(t, M.sides(o, i)[1]), M.weights(t, M.sides(o, i)[0]), M.pose(o, i)); f7 = fin()
fx.set_param(o, i, q_["colonnes"], 4); fx.set_param(o, i, q_["rangees"], 3); C.scene.frame_set(8); C.scene.frame_set(7); C.view_layer.update()
ok("grille passée à 6 × 5 : autant de points", len(U.points(o, i)) == 30 and M.sides(o, i) == (6, 5)); ok("la déformation reste, entre deux clés aussi", np.abs(fin() - f7).max() < 6 and all(ecart(x, tout(f"g{f}", f)) < 9 for x, f in zip(av, (1, 7, 20))), (np.abs(fin() - f7).max(), [ecart(x, tout(f"g{f}", f)) for x, f in zip(av, (1, 7, 20))]))
ok("les clés restent aux mêmes images", [f for f, _s in T.key_marks(o, fx_pile.path(i, "points"))] == [1, 20])
fx.set_param(o, i, q_["colonnes"], 0); fx.set_param(o, i, q_["rangees"], 0); ok("deux par deux : les quatre coins", len(U.points(o, i)) == 4 and ecart(tout("deux"), ref) >= 0)
A.fx_edit(do="RESET", i=i); ok("réinitialiser : plat", not M.pose(o, i).any() and M.sides(o, i) == (4, 4))
# sur d'autres calques, copié, enregistré
for k in ("ELLIPSE", "TEXT", "SOLID"):
    compo(W_, H_); A.add_layer(kind=k, color=(1, 1, 1)); o = C.object; r = tout(f"{k}0"); i = fx.add(C, o, "maille"); z = ecart(tout(f"{k}1"), r); v = M.pose(o, i); v[1:3, 1] = (-40, 0); v[1:3, 2] = (40, 30); U.write(o, i, v); C.view_layer.update(); d = ecart(tout(f"{k}2"), r)
    ok(f"{k} : rien au repos, se déforme", z < .8 and (d > .5 or k == "SOLID"), (z, d))
o.select_set(True); C.view_layer.objects.active = o; fx_clip.held["link"] = False; d = fx_clip.read_fx(o, i, 1, 25); A.add_layer(kind="RECT"); n = C.object; j, lost = fx_clip.paste_fx(C, n, d, 1, 25); ok("copié sur un autre calque, même pose", not lost and np.allclose(M.pose(n, j), v), lost)
compo(W_, H_); o = image("photo"); i = fx.add(C, o, "maille"); fx.set_param(o, i, q_["colonnes"], 4); fx.set_param(o, i, q_["rangees"], 4); U.pick(o, i, 14, False); C.view_layer.update(); t = time.time()
for n in range(20): U.move(o, i, M.pose(o, i) * 0, n, n, False); C.view_layer.update(); o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry()
t = (time.time() - t) / 20 * 1000; vite("tirer un point d'une grille de 36 : moins de 40 ms", t < 40, round(t, 1)); p = tout("s0"); f = OUT + "/maille.blend"; bpy.ops.wm.save_as_mainfile(filepath=f, copy=True); bpy.ops.wm.open_mainfile(filepath=f)
import commun; commun.sc = bpy.context.scene; ok("rouvert : même image", ecart(tout("s1"), p) < .1); print("INFO tirer", round(t, 1), "ms", flush=True)
print("FIN")
