"""Reconnaître les zones d'un dessin sur un autre : la tête reste la tête, le bras gauche le bras gauche, même si le personnage a bougé, tourné ou changé de taille.
On essaie plusieurs façons de poser le modèle sur le dessin. Puis chaque zone se compare aux autres par sa place, sa taille, sa forme et ses voisines,
et les zones déjà reconnues aident à placer les suivantes. Quand deux couleurs se valent, on le dit : c'est à l'œil de trancher."""
import numpy as np
from .pairing import assign

ANGLES = 24                                             # directions essayées
SEUL = .62                                              # prix d'une zone qui ne trouve pas sa pareille
DOUTE, MARGE = .40, .05                                 # au-dessus de ce coût, ou à moins de cet écart d'une autre couleur : à vérifier
PRES = .035                                             # deux poses dont les notes sont plus proches que cela se valent
NET = .003                                              # part de la figure au-dessous de laquelle une zone perdue ne se signale pas
MINCE = 2.2                                             # une zone plus fine que tant d'épaisseurs de trait est un ruban
VIDE = -1                                               # couleur d'une zone que le modèle laisse sans couleur


def cplx(P):
    return P[:, 0] + 1j * P[:, 1]


def formes(z):
    """De chaque zone : sa taille en échelle log, son allongement et la direction de son grand axe (doublée : un axe n'a pas de sens)"""
    a, b, c = z.forme.T
    tr = np.maximum(a + c, 1e-12)
    return np.log(np.maximum(z.aire, 1e-9)), (a - c + 2j * b) / tr


class Pose:
    """Une façon de poser le modèle sur le dessin : tourner, agrandir, retourner"""

    def __init__(self, k, d, miroir=False):
        self.k, self.d, self.miroir = k, d, miroir

    def va(self, p):
        return (np.conj(p) if self.miroir else p) * self.k + self.d

    def revient(self, q):
        p = (q - self.d) / self.k
        return np.conj(p) if self.miroir else p


def milieu(z):
    """Centre et rayon de la figure entière"""
    w = z.aire / z.aire.sum()
    p = cplx(z.coeur)
    c = (w * p).sum()
    r = np.sqrt((w * (abs(p - c) ** 2 + z.forme[:, 0] + z.forme[:, 2])).sum())
    return c, max(float(r), 1e-9)


