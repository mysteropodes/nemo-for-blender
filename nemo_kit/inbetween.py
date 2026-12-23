"""Dessins intermédiaires : le moteur de Nemo, adapté à Blender.
1. les traits s'apparient par place, forme et longueur, pas par ordre de dessin ; une deuxième passe tient compte du mouvement d'ensemble ;
2. un trait peut se séparer en deux, ou deux traits n'en faire qu'un ;
3. sur chaque trait, une pliure va à la pliure de même sens (doigt sur doigt), au lieu de compter les points ;
4. les traits tournent au lieu de s'écraser, et ceux qui se touchaient restent accrochés ;
5. un trait sans pendant suit son voisin en fondu.
Les réglages d'un intervalle et son recalcul automatique sont dans tween.py."""
import numpy as np
from .anim2d import FIELD, pack, unpack
from .flow import Flow, Memory
from .pairing import LINK, MANY, SOFT, along, carry, opened, pairs, pick, similar, split, spots

def strokes(dr):
    """[{"xy": points, "loop": fermé, "at": {attribut: (type, domaine, valeurs du trait)}}, …]"""
    src = pack(dr)
    if not src or not src["sizes"]:
        return []
    ends = np.cumsum([0] + src["sizes"])
    out = [{"at": {}, "loop": False} for _ in src["sizes"]]
    for name, kind, domain, v in src["attrs"]:
        v = np.asarray(v).reshape(-1, FIELD[kind][1])
        for i, q in enumerate(out):
            q["at"][name] = kind, domain, v[ends[i]:ends[i + 1]] if domain == "POINT" else v[i:i + 1]
    for no, q in enumerate(out):
        q["no"], q["xy"] = no, q["at"]["position"][2].astype(float)
        q["loop"] = bool(q["at"]["cyclic"][2][0][0]) if "cyclic" in q["at"] else False
        if "curve_type" in q["at"] and int(q["at"]["curve_type"][2][0][0]) == 2 and "handle_right" in q["at"]:
            bezier(q)
        q["cyc"] = q["loop"]
        if not q["loop"] and len(q["xy"]) > 5:          # rond tracé à la main : ses bouts se touchent presque
            d = np.linalg.norm(np.ptp(q["xy"], axis=0))
            q["loop"] = bool(np.linalg.norm(q["xy"][-1] - q["xy"][0]) < .12 * d and np.linalg.norm(np.diff(q["xy"], axis=0), axis=1).sum() > 2 * d)
    return out


def ready(a, b):
    """Deux boucles se comparent en tournant autour, sinon bout à bout"""
    return (a, b) if a["loop"] and b["loop"] else (opened(a), opened(b))


def bezier(q, k=8):
    """Un tracé à poignées devient une suite de points"""
    p, a, b = q["xy"], q["at"]["handle_left"][2].astype(float), q["at"]["handle_right"][2].astype(float)
    n, t = len(p), np.linspace(0, 1, k, endpoint=False)[:, None]
    segs = [(i, (i + 1) % n) for i in range(n if q["loop"] else n - 1)]
    pts = [(1 - t) ** 3 * p[i] + 3 * (1 - t) ** 2 * t * b[i] + 3 * (1 - t) * t * t * a[j] + t ** 3 * p[j] for i, j in segs]
    where = [i + t[:, 0] for i, _j in segs]
    if not q["loop"]:
        pts.append(p[-1:])
        where.append(np.array([n - 1.0]))
    q["xy"], where = np.concatenate(pts), np.concatenate(where)
    for name, (kind, domain, v) in list(q["at"].items()):
        if domain == "POINT":
            q["at"][name] = kind, domain, q["xy"].astype(np.float32) if name == "position" else pick(np.concatenate([v, v[:1]]), where, kind)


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


# ---------------------------------------------------------------- le mouvement
def turn(P, Q):
    """Rotation et échelle qui mènent de P à Q (plan de la compo), ou rien si la forme a changé plus qu'elle n'a tourné"""
    p, q = P[:, 0] + 1j * P[:, 1], Q[:, 0] + 1j * Q[:, 1]
    e = float((abs(p) ** 2).sum())
    if e < 1e-12:
        return 0.0, 1.0
    w = (q * p.conj()).sum() / e
    k = abs(w)
    left, straight = (abs(q - w * p) ** 2).sum(), (abs(q - max(w.real, 0) * p) ** 2).sum()
    return (float(np.angle(w)), k) if .15 < k < 8 and abs(np.angle(w)) > .05 and straight > 20 * left else (0.0, 1.0)


