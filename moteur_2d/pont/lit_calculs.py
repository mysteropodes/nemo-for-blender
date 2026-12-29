"""Ce que la carte calcule à la place de Blender pour habiller un morceau : la taille de l'image, ses sommets, ses nombres, et les étapes dans l'ordre."""
import numpy as np
try:
    from . import lit_flou_image, lit_video, recettes, refus
    from .moteur import LARGE
except ImportError:                                     # lancé par un script, hors d'un paquet
    import lit_flou_image
    import lit_video
    import recettes
    import refus
    from moteur import LARGE

PX = 100.0                                              # pixels de la compo pour une unité (comp.py)
PLUS, DOUX = 2048, 256                                  # points de côté, au plus, d'une matière sans image ; bien moins quand rien n'y est fin
FINE, TIRAGE = 4, 8                                     # lectures par point et par côté : pour un bord net, pour ce que Blender tire au hasard à chaque échantillon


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
        x0, y0, x1, y1 = q.cadre
        if self.images and q.uv is not None and self.maille is None:
            _images, self.w, self.h, _i, _t, self.matrice = habit._cadre()
        else:
            l, h = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
            plus = PLUS if self.images or any(r.nette or r.bruite or "nuages(" in r.code for r in R) else DOUX
            fin = max([PX, *(max(np.divide(habit.lecture.taille(self._noeud(c)), (l, h))) for c in self.images)])     # assez fin pour ne rien perdre de l'image
            k = min(fin, plus / max(l, h))
            self.w, self.h = max(8, int(np.ceil(l * k))), max(8, int(np.ceil(h * k)))
            self.matrice = (l / self.w, 0, 0, -h / self.h, x0, y1)
        self.sommets = self._sommets(q)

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
        S[:, 0:2], S[:, 2:4], S[:, 4:6], S[:, 6:8] = P, uv, (ou - (x0, y0)) / (max(x1 - x0, 1e-9), max(y1 - y0, 1e-9)), ou
        S[:, 8:8 + porte.shape[1]] = porte
        return S

    def _noeud(self, cle):
        return next(n for n in self.habit.m.node_tree.nodes if n.name == cle[1])

    def _film(self, cle):
        image = cle[2]
        if image.source not in lit_video.SORTES:
            return image.session_uid, 0
        return image.session_uid, lit_video.numero(self._noeud(cle))

    def etapes(self, compo, n):
        """→ (de quoi savoir si l'image a changé, [les ordres à donner au moteur pour la refaire dans l'image numéro n])"""
        r, out, cle = self.recette, [], []
        vues = [self._film(c) for c in self.images]
        rangs = {}
        for c, vue in zip(self.images, vues):
            k = compo._numero(("source", self.o.session_uid if vue[1] else 0, c[1] if vue[1] else "", vue[0]))
            rangs[c] = k
            out.append(("source", k, vue, c, self.habit))
        if r.avant:
            nette, floue = compo._numero(("nette", n)), compo._numero(("floue", n))
            out.append(self._calcul(nette, r.avant, rangs, cle))
            L, tendu = r.flou
            ecart = lit_flou_image.ecart(self.o, L)
            cle.append(ecart)
            out.append(("floute", floue, nette, ecart, tendu))
            rangs["avant"] = floue
        out.append(self._calcul(n, r, rangs, cle))
        return (vues, cle), out

    def _calcul(self, n, r, rangs, cle):
        V = r.valeurs()
        cle.append(V.tobytes())
        finesse = TIRAGE if r.bruite else FINE if r.nette else 1
        lues = [(rangs[c], int(c == "avant")) for c in r.images]
        photo = self.maille is None and bool(self.images)
        return "calcul", n, (self.w, self.h), self.matrice, r.code, V, lues, self.sommets, finesse, photo, self.maille is not None, bool(r.places)
