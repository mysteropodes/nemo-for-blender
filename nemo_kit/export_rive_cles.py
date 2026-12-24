"""Les clés de l'export Rive, sans rien de Blender : une courbe de Blender devient des clés de Rive, un réglage relevé image par image aussi, avec le moins de clés possible.
Une clé : [image, valeur, façon d'aller à la suivante, courbe]. Façon : « hold », « linear » ou « cubicValue » ; courbe : (x1, y1, x2, y2), x en part du trajet, y dans l'unité de la valeur."""
import math
import numpy as np

HOLD, LINE, CURVE = "hold", "linear", "cubicValue"
_U = np.linspace(0, 1, 25)
_X = (0.0, .06, .15, 1 / 3, .5, .7)                     # départs essayés pour les poignées ; l'arrivée est leur miroir


# ---------------------------------------------------------------- une courbe entre deux clés
def bez(a, b, c, d, t):
    u = 1 - t
    return u * u * u * a + 3 * u * u * t * b + 3 * u * t * t * c + t * t * t * d


def solve(x1, x2, x):
    """À quel endroit t de la courbe est-on quand la part de temps vaut x"""
    x = np.asarray(x, float)
    lo, hi = np.zeros_like(x), np.ones_like(x)
    for _ in range(40):
        t = (lo + hi) / 2
        less = bez(0, x1, x2, 1, t) < x
        lo, hi = np.where(less, t, lo), np.where(less, hi, t)
    return (lo + hi) / 2


def read(K, f):
    """Ce que valent des clés à l'image f, comme Rive les lit"""
    if f <= K[0][0]:
        return K[0][1]
    for a, b in zip(K, K[1:]):
        if f < b[0]:
            x = (f - a[0]) / (b[0] - a[0])
            if a[2] == HOLD:
                return a[1]
            if a[2] == LINE:
                return a[1] + (b[1] - a[1]) * x
            x1, y1, x2, y2 = a[3]
            return float(bez(a[1], y1, y2, b[1], solve(x1, x2, x)))
    return K[-1][1]


_T = {}


def _spots(x):
    """Les endroits t de chaque paire de poignées essayée, pour ces parts de temps"""
    k = tuple(np.round(x, 6))
    if k not in _T:
        if len(_T) > 400:
            _T.clear()
        _T[k] = [(p, 1 - q, solve(p, 1 - q, x)) for p in _X for q in _X]
    return _T[k]


def fits(x, V, tol, fine=True):
    """Une courbe par colonne de V, relevées aux parts de temps x (la première à 0, la dernière à 1), avec les mêmes instants de poignées → écart le plus grand, x1, hauteurs y1, x2, hauteurs y2"""
    def test(x1, x2, t=None):
        t = solve(x1, x2, x) if t is None else t
        u = 1 - t
        A, B, R = 3 * u * u * t, 3 * u * t * t, V - np.outer(u ** 3, V[0]) - np.outer(t ** 3, V[-1])
        aa, ab, bb = A @ A, A @ B, B @ B
        d = aa * bb - ab * ab
        if d < 1e-12:
            y1, y2 = V[0] + (V[-1] - V[0]) / 3, V[0] + (V[-1] - V[0]) * 2 / 3
        else:
            y1, y2 = ((A @ R) * bb - (B @ R) * ab) / d, ((B @ R) * aa - (A @ R) * ab) / d
        return float(np.abs(np.outer(A, y1) + np.outer(B, y2) - R).max()), x1, y1, x2, y2
    best = min((test(*q) for q in _spots(x)), key=lambda q: q[0]) if fine else test(1 / 3, 2 / 3, x)
    step, wide = .1, float(np.ptp(V, 0).max()) * .05
    while fine and tol < best[0] < max(40 * tol, wide) and step > .004:      # au plus près : on cherche autour du meilleur essai
        near_ = [test(p, q) for p, q in ((best[1] + i * step, best[3] + j * step) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j) if 0 <= p <= 1 and 0 <= q <= 1]
        b = min(near_, key=lambda q: q[0])
        best, step = (b, step) if b[0] < best[0] * .98 else (best, step / 2)
    return best


