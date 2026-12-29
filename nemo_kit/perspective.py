"""Le décor en perspective, en nombres : une pièce, une rue ou un immeuble, posés sur des points de fuite. Tout se compte en pixels de la compo, (0, 0) en haut à gauche.
Des points de fuite on tire une caméra, et de la caméra trois directions : vers la gauche (0), vers le bas (1), vers la droite ou le fond (2). Le décor est une boîte dans ces trois directions."""
import copy
import math
import numpy as np

SOL, GAUCHE, DROITE, FOND, AVANT, PLAFOND = 1, 2, 3, 4, 5, 6      # écrits sur les traits : ces numéros ne changent jamais
PLAN = {SOL: (1, 1), GAUCHE: (0, 0), DROITE: (0, 1), FOND: (2, 1), AVANT: (2, 0), PLAFOND: (1, 0)}      # numéro → (direction, bas ou haut de la boîte)
SOL_Y = 1.6                                             # le sol sous l'œil, dans l'unité du décor
PRES, LOIN = .12, 260
BORD = 12                                               # à moins de tant de pixels, un trait commence sur l'arête
CROQUIS = {"ROOM": ("2", ((-1500, -40), (1900, -40), (0, 1100)), ((-6, -1.5, -6), (3.1, SOL_Y, 2.9)), (-190, 250), -330),
           "STREET": ("1", ((140, 40), (140, 40), (140, 40)), ((-3.2, -4, 2), (3.2, SOL_Y, 17)), None, None),
           "BUILD": ("3", ((-1900, 330), (1700, 330), (60, -3400)), ((2, -9, 2), (9, SOL_Y, 9)), (-150, 485), None)}


class Decor:
    """Tout ce qui fait un décor : sorte, nombre de fuites, leurs places, la profondeur (une seule fuite), la boîte, la hauteur de l'œil, la taille de la compo, et (une seule fuite) la plongée et le penché"""
    __slots__ = ("sorte", "n", "V", "f", "bas", "haut", "oeil", "w", "h", "pose")

    def __init__(self, sorte, n, V, f, bas, haut, oeil, w, h, pose=(0, 0)):
        self.sorte, self.n, self.f, self.oeil, self.w, self.h = sorte, int(n), float(f), float(oeil), w, h
        self.V, self.bas, self.haut = np.array(V, float), np.array(bas, float), np.array(haut, float)
        self.pose = np.array(pose, float)

    def copie(self):
        return copy.deepcopy(self)

    @property
    def u(self):
        """L'échelle du croquis : 1 pour une compo de 1920 × 1080"""
        return math.sqrt(self.w * self.h) / 1440

    @property
    def dehors(self):
        """On regarde un bâtiment du dehors : son coin avance vers nous"""
        return self.sorte == "BUILD" and self.n > 1

    def cote(self, k, haut):
        return (self.haut if haut else self.bas)[k]

    def attache(self):
        """Le point auquel tout tient : le coin du fond, le coin avant d'un bâtiment, ou le pied du mur du fond"""
        a, b = self.bas, self.haut
        return np.array(((a[0] + b[0]) / 2, b[1], b[2]) if self.n == 1 else (a[0], b[1], a[2]) if self.dehors else (b[0], b[1], b[2]))

    @property
    def metre(self):
        return self.haut[1] / self.oeil


def accorde(sorte, n):
    """Une rue n'a qu'une fuite, un immeuble en a au moins deux : la sorte qui va avec ce nombre"""
    return "STREET" if sorte == "BUILD" and n == "1" else "ROOM" if sorte == "STREET" and n != "1" else sorte


def croquis(sorte, w, h, n=None):
    """Le décor de départ. n : garder ce nombre de points de fuite"""
    q, V, (bas, haut), coin, toit = CROQUIS[sorte]
    n = q if n is None else n
    if n != q:
        y = 330 if sorte == "BUILD" else -40
        V = {"1": ((0, -40),) * 3, "2": ((-1500, y), (1900, y), (0, 1100)), "3": ((-1700, -160), (1700, -160), (60, 3000))}[n]
    D = Decor(sorte, n, V, 1250, bas, haut, 1.6, w, h)
    c = np.array((w, h)) / 2
    if n == "1":
        if sorte == "ROOM":
            D.bas, D.haut = np.array((-3.4, -1.3, 2.)), np.array((3.4, SOL_Y, 7.5))
        D.V, D.f = D.V * D.u + c, 1250 * D.u
        return D
    D.V = D.V * D.u + c
    p = touche(camera(D), np.array(coin) * D.u + c, 1, SOL_Y)
    pose_coin(D, p)
    if toit is not None:
        t = touche(camera(D), np.array((coin[0], toit)) * D.u + c, 0, p[0])
        D.bas[1] = t[1] if t is not None else D.bas[1]
    return D


