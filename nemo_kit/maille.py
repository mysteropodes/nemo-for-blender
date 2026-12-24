"""Maillage léger d'une image : des sommets, un bord, des triangles. Portage de MeshCore.cpp de Rive Mesh.
Points en pixels, y vers le bas. bord : côtés du contour, paires de rangs de sommets ; les contours et les trous s'y suivent."""
import math
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from .maille_trace import between, cross, crosses, side, simple, snap, touches
from .rig_math import seg2
from .rig_zone import inside

MANY = 1500


def rim(loops):
    """Contours → (points, bord)"""
    n = np.cumsum([0] + [len(q) for q in loops])
    return np.concatenate(loops).astype(float), np.concatenate([np.stack((np.arange(a, b), np.roll(np.arange(a, b), -1)), 1) for a, b in zip(n, n[1:])])


def border(F):
    """Le bord d'un maillage : les côtés qui n'ont qu'un triangle, dans le sens de ce triangle"""
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    _u, at, n = np.unique(np.sort(E, 1), axis=0, return_inverse=True, return_counts=True)
    return E[n[at.ravel()] == 1]


def turns(E):
    """Le bord rangé en contours : listes de rangs de sommets"""
    then, out = {}, []
    for a, b in np.asarray(E).tolist():
        then.setdefault(a, []).append(b)
    while then:
        a = next(iter(then))
        L = []
        while a in then:
            L.append(a)
            b = then[a].pop()
            if not then[a]:
                del then[a]
            a = b
        out.append(L)
    return out


def triangles(V, E):
    """Triangles les plus réguliers possible, bord respecté"""
    if len(V) < 3:
        return np.zeros((0, 3), int)
    P = snap(V)
    _v, _e, F, who, *_x = delaunay_2d_cdt([Vector(p) for p in P.tolist()], np.asarray(E).tolist(), [], 0, 0.0)
    if len(who) > len(V) or any(not w for w in who):
        raise ValueError("Le contour se croise")
    first = np.array([w[0] for w in who])
    F = first[np.array(F, int).reshape(-1, 3)]
    return F[inside(V[F].mean(1), V[E[:, 0]], V[E[:, 1]])] if len(F) else F


def reach(P, A, B):
    """Distance de chaque point au bord"""
    out = np.full(len(P), np.inf)
    for a, b in zip(A, B):
        np.minimum(out, seg2(P, a, b), out=out)
    return np.sqrt(out)


