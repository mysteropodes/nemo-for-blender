"""Dessiner un trait de brosse dans un volet, bord lissé, d'après les nombres de brosse_trait.py. Les formes déjà calculées sont gardées : seul un réglage qui change les refait"""
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader
from mathutils.geometry import tessellate_polygon
from . import brosse_trait as bt

_kept, KEEP = {}, 240


def _disc(c, r, a, n):
    """Un rond : (points, opacités, triangles)"""
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    d = np.c_[np.cos(t), np.sin(t)]
    a *= min(1.0, r / .6)
    P = np.r_[[c], c + d * max(r - .6, 0), c + d * (r + .6)]
    i, j = np.arange(n), (np.arange(n) + 1) % n
    return P, np.r_[np.full(n + 1, a), np.zeros(n)], np.r_[np.c_[i * 0, 1 + i, 1 + j], np.c_[1 + i, 1 + n + i, 1 + n + j], np.c_[1 + i, 1 + n + j, 1 + j]]


def _ribbon(Q, R, A):
    """Un ruban d'épaisseur variable, quatre points par pas : le bord fond sur un pixel, les bouts sont ronds"""
    n, N = len(Q), bt.normales(Q)
    A = A * np.minimum(1, R / .6)
    a, b = np.maximum(R - .6, 0)[:, None], (R + .6)[:, None]
    P = np.stack([Q - N * b, Q - N * a, Q + N * a, Q + N * b], 1).reshape(-1, 2)
    o = np.stack([A * 0, A, A, A * 0], 1).ravel()
    k = np.arange(n - 1)[:, None] * 4 + np.arange(3)[None]
    k = k.ravel()
    out = [(P, o, np.r_[np.c_[k, k + 1, k + 4], np.c_[k + 1, k + 5, k + 4]])]
    for e in (0, -1):
        if R[e] > 1 and A[e] > .02:
            out.append(_disc(Q[e], R[e], A[e], 14))
    return out


def shape(L, fill=False):
    """[(points, rayons, opacités)] → (points, opacités, triangles)"""
    parts = []
    for Q, R, A in L:
        if len(Q) == 1:
            if R[0] > .05:
                parts.append(_disc(Q[0], float(R[0]), float(A[0]), 10 if R[0] < 4 else 20))
            continue
        if fill and len(Q) > 2:
            parts.append((Q, np.full(len(Q), float(A[0])), np.array(tessellate_polygon([[(*q, 0) for q in Q]]), int).reshape(-1, 3)))
        parts += _ribbon(Q, np.asarray(R, float), np.asarray(A, float))
    if not parts:
        return None
    n = np.cumsum([0] + [len(q[0]) for q in parts])
    return np.concatenate([q[0] for q in parts]), np.concatenate([q[1] for q in parts]), np.concatenate([q[2] + k for q, k in zip(parts, n)])


def batch(key, make, color):
    """La forme de ce nom, calculée une seule fois : make() → ([(points, rayons, opacités)], aplat ?). Sans nom, elle n'est pas gardée"""
    if key in _kept:
        return _kept[key]
    g, b = shape(*make()), None
    if g is not None:
        P, o, tris = g
        col = np.empty((len(P), 4), np.float32)
        col[:, :3], col[:, 3] = color[:3], o
        b = batch_for_shader(gpu.shader.from_builtin("SMOOTH_COLOR"), "TRIS", {"pos": np.c_[P, P[:, :1] * 0].astype(np.float32), "color": col}, indices=tris.astype(np.int32))
    if key is not None:
        if len(_kept) >= KEEP:                          # la plus ancienne s'en va
            _kept.pop(next(iter(_kept)))
        _kept[key] = b
    return b


def draw(b, x, y):
    if b is None:
        return
    sh = gpu.shader.from_builtin("SMOOTH_COLOR")
    gpu.state.blend_set("ALPHA")
    with gpu.matrix.push_pop():
        gpu.matrix.translate((x, y))
        sh.bind()
        b.draw(sh)


def sample(v, w, h, r, color, seed=5):
    """L'aperçu d'une brosse dans un cadre de w par h, au rayon r. y vers le haut, comme l'écran"""
    def make():
        P, f = bt.exemple(w, h, v["sorte"] == "FILL")
        L = bt.habille(P, f, f * 0 + .3, r, 1, v, seed)
        return [(np.c_[Q[:, 0], h - Q[:, 1]], R, A) for Q, R, A in L], v["sorte"] == "FILL"
    return batch(("S", tuple(v.values()), round(w), round(h), round(r, 1), tuple(color)), make, color)


def forget():
    _kept.clear()