def pose_coin(D, p):
    """Le coin d'attache va en p, les murs gardent leur longueur"""
    d = p - D.attache()
    for k in (0, 2):
        D.bas[k] += d[k]
        D.haut[k] += d[k]


# ---------------------------------------------------------------- la caméra
def norme(v):
    return v / np.linalg.norm(v)


def tourne(plongee, tour, penche, face=False):
    """Les trois directions vues par un œil qui regarde ainsi, en degrés. face : le mur du fond est en face (une seule fuite)"""
    p, t, r = (math.radians(q) for q in (plongee, tour, penche))
    A = np.array(((-math.sin(t), -math.sin(p) * math.cos(t), math.cos(p) * math.cos(t)), (0, math.cos(p), math.sin(p)), (math.cos(t), -math.sin(p) * math.sin(t), math.cos(p) * math.sin(t))))
    if face:
        A[:, 0] *= -1
    return np.c_[A[:, 0] * math.cos(r) - A[:, 1] * math.sin(r), A[:, 0] * math.sin(r) + A[:, 1] * math.cos(r), A[:, 2]]


def camera(D):
    """(centre, distance, les trois directions en lignes), ou rien si aucune caméra ne voit ces points de fuite"""
    a, b, c = D.V
    if D.n == 1:
        if not D.pose.any():
            return a, D.f, np.eye(3)
        A = tourne(D.pose[0], 90, D.pose[1], True)
        return a - D.f * A[2, :2] / A[2, 2], D.f, A
    d = b - a
    L = float(np.linalg.norm(d))
    if d[0] < 200 * D.u:
        return None
    d /= L
    bas = np.array((-d[1], d[0]))
    vers = lambda v, P, f: norme(np.array((v[0] - P[0], v[1] - P[1], f)))
    if D.n == 2:
        k = min(.88 * L, max(.12 * L, float((np.array((D.w, D.h)) / 2 - a) @ d)))
        P, f = a + d * k, math.sqrt(k * (L - k))
        return P, f, np.array((vers(a, P, f), (bas[0], bas[1], 0), vers(b, P, f)))
    k, h = float((c - a) @ d), float((c - a) @ bas)     # trois fuites : le centre est l'orthocentre de leur triangle
    if k < .05 * L or k > .95 * L or abs(h) < 300 * D.u:
        return None
    P = a + d * k + bas * (k * (L - k) / h)
    q = -float((a - P) @ (b - P))
    if q < (250 * D.u) ** 2:
        return None
    f = math.sqrt(q)
    return P, f, np.array((vers(a, P, f), vers(c, P, f) * (1 if h > 0 else -1), vers(b, P, f)))


def montre(C, X):
    """(places à l'écran, distances) de ces points du décor. Une distance sous PRES est derrière l'œil"""
    P, f, A = C
    q = np.atleast_2d(np.asarray(X, float)) @ A
    z = q[:, 2]
    return P + f * q[:, :2] / np.where(z > PRES, z, np.nan)[:, None], z


def lieu(C, x):
    """Un seul point, ou rien s'il est derrière l'œil"""
    s, z = montre(C, x)
    return s[0] if z[0] > PRES else None


def touches(C, S, k, v):
    """Où ces points de l'écran touchent le plan « direction k = v » ; nan s'ils ne le touchent pas"""
    P, f, A = C
    S = np.atleast_2d(np.asarray(S, float))
    d = np.c_[S - P, np.full(len(S), f)] @ A.T
    with np.errstate(divide="ignore", invalid="ignore"):
        t = v / d[:, k]
    t[~((t > 0) & np.isfinite(t))] = np.nan
    return d * t[:, None]


def touche(C, s, k, v):
    p = touches(C, s, k, v)[0]
    return None if np.isnan(p[0]) else p


def droite(C, a, b):
    """Le segment a-b vu à l'écran, coupé devant l'œil"""
    q = np.array((a, b), float) @ C[2]
    z = q[:, 2]
    if z.max() <= PRES:
        return None
    for i in (0, 1):
        if z[i] < PRES:
            q[i] = q[i] + (q[1 - i] - q[i]) * (PRES * 1.0001 - z[i]) / (z[1 - i] - z[i])
    return C[0] + C[1] * q[:, :2] / q[:, 2:]


