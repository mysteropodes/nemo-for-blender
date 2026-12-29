"""Le moteur 2D, vu de Python : l'enveloppe du contrat (CONTRAT.md)."""
import ctypes as C
import os
import numpy as np

U, F, P = C.c_uint32, C.c_float, C.c_void_p
PORTES = (("nm2_ouvre", P, (U, U)), ("nm2_erreur", U, (P, U)), ("nm2_carte", U, (P, P, U)), ("nm2_fond", None, (P, F, F, F, F)),
          ("nm2_forme", C.c_int32, (P, U, U, P, P, U)), ("nm2_largeurs", C.c_int32, (P, U, U, P)), ("nm2_ajoute", C.c_int32, (P, F, U)), ("nm2_moyenne", C.c_int32, (P, P)),
          ("nm2_peinture", C.c_int32, (P, U, U, U, P, U, P)), ("nm2_image", C.c_int32, (P, U, P, P, P)), ("nm2_ferme", None, (P,)))
CALQUE = np.dtype([("forme", "<u4"), ("mode", "<u4"), ("opacite", "<f4"), ("couleur", "<f4", 3), ("matrice", "<f4", 6), ("genre", "<u4"), ("rayon", "<f4"), ("peinture", "<u4"), ("tendu", "<u4")])
assert CALQUE.itemsize == 64
PLEIN, FLOU, LUEUR, OUVRE, FERME, PHOTO, DOUX = range(7)                # les genres d'un calque
LUMIERE, GARDE, PERCE, PLUS_GRAND, UN_SEUL = range(32, 37)      # les modes du moteur, après ceux du kit
TEMPS = ("preparation", "dessin", "retour", "total")


class Erreur(RuntimeError):
    pass


class Moteur:
    """Une image de sortie d'une taille donnée. À fermer, ou à employer avec « with »"""

    def __init__(self, bibliotheque, largeur, hauteur):
        self._m, self._b = None, C.CDLL(os.path.abspath(bibliotheque))
        for nom, rend, prend in PORTES:
            f = getattr(self._b, nom)
            f.restype, f.argtypes = rend, prend
        self.largeur, self.hauteur = largeur, hauteur
        self.sortie, self.temps = np.zeros((hauteur, largeur, 4), np.uint8), np.zeros(4, np.float64)
        self._m = self._b.nm2_ouvre(largeur, hauteur)
        if not self._m:
            raise Erreur(self.erreur() or "la carte graphique ne convient pas")

    def _texte(self, appel, *avant):
        t = C.create_string_buffer(1024)
        appel(*avant, t, len(t))
        return t.value.decode("utf-8", "replace")

    def erreur(self):
        return self._texte(self._b.nm2_erreur)

    def carte(self):
        return self._texte(self._b.nm2_carte, self._ouvert())

    def _ouvert(self):
        if not self._m:
            raise Erreur("moteur fermé")
        return self._m

    def _verifie(self, code):
        if code:
            raise Erreur(f"{self.erreur() or 'erreur sans message'} ({code})")

    def fond(self, r, v, b, a=1.0):
        self._b.nm2_fond(self._ouvert(), r, v, b, a)

    def forme(self, numero, tailles, points, regle=0, largeurs=None):
        """largeurs : celle du bord progressif à chaque point, plus de zéro vers l'extérieur (genre DOUX)"""
        tailles, points = np.ascontiguousarray(tailles, np.uint32), np.ascontiguousarray(points, np.float32)
        if points.size != 2 * int(tailles.sum()):
            raise ValueError("le nombre de points ne va pas avec les tailles")
        self._verifie(self._b.nm2_forme(self._ouvert(), numero, len(tailles), tailles.ctypes.data, points.ctypes.data, regle))
        if largeurs is not None:
            largeurs = np.ascontiguousarray(largeurs, np.float32)
            self._verifie(self._b.nm2_largeurs(self._ouvert(), numero, len(largeurs), largeurs.ctypes.data))

    def peinture(self, numero, pixels, matrice, droite=False, reduit=False):
        """Une image (hauteur, largeur, 4) pour remplir des formes, première ligne en haut ; matrice : d'un de ses pixels au repère de la forme.
        droite : couleurs non multipliées par l'opacité ; sinon multipliées en linéaire puis codées en sRGB. reduit : elle pourra être montrée bien plus petite"""
        pixels, matrice = np.ascontiguousarray(pixels, np.uint8), np.array(matrice, np.float32)
        self._verifie(self._b.nm2_peinture(self._ouvert(), numero, pixels.shape[1], pixels.shape[0], pixels.ctypes.data, droite + 2 * reduit, matrice.ctypes.data))

    def image(self, calques, rapporte=True):
        """Dessine. → l'image (hauteur, largeur, 4), le même tableau à chaque fois, ou None ; les durées sont dans temps"""
        if calques.dtype.itemsize != CALQUE.itemsize or not calques.flags.c_contiguous:
            raise ValueError("tableau de calques qui ne suit pas le contrat")
        self._verifie(self._b.nm2_image(self._ouvert(), len(calques), calques.ctypes.data, self.sortie.ctypes.data if rapporte else None, self.temps.ctypes.data))
        return self.sortie if rapporte else None

    def ajoute(self, poids, neuf):
        """L'image qui vient d'être dessinée compte pour ce poids dans la moyenne. neuf : la moyenne repart de rien"""
        self._verifie(self._b.nm2_ajoute(self._ouvert(), poids, neuf))

    def moyenne(self, rapporte=True):
        """→ la moyenne des images ajoutées, rangée comme par image()"""
        self._verifie(self._b.nm2_moyenne(self._ouvert(), self.sortie.ctypes.data if rapporte else None))
        return self.sortie if rapporte else None

    def ferme(self):
        if self._m:
            self._b.nm2_ferme(self._m)
            self._m = None

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        self.ferme()
