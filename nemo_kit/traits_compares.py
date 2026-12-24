"""Comparer deux traits : place, forme, sens"""
import numpy as np
from .relations import DOT

SOFT = {"FLOAT", "FLOAT_COLOR", "BYTE_COLOR"}
K = 24                                                  # points comparés par trait
AT = np.array([0, 6, 12, 17, 23])                       # ceux dont on suit la place
WS, WT, WP = (.1, .3), .2, 1.6                         # poids de la forme (telle quelle, en tournant), de l'enroulement, de la place


def opened(q):
    """Le même trait, compté d'un bout à l'autre"""
    if not q["cyc"]:
        return {**q, "loop": False}
    at = {n: (k, d, np.concatenate([v, v[:1]]) if d == "POINT" else v) for n, (k, d, v) in q["at"].items()}
    return {**q, "loop": False, "xy": np.concatenate([q["xy"], q["xy"][:1]]), "at": at}


def pick(v, at, kind):
    """Valeurs de v aux indices (à virgule) at"""
    i = np.clip(np.floor(at).astype(int), 0, len(v) - 1)
    if kind not in SOFT and kind != "FLOAT_VECTOR":
        return v[np.clip(np.rint(at).astype(int), 0, len(v) - 1)]
    j, f = np.minimum(i + 1, len(v) - 1), (at - i)[:, None]
    return v[i] * (1 - f) + v[j] * f


def spots(q, n, start=0.0, back=False):
    """Indices (à virgule) de n points régulièrement espacés le long du trait"""
    xy = np.concatenate([q["xy"], q["xy"][:1]]) if q["loop"] else q["xy"]
    if len(xy) == 1:
        return np.zeros(n)
    d = np.concatenate([[0], np.cumsum(np.maximum(np.linalg.norm(np.diff(xy, axis=0), axis=1), 1e-9))])
    s = np.linspace(0, 1, n, endpoint=not q["loop"])
    s = 1 - s if back else s
    s = (s + start) % 1 if q["loop"] else s
    return np.interp(s * d[-1], d, np.arange(len(xy)))


def along(q, at):
    xy = np.concatenate([q["xy"], q["xy"][:1]]) if q["loop"] else q["xy"]
    return pick(xy, at, "FLOAT_VECTOR")


def probe(q, loop):
    """K points réguliers du trait, tournant (boucle) ou d'un bout à l'autre ; gardés pour la suite"""
    k = "_loop" if loop else "_open"
    if k not in q:
        z = q if loop else opened(q)
        q[k] = along(z, spots(z, K))[:, :2]
    return q[k]


def similar(P, Q, w=None):
    """Déplacement, rotation et échelle qui mènent au mieux de P à Q → (centre P, centre Q, nombre complexe)"""
    w = np.ones(len(P)) if w is None else w
    w = w / w.sum()
    a, b = (P * w[:, None]).sum(0), (Q * w[:, None]).sum(0)
    p, q = (P - a) @ (1, 1j), (Q - b) @ (1, 1j)
    e = float((w * abs(p) ** 2).sum())
    return a, b, complex((w * q * p.conj()).sum() / e) if e > 1e-12 else 1 + 0j


def carry(G, P):
    a, b, z = G
    v = (P - a) @ (1, 1j) * z
    return np.column_stack([v.real, v.imag]) + b


def winding(P, open_=True):
    """De combien chaque trait tourne en tout, en degrés ; le petit crochet du crayon qu'on pose ou qu'on lève ne compte pas"""
    if open_:
        Q = P.copy()
        for _k in range(3):
            Q[:, 1:-1] = .25 * Q[:, :-2] + .5 * Q[:, 1:-1] + .25 * Q[:, 2:]
        P = Q[:, 1:-1]
    d = np.diff(P, axis=1)
    a = np.arctan2(d[..., 1], d[..., 0])
    t = (np.diff(a, axis=1) + np.pi) % (2 * np.pi) - np.pi
    return np.degrees(np.where((d ** 2).sum(2)[:, 1:] > 1e-12, t, 0).sum(1))


class Side:
    """Les traits d'un dessin, mesurés une fois pour toutes"""

    def __init__(self, O, C, loop, length, mat):
        O, C = O.astype(np.float32), C.astype(np.float32)
        self.O, self.C, self.loop, self.l, self.mat = O, C, loop, np.maximum(length, 1e-6), mat
        self.own = np.where(loop[:, None, None], C, O)
        self.c = self.own.mean(1)
        self.zo, self.zc = (((P - P.mean(1, keepdims=True)) @ np.array((1, 1j), np.complex64)) for P in (O, C))
        self.r = np.maximum(np.sqrt((abs(np.where(loop[:, None], self.zc, self.zo)) ** 2).mean(1)), 1e-6)
        self.ro = np.maximum(np.sqrt((abs(self.zo) ** 2).mean(1)), 1e-6)
        self.w, self.wc = winding(O), winding(np.concatenate([C, C[:, :1]], 1), False)
        self.lo, self.hi = self.own.min((0, 1)), self.own.max((0, 1))

    @classmethod
    def of(cls, L):
        one = lambda q: int(q["at"]["material_index"][2][0][0]) if "material_index" in q["at"] else 0
        return cls(np.array([probe(q, False) for q in L]), np.array([probe(q, q["loop"]) for q in L]), np.array([q["loop"] for q in L]),
                   np.array([np.linalg.norm(np.diff(q["xy"], axis=0), axis=1).sum() for q in L]), np.array([one(q) for q in L]))

    def carry(self, G):
        mv = lambda P: carry(G, P.reshape(-1, 2)).reshape(P.shape)
        return Side(mv(self.O), mv(self.C), self.loop, self.l * abs(G[2]), self.mat)


