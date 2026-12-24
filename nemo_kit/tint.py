"""La couleur suit le trait : entre deux dessins, le bord d'un aplat du pot de peinture reste accroché aux traits qui l'entourent,
au lieu de passer tout droit d'un contour à l'autre."""
import numpy as np
from . import fill2d
from .traits_compares import SOFT

SEED, FILL = "pot_graine", 1                            # marque du pot, matière des aplats
NEAR = .03                                              # un bord est tenu par un trait à moins de cette part du dessin
SAME = .55                                              # part commune à partir de laquelle deux aplats n'en font qu'un


def poured(q):
    """Cet élément du dessin est-il un aplat posé par le pot ?"""
    at = q["at"]
    return SEED in at and bool(at[SEED][2][0][2]) and "material_index" in at and int(at["material_index"][2][0][0]) == FILL


def layers(L, rows):
    """Les aplats, contour et trous ensemble : [[rangs]]"""
    out = {}
    for i in rows:
        out.setdefault(int(L[i]["at"]["fill_id"][2][0][0]) if "fill_id" in L[i]["at"] else -1 - i, []).append(i)
    return list(out.values())


def common(P, Q, n=48):
    """Part commune de deux aplats, de 0 à 1"""
    X = np.concatenate(P + Q)
    lo, hi = X.min(0), X.max(0)
    x, y = (np.linspace(lo[k], hi[k], n + 2)[1:-1] for k in (0, 1))
    def mask(L):
        M = np.zeros((n, n), bool)
        for q in L:
            a, b = q, np.roll(q, -1, 0)
            up = (a[:, 1] > y[:, None]) != (b[:, 1] > y[:, None])                            # rangées × côtés
            with np.errstate(divide="ignore", invalid="ignore"):
                at = (b[:, 0] - a[:, 0]) * (y[:, None] - a[:, 1]) / (b[:, 1] - a[:, 1]) + a[:, 0]
            M ^= (np.where(up, at, -np.inf)[:, None] > x[:, None]).sum(2) % 2 == 1
        return M
    p, q = mask(P), mask(Q)
    return float((p & q).sum() / max((p | q).sum(), 1))


class Coat:
    """Un aplat accroché aux traits"""

    def __init__(self, L, rows, parts, end, rank, goal=None):
        """parts : les traits en mouvement ; end : l'aplat vient du dessin d'arrivée ; goal : l'aplat visé, de l'autre côté"""
        self.L, self.rank, self.end, self.other = [L[i] for i in rows], rank, end, None
        X = np.concatenate([(q.Q if end else q.P)[:, :2] for q in parts])
        Y = np.concatenate([(q.P if end else q.Q)[:, :2] for q in parts])
        own = np.repeat(np.arange(len(parts)), [len(q.P) for q in parts])
        size = float(np.linalg.norm(np.ptp(X, axis=0)))
        self.parts, self.start = parts, np.cumsum([0] + [len(q.P) for q in parts])
        self.tan = tangents(X, own)
        self.edge = [self.hold(q["xy"][:, :2], X, Y, own, size, goal) for q in self.L]

    def hold(self, p, X, Y, own, size, goal):
        """À quel trait tient chaque point du bord. Au voisinage de deux traits : celui qui mène aussi au bon endroit à l'arrivée, sans sauter de l'un à l'autre"""
        step = max(size / 150, float(np.linalg.norm(np.diff(np.concatenate([p, p[:1]]), axis=0), axis=1).sum()) / 400)
        p = fill2d.dense(np.concatenate([p, p[:1]]), step)[:-1]
        d = np.linalg.norm(p[:, None] - X[None], axis=2)
        cut = np.flatnonzero(np.diff(own, prepend=-1))
        best = np.minimum.reduceat(d, cut, axis=1)                                          # points × traits
        few = np.argsort(best.min(0))[:12]
        few = few[best[:, few].min(0) < NEAR * size]
        if not len(few):
            return p, None, None, None
        at = np.stack([cut[k] + d[:, cut[k]:cut[k] + int((own == k).sum())].argmin(1) for k in few], 1)
        cost = best[:, few] / size
        if goal is not None:
            G = np.concatenate([fill2d.dense(np.concatenate([q, q[:1]]), step * 2) for q in goal])
            cost = cost + np.sqrt(((Y[at][:, :, None] - G) ** 2).sum(3).min(2)) / size
        n, run, back = len(p), np.zeros(len(few)), []
        for i in range(n):                              # le chemin le moins cher le long du bord
            k = int(run.argmin())
            stay = run <= run[k] + .02
            back.append(np.where(stay, np.arange(len(few)), k))
            run = np.where(stay, run, run[k] + .02) + cost[i]
        k, way = int(run.argmin()), np.zeros(n, int)
        for i in range(n - 1, -1, -1):
            way[i] = k
            k = back[i][k]
        r = np.arange(n)
        held = best[r, few[way]] < NEAR * size
        return p, at[r, way], held, (p - X[at[r, way]]) @ (1, 1j)

    def at(self, pos):
        """Les contours, les traits étant en pos {id: points}"""
        Z = np.concatenate([pos[id(q)][:, :2] for q in self.parts])
        own = np.repeat(np.arange(len(self.parts)), np.diff(self.start))
        tan, out = tangents(Z, own), []
        for p, at, held, off in self.edge:
            if at is None or not held.any():
                return None
            off = off * tan[at] * self.tan[at].conj()
            v = Z[at] + np.column_stack([off.real, off.imag]) - p
            if not held.all():                          # là où rien ne tient le bord, entre ses deux voisins tenus
                i, n = np.flatnonzero(held), len(p)
                v = np.column_stack([np.interp(np.arange(n), np.concatenate([i - n, i, i + n]), np.tile(v[i, k], 3)) for k in (0, 1)])
            out.append(p + v)
        return out

    def draw(self, pos, t):
        """Les éléments du dessin à l'instant t"""
        out = []
        for q, xy in zip(self.L, self.at(pos)):
            at, n = {}, len(xy)
            for name, (kind, domain, v) in q["at"].items():
                if domain == "POINT":
                    v = np.repeat(v[:1], n, 0)
                elif self.other is not None and kind in SOFT and name in self.other["at"]:
                    u = 1 - t if self.end else t
                    v = v * (1 - u) + self.other["at"][name][2] * u
                at[name] = kind, domain, v
            xy = np.column_stack([xy, np.zeros(n)])
            at["position"] = "FLOAT_VECTOR", "POINT", xy
            out.append({"loop": True, "xy": xy, "at": at})
        return out


