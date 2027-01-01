"""Ce que la carte calcule à la place de Blender pour habiller un morceau : la taille de l'image, ses sommets, ses nombres, et les étapes dans l'ordre."""
import math
import numpy as np
from . import lit_flou_image, lit_video, recettes_2d as recettes, refus_2d as refus
from .moteur_2d import LARGE

PX = 100.0                                              # pixels de la compo pour une unité (comp.py)
PLUS, DOUX = 2048, 256                                  # points de côté, au plus, d'une matière sans image ; bien moins quand rien n'y est fin
FINE, TIRAGE = 4, 8                                     # lectures par point et par côté : pour un bord net, pour ce que Blender tire au hasard à chaque échantillon

PLANCHE = .75 * 8192 ** 2                               # la carte range toutes les images d'un dessin sur une planche de 8192 points de côté ; au-delà, elle en oublie sans le dire


def tient(images, points, autres=0):
    """→ leur surface. Lève Refus si ces images ne tiennent pas ensemble sur la planche. images : [(calcul, rang de sa place ou None)] ; points : de l'écran, pour une unité de chaque place"""
    n = float(autres)
    for c, k in images:
        fin = c.w / max(c.matrice[0] * c.w, 1e-6) / max(points[k], 1e-6) if k is not None else 1.0      # points de l'image par point de l'écran : le moteur en prend une réduction
        n += c.w * c.h / 4 ** max(0, round(math.log2(max(fin, 1e-6))))
    if n > PLANCHE:
        refus.non("trop de grandes images à la fois pour la carte graphique")
    return n


def carre(taille):
    """Une image entière, droite, sur tous ses pixels"""
    S = np.zeros((6, LARGE), np.float32)
    c = np.array([(0, 0), (1, 0), (0, 1), (0, 1), (1, 0), (1, 1)], float)
    S[:, 0:2], S[:, 2:4], S[:, 20] = c * taille, np.stack([c[:, 0], 1 - c[:, 1]], 1), 1
    return S


