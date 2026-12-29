"""Suivre un morceau d'image d'une image à l'autre : des détails francs de la zone, et le mouvement qu'ils ont en commun (déplacement, rotation, échelle).
Un tableau de gris entre, une matrice 3×3 sort. Les places se comptent depuis le coin de l'image : le milieu de la première case est à (0,5 ; 0,5). Rien de Blender ici."""
import numpy as np
from . import track_math as tm

FENETRE, ETAGES, ASSEZ, PEU = 7, 4, 60, 4               # demi-largeur comparée autour d'un détail ; images réduites ; détails voulus ; en dessous, la zone est perdue


def gris(a):
    return a[..., :3] @ np.array((.3, .59, .11), np.float32)


def etages(g):
    """L'image, puis ses réductions de moitié : un grand déplacement s'y voit petit"""
    L = [np.asarray(g, np.float32)]
    while len(L) < ETAGES and min(L[-1].shape) >= 8 * FENETRE:
        a = L[-1][:L[-1].shape[0] // 2 * 2, :L[-1].shape[1] // 2 * 2]
        L.append((a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4)
    return L


def lit(a, x, y):
    """La valeur de l'image entre ses cases, bords prolongés"""
    h, w = a.shape
    x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001)
    i, j = x.astype(np.int32), y.astype(np.int32)
    u, v, b, k = x - i, y - j, a.ravel(), j * w + i
    return (b[k] * (1 - u) + b[k + 1] * u) * (1 - v) + (b[k + w] * (1 - u) + b[k + w + 1] * u) * v


def _somme(a, r):
    """La somme des cases voisines, à r cases à la ronde"""
    for axe in (0, 1):
        c = np.cumsum(np.pad(a, [(r + 1, r) if n == axe else (0, 0) for n in (0, 1)]), axe, dtype=np.float64)
        n = a.shape[axe]
        a = np.take(c, range(2 * r + 1, 2 * r + 1 + n), axe) - np.take(c, range(n), axe)
    return a


def details(g, zone, combien=ASSEZ):
    """Les coins les plus francs de la zone, écartés les uns des autres → N×2 (x, y)"""
    Y, X = np.nonzero(zone)
    if not len(X):
        return np.empty((0, 2))
    m = FENETRE + 2
    x0, x1, y0, y1 = max(0, X.min() - m), X.max() + m + 1, max(0, Y.min() - m), Y.max() + m + 1
    a = g[y0:y1, x0:x1]
    gy, gx = np.gradient(a)
    A, B, C = _somme(gx * gx, 3), _somme(gx * gy, 3), _somme(gy * gy, 3)
    force = np.where(zone[y0:y1, x0:x1], (A + C) / 2 - np.sqrt(((A - C) / 2) ** 2 + B * B), 0)
    pas, out = max(3, int((len(X) / combien) ** .5 * .7)), []
    libre = force > max(force.max() * .01, 2e-4)
    ordre = np.argsort(force, None)[::-1][:np.count_nonzero(libre)]
    for y, x in zip(*np.unravel_index(ordre, force.shape)):
        if libre[y, x]:
            out.append((x + x0 + .5, y + y0 + .5))
            if len(out) == combien:
                break
            libre[max(0, y - pas):y + pas + 1, max(0, x - pas):x + pas + 1] = False
    return np.array(out, float).reshape(-1, 2)


def _va(A, B, P):
    """Où sont passés les points P de l'image A dans l'image B → (places, trouvé)"""
    t = np.arange(-FENETRE, FENETRE + 1)
    ox, oy = np.meshgrid(t, t)
    ox, oy = ox.ravel(), oy.ravel()
    d, ok = np.zeros_like(P), np.ones(len(P), bool)
    for n in range(len(A) - 1, -1, -1):
        a, b, p = A[n], B[n], P / 2 ** n - .5
        d *= 2 if n < len(A) - 1 else 1
        x, y = p[:, :1] + ox, p[:, 1:] + oy
        T = lit(a, x, y)
        T, fort = T - T.mean(1, keepdims=True), T.std(1, keepdims=True)
        gx, gy = (lit(a, x + 1, y) - lit(a, x - 1, y)) / 2, (lit(a, x, y + 1) - lit(a, x, y - 1)) / 2
        xx, xy, yy = (gx * gx).sum(1), (gx * gy).sum(1), (gy * gy).sum(1)
        det = xx * yy - xy * xy
        plat = det < 1e-9
        det = np.where(plat, 1, det)
        for _k in range(12):
            V = lit(b, x + d[:, :1], y + d[:, 1:])      # la lumière peut avoir changé : on compare le dessin, pas la clarté
            e = T - (V - V.mean(1, keepdims=True)) * np.clip(fort / (V.std(1, keepdims=True) + 1e-4), .4, 2.5)
            ex, ey = (e * gx).sum(1), (e * gy).sum(1)
            s = np.stack([(yy * ex - xy * ey) / det, (xx * ey - xy * ex) / det], 1)
            s[plat] = 0
            d += np.clip(s, -3, 3)
            if abs(s).max(initial=0) < .01:
                break
        if n == 0:
            ok = ~plat & (abs(e).mean(1) < np.maximum(.6 * fort[:, 0], .02))
    h, w = A[0].shape
    q = P + d
    return q, ok & (q[:, 0] > 1) & (q[:, 1] > 1) & (q[:, 0] < w - 1) & (q[:, 1] < h - 1)


def suit(A, B, P):
    """_va, puis le retour : un détail qui ne revient pas à sa place s'est trompé"""
    if not len(P):
        return P, np.zeros(0, bool)
    q, ok = _va(A, B, P)
    r, la = _va(B, A, q)
    return q, ok & la & (np.linalg.norm(r - P, axis=1) < .7)


def place(M, forme, zone=None):
    """Une image (hauteur × largeur) déplacée par M, sur une grille de la même taille"""
    h, w = forme.shape
    Y, X = np.nonzero(forme > 0)
    out = np.zeros((h, w), np.float32)
    if not len(X):
        return out
    c = tm.go(M, np.array([(X.min(), Y.min()), (X.max() + 1, Y.min()), (X.max() + 1, Y.max() + 1), (X.min(), Y.max() + 1)], float))
    (x0, y0), (x1, y1) = np.maximum(np.floor(c.min(0)) - 1, 0).astype(int), np.minimum(np.ceil(c.max(0)) + 1, (w, h)).astype(int)
    if x0 >= x1 or y0 >= y1:
        return out                                      # sortie de l'image
    I = np.linalg.inv(M)
    x, y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
    u, v = I[0, 0] * x + I[0, 1] * y + I[0, 2], I[1, 0] * x + I[1, 1] * y + I[1, 2]
    out[y0:y1, x0:x1] = np.where((u > -.5) & (v > -.5) & (u < w + .5) & (v < h + .5), lit(forme, u - .5, v - .5), 0)
    return out


def etend(zone, r):
    return _somme(zone.astype(np.float32), r) > .5


class Zone:
    """Une zone d'une image, suivie de proche en proche. M : de l'image de départ à l'image en cours"""

    def __init__(self, g, zone, secours=None):
        """zone, secours : tableaux de vrai et faux. secours : où chercher les détails si la zone n'en a pas"""
        self.A, self.M, self.zone = etages(g), np.eye(3), zone
        self.P = details(self.A[0], zone)
        for autre in (etend(zone, FENETRE), secours):
            if len(self.P) < 2 * PEU and autre is not None:
                self.zone, self.P = autre, details(self.A[0], autre)
        self.P0 = self.P.copy()                         # les mêmes, à l'image de départ
        self.ref, self.R = (self.A[0] + 1e-6) * etend(self.zone, 2 * FENETRE), self.P.copy()
        self.ok = len(self.P) >= PEU

    def recale(self, B, M):
        """M, comparée à l'image de départ : sans cela, de petites erreurs s'ajoutent d'une image à l'autre. Le sujet a trop changé d'aspect : M telle quelle"""
        R = tm.go(M, self.R)
        q, ok = suit(etages(place(M, self.ref))[:2], B[:2], R)
        if ok.sum() < max(2 * PEU, len(R) * .4):
            return M
        N, bons = tm.robust(self.R[ok], q[ok], 1)
        return N if bons.mean() > .6 and abs(tm.go(N, self.R) - R).max() < 6 else M

    def avance(self, g):
        """L'image suivante → M, ou None si la zone est perdue"""
        if not self.ok:
            return None
        B = etages(g)
        q, ok = suit(self.A, B, self.P)
        if ok.sum() < PEU:
            self.ok = False
            return None
        M, bons = tm.robust(self.P0[ok], q[ok], 1.5)
        if bons.sum() < PEU or bons.mean() < .35 or not .02 < abs(np.linalg.det(M)) < 50:
            self.ok = False
            return None
        M = self.recale(B, M)
        self.A, self.M, self.P, self.P0 = B, M, q[ok][bons], self.P0[ok][bons]
        if len(self.P) < ASSEZ * .6:                    # des détails ont disparu : d'autres prennent la relève
            n = details(B[0], place(M, self.zone.astype(np.float32)) > .5)
            loin = np.array([np.linalg.norm(self.P - p, axis=1).min() > FENETRE for p in n], bool)
            if loin.any():
                n = n[loin]
                self.P, self.P0 = np.vstack([self.P, n]), np.vstack([self.P0, tm.go(np.linalg.inv(M), n)])
        return M
