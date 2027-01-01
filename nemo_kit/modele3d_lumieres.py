"""Ce qui éclaire les modèles 3D importés, pour le moteur 3D de l'aperçu : l'image d'ambiance, le soleil qu'elle contient, les lampes de la compo, et d'où chacune regarde pour trouver ses ombres."""
import math
import numpy as np
from . import refus_2d as refus
from .moteur_3d import LAMPE

CARTE = 2048                                            # points : le côté de l'image d'une ombre, comme dans le moteur
FACES = (((1, 0, 0), (0, 1, 0)), ((-1, 0, 0), (0, 1, 0)), ((0, 1, 0), (0, 0, 1)), ((0, -1, 0), (0, 0, 1)), ((0, 0, 1), (0, 1, 0)), ((0, 0, -1), (0, 1, 0)))
SOLEIL, AMPOULE, PROJECTEUR = range(3)


# ---------------------------------------------------------------- l'ambiance
class Ambiance:
    """(image, force, tour) de la lumière qui vient de partout"""

    def __init__(self, scene):
        k, w = refus.kit("ambiance"), scene.world
        self.calque, self.monde, self.image, self.unie = None, w, None, np.zeros(3)
        if w is None:
            return
        if k.FAITE in w:
            self.calque = k.du(scene)
            if self.calque is None or k.signe(self.calque, w) != w[k.FAITE] or k.VUE in w:
                refus.non("une image d'ambiance qu'on voit derrière les calques")
            self.image = self.calque[k.IMAGE]
            return
        b = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None) if w.node_tree else None
        if b is None or b.inputs["Color"].is_linked:
            refus.non("un fond particulier")
        if not b.inputs["Strength"].is_linked:          # sinon il se voit, mais n'éclaire pas (lampes.py)
            self.unie = np.array(b.inputs["Color"].default_value[:3]) * b.inputs["Strength"].default_value

    def force(self):
        if self.calque is None:
            return 1.0
        return 0.0 if self.calque.hide_render else max(0.0, self.calque[refus.kit("eclairage").FORCE] / 100)

    def tour(self):
        """Du monde à l'image : debout, puis tournée"""
        a = math.radians(self.calque[refus.kit("eclairage").TOUR]) if self.calque else 0.0
        c, s = math.cos(a), math.sin(a)
        return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])

    def pixels(self):
        """(hauteur, largeur, 4) linéaires, première ligne en haut"""
        i = self.image
        if i is None:
            return np.tile(np.array([*self.unie, 1], np.float32), (2, 4, 1))
        if i.source not in {"FILE", "GENERATED"} or not i.size[0] or i.channels != 4 and not i.is_float:
            refus.non("une image d'ambiance absente, ou une vidéo")
        l, h = i.size
        p = np.empty(l * h * i.channels, np.float32)
        i.pixels.foreach_get(p)
        p = p.reshape(h, l, i.channels)[::-1]
        out = np.ones((h, l, 4), np.float32)
        out[..., :3] = p[..., :3]
        if i.colorspace_settings.name == "sRGB":
            q = out[..., :3]
            out[..., :3] = np.where(q <= .04045, q / 12.92, ((q + .055) / 1.055) ** 2.4)
        pas = max(1, l // 2048)                         # au-delà, même un miroir ne montre pas la différence à cette taille
        return out[:h // pas * pas, :l // pas * pas].reshape(h // pas, pas, l // pas, pas, 4).mean((1, 3)) if pas > 1 else out

    def signe(self):
        i = self.image
        return (i.session_uid, tuple(i.size), i.filepath) if i else tuple(self.unie)


# ---------------------------------------------------------------- d'où l'on voit les ombres
def regarde(oeil, avant, haut):
    """La vue de ce point vers « avant »"""
    z = -np.array(avant, np.float64)
    z /= np.linalg.norm(z)
    x = np.cross(haut, z)
    if np.linalg.norm(x) < 1e-6:
        x = np.cross((1, 0, 0) if abs(z[0]) < .9 else (0, 1, 0), z)
    x /= np.linalg.norm(x)
    V = np.eye(4)
    V[:3, :3] = x, np.cross(z, x), z
    V[:3, 3] = -V[:3, :3] @ oeil
    return V


def _ouvert(t, pres, loin):
    """Un objectif carré ; t : la moitié de ce qu'il voit à une unité"""
    return np.array([[1 / t, 0, 0, 0], [0, 1 / t, 0, 0], [0, 0, (loin + pres) / (pres - loin), 2 * loin * pres / (pres - loin)], [0, 0, -1, 0]])


class Lampes:
    """Les lampes de la compo, telles que les lit le moteur ; ombres : ce que voit chacune"""

    def __init__(self, boites, devant=()):
        """boites : ce que les lampes éclairent ; devant : ce qui peut en plus leur faire de l'ombre"""
        p = boites.reshape(-1, 3)
        self.devant = np.array(devant, np.float64).reshape(-1, 3)
        self.p = p if len(p) else np.zeros((1, 3))
        self.liste, self.ombres = [], []

    def _range(self, **q):
        x = np.zeros((), LAMPE)
        for k, v in q.items():
            x[k] = v
        self.liste.append(x)

    def soleil(self, vers, demi, couleur, brille=1.0, ombre=True):
        """Une lumière qui vient de là, la même partout. demi : la moitié de l'angle sous lequel on la voit"""
        V = regarde(np.zeros(3), -np.array(vers), (0, 1, 0))
        q = self.p @ V[:3, :3].T
        a, b = q.min(0), q.max(0)
        if len(self.devant):
            b[2] = max(b[2], (self.devant @ V[2, :3]).max())
        r = 2 ** (math.ceil(math.log2(max((b - a)[:2].max() / 2, 1e-6) * 1.02) * 8) / 8)         # par crans : l'ombre ne tremble pas quand le modèle bouge
        pas, prof = 2 * r / CARTE, max(b[2] - a[2], 1e-6) * 1.02
        c = np.round((a + b)[:2] / 2 / pas) * pas
        O = np.diag([1 / r, 1 / r, -2 / prof, 1.0])
        O[:3, 3] = -c[0] / r, -c[1] / r, 2 * (b[2] + prof * .01) / prof - 1
        t = math.tan(demi)
        self._range(place=(0, 0, 0, SOLEIL), axe=(*vers, min(20.0, max(t, .001))), couleur=(*couleur, brille), cone=(0, 0, prof, 0),
                    ombre=(len(self.ombres) if ombre else -1, pas, t / (2 * r), 0))
        if ombre:
            self.ombres.append(O @ V)

    def locale(self, o, d, couleur, rayon, ombre, seuil):
        """Une ampoule ou un projecteur, que Blender vient de calculer"""
        M = np.array(o.matrix_world.normalized())
        place, axe, ech = M[:3, 3], M[:3, 2], o.matrix_world.to_scale()
        if max(ech) - min(ech) > 1e-4 * max(ech):
            refus.non("lampe étirée", o)
        loin = np.linalg.norm(self.p - place, axis=1).max() * 1.05 + 1e-3
        pres = loin / 2000
        mul = biais = 0.0
        t = 1.0
        if d.type == "SPOT":
            c = math.cos(d.spot_size / 2)
            mul = 1 / max(1e-8, (1 - c) * d.spot_blend)
            biais, t = -c * mul, math.tan(min(d.spot_size / 2, 1.5))
        fort = max(d.diffuse_factor, d.specular_factor) * max(d.color) * abs(d.energy * 2 ** d.exposure) / 100
        porte = d.cutoff_distance if d.use_custom_distance else math.sqrt(fort / seuil)
        self._range(place=(*place, PROJECTEUR if d.type == "SPOT" else AMPOULE), axe=(*axe, max(.001, rayon)), droite=(0, 0, 0, 1 / max(porte, 1e-9) ** 2), couleur=couleur,
                    cone=(mul, biais, pres, loin), ombre=(len(self.ombres) if ombre else -1, 2 * t / CARTE, rayon / (2 * t), 0))
        if ombre:
            P = _ouvert(t, pres, loin)
            self.ombres += [P @ regarde(place, a, h) for a, h in (FACES if d.type == "POINT" else ((-axe, M[:3, 1]),))]

    def ajoute(self, o, seuil, ombres):
        """Une lampe de la compo"""
        d = o.data
        if d.type not in {"SUN", "POINT", "SPOT"} or d.use_nodes and d.node_tree and len(d.node_tree.nodes) > 2 or getattr(d, "use_temperature", False) or d.type == "SPOT" and d.use_square:
            refus.non("une sorte de lampe que le moteur ne connaît pas", o)
        if o.light_linking.receiver_collection or o.light_linking.blocker_collection:
            refus.non("une lampe réservée à certains objets", o)
        force = d.energy * 2 ** d.exposure * max(d.diffuse_factor, 1e-6)
        c, brille = np.array(d.color) * force, d.specular_factor / max(d.diffuse_factor, 1e-6)
        if not c.any():
            return
        if d.type == "SUN":
            z = np.array(o.matrix_world.normalized())[:3, 2]
            self.soleil(z, d.angle / 2, c, brille, ombres and d.use_shadow)
        else:
            self.locale(o, d, (*(c / (4 * math.pi)), brille), d.shadow_soft_size, ombres and d.use_shadow, seuil)

    def rangees(self):
        """→ (les lampes, leurs ombres une matrice après l'autre)"""
        O = np.array(self.ombres, np.float32).reshape(-1, 4, 4).transpose(0, 2, 1)
        return np.array(self.liste, LAMPE).reshape(-1), np.ascontiguousarray(O)
