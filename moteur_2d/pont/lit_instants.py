"""Ce qui se dessine en plusieurs prises, puis se moyenne : le flou de mouvement (le temps que l'obturateur reste ouvert) et le flou de profondeur (la largeur de l'objectif).
Le kit garde nets les calques sans flou en arrondissant leur temps (blur.py) : ses réglages sont allumés tant que la compo est ouverte, il n'y a donc rien à trier ici."""
import math
import numpy as np
try:
    from . import refus
except ImportError:                                     # lancé par un script, hors d'un paquet
    import refus

DEBUT = {"START": 0.0, "CENTER": -.5, "END": -1.0}
LARGE = 64                                              # prises pour un flou de profondeur : une marche de 4 nuances sur 255 au plus, au bord d'un calque flou


def disque(n, cotes=0, tour=0.0, allonge=1.0):
    """n endroits bien répartis dans l'ouverture d'un objectif, de rayon 1 : un disque, ou le polygone de ses lames"""
    i = np.arange(n)
    r, a = np.sqrt((i + .5) / n), i * math.pi * (3 - math.sqrt(5))
    if cotes > 2:
        pas = 2 * math.pi / cotes
        r = r * math.cos(pas / 2) / np.cos(a % pas - pas / 2)
    x, y = r * np.cos(a + tour) * min(1.0, 1 / allonge), r * np.sin(a + tour) * min(1.0, allonge)
    return np.stack([x, y], 1)[np.argsort(i * 0.6180339887 % 1)]       # mêlés : le temps et la place ne doivent pas avancer ensemble


class Instants:
    """À ouvrir avant de lire la compo ; ferme() rend ses courbes au kit"""

    def __init__(self, scene):
        r = self.scene, self.render = scene, scene.render
        blur = refus.kit("blur")
        self.bouge = r[1].use_motion_blur and (refus.kit("decor_marques").du(scene) is not None or any(o.ak_flou for o in scene.objects))
        self.large = scene.camera.data.dof.use_dof
        self.actif, self.ecart = self.bouge or self.large, (0.0, 0.0)          # ecart : où se tient l'œil dans l'objectif, pour la prise en cours
        if not self.bouge:
            return
        points = r[1].motion_blur_shutter_curve.curves[0].points
        if any(abs(p.location[1] - 1) > 1e-3 for p in points):
            refus.non("l'obturateur s'ouvre en douceur")
        blur.settle(scene)
        self._arme = blur.arm
        blur.arm(scene, True)

    def ferme(self):
        if self.bouge:
            self._arme(self.scene, False)
            self.scene.frame_set(round(self.scene.frame_current_final))
        self.actif = self.bouge = False

    def prises(self, image):
        """Les prises de cette image : (l'instant, la place de l'œil dans l'objectif). Les instants sont au milieu de chaque étape, comme dans Blender"""
        n, ouvert = max(1, self.scene.eevee.motion_blur_steps) if self.bouge else 1, self.render.motion_blur_shutter if self.bouge else 0
        d, tous = self.scene.camera.data.dof, max(n, LARGE) if self.large else n
        T = [image + ouvert * (DEBUT[self.render.motion_blur_position] + (i * n // tous + .5) / n) if self.bouge else image for i in range(tous)]
        return list(zip(T, disque(tous, d.aperture_blades, d.aperture_rotation, d.aperture_ratio).tolist() if self.large else [(0.0, 0.0)] * tous))

    def objectif(self, camera):
        """camera : calculée par Blender. → (de combien l'œil s'écarte, en unités de la scène, sur x et y ; la distance où tout reste net)"""
        d = camera.data
        if not self.large:
            return 0.0, 0.0, 1.0
        f = d.dof
        loin = f.focus_distance
        if f.focus_object is not None:
            loin = -(camera.matrix_world.normalized().inverted() @ f.focus_object.matrix_world.translation).z
        rayon = d.lens / 1000 / (2 * max(f.aperture_fstop, 1e-4))
        return self.ecart[0] * rayon, self.ecart[1] * rayon, max(loin, 1e-4)


def ecarte(vue, x, y, loin):
    """La vue de la caméra (4 × 4), quand l'œil s'écarte dans l'objectif : ce qui est à cette distance ne bouge pas"""
    S = np.eye(4)
    S[0, 2:], S[1, 2:] = (-x / loin, -x), (-y / loin, -y)
    return S @ vue


def dessine(compo, m, image, rapporte=True):
    """L'image demandée, dessinée par le moteur m. La compo y est amenée ici ; deux prises pareilles ne se dessinent qu'une fois"""
    s = compo.scene
    if not compo.instants.actif:
        s.frame_set(image)
        q = compo.image()
        compo.envoie(m)
        return m.image(q, rapporte)
    P, avant, fois, neuf = compo.instants.prises(image), None, 0, True
    if compo.tranches:
        compo.tranches.prevoit(P)
    ici = None
    for n, (t, compo.instants.ecart) in enumerate(P):
        if t != ici:
            s.frame_set(math.floor(t), subframe=t - math.floor(t))
            ici = t
        compo.prise = n
        q = compo.image()
        if avant is not None and not compo.attend() and len(q) == len(avant) and np.array_equal(q, avant):
            fois += 1
            continue
        if avant is not None:
            m.ajoute(fois / len(P), neuf)
            neuf = False
        compo.envoie(m)
        m.image(q, False)
        avant, fois = q.copy(), 1
    m.ajoute(fois / len(P), neuf)
    return m.moyenne(rapporte)