def tangents(X, own):
    z = X @ (1, 1j)
    a, b = np.r_[z[1:], z[-1]], np.r_[z[0], z[:-1]]
    last, first = np.r_[own[1:] != own[:-1], True], np.r_[True, own[1:] != own[:-1]]
    d = np.where(last, z, a) - np.where(first, z, b)
    return d / np.maximum(abs(d), 1e-12)


def coats(A, B, a, b, parts):
    """Les aplats a du dessin A et b du dessin B, accrochés aux traits → (accrochés, rangs restants de A, rangs restants de B)"""
    out, left_a, left_b, G = [], [], [], layers(B, b)
    ends, starts = {id(q): q.Q for q in parts}, {id(q): q.P for q in parts}
    spread = lambda E: sum(abs(fill2d.area(q)) * (-1 if n else 1) for n, q in enumerate(E))                              # contour moins trous
    edge = lambda rows: [B[j]["xy"][:, :2] for j in rows]
    for rows in layers(A, a):
        c = Coat(A, rows, parts, False, rows[0])
        X, best = c.at(ends), None
        if X is not None:
            best = max(((common(X, edge(g)), n) for n, g in enumerate(G) if g), default=None)
        if best is None or best[0] < .2:
            left_a.append(rows)
            continue
        g = G[best[1]]
        c = Coat(A, rows, parts, False, rows[0], edge(g))
        X = c.at(ends)
        if X is None or common(X, edge(g)) < SAME:
            left_a.append(rows)
            continue
        c.other, G[best[1]] = B[g[0]], None
        if spread(edge(g)) > 1.01 * spread(X):          # un trait cachait une partie de l'aplat au départ : on part du dessin où il est entier
            old = [A[i]["xy"][:, :2] for i in rows]
            d = Coat(B, g, parts, True, rows[0], old)
            X = d.at(starts)
            if X is not None and common(X, old) >= SAME:
                d.other = A[rows[0]]
                d.L = [{**q, "at": {**q["at"], **{n: A[rows[0]]["at"][n] for n in ("fill_id",) if n in A[rows[0]]["at"]}}} for q in d.L]
                c = d
        out.append(c)
    return out, [i for r in left_a for i in r], [j for g in G if g for j in g]
