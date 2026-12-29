"""Le lasso, côté calcul : qui est dedans, et où couper. Une ligne se coupe là où elle passe le bord ; un aplat se partage exactement le long du bord, trous compris.
Un point d'une ligne se dit par son rang à virgule : 3,25 est au quart du chemin entre les points 3 et 4."""
import numpy as np
from mathutils.geometry import delaunay_2d_cdt

COURT = 1e-6


def allege(P, tol):
    """Le même tracé avec moins de points : aucun ne s'écarte de plus de tol"""
    P = np.asarray(P, float)
    if len(P) < 4:
        return P
    garde, todo = {0, len(P) - 1}, [(0, len(P) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d, p = P[b] - P[a], P[a + 1:b] - P[a]
        L = np.linalg.norm(d)
        h = np.abs(p[:, 0] * d[1] - p[:, 1] * d[0]) / L if L > 1e-12 else np.linalg.norm(p, axis=1)
        k = int(np.argmax(h))
        if h[k] > tol:
            garde.add(a + 1 + k)
            todo += [(a, a + 1 + k), (a + 1 + k, b)]
    return P[sorted(garde)]


def _tours(P, Z):
    """(tours du contour Z autour de chaque point, passages d'une ligne partie du point). Chaque bord ne regarde que les points à sa hauteur"""
    A, B, n = Z, np.roll(Z, -1, 0), len(P)
    ordre = np.argsort(P[:, 1], kind="stable")
    X, Y = P[ordre, 0], P[ordre, 1]
    bas, haut = (np.searchsorted(Y, f(A[:, 1], B[:, 1]), "left") for f in (np.minimum, np.maximum))
    combien, monte = haut - bas, B[:, 1] > A[:, 1]
    tours, passe = np.zeros(n, int), np.zeros(n, int)
    lots = np.cumsum(combien) // 2_000_000
    for lot in np.unique(lots[combien > 0]):
        e = np.flatnonzero((lots == lot) & (combien > 0))
        c = combien[e]
        bord, p = np.repeat(e, c), np.arange(c.sum()) - np.repeat(np.cumsum(c) - c, c) + np.repeat(bas[e], c)
        a, b = A[bord], B[bord]
        droite = a[:, 0] + (Y[p] - a[:, 1]) / (b[:, 1] - a[:, 1]) * (b[:, 0] - a[:, 0]) > X[p]
        p, sens = p[droite], np.where(monte[bord[droite]], 1, -1)
        np.add.at(tours, p, sens)
        np.add.at(passe, p, 1)
    out = np.zeros((2, n), int)
    out[:, ordre] = tours, passe
    return out[0], out[1]


def dans(P, zones):
    """Ces points sont-ils dans l'une des zones ? Une boucle du lasso qui se recoupe compte en entier"""
    P = np.asarray(P, float).reshape(-1, 2)
    out = np.zeros(len(P), bool)
    for Z in zones:
        lo, hi = Z.min(0), Z.max(0)
        i = np.flatnonzero(((P >= lo) & (P <= hi)).all(1))
        out[i] |= _tours(P[i], Z)[0] != 0
    return out


def dans_aplat(P, contours):
    """Ces points sont-ils peints ? Un contour dans un contour est un trou"""
    n = np.zeros(len(P), int)
    for C in contours:
        n += _tours(P, C)[1]
    return n % 2 == 1


def _passages(P, ferme, zones):
    """Les rangs à virgule où la ligne passe un bord"""
    A, B = (P, np.roll(P, -1, 0)) if ferme else (P[:-1], P[1:])
    out = []
    for Z in zones:
        lo, hi = Z.min(0), Z.max(0)
        rang = np.flatnonzero(((np.maximum(A, B) >= lo) & (np.minimum(A, B) <= hi)).all(1))
        C, d = Z, np.roll(Z, -1, 0) - Z
        for k in range(0, len(rang), 1024):
            i = rang[k:k + 1024]
            a, r = A[i][:, None], (B[i] - A[i])[:, None]
            den = r[..., 0] * d[:, 1] - r[..., 1] * d[:, 0]
            w = C - a
            with np.errstate(divide="ignore", invalid="ignore"):
                t, u = (w[..., 0] * d[:, 1] - w[..., 1] * d[:, 0]) / den, (w[..., 0] * r[..., 1] - w[..., 1] * r[..., 0]) / den
            s, e = np.nonzero((np.abs(den) > 1e-18) & (t >= 0) & (t <= 1) & (u >= 0) & (u < 1))
            out.append(i[s] + t[s, e])
    return np.unique(np.concatenate(out)) if out else np.zeros(0)


def a_la_place(v, u, n):
    """Ce que vaut un réglage de point (une rangée par point) aux rangs à virgule u. n : nombre de points, pour repasser au départ d'une ligne fermée"""
    i = np.floor(u).astype(int)
    t = (u - i)[:, None]
    a, b = v[i % n], v[(i + 1) % n]
    if v.dtype.kind != "f":
        return np.where(t < .5, a, b)
    return (a * (1 - t) + b * t).astype(v.dtype)


def coupe_ligne(P, ferme, zones, court=0.0):
    """[(dedans ?, rangs à virgule)] dans l'ordre de la ligne ; rangs None : la ligne est entière. Un bout plus court que « court » reste avec son voisin"""
    P, n = np.asarray(P, float), len(P)
    if n < 2:
        return [(bool(dans(P, zones)[0]), None)]
    fin = n if ferme else n - 1
    u = _passages(P, ferme, zones)
    bornes = np.unique(np.concatenate([[0.0], u, [fin]]))
    bornes = bornes[np.r_[True, np.diff(bornes) > COURT]]
    if len(bornes) < 2:
        return [(bool(dans(P[:1], zones)[0]), None)]
    bornes[-1] = fin
    ou = lambda x: a_la_place(P, x, n) if ferme else np.stack([np.interp(x, np.arange(n), P[:, k]) for k in (0, 1)], 1)
    cote = dans(ou((bornes[:-1] + bornes[1:]) / 2), zones)
    X = ou(bornes)
    if court:                                           # un bord frôlé n'est pas une coupe
        petit = np.linalg.norm(np.diff(X, axis=0), axis=1) < court
        petit &= np.diff(bornes) < 1
        for k in np.flatnonzero(petit):
            cote[k] = cote[k - 1] if k else cote[min(1, len(cote) - 1)]
    if (cote == cote[0]).all():
        return [(bool(cote[0]), None)]
    coupes = np.flatnonzero(cote[1:] != cote[:-1]) + 1
    if ferme and cote[0] == cote[-1]:                   # le départ de la ligne fermée n'est pas une coupe
        a = bornes[coupes]
        morceaux = [(bool(cote[c]), a[k], a[k + 1] if k + 1 < len(a) else a[0] + n) for k, c in enumerate(coupes)]
    else:
        a = np.r_[0.0, bornes[coupes], fin]
        morceaux = [(bool(cote[c]), a[k], a[k + 1]) for k, c in enumerate(np.r_[0, coupes])]
    return [(d, _rangs(x, y)) for d, x, y in morceaux]


def _rangs(a, b):
    milieu = np.arange(np.floor(a) + 1, np.ceil(b))
    return np.concatenate([[a], milieu[(milieu > a + 1e-4) & (milieu < b - 1e-4)], [b]])


# ---------------------------------------------------------------- les aplats
def _bords(T, choisi):
    """Les contours des triangles choisis, îlot par îlot : [[contour (rangs de points), …], …]"""
    cote = {(int(t[k]), int(t[(k + 1) % 3])): (n, k) for n, t in enumerate(T) if choisi[n] for k in range(3)}
    chef = {n: n for n in np.flatnonzero(choisi).tolist()}

    def tete(n):
        while chef[n] != n:
            chef[n] = chef[chef[n]]
            n = chef[n]
        return n
    for (a, b), (n, _k) in cote.items():
        m = cote.get((b, a))
        if m:
            chef[tete(n)] = tete(m[0])
    libres, ilots = {e for e in cote if (e[1], e[0]) not in cote}, {}
    while libres:
        e = premier = min(libres)
        tour = []
        while True:
            libres.discard(e)
            tour.append(e[0])
            n, k = cote[e]
            while True:                                 # tourner autour du point d'arrivée, sans sortir de l'îlot
                k = (k + 1) % 3
                e = int(T[n][k]), int(T[n][(k + 1) % 3])
                if (e[1], e[0]) not in cote:
                    break
                n, k = cote[e[1], e[0]]
            if e == premier:
                break
        ilots.setdefault(tete(n), []).append(tour)
    return list(ilots.values())


def aire(C):
    x, y = C[:, 0], C[:, 1]
    return float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum()) / 2


def coupe_aplat(contours, zones, mini=0.0):
    """(îlots dedans, îlots dehors), chacun une liste de contours, trous compris ; un côté None : l'aplat est entier de l'autre. mini : plus petite aire gardée"""
    C = [np.asarray(c, float) for c in contours if len(c) > 2]
    if not C:
        return None, []
    P = np.concatenate(C)
    if all((Z.max(0) < P.min(0)).any() or (Z.min(0) > P.max(0)).any() for Z in zones):
        return None, []
    if not any(len(_passages(c, True, zones)) for c in C):
        tout = dans(P, zones)
        if tout.all():
            return [], None
        if not any(dans_aplat(Z[:1], C)[0] for Z in zones):
            return None, []
    o = P.mean(0)                                       # près de zéro, le calcul est plus fin
    L = [*C, *zones]
    V, k = np.concatenate(L) - o, float(np.abs(P - o).max()) or 1.0
    at = np.cumsum([0, *map(len, L)])
    E = [(int(a + i), int(a + (i + 1) % (b - a))) for a, b in zip(at, at[1:]) for i in range(b - a)]
    V2, _e, T, *_reste = delaunay_2d_cdt([tuple(v) for v in V / k], E, [], 0, 1e-7)
    if not T:
        return None, []
    V2, T = np.array([v[:] for v in V2], float) * k + o, np.array([t[:] for t in T], int)
    G = V2[T]
    tourne = (G[:, 1, 0] - G[:, 0, 0]) * (G[:, 2, 1] - G[:, 0, 1]) - (G[:, 1, 1] - G[:, 0, 1]) * (G[:, 2, 0] - G[:, 0, 0]) < 0
    T[tourne] = T[tourne][:, ::-1]
    mid = G.mean(1)
    peint, pris = dans_aplat(mid, C), dans(mid, zones)
    out = []
    for choix in (peint & pris, peint & ~pris):
        I = [[V2[t] for t in i] for i in _bords(T, choix)] if choix.any() else []
        out.append([i for i in I if sum(map(aire, i)) > mini])
    if not out[0]:
        return None, []
    return (out[0], out[1]) if out[1] else ([], None)


def trame(contours, pas, plus=6000):
    """Des points régulièrement posés dans un aplat, pour montrer qu'il est choisi"""
    C = [c for c in contours if len(c) > 2]
    if not C:
        return np.zeros((0, 2))
    A, B = np.concatenate(C), np.concatenate([np.roll(c, -1, 0) for c in C])
    lo, hi = A.min(0), A.max(0)
    pas = max(pas, float(np.prod(hi - lo)) ** .5 / plus ** .5, 1e-9)
    out = []
    for j in range(int(np.ceil(lo[1] / pas)), int(hi[1] / pas) + 1):
        y = j * pas + pas * 1e-4
        i = np.flatnonzero((A[:, 1] <= y) != (B[:, 1] <= y))
        X = np.sort(A[i, 0] + (y - A[i, 1]) / (B[i, 1] - A[i, 1]) * (B[i, 0] - A[i, 0]))
        for a, b in zip(X[::2], X[1::2]):
            q = (np.arange(np.ceil(a / pas - j % 2 / 2), np.floor(b / pas - j % 2 / 2) + 1) + j % 2 / 2) * pas
            out.append(np.c_[q, np.full(len(q), y)])
    return np.concatenate(out) if out else np.zeros((0, 2))


# ---------------------------------------------------------------- le cadre et ses gestes
def affine(a, t=(0, 0)):
    m = np.eye(3)
    m[:2, :2], m[:2, 2] = a, t
    return m


def va(M, P):
    return np.asarray(P, float)[..., :2] @ M[:2, :2].T + M[:2, 2]


def autour(a, c):
    """La même matrice 2 × 2, mais autour du point c"""
    c = np.asarray(c, float)
    return affine(a, c - np.asarray(a) @ c)


def tourner(angle, c):
    s, k = np.sin(angle), np.cos(angle)
    return autour([[k, -s], [s, k]], c)


def etirer(cadre, part, p, egal=False, centre=False):
    """Tirer la poignée part (-1, 0 ou 1 sur chaque axe) du cadre jusqu'au point p. cadre : ses quatre coins, à partir du bas à gauche"""
    o, X, Y = cadre[0], cadre[1] - cadre[0], cadre[3] - cadre[0]
    R = np.stack([X, Y], 1)
    if abs(np.linalg.det(R)) < 1e-12:
        return np.eye(3)
    q, part = np.linalg.solve(R, np.asarray(p, float) - o), np.array(part, float)
    fixe = np.array((.5, .5)) if centre else (1 - part) / 2
    bout = (1 + part) / 2 - fixe
    f = np.where(part != 0, (q - fixe) / np.where(bout == 0, 1, bout), 1.0)
    if egal:
        if (part != 0).all():
            long = np.linalg.norm(R, axis=0) * bout
            f[:] = float(((q - fixe) * np.linalg.norm(R, axis=0)) @ long / max(long @ long, 1e-12))
        else:
            f[:] = f[int(part[1] != 0)]
    f = np.where(np.abs(f) < .01, np.where(f < 0, -.01, .01), f)
    return autour(R @ np.diag(f) @ np.linalg.inv(R), o + R @ fixe)