def fits(ab, ra, rb):
    """Écart de forme entre deux traits centrés, d'après leur produit : tel quel, et en laissant le trait tourner"""
    s, m = ra ** 2 + rb ** 2, np.maximum(ra, rb)
    return np.sqrt(np.maximum(s - 2 * ab.real, 0)) / m, np.sqrt(np.maximum(s - 2 * abs(ab), 0)) / m


def compare(X, Y, D=None, each=False):
    """Ce que coûterait chaque paire → (coûts, départ, sens). D : où les voisins emmènent les points AT des traits de X
    each : les deux sens à part, coûts et départs [2, n, m]"""
    n, m = len(X.O), len(Y.O)
    norm = max(float(np.linalg.norm(np.maximum(X.hi, Y.hi) - np.minimum(X.lo, Y.lo))), 1e-6)
    sx, sy = (max(float(np.linalg.norm(q.hi - q.lo)), 1e-6) for q in (X, Y))
    far = np.sqrt(((X.c[:, None] - Y.c[None]) ** 2).sum(2)) / norm                              # chemin parcouru
    rel = np.sqrt((((X.c - X.lo) / sx)[:, None] - ((Y.c - Y.lo) / sy)[None]) ** 2 @ np.ones(2))  # place dans le dessin
    ln = abs(np.log(X.l[:, None] / Y.l[None]))
    both = X.loop[:, None] & Y.loop[None]
    st = np.zeros((n, m))
    shape = []
    for back in (False, True):                          # bout à bout
        e, f = fits(X.zo.conj() @ (Y.zo[:, ::-1] if back else Y.zo).T / K, X.ro[:, None], Y.ro[None])
        shape.append([e, f])
    if both.any():                                      # deux boucles : par où commencer, et dans quel sens
        i, j = np.flatnonzero(X.loop), np.flatnonzero(Y.loop)
        zx, zy = X.zc[i].conj(), Y.zc[j]
        turn = []
        for back in (False, True):
            ab = np.stack([zx @ zy[:, ((-np.arange(K) if back else np.arange(K)) + s) % K].T / K for s in range(K)])
            k = ab.real.argmax(0)
            best = np.take_along_axis(ab, k[None], 0)[0]
            e, f = fits(best, X.r[i][:, None], Y.r[j][None])
            shape[back][0][np.ix_(i, j)], shape[back][1][np.ix_(i, j)] = e, f
            turn.append(k / K)
    u, v = np.where(both, X.wc[:, None], X.w[:, None]), np.where(both, Y.wc[None], Y.w[None])
    firm = np.minimum(abs(u), abs(v)) > 40              # garder le sens d'enroulement : la forme tourne, elle ne se retourne pas
    same = u * v > 0
    lim = np.where(both, 2, 4)
    dot = np.clip(np.maximum(X.l[:, None], Y.l[None]) / (DOT * norm), .15, 1)                   # un point n'a ni sens ni forme : c'est la main qui tremble
    out = []
    for back in (False, True):
        e, f = shape[back]
        other = shape[not back][0]
        bad = firm & (same == back) & (other <= lim * e)
        out.append(np.where(bad & (dot > .9), 9.0, 0) + dot * (WS[0] * e + WS[1] * f) + (1e-6 if back else 0))
    if D is None:
        go = [.5 * rel + .3 * far] * 2
    else:
        P, near = (X.O[:, AT] + D).astype(np.float32), []
        c = np.sqrt(((P.mean(1)[:, None] - Y.O[:, AT].mean(1)[None]) ** 2).sum(2))
        for back in (False, True):
            Q = Y.O[:, AT[::-1] if back else AT]
            d = sum(np.sqrt(((P[:, None, k] - Q[None, :, k]) ** 2).sum(2)) for k in range(len(AT))) / len(AT)
            near.append((.5 * c + .5 * np.where(both, c, d)) / norm)
        go = [.2 * rel + .1 * far + WP * q for q in near]
    a, b = out[0] + go[0], out[1] + go[1]
    back = b < a
    if both.any():
        st[np.ix_(i, j)] = np.where(back[np.ix_(i, j)], turn[1], turn[0])
    size = abs(np.log(X.r[:, None] / Y.r[None]))
    more = dot * (.1 * ln + .08 * size) + dot * WT * np.minimum(abs(abs(u) - abs(v)) / 360, 1) + .5 * (X.mat[:, None] != Y.mat[None]) + .15 * (X.loop[:, None] != Y.loop[None])
    if each:
        ts = np.zeros((2, n, m))
        if both.any():
            ts[:, i[:, None], j[None]] = np.stack(turn)
        return np.stack([a, b]) + more, ts
    return np.where(back, b, a) + more, st, back
