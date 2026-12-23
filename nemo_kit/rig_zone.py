"""Influences qui suivent la forme : la distance entre un point et un pin se mesure dans la matière, sans traverser le vide.
La forme au repos est découpée en triangles ; chaque chaîne y pèse selon la largeur de son membre. Tout est en pixels de calque."""
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from .rig_math import EPS, seg2

FADE = .4


# ---------------------------------------------------------------- découper la forme en triangles
def inside(P, A, B):
    """Points dans la forme, règle pair-impair ; A-B : ses côtés"""
    out = np.zeros(len(P), bool)
    step = max(1, 2000000 // len(A))
    for i in range(0, len(P), step):
        q = P[i:i + step, None]
        up = (A[:, 1] > q[..., 1]) != (B[:, 1] > q[..., 1])
        d = np.where(B[:, 1] == A[:, 1], EPS, B[:, 1] - A[:, 1])
        out[i:i + step] = (up & (q[..., 0] < (B[:, 0] - A[:, 0]) * (q[..., 1] - A[:, 1]) / d + A[:, 0])).sum(1) % 2
    return out


def reach(P, A, B):
    """Distance de chaque point au côté le plus proche"""
    d, out = (B - A).astype(np.float32), np.empty(len(P), np.float32)
    n, a = np.maximum((d * d).sum(1), EPS), A.astype(np.float32)
    step = max(1, 1000000 // len(A))
    for i in range(0, len(P), step):
        v = P[i:i + step, None].astype(np.float32) - a
        t = np.clip((v * d).sum(2) / n, 0, 1)
        out[i:i + step] = np.sqrt(((v - t[..., None] * d) ** 2).sum(2).min(1))
    return out


def cut(A, B, extra=(), many=1300):
    """Côtés A-B d'une forme → (points, triangles), ou None. extra : points à placer exactement, les pins"""
    use = np.hypot(*(B - A).T) > 1e-6
    A, B = A[use], B[use]
    if len(A) < 3 or len(A) > 20000:
        return None
    lo, hi = A.min(0), A.max(0)
    if min(hi - lo) < 1e-3:
        return None
    X, Y = np.meshgrid(*(np.linspace(a, b, 42)[1:-1] for a, b in zip(lo, hi)))
    full = max(inside(np.stack((X, Y), 2).reshape(-1, 2), A, B).mean(), .05)
    step = max(((hi - lo).prod() * full / many) ** .5, max(hi - lo) / 400)
    n = np.maximum(1, np.ceil(np.hypot(*(B - A).T) / step)).astype(int)
    who, first = np.repeat(np.arange(len(A)), n), np.cumsum(n) - n
    rank = np.arange(len(who)) - first[who]
    fine = np.concatenate([A[who] + (B - A)[who] * (rank / n[who])[:, None], B])
    link = np.stack((np.arange(len(who)), np.where(rank + 1 < n[who], np.arange(len(who)) + 1, len(who) + who)), 1)
    X, Y = np.meshgrid(np.arange(lo[0] + step / 4, hi[0], step), np.arange(lo[1] + step * .43, hi[1], step * .866))
    G = np.stack((X + (np.arange(len(X)) % 2)[:, None] * step / 2, Y), 2).reshape(-1, 2)
    E = np.asarray(extra, float).reshape(-1, 2)
    for e in E:
        G = G[np.hypot(*(G - e).T) > step * .5]
    G = np.concatenate([E, G])
    G = G[inside(G, A, B)]
    G = G[reach(G, A, B) > np.where((G[:, None] == E).all(2).any(1) if len(E) else False, .5, step * .45)]
    V, _e, F, *_x = delaunay_2d_cdt([Vector(p) for p in np.concatenate([fine, G]).tolist()], link.tolist(), [], 0, max(hi - lo) * 1e-6)
    V, F = np.array([v[:] for v in V], float).reshape(-1, 2), np.array(F, int).reshape(-1, 3)
    return tidy(V, F[inside(V[F].mean(1), A, B)]) if len(F) else None


def tidy(V, F):
    """Triangles plats et points inutiles en moins"""
    a, b, c = (V[F[:, i]] for i in range(3))
    F = F[np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]) > 1e-7]
    if not len(F):
        return None
    use, F = np.unique(F, return_inverse=True)
    return V[use], F.reshape(-1, 3)