def spin(v, a, s):
    c, d = np.cos(a) * s, np.sin(a) * s
    return np.column_stack([v[:, 0] * c - v[:, 1] * d, v[:, 0] * d + v[:, 1] * c, v[:, 2]])


class Bend:
    """Un trait qui se plie : on suit l'angle et la longueur de chaque petit segment, au lieu d'aller tout droit d'un point à l'autre.
    Sert là où la ligne droite écraserait le trait sur lui-même (un bras tendu qui se replie) ; w dit dans quelle mesure"""

    def __init__(self, P, Q, loop):
        self.w, self.loop = 0.0, loop
        p, q = (np.diff(X[:, :2], axis=0) @ (1, 1j) for X in (P, Q))
        self.lp, self.lq = abs(p), abs(q)
        n, a, b = len(p), self.lp.sum(), self.lq.sum()
        if n < 3 or min(a, b) < 1e-9:
            return
        kept = min(abs(p * (1 - t) + q * t).sum() / (a * (1 - t) + b * t) for t in (.35, .5, .65))      # ce qui reste de sa longueur à mi-chemin
        self.w = float(np.clip((.95 - kept) / .12, 0, 1))
        if not self.w:
            return
        s = np.concatenate([[0], np.cumsum(self.lp / a + self.lq / b)]) / 2
        mid, soft = (s[1:] + s[:-1]) / 2, []
        for X in (P, Q):                                # la direction générale, sans le tremblé de la main
            z = X[:, :2] @ (1, 1j)
            soft.append(np.angle(np.interp(mid + .06, s, z) - np.interp(mid - .06, s, z) + 1e-12))
        d = np.unwrap(soft[1] - soft[0])
        d -= 2 * np.pi * round(float((d * (self.lp / a + self.lq / b)).sum() / 2) / (2 * np.pi))
        self.d = d + (np.angle(q * p.conj() + 1e-30) - d + np.pi) % (2 * np.pi) - np.pi
        self.u = np.where(self.lp > 1e-9, p / np.maximum(self.lp, 1e-9), np.exp(1j * (np.angle(q + 1e-30) - self.d)))

    def at(self, X, t):
        """X : où irait le trait en ligne droite ; le trait plié garde ses bouts et son milieu au même endroit"""
        if not self.w:
            return X
        e = np.maximum(self.lp * (1 - t) + self.lq * t, 0) * self.u * np.exp(1j * self.d * t)
        z = np.concatenate([[0], np.cumsum(e)])
        if self.loop:                                   # une boucle reste fermée
            z -= z[-1] * np.linspace(0, 1, len(z))
        x = X[:, :2] @ (1, 1j)
        z += ((x - z).mean() if self.loop else ((x - z)[[0, -1]].sum() + (x - z).mean()) / 3)
        x += (z - x) * self.w
        return np.column_stack([x.real, x.imag, X[:, 2]])


class Part:
    """Une paire de traits prête à être calculée à n'importe quel instant"""

    def __init__(self, m, way, rank):
        self.a, self.b = m.a, m.b
        self.ia, self.ib = m.finish(way)
        self.P, self.Q = along(self.a, self.ia), along(self.b, self.ib)
        self.rank, self.cp, self.cq = rank, self.P.mean(0), self.Q.mean(0)
        self.ang, self.k = turn(self.P - self.cp, self.Q - self.cq)
        self.joints, self.bend = [], Bend(self.P, self.Q, self.a["loop"])

    def join(self, G):
        """Accorde la rotation du trait à celle de l'ensemble"""
        self.G = G
        th, k = G[2:]
        if not th:
            return
        if self.ang:
            self.ang += 2 * np.pi * round((th - self.ang) / (2 * np.pi))
        else:
            p, q = (self.P - self.cp)[:, :2] @ (1, 1j), (self.Q - self.cq)[:, :2] @ (1, 1j)
            if (abs(q - k * np.exp(1j * th) * p) ** 2).sum() < (abs(q - p) ** 2).sum():
                self.ang, self.k = th, k

    def centre(self, t, arc):
        a, b, th, k = self.G
        way = lambda t: a + (b - a) * t + spin((self.cp - a)[None], th * t, k ** t)[0]
        c = way(t) + (self.cq - way(1.0)) * t
        d = self.cq - self.cp
        return c + np.array([-d[1], d[0], 0]) * arc * 4 * t * (1 - t)

    def at(self, t, arc):
        p, q = self.P - self.cp, self.Q - self.cq
        return self.bend.at(self.centre(t, arc) + spin(p, self.ang * t, self.k ** t) * (1 - t) + spin(q, -self.ang * (1 - t), self.k ** (t - 1)) * t, t)

    def ride(self, xy, t, arc, end):
        """Un trait sans pendant, emporté par celui-ci"""
        return self.centre(t, arc) + (spin(xy - self.cq, -self.ang * (1 - t), self.k ** (t - 1)) if end else spin(xy - self.cp, self.ang * t, self.k ** t))


