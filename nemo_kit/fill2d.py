"""Le calcul du pot de peinture : trouver la zone fermée autour d'un point, trous compris, et en tirer un contour.
Rien ici ne dépend de la vue : même résultat quel que soit le zoom. Tout est en numpy."""
import numpy as np

MAXI = 1500                                             # finesse : cases sur le plus grand côté


class Sheet:
    """Une feuille quadrillée où les traits sont des murs"""

    def __init__(self, lines, gap=0.0, limit=None):
        """lines : [(points N×2, fermé, rayon)] ; gap : longueur des trous à fermer"""
        self.lines = [(np.asarray(p, float), c, r) for p, c, r in lines if len(p)]
        P = np.concatenate([p for p, _c, _r in self.lines]) if self.lines else np.zeros((1, 2))
        lo, hi = P.min(0), P.max(0)
        self.cell = max(float((hi - lo).max()) / MAXI, .003)
        self.org = lo - self.cell * 4
        self.n = np.ceil((hi - self.org) / self.cell).astype(int) + 5
        self.wall = np.zeros((self.n[1], self.n[0]), bool)
        for p, c, _r in self.lines:
            self.draw(np.concatenate([p, p[:1]]) if c and len(p) > 2 else p)
        self.links = bridges(self.lines, gap) if gap > 0 else []
        for a, b in self.links:
            self.draw(np.array([a, b]))
        r = [r for _p, _c, r in self.lines if r > 0]
        self.thin = float(np.median(r)) if r else 0.0

    def draw(self, p):
        if len(p) > 1:
            d = np.linalg.norm(np.diff(p, axis=0), axis=1)
            k = np.maximum(np.ceil(d / self.cell * 2.2).astype(int), 1)
            i = np.repeat(np.arange(len(k)), k)
            t = (np.arange(k.sum()) - np.repeat(np.cumsum(k) - k, k)) / np.repeat(k, k)
            p = np.concatenate([p[i] + (p[i + 1] - p[i]) * t[:, None], p[-1:]])
        q = np.clip(((p - self.org) / self.cell).astype(int), 0, self.n - 1)
        self.wall[q[:, 1], q[:, 0]] = True

    def at(self, xy):
        q = ((np.asarray(xy[:2], float) - self.org) / self.cell).astype(int)
        return (int(q[0]), int(q[1])) if (q >= 0).all() and (q < self.n).all() else None

    def runs(self):
        """Rangée par rangée, les suites de cases libres : [(débuts, fins)]"""
        if not hasattr(self, "_runs"):
            free = np.pad(~self.wall, ((0, 0), (1, 1))).astype(np.int8)
            d = np.diff(free, axis=1)
            ya, xa = np.nonzero(d == 1)
            yb, xb = np.nonzero(d == -1)
            rows = np.searchsorted(ya, np.arange(len(free) + 1))
            self._runs = xa, xb, rows
        return self._runs

    def zone(self, xy):
        """Les cases de la zone fermée autour du point, ou None si elle s'ouvre sur le dehors"""
        q = self.at(xy)
        if q is None:
            return None
        x, y = q
        if self.wall[y, x]:                             # cliqué sur un trait : la case libre la plus proche
            w = 4
            ys, xs = np.nonzero(~self.wall[max(0, y - w):y + w + 1, max(0, x - w):x + w + 1])
            if not len(xs):
                return None
            ys, xs = ys + max(0, y - w), xs + max(0, x - w)
            k = int(np.argmin((xs - x) ** 2 + (ys - y) ** 2))
            x, y = int(xs[k]), int(ys[k])
        A, B, rows = self.runs()
        W, H = self.n
        i = rows[y] + int(np.searchsorted(A[rows[y]:rows[y + 1]], x, "right")) - 1
        seen, todo, out = {i}, [(i, y)], np.zeros_like(self.wall)
        while todo:
            i, y = todo.pop()
            a, b = A[i], B[i]
            if a == 0 or b == W or y == 0 or y == H - 1:
                return None
            out[y, a:b] = True
            for v in (y - 1, y + 1):
                r0, r1 = rows[v], rows[v + 1]
                j = r0 + int(np.searchsorted(B[r0:r1], a, "right"))
                while j < r1 and A[j] < b:
                    if j not in seen:
                        seen.add(j)
                        todo.append((j, v))
                    j += 1
        return out

    def shape(self, zone, grow=0.0):
        """Contours de la zone en coordonnées du calque : le dehors d'abord, puis les trous. grow : débord, en plus de passer sous le trait"""
        under = min(max(round(self.thin * .55 / self.cell), 1), 6) + round(grow / self.cell)
        pad = max(under, 0) + 1                         # le débord peut sortir de la feuille
        Z = spread(np.pad(zone, pad), under)
        L = [l for l in loops(Z) if abs(area(l)) > 12]
        out = []
        for l in sorted(L, key=lambda l: -abs(area(l))):
            q = tidy(l)
            if len(q) > 2:
                out.append((q - pad) * self.cell + self.org)
        return out


