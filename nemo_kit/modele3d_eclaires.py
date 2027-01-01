"""Les calques à plat qu'une lampe éclaire (eclairage.py), dans l'aperçu : le moteur 2D les dessine dans leur pleine couleur, puis les multiplie par une image de la lumière qu'ils reçoivent.
Cette image, le moteur 3D la calcule sur un carré blanc posé à la place du calque, ombres comprises : 1 redonne la pleine couleur, et ce qui dépasse éclaircit."""
import numpy as np
from . import lit_effets, modele3d_mailles as mailles, modele3d_matieres as matieres, refus_2d as refus
from .moteur_2d import FERME, OUVRE, PLEIN
from .moteur_3d import POINT

COINS = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], np.float32)
GRIS = (.5, .5, .5)
FORT = 1.05                                             # un peu plus clair que le blanc ne se remarque pas
NOIR = .01                                              # une ombre portée plus claire serait éclairée elle aussi, à tort


class Carre:
    """Un carré blanc d'une unité de côté, tourné vers +Z"""

    def __init__(self):
        P = self.points = np.zeros(4, POINT)
        P["p"], P["n"], P["poids"][:, 0] = COINS, (0, 0, 1), 65535
        self.morceaux = [(0, np.array([(0, 1, 2), (0, 2, 3)], np.uint32))]


class Eclaires:
    def __init__(self, compo, magasin):
        self.compo, self.magasin, self.vus = compo, magasin, []
        if not compo.eclaires:
            return
        if compo.pile:
            refus.non("un calque éclairé avec un calque d'effets, ou un dossier d'un bloc")
        k, c = refus.kit("eclairage"), refus.kit("caches")
        for o in compo.calques_kit:
            if any(q.mode == "LUMA" and any(k.est(x) for x in refus.kit("mattes_image").sources(q)) for q in c.live(o)):
                refus.non("découpé selon la clarté d'un calque éclairé", o)

    def _ombre(self, o):
        for i, k, _m in lit_effets.halos(o):
            if k == "glow" or k == "shadow" and max(o[refus.kit("fx_pile").prop(i, "couleur")][:3]) > NOIR:
                refus.non("calque éclairé, avec une lueur ou une ombre de couleur", o)

    def places(self, m3):
        """Les calques éclairés qui se voient → [(forme, matière, place, boîte)]"""
        c, out, self.vus = self.compo, [], []
        for j, o in enumerate(c.objets):
            if o not in c.eclaires or o.hide_render:
                continue
            self._ombre(o)
            B = np.array([q.cadre for q in c.formes_de(o)])
            a, b = B[:, :2].min(0), B[:, 2:].max(0)
            flou = max((4 * x.rayon() for x in (x for x, i in zip(c._lignes, c._maitres) if i == j) if x.rayon), default=0.0)
            ici = np.flatnonzero(c._maitres == j)
            marge = flou + .02 * (b - a).max() + .01
            M = np.array(o.matrix_world) @ np.array([[b[0] - a[0] + 2 * marge, 0, 0, a[0] - marge], [0, b[1] - a[1] + 2 * marge, 0, a[1] - marge], [0, 0, 1, c.hauteur_de(j)], [0, 0, 0, 1]])
            _f, L = self.magasin.forme(m3, ("carré", 0), Carre)
            couleur = self._couleur(c.tout[ici])
            clair = max(couleur) if couleur != GRIS else 1.0
            out.append((L[0][1], self._matiere(m3, o, couleur), M, mailles.COINS * (1, 1, 0) @ M[:3, :3].T + M[:3, 3]))
            self.vus.append((j, 1.055 * max(clair, .0031) ** (1 / 2.4) - .055))
        return out

    @staticmethod
    def _couleur(L):
        """Celle du calque, s'il en a une seule ; sinon une moyenne"""
        return GRIS if L["peinture"].any() or not (L["genre"] == PLEIN).any() else tuple(L["couleur"][np.argmax(L["genre"] == PLEIN)])

    def _matiere(self, m3, o, couleur):
        """Blanche : ce qu'il en reste sans lampe (eclairage.parts), et ce que les lampes y ajoutent"""
        k = refus.kit("eclairage")
        part = o[k.SUR] * (1 - o.get(k.AMB, 0.0) * .01)
        x, L = matieres.lis(None, o)
        x["couleur"][:3], x["emission"][:3], x["reste"] = part, 1 - part, (1, 0, 0, 0)
        x["prises"][0, :3] = couleur                     # le moteur en tient compte pour multiplier juste
        return self.magasin.matiere(m3, (o.session_uid, "éclairé"), (x, L))

    def lignes(self, calques, images, forte):
        """Ce qu'il faut glisser entre les lignes des calques. images(rang parmi les vus) → ses lignes de lumière ; forte(rang) → par combien elle multiplie, au plus → ([(avant quelle ligne, lignes)] qui ouvrent, et qui ferment)"""
        ouvrent, ferment, qui = [], [], self.compo.porteurs
        for n, (j, clair) in enumerate(self.vus):
            ici = np.flatnonzero(qui == j)
            L = images(n) if len(ici) else None
            if not L:
                continue
            if forte(n) * clair > FORT and self._a_moitie(calques[ici]):
                refus.non("calque à moitié effacé, et plus éclairé que sa pleine couleur", self.compo.objets[j])
            bord = np.zeros(2, calques.dtype)
            bord["genre"], bord["opacite"], bord["matrice"] = (OUVRE, FERME), 1, (1, 0, 0, 1, 0, 0)
            d, f = ici[0], ici[-1] + 1
            bord["mode"][0], calques["mode"][d] = calques["mode"][d], 0
            ouvrent.append((d, bord[:1]))
            ferment.append((f, np.concatenate([*L, bord[1:]])))
        return ouvrent, ferment

    @staticmethod
    def _a_moitie(L):
        """Blender mêle alors au fond une couleur plus claire que le blanc, que les images du moteur 2D ne gardent pas"""
        a = L["opacite"][L["genre"] == PLEIN]
        return bool(((a > .04) & (a < .96)).any())


def pose(ligne, trop):
    """La lumière se pose sur son calque sans changer sa transparence"""
    ligne["genre"], ligne["mode"] = PLEIN, refus.mode("COLOR_DODGE+" if trop else "MULTIPLY+")
    return ligne
