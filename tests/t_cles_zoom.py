"""Zoom régulier : la même proportion à chaque image, l'accélération gardée, les autres clés intactes"""
import math, os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import fx, units
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T()
def lay(nom="A", genre="RECT"): A.add_layer(kind=genre, color=(1, .4, 0)); o = C.object; o.name = nom; return o
def cles(o, *V, p="scale", mode="LINEAR"):
    for f, v in V: setattr(o, p, (v,) * 3); o.keyframe_insert(p, frame=f)
    for fc in T.curves_for(o, p):
        for k in fc.keyframe_points: k.interpolation = mode
        fc.update()
def prend(*L, si=lambda fc, k: True):
    C.view_layer.update(); T.pick(C, list(L)); T.drop_keys(C)
    for o in L:
        for fc in T.all_curves([o]):
            for k in fc.keyframe_points: k.select_control_point = si(fc, k)
def V(o, a, b, p="scale", n=0): fc = [c for c in T.curves_for(o, p) if c.array_index == n][0]; return np.array([fc.evaluate(x) for x in range(a, b + 1)])
def essai(f):
    try: compo(640, 360); sc.frame_start, sc.frame_end = 0, 200; sc.frame_set(0); f()
    except Exception: print("ECHEC", f.__name__); traceback.print_exc()
def droit():
    o = lay(); cles(o, (10, 1), (60, 100)); prend(o); ok("fait", A.keys_zoom() == {"FINISHED"}); v = V(o, 10, 60); r = v[1:] / v[:-1]
    ok("la même proportion à chaque image", np.ptp(r) < .004 and abs(r.mean() - 100 ** (1 / 50)) < .002, (r.min(), r.max())); ok("les deux bouts n'ont pas bougé", abs(v[0] - 1) < 1e-5 and abs(v[-1] - 100) < 1e-3)
    ok("X, Y et Z ensemble", np.allclose(v, V(o, 10, 60, n=1)) and np.allclose(v, V(o, 10, 60, n=2))); ok("peu de clés, sur des images entières", all(k.co.x == round(k.co.x) for fc in T.curves_for(o, "scale") for k in fc.keyframe_points) and 8 < len(T.curves_for(o, "scale")[0].keyframe_points) < 20, len(T.curves_for(o, "scale")[0].keyframe_points))
def arriere():
    o = lay(); cles(o, (0, 40), (30, .5)); prend(o); A.keys_zoom(); v = V(o, 0, 30); r = v[1:] / v[:-1]; ok("en reculant aussi", np.ptp(r) < .004 and r.max() < 1, (r.min(), r.max()))
def doux():
    o = lay(); cles(o, (0, 1), (40, 50), mode="BEZIER"); fc = T.curves_for(o, "scale")[0]; u = (V(o, 0, 40) - 1) / 49; prend(o); A.keys_zoom(); v = V(o, 0, 40); ok("l'accélération est gardée, en proportion", np.abs(np.log(v) / math.log(50) - u).max() < .006, np.abs(np.log(v) / math.log(50) - u).max())
def choix():
    o = lay(); cles(o, (0, 1), (20, 10), (40, 30), (60, 1)); a = V(o, 20, 60); prend(o, si=lambda fc, k: k.co.x <= 20); A.keys_zoom(); r = V(o, 0, 20); r = r[1:] / r[:-1]; ok("seulement entre les clés choisies", np.ptp(r) < .004 and np.abs(V(o, 20, 60) - a).max() < 1e-4, np.abs(V(o, 20, 60) - a).max())
    o = lay("B"); cles(o, (0, 1), (20, 3), p="location"); prend(o); a = V(o, 0, 20, "location"); ok("une position ne change pas", A.keys_zoom() == {"CANCELLED"} and np.allclose(a, V(o, 0, 20, "location")))
    o = lay("C"); cles(o, (0, 0), (20, 3)); prend(o); ok("depuis zéro : refusé, rien ne bouge", A.keys_zoom() == {"CANCELLED"} and len(T.curves_for(o, "scale")[0].keyframe_points) == 2)
    o = lay("D"); cles(o, (0, 2), (20, 2)); prend(o); ok("deux tailles pareilles : rien à faire", A.keys_zoom() == {"CANCELLED"})
def bruit():
    o = lay(); cles(o, (0, 1), (30, 20)); fc = T.curves_for(o, "scale")[0]; q = fc.modifiers.new("NOISE"); q.strength = 5; prend(o); A.keys_zoom(); L = [k.co.y for k in fc.keyframe_points]; X = [k.co.x for k in fc.keyframe_points]
    ok("un bruit posé sur la courbe ne s'écrit pas dans les clés, et reste allumé", not q.mute and np.allclose(L, 20 ** (np.array(X) / 30), rtol=.005), L)
def effet():
    o = lay(); i = fx.add(C, o, "transfo"); p = f'["{fx.prop(i, "sx")}"]'
    for f, v in ((0, 100.0), (30, 2000.0)): o[fx.prop(i, "sx")] = v; o.keyframe_insert(p, frame=f)
    for k in T.curves_for(o, p)[0].keyframe_points: k.interpolation = "LINEAR"
    prend(o); A.keys_zoom(); v = V(o, 0, 30, p); r = v[1:] / v[:-1]; ok("l'échelle d'un effet aussi", np.ptp(r) < .004, (r.min(), r.max()))
def facettes():
    o = lay("O", "TEXT"); cles(o, (0, .1), (30, 90)); prend(o); n = o.data.resolution_u; A.keys_zoom(); r = 90 * 100 / 2 * .7; q = o.data.resolution_u
    ok("un texte très agrandi reçoit assez de points pour rester rond", n < q <= 200 and r * (1 - np.cos(np.pi / 4 / q)) < .3, (n, q))
    o = lay("P", "TEXT"); cles(o, (0, .9), (20, 1)); prend(o); n = o.data.resolution_u; A.keys_zoom(); ok("un petit zoom ne perd aucun point", o.data.resolution_u >= n, (n, o.data.resolution_u))
for f in (droit, arriere, doux, choix, bruit, effet, facettes): essai(f)
