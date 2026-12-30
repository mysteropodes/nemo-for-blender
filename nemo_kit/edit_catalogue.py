"""Les assets du mode Edit qui ne sont pas des fichiers : titres et habillages. Chacun se fabrique dans la compo avec les calques et les effets du kit, donc tout s'y règle ensuite"""
import bpy
from . import boite_pose, fx, noms_texte, text_prets
from .comp import size_units
from .layers import add_layer, flat_material, make_gradient, plane_mesh
from .reperes import T

DUREE = 4                                               # secondes
# clé : (nom, texte, arrivée des lettres, modèle de boîte, taille en part de la hauteur, (x, y) en part de la compo depuis le centre, calé à gauche)
TITRES = {"grand": ("Grand titre", "Titre", "TRACK", "", .17, (0, 0), False), "monte": ("Titre qui monte", "Titre", "UP", "", .13, (0, 0), False), "machine": ("Machine à écrire", "Il était une fois", "TYPE", "", .09, (0, 0), False),
          "grossit": ("Titre qui grossit", "Titre", "POP", "", .15, (0, 0), False), "vague": ("Titre en vague", "Titre", "WAVE", "", .13, (0, 0), False), "soustitre": ("Sous-titre", "Le texte du dialogue", "", "soustitre", .055, (0, -.38), False)}
BANDEAUX = {"nom": ("Nom à l'écran", "Prénom Nom", "SLIDE", "barre", .065, (-.42, -.32), True), "etiquette": ("Étiquette", "En direct", "FADE", "etiquette", .05, (-.42, .38), True), "ruban": ("Ruban", "Chapitre 1", "UP", "ruban", .07, (0, -.3), False),
            "pinceau": ("Coup de pinceau", "Titre", "FADE", "pinceau", .11, (0, 0), False), "viseur": ("Viseur", "Titre", "TRACK", "viseur", .1, (0, 0), False)}
FONDS = {"uni": "Fond uni", "degrade": "Fond dégradé"}
AMBIANCES = {"vignette": "Vignettage", "grain": "Grain"}


def nom(cle):
    for D in (TITRES, BANDEAUX):
        if cle in D:
            return D[cle][0]
    return FONDS.get(cle) or AMBIANCES[cle]


def _texte(context, cle):
    n, mots, arrive, boite, taille, (x, y), gauche = TITRES.get(cle) or BANDEAUX[cle]
    w, h = size_units(context.scene)
    cu = bpy.data.curves.new(n, "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = bpy.app.translations.pgettext_data(mots), h * taille, "LEFT" if gauche else "CENTER", "CENTER"
    o = add_layer(context, bpy.data.objects.new(n, cu), flat_material(n, (.95, .95, .95)))
    noms_texte.start(o)
    o.location.x, o.location.y = o.location.x + x * w, o.location.y + y * h
    if boite:
        i = fx.add(context, o, "boite")
        if i is not None:
            boite_pose.dress(o, i, boite)
    if arrive:
        text_prets.animate(context, o, arrive)
    return o


def _ambiance(context, cle):
    o = fx.adjust_layer(context)
    o.name = nom(cle)
    fx.add(context, o, cle)
    return o


def _fond(context, cle):
    n = nom(cle)
    m = flat_material(n, (.06, .09, .2))
    if cle == "degrade":
        make_gradient(m, (.12, .2, .55), (.02, .02, .06))
    return add_layer(context, bpy.data.objects.new(n, plane_mesh(n, *size_units(context.scene))), m)


class Asset:
    """Se pose comme un média : on l'appelle avec l'image où il commence et sa longueur → le calque"""

    def __init__(self, cle):
        self.cle, self.name, self.duree = cle, nom(cle), DUREE

    def __call__(self, context, a, n):
        s = context.scene
        s.frame_current = a
        o = (_texte if self.cle in TITRES or self.cle in BANDEAUX else _ambiance if self.cle in AMBIANCES else _fond)(context, self.cle)
        T().give_span(o, s)
        T().set_span(o, a, a + n - 1)
        return o