class Face:
    """Le modèle A face au dessin B"""

    def __init__(self, A, B):
        self.A, self.B = A, B
        self.pa, self.pb = cplx(A.coeur), cplx(B.coeur)
        (self.la, self.ea), (self.lb, self.eb) = formes(A), formes(B)
        self.ca, self.ra = milieu(A)
        self.cb, self.rb = milieu(B)
        self.wa, self.wb = (np.sqrt(z.aire / z.aire.sum()) for z in (A, B))

    def poses(self):
        """Les façons de poser à essayer, la plus sage d'abord, avec ce que chacune coûte d'avance"""
        out = [(Pose(1 + 0j, 0j), 0.0)]
        for m in (False, True):
            c = np.conj(self.ca) if m else self.ca
            for t in np.arange(ANGLES) * 2 * np.pi / ANGLES:
                k = self.rb / self.ra * np.exp(1j * t)
                out.append((Pose(k, self.cb - k * c, m), .02 + .03 * (1 - np.cos(t)) + .08 * m))
        return out

    def forme(self, k, miroir):
        """Écart de taille et de forme sous cette pose, zone par zone. k : un par zone du modèle, ou un pour toutes"""
        k = np.broadcast_to(k, self.pa.shape)
        e = np.conj(self.ea) if miroir else self.ea
        taille = np.abs((self.la + 2 * np.log(np.abs(k)))[:, None] - self.lb)
        allure = np.abs((e * (k / np.abs(k)) ** 2)[:, None] - self.eb)
        return 1 - np.exp(-taille / .7), np.minimum(allure / 1.2, 1)

    def place(self, q, large):
        d = np.abs(q[:, None] - self.pb) / self.rb
        return 1 - np.exp(-(d / large) ** 2)

    def vite(self, p):
        """À quel point cette pose convient, sans rien chercher de plus"""
        t, f = self.forme(p.k, p.miroir)
        C = .55 * self.place(p.va(self.pa), .3) + .3 * t + .15 * f
        return float((C.min(0) * self.wb).sum() / self.wb.sum() + (C.min(1) * self.wa).sum() / self.wa.sum()) / 2

    def local(self, M, p, pour):
        """Autour de chaque zone, comment le modèle se pose vraiment, d'après les zones déjà reconnues → (k, d) par zone de A (pour « A ») ou de B"""
        i, j = np.nonzero(M > .15)
        if not len(i):
            return (np.full(len(self.pa if pour == "A" else self.pb), v) for v in (p.k, p.d))
        x, y = np.conj(self.pa[i]) if p.miroir else self.pa[i], self.pb[j]
        m = M[i, j] * (self.wa[i] * self.wb[j])
        if pour == "A":
            loin = np.abs(self.pa[:, None] - self.pa[i]) / self.ra
        else:
            loin = np.abs(self.pb[:, None] - self.pb[j]) / self.rb
        w = m * (np.exp(-(loin / .55) ** 2) + .02)
        s = w.sum(1) + 1e-9
        mx, my = (w @ x) / s, (w @ y) / s
        dx, dy = x - mx[:, None], y - my[:, None]
        r = .06 * self.ra ** 2                          # peu de zones autour : on garde la pose d'ensemble
        k = ((w * dy * np.conj(dx)).sum(1) / s + r * p.k) / ((w * np.abs(dx) ** 2).sum(1) / s + r)
        bas, haut = abs(p.k) * .6, abs(p.k) * 1.7
        k = k / np.maximum(np.abs(k), 1e-9) * np.clip(np.abs(k), bas, haut)
        return k, my - k * mx

    def chevauche(self, M, p):
        """[i, j] : la part de j qui tombe dans i, et la part de i qui tombe dans j ; dernière ligne ou colonne : le dehors"""
        na, nb = self.A.nb, self.B.nb
        V, W = np.zeros((na + 1, nb)), np.zeros((na, nb + 1))
        for G, n, other, out, (k, d) in ((self.B.grains, nb, self.A, V, self.local(M, p, "B")), (self.A.grains, na, self.B, W, self.local(M, p, "A"))):
            own = np.repeat(np.arange(n), [len(g) for g in G])
            q = cplx(np.concatenate(G))
            if out is V:
                q = (q - d[own]) / k[own]
                q = np.conj(q) if p.miroir else q
            else:
                q = (np.conj(q) if p.miroir else q) * k[own] + d[own]
            u = other.sous(np.c_[q.real, q.imag])
            u = np.where(u == -1, other.nb, u)
            bon = u != -2
            m = np.maximum(np.bincount(own[bon], minlength=n), 1)
            H = np.zeros((other.nb + 1, n))
            np.add.at(H, (u[bon], own[bon]), 1)
            H /= m
            out[:] = H if out is V else H.T
        return V, W

    def voisins(self, M):
        """Les voisines de i, là où elles sont allées, sont-elles les voisines de j ?"""
        na, nb = self.A.nb, self.B.nb
        X = np.zeros((na, nb + 1))
        X[:, :nb] = self.A.voisines[:, :na] @ M
        X[:, nb] = self.A.voisines[:, na]
        Y = self.B.voisines
        return 1 - np.stack([np.minimum(x, Y).sum(1) for x in X])

    def cout(self, p, tours=5):
        """Cherche les paires en repartant de cette pose → (coûts, part de B dans A, part de A dans B, où va le milieu de chaque zone)"""
        t, f = self.forme(p.k, p.miroir)
        C = .55 * self.place(p.va(self.pa), .3) + .3 * t + .15 * f
        V = W = q = None
        for n in range(tours):
            M = doux(C, .10 if n < 2 else .06)
            k, d = self.local(M, p, "A")
            q = (np.conj(self.pa) if p.miroir else self.pa) * k + d
            t, f = self.forme(k, p.miroir)
            V, W = self.chevauche(M, p)
            commun = 1 - np.sqrt(V[:-1] * W[:, :-1])
            C = .24 * self.place(q, .16) + .2 * t + .1 * f + .18 * self.voisins(M) + .28 * commun
        return C, V, W, q

    def note(self, C, paires):
        """Ce que coûte l'ensemble, zones restées seules comprises"""
        return (sum(C[i, j] * (self.wa[i] + self.wb[j]) for i, j in paires.items())
                + SEUL * (self.wa.sum() + self.wb.sum() - sum(self.wa[i] + self.wb[j] for i, j in paires.items()))) / (self.wa.sum() + self.wb.sum())


def doux(C, t):
    """Reconnaissance douce : chaque zone se partage entre celles qui lui ressemblent"""
    M = np.exp(-C / t)
    rien = np.exp(-SEUL / t)
    for _k in range(12):
        M = M / (M.sum(1, keepdims=True) + rien)
        M = M / (M.sum(0, keepdims=True) + rien)
    return M