def bridges(lines, gap):
    """Les petits segments qui ferment les trous : de chaque bout de trait vers le trait le plus proche, puis droit devant lui"""
    P, own, pos = [], [], []
    for n, (p, c, _r) in enumerate(lines):
        q = np.concatenate([p, p[:1]]) if c and len(p) > 2 else p
        q = dense(q, max(gap / 12, 1e-4))
        P.append(q)
        own.append(np.full(len(q), n))
        d = np.linalg.norm(np.diff(q, axis=0), axis=1) if len(q) > 1 else np.zeros(0)
        pos.append(np.concatenate([[0], np.cumsum(d)]))
    if not P:
        return []
    size = [s[-1] for s in pos]
    P, own, pos = np.concatenate(P), np.concatenate(own), np.concatenate(pos)
    out = []
    for n, (p, c, _r) in enumerate(lines):
        if c or len(p) < 2:
            continue
        for end, back, s in ((p[0], p[1:], 0.0), (p[-1], p[-2::-1], size[n])):
            d = np.linalg.norm(P - end, axis=1)
            ok = (d <= gap) & ((own != n) | (np.abs(pos - s) > np.maximum(2.5 * d, gap * .5)))
            if not ok.any():
                continue
            if d[ok].min() < gap * .02:                 # il touche déjà un autre trait
                continue
            far = next((q for q in back if np.linalg.norm(q - end) > gap * .25), back[-1])
            way = end - far
            way = way / max(np.linalg.norm(way), 1e-9)
            i = np.flatnonzero(ok)
            v = (P[i] - end) / np.maximum(d[i], 1e-9)[:, None]
            cost = d[i] * (1.35 - .35 * (v @ way))      # à distance égale, dans le prolongement du trait
            k = i[int(np.argmin(cost))]
            out.append((end.copy(), P[k].copy()))
    return out


def dense(p, step):
    if len(p) < 2:
        return p
    d = np.linalg.norm(np.diff(p, axis=0), axis=1)
    k = np.minimum(np.maximum(np.ceil(d / step).astype(int), 1), 400)
    i = np.repeat(np.arange(len(k)), k)
    t = (np.arange(k.sum()) - np.repeat(np.cumsum(k) - k, k)) / np.repeat(k, k)
    return np.concatenate([p[i] + (p[i + 1] - p[i]) * t[:, None], p[-1:]])


def spread(Z, n):
    """Grossit (n > 0) ou maigrit (n < 0) la zone de n cases"""
    M = Z if n >= 0 else ~Z
    for k in range(abs(int(n))):
        N = M.copy()
        N[1:] |= M[:-1]
        N[:-1] |= M[1:]
        N[:, 1:] |= M[:, :-1]
        N[:, :-1] |= M[:, 1:]
        if k % 2:                                       # une fois sur deux en carré : le débord reste rond
            N[1:, 1:] |= M[:-1, :-1]
            N[:-1, :-1] |= M[1:, 1:]
            N[1:, :-1] |= M[:-1, 1:]
            N[:-1, 1:] |= M[1:, :-1]
        M = N
    return M if n >= 0 else ~M


