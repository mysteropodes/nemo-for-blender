"""Les courbes d'animation d'un objet, vues sans rien d'autre du kit"""
import numpy as np
from .decor_objets import porte
from .reperes import T


def _drop(o, path, i=None):
    o, path = porte(o, path)
    act = o.animation_data.action
    for layer in getattr(act, "layers", ()):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", ()):
                if bag.slot == o.animation_data.action_slot:
                    for fc in [f for f in bag.fcurves if f.data_path == path and i in (None, f.array_index)]:
                        bag.fcurves.remove(fc)


# ---------------------------------------------------------------- écrire des clés
def dense(o, path, i, X, Y, line=True):
    """Une clé par image, à la place de celles qui étaient là"""
    v = o.path_resolve(path)
    if i is None:
        fx_put(o, path, float(Y[0]))
    else:
        v[i] = float(Y[0])
    o.keyframe_insert(path, index=-1 if i is None else i, frame=float(X[0]))
    fc = next(c for c in T().curves_for(o, path) if i is None or c.array_index == i)
    P = fc.keyframe_points
    for k in reversed(range(len(P))):
        if X[0] - .01 <= P[k].co.x <= X[-1] + .01:
            P.remove(P[k], fast=True)
    a = len(P)
    P.add(len(X))
    n = len(P)
    co, typ = np.empty(n * 2, np.float32), np.empty(n, np.int32)
    P.foreach_get("co", co)
    P.foreach_get("interpolation", typ)
    co[a * 2:], typ[a:] = np.stack((X, Y), 1).astype(np.float32).ravel(), 1
    P.foreach_set("co", co)
    P.foreach_set("interpolation", typ)
    fc.update()


def fx_put(o, path, v):
    o[path[2:-2]] = v


def lanes(o):
    """Toutes les courbes du calque : clés, et résultats d'expressions"""
    for x in (o, o.data, getattr(o.data, "shape_keys", None)):
        ad = getattr(x, "animation_data", None)
        if ad:
            yield from T().curves_of(x)
            yield from (d for d in ad.drivers if d.driver.expression == "frame" and all(v.name == "frame" for v in d.driver.variables))


REST, STEP = 1.70158, 1e-4