def whole(L):
    """Le mouvement d'ensemble de tous les traits"""
    P, Q = np.concatenate([q.P for q in L]), np.concatenate([q.Q for q in L])
    w = np.concatenate([np.full(len(q.P), 1 / len(q.P)) for q in L])
    a, b = (P * w[:, None]).sum(0) / w.sum(), (Q * w[:, None]).sum(0) / w.sum()
    return a, b, *(turn((P - a) * np.sqrt(w)[:, None], (Q - b) * np.sqrt(w)[:, None]) if len(L) > 1 else (0.0, 1.0))


def joints(L):
    """Le bout d'un trait qui en touche un autre dans les deux dessins : il y restera accroché. Les plus longs mènent, les petits suivent"""
    if not 1 < len(L) <= 1200:
        return
    P, Q = np.concatenate([q.P for q in L])[:, :2], np.concatenate([q.Q for q in L])[:, :2]
    tol = .025 * float(np.linalg.norm(np.ptp(np.concatenate([P, Q]), axis=0)))
    L.sort(key=lambda q: -float(np.linalg.norm(np.diff(q.P, axis=0), axis=1).sum()))
    P, Q = np.concatenate([q.P for q in L])[:, :2], np.concatenate([q.Q for q in L])[:, :2]
    start = np.cumsum([0] + [len(q.P) for q in L])
    for i, q in enumerate(L):
        for end in () if q.a["loop"] or not i else (0, -1):
            n = start[i]                                # seulement les traits qui passent avant
            da, db = np.linalg.norm(P[:n] - q.P[end, :2], axis=1), np.linalg.norm(Q[:n] - q.Q[end, :2], axis=1)
            for j in np.unique(np.searchsorted(start, np.flatnonzero(da < tol), "right") - 1):
                a, b = start[j], start[j + 1]
                u, v = int(da[a:b].argmin()), int(db[a:b].argmin())
                if db[a + v] < tol and abs(u - v) <= .2 * (b - a):
                    q.joints.append((end, L[j], u, v))
                    break


def frame(L, t, arc, flow=None):
    """Les traits à l'instant t, encore accrochés les uns aux autres"""
    X = {id(q): q.at(flow.pace(t), arc) + flow.shift(q, t) if flow else q.at(t, arc) for q in L}
    for q in L:
        for end, r, u, v in q.joints:
            x, y = X[id(q)], X[id(r)]
            gap = (q.P[end] - r.P[u]) * (1 - t) + (q.Q[end] - r.Q[v]) * t
            w = min(max(u * (1 - t) + v * t, 0), len(y) - 1)                                # une courbe qui dépasse ne sort pas du trait
            i = int(w)
            want = y[i] + (y[min(i + 1, len(y) - 1)] - y[i]) * (w - i) + gap
            s = np.linspace(1, 0, len(x))[:, None]
            X[id(q)] = x + (want - x[end]) * (s if end == 0 else s[::-1])
    return X


def faded(q, f):
    at = dict(q["at"])
    n = len(q["xy"])
    o = at.get("opacity", ("FLOAT", "POINT", np.ones((n, 1), np.float32)))
    g = at.get("fill_opacity", ("FLOAT", "CURVE", np.ones((1, 1), np.float32)))
    at["opacity"], at["fill_opacity"] = (o[0], o[1], o[2] * f), (g[0], g[1], g[2] * f)
    return {**q, "at": at}


