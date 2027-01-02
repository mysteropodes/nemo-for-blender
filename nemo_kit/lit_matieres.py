"""L'habit d'une forme : la couleur, l'opacité et, si elles changent d'un point à l'autre, l'image qui les remplace (dégradé, calque image, volet, effet de couleur)."""
import os
import numpy as np
from . import lit_calculs, lit_flou_image, lit_video, noeuds_fils, refus_2d as refus
from .noeuds_2d import FLOU_FAIT, POIDS, Lecture, Points, Varie, ecran
from .noeuds_fils import fils

PX = 100.0                                              # pixels de la compo pour une unité (comp.py)
GRAND, DOUX = 1024, 192                                 # points de côté, au plus, d'une image calculée ici ; bien moins quand rien n'y est net
CARTE = not os.environ.get("SANS_CARTE")             # pour comparer : les matières calculées par numpy, comme au début
NETS = {"FLOOR", "ROUND", "CEIL", "FRACT", "GREATER_THAN", "LESS_THAN", "FLOORED_MODULO", "PINGPONG", "COMPARE"}


_AMONTS = {}                                            # entrée → les nœuds en amont ; vidé à l'ouverture d'une compo


def oublie():
    """Une autre compo s'ouvre : ses matières ont pu changer"""
    _AMONTS.clear()
    noeuds_fils.oublie()


def _amonts(prise):
    """Tous les nœuds en amont, dans l'ordre où on les rencontre. Blender relit tous ses fils à chaque question : une seule fois suffit"""
    cle = prise.id_data.as_pointer(), prise.as_pointer()
    if cle not in _AMONTS:
        L, vu, pile = [], set(), [prise]
        while pile:
            s = pile.pop()
            if isinstance(s, tuple):
                n = s[0]
                if n.name in vu:
                    continue
                vu.add(n.name)
                L.append(n)
                pile += list(n.inputs)[::-1]
            else:
                pile += [(l.from_node,) for l in fils(s)][::-1]
        _AMONTS[cle] = L
    return _AMONTS[cle]


def _contient(prise, test):
    """Un nœud de cette sorte se trouve-t-il en amont ?"""
    return any(test(n) for n in _amonts(prise))


def _net(n):
    """Ce nœud peut-il faire un bord net ?"""
    if n.type == "VALTORGB":
        P = [e.position for e in n.color_ramp.elements]
        return n.color_ramp.interpolation == "CONSTANT" or any(b - a < .05 for a, b in zip(P, P[1:]))
    return n.type == "MAP_RANGE" or n.type == "MATH" and n.operation in NETS


def _facteurs(o, prise):
    """Une opacité faite d'une suite de produits → ses facteurs ; ceux des caches, que le moteur dessine, n'y sont pas"""
    S, out = {x for q in refus.kit("caches").live(o) for x in refus.kit("mattes_image").sources(q)}, []

    def cache(n):
        return n.type == "ATTRIBUTE" and n.attribute_name.startswith("ak_m") and n.attribute_name[4:].isdigit() or n.type == "TEX_COORD" and n.object in S
    while prise.is_linked and (n := fils(prise)[0].from_node).type == "MATH" and n.operation == "MULTIPLY" and (not n.use_clamp or n.name.startswith("AK_Opacite")):      # celle du calque est déjà entre 0 et 1
        if not (S and _contient(n.inputs[1], cache)):
            out.append(n.inputs[1])
        prise = n.inputs[0]
    return [*out, prise]