def fit(x, v, fine=True, tol=0.0):
    """La même chose pour une seule suite de valeurs → (x1, y1, x2, y2), écart le plus grand"""
    e, x1, y1, x2, y2 = fits(np.asarray(x, float), np.asarray(v, float)[:, None], tol or np.ptp(v) * .002 + 1e-9, fine)
    return (x1, float(y1[0]), x2, float(y2[0])), e


# ---------------------------------------------------------------- une courbe de Blender
def cut(P, x):
    """Coupe une courbe [(x, y) × 4] à l'instant x → les deux morceaux"""
    lo, hi = 0.0, 1.0
    for _ in range(50):
        t = (lo + hi) / 2
        lo, hi = (t, hi) if bez(*(p[0] for p in P), t) < x else (lo, t)
    m = lambda p, q: (p[0] + (q[0] - p[0]) * lo, p[1] + (q[1] - p[1]) * lo)
    a, b, c = m(P[0], P[1]), m(P[1], P[2]), m(P[2], P[3])
    d, e = m(a, b), m(b, c)
    z = m(d, e)
    return (P[0], a, d, z), (z, e, c, P[3])


def _step(P):
    """Un segment [(x, y) × 4] → la courbe de Rive"""
    a, w = P[0][0], max(P[3][0] - P[0][0], 1e-9)
    if abs(P[1][1] - P[0][1]) + abs(P[2][1] - P[3][1]) + abs(P[3][1] - P[0][1]) < 1e-9:
        return HOLD, None
    return CURVE, (min(max((P[1][0] - a) / w, 0), 1), P[1][1], min(max((P[2][0] - a) / w, 0), 1), P[2][1])


def plain(fc):
    """Cette courbe se dit-elle avec des clés seules ? Sinon, il faut la relever"""
    K = fc.keyframe_points
    return bool(len(K)) and not fc.mute and all(m.mute for m in fc.modifiers) and fc.extrapolation == "CONSTANT" and all(k.interpolation in ("CONSTANT", "LINEAR", "BEZIER") for k in K[:-1])


def from_curve(fc, start):
    """Une courbe faite de clés simples → les mêmes clés, comptées depuis l'image start"""
    out, K = [], sorted(fc.keyframe_points, key=lambda k: k.co.x)
    for a, b in zip(K, K[1:]):
        p, q = tuple(a.co), tuple(b.co)
        w = q[0] - p[0]
        if w < 1e-6 or q[0] <= start:
            continue
        if a.interpolation == "CONSTANT":
            out.append([max(p[0] - start, 0.0), p[1], HOLD, None])
            continue
        if a.interpolation == "LINEAR":
            if p[0] < start:
                p = start, p[1] + (q[1] - p[1]) * (start - p[0]) / w
            out.append([p[0] - start, p[1], LINE if abs(p[1] - q[1]) > 1e-9 else HOLD, None])
            continue
        h, g = (a.handle_right.x - p[0], a.handle_right.y - p[1]), (b.handle_left.x - q[0], b.handle_left.y - q[1])
        h, g = ((u[0] * k, u[1] * k) for u in (h, g) for k in [min(1.0, w / max(abs(u[0]), 1e-9))])      # Blender retient une poignée qui dépasse la clé voisine
        P = p, (p[0] + h[0], p[1] + h[1]), (q[0] + g[0], q[1] + g[1]), q
        if p[0] < start:
            P = cut(P, start)[1]
        out.append([P[0][0] - start, P[0][1], *_step(P)])
    last = K[-1]
    out.append([max(last.co.x - start, 0.0), last.co.y, HOLD, None])
    return out


# ---------------------------------------------------------------- des valeurs relevées
def _walk(F, must, good):
    """Découpe des relevés en morceaux qui se disent d'une seule courbe. good(i, j) → (courbe, None), ou (None, rang de l'endroit le plus loin)"""
    M, out = sorted({0, len(F) - 1, *(int(np.abs(F - f).argmin()) for f in must)}), []
    for pair in zip(M, M[1:]):
        todo = [pair]
        while todo:
            i, j = todo.pop()
            c, m = good(i, j)
            if c is None:
                m = min(max(m, i + 1), j - 1)
                todo += [(m, j), (i, m)]
            else:
                out.append((i, c))
    return out


