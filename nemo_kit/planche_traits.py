"""Les vignettes de la planche : un petit dessin fait de traits et d'aplats, calculé sans carte graphique et sans toucher à la compo.
Chaque forme est comptée ligne par ligne : où l'on y entre, où l'on en sort. Rien de Blender ici."""
import numpy as np

FINE = 3                                                # pixels calculés pour un pixel montré : c'est ce qui lisse les bords
DARK, PAPER = (.17, .17, .19, 1), (.93, .92, .89, 1)       # les deux fonds de secours d'une vignette


def _count(rows, cols, step, n):
    """Combien de fois chaque pixel est couvert, d'après les entrées et les sorties"""
    ok = (rows >= 0) & (rows < n)
    at = rows[ok] * (n + 1) + np.clip(cols[ok], 0, n)
    return np.bincount(at, step[ok] if len(step) else None, n * (n + 1)).reshape(n, n + 1).cumsum(1)[:, :n]


def inside(loops, n):
    """Pixels à l'intérieur de ces contours, trous compris"""
    A = np.concatenate([np.asarray(q, float) for q in loops])
    B = np.concatenate([np.roll(np.asarray(q, float), -1, 0) for q in loops])
    lo, hi = np.minimum(A[:, 1], B[:, 1]), np.maximum(A[:, 1], B[:, 1])
    r0, r1 = (np.clip(np.ceil(v - .5), 0, n).astype(int) for v in (lo, hi))
    k = r1 - r0
    i = np.repeat(np.arange(len(A)), k)
    if not len(i):
        return np.zeros((n, n), bool)
    row = np.arange(len(i)) - np.repeat(np.cumsum(k) - k, k) + r0[i]
    x = A[i, 0] + (row + .5 - A[i, 1]) * (B[i, 0] - A[i, 0]) / (B[i, 1] - A[i, 1])
    return _count(row, np.ceil(x - .5).astype(int), np.ones(len(i)), n) % 2 > .5


def along(P, R, closed, n):
    """Pixels sous un trait : un disque tous les demi-pixels"""
    P, R = np.asarray(P, float), np.maximum(np.asarray(R, float), .5 * FINE)
    if closed and len(P) > 1:
        P, R = np.r_[P, P[:1]], np.r_[R, R[:1]]
    if len(P) > 1:
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        t = np.linspace(0, d[-1], min(int(d[-1] * 1.4) + 2, 4000))
        P, R = np.c_[np.interp(t, d, P[:, 0]), np.interp(t, d, P[:, 1])], np.interp(t, d, R)
    off = np.arange(-int(np.ceil(R.max())) - 1, int(np.ceil(R.max())) + 2)
    row = np.floor(P[:, 1])[:, None] + off[None]
    h = R[:, None] ** 2 - (row + .5 - P[:, 1:2]) ** 2
    on = h > 0
    w = np.sqrt(h[on])
    x, row = np.repeat(P[:, :1], len(off), 1)[on], row[on].astype(int)
    return _count(np.r_[row, row], np.r_[np.ceil(x - w - .5), np.ceil(x + w - .5)].astype(int), np.r_[np.ones(len(x)), -np.ones(len(x))], n) > .5


def picture(shapes, box, size, ground=(0, 0, 0, 0)):
    """Image carrée, ligne du bas d'abord. ground : une couleur, ou une image déjà peinte. shapes : ("FILL", contours, couleur) ou ("LINE", points, rayons, fermé ?, couleur), dans l'ordre où elles se couvrent ; box : (gauche, bas, côté)"""
    n, k = size * FINE, size * FINE / box[2]
    out = np.array(ground, np.float32) if np.ndim(ground) == 3 else np.tile(np.asarray(ground, np.float32), (size, size, 1))
    put = lambda P: (np.asarray(P, float)[:, :2] - box[:2]) * k
    for s in shapes:
        m = inside([put(q) for q in s[1]], n) if s[0] == "FILL" else along(put(s[1]), np.asarray(s[2]) * k, s[3], n)
        a = m.reshape(size, FINE, size, FINE).mean((1, 3))[..., None] * s[-1][3]
        under = out[..., 3:] * (1 - a)
        full = a + under
        out[..., :3] = (np.asarray(s[-1][:3]) * a + out[..., :3] * under) / np.maximum(full, 1e-6)
        out[..., 3:] = full
    return out


def ground(back, drawings):
    """Le fond des vignettes : celui de la compo ; si les traits s'y perdent, un papier clair ou foncé"""
    light = lambda c: .3 * c[0] + .59 * c[1] + .11 * c[2]
    T = [light(s[-1]) for S in drawings for s in S if s[0] == "LINE"] or [light(s[-1]) for S in drawings for s in S]
    back = max(.17, back[0]), max(.17, back[1]), max(.19, back[2]), 1       # jamais plus foncé que le volet
    ink = float(np.median(T)) if T else 1.0
    if abs(ink - light(back)) > .3:
        return tuple(round(float(v), 3) for v in back)
    return PAPER if ink < .5 else DARK


def frame(points, margin=.08):
    """Le carré qui contient tous ces points : le même pour toute la planche, pour que les dessins se comparent"""
    P = [np.asarray(p, float)[:, :2] for p in points if len(p)]
    if not P:
        return 0.0, 0.0, 1.0
    lo, hi = np.min([p.min(0) for p in P], 0), np.max([p.max(0) for p in P], 0)
    side = max(float((hi - lo).max()), 1e-3) * (1 + 2 * margin)
    mid = (lo + hi) / 2
    return round(float(mid[0] - side / 2), 3), round(float(mid[1] - side / 2), 3), round(side, 3)
