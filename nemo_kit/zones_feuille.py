"""Toutes les zones fermées d'un dessin, d'un seul coup : là où le pot de peinture en cherche une autour d'un clic, on numérote ici la feuille entière.
Chaque zone garde sa taille, sa place, sa forme et ses voisines : c'est ce qui la fait reconnaître sur un autre dessin."""
import copy
import numpy as np
from . import fill2d

PETITE = 60                                             # cases : une zone plus petite est un accident du trait
MURS = 14                                               # au plus, l'épaisseur de mur franchie pour trouver la voisine, en cases


def numerote(mur):
    """Chaque suite de cases libres porte le numéro de sa zone, 0 sur les traits et dans ce qui touche le bord"""
    H, W = mur.shape
    d = np.diff(np.pad(~mur, ((0, 0), (1, 1))).astype(np.int8), axis=1)
    y, a = np.nonzero(d == 1)
    b = np.nonzero(d == -1)[1]
    n = len(y)
    if not n:
        return np.zeros((H, W), np.int32)
    large = W + 2
    lo = np.searchsorted(y * large + b, (y + 1) * large + a, "right")       # les suites de la rangée d'après qui touchent celle-ci
    hi = np.maximum(np.searchsorted(y * large + a, (y + 1) * large + b, "left"), lo)
    k = hi - lo
    P = np.repeat(np.arange(n), k)
    Q = np.arange(k.sum()) - np.repeat(np.cumsum(k) - k, k) + np.repeat(lo, k)
    nom = np.arange(n)
    while len(P):                                       # le plus petit numéro gagne, de proche en proche
        p, q = nom[P], nom[Q]
        m = p != q
        if not m.any():
            break
        P, Q, p, q = P[m], Q[m], p[m], q[m]
        np.minimum.at(nom, np.maximum(p, q), np.minimum(p, q))
        while True:
            s = nom[nom]
            if (s == nom).all():
                break
            nom = s
    dehors = np.zeros(n, bool)
    dehors[nom[(a == 0) | (b == W) | (y == 0) | (y == H - 1)]] = True
    dedans = ~dehors[nom]
    num = np.zeros(n, np.int32)
    u, inv = np.unique(nom[dedans], return_inverse=True)
    num[dedans] = inv + 1
    out = np.zeros(H * W + 1, np.int32)                 # +num au début de chaque suite, −num à sa fin : la somme remplit
    np.add.at(out, y * W + a, num)
    np.subtract.at(out, y * W + b, num)
    return np.cumsum(out)[:-1].reshape(H, W).astype(np.int32)


def taille(lab, n):
    return np.bincount(lab.ravel(), minlength=n + 1)


def etale(lab, dehors, pas=MURS):
    """Les traits rendus à la zone la plus proche ; −1 dehors, 0 dans un trait trop épais"""
    L = np.where(dehors, -1, lab)
    for k in range(pas):
        vide = L == 0
        if not vide.any():
            break
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            V = np.zeros_like(L)
            V[max(dy, 0):L.shape[0] + min(dy, 0), max(dx, 0):L.shape[1] + min(dx, 0)] = L[max(-dy, 0):L.shape[0] + min(-dy, 0), max(-dx, 0):L.shape[1] + min(-dx, 0)]
            L = np.where(vide & (L == 0), V, L)
    return L


def serre(M):
    """Le plus petit cadre autour d'un masque"""
    y, x = np.flatnonzero(M.any(1)), np.flatnonzero(M.any(0))
    return (y[0], y[-1] + 1, x[0], x[-1] + 1) if len(y) else (0, 1, 0, 1)


