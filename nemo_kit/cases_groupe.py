"""Œil, solo et cadenas : la case d'un calque choisi vaut pour tous les calques et dossiers choisis, comme dans After. Alt+clic sur solo : lui seul"""
import bpy
from . import dossier
from .reperes import T

DOSSIER = {"ak_visible": "ak_hide", "ak_solo": "ak_solo", "hide_select": "ak_lock"}      # la même case, sous le nom qu'elle a chez un dossier


def lit(x, case):
    if not isinstance(x, bpy.types.Collection):
        return getattr(x, case)
    v = getattr(x, DOSSIER[case])
    return not v if case == "ak_visible" else v


def met(x, case, v):
    if lit(x, case) == v:
        return
    if isinstance(x, bpy.types.Collection):
        setattr(x, DOSSIER[case], not v if case == "ak_visible" else v)
    elif not (case == "hide_select" and "ak_verrou" in x):       # verrouillé par son dossier : c'est lui qui décide
        setattr(x, case, v)
        if case == "hide_select" and v:
            x.select_set(False)


def groupe(context, x):
    """Tout ce qui est choisi si x en fait partie, sinon x seul"""
    L = list(dict.fromkeys(dossier.items(T().picked_layers(context), context.scene)))
    return L if x in L else [x]


def bascule(context, x, case, seul=False):
    """Change la case de x et de ce qui est choisi avec lui → la nouvelle valeur"""
    if seul and case == "ak_solo":
        s = context.scene
        reste = [q for q in [*(o for o in s.objects if not dossier.inner(o)), *s.collection.children_recursive] if q.ak_solo and q != x]
        v = bool(reste) or not x.ak_solo                # déjà seul en solo : tout revient
        for q in reste:
            q.ak_solo = False
        met(x, case, v)
        return v
    v = not lit(x, case)
    for q in groupe(context, x):
        met(q, case, v)
    return v
