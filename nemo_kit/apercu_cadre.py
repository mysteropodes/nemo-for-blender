"""L'aperçu en mémoire : la compo prise en entier, quels que soient le zoom, la place et l'angle de la vue. L'image gardée appartient à la compo, pas à la fenêtre :
zoomer, tirer la vue ou la tourner ne la jette plus. Droite et au même zoom, elle retombe sur les pixels de l'écran, un pour un."""
import contextlib
import bpy
from mathutils import Matrix
from .comp import frame
from .vue_tournee import HIDDEN

PLEIN = (2 - 2 ** .5) * 50                              # le zoom de caméra où le cadre remplit exactement la zone
PAS = {"1": 1, "2": 2, "4": 4, "8": 8}


def pas(scene):
    """Pixels de l'écran pour un point calculé : la « Résolution » sous la compo. Automatique : 2 sur un écran très fin, comme Blender"""
    return PAS.get(scene.render.preview_pixel_size) or (2 if bpy.context.preferences.system.pixel_size > 1.5 else 1)


def mesure(scene, at):
    """(cadre exact à plat, cadre en pixels entiers, taille de l'image à garder) : tout le cadre, même ce qui dépasse de la vue. None hors de la vue de la caméra"""
    f = frame(type("C", (), {"region": at[2], "space_data": at[3], "scene": scene}), at[2], at[3].region_3d)
    if not f:
        return None
    b = tuple(round(v) for v in f)
    w, h = b[2] - b[0], b[3] - b[1]
    if w < 5 or h < 5:
        return None
    k = min(1.0, scene.render.resolution_x / (f[2] - f[0])) / pas(scene)       # au-delà de 100 %, la définition de la compo suffit : c'est celle du rendu
    return f, b, (max(4, round(w * k)), max(4, round(h * k)))


def part(f, b, taille, source):
    """(pas, coin) d'une image entière de la compo, de taille « source », pour la poser comme projection() cale la caméra : le cadre exact tombe entre deux pixels, l'image gardée sur des pixels entiers. None : elle y est déjà"""
    pas, coin = (tuple(v) for v in zip(*(((b[i + 2] - b[i]) / taille[i] * source[i] / (f[i + 2] - f[i]), (b[i] - f[i]) * source[i] / (f[i + 2] - f[i])) for i in (0, 1))))
    if tuple(taille) == tuple(source) and all(abs(c) < .02 and abs(c + p * n - n) < .02 for p, c, n in zip(pas, coin, source)):
        return None
    return pas, coin


def projection(scene, dg, f, b):
    """Celle de la caméra, calée sur les pixels entiers du cadre"""
    r, w, h = scene.render, b[2] - b[0], b[3] - b[1]
    m = scene.camera.evaluated_get(dg).calc_matrix_camera(dg, x=r.resolution_x, y=r.resolution_y, scale_x=r.pixel_aspect_x, scale_y=r.pixel_aspect_y)
    q = Matrix.Diagonal(((f[2] - f[0]) / w, (f[3] - f[1]) / h, 1, 1))
    q[0][3], q[1][3] = (f[0] + f[2] - b[0] - b[2]) / w, (f[1] + f[3] - b[1] - b[3]) / h
    return q @ m


class Dessous:
    """Pendant la lecture des images gardées, Blender redessine quand même la vue dessous : ses effets seraient recalculés pour rien à chaque image, et la ralentiraient. On les coupe, puis on les rend"""

    def __init__(self):
        self.vue, self.mode = None, None

    def coupe(self, sp):
        if self.vue is None and sp.shading.use_compositor != "DISABLED":
            self.vue, self.mode = sp, sp.shading.use_compositor
            sp.shading.use_compositor = "DISABLED"

    def rend(self):
        sp, self.vue = self.vue, None
        if sp is not None:
            try:
                if HIDDEN in sp.id_data:                # tournée entre-temps : ils reviendront avec la vue droite
                    sp.id_data[HIDDEN] = self.mode
                else:
                    sp.shading.use_compositor = self.mode
            except ReferenceError:                      # la vue n'existe plus
                pass

    def reglage(self, sp):
        """Le vrai réglage de cette vue. Tournée, ses effets sont coupés (vue_tournee.py) ; la compo, elle, se prend droite et les garde"""
        return self.mode if self.vue is not None and self.vue == sp else sp.id_data.get(HIDDEN) or sp.shading.use_compositor


DESSOUS = Dessous()


@contextlib.contextmanager
def seul(scene, at):
    """Le temps d'un dessin, la vue se croit de la taille du cadre : le compositeur de Blender y cherche sa place"""
    r3, ombre = at[3].region_3d, at[3].shading
    zoom, place = r3.view_camera_zoom, tuple(r3.view_camera_offset)
    compose, effets = scene.compositing_node_group is not None, ombre.use_compositor
    try:
        if compose:                                     # sans lui, rien ne regarde ce zoom : on n'y touche pas
            r3.view_camera_zoom, r3.view_camera_offset, ombre.use_compositor = PLEIN, (0, 0), DESSOUS.reglage(at[3])
        yield
    finally:
        if compose:
            r3.view_camera_zoom, r3.view_camera_offset, ombre.use_compositor = zoom, place, effets
