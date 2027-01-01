"""Le moteur 3D de l'aperçu, vu de Python : l'enveloppe de sa bibliothèque (moteur_3d/CONTRAT.md)."""
import ctypes as C
import os
import numpy as np
from . import moteur_2d
from .moteur_2d import Erreur

U, F, P = C.c_uint32, C.c_float, C.c_void_p
PORTES = (("nm3_ouvre", P, (U, U)), ("nm3_ferme", None, (P,)), ("nm3_erreur", U, (P, U)), ("nm3_carte", U, (P, P, U)), ("nm3_maille", C.c_int32, (P, U, U, P, U, P)),
          ("nm3_image", C.c_int32, (P, U, U, U, P, U)), ("nm3_matiere", C.c_int32, (P, U, P, P)), ("nm3_oublie", C.c_int32, (P, U)), ("nm3_ciel", C.c_int32, (P, U, U, P, F, P)),
          ("nm3_prepare", C.c_int32, (P, P, P, P, P, P, P, P, P)), ("nm3_tranche", C.c_int32, (P, C.c_int32, P, P)), ("nm3_lumiere", C.c_int32, (P, U, U, P, P)))
POINT = np.dtype([("p", "<f4", 3), ("n", "<f4", 3), ("uv", "<f4", 2), ("qui", "<u2", 4), ("poids", "<u2", 4)])
PLACE = np.dtype([("matrice", "<f4", (4, 4)), ("normale", "<f4", (3, 4)), ("os", "<u4", 3), ("opacite", "<f4")])
LAMPE = np.dtype([(n, "<f4", 4) for n in ("place", "axe", "droite", "couleur", "cone", "ombre")])
MATIERE = np.dtype([("couleur", "<f4", 4), ("emission", "<f4", 4), ("reste", "<f4", 4), ("images", "<u4"), ("devant", "<u4"), ("seuil", "<f4"), ("vide", "<u4"), ("prises", "<f4", (6, 8))])
VUE = np.dtype([("projection", "<f4", (4, 4)), ("oeil", "<f4", 4), ("tour", "<f4", (3, 4)), ("sh", "<f4", (4, 4)), ("force", "<f4", 4)])
PLEIN, RECOIT, OMBRE, EFFACE = range(4)                 # la sorte d'un objet : plein, pour lumiere() seulement, seulement une ombre, à moitié effacé (un numéro par matière de chaque calque)
assert (POINT.itemsize, PLACE.itemsize, LAMPE.itemsize, MATIERE.itemsize, VUE.itemsize) == (48, 128, 96, 256, 208)


def bibliotheque():
    """Le fichier du moteur pour cette machine, ou None"""
    f = moteur_2d.bibliotheque()
    f = f and os.path.join(os.path.dirname(f), os.path.basename(f).replace("nemo_2d_", "nemo_3d_"))
    return f if f and os.path.isfile(f) else None


class Moteur:
    """Des images transparentes d'une taille donnée. À fermer"""

    def __init__(self, largeur, hauteur):
        f = bibliotheque()
        if f is None:
            raise Erreur("pas de moteur 3D pour cette machine")
        self._m, self._b = None, C.CDLL(os.path.abspath(f))
        for nom, rend, prend in PORTES:
            q = getattr(self._b, nom)
            q.restype, q.argtypes = rend, prend
        self.largeur, self.hauteur = largeur, hauteur
        self._m = self._b.nm3_ouvre(largeur, hauteur)
        if not self._m:
            raise Erreur(self.erreur() or "la carte graphique ne convient pas")

    def _texte(self, appel, *avant):
        t = C.create_string_buffer(1024)
        appel(*avant, t, len(t))
        return t.value.decode("utf-8", "replace")

    def erreur(self):
        return self._texte(self._b.nm3_erreur)

    def carte(self):
        return self._texte(self._b.nm3_carte, self._m)

    def _verifie(self, code):
        if code:
            raise Erreur(f"{self.erreur() or 'erreur sans message'} ({code})")

    def maille(self, numero, points, faces):
        """points : de la sorte POINT ; faces : trois rangs par triangle"""
        points, faces = np.ascontiguousarray(points, POINT), np.ascontiguousarray(faces, np.uint32)
        self._verifie(self._b.nm3_maille(self._m, numero, len(points), points.ctypes.data, faces.size, faces.ctypes.data))

    def image(self, numero, pixels, vraie):
        """(hauteur, largeur, 4), première ligne en haut. vraie : une couleur en sRGB ; sinon des nombres"""
        pixels = np.ascontiguousarray(pixels, np.uint8)
        self._verifie(self._b.nm3_image(self._m, numero, pixels.shape[1], pixels.shape[0], pixels.ctypes.data, vraie))

    def matiere(self, numero, m, images):
        """m : un élément de la sorte MATIERE ; images : six numéros, 0 quand il n'y en a pas"""
        images = np.array(images, np.uint32)
        self._verifie(self._b.nm3_matiere(self._m, numero, m.ctypes.data, images.ctypes.data))

    def oublie(self, numero):
        self._verifie(self._b.nm3_oublie(self._m, numero))

    def ciel(self, pixels, seuil):
        """Une image tout autour, linéaire, première ligne en haut → (direction, largeur, rouge, vert, bleu) du soleil qu'elle contient"""
        pixels, s = np.ascontiguousarray(pixels, np.float32), np.zeros(8, np.float32)
        self._verifie(self._b.nm3_ciel(self._m, pixels.shape[1], pixels.shape[0], pixels.ctypes.data, seuil, s.ctypes.data))
        return s

    def prepare(self, vue, places, quoi, os_, lampes, ombres, plans):
        """Tout ce qui change d'une image à l'autre ; les ombres se calculent ici"""
        T = [np.ascontiguousarray(x, t) for x, t in ((vue, VUE), (places, PLACE), (quoi, np.uint32), (os_, np.float32), (lampes, LAMPE), (ombres, np.float32), (plans, np.float32))]
        n = np.array([len(x) for x in (T[1], *T[3:])], np.uint32)
        self._verifie(self._b.nm3_prepare(self._m, T[0].ctypes.data, n.ctypes.data, *(x.ctypes.data for x in T[1:])))

    def tranche(self, rang, x, y, largeur, hauteur):
        """Ce morceau de l'image, entre le plan de ce rang et le suivant. Rang -1 : derrière tous les plans"""
        ou, out = np.array((x, y, largeur, hauteur), np.uint32), np.empty((hauteur, largeur, 4), np.uint8)
        self._verifie(self._b.nm3_tranche(self._m, rang, ou.ctypes.data, out.ctypes.data))
        return out

    def lumiere(self, objet, trop, x, y, largeur, hauteur):
        """Ce que l'objet de ce rang reçoit de lumière dans ce morceau de l'image. trop : plutôt ce qui dépasse sa pleine couleur, pour le mode « Densité couleur - »"""
        ou, out = np.array((x, y, largeur, hauteur), np.uint32), np.empty((hauteur, largeur, 4), np.uint8)
        self._verifie(self._b.nm3_lumiere(self._m, objet, trop, ou.ctypes.data, out.ctypes.data))
        return out

    def ferme(self):
        if self._m:
            self._b.nm3_ferme(self._m)
            self._m = None
