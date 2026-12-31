"""Ce qui brûle dans l'effet Feu : un foyer posé sur le calque, ou la forme du calque. Rien de Blender ici. Mêmes unités que fx_feu_fluide.py.
Appelé avec des places et une heure, un foyer dit ce qu'il fait à chaque point : souffle en x, souffle en y, chaleur, gaz qui se dilatent."""
import numpy as np
from .fx_feu_fluide import F, bruit, lisse, lit

LANGUES = 6


def amont(B, dx, dy):
    """La boîte B, agrandie de ce qu'il faut pour regarder en amont"""
    m = 0 if dx is None else max(float(abs(dx).max()), float(abs(dy).max()))
    return B[0] - m, B[1] - m, B[2] + m, B[3] + m


class Foyer:
    # Six langues de feu posées sur une boule. Chacune se promène, s'allume et s'étouffe à son rythme ; c'est l'air qui les mélange, rien n'est une forme fixe

    vie = monte = 1.0                                   # durée de sa flamme, et force avec laquelle elle monte

    def __init__(self, taille=1.0, graine=1):
        self.k, self.g = max(taille, .05), graine * 1.7
        self.c, self.va = np.zeros(2), np.zeros(2)
        self.trait = np.zeros(2)

    def place(self, x, y, vx, vy, dt):
        self.c, self.va, self.trait = np.array([x, y]), np.array([vx, vy]), np.array([-vx * dt, -vy * dt])

    def boite(self):
        r = .16 * self.k + float(np.hypot(*self.trait))
        return self.c[0] - r, self.c[1] - r, self.c[0] + r, self.c[1] + r

    def _langue(self, i, t):
        s, t = np.sin, t + self.g
        x = (i - 2.5) * .013 + .009 * s(t * (1.7 + .31 * i) + i * 2.1)
        y = -.036 + 11 * x * x + .013 * s(t * (1.1 + .23 * i) + i * 4.3)
        pulse = s(t * (2.1 + .53 * i) + i * 4.7) + .6 * s(t * (5.3 - .41 * i) + i * 1.9)
        force = lisse(-1.1, .9, pulse + (.75 if i in (2, 3) else 0))
        rafale = max(s(t * (1.3 + .37 * i) + i * 3.3), 0.0) ** 3
        return x, y, float(force), x * 12 + 1.5 * rafale * s(i * 2.4 + t * .7), -.7 - .7 * rafale

    def __call__(self, x, y, t, dx=None, dy=None):
        """Tout se calcule dans la petite boîte autour du foyer ; ailleurs, rien. dx, dy : regarder un peu en amont de chaque place"""
        out = [np.zeros(x.shape, F) for _ in range(4)]
        x0, y0, x1, y1 = amont(self.boite(), dx, dy)
        X, Y = x[0], y[:, 0]
        a, b, c, d = np.searchsorted(Y, y0), np.searchsorted(Y, y1), np.searchsorted(X, x0), np.searchsorted(X, x1)
        if a >= b or c >= d:
            return out
        s, k = np.s_[a:b, c:d], F(1 / self.k)
        px, py = x[s], y[s]
        if dx is not None:
            px, py = px - dx[s], py - dy[s]
        px, py = (px - F(self.c[0])) * k, (py - F(self.c[1])) * k
        tx, ty = (float(q) / self.k for q in self.trait)
        long = max(tx * tx + ty * ty, 1e-8)
        rag = F(.75) + F(.5) * bruit(px * 70 + F(t * .8 + 40), py * 70 + F(t * 2.2 + 40))
        U, V, C, G = 0, 0, 0, 0
        for i in range(LANGUES):
            lx, ly, force, su, sv = self._langue(i, t)
            rx, ry = px - F(lx), py - F(ly)
            q = np.clip((rx * F(tx) + ry * F(ty)) / F(long), 0, 1)      # un geste vif étire la source au lieu de semer des perles
            rx, ry = rx - F(tx) * q, (ry - F(ty) * q) * F(.85)
            d2 = rx * rx + ry * ry
            chaud = (1 - lisse(F(.007), F(.0255), np.sqrt(d2) / rag)) * F(force)
            C, G, e = np.maximum(C, chaud), G + chaud, np.exp(d2 * F(-2600)) * F(force)
            U, V = U + e * F(su), V + e * F(sv)
        lit_ = (1 - lisse(F(.012), F(.040), np.sqrt((px * F(.85)) ** 2 + ((py + F(.030)) * F(1.5)) ** 2) / rag)) * F(.62)      # un lit de braises tient le feu quand les langues s'étouffent
        for o, q in zip(out, (U, V, np.maximum(C, lit_), np.minimum(G, F(1.6)))):
            o[s] = q
        return out

    def pres(self, x, y):
        return np.exp(((x - F(self.c[0])) ** 2 + (y - F(self.c[1])) ** 2) * F(-130 / self.k ** 2))

    def entraine(self, x, y, u, v, dt):
        """Le foyer entraîne l'air autour de lui"""
        vite = float(np.hypot(*self.va))
        if vite < 1e-3:
            return
        m = (1 - lisse(F(.03 * self.k), F(.075 * self.k), np.hypot(x - F(self.c[0]), y - F(self.c[1])))) * F(min(vite * 1.6, 1) * min(dt * 7, 1))
        u += (F(self.va[0] * .75) - u) * m
        v += (F(self.va[1] * .75) - v) * m

    def nait(self, a, b):
        return self.c[0] + (a - .5) * .07 * self.k, self.c[1] - (.02 + b * .06) * self.k


