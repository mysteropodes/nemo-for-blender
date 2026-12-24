"""D'un trait au suivant : quel point va où"""
import numpy as np
from .traits_compares import along, carry, opened, similar, spots


def ready(a, b):
    """Deux boucles se comparent en tournant autour, sinon bout à bout"""
    return (a, b) if a["loop"] and b["loop"] else (opened(a), opened(b))


# ---------------------------------------------------------------- d'un point à l'autre
def bends(P, loop=False):
    a = np.arctan2(*np.diff(P, axis=0).T[::-1])
    d = (np.diff(a) + np.pi) % (2 * np.pi) - np.pi
    return np.concatenate([[0], d, [0]])


def warp(PA, PB):
    """Le chemin qui fait correspondre deux traits rééchantillonnés, pliure sur pliure (DTW), pour beaucoup de paires à la fois
    (N, n, 2) → [(positions, parts de longueur de a, de b)]"""
    N, n = PA.shape[:2]
    out = []
    A = np.stack([carry(similar(p, q), p) for p, q in zip(PA, PB)])
    long = lambda P: np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1)
    away = np.sqrt(((A[:, :, None] - PB[:, None]) ** 2).sum(3)) / np.maximum(.125 * (long(PB) + long(A)), 1e-9)[:, None, None]
    ang = lambda P: np.arctan2(*np.moveaxis(np.gradient(P, axis=1), 2, 0)[::-1])
    turned = lambda a: abs((a + np.pi) % (2 * np.pi) - np.pi)
    lean = turned(ang(PA)[:, :, None] - ang(PB)[:, None]) / np.pi

    def two(P):                                         # virage mesuré sur deux pas
        a = np.arctan2(*np.moveaxis(np.diff(P, axis=1), 2, 0)[::-1])
        d = np.pad((np.diff(a, axis=1) + np.pi) % (2 * np.pi) - np.pi, ((0, 0), (2, 2)))
        return d[:, 1:-1] + .5 * (d[:, :-2] + d[:, 2:])
    ta, tb = two(PA)[:, :, None], two(PB)[:, None]
    sa, sb = (abs(ta) > .6) & (abs(ta) < 2.6), (abs(tb) > .6) & (abs(tb) < 2.6)
    clash = sa & sb & (ta * tb < 0)                     # une bosse ne va pas sur un creux
    lost = (sa & (abs(tb) < .3)) | (sb & (abs(ta) < .3))                            # ni une pointe sur un plat
    C = away + .35 * lean + .6 * clash + .3 * lost
    D, back = np.full((N, n + 1, n + 1), 1e9), np.zeros((N, n, n), np.int8)
    D[:, 0, 0] = 0
    for k in range(2 * n - 1):                          # une diagonale après l'autre
        i = np.arange(max(0, k - n + 1), min(n, k + 1))
        j = k - i
        near = np.stack([D[:, i, j], D[:, i, j + 1], D[:, i + 1, j]])
        w = near.argmin(0)
        back[:, i, j] = w
        D[:, i + 1, j + 1] = near.min(0) + C[:, i, j]
    s = np.linspace(0, 1, n)
    for q in range(N):
        i = j = n - 1
        path, way = [(i, j)], back[q].tolist()
        while i or j:
            k = way[i][j] if i and j else 1 if i else 2
            i, j = i - (k != 2), j - (k != 1)
            path.append((i, j))
        z = np.array(path[::-1]) / (n - 1)
        prog = z.mean(1) + np.arange(len(path)) * 1e-9
        out.append((s, calm(np.interp(s, prog, z[:, 0])), calm(np.interp(s, prog, z[:, 1]))))
    return out


def calm(f):
    """Le chemin n'a pas le droit de s'arrêter : sinon plusieurs points se tassent au même endroit et le trait ondule"""
    d = np.maximum(np.diff(f), .4 / (len(f) - 1))
    for _k in range(4):
        d = np.convolve(np.pad(d, 1, "edge"), (.25, .5, .25), "valid")
    return np.concatenate([[0], np.cumsum(d) / d.sum()])