def silhouette(strokes, fills, room, many=5000):
    """Traits [(points, fermé, rayon)] et aplats [points] → grille de cases pleines. Ce qu'un contour entoure compte comme plein"""
    P = np.concatenate([s[0] for s in strokes] + list(fills))
    lo, hi = P.min(0) - room, P.max(0) + room
    c = max(max(hi - lo) / 96, ((hi - lo).prod() / many) ** .5, 1e-3)
    w, h = (np.ceil((hi - lo) / c).astype(int) + 2).tolist()
    lo = lo - c
    on = np.zeros((h, w), bool)
    for q, closed, r in strokes:
        a, b = (q, np.roll(q, -1, 0)) if closed else (q[:-1], q[1:]) if len(q) > 1 else (q, q)
        n = np.maximum(1, np.ceil(np.hypot(*(b - a).T) / (c * .4))).astype(int)
        i = np.repeat(np.arange(len(a)), n)
        t = (np.arange(len(i)) - (np.cumsum(n) - n)[i]) / n[i]
        q = np.concatenate([a[i] + (b - a)[i] * t[:, None], b])
        k = int(np.ceil(r / c - .5)) if r > c * .5 else 0
        for x in range(-k, k + 1):
            for y in range(-k, k + 1):
                if x * x + y * y <= (r / c + .3) ** 2:
                    g = ((q - lo) / c).astype(int) + (x, y)
                    on[g[:, 1].clip(0, h - 1), g[:, 0].clip(0, w - 1)] = True
    if fills:
        X, Y = np.meshgrid(lo[0] + (np.arange(w) + .5) * c, lo[1] + (np.arange(h) + .5) * c)
        for q in fills:
            if len(q) > 2:
                on |= inside(np.stack((X, Y), 2).reshape(-1, 2), q, np.roll(q, -1, 0)).reshape(h, w)
    out = np.zeros_like(on)                             # le dehors gagne depuis le bord ; les traits l'arrêtent
    out[0], out[-1], out[:, 0], out[:, -1] = True, True, True, True
    while True:
        new = out.copy()
        new[1:] |= out[:-1]
        new[:-1] |= out[1:]
        new[:, 1:] |= out[:, :-1]
        new[:, :-1] |= out[:, 1:]
        new &= ~on
        if (new == out).all():
            return ~out, lo[0], lo[1], c, c
        out = new


def cells(mask, x0, y0, sx, sy):
    """Cases pleines d'une grille (lignes de bas en haut) → (points, triangles)"""
    h, w = mask.shape
    r, c = np.nonzero(mask)
    a = r * (w + 1) + c
    b, d, e = a + 1, a + w + 1, a + w + 2
    odd = ((r + c) % 2)[:, None]
    F = np.concatenate([np.where(odd, np.stack((a, b, e), 1), np.stack((a, b, d), 1)), np.where(odd, np.stack((a, e, d), 1), np.stack((b, e, d), 1))])
    V = np.stack(np.meshgrid(x0 + np.arange(w + 1) * sx, y0 + np.arange(h + 1) * sy), 2).reshape(-1, 2)
    return tidy(V, F) if len(F) else None


# ---------------------------------------------------------------- distances dans la matière
def graph(V, F):
    """→ (côtés de la forme, liens orientés rangés par arrivée, morceau de chaque point)"""
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    opp, S = np.concatenate([F[:, 2], F[:, 0], F[:, 1]]), np.sort(E, 1)
    k = np.lexsort((S[:, 1], S[:, 0]))
    S, opp = S[k], opp[k]
    twin = np.flatnonzero((S[1:] == S[:-1]).all(1))
    alone = np.ones(len(S), bool)
    alone[twin] = alone[twin + 1] = False
    cross = lambda o, a, b: (a - o)[:, 0] * (b - o)[:, 1] - (a - o)[:, 1] * (b - o)[:, 0]
    a, b, p, q = V[S[twin, 0]], V[S[twin, 1]], V[opp[twin]], V[opp[twin + 1]]
    ok = cross(p, q, a) * cross(p, q, b) < 0            # l'autre diagonale reste dans les deux triangles : des chemins plus droits
    L = np.concatenate([np.unique(S, axis=0), np.stack((opp[twin], opp[twin + 1]), 1)[ok]])
    L = np.concatenate([L, L[:, ::-1]])
    L = L[np.argsort(L[:, 1], kind="stable")]
    size = np.hypot(*(V[L[:, 0]] - V[L[:, 1]]).T).astype(np.float32)
    start = np.flatnonzero(np.r_[True, L[1:, 1] != L[:-1, 1]])
    part = np.arange(len(V))
    while True:
        new = np.minimum(part, np.minimum.reduceat(part[L[:, 0]], start))
        new = new[new]
        if (new == part).all():
            return S[alone], (L[:, 0], size, start), part
        part = new


