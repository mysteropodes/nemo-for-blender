"""Kease sur les intervalles entre dessins : appliquer, copier, préréglage à plusieurs points, tenue, survie au recalcul et à la copie"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, tween as W, paint, kease, cells, cases
import importlib, addon_utils
C = bpy.context
compo(480, 270); sc.ak_2d = True; sc.frame_end = 60
o = paint.new_layer(C, "D"); lay = o.data.layers[0]
for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
C.view_layer.objects.active = o; o.select_set(True)
def pose(f, x):
    dr = lay.frames.new(f).drawing; dr.add_strokes([10])
    for i, p in enumerate(dr.strokes[0].points): p.position = (x, i * .1, 0); p.radius = .03; p.opacity = 1
    dr.tag_positions_changed()
X = lambda f: next(q for q in lay.frames if q.frame_number == f).drawing.strokes[0].points[0].position.x
for f, x in ((0, -2), (20, 2), (40, -2)): pose(f, x)
kease.hook(); K = kease._module(); ok("Kease branché", K is not None and K._finish is kease._finished)
from bl_ext.user_default.kease import backend
from bl_ext.user_default.kease.core import curve as KC, easing as KE, library
P = {"smartEasing": "1", "layerKeyframes": "0", "autoApply": "0"}
sc.frame_set(5)
def f():
    q = W.read(o, 0); c = [[(0.0, 100.0)], [(80.0, 100.0), (90.0, 0.0), (100.0, 0.0)]]
    r = backend.run("apply_curve", P, curve=c, section=None); q = W.read(o, 0); ok("courbe simple : elle devient celle de l'intervalle", np.allclose(q["curve"], (.8, 0, .9, 1), atol=.002) and q["pts"] is None and q["live"], (r, q["curve"])); ok("intermédiaires calculés avec", X(10) < -1 and len(anim2d.keys(o)) == 21 + 2 - 1, (X(10), len(anim2d.keys(o))))
    r = backend.run("copy", P); ok("Copier relit l'intervalle", r.count == 2 and r.curves, (r.count, list(r.curves.values())[:1]))
    ok("l'autre intervalle n'a pas bougé", W.read(o, 20)["step"] == 0)
    sc.frame_set(25); backend.run("ease", P, section=None) if "ease" in backend.ACTIONS else backend.run(next(k for k in backend.ACTIONS if "paste" in k or "ease" in k), P, section=None); ok("Coller sur l'intervalle suivant", np.allclose(W.read(o, 20)["curve"], (.8, 0, .9, 1), atol=.002), W.read(o, 20)["curve"])
    # rebond : quatre points
    B = [[(0., 100.)], [(20., 100.), (40., 10.), (50., 0.)], [(55., 30.), (65., 30.), (70., 0.)], [(80., 10.), (90., 10.), (100., 0.)]]; sc.frame_set(5); r = backend.run("apply_curve", P, curve=B, section=None); q = W.read(o, 0); ok("courbe à plusieurs points gardée", q["pts"] is not None and len(q["pts"]) == 4, q["pts"]); s = [round(X(f), 2) for f in range(21)]; ok("les dessins rebondissent", abs(X(10) - 2) < .03 and X(12) < 1.8 and abs(X(14) - 2) < .03 and X(17) < 1.95, s)
    r = backend.run("copy", P); ok("elle se recopie avec ses points", r.count >= 4, r.count)
    dr = lay.frames[-1].drawing; pts = next(q for q in lay.frames if q.frame_number == 20).drawing.strokes[0].points
    for p in pts: p.position.x = 3
    n = W.check(o); ok("dessin retouché : recalculé avec la même courbe", n and abs(X(10) - 3) < .04 and X(12) < 2.8, (n, X(10), X(12)))
    d = o.copy(); d.data = o.data.copy(); C.collection.objects.link(d); ok("calque dupliqué : la courbe suit", W.read(d, 0)["pts"] == W.read(o, 0)["pts"]); bpy.data.objects.remove(d)
    sc.ak_iv_out = 50; ok("reprendre les curseurs revient à une courbe simple", W.read(o, 0)["pts"] is None)
    backend.run("apply_curve", P, curve=[[(0., 100.)], [(100., 100.)], [(100., 0.)]], section=None) if False else None
    cases.span = ({o.name}, 0, 39); backend.run("apply_curve", P, curve=B, section=None); ok("plusieurs intervalles choisis : chacun reçoit la courbe entière", all(W.read(o, k)["pts"] and len(W.read(o, k)["pts"]) == 4 for k in (0, 20)), [W.read(o, k)["pts"] for k in (0, 20)]); cases.span = None
    sc.ak_2d = False; o.location.x = 0; o.keyframe_insert("location", frame=0); o.location.x = 1; o.keyframe_insert("location", frame=10); C.view_layer.update()
    try: L = K._visible_fcurves(); ok("hors animation 2D, Kease retrouve les clés du calque", any(c.data_path == "location" for c in L), [c.data_path for c in L])
    except Exception as e: ok("hors 2D", False, e)
try: f()
except Exception: traceback.print_exc(); ok("tout", False)
print("FIN")
