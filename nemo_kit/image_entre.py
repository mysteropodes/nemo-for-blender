"""Fabriquer l'image qui manque entre deux images d'un film : chercher où va chaque détail, puis faire la moitié du chemin depuis chacune des deux.
Tout est en numpy : rien à installer. Rien de Blender ici."""
import numpy as np

COTE = 640                                              # le mouvement se cherche sur des images réduites à cette largeur : assez pour le voir, et bien plus vite
PETIT = 20                                              # plus petit côté de l'étage le plus grossier
COUPE = .5                                              # part de l'image perdue d'une image à l'autre, au-delà de laquelle le plan a changé


def boite(a, r):
    """Moyenne sur un carré de 2r + 1 de côté"""
    n = 2 * r + 1
    for axe in (0, 1):
        s = np.cumsum(np.pad(a, [(r + 1, r) if k == axe else (0, 0) for k in range(a.ndim)], mode="edge"), axis=axe, dtype=np.float64)
        a = (s[n:] - s[:-n] if axe == 0 else s[:, n:] - s[:, :-n]) / n
    return a.astype(np.float32)


def lit(a, x, y):
    """L'image aux endroits x, y ; dehors, le bord se prolonge"""
    h, w = a.shape[:2]
    x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001)
    i, j = x.astype(np.int32), y.astype(np.int32)
    u, v = (x - i).astype(np.float32), (y - j).astype(np.float32)
    k, b = j * w + i, a.reshape(h * w, *a.shape[2:])
    if a.ndim == 3:
        u, v = u[..., None], v[..., None]
    haut = b.take(k, 0) * (1 - u) + b.take(k + 1, 0) * u
    return haut * (1 - v) + (b.take(k + w, 0) * (1 - u) + b.take(k + w + 1, 0) * u) * v


