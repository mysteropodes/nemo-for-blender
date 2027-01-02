"""Lire ce que vaut une prise d'une matière, sans carte graphique : les nœuds que le kit pose, calculés par numpy.
Un seul nombre quand rien ne dépend de l'endroit ; sinon une valeur par point. Un nœud inconnu est refusé, jamais deviné."""
import bpy
import numpy as np
from . import lit_flou_image, lit_video, refus_2d as refus
from .noeuds_fils import fils

POIDS = np.array((.2126, .7152, .0722))
FLOU_FAIT = {"ak_a": 1.0, "ak_doux": 1.0, "ak_fini": 0.0}       # le moteur dessine lui-même ce que ces marques du flou fin adoucissent


class Varie(Exception):
    """La valeur change d'un point à l'autre : il faut en faire une image"""


def lineaire(v):
    return np.where(v <= .04045, v / 12.92, np.power(np.maximum(v + .055, 0) / 1.055, 2.4))


def ecran(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= .0031308, v * 12.92, 1.055 * np.power(v, 1 / 2.4) - .055)


class Points:
    """Les endroits où lire une matière, dans le repère du calque : où, uv et cadre sont des tableaux (n, 3)"""

    def __init__(self, ou, uv, cadre):
        self.ou, self.uv, self.cadre = ou, uv, cadre


# ---------------------------------------------------------------- les calculs
def _divise(a, b):
    return np.where(b != 0, a / np.where(b != 0, b, 1), 0.0)


def _puissance(a, b):
    with np.errstate(all="ignore"):
        return np.nan_to_num(np.power(np.where((a < 0) & (b != np.round(b)), 0, a), b))


def _reste(a, b):
    return np.where(b != 0, a - np.floor(_divise(a, b)) * b, 0.0)


def _aller_retour(a, b):
    return np.where(b != 0, np.abs(_reste(_divise(a - b, b * 2), 1.0) * b * 2 - b), 0.0)


MATHS = {"ADD": np.add, "SUBTRACT": np.subtract, "MULTIPLY": np.multiply, "DIVIDE": _divise, "MAXIMUM": np.maximum, "MINIMUM": np.minimum, "POWER": _puissance,
         "GREATER_THAN": lambda a, b: (a > b) * 1.0, "LESS_THAN": lambda a, b: (a < b) * 1.0, "FLOORED_MODULO": _reste, "PINGPONG": _aller_retour, "ARCTAN2": np.arctan2,
         "SINE": np.sin, "COSINE": np.cos, "ABSOLUTE": np.abs, "SQRT": lambda a: np.sqrt(np.maximum(a, 0)), "FLOOR": np.floor, "CEIL": np.ceil, "FRACT": lambda a: a - np.floor(a),
         "ROUND": lambda a: np.floor(a + .5), "RADIANS": np.radians, "DEGREES": np.degrees, "SIGN": np.sign, "EXPONENT": np.exp, "LOGARITHM": lambda a, b: _divise(np.log(np.maximum(a, 1e-30)), np.log(np.maximum(b, 1e-30))),
         "COMPARE": lambda a, b, c: (np.abs(a - b) <= np.maximum(c, 1e-5)) * 1.0, "MULTIPLY_ADD": lambda a, b, c: a * b + c}
COMBIEN = {**dict.fromkeys(("SINE", "COSINE", "ABSOLUTE", "SQRT", "FLOOR", "CEIL", "FRACT", "ROUND", "RADIANS", "DEGREES", "SIGN", "EXPONENT"), 1), "COMPARE": 3, "MULTIPLY_ADD": 3}
VECTEURS = {k: MATHS[k] for k in ("ADD", "SUBTRACT", "MULTIPLY", "DIVIDE", "MAXIMUM", "MINIMUM", "ABSOLUTE", "FLOOR", "CEIL")} | {"FRACTION": MATHS["FRACT"]}


def _vers_teinte(c):
    r, v, b = np.moveaxis(c, -1, 0)
    haut, bas = c.max(-1), c.min(-1)
    d = haut - bas
    s = np.where(d > 0, d, 1)
    t = np.where(haut == r, (v - b) / s, np.where(haut == v, 2 + (b - r) / s, 4 + (r - v) / s)) / 6
    return np.where(d > 0, t - np.floor(t), 0), np.where(haut > 0, d / np.where(haut > 0, haut, 1), 0), haut