def loops(Z):
    """Les bords de la zone, en coins de cases. Dehors dans un sens, trous dans l'autre"""
    M = np.pad(Z, 1)
    nxt = {}
    for (dy, dx), (a, b) in (((-1, 0), ((0, 0), (1, 0))), ((0, 1), ((1, 0), (1, 1))), ((1, 0), ((1, 1), (0, 1))), ((0, -1), ((0, 1), (0, 0)))):
        y, x = np.nonzero(M & ~np.roll(M, (-dy, -dx), (0, 1)))
        for p, q in zip(zip((x + a[0] - 1).tolist(), (y + a[1] - 1).tolist()), zip((x + b[0] - 1).tolist(), (y + b[1] - 1).tolist())):
            nxt.setdefault(p, []).append(q)
    out = []
    while nxt:
        s, L = next(iter(nxt)), []
        p, was = s, None
        while True:
            Q = nxt[p]
            k = 0
            if len(Q) > 1 and was:                      # deux coins qui se touchent : tourner au plus serré
                d = (p[0] - was[0], p[1] - was[1])
                k = next((n for n, q in enumerate(Q) if (q[0] - p[0], q[1] - p[1]) == (-d[1], d[0])), 0)
            q = Q.pop(k)
            if not Q:
                del nxt[p]
            L.append(p)
            was, p = p, q
            if p == s:
                break
        out.append(np.array(L, float))
    return out


def area(p):
    x, y = p[:, 0], p[:, 1]
    return float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2


def tidy(p, tol=.4):
    """Escalier de cases → contour lisse et court"""
    for _k in range(3):
        p = (np.roll(p, 1, 0) + 2 * p + np.roll(p, -1, 0)) / 4
    if len(p) < 8:
        return p
    k = int(np.argmax(np.linalg.norm(p - p.mean(0), axis=1)))
    p = np.roll(p, -k, 0)
    h = int(np.argmax(np.linalg.norm(p - p[0], axis=1)))
    q = np.concatenate([p, p[:1]])
    keep = np.zeros(len(q), bool)
    keep[[0, h, len(q) - 1]] = True
    todo = [(0, h), (h, len(q) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        v, w = q[b] - q[a], q[a + 1:b] - q[a]
        n = np.linalg.norm(v)
        d = np.abs(v[0] * w[:, 1] - v[1] * w[:, 0]) / n if n > 1e-9 else np.linalg.norm(w, axis=1)
        m = int(np.argmax(d))
        if d[m] > tol:
            m += a + 1
            keep[m] = True
            todo += [(a, m), (m, b)]
    return q[:-1][keep[:-1]]


def inside(p, L):
    """Le point est-il dans l'aplat (trous exclus) ?"""
    n = 0
    for q in L:
        a, b = q, np.roll(q, -1, 0)
        c = (a[:, 1] > p[1]) != (b[:, 1] > p[1])
        with np.errstate(divide="ignore", invalid="ignore"):
            n += int((c & (p[0] < (b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) / (b[:, 1] - a[:, 1]) + a[:, 0])).sum())
    return n % 2 == 1


def heart(L, k=36):
    """Un point bien au milieu de l'aplat : c'est lui qui retrouve la zone sur le dessin suivant"""
    P = np.concatenate(L)
    lo, hi = P.min(0), P.max(0)
    E = np.concatenate([dense(np.concatenate([q, q[:1]]), float((hi - lo).max()) / 60) for q in L])
    best = None
    for y in np.linspace(lo[1], hi[1], k)[1:-1]:
        for x in np.linspace(lo[0], hi[0], k)[1:-1]:
            d = float(((E - (x, y)) ** 2).sum(1).min())
            if (best is None or d > best[0]) and inside((x, y), L):
                best = d, x, y
    return (best[1], best[2]) if best else tuple(P.mean(0))
