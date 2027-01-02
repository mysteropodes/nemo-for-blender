"""Le moteur 2D, vu de Python : l'enveloppe du contrat (CONTRAT.md)."""
import ctypes as C
import os
import platform
import sys
import numpy as np
from .moteur_2d_planche import Planche
from .refus_2d import Refus

U, F, P = C.c_uint32, C.c_float, C.c_void_p
PORTES = (("nm2_ouvre", P, (U, U)), ("nm2_erreur", U, (P, U)), ("nm2_carte", U, (P, P, U)), ("nm2_fond", None, (P, F, F, F, F)),
          ("nm2_forme", C.c_int32, (P, U, U, P, P, U)), ("nm2_largeurs", C.c_int32, (P, U, U, P)), ("nm2_ajoute", C.c_int32, (P, F, U)), ("nm2_moyenne", C.c_int32, (P, P)),
          ("nm2_peinture", C.c_int32, (P, U, U, U, P, U, P)), ("nm2_image", C.c_int32, (P, U, P, P, P)), ("nm2_source", C.c_int32, (P, U, U, U, P)), ("nm2_calcul", C.c_int32, (P, U, P)), ("nm2_floute", C.c_int32, (P, U, U, F, U)), ("nm2_a_part", C.c_int32, (P, U, U, U, U, P)), ("nm2_part", C.c_int32, (P,)), ("nm2_arrive", C.c_int32, (P, P)), ("nm2_lineaire", C.c_int32, (P, U, U, P)), ("nm2_ferme", None, (P,)))
CALQUE = np.dtype([("forme", "<u4"), ("mode", "<u4"), ("opacite", "<f4"), ("couleur", "<f4", 3), ("matrice", "<f4", 6), ("genre", "<u4"), ("rayon", "<f4"), ("peinture", "<u4"), ("tendu", "<u4")])
assert CALQUE.itemsize == 64
PLEIN, FLOU, LUEUR, OUVRE, FERME, PHOTO, DOUX = range(7)                # les genres d'un calque
LUMIERE, GARDE, PERCE, PLUS_GRAND, UN_SEUL = range(32, 37)      # les modes du moteur, après ceux du kit
LARGE = 22                                              # nombres par sommet d'une matière calculée par la carte
SOI = "ak_rendu_de"                                     # sur la scène de passage d'un export : la compo qu'elle rend (film_2d.py)
VIDE = 3_999_999                                        # numéro d'une image d'un point, qui ne sert qu'à faire de la place sur la planche
TEMPS = ("preparation", "dessin", "retour", "total")


def bibliotheque():
    """Le fichier du moteur pour cette machine, ou None"""
    arm = platform.machine().lower() in {"arm64", "aarch64"}
    nom = {"darwin": "macos_arm64.dylib" if arm else "", "win32": "" if arm else "windows_x64.dll"}.get(sys.platform, "" if arm else "linux_x64.so")
    f = os.path.join(os.path.dirname(__file__), "moteurs", "nemo_2d_" + nom)
    return f if nom and os.path.isfile(f) else None


class Demande(C.Structure):
    _fields_ = [("code", C.c_char_p), ("valeurs", P), ("lues", P), ("sommets", P), ("taille_code", U), ("nombre_valeurs", U), ("nombre_lues", U), ("nombre_sommets", U),
                ("taille", U * 2), ("finesse", U), ("sorte", U), ("matrice", F * 6)]


class Erreur(RuntimeError):
    pass


