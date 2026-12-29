"""Ce qu'une expression sait d'un calque montré ou non, et d'une compo qui n'existe pas. Pour les expressions écrites depuis la 0.8.8 :
les plus vieilles gardent leurs réponses, un ancien projet ne change pas d'image"""
from . import dossiers_lus
from .reperes import T

NEUF = 2                                                # la marque « v » d'une expression écrite depuis la 0.8.8
MOTS = {"active", "enabled"}


def oeil(o):
    """Son œil et celui de ses dossiers, où que soit la tête de lecture"""
    return bool(o.ak_visible) and not any(o in dossiers_lus.marked(s, "ak_hide") for s in o.users_scene[:1])


def lit(o, mot, f, note, scene):
    """enabled : l'œil. active : l'œil, et l'image f tombe dans la durée du calque"""
    note("A", o.name, "oeil")
    if mot == "enabled":
        return oeil(o)
    note("A", o.name, "inPoint")
    note("A", o.name, "outPoint")
    a, b = T().span_of(o, scene)
    return oeil(o) and a <= round(f, 3) < b + 1


def connue(nom, age, s, note):
    """La compo que nomme l'expression doit exister : sinon on lirait sans rien dire un calque de la compo ouverte"""
    if nom:
        note("C", nom, "name")
        if s is None and age >= NEUF:
            raise ValueError(f"composition introuvable : {nom}")