def blend(q, xy, t):
    a, b = q.a, q.b
    out = {"loop": a["loop"], "xy": xy, "at": {}}
    for name in {**a["at"], **b["at"]}:
        x, y = a["at"].get(name), b["at"].get(name)
        kind, domain, _v = x or y
        val = []
        for z, s, at in ((a, x, q.ia), (b, y, q.ib)):
            if s is None:
                s = kind, domain, np.full((len(z["xy"]) if domain == "POINT" else 1, FIELD[kind][1]), 1 if "opacity" in name else 0, FIELD[kind][2])
            v = s[2]
            val.append(pick(np.concatenate([v, v[:1]]) if z["loop"] else v, at, kind) if domain == "POINT" else v)
        out["at"][name] = kind, domain, val[0] * (1 - t) + val[1] * t if kind in SOFT else val[0]
    out["at"]["position"] = "FLOAT_VECTOR", "POINT", out["xy"]
    return out


def write(dr, L):
    """Pose les traits dans un dessin vide"""
    names = {}
    for q in L:
        for name, (kind, domain, _v) in q["at"].items():
            if not name.startswith(("handle_", "nurbs_", "ak_")):
                names.setdefault(name, (kind, domain))
    attrs = []
    for name, (kind, domain) in names.items():
        w, typ = FIELD[kind][1:]
        cols = []
        for q in L:
            k = len(q["xy"]) if domain == "POINT" else 1
            v = q["at"].get(name)
            cols.append(np.full((k, w), 1 if "opacity" in name else 0, typ) if v is None else v[2])
        v = np.concatenate(cols)
        attrs.append((name, kind, domain, (np.ones_like(v) if name == "curve_type" else v).astype(typ).ravel()))
    unpack(dr, {"sizes": [len(q["xy"]) for q in L], "attrs": attrs})


def bezier_ease(c):
    """Courbe de vitesse à quatre nombres (x1, y1, x2, y2), comme en CSS ou dans Kease"""
    x1, y1, x2, y2 = c
    s = np.linspace(0, 1, 400)
    x, y = (3 * (1 - s) ** 2 * s * p + 3 * (1 - s) * s * s * q + s ** 3 for p, q in ((x1, x2), (y1, y2)))
    return lambda t: float(np.interp(t, x, y))


def points_ease(P):
    """Courbe à plusieurs points, comme Kease sait les faire : (x, y, poignée gauche, poignée droite, interpolation), de 0 à 1.
    Elle peut dépasser l'arrivée, rebondir ou tenir"""
    X, Y = [], []
    s = np.linspace(0, 1, 120)
    for a, b in zip(P, P[1:]):
        if a[6] == "CONSTANT":
            X += [a[0], b[0] - 1e-6]
            Y += [a[1], a[1]]
        elif a[6] == "LINEAR":
            X += [a[0], b[0]]
            Y += [a[1], b[1]]
        else:
            d, (hx, hy), (gx, gy) = b[0] - a[0], (a[4] - a[0], a[5] - a[1]), (b[2] - b[0], b[3] - b[1])
            u, v = (min(1.0, d / max(abs(h), 1e-9)) for h in (hx, gx))      # comme Blender : une poignée ne dépasse pas l'autre clé
            c = np.array([a[:2], (a[0] + hx * u, a[1] + hy * u), (b[0] + gx * v, b[1] + gy * v), b[:2]], float)
            q = ((1 - s) ** 3)[:, None] * c[0] + (3 * (1 - s) ** 2 * s)[:, None] * c[1] + (3 * (1 - s) * s * s)[:, None] * c[2] + (s ** 3)[:, None] * c[3]
            X += list(np.maximum.accumulate(q[:, 0]))
            Y += list(q[:, 1])
    X, Y = np.array(X), np.array(Y)
    return lambda t: float(np.interp(t, X, Y))