def spread(D, link):
    """Plus courts chemins, toutes les sources à la fois (sources × points)"""
    a, size, start = link
    for _ in range(2000):
        new = np.minimum(D, np.minimum.reduceat(D[:, a] + size, start, axis=1))
        if (new >= D - 1e-3).all():
            return new
        D = new
    return D


def where(P, V, F):
    """Triangle qui contient chaque point de P, ou -1"""
    a, b, c = (V[F[:, i]] for i in range(3))
    s = lambda u, v, p: (v - u)[:, 0] * (p[:, None, 1] - u[:, 1]) - (v - u)[:, 1] * (p[:, None, 0] - u[:, 0])
    x, y, z = s(a, b, P), s(b, c, P), s(c, a, P)
    m = (x >= -1e-6) & (y >= -1e-6) & (z >= -1e-6) | (x <= 1e-6) & (y <= 1e-6) & (z <= 1e-6)
    return np.where(m.any(1), m.argmax(1), -1)


def measure(V, F, rest, chains):
    """Ce qui ne dépend pas de la raideur → (distances aux pins, distances aux chaînes rapportées à la largeur du membre, largeur de chaque chaîne, maille), points × …"""
    rest = np.asarray(rest, float).reshape(-1, 2)
    edge, link, part = graph(V, F)
    room = reach(V, V[edge[:, 0]], V[edge[:, 1]])
    step = max(float(np.median(link[1])), 1e-3)
    ids = sorted(set(chains))
    bones = [b for c in ids for at in [[k for k, x in enumerate(chains) if x == c]] for b in (list(zip(at, at[1:])) or [(at[0], at[0])])]
    lines = [(k, k) for k in range(len(rest))] + bones
    D, wide, home = np.full((len(lines), len(V)), np.inf, np.float32), np.ones(len(lines)), []
    E = np.stack([np.sqrt(seg2(V, rest[a], rest[b])) for a, b in lines])
    for i, (a, b) in enumerate(lines):
        L = np.hypot(*(rest[b] - rest[a]))
        P = rest[a] + (rest[b] - rest[a]) * np.linspace(0, 1, 2 + int(2 * L / step))[:, None] if a != b else rest[a:a + 1]
        t = where(P, V, F)
        if (t < 0).all():                               # à côté de la forme : par son point le plus proche
            at = np.array([E[i].argmin()])
        else:
            at, P = np.unique(F[t[t >= 0]]), P[t >= 0]
        D[i, at] = E[i, at]
        home.append(set(part[at].tolist()))
        d = np.hypot(V[:, 0] - P[:, None, 0], V[:, 1] - P[:, None, 1])      # largeur du membre : le plus grand rond qui contient le point, sans déborder
        wide[i] = max(np.median(np.where(d <= room + step * .5, room, 0).max(1)), step)
    D = spread(D, link)
    D = np.where(D < E * 1.04, E, D - .04 * E)          # les chemins zigzaguent un peu : droit quand c'est droit
    D = np.where(np.isinf(D), E, D)                     # morceau détaché : tout droit
    near = np.empty((len(V), len(ids)))
    for n, c in enumerate(ids):
        near[:, n] = np.min([D[len(rest) + i] / wide[len(rest) + i] for i, (a, _b) in enumerate(bones) if chains[a] == c], 0)
    for p in np.unique(part):                           # un morceau qui porte des chaînes n'écoute qu'elles
        mine = [any(p in home[len(rest) + i] for i, (a, _b) in enumerate(bones) if chains[a] == c) for c in ids]
        if any(mine) and not all(mine):
            near[np.ix_(part == p, ~np.array(mine))] = np.inf
    size = np.array([np.median([wide[len(rest) + i] for i, (a, _b) in enumerate(bones) if chains[a] == c]) for c in ids])
    return D[:len(rest)].T.astype(float), near * float(np.median(size)), size, step


def soften(W, F, times, only=None):
    """Lisse des valeurs posées sur les points, de voisin en voisin"""
    n, L = len(W), np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]], F[:, [1, 0]], F[:, [2, 1]], F[:, [0, 2]]])
    c = np.maximum(np.bincount(L[:, 1], minlength=n), 1)
    for _ in range(times):
        S = np.stack([np.bincount(L[:, 1], w[L[:, 0]], n) for w in W.T], 1) / c[:, None]
        W = (W + S) / 2 if only is None else W + (S - W) * only[:, None]
    return W