class Zones:
    """Un dessin découpé en zones. nb : combien ; lab : leur numéro case par case (à partir de 1) ; aire, coeur, forme : une ligne par zone, dans le repère du calque"""

    def __init__(self, lignes, trou, limite=None):
        """lignes : comme bucket.walls ; trou : longueur des trous à fermer, comme le pot"""
        self.lignes, self.feuilles = lignes, {}
        self.crans = [0.0, trou / 4, trou / 2, trou] if trou > 0 else [0.0]
        self.lab, self.ferme = None, []                 # ferme : le cran qui a fermé chaque zone
        for g in self.crans:
            s = self.feuille(g)
            L = numerote(s.wall)
            if self.lab is None:
                self.base, self.lab, self.mur = s, L, s.wall
                self.ferme = [g] * int(L.max())
                continue
            if not s.links:
                continue
            n, m = len(self.ferme), int(L.max())
            neuf = np.zeros(m + 1, np.int32)            # déjà fermée sans aide : elle reste comme elle est
            pris = np.bincount(L.ravel(), (self.lab > 0).ravel(), m + 1) > .02 * np.maximum(taille(L, m), 1)
            libres = np.flatnonzero(~pris[1:]) + 1
            neuf[libres] = np.arange(n + 1, n + 1 + len(libres))
            self.lab = np.where(self.lab > 0, self.lab, neuf[L])
            self.mur = self.mur | s.wall & (self.lab == 0)
            self.ferme += [g] * len(libres)
        self.mesure()

    def feuille(self, g):
        if g not in self.feuilles:
            self.feuilles[g] = fill2d.Sheet(self.lignes, g)
        return self.feuilles[g]

    def mesure(self):
        n = len(self.ferme)
        A = taille(self.lab, n)
        garde = np.zeros(n + 1, np.int32)
        reste = np.flatnonzero(A[1:] >= PETITE) + 1
        garde[reste] = np.arange(1, len(reste) + 1)
        self.lab, self.ferme = garde[self.lab], [self.ferme[i - 1] for i in reste]
        self.nb = n = len(reste)
        y, x = np.nonzero(self.lab)
        z, c = self.lab[y, x] - 1, self.base.cell
        P = np.c_[x, y] * c + c / 2 + self.base.org
        som = lambda v: np.bincount(z, v, n)
        self.cases = som(None)
        self.aire = self.cases * c * c
        self.coeur = np.c_[som(P[:, 0]), som(P[:, 1])] / np.maximum(self.cases, 1)[:, None]
        d = P - self.coeur[z]
        self.forme = np.c_[som(d[:, 0] ** 2), som(d[:, 0] * d[:, 1]), som(d[:, 1] ** 2)] / np.maximum(self.cases, 1)[:, None]
        self.pleine = etale(self.lab, (self.lab == 0) & ~self.mur)
        self.bords()
        self.grains = self.seme()

    def bords(self):
        """voisines[i, j] : la part du bord de i qui touche j ; la dernière colonne est le dehors"""
        n, L = self.nb, np.where(self.pleine > 0, self.pleine - 1, self.nb)
        V = np.zeros((n + 1) * (n + 1))
        for a, b in ((L[:, :-1], L[:, 1:]), (L[:-1], L[1:])):
            m = a != b
            V += np.bincount(a[m] * (n + 1) + b[m], minlength=len(V))
        V = V.reshape(n + 1, n + 1)
        V = V + V.T
        self.bord = V[:n].sum(1) * self.base.cell
        self.voisines = V[:n] / np.maximum(V[:n].sum(1), 1)[:, None]
        self.mince = 2 * self.aire / np.maximum(self.bord, 1e-9)            # largeur moyenne : un ruban entre deux traits est mince

    def seme(self, par=160):
        """Des points pris dans chaque zone, pour voir où ils tombent sur l'autre dessin"""
        y, x = np.nonzero(self.lab)
        z = self.lab[y, x] - 1
        o = np.argsort(z, kind="stable")
        fin = np.cumsum(self.cases.astype(int))
        out = []
        for i in range(self.nb):
            a, b = fin[i] - int(self.cases[i]), fin[i]
            k = o[np.linspace(a, b - 1, min(par, b - a)).astype(int)]
            out.append(np.c_[x[k], y[k]] * self.base.cell + self.base.cell / 2 + self.base.org)
        return out

    def sous(self, P):
        """La zone sous ces points : son rang, −1 dehors, −2 si on ne sait pas"""
        q = np.floor((P - self.base.org) / self.base.cell).astype(int)
        bon = (q >= 0).all(1) & (q[:, 0] < self.lab.shape[1]) & (q[:, 1] < self.lab.shape[0])
        q = np.where(bon[:, None], q, 0)
        v = self.pleine[q[:, 1], q[:, 0]]
        return np.where(~bon | (v == -1), -1, np.where(v == 0, -2, v - 1))

    def morceaux(self, i):
        """Une zone que les trous fermés couperaient encore → [masques], ou rien"""
        M = self.lab == i + 1
        for g in self.crans[1:]:
            s = self.feuille(g)
            if g <= self.ferme[i] or not s.links:
                continue
            y0, y1, x0, x1 = serre(M)
            L = numerote(np.pad(~M[y0:y1, x0:x1] | s.wall[y0:y1, x0:x1], 1, constant_values=True))[1:-1, 1:-1]
            A = taille(L, int(L.max()))
            gros = [k for k in range(1, len(A)) if A[k] >= max(PETITE, .04 * self.cases[i])]
            if len(gros) > 1:
                out = []
                for k in gros:
                    N = np.zeros_like(M)
                    N[y0:y1, x0:x1] = L == k
                    out.append(N)
                return out, g
        return None

    def coupe(self, qui):
        """Remplace ces zones par leurs morceaux. qui : {rang: (masques, cran)}"""
        for i, (L, g) in qui.items():
            self.lab[self.lab == i + 1] = 0
            for k, M in enumerate(L):
                self.lab[M] = i + 1 if not k else len(self.ferme) + 1
                self.ferme += [g] if k else []
            self.ferme[i] = g
            self.mur = self.mur | self.feuille(g).wall & (self.lab == 0)
        self.mesure()

    def coeur_de(self, i):
        """Un point bien au milieu de la zone, dans le repère du calque : on la pèle jusqu'au noyau"""
        M = self.lab == i + 1
        y0, y1, x0, x1 = serre(M)
        M = M[y0:y1, x0:x1]
        pas = max(1, max(M.shape) // 64)
        m = M[pas // 2::pas, pas // 2::pas]
        if not m.any():
            m, pas = M, 1
        while m.any():
            reste, m = m, fill2d.spread(np.pad(m, 1), -1)[1:-1, 1:-1]
        y, x = np.nonzero(reste)
        k = int(np.argmin((x - x.mean()) ** 2 + (y - y.mean()) ** 2))
        return tuple(float(v) for v in (np.array([x0 + x[k] * pas + pas // 2, y0 + y[k] * pas + pas // 2]) + .5) * self.base.cell + self.base.org)

    def bouts(self, p, r):
        """Longueur de trait, dans ce rond, qui ne sépare rien : un contour resté ouvert"""
        c = self.base.cell
        x, y = (int(v) for v in (np.asarray(p) - self.base.org) / c)
        n, e = int(r / c) + 1, 5
        H, W = self.lab.shape
        x0, x1, y0, y1 = max(x - n, e), min(x + n, W - e), max(y - n, e), min(y + n, H - e)
        if x0 >= x1 or y0 >= y1:
            return 0.0
        L = [self.pleine[y0 + dy:y1 + dy, x0 + dx:x1 + dx] for dx, dy in ((e, 0), (-e, 0), (0, e), (0, -e))]
        return float((self.base.wall[y0:y1, x0:x1] & (L[0] == L[1]) & (L[2] == L[3])).sum()) * c

    def contour(self, M, debord=0.0):
        """Les contours d'un masque, passés sous le trait comme ceux du pot"""
        y0, y1, x0, x1 = serre(M)
        s = copy.copy(self.base)
        s.org = self.base.org + np.array([x0, y0]) * self.base.cell
        return s.shape(M[y0:y1, x0:x1], debord)


def remplit(z, contours):
    """Le masque d'un aplat sur la feuille de z"""
    H, W = z.lab.shape
    M = np.zeros((H, W), bool)
    y = np.arange(H) + .5
    for q in contours:
        q = (np.asarray(q, float) - z.base.org) / z.base.cell
        a, b = q, np.roll(q, -1, 0)
        lo, hi = np.minimum(a[:, 1], b[:, 1]), np.maximum(a[:, 1], b[:, 1])
        i0, i1 = np.clip(np.ceil(lo - .5), 0, H).astype(int), np.clip(np.ceil(hi - .5), 0, H).astype(int)
        k = np.maximum(i1 - i0, 0)
        e = np.repeat(np.arange(len(q)), k)
        r = np.arange(k.sum()) - np.repeat(np.cumsum(k) - k, k) + np.repeat(i0, k)
        if not len(r):
            continue
        x = a[e, 0] + (y[r] - a[e, 1]) * (b[e, 0] - a[e, 0]) / (b[e, 1] - a[e, 1])
        c = np.clip(np.ceil(x - .5), 0, W).astype(int)
        T = np.zeros((H, W + 1), np.int32)
        np.add.at(T, (r, c), 1)
        M ^= (np.cumsum(T, 1)[:, :-1] % 2).astype(bool)
    return M


def peinte(z, aplats):
    """Le modèle : à chaque zone son aplat. aplats : [contours], du dessous au dessus → [rang de l'aplat, ou −1] par zone.
    Un aplat posé là où la feuille ne voit pas de zone fermée en devient une quand même"""
    F = np.full(z.lab.shape, -1, np.int32)
    for k, L in enumerate(aplats):
        F[remplit(z, L)] = k

    def lit():
        out = []
        N = np.bincount(np.where(z.lab > 0, (z.lab - 1) * (len(aplats) + 1) + F + 1, z.nb * (len(aplats) + 1)).ravel(), minlength=z.nb * (len(aplats) + 1) + 1)[:-1].reshape(z.nb, -1)
        for i in range(z.nb):
            k = int(N[i].argmax())
            out.append(k - 1 if N[i, k] > .5 * z.cases[i] else -1)
        return out
    vu = lit() if z.nb else []
    seuls = [k for k in range(len(aplats)) if k not in vu and (F == k).sum() >= 4 * PETITE]
    if seuls:
        for k in seuls:
            z.lab[fill2d.spread(F == k, -3) & ~z.base.wall] = len(z.ferme) + 1
            z.ferme.append(z.crans[-1])
        z.mesure()
        vu = lit()
    return vu
