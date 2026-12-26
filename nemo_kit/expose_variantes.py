"""Les variantes d'une compo : des séries de réglages qui portent un nom (une langue, une couleur, un client), rangées dans l'original et posées d'un clic sur n'importe quel exemplaire.
Une variante ne retient que ce qu'elle change : « Anglais » ne touche qu'aux textes, « Bleu » qu'à la couleur, et les deux se cumulent."""
import json
import bpy
from bpy.props import CollectionProperty, IntProperty, PointerProperty, StringProperty
from . import expose, expose_habit as habit
from .comp_lu import comp_of, uses


class AK_VarianteValeur(bpy.types.PropertyGroup):
    num: IntProperty()
    valeur: StringProperty()                            # un nombre, une couleur, un texte
    image: PointerProperty(type=bpy.types.Image)
    police: PointerProperty(type=bpy.types.VectorFont)


class AK_Variante(bpy.types.PropertyGroup):
    nom: StringProperty(name="Nom")
    valeurs: CollectionProperty(type=AK_VarianteValeur)


def values(s, v):
    """{réglage: sa valeur dans la variante}, pour les réglages qui existent encore"""
    E, out = {e.num: e for e in expose.listed(s)}, {}
    for q in v.valeurs:
        e = E.get(q.num)
        x = q.image if e and e.genre == "IMG" else q.police if e and e.genre == "POL" else json.loads(q.valeur or "null")
        if e and x is not None:
            out[e] = x
    return out


def active(k, v):
    """L'exemplaire porte-t-il toutes les valeurs de cette variante ?"""
    V = values(comp_of(k), v)
    return bool(V) and all(not habit.keyed(k, e) and expose.same(habit.plain(habit.held(k, e)), habit.plain(x)) for e, x in V.items())


def changes(k):
    """Ce qu'une nouvelle variante retiendrait : les réglages changés ici, sauf ceux que porte déjà une variante active"""
    s = comp_of(k)
    st = habit.state(k)
    L = [e for e in expose.listed(s) if habit.changed(k, e, st) and not habit.keyed(k, e)]
    mine = {e for v in s.ak_variantes if active(k, v) for e in values(s, v)}
    return [e for e in L if e not in mine]


def _fill(v, k, E):
    v.valeurs.clear()
    for e in E:
        q, x = v.valeurs.add(), habit.held(k, e)
        q.num = e.num
        if e.genre == "IMG":
            q.image = x
        elif e.genre == "POL":
            q.police = x
        else:
            q.valeur = json.dumps(habit.plain(x), ensure_ascii=False)


def keep(k, name):
    """Garde les réglages de cet exemplaire comme variante → elle, ou None s'il n'y a rien à garder"""
    s, E = comp_of(k), changes(k)
    if not E:
        return None
    names, i, n = {v.nom for v in s.ak_variantes}, 2, name
    while n in names:
        n, i = f"{name} {i}", i + 1
    v = s.ak_variantes.add()
    v.nom = n
    _fill(v, k, E)
    return v


def wear(k, v):
    """Pose la variante ; si l'exemplaire la porte déjà, la retire"""
    on = active(k, v)
    for e, x in values(comp_of(k), v).items():
        habit.reset(k, e)
        if not on:
            habit.give(k, e, x)


def bare(k):
    """L'original : plus rien de changé"""
    for e in expose.listed(comp_of(k)):
        habit.reset(k, e)


def update(k, v):
    """La variante prend les valeurs de cet exemplaire ; ceux qui la portaient suivent → combien"""
    s = comp_of(k)
    worn = [q for c in bpy.data.scenes for q in uses(c) if q != k and comp_of(q) == s and active(q, v)]
    E = [e for e in values(s, v) if not habit.keyed(k, e)]
    _fill(v, k, E)
    for q in worn:
        for e, x in values(s, v).items():
            habit.give(q, e, x)
    return len(worn)


classes = (AK_VarianteValeur, AK_Variante)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_variantes = CollectionProperty(type=AK_Variante)


def unregister():
    del bpy.types.Scene.ak_variantes
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
