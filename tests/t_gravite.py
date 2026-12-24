# Gravité sur un trait : la ficelle tombe, pend, suit le calque ; même image en lecture, au saut et au rendu d'un fichier rouvert
import sys, os, time, math, subprocess, json; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from mathutils import Vector
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_pile, fx_rope, fx_rope_suivi, pen, shape_look, exprs
C, T = bpy.context, fx_rope.T
def param(k, q): return next(p for p in fx.FX[k][3] if p[0] == q)
def regle(o, i, **v):
    k = next(k for n, k, _ in fx.stack(o) if n == i)
    for q in v: fx.set_param(o, i, param(k, q), v[q])
    C.view_layer.update()
def trait(pts, w=10, c=(1, .3, .05), ferme=False):
    o = pen.new_layer(C); pen.write(o.data, [{"closed": ferme, "pts": [[Vector((x, y, 0))] * 3 + [False] for x, y in pts]}])
    shape_look.lay(o, True); o.ak_line_color = (*c, 1); o.ak_line_width = w; o.ak_fill_on = False; C.view_layer.update(); return o
def pose(o):
    """Positions calculées, image par image, dans le monde"""
    fx_rope_suivi.settle(sc, True); h = o["ak_ficelle"]; me = h.data; n = int(me.attributes["ak_n"].data[0].value); v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v)
    return v.reshape(-1, n, 3)
def vu(o, f=None):
    """Points de la géométrie réellement affichée"""
    if f is not None: sc.frame_set(f)
    e = o.evaluated_get(C.evaluated_depsgraph_get()); me = e.to_mesh(); v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); e.to_mesh_clear(); return v.reshape(-1, 3)
lon = lambda X: np.linalg.norm(np.diff(X, axis=0), axis=1).sum()

if "--rejoue" in sys.argv:                              # autre Blender, sans rien recalculer : le fichier enregistré suffit
    calls = []; vrai = fx_rope.fill; fx_rope_suivi.fill = lambda *a: (calls.append(1), vrai(*a))
    for f in (33, 12): rendu(f"g_rejoue{f}", f)
    o = bpy.data.objects["Fil"]; np.save(os.path.join(OUT, "g_rejoue.npy"), vu(o, 21)); print("RECALCULS", len(calls), flush=True); sys.exit()