def diffuse(V, F, X, reach, times=1):
    """Étale des valeurs dans la matière, comme de la chaleur : reach, la portée en chaque point (pixels). Ne traverse pas le vide"""
    n, I, J, K = len(V), F[:, [1, 2, 0]].ravel(), F[:, [2, 0, 1]].ravel(), F.ravel()
    a, b = V[I] - V[K], V[J] - V[K]
    area = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    k = np.maximum((a * b).sum(1) / np.maximum(area, EPS), 1e-3) / 2           # cotangente de l'angle opposé à chaque côté
    k = k * (reach[I] ** 2 + reach[J] ** 2) / 2
    mass = np.bincount(K, area / 6, n)[:, None]
    diag = mass[:, 0] + np.bincount(I, k, n) + np.bincount(J, k, n)
    flat = lambda i, v: np.stack([np.bincount(i, q, n) for q in v.T], 1)
    A = lambda x: diag[:, None] * x - flat(I, k[:, None] * x[J]) - flat(J, k[:, None] * x[I])
    for _ in range(times):                              # gradient conjugué, toutes les colonnes à la fois
        B = mass * X
        R = B - A(X)
        Z = R / diag[:, None]
        P, rz = Z, (R * Z).sum(0)
        for _i in range(200):
            Q = A(P)
            t = rz / np.maximum((P * Q).sum(0), 1e-30)
            X, R = X + t * P, R - t * Q
            if np.abs(R / diag[:, None]).max() < 1e-5:
                break
            Z = R / diag[:, None]
            new = (R * Z).sum(0)
            P, rz = Z + new / np.maximum(rz, 1e-30) * P, new
    return np.clip(X, 0, 1)


def weigh(near, V, F, chains, stiff):
    """Distances → influences (points × pins). Même raideur que le calcul en ligne droite"""
    D, C, size, step = near
    W = np.zeros(D.shape)
    with np.errstate(divide="ignore", over="ignore"):
        share = 1 / (C ** 2 + 1) ** (2 * stiff + 1)
    share /= np.maximum(share.sum(1, keepdims=True), 1e-300)
    if len(size) > 1:                                   # d'un membre à l'autre, un passage à la mesure du membre
        share = diffuse(V, F, share, share @ size * FADE / stiff ** .25, 2)
        share /= share.sum(1, keepdims=True)
    for n, c in enumerate(sorted(set(chains))):
        at = [k for k, x in enumerate(chains) if x == c]
        g = 1 / (D[:, at] ** 2 + 1) ** stiff
        W[:, at] = g / g.sum(1, keepdims=True) * share[:, n:n + 1]
    S = diffuse(V, F, W, np.full(len(V), step))
    S[D.min(1) < 1] = W[D.min(1) < 1]                   # la forme passe toujours par ses pins
    return S


def slopes(V, F, W):
    """Pente de chaque influence en x et en y : points × pins × 2"""
    a, b, c = (V[F[:, i]] for i in range(3))
    det = (b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]
    u, v = W[F[:, 1]] - W[F[:, 0]], W[F[:, 2]] - W[F[:, 0]]
    s = np.sign(det)[:, None]                           # pente du triangle, multipliée par son aire
    gx, gy = (u * (c - a)[:, 1:] - v * (b - a)[:, 1:]) * s, (v * (b - a)[:, :1] - u * (c - a)[:, :1]) * s
    n, area = len(V), np.maximum(np.bincount(F.ravel(), np.repeat(np.abs(det), 3), len(V)), EPS)
    return np.stack([np.stack([np.bincount(F.ravel(), np.repeat(q, 3), n) / area for q in g.T], 1) for g in (gx, gy)], 2)


def axis(V, rest, chains, share):
    """Le point du squelette autour duquel chaque point tourne et ce qu'il peut regonfler, puis la direction de son os (xx, xy, yy). share : part de chaque chaîne"""
    rest, C, T = np.asarray(rest, float).reshape(-1, 2), np.zeros((len(V), 2)), np.zeros((len(V), 3))
    for n, c in enumerate(sorted(set(chains))):
        at = [k for k, x in enumerate(chains) if x == c]
        best, q, t = np.full(len(V), np.inf), np.repeat(rest[at[:1]], len(V), 0), np.zeros((len(V), 3))
        for a, b in zip(at, at[1:]):
            d = rest[b] - rest[a]
            n2 = max(d @ d, EPS)
            p = rest[a] + np.clip((V - rest[a]) @ d / n2, 0, 1)[:, None] * d
            e = ((V - p) ** 2).sum(1)
            on = e < best
            best[on], q[on], t[on] = e[on], p[on], np.array([d[0] * d[0], d[0] * d[1], d[1] * d[1]]) / n2
        C += q * share[:, n:n + 1]
        T += t * share[:, n:n + 1]
    pure = np.clip(4 * share.max(1) - 3, 0, 1)          # entre deux membres, rien à regonfler : la peau y relie, elle ne plie pas
    return np.concatenate([C, (pure * pure * (3 - 2 * pure))[:, None]], 1), T
