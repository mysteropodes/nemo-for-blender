"""Les traits d'une lettre, dans l'ordre où une main les fait. Le modèle de la lettre (ecrire_modeles.py) est posé sur le squelette de la vraie lettre : chaque trait du modèle y cherche
le chemin qui lui ressemble le plus. Une lettre sans modèle, ou trop différente du sien, suit les règles de l'écriture : de haut en bas, de gauche à droite, un trait file tout droit aux carrefours."""
import math
import unicodedata
from functools import cmp_to_key
import numpy as np
from .ecrire_modeles import models
from .ecrire_squelette import Skeleton, length

PRUNE, SLANTS = (.9, 1.45, 2.6, 4.2, 6.5), (0.0, .22)        # empattements : jusqu'où en faire abstraction ; penchants essayés
WORST = .025                                            # au-delà, la lettre ne ressemble pas à son modèle


# Le squelette en petits points reliés, avec la distance d'un point à l'autre en suivant les traits
class Web:
    def __init__(self, sk):
        self.P, self.link, names = [], {}, {}
        for n, p in sk.nodes.items():
            names[n] = self._add(p)
        gap = 4 * sk.step
        for a, b, P in sk.edges:
            k = max(1 if a != b else 4, round(length(P) / gap))
            D = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
            t = np.linspace(0, D[-1], k + 1)[1:-1]
            row = [names[a], *(self._add((np.interp(v, D, P[:, 0]), np.interp(v, D, P[:, 1]))) for v in t), names[b]]
            for u, v in zip(row, row[1:]):
                d = max(math.dist(self.P[u], self.P[v]), 1e-6)
                self.link.setdefault(u, {})[v] = self.link.setdefault(v, {})[u] = d
        self.P = np.array(self.P)
        n = len(self.P)
        G = np.full((n, n), 1e6)
        np.fill_diagonal(G, 0)
        for u, V in self.link.items():
            for v, d in V.items():
                G[u, v] = min(G[u, v], d) if u != v else 0
        for k in range(n):
            np.minimum(G, G[:, k:k + 1] + G[k:k + 1], out=G)
        self.G = G
        self.lo, self.hi = self.P.min(0), self.P.max(0)

    def _add(self, p):
        self.P.append(tuple(p))
        return len(self.P) - 1

    def between(self, a, b):
        """Les points d'un bout à l'autre, par le plus court chemin"""
        way = [a]
        while way[-1] != b:
            u = way[-1]
            way.append(min(self.link[u], key=lambda v: self.link[u][v] + self.G[v, b]))
            if len(way) > len(self.P):
                break
        return way

    def follow(self, M, size):
        """Le chemin du squelette qui ressemble le plus à la ligne M → (écart moyen, points)"""
        n = max(3, math.ceil(length(M) / (.07 * size)))
        D = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(M, axis=0).T))])
        t = np.linspace(0, D[-1], n + 1)
        Q = np.stack([np.interp(t, D, M[:, k]) for k in (0, 1)], 1) / size
        E = ((Q[:, None] - self.P[None] / size) ** 2).sum(2)
        gap, G = np.hypot(*np.diff(Q, axis=0).T), self.G / size
        cost, back = E[0].copy(), []
        for k in range(1, n + 1):
            C = cost[:, None] + .5 * (G - gap[k - 1]) ** 2
            back.append(C.argmin(0))
            cost = C.min(0) + E[k]
        at = [int(cost.argmin())]
        for B in reversed(back):
            at.append(int(B[at[-1]]))
        at.reverse()
        way = at[:1]
        for a, b in zip(at, at[1:]):
            way += self.between(a, b)[1:]
        return float(cost.min()) / (n + 1), way


def _useful(web, way, seen):
    """Le chemin sans ce qui repasse, au début ou à la fin, sur un trait déjà fait"""
    pair = [frozenset(q) for q in zip(way, way[1:])]
    a, b = 0, len(pair)
    while a < b and pair[a] in seen:
        a += 1
    while b > a and pair[b - 1] in seen:
        b -= 1
    return way[a:b + 1] if b > a else []


def _left(web, seen):
    """Longueur de squelette que personne n'a suivie, et ses morceaux"""
    todo, out = {frozenset((u, v)) for u, V in web.link.items() for v in V if u != v} - seen, []
    while todo:
        heap, part = [todo.pop()], set()
        while heap:
            e = heap.pop()
            part.add(e)
            more = {q for q in todo if q & e}
            todo -= more
            heap += more
        out.append(part)
    return out