def reconnait(A, B):
    """La meilleure façon de poser A sur B → [(coûts, {zone de A: zone de B}, part de B dans A, note, part de A dans B, où va chaque zone)], la meilleure d'abord"""
    F = Face(A, B)
    P = sorted(((F.vite(p) + c, n, p, c) for n, (p, c) in enumerate(F.poses())), key=lambda q: q[:2])
    essais, vus = [q for q in P if q[1] == 0], []
    for q in P:                                         # la pose telle quelle, puis les meilleures qui ne se ressemblent pas
        if q[1] and all(q[2].miroir != r[2].miroir or abs(np.angle(q[2].k / r[2].k)) > .4 for r in vus):
            vus.append(q)
        if len(vus) == 4:
            break
    out = []
    for _v, _n, p, avance in essais + vus:
        C, V, W, q = F.cout(p)
        got = assign(C, SEUL)
        out.append((C, got, V, F.note(C, got) + avance, W, q))
    return sorted(out, key=lambda q: q[3])


def meles(V, teintes):
    """Les zones du dessin où tombent plusieurs couleurs du modèle : un trou du trait les a peut-être réunies"""
    out = []
    T = np.array([*teintes, VIDE])
    for j in range(V.shape[1]):
        parts = sorted((V[T == t, j].sum() for t in set(T.tolist())), reverse=True)
        if len(parts) > 1 and parts[1] > .12:
            out.append(j)
    return out


def rubans(B):
    """Les zones trop minces pour être dessinées exprès : l'espace entre deux coups de crayon"""
    fin = MINCE * max(2 * B.base.thin, 2 * B.base.cell)
    return (B.mince < fin) & ((B.bord ** 2 > 30 * B.aire) | (B.aire < 1.5 * fin ** 2))


def lues(A, B, T, mince, essai):
    """Une ligne par zone de B d'après cette pose : [zone du modèle dont elle prend la couleur ou None, est-ce bien elle ?, à vérifier ?]"""
    C, got, V = essai[:3]
    de, out = {j: i for i, j in got.items()}, [None] * B.nb
    for j in range(B.nb):
        i = de.get(j)
        if i is not None:
            autre = C[T != T[i], j]
            out[j] = [i, True, C[i, j] > DOUTE or len(autre) > 0 and autre.min() - C[i, j] < MARGE]
            continue
        k = int(V[:, j].argmax())                       # un morceau de plus : la couleur de ce qui était là
        if k < A.nb:
            out[j] = [k, False, V[:-1][T == T[k], j].sum() + V[-1, j] * (T[k] == VIDE) < .7]
        else:
            out[j] = [None, False, V[k, j] < .7]
    for j in range(B.nb):                               # un détail neuf au milieu d'une zone : le modèle ne le connaît pas
        if not out[j][1] and out[j][0] is not None and B.voisines[j].max() > .9:
            out[j][2] = True
    for j in np.flatnonzero(mince):                     # un ruban prend la couleur de la zone qu'il borde le plus
        if not out[j][1]:
            v = B.voisines[j, :-1] * ~mince
            k = int(v.argmax())
            out[j] = [out[k][0] if v[k] > .25 else None, False, False]
    return out


def couleurs(A, B, teintes):
    """teintes : pour chaque zone du modèle, un numéro de couleur (VIDE : sans couleur)
    → ([une ligne par zone de B, voir lues], part de B dans A, note, [endroits où une couleur manque : la zone y est sans doute ouverte])"""
    T, mince, E = np.array(teintes), rubans(B), reconnait(A, B)
    out = lues(A, B, T, mince, E[0])
    teinte = lambda q: VIDE if q[0] is None else T[q[0]]
    for e in E[1:]:                                     # une autre pose convient presque aussi bien : ce qu'elle colorie autrement est à vérifier
        if e[3] < E[0][3] + PRES:
            for q, r in zip(out, lues(A, B, T, mince, e)):
                q[2] = q[2] or bool(q[1] and teinte(q) != teinte(r))
    _C, got, V, note, W, q = E[0]
    perdues, r = [], np.sqrt(A.aire / np.pi) * milieu(B)[1] / milieu(A)[1]
    for i in np.flatnonzero((T != VIDE) & (A.aire > NET * A.aire.sum())):
        ici = q[i].real, q[i].imag                      # cachée par une autre zone, elle n'a rien à faire là ; mais un bout de son contour y est peut-être resté, ouvert
        if i not in got and (W[i, -1] > .6 or B.bouts(ici, 1.4 * r[i]) > 2 * r[i]):
            perdues.append(ici)
    return out, V, note, perdues
