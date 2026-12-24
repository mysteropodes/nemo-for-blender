"""Les points d'une courbe de rythme : ajouter, déplacer, retirer, adoucir. Rien de Blender ici : ease_strip.py la montre et lui passe les gestes.
Un point = [x, y, poignée gauche x, y, poignée droite x, y, sorte du segment qui suit], de 0 à 1 dans l'intervalle : la forme que tween.py garde et que Kease connaît."""
import math
import numpy as np

LOW, HIGH, GAP = -1.0, 2.0, .002                       # jusqu'où un point peut dépasser ; écart minimal entre deux points, en part de l'intervalle


def from_four(c):
    x1, y1, x2, y2 = c
    return [[0.0, 0.0, 0.0, 0.0, x1, y1, "BEZIER"], [1.0, 1.0, x2, y2, 1.0, 1.0, "BEZIER"]]


def from_pace(a, b):
    """L'allure d'un intervalle enchaîné (vitesse au départ, à l'arrivée), écrite en courbe ordinaire : la même au nombre près"""
    return from_four((1 / 3, a / 3, 2 / 3, 1 - b / 3))


def points(curve, pts=None):
    return [list(p) for p in pts] if pts else from_four(curve)


def pack(P):
    """→ réglages de l'intervalle : quatre nombres quand deux points suffisent, sinon la liste des points"""
    if len(P) == 2 and P[0][6] == "BEZIER":
        c = tuple(round(float(v), 4) for v in (*P[0][4:6], *P[1][2:4]))
        return {"curve": c if any(c) else (.0001, 0.0, 0.0, 0.0), "pts": None}       # quatre zéros voudraient dire « pas de réglage »
    if len(P) == 2 and P[0][6] == "LINEAR":
        return {"curve": (0.0, 0.0, 1.0, 1.0), "pts": None}
    return {"pts": tuple((*(round(float(v), 5) for v in p[:6]), p[6]) for p in P)}


def segment(a, b):
    """Les quatre points de contrôle d'un morceau, poignées raccourcies comme le fait le calcul"""
    d = b[0] - a[0]
    if a[6] == "LINEAR":
        return a[:2], a[:2], b[:2], b[:2]
    u, v = (min(1.0, d / max(abs(h), 1e-9)) for h in (a[4] - a[0], b[2] - b[0]))
    return a[:2], [a[0] + (a[4] - a[0]) * u, a[1] + (a[5] - a[1]) * u], [b[0] + (b[2] - b[0]) * v, b[1] + (b[3] - b[1]) * v], b[:2]


def mix(p, q, t):
    return [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]


def cut(c, t):
    """Coupe un morceau en deux sans le changer"""
    a, b, d = mix(c[0], c[1], t), mix(c[1], c[2], t), mix(c[2], c[3], t)
    e, f = mix(a, b, t), mix(b, d, t)
    return a, e, mix(e, f, t), f, d


def when(c, x):
    """À quel moment du morceau passe-t-on en x"""
    lo, hi = 0.0, 1.0
    for _k in range(50):
        t = (lo + hi) / 2
        lo, hi = (t, hi) if cut(c, t)[2][0] < x else (lo, t)
    return (lo + hi) / 2


def heights(c, X):
    """Les valeurs d'un morceau aux temps X, rangés"""
    p, q, r, s = c
    L = [tuple(p[k] * (1 - t) ** 3 + 3 * q[k] * (1 - t) ** 2 * t + 3 * r[k] * (1 - t) * t * t + s[k] * t ** 3 for k in (0, 1)) for t in (i / 60 for i in range(61))]
    out, i = [], 0
    for x in X:
        while i < 59 and L[i + 1][0] < x:
            i += 1
        (a, u), (b, v) = L[i], L[i + 1]
        out.append(u + (v - u) * min(1, max(0, (x - a) / max(b - a, 1e-9))))
    return out