def _de_teinte(t, s, v):
    k = (np.stack([t, t - 1 / 3, t - 2 / 3], -1) % 1) * 6
    pur = np.clip(np.abs(k - 3) - 1, 0, 1)
    return v[..., None] * (1 - s[..., None] * (1 - pur))


# ---------------------------------------------------------------- la lecture
class Lecture:
    """Une matière vue d'un calque. marques : ce que valent les attributs de sa surface ({nom: nombre}, None si cela varie) ; tenues : ceux que le moteur calcule à sa place"""

    def __init__(self, o, marques=None, tenues=None):
        self.o, self.marques, self.tenues, self.points, self._vu = o, marques or {}, tenues or {}, None, {}
        self._amont = {}                                # entrée → la sortie qui l'alimente : Blender relit tous ses fils à chaque question
        self._rates = None                              # {nœud : ce qui l'a empêché d'être un nombre}, tant qu'une recette s'écrit
        self.nette = False                              # vrai : rendre l'image d'avant son flou
        self._nette = None                              # l'image d'avant son flou, gardée tant que seule la force du flou bouge
        self._sans_flou = None                          # pendant la lecture d'une image floue : les réglages lus comme nuls, pour l'avoir nette

    def nombre(self, prise, points=None):
        return self._depart(prise, points, "VALUE")

    def couleur(self, prise, points=None):
        return self._depart(prise, points, "RGBA")

    def _depart(self, prise, points, sorte):
        self.points, self._vu, self._sans_flou = points, {}, None
        with np.errstate(all="ignore"):
            return self.lit(prise, sorte)

    def lit(self, prise, sorte=None):
        """La valeur qui arrive à cette entrée, convertie comme le fait Blender"""
        sorte = sorte or prise.type
        qui = prise.as_pointer()
        if qui not in self._amont:
            q = fils(prise)[0].from_socket if prise.is_linked else None
            self._amont[qui] = q and (q, (q.node.name, q.identifier))
        if self._amont[qui] is None:
            v, avant = self.propre(prise), prise.type
            v = np.array(v, float) if hasattr(v, "__len__") else float(v)
        else:
            q, cle = self._amont[qui]
            if cle not in self._vu:
                f = getattr(self, "n_" + q.node.type.lower(), None)
                if f is None:
                    refus.non(f"sa matière emploie un nœud que l'essai ne lit pas ({q.node.name}, {q.node.type})", self.o)
                if self._rates and cle in self._rates:
                    raise self._rates[cle].with_traceback(None)
                try:
                    self._vu[cle] = f(q.node, q)
                except (Varie, refus.Refus) as e:
                    if self._rates is not None:
                        self._rates[cle] = e
                    raise
            v, avant = self._vu[cle], q.type
        v = np.asarray(v, float)
        if avant == "RGBA" and v.shape[-1:] == (4,):
            v = v[..., :3]
        avant, apres = ("VALUE" if t in {"INT", "BOOLEAN"} else t for t in (avant, sorte))
        if avant != "VALUE" and apres == "VALUE":
            return v @ POIDS if avant == "RGBA" else v.mean(-1)
        if avant == "VALUE" and apres != "VALUE":
            return np.repeat(v[..., None], 3, -1)
        return v

    def propre(self, prise):
        """Ce que vaut une entrée que rien n'alimente"""
        return prise.default_value

    def _varie(self, champ):
        if self.points is None:
            raise Varie
        return getattr(self.points, champ)

    # ---------------------------------------------------------------- d'où viennent les valeurs
    def n_rgb(self, n, q):
        return np.array(q.default_value)[:3]

    def n_value(self, n, q):
        return self.propre(q)

    def n_attribute(self, n, q):
        nom = n.attribute_name
        if n.attribute_type in {"OBJECT", "VIEW_LAYER"}:
            chez = (self.o, self.o.data) if n.attribute_type == "OBJECT" else (bpy.context.view_layer, bpy.context.scene)
            v = 1.0 if nom == "ak_exact" else 0.0 if self._sans_flou and nom in self._sans_flou else next((x[nom] for x in chez if x is not None and nom in x), 0.0)      # absent, Blender lit zéro. ak_exact : l'opacité d'un bloc attend son image entière (lit_pile.py)
            v = np.array(v, float) if hasattr(v, "__len__") else float(v)
        elif n.attribute_type == "INSTANCER":
            v = self.marques.get("copie " + nom, 0.0)
        elif n.attribute_type == "GEOMETRY":
            if nom == "ak_lieu" and self.tenues:        # la place dans le cadre du calque, notée par le flou fin
                c = self._varie("cadre").copy()
                c[..., 2] = 1
                return c
            v = self.tenues.get(nom, self.marques.get(nom, 0.0))
            if v is None:
                refus.non(f"sa surface porte une valeur qui varie ({nom})", self.o)
            v = np.array(v, float) if hasattr(v, "__len__") else v
        else:
            refus.non(f"attribut de sorte {n.attribute_type}", self.o)
        v = np.ravel(v)
        if q.name in {"Fac", "Factor"}:
            return float(v[:3].mean())
        if q.name == "Alpha":
            return float(v[3]) if len(v) > 3 else 1.0
        return v[:3] if len(v) > 2 else np.append(v, 0.0) if len(v) == 2 else np.repeat(v, 3)

    def n_tex_coord(self, n, q):
        if q.name == "UV":
            return self._varie("uv")
        if q.name == "Generated":
            return self._varie("cadre")
        if q.name == "Object" and n.object in {None, self.o}:
            return self._varie("ou")
        return refus.non(f"sa matière se place selon autre chose que le calque ({q.name})", self.o)

    def n_tex_image(self, n, q):
        c, a = self.image(n)
        return a if q.name == "Alpha" else c

    def taille(self, n):
        """(largeur, hauteur) de l'image de ce nœud"""
        i = n.image
        if i is not None and i.source in lit_video.SORTES:
            return lit_video.film(i).taille
        if i is None or i.source not in {"FILE", "GENERATED", "PACKED"} or not i.size[0]:
            refus.non("image absente", self.o)
        return tuple(i.size)

    def brute(self, n):
        """Ses pixels tels qu'écrits dans le fichier (hauteur, largeur, 4), de bas en haut. À ne pas changer sur place"""
        i, (l, h) = n.image, self.taille(n)
        if i.source in lit_video.SORTES:
            f = lit_video.numero(n)
            return lit_video.film(i, f).lit(f)
        p = np.empty(l * h * i.channels, np.float32)
        i.pixels.foreach_get(p)
        p = p.reshape(h, l, i.channels)
        return p if i.channels == 4 else np.concatenate([p[..., :3] if i.channels > 2 else np.repeat(p[..., :1], 3, -1), np.ones((h, l, 1), np.float32)], -1)

    def octets(self, n):
        """Les mêmes, en octets, première ligne en haut"""
        if n.image.source in lit_video.SORTES:
            f = lit_video.numero(n)
            return lit_video.film(n.image, f).octets(f)
        return (self.brute(n)[::-1] * 255 + .5).astype(np.uint8)

    def image(self, n):
        """(couleurs linéaires, opacité) de l'image à chaque point"""
        i, (l, h) = n.image, self.taille(n)
        if i.colorspace_settings.name not in {"sRGB", "Linear Rec.709"}:
            refus.non(f"image dans un espace de couleur particulier ({i.colorspace_settings.name})", self.o)
        uv = self.lit(n.inputs[0], "VECTOR") if n.inputs[0].is_linked else self._varie("uv")
        if uv is None:
            refus.non("image tordue par un effet", self.o)
        if (n.name, l, h) not in self._vu:
            p = self.brute(n).copy()
            if not i.is_float and i.colorspace_settings.name == "sRGB":
                p[..., :3] = lineaire(p[..., :3])
            self._vu[n.name, l, h] = p
        p = self._vu[n.name, l, h]
        x, y = uv[..., 0] * l - .5, uv[..., 1] * h - .5
        dehors = (uv[..., :2] < -1e-6).any(-1) | (uv[..., :2] > 1 + 1e-6).any(-1) if n.extension == "CLIP" else np.zeros(x.shape, bool)
        tour = (lambda v, t: v % t) if n.extension == "REPEAT" else lambda v, t: np.clip(v, 0, t - 1)
        a, b = np.floor(x + 1e-3), np.floor(y + 1e-3)
        u, v = np.clip(x - a, 0, 1), np.clip(y - b, 0, 1)
        if max(u.max(), v.max()) < 2e-3:                # pile sur les pixels de l'image
            r = p[tour(b, h).astype(int), tour(a, l).astype(int)]
        else:
            r = 0
            for j, kj in ((0, 1 - v), (1, v)):
                for k, kk in ((0, 1 - u), (1, u)):
                    r = r + p[tour(b + j, h).astype(int), tour(a + k, l).astype(int)] * (kj * kk)[..., None]
        return r[..., :3], np.where(dehors, 0, r[..., 3])

    def n_repeat_output(self, n, q):
        """Le flou fin d'une image : la somme de ses lectures → (couleur × opacité, opacité), adoucies par une vraie cloche"""
        flous = lit_flou_image.flous(self.o)
        debut = next((x for x in n.id_data.nodes if x.type == "REPEAT_INPUT" and x.paired_output == n), None)
        t = lit_flou_image.lue(n)
        if not flous or debut is None or t is None or self._sans_flou:
            refus.non("boucle que l'essai ne lit pas", self.o)
        self._varie("uv")
        cle = n.name, "adouci"
        if cle not in self._vu:
            force = {refus.kit("fx_pile").prop(i, "rayon") for i in flous}
            lu = lit_flou_image.reglages(self.o, n.id_data, force)
            if self._nette is None or lu is None or self._nette[0][0] is None or self._nette[0] != (lu, self.taille(t)):
                self._sans_flou = force
                c, a = self.lit(n.inputs["Couleur"], "RGBA"), self.lit(n.inputs["Transparence"], "VALUE")
                self._sans_flou = None
                w, h = self.taille(t)
                if a.shape != (h, w):
                    refus.non("image floue tordue par un effet", self.o)
                self._nette = (None if t.image.source in lit_video.SORTES else lu, (w, h)), np.concatenate([np.broadcast_to(c, (h, w, 3)), a[..., None]], -1).astype(np.float32)
            p = self._nette[1] if self.nette else lit_flou_image.cloche(self._nette[1], lit_flou_image.ecart(self.o, flous), t.extension != "CLIP")
            self._vu[cle] = p * float(debut.inputs[0].default_value)
        p = self._vu[cle]
        return p[..., 3] if q.name == "Transparence" else p[..., :3]

    def n_repeat_input(self, n, q):
        return 0.0 if q.type != "VECTOR" else np.zeros(3)

    def n_tex_white_noise(self, n, q):
        if not self._sans_flou:
            refus.non(f"sa matière emploie un nœud que l'essai ne lit pas ({n.name}, {n.type})", self.o)
        return np.full(3, .5)

    # ---------------------------------------------------------------- ce qu'on en fait
    def n_math(self, n, q):
        if n.operation not in MATHS:
            refus.non(f"calcul que l'essai ne fait pas ({n.operation})", self.o)
        v = MATHS[n.operation](*(self.lit(s, "VALUE") for s in n.inputs[:COMBIEN.get(n.operation, 2)]))
        return np.clip(v, 0, 1) if n.use_clamp else v

    def n_vect_math(self, n, q):
        k = n.operation
        a = self.lit(n.inputs[0], "VECTOR")
        if k == "SCALE":
            return a * np.asarray(self.lit(n.inputs["Scale"], "VALUE"))[..., None]
        if k == "LENGTH":
            return np.linalg.norm(a, axis=-1)
        if k in {"ABSOLUTE", "FLOOR", "CEIL", "FRACTION"}:
            return VECTEURS[k](a)
        b = self.lit(n.inputs[1], "VECTOR")
        if k == "DISTANCE":
            return np.linalg.norm(a - b, axis=-1)
        if k == "DOT_PRODUCT":
            return (a * b).sum(-1)
        if k not in VECTEURS:
            refus.non(f"calcul que l'essai ne fait pas ({k})", self.o)
        return VECTEURS[k](a, b)

    def n_mix(self, n, q):
        a, b, sorte = {"FLOAT": (2, 3, "VALUE"), "VECTOR": (4, 5, "VECTOR"), "RGBA": (6, 7, "RGBA")}.get(n.data_type, (0, 0, ""))
        if not sorte or n.data_type == "VECTOR" and n.factor_mode != "UNIFORM" or sorte == "RGBA" and n.blend_type not in {"MIX", "ADD", "MULTIPLY"}:
            refus.non(f"mélange que l'essai ne fait pas ({n.data_type})", self.o)
        k = self.lit(n.inputs[0], "VALUE") if not n.inputs[0].is_linked else None
        if k is not None and k in (0.0, 1.0) and (sorte != "RGBA" or n.blend_type == "MIX") and not (sorte == "RGBA" and n.clamp_result):
            return self.lit(n.inputs[b if k else a], sorte)
        a, b = self.lit(n.inputs[a], sorte), self.lit(n.inputs[b], sorte)
        if sorte == "RGBA" and n.blend_type != "MIX":
            b = a + b if n.blend_type == "ADD" else a * b
        if a.shape == b.shape and np.array_equal(a, b):
            return a                                    # deux fois la même chose : la dose n'y change rien
        k = self.lit(n.inputs[0], "VALUE")
        k = np.clip(k, 0, 1) if n.clamp_factor else k
        v = a + (b - a) * (k if sorte == "VALUE" else np.asarray(k)[..., None])
        return np.clip(v, 0, 1) if sorte == "RGBA" and n.clamp_result else v

    def n_clamp(self, n, q):
        return np.clip(self.lit(n.inputs[0]), self.lit(n.inputs[1]), self.lit(n.inputs[2]))

    def n_gamma(self, n, q):
        c, g = self.lit(n.inputs[0], "RGBA"), np.asarray(self.lit(n.inputs[1]))[..., None]
        return np.where(c > 0, np.power(np.maximum(c, 1e-30), g), c)

    def n_hue_sat(self, n, q):
        c = self.lit(next(p for p in n.inputs if p.type == "RGBA"), "RGBA")
        t, s, v = _vers_teinte(c)
        h, sat, val, k = (self.lit(p, "VALUE") for nom in ("Hue", "Saturation", "Value", "Fac") for p in n.inputs if p.name.startswith(nom))
        t = t + h + .5
        out = np.maximum(_de_teinte(t - np.floor(t), np.clip(s * sat, 0, 1), v * val), 0)
        return c + (out - c) * np.asarray(k)[..., None]

    def n_brightcontrast(self, n, q):
        c, l, k = self.lit(n.inputs[0], "RGBA"), self.lit(n.inputs[1], "VALUE"), self.lit(n.inputs[2], "VALUE")
        return np.maximum(c * np.asarray(1 + k)[..., None] + np.asarray(l - k * .5)[..., None], 0)

    def n_invert(self, n, q):
        c, k = self.lit(n.inputs["Color"], "RGBA"), np.asarray(self.lit(n.inputs["Fac"], "VALUE"))[..., None]
        return c + (1 - 2 * c) * k

    def n_rgbtobw(self, n, q):
        return self.lit(n.inputs[0], "RGBA") @ POIDS

    def n_sepxyz(self, n, q):
        return self.lit(n.inputs[0], "VECTOR")[..., list(n.outputs).index(q)]

    def n_separate_color(self, n, q):
        if n.mode != "RGB":
            refus.non("couleur séparée autrement qu'en rouge, vert et bleu", self.o)
        return self.lit(n.inputs[0], "RGBA")[..., list(n.outputs).index(q)]

    def n_combxyz(self, n, q):
        return np.stack(np.broadcast_arrays(*(self.lit(s, "VALUE") for s in n.inputs[:3])), -1)

    def n_combine_color(self, n, q):
        if n.mode != "RGB":
            refus.non("couleur composée autrement qu'en rouge, vert et bleu", self.o)
        return self.n_combxyz(n, q)

    def n_valtorgb(self, n, q):
        r, v = n.color_ramp, self.lit(n.inputs[0], "VALUE")
        if q.name == "Alpha":
            refus.non("dégradé dont l'opacité sert", self.o)
        if r.color_mode == "RGB" and r.interpolation in {"LINEAR", "CONSTANT"}:
            P, C = np.array([e.position for e in r.elements]), np.array([tuple(e.color)[:3] for e in r.elements])
            if r.interpolation == "CONSTANT":
                return C[np.clip(np.searchsorted(P, v, "right") - 1, 0, len(P) - 1)]
            return np.stack([np.interp(v, P, C[:, i]) for i in range(3)], -1)
        table = np.array([tuple(r.evaluate(i / 1023))[:3] for i in range(1024)])
        return table[np.clip(np.round(v * 1023), 0, 1023).astype(int)]

    def n_map_range(self, n, q):
        if n.data_type != "FLOAT" or n.interpolation_type not in {"LINEAR", "SMOOTHSTEP"}:
            refus.non("changement d'échelle que l'essai ne fait pas", self.o)
        v, a, b, c, d = (self.lit(s, "VALUE") for s in n.inputs[:5])
        k = _divise(v - a, b - a)
        k = np.clip(k, 0, 1) if n.clamp or n.interpolation_type == "SMOOTHSTEP" else k
        k = k * k * (3 - 2 * k) if n.interpolation_type == "SMOOTHSTEP" else k
        return c + (d - c) * k