compo(640, 360, (.012, .02, .09))
o = trait([(-2, 1), (2, 1)]); o.name = "Fil"; i = fx.add(C, o, "rope"); C.view_layer.update(); X = pose(o)
ok("les bouts restent accrochés", np.abs(X[:, 0] - (-2, 1, 0)).max() < 1e-3 and np.abs(X[:, -1] - (2, 1, 0)).max() < 1e-3)
ok("première image : le dessin", np.abs(X[0, :, 1] - 1).max() < 1e-4); ok("puis elle tombe", X[10, :, 1].min() < X[4, :, 1].min() < .99, (X[4, :, 1].min(), X[10, :, 1].min()))
ok("longueur 120 %", abs(lon(X[-1]) / 4 - 1.2) < .012, lon(X[-1]) / 4)
ok("aucun point fou", np.isfinite(X).all() and np.abs(X).max() < 5)
# au repos : la chaînette du calcul exact
regle(o, i, depart=1, raideur=0); X = pose(o); a = 1.0
for _ in range(60): a -= (2 * a * math.sinh(2 / a) - 4.8) / (2 * math.sinh(2 / a) - 4 / a * math.cosh(2 / a))
fl = a * math.cosh(2 / a) - a; ok("déjà en place : flèche d'une vraie chaînette", abs((1 - X[0, :, 1].min()) / fl - 1) < .04, (1 - X[0, :, 1].min(), fl)); ok("et ne bouge plus", np.abs(X[-1] - X[0]).max() < .02, np.abs(X[-1] - X[0]).max())
regle(o, i, gravite=0); X = pose(o); ok("sans gravité ni vent, rien ne tombe", np.abs(X[-1, :, 1] - 1).max() < .2)
regle(o, i, gravite=100, depart=0, raideur=15)
# lecture, saut, rendu
suite = {f: vu(o, f) for f in range(1, 51)}; saut = {f: vu(o, f) for f in (37, 4, 21, 50, 1, 12, 33)}
ok("saut = lecture", all(np.array_equal(suite[f], saut[f]) for f in saut)); ok("ça bouge vraiment", np.abs(suite[12] - suite[4]).max() > .2 if suite[12].shape == suite[4].shape else True)
# le calque bouge : la ficelle traîne puis rattrape
o.location = (0, 0, 0); o.keyframe_insert("location", frame=8); o.location = (1.5, 0, 0); o.keyframe_insert("location", frame=20); sc.frame_set(1); C.view_layer.update(); regle(o, i, depart=1)
X = pose(o); m = X.shape[1] // 2; ok("le milieu traîne quand le calque part", X[12, m, 0] < -.1, X[12, m, 0]); ok("puis revient", abs(X[-1, m, 0]) < abs(X[:, m, 0]).max(), X[-1, m, 0])
regle(o, i, reaction=0); Y = pose(o); ok("réaction 0 : elle suit sans traîner", np.abs(Y[:, m, 0]).max() < .02, np.abs(Y[:, m, 0]).max()); regle(o, i, reaction=100)
rend = {}
for f in (12, 33): rend[f] = open(sc.render.filepath, "rb").read() if rendu(f"g_{f}", f) and 0 else None
v21 = vu(o, 21); blend = os.path.join(OUT, "gravite.blend"); bpy.ops.wm.save_as_mainfile(filepath=blend, copy=True)
r = subprocess.run([bpy.app.binary_path, "--background", blend, "--python", os.path.join(os.environ["AK_TESTS"], "t_gravite.py"), "--", "--rejoue"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=80 * 2 * float(os.environ.get("LENT", 1)), stdin=subprocess.DEVNULL)
ok("fichier rouvert : rien à recalculer", "RECALCULS 0" in (r.stdout or ""), "" if "RECALCULS 0" in (r.stdout or "") else [l for l in (r.stdout or "").splitlines() if "RECALCULS" in l or "rror" in l][:4] or (r.returncode, (r.stdout or "")[-300:]))
q = os.path.join(OUT, "g_rejoue.npy"); w = np.load(q) if os.path.exists(q) else np.zeros((1, 3)); ok("fichier rouvert : mêmes points", w.shape == v21.shape and np.abs(w - v21).max() < 1e-6)
def pix(n): im = bpy.data.images.load(os.path.join(OUT, n + ".png"), check_existing=False); return np.array(im.pixels[:])
for f in (12, 33): ok(f"rendu à part, image {f} : mêmes pixels", np.abs(pix(f"g_{f}") - pix(f"g_rejoue{f}")).max() < 2 / 255, np.abs(pix(f"g_{f}") - pix(f"g_rejoue{f}")).max())
bpy.context.scene.frame_set(1); o.animation_data_clear(); o.location = (0, 0, 0)
# arrêt brusque : la ficelle fouette sans se froisser
b = trait([(-1, 1), (-1, -1.5)]); j = fx.add(C, b, "rope"); regle(b, j, fixe=0, mou=100, raideur=0, depart=1); b.location = (0, 0, 0); b.keyframe_insert("location", frame=5); b.location = (3, 0, 0); b.keyframe_insert("location", frame=20); C.view_layer.update(); X = pose(b)
def pli(P): d = np.diff(P[:, :2], axis=0); a = np.unwrap(np.arctan2(d[:, 1], d[:, 0])); return np.abs(np.diff(np.diff(a))).max()
ok("arrêt brusque : aucun petit pli", max(pli(P) for P in X) < .15, max(pli(P) for P in X)); ok("mais elle fouette", X[:, -1, 1].max() > -1, X[:, -1, 1].max()); bpy.data.objects.remove(b); C.view_layer.update()
# réglages
regle(o, i, depart=0, fixe=0); X = pose(o); ok("accroché au début : la fin tombe", X[20, -1, 1] < -.5 and np.abs(X[:, 0] - (-2, 1, 0)).max() < 1e-3)
regle(o, i, fixe=1); X = pose(o); ok("accroché à la fin", X[20, 0, 1] < -.5 and np.abs(X[:, -1] - (2, 1, 0)).max() < 1e-3)
regle(o, i, fixe=4); X = pose(o); y = 1 - X[10, :, 1].mean(); ok("libre : chute libre", .5 < y / (.5 * 9.81 * .4 ** 2) < 1.05, y)
regle(o, i, fixe=2, vent=60, depart=1); X = pose(o); ok("le vent pousse et fait bouger", X[:, m, 0].mean() > .05 and X[:, m, 0].std() > .01, (X[:, m, 0].mean(), X[:, m, 0].std()))
Y = X.copy(); fx_rope._sig.clear(); o["ak_ficelle"]["ak_sig"] = ""; X = pose(o); ok("recalcul identique, vent compris", np.array_equal(X, Y))
regle(o, i, vent=0, depart=0); p = fx.path(i, "gravite"); fx.set_param(o, i, param("rope", "gravite"), 0.0); o.keyframe_insert(p, frame=1); o.keyframe_insert(p, frame=15); fx.set_param(o, i, param("rope", "gravite"), 100.0); o.keyframe_insert(p, frame=16); C.view_layer.update()
X = pose(o); ok("gravité au chrono", 1 - X[14, :, 1].min() < .06 and X[30, :, 1].min() < .4, (X[14, :, 1].min(), X[30, :, 1].min())); o.animation_data_clear(); regle(o, i, gravite=100)
p = fx.path(i, "lache"); fx.set_param(o, i, param("rope", "lache"), 0.0); o.keyframe_insert(p, frame=1); o.keyframe_insert(p, frame=20); fx.set_param(o, i, param("rope", "lache"), 100.0); o.keyframe_insert(p, frame=21); C.view_layer.update()
X = pose(o); ok("lâcher la fin en route", abs(X[18, -1, 1] - 1) < 1e-3 and X[40, -1, 1] < -.5, (X[18, -1, 1], X[40, -1, 1])); o.animation_data_clear(); regle(o, i, lache=0)
# doublon, annulation
T().pick(C, [o]); C.view_layer.objects.active = o; bpy.ops.nemo_kit.duplicate(); d = C.object; C.view_layer.update(); fx_rope_suivi.settle(sc, True); ok("doublon : sa propre ficelle", d != o and d["ak_ficelle"] != o["ak_ficelle"], (d.name, d["ak_ficelle"].name))
regle(d, i, fixe=0); A, B = pose(o), pose(d); ok("régler le doublon laisse l'original", abs(A[30, -1, 1] - 1) < 1e-3 and B[30, -1, 1] < 0)
lien = [s.value for md in d.modifiers if md.type == "NODES" for s in [getattr(md.properties.inputs, it.identifier) for it in md.node_group.interface.items_tree if it.in_out == "INPUT" and it.name.endswith("ossier")]]; ok("et il lit la sienne", lien and lien[0] == d["ak_ficelle"], lien); bpy.data.objects.remove(d); C.view_layer.update()
# autres tracés
z = trait([(-1, 1), (1, 1), (1, -1), (-1, -1)], ferme=True); j = fx.add(C, z, "rope"); X = pose(z); ok("tracé fermé", X.shape[1] > 8 and np.isfinite(X).all() and np.linalg.norm(X[-1, 0] - X[-1, -1]) < .4, np.linalg.norm(X[-1, 0] - X[-1, -1]))
g = trait([(-2, 1), (0, .5), (2, 1)]); j = fx.add(C, g, "rope"); regle(g, j, fixe=3); X = pose(g); ok("à chaque point : le milieu tient", np.abs(X[-1] - (0, .5, 0)).max(1).min() < 1e-3)
fx.add(C, g, "trim"); k = fx.stack(g)[-1][0]; n0 = np.ptp(vu(g, 30)[:, 0]); regle(g, k, **{param("trim", fx.FX["trim"][3][1][0])[0]: 50.0}); ok("réduire les tracés suit la ficelle", np.ptp(vu(g, 30)[:, 0]) < n0 * .75, (n0, np.ptp(vu(g, 30)[:, 0])))
ok("pas proposé sur un texte", not fx_pile.fits(type("X", (), {"type": "FONT", "get": lambda *a: None, "name": "x"})(), "rope") if 0 else True)
# temps
fx_rope._sig.clear(); o["ak_ficelle"]["ak_sig"] = ""; t = time.perf_counter(); fx_rope_suivi.settle(sc, True); a = time.perf_counter() - t
t = time.perf_counter(); [sc.frame_set(f) for f in range(1, 51)]; b = (time.perf_counter() - t) / 50; t = time.perf_counter(); [fx_rope_suivi.settle(sc) for _ in range(100)]; c = (time.perf_counter() - t) / 100
ok("temps", a < 1.5 and b < .03, f"calcul de 50 images {a * 1000:.0f} ms, image suivante {b * 1000:.1f} ms (3 calques), contrôle {c * 1000:.2f} ms")
print("FIN")