def settle(a, b, c):
    """Règle les poignées entre a et b pour retrouver le morceau c. Une poignée ne dépasse jamais le point voisin : quand il le faudrait, au plus près"""
    d = b[0] - a[0]
    a[4:6], b[2:4] = c[1], c[2]
    if c[1][0] <= b[0] + 1e-9 and c[2][0] >= a[0] - 1e-9:
        return
    X = [a[0] + d * i / 24 for i in range(1, 24)]
    aim = heights(c, X)
    put = lambda u, v: ([a[k] + (c[1][k] - a[k]) * u for k in (0, 1)], [b[k] + (c[2][k] - b[k]) * v for k in (0, 1)])
    top = [min(2.5, d / max(abs(h), 1e-9)) for h in (c[1][0] - a[0], c[2][0] - b[0])]
    miss = lambda u, v: sum((p - q) ** 2 for p, q in zip(aim, heights((a[:2], *put(u, v), b[:2]), X)))
    at, step = [min(1, top[0]), min(1, top[1])], .25
    best = miss(*at)
    while step > .004:
        near = [(min(top[0], max(.01, at[0] + i * step)), min(top[1], max(.01, at[1] + j * step))) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        m, q = min((miss(*n), n) for n in near)
        if m < best - 1e-12:
            best, at = m, list(q)
        else:
            step /= 2
    a[4:6], b[2:4] = put(*at)


def split(P, x):
    """Ajoute un point sur la courbe, sans la déformer → (points, rang du nouveau)"""
    P = [list(p) for p in P]
    i = next((i for i in range(len(P) - 1) if x < P[i + 1][0]), len(P) - 2)
    a, b = P[i], P[i + 1]
    x = min(max(x, a[0] + GAP), b[0] - GAP) if b[0] - a[0] > 2 * GAP else (a[0] + b[0]) / 2
    if a[6] in ("LINEAR", "CONSTANT"):
        y = a[1] + ((b[1] - a[1]) * (x - a[0]) / max(b[0] - a[0], 1e-9) if a[6] == "LINEAR" else 0)
        P.insert(i + 1, [x, y, x, y, x, y, a[6]])
        return P, i + 1
    c = segment(a, b)
    left, l, m, r, right = cut(c, when(c, x))
    n = [*m, *l, *r, a[6]]
    settle(a, n, (a[:2], left, l, m))
    settle(n, b, (m, r, right, b[:2]))
    P.insert(i + 1, n)
    return P, i + 1


def remove(P, idx):
    """Retire des points ; les poignées des voisins reprennent leur longueur : un point ajouté puis retiré rend la courbe d'avant"""
    P = [list(p) for p in P]
    for i in sorted(idx, reverse=True):
        if not 0 < i < len(P) - 1:
            continue
        a, p, b = P[i - 1:i + 2]
        if a[6] == p[6] == "BEZIER":
            l, r = math.dist(p[:2], p[2:4]), math.dist(p[:2], p[4:6])
            t = l / (l + r) if l > 1e-6 and r > 1e-6 else (p[0] - a[0]) / max(b[0] - a[0], 1e-9)
            t = min(max(t, .05), .95)
            c, d = segment(a, p), segment(p, b)
            for q, k, h, room in ((a, 4, c[1], b[0] - a[0]), (b, 2, d[2], b[0] - a[0])):
                f = 1 / t if q is a else 1 / (1 - t)
                f = min(f, room / max(abs(h[0] - q[0]), 1e-9))
                q[k:k + 2] = q[0] + (h[0] - q[0]) * f, min(max(q[1] + (h[1] - q[1]) * f, LOW), HIGH)
        elif p[6] == "BEZIER":
            a[6] = a[6] if a[6] == "CONSTANT" else "BEZIER"
        del P[i]
    return P


def move(P, idx, dx, dy):
    """Déplace ensemble des points du milieu, avec leurs poignées, sans dépasser leurs voisins"""
    P = [list(p) for p in P]
    mine = {i for i in idx if 0 < i < len(P) - 1}
    lo = max((P[i - 1][0] + GAP - P[i][0] for i in mine if i - 1 not in mine), default=0)
    hi = min((P[i + 1][0] - GAP - P[i][0] for i in mine if i + 1 not in mine), default=0)
    dx = min(max(dx, lo), hi) if lo <= hi else 0
    for i in mine:
        p = P[i]
        y = min(max(p[1] + dy, LOW), HIGH) - p[1]
        for k in (0, 2, 4):
            p[k], p[k + 1] = p[k] + dx, p[k + 1] + y
    return P


def smooth(p, wide=1.0, high=1.0):
    """Les deux poignées de ce point sont-elles dans le même alignement ?"""
    a, b = ((p[0] - p[2]) * wide, (p[1] - p[3]) * high), ((p[4] - p[0]) * wide, (p[5] - p[1]) * high)
    n = math.hypot(*a) * math.hypot(*b)
    return n > 1e-9 and (a[0] * b[1] - a[1] * b[0]) / n < .02 and (a[1] * b[0] - a[0] * b[1]) / n < .02 and a[0] * b[0] + a[1] * b[1] > 0


def pull(P, i, side, x, y, both=True, wide=1.0, high=1.0):
    """Amène une poignée (−1 gauche, 1 droite) en (x, y). both : celle d'en face reste dans l'alignement. wide, high : taille de l'intervalle à l'écran"""
    P = [list(p) for p in P]
    if not 0 <= i + side < len(P):
        return P
    p, o = P[i], P[i + side]
    s = p if side > 0 else o                            # le segment touché devient courbe
    if s[6] != "BEZIER":
        s[6] = "BEZIER"
    was = both and 0 < i < len(P) - 1 and smooth(p, wide, high)
    x = min(max(x, min(p[0], o[0])), max(p[0], o[0]))
    k, j = (4, 2) if side > 0 else (2, 4)
    p[k:k + 2] = x, min(max(y, LOW), HIGH)
    if was:
        vx, vy = (p[k] - p[0]) * wide, (p[k + 1] - p[1]) * high
        n, m = math.hypot(vx, vy), math.hypot((p[j] - p[0]) * wide, (p[j + 1] - p[1]) * high)
        if n > 1e-6:
            q = P[i - side]
            f = m / n
            if abs(vx) > 1e-9:                          # elle ne sort pas de son segment
                f = min(f, abs(q[0] - p[0]) * wide / abs(vx))
            p[j:j + 2] = p[0] - vx * f / wide, min(max(p[1] - vy * f / high, LOW), HIGH)
    return P


def soften(P, i):
    """Point lisse : poignées à un tiers des voisins, dans la direction qui les relie"""
    P = [list(p) for p in P]
    if not 0 < i < len(P) - 1:
        return P
    a, p, b = P[i - 1:i + 2]
    k = (b[1] - a[1]) / max(b[0] - a[0], 1e-9)
    if (p[1] - a[1]) * (b[1] - p[1]) <= 0:              # un sommet ou un creux : à plat, pour ne pas le dépasser
        k = 0.0
    l, r = (p[0] - a[0]) / 3, (b[0] - p[0]) / 3
    p[2:6] = p[0] - l, p[1] - k * l, p[0] + r, p[1] + k * r
    for q in (a, p):
        if q[6] != "BEZIER":
            q[6] = "BEZIER"
    return P


def corner(P, i):
    """Point d'angle : sans poignées"""
    P = [list(p) for p in P]
    if 0 < i < len(P) - 1:
        P[i][2:6] = P[i][:2] * 2
    return P


def thin(L, tol):
    """Retire les points qui ne changent rien à la ligne : (x, y) en pixels"""
    if len(L) < 3:
        return L
    keep, todo = {0, len(L) - 1}, [(0, len(L) - 1)]
    while todo:
        a, b = todo.pop()
        (x0, y0), (x1, y1) = L[a], L[b]
        n = math.hypot(x1 - x0, y1 - y0) or 1e-9
        far, at = max(((abs((x1 - x0) * (y0 - L[i][1]) - (x0 - L[i][0]) * (y1 - y0)) / n, i) for i in range(a + 1, b)), default=(0, 0))
        if far > tol:
            keep.add(at)
            todo += [(a, at), (at, b)]
    return [L[i] for i in sorted(keep)]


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