class Habit:
    """Ce que dit une matière pour un morceau d'un calque. flou : le moteur adoucit lui-même son bord"""

    def __init__(self, o, morceau, matiere=None, flou=False):
        self.o, self.morceau, self.m = o, morceau, matiere or morceau.matiere
        self.lecture, self.doux, self._calculs = Lecture(o, morceau.marques, FLOU_FAIT if flou else None), flou, {}
        self.couleur, alpha, self.ajoute = _prises(o, self.m)
        self.fixes, self.varies = [], []
        for f in _facteurs(o, alpha):
            try:
                self.lecture.nombre(f)
                self.fixes.append(refus.opacite(o, f, self.lecture))
            except (Varie, refus.Refus):                # ce que l'on ne sait pas lire ici, la carte le calculera peut-être
                self.varies.append(f)
        try:
            self.lecture.couleur(self.couleur)
            self.uni = True
        except (Varie, refus.Refus):
            self.uni = False
        self._direct = None
        self.anime = bool(refus.courbes(self.m) | refus.courbes(self.m.node_tree))
        boucle = None if self.uni else lit_flou_image.boucle(self.couleur, self.varies)
        try:
            self.flou, self.tendu = (lit_flou_image.flous(o), lit_flou_image.tendu(boucle)) if boucle and not flou else ([], False)
        except refus.Refus:                             # un flou d'une autre sorte : la carte seule sait le faire
            self.flou, self.tendu = [], False
        self.lecture.nette = bool(self.flou)            # l'image reste nette ici : le moteur l'adoucit

    @property
    def peint(self):
        """Faut-il une image pour cette matière ?"""
        return bool(self.varies) or not self.uni

    def force(self):
        """L'opacité telle quelle : une lueur peut dépasser 100 %"""
        v = 1.0
        for f in self.fixes:
            v *= float(f())
        return max(0.0, v)

    def opacite(self):
        return min(1.0, self.force())

    def teinte(self):
        """La couleur unie ; blanc quand une image la remplace"""
        return self.lecture.couleur(self.couleur) if self.uni else (1.0, 1.0, 1.0)

    def change(self):
        """La couleur ou l'image peuvent-elles changer d'une image de la compo à l'autre ?"""
        return self.anime or bool((self.lus() | {"nla_tracks"}) & refus.courbes(self.o))

    def lus(self):
        """Les réglages du calque dont dépend l'image"""
        noms = set()

        def note(n):
            if n.type == "ATTRIBUTE" and n.attribute_type == "OBJECT":
                noms.add(f'["{n.attribute_name}"]')
            return False
        for s in (self.couleur, *self.varies):
            _contient(s, note)
        return noms - {f'["{refus.kit("fx_pile").prop(i, "rayon")}"]' for i in self.flou}

    # ---------------------------------------------------------------- l'image
    def _cadre(self):
        """→ (images lues, largeur, hauteur, I et t : de ses pixels au calque, la même chose en six nombres). Un calque image se lit sur ses propres pixels"""
        from mathutils import Matrix
        x0, y0, x1, y1 = self.morceau.image
        images = []
        for s in (self.couleur, *self.varies):
            _contient(s, lambda n: n.type == "TEX_IMAGE" and not images.append(n) and False)
        uv = self.morceau.uv
        if images and uv is not None:
            w, h = self.lecture.taille(images[0])
            inverse = Matrix(((*uv[0][:2],), (*uv[1][:2],))).inverted_safe()
            I = np.array(inverse) @ np.diag((1 / w, 1 / h))
            t = np.array(inverse) @ -uv[:, 2]
        else:
            l, k = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
            most = GRAND if any(_contient(s, _net) for s in (self.couleur, *self.varies)) else DOUX
            w, h = (int(min(most, max(16, np.ceil(v * PX)))) for v in (l, k))
            I, t = np.diag((l / w, k / h)), np.array((x0, y0))
        return images, w, h, I, t, (*I[:, 0], *-I[:, 1], *(t + I[:, 1] * h))

    def _grille(self):
        """→ (points, largeur, hauteur, matrice de l'image au calque, photo ?)"""
        (x0, y0, x1, y1), uv = self.morceau.cadre, self.morceau.uv
        images, w, h, I, t, M = self._cadre()
        j, i = np.meshgrid(np.arange(w) + .5, np.arange(h)[::-1] + .5)      # première ligne en haut
        ou = np.stack([j, i], -1) @ I.T + t
        z = np.zeros((h, w, 1))
        P = Points(np.concatenate([self.morceau.chez(ou), z], -1), None if uv is None else np.concatenate([ou @ uv[:, :2].T + uv[:, 2], z], -1),
                   np.concatenate([(ou - (x0, y0)) / (max(x1 - x0, 1e-9), max(y1 - y0, 1e-9)), z], -1))
        if images and uv is not None:                   # exactement au milieu de chaque pixel
            P.uv = np.concatenate([np.stack([j / w, i / h], -1), z], -1)
        return P, w, h, M, bool(images)

    def empreinte(self):
        """Ce qui décide de l'image : tant que cela ne change pas, elle non plus. None si on ne sait pas le dire"""
        films, autres = [], refus.courbes(self.m)
        for n in self.m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image is not None and n.image.source in lit_video.SORTES:
                films.append(n)
        autres |= refus.courbes(self.m.node_tree) - {f'nodes["{n.name}"].image_user.frame_offset' for n in films}
        if autres:
            return None
        v = [self.o.get(k[2:-2]) for k in sorted(self.lus())]
        return [lit_video.numero(n) for n in films], [tuple(x) if hasattr(x, "__len__") else x for x in v]

    def _droite(self):
        """Le nœud de la vidéo, si le calque la montre sans rien changer à ses couleurs. Essayé une fois, avec du bruit à la place de la vidéo"""
        if self._direct is None:
            self._direct, L = False, []
            for s in (self.couleur, *self.varies):
                _contient(s, lambda n: n.type == "TEX_IMAGE" and not L.append(n) and False)
            noms = {n.name for n in L}
            if self.morceau.uv is None or len({n.image for n in L}) != 1 or self.lus() or L[0].image.source not in lit_video.SORTES or self.empreinte() is None:
                return False
            l, h = self.lecture.taille(L[0])
            bruit = np.random.default_rng(1).integers(60, 256, (h, l, 4)).astype(np.float32) / 255
            self.lecture.brute = lambda n: bruit if n.name in noms else refus.non("image inconnue", self.o)
            q = self._calcule()[0].astype(int)
            del self.lecture.brute
            attendu = np.round(bruit[::-1] * 255)
            plein = bool((q[..., 3] == 255).all())      # la vidéo n'a pas de transparence, ou le calque n'en tient pas compte
            if np.abs(q[..., :3] - attendu[..., :3]).max() <= 1 and (plein or np.abs(q[..., 3] - attendu[..., 3]).max() <= 1):
                self._direct = L[0], plein
        return self._direct

    def calcul(self, clarte=False):
        """De quoi faire faire cette image par la carte ; None si elle ne sait pas : image() la calcule alors ici"""
        if clarte not in self._calculs:
            try:
                self._calculs[clarte] = lit_calculs.Calcul(self, clarte) if CARTE else None
            except refus.Refus as e:
                self.raison = str(e)
                self._calculs[clarte] = None
        return self._calculs[clarte]

    def image(self, clarte=False):
        """→ (pixels, matrice, réduite). clarte : pour un cache, l'opacité seule, multipliée par la luminance"""
        if self.calcul(clarte) is None and CARTE:
            try:
                return self._calcule(clarte)
            except refus.Refus as e:
                raise refus.Refus(f"{e} ; {self.raison}") from None
        direct = None if clarte else self._droite()
        if not direct:
            return self._calcule(clarte)
        n, plein = direct
        q = (self.lecture.brute(n)[::-1] * 255 + .5).astype(np.uint8)
        if plein:
            q[..., 3] = 255
        return q, self._cadre()[5], True

    def _calcule(self, clarte=False):
        P, w, h, M, photo = self._grille()
        if P.uv is None and _contient(self.couleur, lambda n: n.type == "TEX_COORD" and any(q.name == "UV" and q.is_linked for q in n.outputs)):
            refus.non("image pliée ou déformée", self.o)
        c = np.broadcast_to(self.lecture.couleur(self.couleur, P), (h, w, 3))
        a = np.ones((h, w))
        for f in self.varies:
            a = a * self.lecture.nombre(f, P)
        if clarte:
            a = a * np.power(np.maximum(c @ POIDS, 0), 1 / 2.2)
            c = np.ones_like(c)
        q = np.empty((h, w, 4), np.uint8)
        q[..., :3], q[..., 3] = np.round(ecran(c) * 255), np.round(np.clip(a, 0, 1) * 255)
        return q, M, photo


