"""Le flou de mouvement : la même image dessinée à plusieurs instants, le temps que l'obturateur reste ouvert, puis leur moyenne.
Le kit garde nets les calques sans flou en arrondissant leur temps (blur.py) : ses réglages sont allumés tant que la compo est ouverte, il n'y a donc rien à trier ici."""
import math
import numpy as np
try:
    from . import refus
except ImportError:                                     # lancé par un script, hors d'un paquet
    import refus

DEBUT = {"START": 0.0, "CENTER": -.5, "END": -1.0}


class Instants:
    """À ouvrir avant de lire la compo ; ferme() rend ses courbes au kit"""

    def __init__(self, scene):
        r = self.scene, self.render = scene, scene.render
        blur = refus.kit("blur")
        self.actif = r[1].use_motion_blur and any(o.ak_flou for o in scene.objects)
        if not self.actif:
            return
        points = r[1].motion_blur_shutter_curve.curves[0].points
        if any(abs(p.location[1] - 1) > 1e-3 for p in points):
            refus.non("l'obturateur s'ouvre en douceur")
        blur.settle(scene)
        self._arme = blur.arm
        blur.arm(scene, True)

    def ferme(self):
        if self.actif:
            self.actif = False
            self._arme(self.scene, False)
            self.scene.frame_set(round(self.scene.frame_current_final))

    def temps(self, image):
        """Les instants de cette image, au milieu de chaque étape, comme Blender"""
        n, ouvert = max(1, self.scene.eevee.motion_blur_steps), self.render.motion_blur_shutter
        return [image + ouvert * (DEBUT[self.render.motion_blur_position] + (i + .5) / n) for i in range(n)]


def dessine(compo, m, image, rapporte=True):
    """L'image demandée, dessinée par le moteur m. La compo y est amenée ici ; deux instants pareils ne se dessinent qu'une fois"""
    s = compo.scene
    if not compo.instants.actif:
        s.frame_set(image)
        q = compo.image()
        compo.envoie(m)
        return m.image(q, rapporte)
    T, avant, fois, neuf = compo.instants.temps(image), None, 0, True
    for t in T:
        s.frame_set(math.floor(t), subframe=t - math.floor(t))
        q = compo.image()
        if avant is not None and not compo.attend() and len(q) == len(avant) and np.array_equal(q, avant):
            fois += 1
            continue
        if avant is not None:
            m.ajoute(fois / len(T), neuf)
            neuf = False
        compo.envoie(m)
        m.image(q, False)
        avant, fois = q.copy(), 1
    m.ajoute(fois / len(T), neuf)
    return m.moyenne(rapporte)
