"""Contour automatique d'une image détourée : sa transparence devient un polygone de peu de sommets, autour de l'image et jamais dedans.
Portage de Trace.cpp de Rive Mesh, l'extension After du même auteur : mêmes réglages, mêmes sommets. Positions en pixels, y vers le bas."""
import math
import numpy as np

CASES = {1: ("LT",), 2: ("TR",), 3: ("LR",), 4: ("RB",), 5: ("LB", "RT"), 6: ("TB",), 7: ("LB",), 8: ("BL",), 9: ("BT",), 10: ("TL", "BR"), 11: ("BR",), 12: ("RL",), 13: ("RT",), 14: ("TL",)}
cross = lambda a, b: a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]
half_up = lambda v: math.floor(v + .5)


def far(on, limit):
    """Distance de chaque case à la case pleine la plus proche, exacte jusqu'à limit"""
    h, w = on.shape
    x, no = np.arange(w), 1 << 28
    a = np.maximum.accumulate(np.where(on, x, -no), 1)
    b = np.minimum.accumulate(np.where(on, x, no)[:, ::-1], 1)[:, ::-1]
    g = np.minimum(np.minimum(x - a, b - x), 1 << 14).astype(np.int32) ** 2
    out = g.copy()
    for k in range(1, min(h, int(limit) + 2)):
        if k * k >= out.max():
            break
        np.minimum(out[k:], g[:-k] + k * k, out=out[k:])
        np.minimum(out[:-k], g[k:] + k * k, out=out[:-k])
    return np.sqrt(out).astype(np.float32)


def area(L):
    return cross(np.roll(L, 1, 0), L).sum() / 2