def reduce_all(F, M, tol, must=(), most=400):
    """Plusieurs suites relevées ensemble (une colonne chacune) → autant de suites de clés, posées aux mêmes instants. must : images où une clé est posée de toute façon"""
    F, M = np.asarray(F, float), np.asarray(M, float)
    n = M.shape[1]

    def good(i, j):
        V = M[i:j + 1]
        x = (F[i:j + 1] - F[i]) / (F[j] - F[i])
        gap = np.abs(V[0] + (V[-1] - V[0]) * x[:, None] - V).max(1)
        if gap.max() <= tol or j - i < 2:
            return [(LINE, None)] * n, None
        if j - i <= most:
            e, x1, y1, x2, y2 = fits(x, V, tol, j - i > 3)
            if e <= tol:
                return [(CURVE, (x1, float(p), x2, float(q))) for p, q in zip(y1, y2)], None
        return None, i + int(gap.argmax())
    if len(F) < 2 or np.ptp(M, 0).max() <= tol * .5:
        return [[[float(F[0]), float(v), HOLD, None]] for v in M[0]]
    out = [[] for _ in range(n)]
    for i, C in _walk(F, must, good):
        for o, v, (way, c) in zip(out, M[i], C):
            o.append([float(F[i]), float(v), way, c])
    for o, v in zip(out, M[-1]):
        o.append([float(F[-1]), float(v), HOLD, None])
    return out


def reduce(F, V, tol, must=()):
    """Des valeurs relevées aux images F → des clés, à tol près"""
    K = reduce_all(F, np.asarray(V, float)[:, None], tol, must)[0]
    return [[f, v, HOLD if w == LINE and i + 1 < len(K) and abs(K[i + 1][1] - v) < tol * .1 else w, c] for i, (f, v, w, c) in enumerate(K)]


def tint(F, V, tol=.012):
    """Des couleurs d'écran relevées aux images F → des clés de couleur (voir colors)"""
    F, V = np.asarray(F, float), np.asarray(V, float)

    def good(i, j):
        W = V[i:j + 1]
        if np.ptp(W, 0).max() < .002:
            return (HOLD, None), None
        x, d = (F[i:j + 1] - F[i]) / (F[j] - F[i]), W[-1] - W[0]
        if j - i < 2:
            return (LINE, None), None
        if d @ d < 1e-6:
            return None, i + int(np.abs(W - W[0]).max(1).argmax())
        c, _e = fit(x, (W - W[0]) @ d / (d @ d), fine=j - i > 3)
        c = c[0], min(max(c[1], 0.0), 1.0), c[2], min(max(c[3], 0.0), 1.0)
        gap = np.abs(W[0] + bez(0, c[1], c[3], 1, solve(c[0], c[2], x))[:, None] * d - W).max(1)
        return (("cubic", c), None) if gap.max() <= tol else (None, i + int(gap.argmax()))
    if len(F) < 2 or np.ptp(V, 0).max() < .002:
        return [[float(F[0]), tuple(V[0]), HOLD, None]]
    return [[float(F[i]), tuple(V[i]), way, c] for i, (way, c) in _walk(F, (), good)] + [[float(F[-1]), tuple(V[-1]), HOLD, None]]


def steps(F, V):
    """Des états qui changent d'un coup : une clé tenue à chaque changement"""
    out = []
    for f, v in zip(F, V):
        if not out or out[-1][1] != v:
            out.append([float(f), v, HOLD, None])
    return out


# ---------------------------------------------------------------- transformer des clés
def scaled(K, k, add=0.0):
    """Les mêmes clés dans une autre unité"""
    return [[f, v * k + add, w, c and (c[0], c[1] * k + add, c[2], c[3] * k + add)] for f, v, w, c in K]


