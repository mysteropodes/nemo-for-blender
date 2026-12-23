"""Quel trait devient lequel, d'un dessin à l'autre.
On part de la place, de la forme et de la longueur ; puis chaque trait doit suivre le mouvement de ses voisins : la main suit
le bras, l'œil suit la tête. On recommence jusqu'à ce que plus rien ne change, depuis plusieurs départs, et le meilleur gagne."""
import numpy as np
from .relations import DOT, Net, Web

FADE = .5                                               # ce que coûte un trait sans pendant : au-delà du double, mieux vaut un fondu
POOR = .92                                              # une paire plus mauvaise que cela : deux fondus se voient moins
STRAY = .3, .04, .4, .035                               # un trait parti sans ses voisins : coût, écart avec eux (part du dessin, part de sa longueur), et jusqu'où un voisin le touche
LINK = "ak_lien"                                        # attribut de trait : paire choisie à la main
SOFT = {"FLOAT", "FLOAT_COLOR", "BYTE_COLOR"}
K = 24                                                  # points comparés par trait
AT = np.array([0, 6, 12, 17, 23])                       # ceux dont on suit la place
WS, WT, WP = (.1, .3), .2, 1.6                         # poids de la forme (telle quelle, en tournant), de l'enroulement, de la place
BOND, TOUCH, CROSS = .3, .8, .6                         # premier avis : poids des liens entre voisins, de « ces deux traits se touchent », et de deux jumeaux qui se croisent
SURE = .07, .3, .15                                     # second avis : ce qu'il doit gagner pour l'emporter, et de plus quand les traits sont courts, en part du dessin
EASY = .16                                              # coût moyen par trait en dessous duquel le premier départ suffit
MANY = 220                                              # au-delà, un seul départ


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