def fill(V, E):
    """Ajoute des sommets à l'intérieur, là où le vide est le plus grand. Relancer pour en ajouter encore"""
    if len(V) > MANY or not len(E):
        return V
    A, B = V[E[:, 0]], V[E[:, 1]]
    lo, hi = np.minimum(A.min(0), B.min(0)), np.maximum(A.max(0), B.max(0))
    st = max(.25, math.sqrt((hi - lo).prod() / 9000))
    x, y = (np.add.accumulate(np.r_[a + st / 2, np.full(int((b - a) / st) + 2, st)]) for a, b in zip(lo, hi))
    G = np.stack(np.meshgrid(x[x < hi[0]], y[y < hi[1]]), 2).reshape(-1, 2)
    G = G[inside(G, A, B)]
    if not len(G):
        return V
    room, d = 1.6 * reach(G, A, B), np.full(len(G), np.inf)
    away = lambda p: np.hypot(*(G - p).T)
    for p in V:
        np.minimum(d, away(p), out=d)
    n, L = len(V), list(V)
    q = np.minimum(d, room)
    stop, least = max(2 * st, q.max() * .45), n + max(4, n // 4)
    while (q.max() > stop or len(L) < least and q.max() > 3 * st) and len(L) < MANY:
        L.append(G[q.argmax()])
        np.minimum(d, away(L[-1]), out=d)
        q = np.minimum(d, room)
    V = np.array(L)
    for _ in range(4):                                  # les nouveaux se répartissent (Lloyd)
        at = np.concatenate([((g[:, None] - V) ** 2).sum(2).argmin(1) for g in np.array_split(G, 1 + len(G) * len(V) // 4000000)])
        c = np.bincount(at, minlength=len(V))
        S = np.stack([np.bincount(at, G[:, i], len(V)) for i in (0, 1)], 1)
        new = c > 0
        new[:n] = False
        V[new] = S[new] / c[new, None]
    return V


# ---------------------------------------------------------------- élargir ou resserrer
def ways(V, loops):
    """Direction de chaque sommet du contour quand on l'écarte d'un pixel ; un trou s'écarte vers l'intérieur"""
    out = []
    for n, L in enumerate(loops):
        c = V[L]
        deep = sum(int(inside(c[:1], V[q], np.roll(V[q], -1, 0))[0]) for m, q in enumerate(loops) if m != n)
        s = (1 if cross(c, np.roll(c, -1, 0)).sum() > 0 else -1) * (-1 if deep % 2 else 1)
        d = np.roll(c, -1, 0) - c
        d = d / np.maximum(1e-9, np.hypot(*d.T))[:, None]
        b = np.stack((d[:, 1], -d[:, 0]), 1) * s
        a = np.roll(b, 1, 0)
        k = 1 + (a * b).sum(1)[:, None]
        w = np.where(k > .02, (a + b) / np.maximum(k, .02), a)
        size = np.hypot(*w.T)[:, None]
        out.append(np.where(size > 2.5, w * 2.5 / np.maximum(size, 1e-9), w))
    return out


def blocked(G, l, i, V0):
    """Le sommet i du contour l a-t-il fait se croiser ou se retourner un de ses deux côtés ?"""
    g, n = G[l], len(G[l])
    for ea, eb in (((i - 1) % n, i), (i, (i + 1) % n)):
        a, b = g[ea], g[eb]
        if (a == b).all() or ((b - a) * (V0[l][eb] - V0[l][ea])).sum() <= 0:
            return True
        for h, c in enumerate(G):
            m = len(c)
            d, j = np.roll(c, -1, 0), np.arange(m)
            hit = touches(a, b, c, d)
            if h == l:
                hit &= (j != ea) & (j != eb) & ((j + 1) % m != ea)
                for u, v, e in ((g[(ea - 1) % n], a, b), (a, b, g[(eb + 1) % n])):          # côtés voisins : seulement s'ils se replient
                    if (u != e).any() and side(u, v, e) == 0 and (between(u, v, e) or between(v, e, u)) or (u == e).all() and n > 2:
                        return True
            if hit.any():
                return True
    return False


def widen(V, E, amount):
    """Contour élargi (amount > 0) ou resserré, 1 = un quart de son plus grand côté → (points, bord, rangs gardés).
    Un sommet s'arrête avant de croiser le contour ; un point intérieur resté dehors s'en va"""
    loops, everyone = turns(E), np.arange(len(V))
    if not loops or abs(amount) < 1e-9:
        return V, E, everyone
    R = np.concatenate([V[L] for L in loops])
    dim = np.ptp(R, axis=0).max()
    dist = amount * dim * .25
    if abs(dist) < 1e-3:
        return V, E, everyone
    W, V0, G = ways(V, loops), [V[L] for L in loops], [snap(V[L]) for L in loops]
    still = [np.zeros(len(L), bool) for L in loops]
    steps = min(60, max(1, math.ceil(abs(dist) / max(.5, dim / 250))))
    for s in range(1, steps + 1):
        for l, L in enumerate(loops):
            to = snap(V0[l] + W[l] * (dist * s / steps))
            for i in np.flatnonzero(~still[l]):
                was = G[l][i].copy()
                G[l][i] = to[i]
                if blocked(G, l, i, V0):
                    G[l][i], still[l][i] = was, True
    out, edge = V.copy(), np.zeros(len(V), bool)
    for L, g in zip(loops, G):
        out[L], edge[L] = g / 256, True
    keep = edge | inside(out, out[E[:, 0]], out[E[:, 1]])
    if not simple([out[L] for L in loops]):
        return V, E, everyone
    at = np.cumsum(keep) - 1
    return out[keep], at[E], np.flatnonzero(keep)