class Forme:
    # La forme du calque qui brûle : son contour, ou toute sa surface. Des langues y naissent au hasard, montent et s'étouffent.
    # masque(numéro) → la forme à cette image, de 0 à 1, sur une grille de « pas » de côté qui commence en haut à gauche, à y = -dessus

    def __init__(self, pas, dessus, taille=1.0, graine=1, plein=False):
        self.vie, self.monte = (.62, .6) if plein else (.5, .55)       # un feu plus large monte plus vite : on le retient, pour que la forme se lise
        self.pas, self.dessus, self.k, self.g, self.plein = pas, dessus, max(taille, .05), graine * 7.3, plein
        self.prend = .38 if plein else .46              # plus haut : des langues plus rares
        self.m = self.bord = self.tour = None
        self.va, self.vide = np.zeros(2), True

    def place(self, m, vx, vy):
        """m : la forme ; vx, vy : sa vitesse"""
        self.va = np.array([vx, vy])
        if m is self.m:
            return
        self.m = m
        n = max(1, round(.006 * self.k / self.pas))
        doux = floue(m, n)
        self.bord = m * F(1) if self.plein else np.clip(doux * (1 - doux) * F(4.4), 0, 1)
        self.tour = np.clip(floue(m, n * 4) * F(1.6), 0, 1)
        L, C = np.flatnonzero(self.tour.max(1) > .004), np.flatnonzero(self.tour.max(0) > .004)
        self.vide = not len(L)
        if not self.vide:
            p = self.pas
            self.cadre = C[0] * p, L[0] * p - self.dessus, (C[-1] + 1) * p, (L[-1] + 1) * p - self.dessus
            j, i = np.nonzero(self.bord > .5) if (self.bord > .5).any() else np.nonzero(self.bord >= self.bord.max())
            self.points = (i + .5) * p, (j + .5) * p - self.dessus

    def boite(self):
        return (0, 0, 0, 0) if self.vide else self.cadre

    def lit(self, g, x, y):
        return lit((g,), x / F(self.pas) - F(.5), (y + F(self.dessus)) / F(self.pas) - F(.5))[0]

    def __call__(self, x, y, t, dx=None, dy=None):
        out = [np.zeros(x.shape, F) for _ in range(4)]
        if self.vide:
            return out
        x0, y0, x1, y1 = amont(self.cadre, dx, dy)
        X, Y = x[0], y[:, 0]
        a, b, c, d = np.searchsorted(Y, y0), np.searchsorted(Y, y1), np.searchsorted(X, x0), np.searchsorted(X, x1)
        if a >= b or c >= d:
            return out
        s = np.s_[a:b, c:d]
        px, py, t = x[s], y[s], t + self.g
        if dx is not None:
            px, py = px - dx[s], py - dy[s]
        m, f = self.lit(self.bord, px, py), 1 / self.k
        large = bruit(px * F(21 * f) + F(t * .55), py * F(17 * f) + F(t * 1.25))      # où ça prend : des foyers qui se promènent
        fin = bruit(px * F(64 * f) + F(40 - t * .9), py * F(52 * f) + F(t * 3.1))
        q = m * lisse(F(self.prend), F(self.prend + .3), large * F(.72) + fin * F(.34))
        out[0][s] = q * (bruit(px * F(30 * f) + 9, py * F(9 * f) + F(t * 1.9)) - F(.5)) * F(1.6)
        out[1][s] = q * F(-.55)
        out[2][s] = np.maximum(q * F(.7 if self.plein else 1), m * F(.16 if self.plein else .05))       # la forme entière reste chaude : le feu repart toujours d'elle. Toute une surface à fond serait une plaque blanche
        out[3][s] = q * F(.35)
        return out

    def pres(self, x, y):
        return None if self.vide else self.lit(self.tour, x, y)

    def entraine(self, x, y, u, v, dt):
        """La forme entraîne l'air autour d'elle"""
        vite = float(np.hypot(*self.va))
        if vite < 1e-3 or self.vide:
            return
        m = self.lit(self.tour, x, y) * F(min(vite * 1.6, 1) * min(dt * 7, 1))
        u += (F(self.va[0] * .75) - u) * m
        v += (F(self.va[1] * .75) - v) * m

    def nait(self, a, b):
        if self.vide:
            return np.full_like(a, -9), np.full_like(b, -9)
        n = (a * (len(self.points[0]) - 1)).astype(int)
        return self.points[0][n], self.points[1][n]


def floue(g, n):
    """Moyenne des voisins à n cases, deux fois de suite dans chaque sens"""
    for _ in range(2):
        for axe in (0, 1):
            c = np.cumsum(np.pad(g, [(n + 1, n) if a == axe else (0, 0) for a in (0, 1)], "edge"), axis=axe, dtype=np.float64)
            haut, bas = (np.take(c, np.arange(k, k + g.shape[axe]), axis=axe) for k in (2 * n + 1, 0))
            g = ((haut - bas) / (2 * n + 1)).astype(F)
    return g


def tache(P, forme, pas, dessus):
    """Des points semés serrés sur la forme → son masque. P : (n, 2), en hauteurs de compo"""
    h, w = forme
    i, j = np.floor(P[:, 0] / pas).astype(int), np.floor((P[:, 1] + dessus) / pas).astype(int)
    on = (i >= 0) & (i < w) & (j >= 0) & (j < h)
    m = np.zeros((h, w), F)
    m[j[on], i[on]] = 1
    return m
