"""Le squelette d'une lettre : la ligne au milieu de ses traits, et l'épaisseur du trait en chaque point. Calculé sur une petite image de la lettre, en numpy.
Tout est en parts de la taille du texte : une lettre fait à peu près 1 de haut."""
import numpy as np

FINE = 150                                              # points sur le plus grand côté


def inked(P, loops):
    """Ces points sont-ils dans la lettre ? Même règle que le remplissage de Blender : un trou compte pour un"""
    x, y = P[:, 0], P[:, 1]
    odd = np.zeros(len(P), bool)
    for L in loops:
        a, b = L, np.roll(L, -1, 0)
        for (x0, y0), (x1, y1) in zip(a, b):
            if y0 != y1:
                cross = (y0 > y) != (y1 > y)
                odd ^= cross & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return odd


def edge_distance(P, loops):
    """Distance de chaque point au bord de la lettre"""
    A = np.concatenate(loops)
    V = np.concatenate([np.roll(L, -1, 0) - L for L in loops])
    q = np.maximum((V * V).sum(1), 1e-12)
    out = np.empty(len(P))
    for k in range(0, len(P), 2000):
        W = P[k:k + 2000, None] - A[None]
        t = np.clip((W * V[None]).sum(2) / q, 0, 1)
        out[k:k + 2000] = np.sqrt(((W - t[..., None] * V[None]) ** 2).sum(2).min(1))
    return out


def _thin(m):
    """Amincissement de Zhang et Suen : il reste une ligne d'un point de large, reliée comme la lettre"""
    m = np.pad(m, 1).astype(np.uint8)
    while True:
        gone = 0
        for turn in (0, 1):
            n = [np.roll(m, s, (0, 1)) for s in ((1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1))]
            count = sum(n)
            steps = sum((n[k] == 0) & (n[(k + 1) % 8] == 1) for k in range(8))
            a, b = ((n[0] * n[2] * n[4], n[2] * n[4] * n[6]), (n[0] * n[2] * n[6], n[0] * n[4] * n[6]))[turn]
            off = (m == 1) & (count >= 2) & (count <= 6) & (steps == 1) & (a == 0) & (b == 0)
            m[off] = 0
            gone += int(off.sum())
        if not gone:
            return m[1:-1, 1:-1].astype(bool)


def _links(cells):
    """{point : ses voisins} ; une diagonale déjà reliée par un angle droit ne compte pas"""
    S, out = set(cells), {}
    for r, c in cells:
        near = [(r + a, c + b) for a, b in ((0, 1), (0, -1), (1, 0), (-1, 0)) if (r + a, c + b) in S]
        near += [(r + a, c + b) for a, b in ((1, 1), (1, -1), (-1, 1), (-1, -1)) if (r + a, c + b) in S and (r + a, c) not in S and (r, c + b) not in S]
        out[(r, c)] = near
    return out


