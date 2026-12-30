"""Dessiner le mode Edit en points d'interface, y vers le bas, comme il se mesure. Les formes, puis les images, puis les mots : « couche » les envoie dans cet ordre"""
import math
from contextlib import contextmanager
from . import gfx, vitrine_images
from .style import rgb

SOMBRE = .075                                           # le fond du mode Edit


def lineaire(v):
    return ((v + .055) / 1.055) ** 2.4 if v > .04045 else v / 12.92


class Plume:
    def __init__(self, W, H, u):
        self.W, self.H, self.u, self.a = W, H, u, 1.0
        self.p, self.images, self.mots = gfx.Pen(), {}, []

    def c(self, h, a=1.0):
        """L'éditeur de nœuds réencode les couleurs, comme la vue"""
        q = rgb(h) if isinstance(h, str) else h
        if a < 1 and (v := max(q[:3])) > SOMBRE + .1:       # le mélange aussi se fait dans l'autre échelle : un voile clair y paraîtrait bien plus fort
            a = (lineaire(SOMBRE + (v - SOMBRE) * a) - lineaire(SOMBRE)) / (lineaire(v) - lineaire(SOMBRE))
        return (*map(lineaire, q[:3]), a * self.a)

    def _r(self, r):
        x, y, w, h = r
        return x * self.u, (self.H - y - h) * self.u, (x + w) * self.u, (self.H - y) * self.u

    def pt(self, q):
        return q[0] * self.u, (self.H - q[1]) * self.u

    def rect(self, r, fond, a=1.0, rayon=0, bord=None, gros=0.0, ab=1.0):
        if r[2] > 0 and r[3] > 0:
            self.p.rect(*self._r(r), self.c(fond, a) if fond else (0, 0, 0, 0), rayon * self.u, self.c(bord, ab) if bord else None, gros * self.u if bord else 0)

    def rond(self, x, y, r, fond, bord=None, gros=0.0, a=1.0):
        self.p.dot(*self.pt((x, y)), r * self.u, self.c(fond, a), self.c(bord) if bord else None, gros * self.u if bord else 0)

    def trait(self, P, c, gros=1.0, ferme=False, a=1.0):
        self.p.line([self.pt(q) for q in P], self.c(c, a), gros * self.u, ferme)

    def tiret(self, r, c, gros=1.4, long=7, vide=5, a=1.0):
        """Un cadre en pointillé"""
        x, y, w, h = r
        for (ax, ay), (bx, by) in (((x, y), (x + w, y)), ((x + w, y), (x + w, y + h)), ((x + w, y + h), (x, y + h)), ((x, y + h), (x, y))):
            n = math.hypot(bx - ax, by - ay)
            k = max(1, min(160, int(n / (long + vide))))
            for i in range(k):
                s, e = i / k, (i + long / (long + vide)) / k
                P = (ax + (bx - ax) * s, ay + (by - ay) * s), (ax + (bx - ax) * e, ay + (by - ay) * e)
                if any(-20 < q[0] < self.W + 20 and -20 < q[1] < self.H + 20 for q in P):
                    self.trait(P, c, gros, a=a)

    def tri(self, a, b, c, fond, al=1.0):
        self.p.tri(self.pt(a), self.pt(b), self.pt(c), self.c(fond, al))

    def icone(self, genre, x, y, t, c, gros=1.3):
        gfx.icon(self.p, genre, *self.pt((x, y)), t * self.u, self.c(c), gros * self.u)

    def image(self, tex, ou, r):
        self.images.setdefault((id(tex), self.a), (tex, []))[1].append((ou, *self._r(r)))

    def mot(self, s, x, y, large, c="ECEAE7", t=11, a=1.0, centre=False):
        """Un mot, centré en hauteur sur y ; coupé s'il dépasse. large 0 : autant qu'il veut"""
        if large and large < 10:
            return
        if large and (len(s) * t * .3 > large or self.large(s, t) > large):
            s = gfx.fit(s, t * self.u, large * self.u)
        q = self.pt((x, y))
        self.mots.append((q[0], q[1] - t * .36 * self.u, s, t * self.u, self.c(c, a), centre))

    def large(self, s, t):
        return gfx.width(s, t * self.u) / self.u

    def couche(self):
        self.p.flush()
        for (_i, a), (tex, L) in self.images.items():
            vitrine_images.draw(tex, L, 0, a, True)
        for x, y, s, t, c, centre in self.mots:
            gfx.text(x, y, s, t, c, center=centre)
        self.images, self.mots = {}, []

    @contextmanager
    def dedans(self, r):
        """Ce qui se dessine ici ne déborde pas de ce rectangle"""
        self.couche()
        x0, y0, x1, y1 = self._r((max(0, r[0]), max(0, r[1]), 0, 0))[0], self._r((0, min(self.H, r[1] + r[3]), 0, 0))[1], min(self.W, r[0] + r[2]) * self.u, (self.H - max(0, r[1])) * self.u
        with gfx.clip(x0, y0, max(x0 + 1, x1), max(y0 + 1, y1)):
            yield
            self.couche()


def seconde(t, pas=1.0):
    t = max(0, t)
    if pas < 1:
        return f"{t:.1f}"
    return f"{int(t // 60)}:{int(t % 60):02d}"