# ---------------------------------------------------------------- les matières du kit
def _prises(o, m):
    """→ (prise de couleur, prise d'opacité, s'ajoute à ce qui est dessous)"""
    if m is None or m.node_tree is None:
        refus.non("sans matière", o)
    if m.surface_render_method != "BLENDED":
        refus.non("matière qui n'est pas en fondu", o)
    s = next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    b = fils(s.inputs["Surface"])[0].from_node if s and s.inputs["Surface"].is_linked else None
    if b is None or s.inputs["Displacement"].is_linked or s.inputs["Volume"].is_linked:
        refus.non("matière particulière", o)
    if b.type == "BSDF_PRINCIPLED":
        return *refus.matiere(o, m), False
    amont = [fils(q)[0].from_node if q.is_linked else None for q in b.inputs if q.type == "SHADER"]
    if b.type == "MIX_SHADER" and refus.kit("eclairage").est(o) and amont[1] and amont[1].type == "ADD_SHADER":      # un contour éclairé (eclairage.nuance)
        L = [fils(q)[0].from_node if q.is_linked else None for q in amont[1].inputs]
        if [n and n.type for n in L] == ["EMISSION", "BSDF_DIFFUSE"] and amont[0] and amont[0].type == "BSDF_TRANSPARENT":
            return L[0].inputs[0], b.inputs[0], False
    e, clair = next((n for n in amont if n and n.type == "EMISSION"), None), next((n for n in amont if n and n.type == "BSDF_TRANSPARENT"), None)
    if e is None or clair is None or clair.inputs[0].is_linked or tuple(clair.inputs[0].default_value)[:3] != (1, 1, 1):
        refus.non("matière particulière", o)
    if b.type == "MIX_SHADER" and amont[1] == e and not e.inputs[1].is_linked and e.inputs[1].default_value == 1:
        return e.inputs[0], b.inputs[0], False
    if b.type == "ADD_SHADER":
        return e.inputs[0], e.inputs[1], True
    return refus.non("matière particulière", o)