def plan(A, B):
    """Tout ce qu'il faut savoir pour passer d'un dessin à l'autre"""
    P, info = pairs(A, B)
    cut, tuc = split(A, B, P, info), []
    if info and not cut and max(len(A), len(B)) <= MANY:                                # dans l'autre sens : deux traits qui se rejoignent
        back = pairs(B, A)
        tuc = split(B, A, *back) if {(i, j) for j, (i, *_r) in back[0].items()} == {(i, j) for i, (j, *_r) in P.items()} else []
    done_a, done_b, L = set(), set(), []
    for i, *two in cut:
        done_a.add(i)
        for q, j, st, back in two:
            done_b.add(j)
            L.append((Match(q, B[j], st, back), i))
    for j, *two in tuc:
        if j in done_b or any(i in done_a for _q, i, *_r in two):
            continue
        done_b.add(j)
        for q, i, st, back in two:
            done_a.add(i)
            L.append((Match(A[i], q, st, back), i))
    for i, (j, st, back) in P.items():
        if i not in done_a and j not in done_b:
            done_a.add(i)
            done_b.add(j)
            L.append((Match(A[i], B[j], st, back), i))
    if L:
        for a in range(0, len(L), 200):                 # par paquets, pour la mémoire
            part = L[a:a + 200]
            ways = iter(warp(*(np.stack([m.pre[k] for m, _i in part if m.pre]) for k in (0, 1)))) if any(m.pre for m, _i in part) else iter(())
            L[a:a + 200] = [Part(m, next(ways) if m.pre else None, i) for m, i in part]
        G = whole(L)
        for q in L:
            q.join(G)
        joints(L)
    rank_b, last = {}, -1                               # les traits qui arrivent se glissent à leur rang dans la pile
    of_b = {P[i][0]: i for i in P}
    for j in range(len(B)):
        last = of_b.get(j, last)
        rank_b[j] = last

    def host(q, end):
        c = q["xy"].mean(0)
        return min(L, key=lambda r: np.linalg.norm((r.Q if end else r.P) - c, axis=1).min(), default=None)
    alone = [(i, A[i], host(A[i], False), False) for i in range(len(A)) if i not in done_a] + [(rank_b[j] + .5, B[j], host(B[j], True), True) for j in range(len(B)) if j not in done_b]
    return L, alone


def between(todo, t, arc=0.0, flow=None):
    """Les traits du dessin à l'instant t (déjà lissé, sauf dans un intervalle enchaîné)"""
    L, alone = todo
    u = min(1.0, max(0.0, t))
    X = frame(L, t, arc, flow) if L else {}
    v, t = t, flow.pace(t) if flow else t
    u = min(1.0, max(0.0, t))
    out = [(q.rank, blend(q, X[id(q)], u)) for q in L]
    for rank, q, near, end in alone:
        z = faded(q, u if end else 1 - u)
        if near is not None:
            z["xy"] = near.ride(q["xy"], t, arc, end) + (flow.shift(near, v).mean(0) if flow else 0)
            z["at"]["position"] = "FLOAT_VECTOR", "POINT", z["xy"]
        out.append((rank, z))
    return [q for _r, q in sorted(out, key=lambda x: x[0])]


seen = Memory()


def chained(fr, k, e, A, B, arc, chain, crc):
    """Un intervalle enchaîné : ses paires et son allure"""
    pair = lambda a, b, *ab: seen.get_or((crc(fr[a].drawing), crc(fr[b].drawing)), lambda: plan(*(ab or (strokes(fr[a].drawing), strokes(fr[b].drawing)))))
    todo = pair(k, e, A, B)
    if not todo[0]:
        return todo, None
    p, n = (q if q and q[0] in fr else None for q in chain)
    return todo, Flow(todo[0], arc, frame, e - k, p and (pair(p[0], k)[0], p[1], k - p[0]), n and (pair(e, n[0])[0], n[1], n[0] - e))


def fill(o, k, e, step=1, curve=(.65, 0, .35, 1), arc=0.0, seal=None, chain=None, crc=None, ready=None):
    """Calcule les intermédiaires du calque entre les images clés k et e → (traits appariés, traits en fondu)
    chain = (image clé d'avant et son arc, ou rien ; image clé d'après et son arc, ou rien) : intervalle enchaîné
    ready : {rang du sous-calque: paires déjà cherchées}"""
    both = alone = 0
    ease = (lambda t: t) if chain else curve if callable(curve) else bezier_ease(curve)
    for no, lay in enumerate(o.data.layers):
        fr = {f.frame_number: f for f in lay.frames}
        if k not in fr or e not in fr:
            continue
        A, B = strokes(fr[k].drawing), strokes(fr[e].drawing)
        if not A and not B:
            continue
        todo, flow = chained(fr, k, e, A, B, arc, chain, crc) if chain else ((ready or {}).get(no) or plan(A, B), None)
        both, alone = both + len(todo[0]), alone + len(todo[1])
        for f in range(k + step, e, step):
            n = lay.frames.new(f)
            n.keyframe_type = "BREAKDOWN"
            write(n.drawing, between(todo, ease((f - k) / (e - k)), arc, flow))
            if seal:
                seal(n.drawing)
    return both, alone
