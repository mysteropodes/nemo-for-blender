"""Lire les images d'une vidéo une par une, sans toucher à la compo. Demande une fenêtre : Blender ne sait pas le faire en arrière-plan"""
import bpy
import numpy as np
from . import legeres


class Echec(Exception):
    """Ce qu'on dit à l'utilisateur quand une image ne se lit pas ou qu'un calcul n'aboutit pas"""


class Film:
    """Les images d'une vidéo, d'une suite ou d'une image fixe, une par une, réduites. Ouvert à part : la compo ne voit rien bouger"""

    def __init__(self, img, cote, premier=1):
        self.x = bpy.data.images.load(bpy.path.abspath(legeres.chemin(img), library=img.library), check_existing=False) if img.packed_file is None else img.copy()
        self.w, self.h = self.x.size                    # avant la ligne suivante : une suite n'a plus de taille tant qu'on n'en lit rien
        self.x.source, self.fixe, self.premier = img.source, img.source == "FILE", premier
        if not self.w or not self.h:
            self.ferme()
            raise Echec("Vidéo illisible")
        self.k = max(1, -(-max(self.w, self.h) // cote))
        self.lw, self.lh = self.w // self.k, self.h // self.k
        self.A = np.empty(self.w * self.h * 4, np.float32)

    def lit(self, n):
        """L'image n (la première est 1) → hauteur × largeur × 4, de bas en haut"""
        if not self.fixe:
            if bpy.app.version < (5, 3):
                self.x.gl_free()                        # sinon Blender 5.2 garde l'image déjà lue et ne va pas chercher la suivante
            self.x.gl_load(frame=n + (self.premier - 1 if self.x.source == "SEQUENCE" else 0))
        if len(self.x.pixels) != len(self.A):
            raise Echec(f"Image {n} illisible")
        self.x.pixels.foreach_get(self.A)
        k, a = self.k, self.A.reshape(self.h, self.w, 4)
        if k == 1:
            return a.copy()
        a = a[:self.lh * k, :self.lw * k]
        return sum(a[i::k, i::k] for i in range(k)) / k if k < 4 else a[k // 2::k, k // 2::k].copy()      # la diagonale de chaque bloc : presque la moyenne, bien plus vite

    def ferme(self):
        if self.x:
            bpy.data.images.remove(self.x)
            self.x = None