def _weigh(web, part):
    return sum(web.link[u][v] for u, v in (tuple(e) for e in part))


def fitted(sk, ways, floor=None):
    """→ (écart, toile, traits, liens suivis) : la meilleure façon d'écrire parmi ways. floor : la ligne de base, quand un signe pend sous la lettre (ç)"""
    best, whole = (1e9, None, [], set()), np.concatenate([P for _a, _b, P in sk.edges])
    whole = np.maximum(np.ptp(whole, axis=0), 1e-6)
    had = None
    for prune in PRUNE:
        cut = sk.pruned(prune)
        if had == len(cut.edges):                       # rien de plus à enlever
            continue
        had, web = len(cut.edges), Web(cut)
        size = float(max(web.hi - web.lo)) or 1.0
        lost_x, lost_y = np.maximum(1 - (web.hi - web.lo) / whole, 0) * whole / whole.max()      # une branche entière coupée avec ses empattements
        base = web.lo if floor is None else np.maximum(web.lo, (-9, floor))
        for way in ways:
            for slant in SLANTS:
                S = [np.array(s) for s in way]
                S = [np.stack([s[:, 0] + slant * s[:, 1], s[:, 1]], 1) for s in S]
                lo, hi = np.concatenate(S).min(0), np.concatenate(S).max(0)
                wide = np.where(hi - lo > .02, hi - lo, 1.0)
                fit = lambda s: base + np.where(hi - lo > .02, (s - lo) / wide, .5) * (web.hi - base)
                cost, seen, out, N, lost = 0.0, set(), [], 0, 0.0
                for s in S:
                    M = fit(s)
                    c, path = web.follow(M, size)
                    cost, N = cost + c * length(M), N + length(M)
                    path = _useful(web, path, seen)
                    lost += max(0.0, length(M) - .15 * size - (length(web.P[path]) if path else 0.0)) / size
                    seen |= {frozenset(q) for q in zip(path, path[1:])}
                    out.append(path)
                cost = cost / max(N, 1e-6) + .02 * sum(_weigh(web, q) for q in _left(web, seen)) / size + .03 * lost + .01 * sum(not p for p in out) + .0012 * len(S) + .1 * max(lost_y - .06, 0) + .02 * lost_x
                if cost < best[0]:
                    best = (cost, web, [p for p in out if p], seen)
    return best


# ---------------------------------------------------------------- sans modèle
def _straight(sk):
    """Les arêtes mises bout à bout : à chaque carrefour, celles qui se prolongent ne font qu'un trait"""
    ends = {}
    for k, (a, b, P) in enumerate(sk.edges):
        for n, Q, side in ((a, P, 0), (b, P[::-1], 1)):
            at = Q[min(len(Q) - 1, 12)] - Q[0]
            ends.setdefault(n, []).append((k, side, at / (np.linalg.norm(at) or 1)))
    mate = {}
    for n, E in ends.items():
        pairs = sorted((float(E[i][2] @ E[j][2]), i, j) for i in range(len(E)) for j in range(i))
        used = set()
        for dot, i, j in pairs:
            if (dot < -.72 or len(E) == 2) and not {i, j} & used:
                used |= {i, j}
                mate[E[i][:2]], mate[E[j][:2]] = E[j][:2], E[i][:2]
    done, out = set(), []

    def run(k, side):
        way = []
        while k not in done:
            done.add(k)
            P = sk.edges[k][2]
            P = P if side == 0 else P[::-1]
            way.append(P if not way else P[1:])
            q = mate.get((k, 1 - side))
            if q is None:
                break
            k, side = q
        return np.concatenate(way)
    for k in range(len(sk.edges)):
        for side in (0, 1):
            if k not in done and (k, side) not in mate:
                out.append(run(k, side))
    for k in range(len(sk.edges)):
        if k not in done:
            out.append(run(k, 0))
    return out


