"""Ce qu'une expression sait d'un calque montré ou non, et d'une compo qui n'existe pas. Pour les expressions écrites depuis la 0.8.8 :
les plus vieilles gardent leurs réponses, un ancien projet ne change pas d'image"""
import bpy
from . import decor_marques, decor_objets, dossiers_lus, parents_lus
from .comp import pixels
from .reperes import T, scenes

JUSTE = 3                                               # la marque « v » des expressions écrites depuis : bgColor, gaussRandom et une position lue dans une autre compo répondent comme After
NEUF = 2                                                # celle d'une expression écrite depuis la 0.8.8
MOTS = {"active", "enabled"}


def oeil(o):
    """Son œil et celui de ses dossiers, où que soit la tête de lecture"""
    if decor_marques.ailleurs(o):
        return not decor_objets.eteint(o)
    return bool(o.ak_visible) and not any(o in dossiers_lus.marked(s, "ak_hide") for s in o.users_scene[:1])


def lit(o, mot, f, note, scene):
    """enabled : l'œil. active : l'œil, et l'image f tombe dans la durée du calque"""
    note("A", o.name, "oeil")
    if mot == "enabled":
        return oeil(o)
    note("A", o.name, "inPoint")
    note("A", o.name, "outPoint")
    a, b = decor_marques.ailleurs(o) and decor_objets.lue.duree(o) or T().span_of(o, scene)
    return oeil(o) and a <= round(f, 3) < b + 1


def chez(o):
    """La compo où est ce calque"""
    return next(iter(scenes(o)), None)


def ailleurs(o, qui, note):
    """Ce qui manque à une position de ce calque, comptée depuis le coin de la compo ouverte, quand il est dans une autre compo que le calque de l'expression → (x, y) en pixels. qui : l'expression en cours, (calque, …, marque)"""
    moi, s = bpy.data.objects.get(qui[0]), bpy.context.scene
    a, b = chez(o), chez(moi) if moi else None
    if qui[-1] < JUSTE or a is None or b is None or a == b or s in o.users_scene:
        return 0.0, 0.0
    note("C", a.name, "width")
    note("C", a.name, "height")
    return tuple((v - w) / 2 for v, w in zip(pixels(a), pixels(s)))


def position(o, i, v, qui, note):
    """v : la position lue, entière ou sa composante i"""
    if parents_lus.up(o) or decor_marques.ailleurs(o):
        return v
    d = (*ailleurs(o, qui, note), 0)
    return v + d[i] if i is not None else [a + b for a, b in zip(v, d)]


def connue(nom, age, s, note):
    """La compo que nomme l'expression doit exister : sinon on lirait sans rien dire un calque de la compo ouverte"""
    if nom:
        note("C", nom, "name")
        if s is None and age >= NEUF:
            raise ValueError(f"composition introuvable : {nom}")