def through(K, g, tol):
    """Les mêmes instants, avec g(valeur) à la place de la valeur : la courbe est refaite entre les clés. Une clé de plus seulement si l'écart dépasserait tol"""
    out = []
    for a, b in zip(K, [*K[1:], None]):
        if b is None or a[2] == HOLD:
            out.append([a[0], g(a[1]), HOLD, None])
            continue
        todo = [(0.0, 1.0, 0)]
        while todo:
            lo, hi, deep = todo.pop()
            x = _U * (hi - lo) + lo
            v = np.array([g(read([a, b], a[0] + (b[0] - a[0]) * u)) if u < 1 else g(b[1]) for u in x])
            c, e = fit(_U, v)
            if e > tol and deep < 2 and (b[0] - a[0]) * (hi - lo) >= 4:
                m = round((a[0] + b[0]) / 2) if deep == 0 else a[0] + (b[0] - a[0]) * (lo + hi) / 2
                m = (m - a[0]) / (b[0] - a[0])
                todo += [(m, hi, deep + 1), (lo, m, deep + 1)]
                continue
            out.append([a[0] + (b[0] - a[0]) * lo, float(v[0]), CURVE, c])
    return out


def times(*L):
    """Tous les instants où une de ces suites de clés en a une"""
    return sorted({round(k[0], 4) for K in L for k in K})


def together(L, g, tols):
    """Plusieurs suites de clés lues ensemble → g(valeurs) donne plusieurs nombres : une suite de clés pour chacun, aux mêmes instants"""
    T, out = times(*L), [[] for _ in tols]
    at = lambda f: np.array(g([read(K, f) for K in L]), float)
    for f, h in zip(T, [*T[1:], None]):
        if h is None:
            for o, v in zip(out, at(f)):
                o.append([f, float(v), HOLD, None])
            continue
        todo = [(f, h, 0)]
        while todo:
            a, b, deep = todo.pop()
            V = np.array([at(a + (b - a) * min(u, 1 - 1e-7)) for u in _U])
            C = [fit(_U, v) for v in V.T]
            if deep < 3 and b - a >= 2 and any(e > t for (_c, e), t in zip(C, tols)):
                m = round((a + b) / 2)
                todo += [(m, b, deep + 1), (a, m, deep + 1)]
                continue
            for o, v, (c, _e) in zip(out, V.T, C):
                o.append([a, float(v[0]), CURVE if np.ptp(v) > 1e-7 else HOLD, c if np.ptp(v) > 1e-7 else None])
    return out


def still(K, tol=1e-6):
    """Des clés qui ne changent rien ? → la valeur, sinon None"""
    v = K[0][1]
    return v if all(abs(k[1] - v) <= tol and (k[3] is None or max(abs(k[3][1] - v), abs(k[3][3] - v)) <= tol) for k in K) else None


def colors(L, g, tol=.012):
    """Suites de clés lues ensemble → g(valeurs) donne une couleur d'écran : [[image, couleur, façon, vitesse (x1, y1, x2, y2) de 0 à 1]]. Rive mélange deux couleurs à l'écran, Blender en lumière : la vitesse absorbe l'écart"""
    T, out = times(*L), []
    at = lambda f: np.array(g([read(K, f) for K in L]), float)
    for f, h in zip(T, [*T[1:], None]):
        todo = [(f, h, 0)] if h is not None else []
        while todo:
            a, b, deep = todo.pop()
            V = np.array([at(a + (b - a) * min(u, 1 - 1e-7)) for u in _U])
            d = V[-1] - V[0]
            if np.ptp(V, 0).max() < .002:
                out.append([a, tuple(V[0]), HOLD, None])
                continue
            c, _e = fit(_U, (V - V[0]) @ d / (d @ d)) if d @ d > 1e-6 else ((1 / 3, 1 / 3, 2 / 3, 2 / 3), 0)
            p = bez(0, c[1], c[3], 1, solve(c[0], c[2], _U))
            if deep < 3 and b - a >= 2 and np.abs(V[0] + p[:, None] * d - V).max() > tol:
                m = round((a + b) / 2)
                todo += [(m, b, deep + 1), (a, m, deep + 1)]
                continue
            out.append([a, tuple(V[0]), "cubic", c])
        if h is None:
            out.append([f, tuple(at(f)), HOLD, None])
    return out


def turn(V):
    """Des angles sans saut d'un tour"""
    return np.unwrap(np.asarray(V, float)).tolist()


def near(a, b):
    """L'angle a, au tour près le plus proche de b"""
    return a + round((b - a) / math.tau) * math.tau