def fuites(C):
    """Pour chaque direction : (vrai si elle a un point de fuite, ce point, ou sa direction à l'écran)"""
    P, f, A = C
    return [(True, P + f * a[:2] / a[2]) if abs(a[2]) > 1e-4 else (False, a[:2] / np.linalg.norm(a[:2])) for a in A]


# ---------------------------------------------------------------- les faces
def faces(D):
    """Les faces quadrillées"""
    return (SOL, GAUCHE, DROITE, FOND) if D.n == 1 else (SOL, GAUCHE, AVANT, *([PLAFOND] if D.bas[1] > 0 else [])) if D.dehors else (SOL, DROITE, FOND)


def face(D, C, s):
    """La face sous ce point de l'écran, ou 0"""
    return int(faces_sous(D, C, s)[0])


def faces_sous(D, C, S):
    """La face sous chacun de ces points"""
    S = np.atleast_2d(np.asarray(S, float))
    best, out = np.full(len(S), np.inf), np.zeros(len(S), int)
    for n in (*faces(D), *([PLAFOND] if D.sorte == "ROOM" and D.bas[1] < 0 else [])):
        k, haut = PLAN[n]
        X = touches(C, S, k, D.cote(k, haut))
        with np.errstate(invalid="ignore"):
            dans = np.all([(X[:, i] >= D.bas[i] - .01) & (X[:, i] <= D.haut[i] + .01) for i in range(3) if i != k], axis=0)
            z = np.where(dans, (X @ C[2])[:, 2], np.inf)
        z[np.isnan(z)] = np.inf
        out[z < best] = n
        best = np.minimum(best, z)
    return out


def autour(D, C, s):
    """Les faces à portée de main de ce point : une seule, ou celles qui se touchent là quand il est sur une arête"""
    t = np.linspace(0, 2 * math.pi, 9)[:-1, None]
    return set(faces_sous(D, C, np.r_[np.atleast_2d(s), s + BORD * D.u * np.c_[np.cos(t), np.sin(t)]]).tolist()) - {0} if face(D, C, s) else set()