def turned(P, step):
    """Le sens de la main : un anneau part du haut et tourne à gauche, un trait descend ou va à droite"""
    if len(P) > 3 and math.dist(P[0], P[-1]) < 3 * step:
        P = P[:-1]
        P = np.roll(P, -int(P[:, 1].argmax()), 0)
        area = (P[:, 0] * np.roll(P[:, 1], -1) - P[:, 1] * np.roll(P[:, 0], -1)).sum()
        P = P if area > 0 else np.concatenate([P[:1], P[:0:-1]])
        return np.concatenate([P, P[:1]])
    (x, y), (u, v) = P[0], P[-1]
    return P[::-1] if (v - y > .35 * abs(u - x) if abs(v - y) > .35 * abs(u - x) else u < x) else P


def ruled(sk):
    """Les traits d'une lettre sans modèle"""
    s = sk.pruned(PRUNE[2])
    L = [turned(P, s.step) for P in _straight(s)]
    size = max(np.ptp(np.concatenate(L), axis=0)) or 1.0
    L = [P for P in L if length(P) > .04 * size] or L
    return sorted(L, key=lambda P: (round(-P[:, 1].max() / size * 3), P[:, 0].min()))


# ---------------------------------------------------------------- la lettre entière
def _round(P, step):
    """La ligne débarrassée de son escalier de points"""
    ring = len(P) > 6 and math.dist(P[0], P[-1]) < 1e-9
    D = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    if D[-1] < 1e-6:
        return P[:1]
    n = max(2, round(D[-1] / (2 * step)))
    t = np.linspace(0, D[-1], n + 1)
    Q = np.stack([np.interp(t, D, P[:, k]) for k in (0, 1)], 1)
    for _k in range(3):
        R = Q.copy()
        R[1:-1] = (Q[:-2] + 2 * Q[1:-1] + Q[2:]) / 4
        if ring:
            R[0] = R[-1] = (Q[-2] + 2 * Q[0] + Q[1]) / 4
        Q = R
    return Q


def _dot(sk, group):
    """Un point, ou un signe si ramassé que son squelette n'a presque pas de longueur"""
    return sum(length(P) for a, _b, P in sk.edges if a in group) < 6 * sk.step


def strokes(loops, char=""):
    """[ligne de points] : les traits de la lettre dessinée par ces contours, dans l'ordre"""
    sk = Skeleton(loops)
    if not sk.nodes:
        return []
    base = unicodedata.normalize("NFD", char)[:1] or char
    ways, G = models(base), sk.groups()
    span = lambda g: sum(length(P) for a, _b, P in sk.edges if a in g)
    top = lambda g: max(sk.nodes[n][1] for n in g)
    left = lambda g: min(sk.nodes[n][0] for n in g)
    main = max(G, key=span)
    out = []
    if ways and not _dot(sk, main):
        cost, web, paths, seen = fitted(sk.only(main), ways, 0.0 if {"\u0327", "\u0328"} & set(unicodedata.normalize("NFD", char)) else None)
        if cost < WORST:
            out = [web.P[p] for p in paths]
            size = float(max(web.hi - web.lo))
            for part in _left(web, seen):               # une queue, une barre que le modèle n'a pas
                if _weigh(web, part) > .3 * size:
                    out += _loose(web, part, sk.step)
            G.remove(main)
    rest = []
    for g in G:
        s = sk.only(g)
        if _dot(sk, g):
            p = np.mean([sk.nodes[n] for n in g], 0)
            rest.append((g, [np.array([p, p])]))
        else:
            rest.append((g, ruled(s)))
    if out:                                             # le corps d'abord, puis le point et les accents
        rest.sort(key=lambda q: left(q[0]))
        lines = out + [P for _g, L in rest for P in L]
    else:
        right = lambda g: max(sk.nodes[n][0] for n in g)
        apart = lambda a, b: left(a) > right(b) + .06 or left(b) > right(a) + .06
        rest.sort(key=cmp_to_key(lambda a, b: left(a[0]) - left(b[0]) if apart(a[0], b[0]) else top(b[0]) - top(a[0])))
        lines = [P for _g, L in rest for P in L]
    return [_round(np.asarray(P, float), sk.step) for P in lines]


def _loose(web, part, step):
    s = object.__new__(Skeleton)
    s.step, s.loops, s.nodes, s.edges = step, None, {}, []
    for e in part:
        a, b = tuple(e)
        s.nodes[a], s.nodes[b] = web.P[a], web.P[b]
        s.edges.append((a, b, np.array([web.P[a], web.P[b]])))
    s._merge()
    return [turned(P, step) for P in _straight(s)]