def isolines(s, iso):
    """Lignes de niveau s = iso (s petit : dedans), en suivant les côtés des cases"""
    h, w = s.shape
    q = (s < iso).astype(int)
    c = q[:-1, :-1] | q[:-1, 1:] << 1 | q[1:, 1:] << 2 | q[1:, :-1] << 3
    then = {}
    for y, x in np.argwhere((c > 0) & (c < 15)).tolist():
        i = y * w + x
        side = {"T": 2 * i, "B": 2 * (i + w), "L": 2 * i + 1, "R": 2 * i + 3}
        for a, b in CASES[int(c[y, x])]:
            then[side[a]] = side[b]
    f, iso, out = s.ravel(), np.float32(iso), []

    def place(k):
        i = k // 2
        a, b = f[i], f[i + w if k & 1 else i + 1]
        t = .5 if a == b else min(1.0, max(0.0, float((iso - a) / (b - a))))
        return (i % w, i // w + t) if k & 1 else (i % w + t, i // w)
    for k in sorted(then):
        L = []
        while k in then:
            L.append(place(k))
            k = then.pop(k)
        if len(L) > 3:
            out.append(np.array(L[::-1], float))
    return out


def resample(L, step=1.0):
    """Le même contour en points régulièrement espacés"""
    d = np.hypot(*(np.roll(L, -1, 0) - L).T)
    s = np.r_[0, np.cumsum(d)]
    n = max(8, half_up(s[-1] / step))
    C, at = np.vstack([L, L[:1]]), np.arange(n) * (s[-1] / n)
    return np.stack([np.interp(at, s, C[:, i]) for i in (0, 1)], 1)


def hull(P):
    """Enveloppe convexe"""
    P = P[np.lexsort((P[:, 1], P[:, 0]))].tolist()
    turn = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def side(Q):
        L = []
        for p in Q:
            while len(L) > 1 and turn(L[-2], L[-1], p) <= 0:
                L.pop()
            L.append(p)
        return L[:-1]
    return np.array(side(P) + side(P[::-1]), float)


def split(C, i, j, eps, keep):
    """Garde les points qui s'écartent de plus de eps du trait qui les remplacerait (Douglas-Peucker)"""
    n, todo = len(C), [(i, j)]
    while todo:
        i, j = todo.pop()
        if j - i < 2:
            continue
        a, d, P = C[i % n], C[j % n] - C[i % n], C[np.arange(i + 1, j) % n]
        k = d @ d
        t = np.clip((P - a) @ d / k, 0, 1) if k > 0 else np.zeros(len(P))
        e = np.hypot(*(P - a - t[:, None] * d).T)
        b = int(e.argmax())
        if e[b] > eps:
            keep[(i + 1 + b) % n] = True
            todo += [(i, i + 1 + b), (i + 1 + b, j)]


def corners(C, eps):
    """Coins francs : le contour y tourne de plus de 45° sur une courte distance"""
    n = len(C)
    w = max(3, min(n // 8, half_up(max(4.0, 1.5 * eps))))
    u, v = C - np.roll(C, w, 0), np.roll(C, -w, 0) - C
    t = np.abs(np.arctan2(cross(u, v), (u * v).sum(1)))
    top = t >= .8
    for k in range(1, w + 1):
        top &= (t > np.roll(t, -k) - 1e-12) & (t >= np.roll(t, k))
    return np.flatnonzero(top).tolist()


def pick(C, eps, uniform):
    """Rangs des sommets retenus. uniform : 0, là où ça tourne ; 1, à intervalles réguliers. Les coins francs restent toujours"""
    n, keep = len(C), np.zeros(len(C), bool)
    a = int((C[:, 0] + C[:, 1]).argmin())
    b = int(np.hypot(*(C - C[a]).T).argmax())
    keep[[a, b]] = True
    a, b = min(a, b), max(a, b)
    split(C, a, b, eps, keep)
    split(C, b, a + n, eps, keep)
    r = np.flatnonzero(keep).tolist()
    if uniform <= 0:
        return r
    N, rho = len(r), [0.0] * n                          # densité : 1 par morceau retenu, mêlée à une densité constante de même total
    for k, s in enumerate(r):
        e = r[(k + 1) % N] + (n if k + 1 == N else 0)
        for i in range(s, e):
            rho[i % n] = (1 - uniform) / max(1, e - s) + uniform * N / n
    cs, out = corners(C, eps) or [r[0]], set()
    for k, s in enumerate(cs):
        e = cs[k + 1] if k + 1 < len(cs) else cs[0] + n
        total = 0.0
        for i in range(s, e):
            total += rho[i % n]
        q, sofar, d = max(2 if len(cs) < 3 else 1, half_up(total)), 0.0, 1
        out.add(s)
        for i in range(s, e):
            if d >= q:
                break
            sofar += rho[i % n]
            if sofar >= total * d / q:
                out.add((i + 1) % n)
                d += 1
    return sorted(out)


def wrap(C, ids):
    """Écarte chaque côté jusqu'à contenir tout le contour, puis recroise les côtés voisins"""
    n, N = len(C), len(ids)
    A, h = np.empty((N, 2)), np.zeros(N)
    for k, s in enumerate(ids):
        e = ids[(k + 1) % N] + (n if k + 1 == N else 0)
        d = C[e % n] - C[s]
        A[k] = np.array((d[1], -d[0])) / max(1e-9, math.hypot(*d))
        h[k] = max(0.0, ((C[np.arange(s, e + 1) % n] - C[s]) @ A[k]).max())
    out = np.empty((N, 2))
    for k in range(N):
        a, b, u, v = A[k - 1], A[k], h[k - 1], h[k]
        det, most = float(cross(a, b)), max(u, v)
        if abs(det) > .05:
            o = np.array(((u * b[1] - v * a[1]) / det, (a[0] * v - b[0] * u) / det))
        else:
            o = (a + b) * (most / max(1e-9, math.hypot(*(a + b))))
        size = math.hypot(*o)
        out[k] = C[ids[k]] + (o * (4 * most / size) if size > 4 * most and size > 0 else o)
    return out


def simple(loops):
    """Aucun contour ne se croise ni ne se touche"""
    L = [snap(q) for q in loops]
    if any(len(q) < 3 for q in L):
        return False
    A, B = np.concatenate(L), np.concatenate([np.roll(q, -1, 0) for q in L])
    if (A == B).all(1).any():
        return False
    first = np.cumsum([0] + [len(q) for q in L])
    after = np.concatenate([np.roll(np.arange(a, b), -1) for a, b in zip(first, first[1:])])
    for i in range(len(A) - 1):
        j = np.arange(i + 1, len(A))
        hit = touches(A[i], B[i], A[j], B[j])
        for m in j[hit]:
            if after[i] != m and after[m] != i:
                return False
            s, c, e = (A[i], B[i], B[m]) if after[i] == m else (A[m], B[m], B[i])
            if side(s, c, e) == 0 and (between(s, c, e) or between(c, e, s)):       # repliées l'une sur l'autre
                return False
    return True


def snap(P):
    """Grille de 1/256 de pixel : les calculs d'alignement y sont exacts"""
    v = np.clip(np.asarray(P, float), -30000, 30000) * 256
    return (np.sign(v) * np.floor(np.abs(v) + .5)).astype(np.int64)


def side(a, b, c):
    return np.sign((b - a)[..., 0] * (c - a)[..., 1] - (b - a)[..., 1] * (c - a)[..., 0])


def between(a, b, p):
    return ((np.minimum(a, b) <= p) & (p <= np.maximum(a, b))).all(-1)


def crosses(a, b, c, d):
    return (side(a, b, c) * side(a, b, d) < 0) & (side(c, d, a) * side(c, d, b) < 0)


def touches(a, b, c, d):
    o1, o2, o3, o4 = side(a, b, c), side(a, b, d), side(c, d, a), side(c, d, b)
    return ((o1 * o2 < 0) & (o3 * o4 < 0)) | (o1 == 0) & between(a, b, c) | (o2 == 0) & between(a, b, d) | (o3 == 0) & between(c, d, a) | (o4 == 0) & between(c, d, b)


def grow(on, radius, concavity):
    """Bouche les creux : tous si concavity est nul, sinon ceux plus étroits que deux fois radius"""
    if concavity <= .001:
        y, x = np.nonzero(on)
        H = hull(np.stack((x, y), 1).astype(float))
        if len(H) > 2:
            Y, X = np.indices(on.shape)
            full = np.ones(on.shape, bool)
            for a, b in zip(H, np.roll(H, -1, 0)):
                full &= (b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0]) >= -1e-9
            on = on | full
    elif radius >= .5:
        out = far(on, radius + 2).astype(float) > radius
        on = on | (far(out, radius + 2).astype(float) > radius + .5)
    return on


def trace(alpha, detail=.5, concavity=.5, uniform=.5, seuil=.5, marge=0.0):
    """alpha : hauteur × largeur, de haut en bas, 0 à 1 → contours [points], en pixels de l'image. Réglages de 0 à 1.
    detail : écart toléré ; concavity : suivre les creux ; seuil : transparence du bord ; marge : 1 = un quart du plus grand côté"""
    H, W = alpha.shape
    k = max(1, math.ceil(max(W, H) / 1024))             # travail sur 1024 cases au plus, la plus opaque de chaque case
    a = np.maximum.reduceat(np.maximum.reduceat(alpha.astype(np.float32), np.arange(0, H, k), 0), np.arange(0, W, k), 1)
    on = a >= np.float32(min(.999, max(.002, seuil)))
    if not on.any():
        return []
    ys, xs = np.flatnonzero(on.any(1)), np.flatnonzero(on.any(0))
    x0, x1, y0, y1 = int(xs[0]), int(xs[-1]), int(ys[0]), int(ys[-1])
    dim = max(x1 - x0 + 1, y1 - y0 + 1)
    radius, pad = dim * .5 * (1 - min(1.0, max(0.0, concavity))) ** 3, marge * dim * .25
    p = pad * k
    box = np.array([(x0 * k - p, y0 * k - p), (min(W, (x1 + 1) * k) + p, y0 * k - p), (min(W, (x1 + 1) * k) + p, min(H, (y1 + 1) * k) + p), (x0 * k - p, min(H, (y1 + 1) * k) + p)], float)
    on = on[y0:y1 + 1, x0:x1 + 1]
    if on.all() and dim > 4:                            # image pleine : ses quatre coins, exactement
        return [box]
    room = math.ceil(radius + pad) + 4
    on = grow(np.pad(on, room), radius, concavity)
    s = np.where(on, np.float32(.5) - far(~on, 4), far(on, pad + 4) - np.float32(.5))
    raw = isolines(s, pad + 1)                          # un pixel de marge : le bord lissé de l'image reste entier
    big = max((area(L) for L in raw), default=0)
    raw = [resample(L) for L in raw if area(L) >= max(12.0, big * .004)]
    eps = max(.35, dim * .1 * .01 ** min(1.0, max(0.0, detail)))
    for _ in range(9):
        out = []
        for C in raw:
            ids = pick(C, eps, uniform)
            ids = ids if len(ids) > 2 else pick(C, eps / 4, 0)
            if len(ids) > 2:
                out.append((wrap(C, ids) - room + (x0, y0) + .5) * k)
        if out and simple(out):
            return out
        eps /= 2
    return [box]
