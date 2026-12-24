"""Poids automatiques d'un maillage : quel os tire quel sommet, et combien. Portage de MeshCore.cpp de Rive Mesh.
La distance d'un sommet à un os se mesure dans la matière : un bras collé au corps ne prend pas les poids du corps."""
import heapq
import math
import numpy as np
from .maille_trace import crosses, snap
from .rig_math import seg2
from .rig_zone import inside

FAR = 1e18


def seen(P, C, A, B):
    """Le trait de chaque P à son C reste-t-il dans la forme ?"""
    a, b, out = snap(A), snap(B), np.ones(len(P), bool)
    p, c = snap(P), snap(C)
    for i in range(len(P)):
        out[i] = not crosses(p[i], c[i], a, b).any()
    for t in (.25, .5, .75):
        q = P + (C - P) * t
        off = np.flatnonzero(out & ~inside(q, A, B))
        if len(off):
            d = np.min([seg2(q[off], u, v) for u, v in zip(A, B)], 0)
            out[off[d > .25]] = False
    return out


def spread(d, near):
    """Plus courts chemins de sommet en sommet, à partir des distances déjà connues"""
    heap = [(e, i) for i, e in enumerate(d) if e < FAR]
    heapq.heapify(heap)
    while heap:
        e, i = heapq.heappop(heap)
        if e > d[i]:
            continue
        for j, size in near[i]:
            if e + size < d[j]:
                d[j] = e + size
                heapq.heappush(heap, (d[j], j))
    return d


def distances(V, F, E, bones):
    """Distance de chaque sommet à chaque os, sans sortir de la forme : os × points"""
    near = [set() for _ in V]
    for t in F.tolist():
        for k in range(3):
            near[t[k]].update((t[k - 1], t[k - 2]))
    near = [[(j, math.dist(V[i], V[j])) for j in sorted(q)] for i, q in enumerate(near)]
    A, B, out = V[E[:, 0]], V[E[:, 1]], []
    for a, b in bones:
        straight = np.sqrt(seg2(V, a, b))
        t = np.clip((V - a) @ (b - a) / max((b - a) @ (b - a), 1e-12), 0, 1)[:, None]
        d = np.array(spread(np.where(seen(V, a + (b - a) * t, A, B), straight, FAR).tolist(), near))
        out.append(np.where(d >= FAR, 1e6 + straight, d))              # os d'un autre morceau : seulement s'il n'y a rien d'autre
    return np.array(out)


def auto(V, F, E, bones, blend=.55, most=4):
    """bones : [(début, bout)] → poids, points × os. blend : largeur du fondu d'un os à l'autre, 0 = net ; most : os au plus par sommet"""
    bones = [(np.asarray(a, float), np.asarray(b, float)) for a, b in bones]
    if not bones:
        return np.zeros((len(V), 0))
    D, size = distances(V, F, E, bones), np.array([math.dist(a, b) for a, b in bones])
    first = np.zeros(len(V), int)
    for k in range(1, len(bones)):
        first = np.where(D[k] < D[first, np.arange(len(V))] - 1e-6, k, first)
    d0 = D[first, np.arange(len(V))]
    wide = blend * np.minimum(size[first][None], size[:, None])
    # √(d² − d0²) : la distance le long de l'os pour deux os qui se suivent, donc une frontière droite
    t = 1 - np.sqrt(np.maximum(0, D * D - d0 * d0)) / np.maximum(wide, 1e-6)
    W = np.where((t > 0) & (wide >= 1e-6), t * t * (3 - 2 * t), 0)
    W[first, np.arange(len(V))] = 1
    return trim(W.T, most)


def trim(W, most):
    """Garde les plus forts, et ramène chaque sommet à un total de 1"""
    rank = np.argsort(np.argsort(-W, 1, kind="stable"), 1, kind="stable")
    W = np.where((rank < most) & (W >= 1e-3), W, 0)
    return W / np.maximum(W.sum(1, keepdims=True), 1e-12)
