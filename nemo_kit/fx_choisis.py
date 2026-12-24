"""Ce que la liste d'effets retient d'une fois sur l'autre : les favoris, les derniers posés, et la façon de la montrer"""
from . import fichiers
from .fx_table import FX

START = {"fav": ["blur", "glow", "shadow", "stroke", "fill", "degrade", "turb", "hue", "grains"], "rec": [], "vue": "FAV", "aspect": "VIGN", "boite": "simple"}      # au premier lancement : les plus courants


def _known(d):
    for k in ("fav", "rec"):
        d[k] = [q for q in d[k] if q in FX]


choix = fichiers.Choix("effets_choisis.json", START, _known)
all_, put, forget = choix.all, choix.put, choix.forget


def star(kind):
    """Ajoute aux favoris, ou retire"""
    choix.turn("fav", kind)


def used(kind):
    choix.first("rec", kind)