GRID = np.linspace(0, 1, 64)


def ring(q):
    return np.concatenate([q["xy"], q["xy"][:1]]) if q["loop"] else q["xy"]


class Match:
    """Deux traits à faire correspondre point par point. Un premier temps mesure, warp() travaille pour tous, un second finit"""

    def __init__(self, a, b, st, back):
        self.a, self.b = a, b = ready(a, b)
        self.loop, self.back, self.pre = a["loop"], back, None
        if self.loop:                                   # une boucle s'ouvre à son point de départ commun
            ref, near = along(a, spots(a, 96))[:, :2], (np.arange(-4, 5) / 96 + st) % 1
            err = [((ref - ref.mean(0) - (q - q.mean(0))) ** 2).sum() for q in (along(b, spots(b, 96, s, back))[:, :2] for s in near)]
            st = float(near[int(np.argmin(err))])
        self.st = st
        run = lambda q: np.concatenate([[0], np.cumsum(np.maximum(np.linalg.norm(np.diff(ring(q), axis=0), axis=1), 1e-9))])
        self.da, self.db = run(a), run(b)
        self.flat = len(self.da) < 2 or len(self.db) < 2
        if self.flat:
            return
        self.la, self.lb = self.da / self.da[-1], self.db / self.db[-1]
        at = lambda q, l, g: np.column_stack([np.interp(g, l, ring(q)[:, k]) for k in (0, 1)])
        pa, pb = at(a, self.la, GRID), at(b, self.lb, self.to_b(GRID))
        if self.loop:
            pb[-1] = pb[0]
        if min(np.ptp(pa, axis=0).max(), np.ptp(pb, axis=0).max()) > 1e-6 and max(abs(bends(pa)).max(), abs(bends(pb)).max()) > .25:
            self.pre = pa, pb

    def to_b(self, s):
        """Part le long de b, dans le sens de a"""
        return ((1 - s if self.back else s) + self.st) % 1 if self.loop else 1 - s if self.back else s

    def finish(self, way=None):
        """→ indices (à virgule) qui se correspondent, dans a et dans b"""
        a, b, loop, st, back = self.a, self.b, self.loop, self.st, self.back
        if self.flat:
            n = max(len(self.da), len(self.db))
            return np.linspace(0, len(self.da) - 1, n), np.linspace(0, len(self.db) - 1, n)
        s, fa, fb = way or (np.linspace(0, 1, 2),) * 3
        # où passer : régulièrement, plus les vrais angles de chaque dessin, pour qu'aucun coin ne soit rogné
        n = max(len(a["xy"]), len(b["xy"]), 2)

        def corners(q, l, own):
            P = ring(q)[:, :2]
            k = np.flatnonzero(abs(bends(P)) > .35) if len(P) > 12 else np.arange(len(P))
            g = l[k]
            if q is b:
                g = (g - st) % 1 if loop else g
                g = 1 - g if back else g
            return np.interp(g, own, s)
        want = np.concatenate([np.linspace(0, 1, n) if n > 12 else [0, 1], corners(a, self.la, fa), corners(b, self.lb, fb)])
        want = np.sort(want % (1 + 1e-9))
        want = want[np.concatenate([[True], np.diff(want) > 1e-4])]
        if want[-1] < 1:
            want = np.append(want, 1.0) if 1 - want[-1] > 1e-4 else np.append(want[:-1], 1.0)
        ia = np.interp(np.interp(want, s, fa), self.la, np.arange(len(self.la)))
        ib = np.interp(self.to_b(np.interp(want, s, fb)), self.lb, np.arange(len(self.lb)))
        if loop:                                        # le dernier point est le premier
            ia[-1], ib[-1] = ia[0], ib[0]
            if a["cyc"]:
                ia, ib = ia[:-1], ib[:-1]
        return ia, ib