class Moteur:
    """Une image de sortie d'une taille donnée. À fermer, ou à employer avec « with »"""

    def __init__(self, bibliotheque, largeur, hauteur):
        self.cadres = {}                                # {forme: (x0, y0, x1, y1)}, dans son repère
        self.sources = {}                               # ce que montre chaque image déjà envoyée par source()
        self._m, self._b = None, C.CDLL(os.path.abspath(bibliotheque))
        for nom, rend, prend in PORTES:
            f = getattr(self._b, nom)
            f.restype, f.argtypes = rend, prend
        self.largeur, self.hauteur = largeur, hauteur
        self._planche = Planche()
        self.en_route = 0                               # images parties, pas encore arrivées
        self._neuf, self._avant, self._remplie = True, b"", None        # quelque chose a-t-il été envoyé depuis la dernière image ? ses calques ; le tableau qui la montre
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

    def _change(self):
        self._neuf = True
        return self._ouvert()

    def _verifie(self, code):
        if code:
            raise Erreur(f"{self.erreur() or 'erreur sans message'} ({code})")

    def fond(self, r, v, b, a=1.0):
        self._b.nm2_fond(self._change(), r, v, b, a)

    def forme(self, numero, tailles, points, regle=0, largeurs=None):
        """largeurs : celle du bord progressif à chaque point, plus de zéro vers l'extérieur (genre DOUX)"""
        tailles, points = np.ascontiguousarray(tailles, np.uint32), np.ascontiguousarray(points, np.float32)
        if points.size != 2 * int(tailles.sum()):
            raise ValueError("le nombre de points ne va pas avec les tailles")
        self._verifie(self._b.nm2_forme(self._change(), numero, len(tailles), tailles.ctypes.data, points.ctypes.data, regle))
        q = points.reshape(-1, 2)
        self.cadres[numero] = (*q.min(0), *q.max(0)) if len(q) else (0, 0, 0, 0)
        if largeurs is not None:
            largeurs = np.ascontiguousarray(largeurs, np.float32)
            self._planche.fondus[numero] = (float(np.abs(largeurs).min()), float(np.abs(largeurs).max())) if len(largeurs) else (0, 0)
            self._verifie(self._b.nm2_largeurs(self._change(), numero, len(largeurs), largeurs.ctypes.data))

    def peinture(self, numero, pixels, matrice, droite=False, reduit=False, large=False, vue=False):
        """Une image (hauteur, largeur, 4) pour remplir des formes, première ligne en haut ; matrice : d'un de ses pixels au repère de la forme.
        droite : couleurs non multipliées par l'opacité ; sinon multipliées en linéaire puis codées en sRGB. reduit : elle pourra être montrée bien plus petite.
        large : linéaire et sans plafond, chaque point rangé dans deux (tranches_3d.py). vue : la table des couleurs d'une vue (couleurs_vue.py)"""
        pixels, matrice = np.ascontiguousarray(pixels, np.uint8), np.array(matrice, np.float32)
        self._planche.pose(numero, (pixels.shape[1], pixels.shape[0]), matrice, reduit)
        self._verifie(self._b.nm2_peinture(self._change(), numero, pixels.shape[1], pixels.shape[0], pixels.ctypes.data, droite + 2 * reduit + 4 * large + 8 * vue, matrice.ctypes.data))

    def source(self, numero, pixels):
        """Une image que liront des matières (hauteur, largeur, 4) : sRGB, opacité non multipliée, première ligne en haut"""
        pixels = np.ascontiguousarray(pixels, np.uint8)
        self._verifie(self._b.nm2_source(self._change(), numero, pixels.shape[1], pixels.shape[0], pixels.ctypes.data))

    def calcul(self, numero, taille, matrice, code, valeurs, lues, sommets, finesse=1, fixe=False, bouche=False, vue=False):
        """Une image que la carte calcule. code : la fonction recette() ; lues : (numéro, 1 si c'est une matière déjà calculée) ; sommets : trois par triangle, LARGE nombres chacun"""
        self._planche.calcule(numero, tuple(taille), matrice)
        code, valeurs, sommets, lues = code.encode(), np.ascontiguousarray(valeurs, np.float32), np.ascontiguousarray(sommets, np.float32), np.array(lues, np.uint32).reshape(-1, 2)
        d = Demande(code, valeurs.ctypes.data, lues.ctypes.data, sommets.ctypes.data, len(code), valeurs.size, len(lues), len(sommets), (U * 2)(*taille), finesse, fixe + 2 * bouche + 4 * vue, (F * 6)(*matrice))
        self._verifie(self._b.nm2_calcul(self._change(), numero, C.byref(d)))

    def a_part(self, numero, taille, calques):
        """Des calques dessinés à part, sur rien, dans une image que lira une matière"""
        self._place(calques)
        self._verifie(self._b.nm2_a_part(self._change(), numero, *taille, len(calques), calques.ctypes.data))

    def floute(self, vers, de, ecart, tendu, lue=False):
        """Une image calculée, adoucie en cloche dans une autre. ecart : en points ; lue : comme une image que le kit adoucit (lit_flou_image.py)"""
        self._planche.copie(vers, de)
        self._verifie(self._b.nm2_floute(self._change(), vers, de, ecart, bool(tendu) | 2 * lue))

    def image(self, calques, rapporte=True):
        """Dessine. → l'image (hauteur, largeur, 4), le même tableau à chaque fois, ou None ; les durées sont dans temps.
        Sans la rapporter, on n'attend pas la carte. Rien n'a changé depuis la dernière : elle resservira telle quelle"""
        if calques.dtype.itemsize != CALQUE.itemsize or not calques.flags.c_contiguous:
            raise ValueError("tableau de calques qui ne suit pas le contrat")
        pile = calques.tobytes()
        if self._neuf or pile != self._avant:
            self._neuf, self._avant, self._remplie = True, pile, None
            self._place(calques)
            self._verifie(self._b.nm2_image(self._ouvert(), len(calques), calques.ctypes.data, self.sortie.ctypes.data if rapporte else None, self.temps.ctypes.data if rapporte else None))
            self._neuf, self._remplie = False, self.sortie if rapporte else None
            return self._remplie
        self.temps[:] = 0
        if rapporte and self._remplie is not self.sortie:
            self.part()
            self._remplie = self.arrive(self.sortie)
        return self.sortie if rapporte else None

    def _place(self, calques):
        """La carte range les images d'un dessin sur une planche, et laisse de côté sans le dire celles qui n'y entrent plus. Quand cela va arriver : trois dessins d'un seul point, et elle oublie les
        anciennes ; puis les nouvelles, dans un ordre où toutes trouvent leur place. Lève Refus s'il n'y en a pas"""
        C = self._planche.prepare(calques, self.cadres)
        if C is None:
            return
        if VIDE not in self.cadres:
            self.forme(VIDE, [4], [(0, 0), (1, 0), (1, 1), (0, 1)])
            self._verifie(self._b.nm2_peinture(self._change(), VIDE, 1, 1, bytes(4), 0, (F * 6)(1, 0, 0, 1, 0, 0)))
        q = np.zeros(1, CALQUE)
        q["forme"] = q["peinture"] = VIDE
        q["opacite"], q["matrice"] = 1.0, (1, 0, 0, 1, 0, 0)
        for L in (q, q, q) if C is False or not len(C) else (q, q, q, C):
            self._verifie(self._b.nm2_image(self._ouvert(), len(L), L.ctypes.data, None, None))
        if C is False:
            raise Refus("trop de grandes images à la fois pour la carte graphique")

    def part(self):
        """L'image dessinée part vers la mémoire ; on peut préparer la suivante sans l'attendre"""
        self._verifie(self._b.nm2_part(self._ouvert()))
        self.en_route += 1

    def arrive(self, sortie):
        """Attend la plus ancienne des images parties, et la range dans ce tableau"""
        if sortie.nbytes != self.sortie.nbytes or not sortie.flags.c_contiguous:
            raise ValueError("tableau de la mauvaise taille")
        self.en_route -= 1
        self._verifie(self._b.nm2_arrive(self._ouvert(), sortie.ctypes.data))
        return sortie

    def lineaire(self, octets, nombres):
        """Cette image rapportée, comme Blender l'écrit dans un film : linéaire, multipliée par l'opacité, première ligne en bas"""
        if octets.nbytes != self.sortie.nbytes or nombres.dtype != np.float32 or nombres.size != octets.size:
            raise ValueError("tableau de la mauvaise taille")
        self._verifie(self._b.nm2_lineaire(octets.ctypes.data, self.largeur, self.hauteur, nombres.ctypes.data))
        return nombres

    def ajoute(self, poids, neuf):
        """L'image qui vient d'être dessinée compte pour ce poids dans la moyenne. neuf : la moyenne repart de rien"""
        self._verifie(self._b.nm2_ajoute(self._ouvert(), poids, neuf))

    def moyenne(self, rapporte=True):
        """→ la moyenne des images ajoutées, rangée comme par image()"""
        self._neuf = True                               # la moyenne a pris la place de l'image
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