def assign(cost, fade):
    """Appariement de coût total minimal ; un trait peut rester seul, au prix « fade » (méthode hongroise)"""
    n, m = cost.shape
    c = np.concatenate([np.zeros((n, 1)), cost - fade, np.full((n, 1), fade)], 1)      # colonne 0 : départ ; dernière : « seul », sans limite de place
    u, v, p, way, idx = np.zeros(n + 1), np.zeros(m + 2), np.zeros(m + 2, int), np.zeros(m + 2, int), np.arange(m + 2)
    u[1:] = c[:, 1:].min(1)                             # les paires évidentes d'abord
    alone = set()
    for i, j in enumerate((c[:, 1:].argmin(1) + 1).tolist(), 1):
        if j == m + 1:
            alone.add(i)
        elif not p[j]:
            p[j] = i
            alone.add(i)
    for i in set(range(1, n + 1)) - alone:
        p[0], j0, mv, free = i, 0, np.full(m + 2, 1e18), np.ones(m + 2, bool)
        while True:
            free[j0] = False
            r = c[p[j0] - 1] - u[p[j0]] - v
            low = free & (r < mv)
            mv[low], way[low] = r[low], j0
            k = idx[free]
            j1 = int(k[mv[k].argmin()])
            d = mv[j1]
            used = ~free
            u[p[used]] += d
            v[used] -= d
            mv[free] -= d
            j0 = j1
            if j0 == m + 1 or p[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            if j0 != m + 1:
                p[j0] = p[j1]
            j0 = j1
    return {int(p[j]) - 1: j - 1 for j in range(1, m + 1) if p[j]}


def tie(q):
    """Lien posé à la main sur un trait : un numéro commun aux deux dessins, -1 pour « seul », 0 sinon"""
    return int(q["at"][LINK][2][0][0]) if LINK in q["at"] else 0


def lean(A, B):
    """Les meilleures façons de poser le dessin A sur B, tourné et mis à l'échelle, sans rien savoir des paires : [(écart, mouvement)]"""
    def cloud(L):
        l = np.array([np.linalg.norm(np.diff(q["xy"], axis=0), axis=1).sum() for q in L])
        n = np.maximum(2, np.round(160 * l / max(l.sum(), 1e-9))).astype(int)
        P = np.concatenate([along(q, spots(q, int(k)))[:, :2] for q, k in zip(L, n)])
        c = P.mean(0)
        return P - c, c, max(float(np.sqrt((P ** 2).sum(1).mean() - (c ** 2).sum())), 1e-6)
    P, a, ra = cloud(A)
    Q, b, rb = cloud(B)
    out = []
    for k in range(24):
        ang = (k - 12) * np.pi / 12
        z = np.exp(1j * ang) * rb / ra
        d = np.sqrt(((carry((0, 0, z), P)[:, None] - Q[None]) ** 2).sum(2))
        out.append(((d.min(1).mean() + d.min(0).mean()) / rb + .03 * abs(ang), k, (a, b, complex(z))))
    e = [q[0] for q in out]
    tops = sorted(q for q in out if q[0] <= min(e[q[1] - 1], e[(q[1] + 1) % 24]))      # un creux : mieux que l'angle d'avant et celui d'après
    return [(q[0], q[2]) for q in tops]


def field(X, Y, got, st, back, cost, wide, big):
    """Où les voisins de chaque trait l'emmènent : déplacement des points AT, sans écouter le trait lui-même"""
    n = len(X.O)
    if not got:
        return np.zeros((n, len(AT), 2))
    i, j = np.array(list(got)), np.array(list(got.values()))
    P, Q = X.O[i], Y.O[j].copy()
    b = back[i, j]
    Q[b] = Q[b][:, ::-1]
    loop = X.loop[i] & Y.loop[j]
    for k in np.flatnonzero(loop):
        P[k] = X.C[i[k]]
        Q[k] = Y.C[j[k]][((-np.arange(K) if b[k] else np.arange(K)) + int(round(st[i[k], j[k]] * K))) % K]
    sure = (np.exp(-(cost[i, j] / .45) ** 2) + 1e-3) * np.minimum(X.l[i], Y.l[j]) ** big       # les petits traits suivent les grands
    sure /= sure.max()
    norm = max(float(np.linalg.norm(np.maximum(X.hi, Y.hi) - np.minimum(X.lo, Y.lo))), 1e-6)
    G = similar(P.reshape(-1, 2), Q.reshape(-1, 2), np.repeat(sure, K))
    if not .5 < abs(G[2]) < 2:
        G = G[0], G[1], G[2] / abs(G[2]) if abs(G[2]) > 1e-9 else 1 + 0j
    S = X.O[:, AT].reshape(-1, 2)
    base = carry(G, S) - S
    step = slice(0, None, 3 if len(i) < 200 else 6)
    P, Q = P[:, step], Q[:, step]
    k = P.shape[1]
    rest = (Q.reshape(-1, 2) - carry(G, P.reshape(-1, 2)))                                      # ce que le mouvement d'ensemble n'explique pas
    P, w, who, me = P.reshape(-1, 2).astype(np.float32), np.repeat(sure, k).astype(np.float32), np.repeat(i, k), np.repeat(np.arange(n), len(AT))
    eps, out = (.02 * norm) ** 2, np.empty_like(S)
    for a in range(0, len(S), 1500):
        d = ((S[a:a + 1500, None].astype(np.float32) - P[None]) ** 2).sum(2)
        W = w / (d + eps) ** 1.5 * (who[None] != me[a:a + 1500, None])
        out[a:a + 1500] = W @ rest / (W.sum(1) + k / ((wide * norm) ** 2 + eps) ** 1.5)[:, None]
    return (base + out).reshape(n, len(AT), 2)


def total(cost, got):
    return sum(cost[i, j] for i, j in got.items()) + FADE * (cost.shape[0] + cost.shape[1] - 2 * len(got))


def weave(X, wx, Y, wy, tied=lambda c: c, D=None, turns=3):
    """Toutes les paires ensemble, d'après la forme, la place, et ce que les traits sont les uns pour les autres
    → (coût, paires, départs, sens, coûts, D, X). wx, wy : les relations de chaque dessin ; D : où les voisins emmènent les traits de X"""
    best, near = None, ((.5, 2), (.3, 1), (.2, .5))
    for r in range(turns + 1):
        two, ts = compare(X, Y, D, True)
        two = np.stack([tied(c) for c in two])
        b = two[1] < two[0]
        if r:                                           # les paires d'avant, jugées avec leur propre mouvement
            b[list(got), list(got.values())] = [net.back[i, at[i]] == 1 for i in got]
            cost = np.where(b, two[1], two[0])
            e = total(cost, got) + net.links(at)
            if best is None or e < best[0] - 1e-6:
                best = e, got, np.where(b, ts[1], ts[0]), b, cost, D, X
        if r == turns:
            break
        net = Net(wx, wy, X.c, Y.c, two, ts)
        at = net.solve(FADE, assign)
        new = net.got(at)
        if r and new == got:
            break
        got = new
        b[list(got), list(got.values())] = [net.back[i, at[i]] == 1 for i in got]
        D = field(X, Y, got, np.where(b, ts[1], ts[0]), b, np.where(b, two[1], two[0]), *near[min(r, 2)])
    return best


class Bonds:
    """Ce que les voisins sont l'un pour l'autre : de quel côté, et s'ils se touchent. La pupille reste dans son œil, la main au bout
    de son bras, et des moustaches gardent leur ordre, même quand la tête a trop bougé pour que la place suffise à le dire"""

    def __init__(self, X, Y):
        norm = max(float(np.linalg.norm(np.maximum(X.hi, Y.hi) - np.minimum(X.lo, Y.lo))), 1e-6)
        self.e = .02 * norm
        self.a, self.b = (self.one(Z, norm) for Z in (X, Y))

    @staticmethod
    def one(Z, norm):
        P = Z.O[:, ::2].astype(float)
        n, k = P.shape[:2]
        gap = np.empty((n, n))
        for i in range(n):
            gap[i] = np.sqrt(((P[i][None, :, None] - P[:, None]) ** 2).sum(3)).min((1, 2))
        for j in np.flatnonzero(Z.loop | (abs(Z.w) > 200)):                                     # dedans, c'est toucher : la pupille et son œil
            a, b = Z.O[j].astype(float), np.roll(Z.O[j], -1, 0).astype(float)
            x, y = P[..., 0, None], P[..., 1, None]
            hit = ((a[:, 1] > y) != (b[:, 1] > y)) & (x < (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / np.where(b[:, 1] == a[:, 1], 1e-9, b[:, 1] - a[:, 1]) + a[:, 0])
            hold = (hit.sum(2) % 2).mean(1) > .5
            hold[j] = False
            gap[hold, j] = gap[j, hold] = 0
        near = np.exp(-(gap / (.07 * norm)) ** 2)
        np.fill_diagonal(near, 0)
        go = Z.c[None] - Z.c[:, None]
        w = np.where(Z.loop, 360, abs(Z.w)) * np.minimum(Z.l / (.05 * norm), 1)                 # un point n'a ni sens ni longueur : c'est la main qui tremble
        l = Z.l + .03 * norm
        twin = np.exp(-(np.log(l[:, None] / l[None]) / .5) ** 2 - ((w[:, None] - w[None]) / 120) ** 2 - (go ** 2).sum(2) / (.15 * norm) ** 2)
        np.fill_diagonal(twin, 0)
        return go, np.minimum(gap / (.07 * norm), 1), near, twin

    def __call__(self, got):
        i, j = np.array(list(got)), np.array(list(got.values()))
        p, q = np.ix_(i, i), np.ix_(j, j)
        u, v = self.a[0][p], self.b[0][q]
        lu, lv = np.linalg.norm(u, axis=2), np.linalg.norm(v, axis=2)
        side = np.linalg.norm(u - v, axis=2) / (lu + lv + self.e)
        over = np.maximum(0, -(u * v).sum(2) / (lu * lv + self.e ** 2)) * np.sqrt(self.a[3][p] * self.b[3][q])
        w = np.maximum(self.a[2][p], self.b[2][q])
        return BOND * float((w * (side + TOUCH * abs(self.a[1][p] - self.b[1][q]))).sum(1) @ (1 / (w.sum(1) + .5))) + CROSS * float(over.sum()) / 2


def first(X0, Y, starts, tied):
    """Premier avis, d'après la place : chaque trait suit le mouvement de ses voisins. Sûr quand les deux poses se ressemblent"""
    n, m, big = len(X0.O), len(Y.O), max(len(X0.O), len(Y.O)) > MANY

    def settle(X, got, st, back, cost, turns):
        """Suit les voisins jusqu'à ce que les paires ne changent plus"""
        seen, best = [], None
        for r in range(turns):
            D = field(X, Y, got, st, back, cost, *((.5, 2), (.4, 1.5), (.3, 1), (.2, .5))[min(r, 3)])
            cost, st, back = compare(X, Y, D)
            cost = tied(cost)
            here = total(cost, got)                     # les paires d'avant, jugées avec leur propre mouvement
            if r > 2 and (best is None or here < best[0]):
                best = here, got, st, back, cost, D, X
            new = assign(cost, FADE)
            if r > 2 and (new == got or new in seen):
                break
            seen.append(got)
            got = new
        return best

    def polish(best):
        """Échange deux à deux les traits qui se ressemblent, tant que l'ensemble y gagne"""
        tried = set()
        tie_ = Bonds(best[6], Y)
        for _r in range(8):
            e0, got, st, back, cost, D, X = best
            r0 = tie_(got)
            far = e0 - total(cost, got) - r0
            I = np.array(list(got))
            J = np.array([got[i] for i in I])
            now = cost[I, J]
            more = cost[I][:, J] + cost[I][:, J].T - now[:, None] - now[None]                   # ce que l'échange coûterait à première vue
            u, v = np.nonzero(np.triu(more < 1.5, 1))
            gain = np.array([tie_({**got, int(I[x]): int(J[y]), int(I[y]): int(J[x])}) for x, y in zip(u, v)]) - r0 + .5 * more[u, v]
            for k in [k for k in np.argsort(gain) if gain[k] < .25][:60]:
                a, b = int(I[u[k]]), int(I[v[k]])
                new = {**got, a: got[b], b: got[a]}
                key = tuple(sorted(new.items()))
                if key in tried:
                    continue
                tried.add(key)
                E = field(X, Y, new, st, back, cost, .2, .5)
                q = compare(X, Y, E)
                c = tied(q[0])
                e = total(c, new) + tie_(new) + far
                if e < best[0] - .01:
                    best = e, new, q[1], q[2], c, E, X
            if best[1] is got:
                break
        return best
    best = None
    for X, far in starts:
        cost, st, back = compare(X, Y)
        cost = tied(cost)
        L = [assign(cost, FADE)]
        if n == m and not far and not big:              # dessin recopié puis retouché : les traits sont souvent dans le même ordre
            L.append({i: i for i in range(n) if cost[i, i] < 2})
        for got in L:
            q = settle(X, got, st, back, cost, 5 if big else 11)
            if q and (best is None or q[0] + far < best[0] - 1e-6):
                best = (q[0] + far, *q[1:])
    if n + m < 160 and n > 1 and m > 1:
        best = polish((best[0] + Bonds(best[6], Y)(best[1]), *best[1:]))
    return best


def groups(a, b):
    """Là où deux réponses ne sont pas d'accord : [(traits de A, pendants dans a, pendants dans b)], par petits groupes liés entre eux"""
    ia, ib, left, out = {j: i for i, j in a.items()}, {j: i for i, j in b.items()}, {i for i in {*a, *b} if a.get(i) != b.get(i)}, []
    while left:
        todo, I = [left.pop()], set()
        while todo:
            i = todo.pop()
            I.add(i)
            for one, other in ((a, ib), (b, ia)):
                k = other.get(one.get(i))
                if k is not None and k in left:
                    left.discard(k)
                    todo.append(k)
        out.append((I, {i: a[i] for i in I if i in a}, {i: b[i] for i in I if i in b}))
    return out


def judge(old, best, wx, wy, Y, tied):
    """Second avis contre premier : les relations ne l'emportent que là où elles sont nettes. Entre deux traits courts et voisins,
    le tremblé de la main pèse plus qu'elles, et la place dit mieux qui est qui"""
    _e, got, st, back, cost, D, X = best
    L = groups(old, got)
    if not L:
        return got, st, back
    two, ts = compare(X, Y, D, True)
    two = np.stack([tied(c) for c in two])
    net = Net(wx, wy, X.c, Y.c, two, ts, old, got)
    e = net.energy(net.at(got)) - 2 * FADE * len(got)
    norm = max(float(np.linalg.norm(X.hi - X.lo)), 1e-6)
    for I, a, b in sorted(L, key=lambda q: len(q[0])):
        new = {**{i: j for i, j in got.items() if i not in I}, **a}
        f = net.energy(net.at(new)) - 2 * FADE * len(new)
        size = max(X.l[i] for i in I) / norm
        if f - e < SURE[0] + SURE[1] * np.exp(-(size / SURE[2]) ** 4):
            got, e = new, f
    at = net.at(got)
    b = two[1] < two[0]
    b[list(got), list(got.values())] = [net.back[i, at[i]] == 1 for i in got]
    return got, np.where(b, ts[1], ts[0]), b


def pairs(A, B):
    """→ {trait de A: (trait de B, départ, sens)}, de quoi chercher les traits qui se séparent"""
    n, m = len(A), len(B)
    if not n or not m:
        return {}, None
    if max(n, m) > 2500:                                # dessin très chargé : dans l'ordre, sans tout comparer
        return {i: (i, 0.0, False) for i in range(min(n, m))}, None
    X, Y = Side.of(A), Side.of(B)
    key = lambda Z: (len(Z.l), *np.round(np.sort(Z.l)[::-1][:3] / Z.l.sum(), 5), round(float(Z.c[:, 0].std()), 5))
    turned = key(X) > key(Y)                            # toujours dans le même ordre : l'aller et le retour donnent la même réponse
    if turned:
        A, B, X, Y = B, A, Y, X
    got, st, back, G = _pairs(A, B, X, Y)
    P, info = placed(X, Y, {i: (j, float(st[i, j]) % 1, bool(back[i, j])) for i, j in got.items()}, G, False)
    P = {i: q for i, q in P.items() if info[0][i, q[0]] < POOR or tie(A[i]) > 0}                # restés seuls chacun de leur côté, sans rien en commun
    if 15 < len(P) <= MANY:                              # sur quelques traits espacés, n'avoir aucun voisin tout près ne dit rien
        lost = strays(P, info)
        P = {i: q for i, q in P.items() if i not in lost or tie(A[i]) > 0}
    return reverse(P, info) if turned else (P, info)


def strays(P, info):
    """Les paires de deux traits sans rapport : l'un a disparu, l'autre est apparu ailleurs. Un vrai trait qui va loin emmène un voisin (la main suit son bras) ;
    celui-ci quitte tous les siens et arrive au milieu d'autres"""
    cost, X, Y, D, *_r = info
    norm = max(float(np.linalg.norm(np.maximum(X.hi, Y.hi) - np.minimum(X.lo, Y.lo))), 1e-6)
    I, J, out = np.array(list(P)), np.array([q[0] for q in P.values()]), set()
    gap = np.linalg.norm((X.O[I][:, AT] + D[I]).mean(1) - Y.O[J][:, AT].mean(1), axis=1)
    for k in np.flatnonzero((cost[I, J] > STRAY[0]) & (gap > STRAY[1] * norm) & (gap > STRAY[2] * np.maximum(X.l[I], Y.l[J]))):
        d = np.maximum(*(np.linalg.norm(Z.O[H[k]][None, :, None] - Z.O[H][:, None], axis=3).min((1, 2)) for Z, H in ((X, I), (Y, J))))
        d[k] = np.inf
        if d.min() > STRAY[3] * norm:
            out.add(int(I[k]))
    return out


def inverse(P):
    """Les mêmes paires, de B vers A"""
    return {j: (i, s if b else -s % 1, b) for j, i, s, b in sorted((j, i, s, b) for i, (j, s, b) in P.items())}


def reverse(P, info):
    """Ce que donnerait pairs(B, A), sans tout refaire"""
    _c, _x, Y0, _d, X0, G, turned = info
    return placed(Y0, X0, inverse(P), G, not turned)


def placed(X, Y, P, G, turned):
    """Pose le dessin A sur B et mesure ce que coûte chaque paire, une fois tous les voisins en mouvement
    G : mouvement qui mène A sur B, ou B sur A si « turned »"""
    X0 = X
    if G is not None:
        X = X.carry((G[1], G[0], 1 / G[2]) if turned else G)
    cost, st, back = compare(X, Y)
    for i, (j, s, b) in P.items():
        st[i, j], back[i, j] = s, b
    D, got = None, {i: q[0] for i, q in P.items()}
    for near in ((.3, 1), (.2, .5)):
        D = field(X, Y, got, st, back, cost, *near)
        cost = compare(X, Y, D)[0]
    return P, (cost, X, Y, D, X0, G, turned)


def _pairs(A, B, X0, Y):
    """→ (paires, départs, sens, mouvement qui pose A sur B)"""
    n, m = len(A), len(B)
    ta, tb = np.array([tie(q) for q in A]), np.array([tie(q) for q in B])
    both = sorted({q for q in ta if q > 0} & {q for q in tb if q > 0})

    def tied(cost):
        cost[ta < 0] = cost[:, tb < 0] = 1e6
        for q in both:
            i, j = np.flatnonzero(ta == q), np.flatnonzero(tb == q)
            cost[i] = cost[:, j] = 1e6
            cost[i[0], j[0]] = -5
        return cost
    if max(n, m) > MANY:                                # dessin chargé : la place et la forme seulement
        _e, got, st, back, *_r = first(X0, Y, [(X0, 0.0)], tied)
        return got, st, back, None
    wx, wy, k = Web(X0), Web(Y), min(n, m)
    turn = lambda G: .06 * abs(np.angle(G[2])) * k      # à égalité, le plus petit tour
    starts = [(0.0, X0, wx, None)]
    L = [(weave(X0, wx, Y, wy, tied, turns=1), starts[0])]
    _e, got, _s, _b, cost, *_r = L[0][0]
    plain = total(cost, got) < EASY * (n + m) / 2       # les deux poses se ressemblent : inutile de tourner le dessin dans tous les sens
    poses = lean(A, B) if n > 1 and m > 1 else []
    for _e, G in poses[:0 if plain else 3]:
        if abs(np.angle(G[2])) > .2 or abs(np.log(abs(G[2]))) > .2:
            starts.append((turn(G), X0.carry(G), wx.moved(abs(G[2])), G))
    L += [(weave(q[1], q[2], Y, wy, tied, turns=1), q) for q in starts[1:]]
    L.sort(key=lambda q: q[0][0] + q[1][0])
    L = [(min(w, weave(q[1], q[2], Y, wy, tied, w[5]), key=lambda z: z[0]), q) for w, q in L[:2]]
    best, (_far, _X, w, G) = min(L, key=lambda q: q[0][0] + q[1][0])
    old = first(X0, Y, [(X0, 0.0)] + [(X0.carry(g), turn(g)) for _e, g in sorted(poses, key=lambda q: q[0])[:1] if abs(np.angle(g[2])) > .2], tied)
    return *judge(old[1], best, w, wy, Y, tied), G


def piece(q, f0, f1):
    """Un morceau de trait ouvert, de f0 à f1 (parts de sa longueur)"""
    q = opened(q)
    d = np.concatenate([[0], np.cumsum(np.maximum(np.linalg.norm(np.diff(q["xy"], axis=0), axis=1), 1e-9))])
    u, v = np.interp((f0 * d[-1], f1 * d[-1]), d, np.arange(len(d)))
    at = np.concatenate([[u], np.arange(np.floor(u) + 1, np.ceil(v)), [v]])
    out = {"loop": False, "cyc": False, "xy": pick(q["xy"], at, "FLOAT_VECTOR"), "at": {n: (k, dom, pick(v_, at, k) if dom == "POINT" else v_) for n, (k, dom, v_) in q["at"].items()}}
    return out


def split(A, B, P, info):
    """Un trait de A devenu deux traits dans B : on le coupe où il faut → [(gain, i, (morceau, trait de B, …), (morceau, …))].
    Un trait de B mal apparié peut aussi être l'autre moitié : celui qu'il avait reste alors seul.
    Une coupe se mérite : les deux moitiés se touchent encore presque, et le trait entier allait nettement moins bien que chacune"""
    if info is None:
        return []
    cost, X, Y, D, *_r = info
    hosts = [i for i, (j, _s, b) in P.items() if not A[i]["loop"] and not B[j]["loop"] and not tie(A[i]) and not tie(B[j]) and len(A[i]["xy"]) > 3]
    of = {j: i for i, (j, *_r) in P.items()}
    if not hosts or len(A) > MANY:
        return []
    h = np.array(hosts)
    j0 = np.array([P[i][0] for i in hosts])
    Dk = np.stack([np.stack([np.interp(np.arange(K), AT, D[i, :, c]) for c in (0, 1)], 1) for i in hosts])      # déplacement en chaque point
    t = np.linspace(0, 1, K)
    norm = max(float(np.linalg.norm(np.maximum(X.hi, Y.hi) - np.minimum(X.lo, Y.lo))), 1e-6)

    def part(f0, f1):
        """Le morceau f0..f1 de chaque hôte, et où il devrait arriver"""
        s = (f0[:, None] + (f1 - f0)[:, None] * t) * (K - 1)
        k = np.minimum(s.astype(int), K - 2)
        w, r = (s - k)[..., None], np.arange(len(h))[:, None]
        mid = lambda V: V[r, k] * (1 - w) + V[r, k + 1] * w
        return mid(X.O[h]), mid(Dk), X.l[h] * (f1 - f0)

    def price(piece_, j):
        """Coût de chaque morceau avec le trait j de B → (coût, sens)"""
        Q, d, l = piece_
        z, y = (Q - Q.mean(1, keepdims=True)) @ (1, 1j), Y.zo[j]
        r, got = np.maximum(np.sqrt((abs(z) ** 2).mean(1)), 1e-6), []
        for back in (False, True):
            e, f = fits((z.conj() * (y[:, ::-1] if back else y)).mean(1), r, Y.ro[j])
            O = Y.O[j][:, ::-1] if back else Y.O[j]
            got.append(WS[0] * e + WS[1] * f + WP * np.sqrt(((Q + d - O) ** 2).sum(2)).mean(1) / norm)
        c = np.stack(got)
        return c.min(0) + .1 * abs(np.log(np.maximum(l, 1e-6) / Y.l[j])) + .08 * abs(np.log(r / Y.ro[j])), c.argmin(0) == 1
    out, taken, gone = [], set(), set()
    free = [j for j in range(len(B)) if not B[j]["loop"] and not tie(B[j]) and Y.l[j] > .04 * norm and (j not in of or cost[of[j], j] > .3)]
    found, few = [], min(len(A), len(B)) < 3               # presque rien autour : la coupe se juge sur les deux moitiés, pas sur les voisins
    for j in free:
        jj = np.full(len(h), j)
        if few:
            both = np.stack([(Y.O[q].mean(0) * Y.l[q] + Y.O[j].mean(0) * Y.l[j]) / (Y.l[q] + Y.l[j]) for q in j0])
            Dk = np.repeat((both - X.O[h].mean(1))[:, None], K, 1)
        f = Y.l[j0] / (Y.l[j0] + Y.l[j])
        lost = FADE if j not in of else cost[of[j], j] - FADE                                   # ce qu'on ne paie plus
        for swap in (False, True):
            cut = 1 - f if swap else f
            x, y = part(0 * cut, cut), part(cut, 0 * cut + 1)
            (cx, bx), (cy, by) = price(x, jj if swap else j0), price(y, j0 if swap else jj)
            ends = [np.where(b[:, None], Y.O[q][:, 0 if e else -1], Y.O[q][:, -1 if e else 0]) for b, q, e in ((bx, jj if swap else j0, 1), (by, j0 if swap else jj, 0))]
            gap = np.linalg.norm(ends[0] - ends[1], axis=1) / norm                              # les deux moitiés se suivent encore
            gain = cost[h, j0] + lost - cx - cy - (.4 * gap if few else (.12 if j not in of else .27) + .6 * gap)
            if not few:
                gain -= .6 * np.maximum(gap * norm / (.5 * X.l[h]) - .15, 0)
                gain[cost[h, j0] < np.maximum(cx, cy) + .08] = -1
            gain[(np.maximum(cx, cy) > .4) | (j0 == j)] = -1
            for k in np.flatnonzero(gain > 0):
                found.append((float(gain[k]), int(k), j, swap, float(cut[k]), bool(bx[k]), bool(by[k])))
    for g, k, j, swap, cut, bx, by in sorted(found, reverse=True):
        i, a = hosts[k], int(j0[k])
        if i in taken or j in gone or a in gone or of.get(j) in taken:
            continue
        taken.add(i)
        gone |= {j, a}
        if j in of:                                     # son ancien pendant ne sert plus d'hôte
            taken.add(of[j])
        out.append((g, i, (piece(A[i], 0, cut), j if swap else a, 0.0, bx), (piece(A[i], cut, 1), a if swap else j, 0.0, by)))
    return out