def taille(a, w, h):
    """L'image à une autre taille. Réduite d'un facteur deux ou plus, elle se moyenne d'abord"""
    while a.shape[1] >= 2 * w and a.shape[0] >= 2 * h:
        a = a[:a.shape[0] // 2 * 2, :a.shape[1] // 2 * 2].astype(np.float32)
        a = (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
    H, W = a.shape[:2]
    if (W, H) == (w, h):
        return a.astype(np.float32)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    return lit(a.astype(np.float32), (x + .5) * W / w - .5, (y + .5) * H / h - .5)


def gris(a):
    return a[..., 0] * .3 + a[..., 1] * .59 + a[..., 2] * .11


def etages(a):
    """La même image, de plus en plus petite"""
    P = [a]
    while min(P[-1].shape) >= 2 * PETIT:
        h, w = P[-1].shape
        P.append(taille(boite(P[-1], 1), w // 2, h // 2))
    return P


def median(a):
    """La valeur du milieu parmi cinq voisins : un vecteur isolé et faux disparaît, une frontière reste nette"""
    p = np.pad(a, 2, mode="edge")
    b = np.stack([p[2:-2, 2:-2], p[:-4, 2:-2], p[4:, 2:-2], p[2:-2, :-4], p[2:-2, 4:]])
    b.partition(2, axis=0)
    return b[2]


def mouvement(P, Q):
    """Où va chaque point de P dans Q → (dx, dy). P, Q : étages de deux images en gris"""
    dx = dy = None
    for n in range(len(P) - 1, -1, -1):
        a, b = P[n], Q[n]
        h, w = a.shape
        if dx is None:
            dx, dy = np.zeros_like(a), np.zeros_like(a)
        else:
            kx, ky = w / dx.shape[1], h / dx.shape[0]
            dx, dy = taille(dx, w, h) * kx, taille(dy, w, h) * ky
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        gy, gx = np.gradient(a)
        for r in (7, 5, 3, 3):
            c = lit(b, x + dx, y + dy)
            hy, hx = np.gradient(c)
            ix, iy, e = (gx + hx) / 2, (gy + hy) / 2, a - c
            poids = 1 / (1 + (e / 12) ** 2)             # ce qui ne se ressemble pas ne vote presque pas
            s = np.stack([ix * ix, iy * iy, ix * iy, ix * e, iy * e], -1) * poids[..., None]
            xx, yy, xy, xe, ye = np.moveaxis(boite(s, r), -1, 0)
            xx, yy = xx + 1.5, yy + 1.5                 # un aplat ne bouge pas tout seul
            d = xx * yy - xy * xy
            ux, uy = (yy * xe - xy * ye) / d, (xx * ye - xy * xe) / d
            f = np.minimum(1, 2 / np.maximum(np.hypot(ux, uy), 1e-6))
            dx, dy = median(dx + ux * f), median(dy + uy * f)
    return dx, dy


def bouche(v, p):
    """Remplit les trous d'après leurs voisins. v : valeurs multipliées par leur poids p, qui vaut 0 dans un trou"""
    P = [(v, p)]
    while min(P[-1][1].shape) > 2:
        a, q = P[-1]
        h, w = q.shape
        a, q = (np.pad(k, [(0, h % 2), (0, w % 2)] + [(0, 0)] * (k.ndim - 2), mode="edge") for k in (a, q))
        P.append(tuple((k[::2, ::2] + k[1::2, ::2] + k[::2, 1::2] + k[1::2, 1::2]) / 4 for k in (a, q)))
    a, q = P.pop()
    bas = a / np.maximum(q, 1e-6)[..., None]
    while P:
        a, q = P.pop()
        h, w = q.shape
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        bas = lit(bas, x / 2 - .25, y / 2 - .25)
        k = np.minimum(q, 1)[..., None]
        bas = a / np.maximum(q, 1e-6)[..., None] * k + bas * (1 - k)
    return bas


def pousse(f, poids, t):
    """Le mouvement vu depuis l'instant t : chaque point emporte son vecteur là où il est rendu → (dx, dy) à cet instant"""
    dx, dy = f
    h, w = dx.shape
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    X, Y = x + dx * t, y + dy * t
    i, j = np.floor(X).astype(np.int32), np.floor(Y).astype(np.int32)
    u, v = X - i, Y - j
    s = np.zeros((3, h * w), np.float64)
    for a, b, k in ((0, 0, (1 - u) * (1 - v)), (1, 0, u * (1 - v)), (0, 1, (1 - u) * v), (1, 1, u * v)):
        ok = (i + a >= 0) & (i + a < w) & (j + b >= 0) & (j + b < h)
        n, q = ((j + b) * w + i + a)[ok], (k * poids)[ok]
        for c, val in enumerate((q, q * dx[ok], q * dy[ok])):
            s[c] += np.bincount(n, val, h * w)
    s = s.astype(np.float32).reshape(3, h, w)
    d = bouche(np.moveaxis(s[1:], 0, -1), s[0])
    return d[..., 0], d[..., 1]


def accord(f, b):
    """1 là où l'aller et le retour se répondent, presque 0 là où un détail est caché dans une des deux images"""
    h, w = f[0].shape
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    X, Y = x + f[0], y + f[1]
    e = (f[0] + lit(b[0], X, Y)) ** 2 + (f[1] + lit(b[1], X, Y)) ** 2
    vu = (X >= 0) & (X <= w - 1) & (Y >= 0) & (Y <= h - 1)
    return np.maximum(np.exp(-e / (1 + .02 * (f[0] ** 2 + f[1] ** 2))) * vu, .002).astype(np.float32)


def eclaire(P, Q):
    """Q à la lumière de P : dans un fondu au noir ou au blanc, tout change de valeur sans bouger, et le mouvement ne s'y chercherait pas"""
    p, q = P[-1].ravel(), Q[-1].ravel()
    if min(p.std(), q.std()) < 1 or np.corrcoef(p, q)[0, 1] < .9:
        return Q
    k = float(np.clip(p.std() / q.std(), .2, 5))
    return [(e - q.mean()) * k + p.mean() for e in Q] if abs(k - 1) > .02 or abs(p.mean() - q.mean()) > 1 else Q


def petite(a):
    """Assez de cette image pour savoir si le plan change"""
    h, w = a.shape[:2]
    k = min(1, COTE / max(h, w))
    return taille(a[..., :3], max(8, round(w * k)), max(8, round(h * k)))


def meme_plan(e, avant, apres):
    """e : ce qui sépare deux images, quand on y voit un changement de plan. avant, apres : ce qui sépare leurs voisines, ou None.
    Un changement de plan n'est presque jamais suivi d'un autre : si les voisines se quittent presque autant, c'est un seul plan, très agité"""
    return any(v is not None and v[0] and v[1] > e[1] / 2 for v in (avant, apres))


class Entre:
    """Ce qui se passe entre deux images : on le cherche une fois, puis on en tire autant d'instants qu'on veut"""

    def __init__(self, a, b):
        """a, b : hauteur × largeur × 3 ou 4, de 0 à 255"""
        self.a, self.b = a.astype(np.float32), b.astype(np.float32)
        h, w = a.shape[:2]
        k = min(1, COTE / max(h, w))
        self.w, self.h = max(8, round(w * k)), max(8, round(h * k))
        self.P, self.Q = (etages(taille(gris(q), self.w, self.h)) for q in (self.a, self.b))
        self.pareil = float(np.abs(self.P[0] - self.Q[0]).max()) < 1.5      # deux fois la même image : rien à chercher
        self.coupe, self.fondu, self.reste = False, False, 0.0
        if self.pareil:
            return
        self.Q = eclaire(self.P, self.Q)
        self.f, self.r = mouvement(self.P, self.Q), mouvement(self.Q, self.P)
        self.pf, self.pr = accord(self.f, self.r), accord(self.r, self.f)
        self.perdu = float((boite(np.minimum(self.pf, self.pr), 3) < .3).mean())
        self.reste = self.ecart()
        self.coupe = self.perdu > COUPE and self.reste > 12

    def emporte(self):
        """Tout a bougé trop vite, mais c'est bien le même plan : un fondu vaut mieux qu'une image répétée, et qu'un mouvement inventé"""
        self.coupe, self.fondu = False, True

    def ecart(self):
        """La différence qui reste entre les deux images une fois le mouvement compris"""
        y, x = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        return float(np.abs(lit(self.Q[0], x + self.f[0], y + self.f[1]) - self.P[0]).mean())

    def a_l_instant(self, t):
        """L'image à l'instant t, de 0 (la première) à 1 (la seconde)"""
        if self.pareil or t <= .001:
            return self.a
        if t >= .999:
            return self.b
        if self.coupe:                                  # le plan a changé : rien à inventer
            return self.a if t < .5 else self.b
        if self.fondu:
            return self.a * (1 - t) + self.b * t
        H, W = self.a.shape[:2]
        d, e, part = self.cartes(t)
        g = lambda v: taille(v, W, H)
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        kx, ky, part = W / self.w, H / self.h, g(part)[..., None]
        A = lit(self.a, x - g(d[0]) * kx * t, y - g(d[1]) * ky * t)
        B = lit(self.b, x - g(e[0]) * kx * (1 - t), y - g(e[1]) * ky * (1 - t))
        return A * (1 - part) + B * part

    def cartes(self, t):
        """À l'instant t, en petit : le mouvement vu depuis la première image, vu depuis la seconde, et la part de la seconde, de 0 à 1"""
        y, x = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        d, e = pousse(self.f, self.pf, t), pousse(self.r, self.pr, 1 - t)
        ka = lit(self.pf, x - d[0] * t, y - d[1] * t)   # ce que montre la première est-il encore là dans la seconde ?
        kb = lit(self.pr, x - e[0] * (1 - t), y - e[1] * (1 - t))
        dedans = lambda X, Y: ((X > -.5) & (X < self.w - .5) & (Y > -.5) & (Y < self.h - .5)) * .999 + .001
        # un même endroit, vu par les deux : d'accord, on mélange ; sinon celle qui le voit vraiment l'emporte
        pa, pb = (1 - t) * (.03 + ka) * dedans(x - d[0] * t, y - d[1] * t), t * (.03 + kb) * dedans(x - e[0] * (1 - t), y - e[1] * (1 - t))
        return d, e, boite(pb / (pa + pb), 1)