# edges : [(nœud, nœud, points)] ; nodes : {numéro : place}. Un anneau sans carrefour est une arête d'un nœud vers lui-même
class Skeleton:
    def __init__(self, loops):
        self.loops = loops
        lo, hi = np.concatenate(loops).min(0), np.concatenate(loops).max(0)
        self.step = step = float(max(hi - lo)) / FINE
        nx, ny = (np.ceil((hi - lo) / step).astype(int) + 1)
        gx, gy = np.meshgrid(lo[0] + (np.arange(nx) + .5) * step, lo[1] + (np.arange(ny) + .5) * step)
        grid = np.stack([gx.ravel(), gy.ravel()], 1)
        m = _thin(inked(grid, loops).reshape(ny, nx))
        at = lambda q: (lo[0] + (q[1] + .5) * step, lo[1] + (q[0] + .5) * step)
        self.nodes, self.edges = {}, []
        self._trace([tuple(int(v) for v in q) for q in np.argwhere(m)], at)
        self._weld()
        for L in loops:                                 # un point rond peut fondre tout entier : le remettre en son milieu
            a, b = L.min(0), L.max(0)
            if inked((a + b)[None] / 2, loops)[0] and not any((a <= p).all() and (p <= b).all() for _n, _m, P in self.edges for p in P) and not any((a <= p).all() and (p <= b).all() for p in self.nodes.values()):
                self.nodes[max(self.nodes, default=-1) + 1] = (a + b) / 2

    def _trace(self, cells, at):
        near = _links(cells)
        knots = {q for q in cells if len(near[q]) != 2}
        name, seen = {q: n for n, q in enumerate(sorted(knots))}, set()
        self.nodes = {n: np.array(at(q)) for q, n in name.items()}

        def walk(a, b):
            way = [a, b]
            while way[-1] not in name:
                way.append(next(q for q in near[way[-1]] if q != way[-2]))
                if len(way) > len(cells) + 2:
                    break
            return way
        for a in sorted(knots):
            for b in near[a]:
                if (a, b) in seen:
                    continue
                way = walk(a, b)
                seen |= {(a, b), (way[-1], way[-2])}
                self.edges.append((name[a], name[way[-1]], np.array([at(q) for q in way])))
        done = {q for e in seen for q in e} | knots
        met = {tuple(np.round(p, 6)) for _a, _b, P in self.edges for p in P}
        for q in sorted(cells, reverse=True):           # les anneaux : « o »
            if q in done or tuple(np.round(at(q), 6)) in met:
                continue
            n = len(self.nodes)
            name[q], self.nodes[n] = n, np.array(at(q))
            way = walk(q, near[q][0])
            met |= {tuple(np.round(at(p), 6)) for p in way}
            self.edges.append((n, n, np.array([at(p) for p in way])))

    def _weld(self):
        """Deux carrefours presque au même endroit n'en font qu'un"""
        while True:
            deg = self.degrees()
            k = next((k for k, (a, b, P) in enumerate(self.edges) if a != b and deg[a] > 2 and deg[b] > 2 and _length(P) < 4 * self.step), None)
            if k is None:
                return
            a, b, _P = self.edges.pop(k)
            mid = (self.nodes[a] + self.nodes.pop(b)) / 2
            self.nodes[a] = mid
            self.edges = [(a if u == b else u, a if v == b else v, P) for u, v, P in self.edges]
            self._pin()

    def _pin(self):
        for a, b, P in self.edges:
            P[0], P[-1] = self.nodes[a], self.nodes[b]

    def degrees(self):
        d = dict.fromkeys(self.nodes, 0)
        for a, b, _P in self.edges:
            d[a] += 1
            d[b] += 1
        return d

    def pruned(self, ratio):
        """Le même sans ses barbules : les petits bouts (empattements, coins) plus courts que ratio fois la demi-épaisseur du trait qui les porte"""
        s = object.__new__(Skeleton)
        s.loops, s.step, s.nodes, s.edges = self.loops, self.step, {k: v.copy() for k, v in self.nodes.items()}, [(a, b, P.copy()) for a, b, P in self.edges]
        while True:
            deg = s.degrees()
            tips = [(a, b, P) if deg[b] == 1 else (b, a, P) for a, b, P in s.edges if a != b and (deg[a] == 1) != (deg[b] == 1)]
            tips = sorted((_length(P) / max(float(edge_distance(s.nodes[a][None], s.loops)[0]), s.step), a, b) for a, b, P in tips if deg[a] > 2)
            if not tips or tips[0][0] > ratio:
                return s
            gone = {b for r, a, b in tips if a == tips[0][1] and r <= ratio}         # les deux moitiés d'un empattement ensemble : le bout du trait reste droit
            s.edges = [e for e in s.edges if not gone & set(e[:2])]
            for n in gone:
                del s.nodes[n]
            s._merge()

    def _merge(self):
        """Un carrefour qui n'a plus que deux branches redevient un point du trait"""
        while True:
            deg = self.degrees()
            n = next((n for n, d in deg.items() if d == 2 and sum(n in e[:2] for e in self.edges) == 2), None)
            if n is None:
                return
            (a, b, P), (c, d, Q) = [e for e in self.edges if n in e[:2]]
            if b != n:
                a, P = b, P[::-1]
            if c != n:
                d, Q = c, Q[::-1]
            self.edges = [e for e in self.edges if n not in e[:2]] + [(a, d, np.concatenate([P, Q[1:]]))]
            del self.nodes[n]

    def groups(self):
        """Les morceaux séparés de la lettre (le point du « i ») : [ensemble de nœuds]"""
        out = [{n} for n in self.nodes]
        for a, b, _P in self.edges:
            A, B = next(g for g in out if a in g), next(g for g in out if b in g)
            if A is not B:
                A |= B
                out.remove(B)
        return out

    def only(self, group):
        s = object.__new__(Skeleton)
        s.loops, s.step = self.loops, self.step
        s.nodes = {n: p for n, p in self.nodes.items() if n in group}
        s.edges = [e for e in self.edges if e[0] in group]
        return s


def _length(P):
    return float(np.hypot(*np.diff(P, axis=0).T).sum())


length = _length