def tenue(D, C, P):
    """La face d'un trait : celle où il commence. Commencé sur une arête, celle où il va"""
    n = face(D, C, P[0])
    F = autour(D, C, P[0])
    m = face(D, C, P[len(P) // 2] if len(P) > 2 else (P[0] + P[-1]) / 2) if len(F) > 1 else n
    return m if m in F else n


def axes(D, s):
    """[(direction à l'écran, laquelle des trois)] qu'un trait parti de s peut suivre : celles de la face où il commence, ou les trois ; sur une arête, celles de ses deux faces"""
    C = camera(D)
    if C is None:
        return []
    F = autour(D, C, s)
    out = []
    for k, (fuit, v) in enumerate(fuites(C)):
        d = v - s if fuit else v
        L = np.linalg.norm(d)
        if L > 1e-6 and (not F or any(PLAN[n][0] != k for n in F)):
            out.append((d / L, k))
    return out


# ---------------------------------------------------------------- reporter un dessin d'un décor à l'autre
def releve(D, S, N):
    """Les places, mesurées depuis le point d'attache, de points de l'écran posés sur ces faces (une par point) ; nan hors du décor"""
    C, S, N = camera(D), np.asarray(S, float), np.asarray(N)
    out = np.full((len(S), 3), np.nan)
    for n in set(N.tolist()) - {0}:
        k, haut = PLAN[n]
        i = N == n
        X = touches(C, S[i], k, D.cote(k, haut))
        X[(X @ C[2])[:, 2] > 40 * LOIN] = np.nan
        out[i] = X - D.attache()
    return out


def repose(D, X, N):
    """Ces mêmes places, vues dans ce décor-ci"""
    X, N = X + D.attache(), np.asarray(N)
    for n in set(N.tolist()) - {0}:
        k, haut = PLAN[n]
        X[N == n, k] = D.cote(k, haut)
    return montre(camera(D), X)[0]


# ---------------------------------------------------------------- bouger
def bouge(D, V=None, f=None):
    """Les points de fuite changent, le décor reste accroché à ses coins à l'écran → le nouveau décor, ou None si rien ne peut le voir ainsi"""
    N, C, r = D.copie(), camera(D), D.attache()
    if V is not None:
        N.V = np.array(V, float)
    if f is not None:
        N.f = float(f)
    E = camera(N)
    if E is None or C is None:
        return None
    a, b = D.bas, D.haut
    une = D.n == 1
    P = [lieu(C, x) for x in (((a[0], b[1], b[2]), (b[0], b[1], b[2]), (a[0], a[1], b[2])) if une else (r, (r[0], a[1], r[2])))]
    q = touche(E, P[0], 1, b[1]) if P[0] is not None else None
    if q is None or np.linalg.norm(q) > LOIN * b[1]:
        return None
    if une:
        e, t = (touche(E, p, 2, q[2]) if p is not None else None for p in P[1:])
        if e is None or t is None:
            return None
        N.bas, N.haut = np.array((q[0], t[1], q[2] - (b[2] - a[2]))), np.array((e[0], b[1], q[2]))
        return N
    pose_coin(N, q)
    t = touche(E, P[1], 0, q[0]) if P[1] is not None else None
    if t is None or t[1] > b[1] - .3:
        return None
    N.bas[1] = t[1]
    return N


def coins(D):
    """Les points du décor que la main attrape. Une fuite : les quatre coins du fond. Sinon : le coin, la hauteur, le bout des deux murs"""
    a, b = D.bas, D.haut
    if D.n == 1:
        return [np.array(q) for q in ((a[0], b[1], b[2]), (b[0], b[1], b[2]), (a[0], a[1], b[2]), (b[0], a[1], b[2]))]
    (x, _y, z), (X, Z) = D.attache(), (b[0], b[2]) if D.dehors else (a[0], a[2])
    return [np.array(q) for q in ((x, b[1], z), (x, a[1], z), (X, b[1], z), (x, b[1], Z))]


def tire(D, i, s):
    """Le coin i va sous la main, en s → le nouveau décor, ou None si ce n'est pas possible"""
    N, C, b = D.copie(), camera(D), D.haut
    if D.n == 1:                                        # le bord d'en face ne bouge pas
        Q = [lieu(C, x) for x in coins(D)]
        q, j = Q[i ^ 1], i % 2
        x, y = [q[0], s[0]] if j else [s[0], q[0]], [s[1], Q[i ^ 2][1]] if i > 1 else [Q[i ^ 2][1], s[1]]
        if x[1] - x[0] < 40 * D.u or y[1] - y[0] < 40 * D.u:
            return None
        if i < 2:                                       # au sol : la profondeur suit, le plafond et l'autre mur restent où ils sont à l'écran
            p = touche(C, s, 1, b[1])
            if p is None or not 1.5 < p[2] < 90:
                return None
            t, o = touche(C, Q[i ^ 2], 2, p[2]), touche(C, q, 2, p[2])
            t = None if t is None else t[1]
        else:
            p, o = touche(C, s, 2, b[2]), coins(D)[i ^ 1]
            t = None if p is None else p[1]
        if t is None or o is None or t > b[1] - .3:
            return None
        z = p[2]
        N.bas, N.haut = np.array((min(p[0], o[0]), t, z - (b[2] - D.bas[2]))), np.array((max(p[0], o[0]), b[1], z))
        return N
    r, sens, loin = D.attache(), 1 if D.dehors else -1, N.haut if D.dehors else N.bas
    if i == 0:
        p, toit = touche(C, s, 1, b[1]), lieu(C, (r[0], D.bas[1], r[2]))
        if p is None or p[0] + p[2] < 1 or np.linalg.norm(p) > 120:
            return None
        pose_coin(N, p)
        t = touche(C, toit, 0, p[0]) if toit is not None and not D.dehors else None      # dans une pièce, le plafond reste où il est à l'écran
        if t is not None and t[1] < b[1] - .5:
            N.bas[1] = max(t[1], -60)
        return N
    k, v, j = ((0, r[0], 1), (2, r[2], 0), (0, r[0], 2))[i - 1]
    p = touche(C, s, k, v)
    if p is None:
        return None
    if i == 1:
        if p[1] > b[1] - .3:
            return None
        N.bas[1] = max(p[1], -60)
        return N
    if (p[j] - r[j]) * sens < 1 or abs(p[j]) > 150:
        return None
    loin[j] = p[j]
    return N


def horizon(D):
    """(un point, une direction)"""
    return D.V[0], np.array((math.cos(math.radians(D.pose[1])), math.sin(math.radians(D.pose[1])))) if D.n == 1 else norme(D.V[1] - D.V[0])


# ---------------------------------------------------------------- caler sur une image
def croise(a, b, c, d):
    """Où la droite a-b croise la droite c-d"""
    p, q = b - a, d - c
    x = p[0] * q[1] - p[1] * q[0]
    if abs(x) < 1e-3 * np.linalg.norm(p) * np.linalg.norm(q) + 1e-9:
        return None
    r = c - a
    return a + p * (r[0] * q[1] - r[1] * q[0]) / x


def lignes(D):
    """Quatre lignes pour commencer (une seule fuite : deux), déjà d'accord avec les points de fuite : elles suivent le haut et le bas des murs"""
    c, out = np.array((D.w, D.h)) / 2, []
    for v, x in ((D.V[0], -.05), (D.V[1], .05)) if D.n > 1 else ((D.V[0], -.42), (D.V[0], .42)):
        for y in (-.28, .3) if D.n > 1 else (.32,):
            a = c + np.array((x * D.w, y * D.h))
            d = v - a
            out.append((a, a + d * min(.8, .34 * D.w / max(np.linalg.norm(d), 1e-6))))
    return np.array(out)


def cale(D, L):
    """Les points de fuite que disent ces lignes tracées sur l'image → le nouveau décor, ou None"""
    L, V = np.asarray(L, float), D.V.copy()
    a = croise(*L[0], *L[1])
    if a is None or np.abs(a).max() > 6e4 * D.u:
        return None
    if D.n == 1:
        V[:] = a
        return bouge(D, V)
    b = croise(*L[2], *L[3])
    if b is None or np.abs(b).max() > 6e4 * D.u or b[0] - a[0] < 600 * D.u:
        return None
    V[0], V[1] = a, b
    return bouge(D, V)


# ---------------------------------------------------------------- ce qui se montre
def quadrille(D, C, n, carreaux=True):
    """[(a, b, direction, bord)] : les traits d'une face à l'écran, un carreau par mètre ; et son contour"""
    k, haut = PLAN[n]
    v, (i, j), r, out = D.cote(k, haut), [q for q in range(3) if q != k], D.attache(), []
    for p, q in ((i, j), (j, i)):
        pas = D.metre
        while (D.haut[p] - D.bas[p]) / pas > 42:
            pas *= 2
        lo, hi = D.bas[p], D.haut[p]
        X = [(lo, True), (hi, True)] + ([(x, False) for x in np.arange(lo + (r[p] - lo) % pas, hi, pas) if x - lo > 1e-6 and hi - x > 1e-6] if carreaux else [])
        for x, bord in X:
            a, b = np.empty(3), np.empty(3)
            a[k] = b[k] = v
            a[p] = b[p] = x
            a[q], b[q] = D.bas[q], D.haut[q]
            s = droite(C, a, b)
            if s is not None:
                out.append((s[0], s[1], q, bord))
    a, b = D.bas, D.haut
    T = []
    for x, y in ((a[i], a[j]), (b[i], a[j]), (b[i], b[j]), (a[i], b[j])):
        t = np.empty(3)
        t[k], t[i], t[j] = v, x, y
        T.append(t)
    cadre = [s for t, w in zip(T, T[1:] + T[:1]) if (s := droite(C, t, w)) is not None]
    return out, np.concatenate(cadre) if cadre else np.zeros((0, 2))


def debout(D, C, x, z, taille=1.7):
    """(pieds, tête) à l'écran de quelqu'un posé sur le sol, à cette place depuis le point d'attache"""
    r = D.attache()
    p = np.array((r[0] + x, r[1], r[2] + z))
    a, b = lieu(C, p), lieu(C, p - (0, taille * D.metre, 0))
    return (a, b) if a is not None and b is not None and D.u * 3 < np.linalg.norm(b - a) < 4000 * D.u else None


def rogne(P, x0, y0, x1, y1):
    """La partie d'une forme sans creux qui tombe dans ce rectangle"""
    for k, bord, sens in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
        out = []
        for a, b in zip(P, [*P[1:], *P[:1]]):
            p, q = (a[k] - bord) * sens, (b[k] - bord) * sens
            if p >= 0:
                out.append(a)
            if (p < 0) != (q < 0):
                out.append(np.asarray(a) + (np.asarray(b) - a) * (p / (p - q)))
        P = out
        if len(P) < 3:
            return []
    return P
