"""Les images d'une vidéo ou d'une suite, lues une par une par Blender dans une copie à part : la compo ne voit rien bouger. Même façon de faire que film.py du kit."""
import bpy
import numpy as np
try:
    from . import refus
except ImportError:                                     # lancé par un script, hors d'un paquet
    import refus

SORTES = {"MOVIE", "SEQUENCE"}
LECTEURS = 4                                            # lectures d'un même fichier ouvertes à la fois
_films = {}                                             # chemin → [Film]


class Film:
    def __init__(self, img):
        if bpy.app.background:                          # sans fenêtre, Blender n'ouvre sa carte graphique que si on le lui demande
            import gpu
            gpu.init()
        self.x = bpy.data.images.load(bpy.path.abspath(img.filepath, library=img.library), check_existing=False)
        self.taille, self.numero, self.pixels, self.chargee = tuple(self.x.size), None, None, None
        self.x.source = img.source

    def _charge(self, numero):
        if numero != self.chargee:
            if bpy.app.version < (5, 3):
                self.x.gl_free()                        # sinon Blender 5.2 garde l'image déjà lue
            self.x.gl_load(frame=numero)
            self.chargee = numero

    def octets(self, numero):
        """→ (hauteur, largeur, 4) octets, première ligne en haut. Pris sur la carte : bien plus court que de lire chaque nombre"""
        import gpu
        self._charge(numero)
        t, (l, h) = gpu.texture.from_image(self.x), self.taille
        if t.format != "SRGB8_A8" or (t.width, t.height) != (l, h):      # une image rare, ou que les préférences de Blender réduisent
            return (self.lit(numero)[::-1] * 255 + .5).astype(np.uint8)
        return np.frombuffer(t.read(), np.uint8).reshape(h, l, 4)[::-1]

    def lit(self, numero):
        """→ (hauteur, largeur, 4), de bas en haut, couleurs telles qu'écrites dans le fichier"""
        if numero != self.numero:
            self._charge(numero)
            l, h = self.taille
            c = self.x.channels
            if not l or len(self.x.pixels) != l * h * c or c != 4:
                raise refus.Refus(f"« {self.x.name} » : image {numero} illisible")
            p = np.empty(l * h * 4, np.float32)
            self.x.pixels.foreach_get(p)
            self.numero, self.pixels = numero, p.reshape(h, l, 4)
        return self.pixels


def film(img, numero=None):
    """La lecture à employer pour cette image du film"""
    cle = bpy.path.abspath(img.filepath, library=img.library), img.source
    if cle not in _films:
        if img.packed_file is not None:
            raise refus.Refus(f"« {img.name} » : vidéo rangée dans le projet")
        try:
            _films[cle] = [Film(img)]
        except RuntimeError:
            raise refus.Refus(f"« {img.name} » : fichier introuvable") from None
    L = _films[cle]
    if numero is None:
        return L[0]
    q = next((q for q in L if q.chargee in {numero, None}), None) or next((q for q in L if 0 < numero - q.chargee < 9), None)
    if q is None and len(L) < LECTEURS:                 # deux calques qui montrent deux moments du même film : sauter de l'un à l'autre serait lent
        q = Film(img)
        L.append(q)
    return q or min(L, key=lambda q: abs(numero - q.chargee))


def numero(n):
    """L'image que montre ce nœud, comptée comme le fait Blender"""
    u, f = n.image_user, bpy.context.scene.frame_current
    f = f - u.frame_start + 1
    if u.use_cyclic:
        f = (f - 1) % max(1, u.frame_duration) + 1
    f = min(max(f, 0), u.frame_duration) + u.frame_offset
    return min(max(f, 1), n.image.frame_duration) if n.image.source == "MOVIE" else f


def ferme():
    for q in (q for L in _films.values() for q in L):
        bpy.data.images.remove(q.x)
    _films.clear()
