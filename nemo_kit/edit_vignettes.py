"""Les images du mode Edit : une bande de vignettes par vidéo, lue peu à peu quand rien ne bouge, et la vignette des compos et des images"""
import math
import time
import bpy
import numpy as np
from . import edit_clips as ec, edit_mode as M, film, projet_lu as P, projet_vignettes as pics

CASE, COLS, MAX = 144, 6, 36                            # largeur d'une vignette, combien par rangée, combien au plus par vidéo
_bandes, _todo, _calme = {}, [], [None, 0.0]            # _calme : le dernier regard vu, et l'heure où il a bougé


class Bande:
    """Les vignettes d'une vidéo, dans une seule grande image"""

    def __init__(self, img):
        self.img, self.n = img.name, max(1, min(MAX, math.ceil(ec.longueur(img))))
        self.lus, self.tex, self.neuf, self.A = {}, None, False, None
        self.images = max(1, img.frame_duration)
        pas = 1 << max(0, self.n - 1).bit_length()
        self.reste = []
        while pas:                                      # d'abord le début, puis le milieu, les quarts… : la bande se remplit partout à la fois
            self.reste += [i for i in range(0, self.n, pas) if i not in self.reste]
            pas >>= 1

    def range_(self, i, a):
        """Une image lue prend sa case"""
        h, w = a.shape[:2]
        if self.A is None:
            self.w, self.h = w, h
            self.A = np.zeros((h * math.ceil(self.n / COLS), w * min(self.n, COLS), 4), np.float32)
        r, c = divmod(i, COLS)
        self.A[r * h:(r + 1) * h, c * w:(c + 1) * w] = a
        self.lus[i], self.neuf = True, True

    def texture(self):
        import gpu
        if self.neuf:
            H, W = self.A.shape[:2]
            self.tex = gpu.types.GPUTexture((W, H), format="RGBA8", data=gpu.types.Buffer("FLOAT", W * H * 4, self.A.ravel()))
            self.neuf = False
            if not self.reste:
                self.A = None
        return self.tex

    def ou(self, part):
        """Où lire l'image prise à cette part de la vidéo, de 0 à 1 : (gauche, bas, largeur, hauteur)"""
        i = min(self.n - 1, max(0, int(part * self.n)))
        i = min(self.lus, key=lambda q: abs(q - i))
        r, c = divmod(i, COLS)
        W, H = min(self.n, COLS), math.ceil(self.n / COLS)
        return c / W, r / H, 1 / W, 1 / H


def _bouge(t, repos=.25):
    """Le bac à sable est-il en train de glisser ou de grossir ? Une lecture à ce moment-là se verrait"""
    v = M.vue
    r = v.x, v.y, v.k, v.pps, v.sy, v.e
    if v.vise or r != _calme[0]:
        _calme[:] = r, t
    return t - _calme[1] < repos


def _lit():
    """Quelques images de plus, puis la main revient"""
    if _bouge(time.monotonic()):
        return .1
    if pics._busy() or M.E["geste"]:
        return .4
    while _todo:
        b = _todo[0]
        img = bpy.data.images.get(b.img)
        if img is None or not b.reste:
            _todo.pop(0)
            continue
        f, t0 = None, time.monotonic()
        try:
            f = film.Film(img, CASE)
            t = time.monotonic()                        # ouvrir une vidéo peut prendre plus que ce temps : il ne compte qu'une fois ouverte
            while b.reste and time.monotonic() - t < .05:
                i = b.reste.pop(0)
                b.range_(i, f.lit(max(1, min(b.images, 1 + round((i + .5) / b.n * b.images)))))
        except (film.Echec, RuntimeError, ReferenceError):
            b.reste = []
        finally:
            if f:
                f.ferme()
        M.redessine()
        return max(.02, time.monotonic() - t0)          # une vidéo lourde laisse à la main autant de temps qu'elle en prend
    return None


def bande(img):
    """La bande de cette vidéo, ou None tant que rien n'est lu"""
    cle = P.full(img.filepath, img.library)
    b = _bandes.get(cle)
    if b is None:
        b = _bandes[cle] = Bande(img)
        _todo.append(b)
    if b.reste and not bpy.app.background and not bpy.app.timers.is_registered(_lit):
        if b not in _todo:
            _todo.append(b)
        bpy.app.timers.register(_lit, first_interval=.05)
    return b if b.lus else None


def seule(x):
    """(image, largeur, hauteur) d'une compo ou d'une photo, ou None"""
    if isinstance(x, bpy.types.Scene):
        q = P.Item("COMP", "C:" + x.name, x.name, [x])
    else:
        p = P.full(x.filepath, x.library)
        q = P.Item("IMAGE", "M:" + p, x.name, [x], p)
    return pics.of(q)


def oublie():
    _bandes.clear()
    _todo.clear()


def register():
    pass


def unregister():
    if bpy.app.timers.is_registered(_lit):
        bpy.app.timers.unregister(_lit)
    oublie()
