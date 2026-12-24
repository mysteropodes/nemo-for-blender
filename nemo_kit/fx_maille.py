"""Maillage souple : une grille de points posée sur le calque. Chaque point tiré entraîne la matière autour de lui, sans pli.
Tous les points tiennent dans un seul réglage : une clé garde la pose entière. Rangés par lignes, du haut à gauche au bas à droite, en pixels d'écart, y vers le bas."""
import numpy as np
from .fx_bend import BODY, box, deform
from .fx_noeuds import drive
from .fx_pile import path, prop
from .fx_plus import N, choices, xy
from .reperes import T

LEAST, MOST = 2, 6                                      # points par côté
WAYS = ("colonnes", "rangees")
MORE = {"maille": tuple(f"Point {k // 2 + 1} {'XY'[k % 2]}" for k in range(MOST * MOST * 2))}


# ---------------------------------------------------------------- la pose
def sides(o, i):
    """→ (colonnes, rangées)"""
    c = choices(o, i, "maille")
    return c["colonnes"] + LEAST, c["rangees"] + LEAST


def pose(o, i):
    """Les écarts : tableau (rangées, colonnes, 2)"""
    c, r = sides(o, i)
    v = np.zeros(c * r * 2)
    have = np.array(tuple(o.get(prop(i, "points"), ())), float)[:len(v)]
    v[:len(have)] = have
    return v.reshape(r, c, 2)


def bump(x):
    """Le poids d'un point à cette distance : 1 sur lui, 0 sur les autres"""
    x = np.abs(x)
    return np.where(x < 1, (1.5 * x - 2.5) * x * x + 1, np.where(x < 2, ((-.5 * x + 2.5) * x - 4) * x + 2, 0.0))


def weights(t, n):
    """Le poids de chacun des n points d'une rangée aux endroits t, de 0 à 1. Au bord, la courbe continue tout droit"""
    t = np.clip(np.asarray(t, float), 0, 1)[:, None] * (n - 1)
    w = bump(t - np.arange(-1, n + 1))
    a, z, w = w[:, 0], w[:, -1], w[:, 1:-1]
    w[:, 0] += 2 * a
    w[:, 1] -= a
    w[:, -1] += 2 * z
    w[:, -2] -= z
    return w


def resize(o, i, way, v):
    """Change le nombre de points sans changer la déformation, clés comprises"""
    c, r = sides(o, i)
    c2, r2 = [v + LEAST if way == w else n for w, n in zip(WAYS, (c, r))]
    M = np.kron(weights(np.linspace(0, 1, r2), r), weights(np.linspace(0, 1, c2), c))      # les nouveaux points d'après les anciens
    M = np.kron(M, np.eye(2))
    p = path(i, "points")
    old = keys(o, p, c * r * 2)
    o[prop(i, "points")] = tuple(M @ pose(o, i).ravel())
    if old:
        from .courbes import _drop
        _drop(o, p)
        rewrite(o, p, M, *old)
    o.update_tag()


def keys(o, p, n):
    """Les clés de la pose → (images, hauteurs [clé, poignées], écarts des poignées, modèles), ou rien"""
    C = {f.array_index: f for f in T().curves_for(o, p)}
    if not C:
        return None
    X = sorted({round(k.co.x, 3) for f in C.values() for k in f.keyframe_points})
    lead = max(C.values(), key=lambda f: len(f.keyframe_points))
    like = {round(k.co.x, 3): (k.interpolation, k.easing, k.handle_left_type, k.handle_right_type, k.handle_left.x, k.handle_right.x) for k in lead.keyframe_points}
    still = np.array([float(v) for v in o[p[2:-2]]])
    Y = np.zeros((3, len(X), n))
    for j in range(n):
        f = C.get(j)
        have = {round(k.co.x, 3): (k.co.y, k.handle_left.y, k.handle_right.y) for k in f.keyframe_points} if f else {}
        for a, x in enumerate(X):
            Y[:, a, j] = have.get(x) or [f.evaluate(x) if f else still[j]] * 3
    return X, Y, like


def rewrite(o, p, M, X, Y, like):
    """Une pose est une somme de points : ses clés et ses poignées se recalculent comme elle, la courbe reste la même"""
    for x in X:
        o.keyframe_insert(p, frame=x)
    Z = Y @ M.T
    for f in T().curves_for(o, p):
        for k in f.keyframe_points:
            a = X.index(round(k.co.x, 3))
            m = like.get(X[a])
            k.co.y = Z[0, a, f.array_index]
            if m:
                k.interpolation, k.easing = m[0], m[1]
                k.handle_left_type, k.handle_right_type = "FREE", "FREE"
                k.handle_left, k.handle_right = (m[4], Z[1, a, f.array_index]), (m[5], Z[2, a, f.array_index])
                k.handle_left_type, k.handle_right_type = m[2], m[3]
        f.update()


# ---------------------------------------------------------------- la géométrie
def _bump(x):
    x = abs(x)
    near = (x * 1.5 - 2.5) * x * x + 1
    far = ((x * -.5 + 2.5) * x - 4) * x + 2
    inn = x.under(1)
    return near * inn + far * (1 - inn) * x.under(2)


def _weights(net, t, n):
    t = t.least(0).most(1) * (n - 1)
    w = [_bump(t - k) for k in range(-1, n + 1)]
    a, z, w = w[0], w[-1], w[1:-1]
    w[0], w[1] = w[0] + a * 2, w[1] - a
    w[-1], w[-2] = w[-1] + z * 2, w[-2] - z
    return w


def body(c, r):
    def run(net, geo, I, how=None):
        cx, cy, a, b = box(net, geo, how)
        at = lambda y, x: [I[MORE["maille"][(y * c + x) * 2 + k]] for k in (0, 1)]

        def off(p):
            x, y = xy(net, p)
            across, down = _weights(net, (x - cx) / a * .5 + .5, c), _weights(net, .5 - (y - cy) / b * .5, r)
            out = [N(net, 0.0), N(net, 0.0)]
            for m, w in enumerate(down):
                for k in (0, 1):
                    out[k] = out[k] + sum((g * N(net, at(m, q)[k]) for q, g in enumerate(across)), N(net, 0.0)) * w
            return net.xyz((out[0] * .01).v, (out[1] * -.01).v)
        return (how or deform)(net, geo, I["Matière"], off)
    return run


def recipe(o, i, kind, name, _letters):
    c, r = sides(o, i)
    return body(c, r), f"{name} {c}×{r}"


def clock(o, m, sid, name, i, _scene):
    """Relie une entrée du groupe à sa case du tableau"""
    k, c, r = MORE["maille"].index(name), *sides(o, i)
    if k < c * r * 2:
        drive(o, m, sid, prop(i, "points"))
        fc = next(f for f in o.animation_data.drivers if f.data_path == f'modifiers["{m.name}"].properties.inputs.{sid}.value')
        fc.driver.variables[0].targets[0].data_path += f"[{k}]"


BODY["maille"] = body(4, 4)

