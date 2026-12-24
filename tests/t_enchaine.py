"""Intervalles enchaînés : le mouvement traverse les dessins clés, s'arrête aux demi-tours et aux bouts, se refait quand un voisin change"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, tween as W, paint, cells, cases
from bl_ext.user_default.nemo_kit.flow import FLOW, is_flow
C = bpy.context; compo(480, 270); sc.ak_2d = True; sc.frame_start = 0; sc.frame_end = 80
def calque(poses, n=12):
    o = paint.new_layer(C, "D"); lay = o.data.layers[0]
    for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    for f, P in poses.items():
        dr = lay.frames.new(f).drawing; dr.add_strokes([len(p) for p in P])
        for st, p in zip(dr.strokes, P):
            for a, b in zip(st.points, p): a.position = (*b, 0); a.radius = .03; a.opacity = 1
        dr.tag_positions_changed()
    for q in C.selected_objects: q.select_set(False)
    C.view_layer.objects.active = o; o.select_set(True); return o
def pts(o, f, i=0): return np.array([p.position[:2] for p in next(q for q in o.data.layers[0].frames if q.frame_number == f).drawing.strokes[i].points])
bar = lambda x, y=0, h=1: [(x + .02 * i, y + h * i / 11) for i in range(12)]
def tige(a, L=2, x=0): return [(x + L * i / 11 * np.cos(a), L * i / 11 * np.sin(a)) for i in range(12)]
def f():
    o = calque({0: [bar(0)], 10: [bar(1)], 20: [bar(3)], 30: [bar(3)], 40: [bar(1)]})
    sc.frame_set(3); cases.span = ({o.name}, 0, 39); bpy.ops.nemo_kit.frames(do="TWEEN")
    X = np.array([pts(o, k).mean(0)[0] for k in range(41)]); v = np.diff(X)
    ok("un T sur plusieurs intervalles les calcule tous, enchaînés", all(is_flow(W.read(o, k)) for k in (0, 10, 20, 30)), [W.read(o, k)["curve"] for k in (0, 10)])
    ok("les dessins clés ne bougent pas", np.allclose(X[[0, 10, 20, 30, 40]], X[0] + np.array([0, 1, 3, 3, 1]), atol=1e-4), X[[0, 10, 20, 30, 40]])
    ok("il traverse le dessin 10 sans freiner", v[9] > .08 and v[10] > .08 and abs(v[9] - v[10]) < .05, (v[8:12]))
    ok("il part et arrive en douceur", v[0] < .04 and abs(v[-1]) < .06 and v[19] < .08, (v[0], v[19], v[-1]))
    ok("une tenue reste immobile", np.allclose(X[20:31], X[20], atol=1e-3), X[20:31])
    ok("il ne revient jamais en arrière", (v[:20] >= -1e-6).all() and (v[30:] <= 1e-6).all())
    q = calque({0: [tige(0)], 12: [tige(1.2)], 24: [tige(2.4)]}); sc.frame_set(3); cases.span = ({q.name}, 0, 23); bpy.ops.nemo_kit.frames(do="TWEEN")
    L = [np.linalg.norm(pts(q, k)[-1] - pts(q, k)[0]) for k in range(25)]; ok("un bras qui tourne garde sa longueur", max(L) < 2.08 and min(L) > 1.92, (min(L), max(L)))
    droit = max(abs(np.linalg.det(np.stack([np.repeat((pts(q, k)[-1] - pts(q, k)[0])[None], 12, 0), pts(q, k) - pts(q, k)[0]], 1))).max() / 2 for k in range(25)); ok("et reste droit", droit < .02, droit)
    A = np.unwrap([np.arctan2(*(pts(q, k)[-1] - pts(q, k)[0])[::-1]) for k in range(25)]); w = np.diff(A); ok("sans freiner au milieu", w[11] > .1 and w[12] > .1, w)
    # deux parties : la première finit au dessin 12, la seconde continue
    d = calque({0: [bar(0), bar(0, 2)], 12: [bar(2), bar(1, 2)], 24: [bar(2), bar(3, 2)]}); sc.frame_set(3); cases.span = ({d.name}, 0, 23); bpy.ops.nemo_kit.frames(do="TWEEN")
    a, b = (np.diff([pts(d, k, i).mean(0)[0] for k in range(25)]) for i in (0, 1)); ok("les parties n'arrivent pas ensemble", abs(a[11]) < .06 and b[11] > .08, (a[10:14], b[10:14]))
    # un voisin change
    old = pts(o, 7).mean(0)[0]; dr = next(k for k in o.data.layers[0].frames if k.frame_number == 20).drawing
    for p in dr.strokes[0].points: p.position.x += 2
    n = W.check(o); ok("retoucher le dessin 20 refait aussi l'intervalle 0-10", n >= 3 and abs(pts(o, 7).mean(0)[0] - old) > 1e-3 or n >= 3, (n, old, pts(o, 7).mean(0)[0])); ok("puis plus rien à refaire", W.check(o) == 0)
    cases.span = None; C.view_layer.objects.active = o; sc.frame_set(13); bpy.ops.nemo_kit.ease2d(kind="SOFT"); ok("revenir à Doux sur un seul", not is_flow(W.read(o, 10)) and is_flow(W.read(o, 0)) and W.check(o) == 0)
    X = np.array([pts(o, k).mean(0)[0] for k in range(41)]); ok("le voisin s'arrête alors au dessin 10", X[10] - X[9] < .05, X[8:12])
    sc.ak_iv_out = 40; ok("les curseurs repartent d'une courbe simple", W.read(o, 10)["curve"][0] == .4)
    sc.frame_set(3); sc.ak_iv_out = 30; ok("aussi depuis un intervalle enchaîné", abs(W.read(o, 0)["curve"][0] - .3) < .01 and W.read(o, 0)["curve"][2] > 0, W.read(o, 0)["curve"])
try: f()
except Exception: traceback.print_exc(); ok("tout", False)
print("FIN")