class Calcul:
    """La matière d'un habit, prête pour la carte. Lève Refus si elle emploie ce que recettes.py ne sait pas écrire"""

    def __init__(self, habit, clarte=False):
        self.habit, self.o, q = habit, habit.o, habit.morceau
        self.recette = recettes.Recette(self.o, q.marques, habit.couleur, habit.varies, "clarte" if clarte else "couleur", habit.doux)
        R = [r for r in (self.recette.avant, self.recette) if r]
        self.maille = q.surface if any(r.places for r in R) or q.uv is None and any("e.uv" in r.code for r in R) else None
        if self.maille is None and (any(r.places for r in R) or q.uv is None and any("e.uv" in r.code for r in R)):
            refus.non("sa surface porte une valeur que l'essai n'a pas gardée", self.o)
        self.images = [c for r in R for c in r.images if c != "avant"]
        self.photo = bool(self.images) and self.maille is None      # une image droite se lit exactement sur ses pixels
        if self.photo:
            _images, self.w, self.h, _i, _t, self.matrice = habit._cadre()
        else:
            self.plus = PLUS if self.images or any(r.nette or r.bruite or "nuages(" in r.code for r in R) else DOUX
            self._taille(PX)
        self.palier = None
        self.sommets = self._sommets(q)
        if self.recette.avant and self.maille:          # l'image s'adoucit avant d'être tordue
            r = self.recette.avant
            if r.places or "e.cadre" in r.code or "e.ou" in r.code:
                refus.non("image floue et tordue dont les couleurs dépendent de la place", self.o)
            self.droite = habit.lecture.taille(self._noeud(self.images[0])), carre(self.images and habit.lecture.taille(self._noeud(self.images[0])))

    def _taille(self, k):
        """La taille de l'image pour k points par unité du calque"""
        x0, y0, x1, y1 = self.habit.morceau.image
        l, h = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
        k = min(k, self.plus / max(l, h))
        self.w, self.h = max(8, int(np.ceil(l * k))), max(8, int(np.ceil(h * k)))
        self.matrice = (l / self.w, 0, 0, -h / self.h, x0, y1)

    def regle(self, points):
        """Assez fine pour l'écran, et pas plus : points de l'écran pour une unité du calque, par paliers. → vrai si elle vient de changer"""
        p = None if self.photo else math.ceil(2 * math.log2(max(points, 1) / PX) - .2)
        if p == self.palier:
            return False
        self.palier, avant = p, (self.w, self.h)
        self._taille(PX * 2 ** (p / 2))
        self.sommets[:, 0:2] *= np.divide((self.w, self.h), avant)
        return avant != (self.w, self.h)

    def _sommets(self, q):
        """Trois par triangle : place dans l'image, uv, cadre, où, puis ce que porte la surface"""
        x0, y0, x1, y1 = q.cadre
        a, b, c, d, e, f = self.matrice
        if self.maille is None:
            P = np.array([(0, 0), (1, 0), (0, 1), (0, 1), (1, 0), (1, 1)], float) * (self.w, self.h)
            ou = np.stack([a * P[:, 0] + c * P[:, 1] + e, b * P[:, 0] + d * P[:, 1] + f], 1)
            if q.uv is None:
                uv = np.zeros((6, 2))
            elif self.images:                           # exactement au milieu de chaque pixel
                uv = np.stack([P[:, 0] / self.w, 1 - P[:, 1] / self.h], 1)
            else:
                uv = ou @ q.uv[:, :2].T + q.uv[:, 2]
            porte = np.zeros((6, 0))
        else:
            ou, uv, porte = self.maille.triangles([p for r in (self.recette.avant, self.recette) if r for p in r.places])
            P = (ou - (e, f)) / (a, d)
        S = np.zeros((len(P), LARGE), np.float32)
        S[:, 0:2], S[:, 2:4], S[:, 4:6], S[:, 6:8] = P, uv, (ou - (x0, y0)) / (max(x1 - x0, 1e-9), max(y1 - y0, 1e-9)), q.chez(ou)
        S[:, 8:8 + porte.shape[1]], S[:, 20] = porte, 1
        return S

    def _noeud(self, cle):
        return next(n for n in self.habit.m.node_tree.nodes if n.name == cle[1])

    def _film(self, cle):
        image = cle[2]
        if image.source not in lit_video.SORTES:
            return image.session_uid, 0
        return image.session_uid, lit_video.numero(self._noeud(cle))

    def etapes(self, compo, n, vue=None):
        """vue : la part d'écran où la calculer directement, pour un calque penché (lit_perspective.py). → (de quoi savoir si l'image a changé, [les ordres à donner au moteur pour la refaire dans l'image numéro n])"""
        r, out, cle = self.recette, [], []
        vues = [self._film(c) for c in self.images]
        rangs = {}
        for c, montre in zip(self.images, vues):
            k = compo._numero(("source", self.o.session_uid if montre[1] else 0, c[1] if montre[1] else "", montre[0]))
            rangs[c] = k
            out.append(("source", k, montre, c, self.habit))
        if r.avant:
            nette, floue = compo._numero(("nette", n)), compo._numero(("floue", n))
            q = self._calcul(nette, r.avant, rangs, cle)
            if self.maille:
                q = "calcul", nette, self.droite[0], (1, 0, 0, 1, 0, 0), *q[4:7], self.droite[1], q[8], True, False, False
            out.append(q)
            L, tendu = r.flou
            ecart = lit_flou_image.ecart(self.o, L)
            cle.append(ecart)
            out.append(("floute", floue, nette, ecart, tendu, True))
            rangs["avant"] = floue
        out.append(self._calcul(n, r, rangs, cle, vue))
        return (vues, cle), out

    def _calcul(self, n, r, rangs, cle, vue=None):
        V = r.valeurs()
        cle.append(V.tobytes())
        finesse = TIRAGE if r.bruite else FINE if r.nette else 1
        lues = [(rangs[c], int(c == "avant")) for c in r.images]
        if vue:
            if self.images:
                finesse = max(finesse, vue.finesse(self.sommets, self.habit.lecture.taille(self._noeud(self.images[0]))))
            return "calcul", n, vue.taille, vue.matrice, r.code, V, lues, vue.pose(self.sommets), finesse, False, self.maille is not None, bool(r.places)
        return "calcul", n, (self.w, self.h), self.matrice, r.code, V, lues, self.sommets, finesse, self.photo, self.maille is not None, bool(r.places)
