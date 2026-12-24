"""Les deux moteurs JavaScript l'un contre l'autre : mêmes valeurs, et le temps de chacun. Sur Mac, NEMO_KIT_JS doit pointer sur la bibliothèque QuickJS"""
import os, sys, time; import numpy as np; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import exprs, expr_commandes, units, js
T = units.T(); compo(1920, 1080); ops = bpy.ops.nemo_kit; sc.render.fps = 60; sc.frame_start, sc.frame_end = 1, 3600
def neuf(nom): ops.add_layer(kind="RECT"); o = bpy.context.object; o.name = nom; bpy.context.view_layer.update(); return o
a, b = neuf("A"), neuf("B")
for f, x in ((1, 100), (1800, 900), (3600, 200)): sc.frame_set(f); a.ak_x = x; a.keyframe_insert("location", frame=f)
L = {"wiggle": ("location", "wiggle(3, 40)"), "suivi": ("location", 'thisComp.layer("A").position.valueAtTime(time - .1) + [0, 40]'), "rebond": ("scale", """var freq = 3, decay = 5, n = 0, l = thisComp.layer("A");
if (l.position.numKeys > 0) { n = l.position.nearestKey(time).index; if (l.position.key(n).time > time) n--; }
if (n > 0) { var t = time - l.position.key(n).time, amp = l.position.velocityAtTime(l.position.key(n).time - .001); value + amp * .02 * Math.sin(freq * t * 2 * Math.PI) / Math.exp(decay * t) } else value"""),
     "calcul": (units.ROT, "s = 0; for (i = 0; i < 200; i++) s += Math.sin(i * time) * Math.cos(i); s"), "texte": (units.ROT, "random(0, 10) + noise(time) * 5 + linear(time, 0, 60, 0, 360)")}
def tout(sorte):
    if sorte == "mac": os.environ.pop("NEMO_KIT_JS", None)
    elif LIB: os.environ["NEMO_KIT_JS"] = LIB
    js._lib = None; exprs._engine = None; R = {}
    for n, (p, t) in L.items():
        exprs.random.seed(3); t0 = time.time(); e = expr_commandes.put(b, p, t); d = time.time() - t0; R[n] = (e, exprs._res.get((b.name, p)), d); exprs.remove(b, p)
    return R
LIB = os.environ.get("NEMO_KIT_JS"); Q = tout("quick"); M = tout("mac") if sys.platform == "darwin" else Q
for n in L:
    (e, u, d), (g, v, t) = Q[n], M[n]; x = np.abs(np.array(u[1], float) - np.array(v[1], float)).max() if u and v else 1e9
    ok(f"{n} : mêmes valeurs, {len(u[1]) if u else 0} images, QuickJS {d:.2f} s, Mac {t:.2f} s", e is None and g is None and x < 1e-6 and d < 8, (e, g, x))
print("FIN")
