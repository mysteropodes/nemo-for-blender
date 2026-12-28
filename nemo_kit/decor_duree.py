"""Le début et la fin d'un objet de la scène 3D : hors de sa barre, l'objet et ce qu'il porte ne se voient pas. Les images sont celles de la scène 3D.
Ce sont des liens natifs de Blender sur « caché au rendu » et « caché dans la vue » : ils tiennent sans l'extension."""
import bpy
from . import matiere3d
from .decor_duree_lue import DEBUT, FIN, NOM, OEIL, VUES, duree, liens
from .decor_marques import du
from .matiere3d import montants
from .reperes import T


def montree(c, o):
    """La barre à dessiner : la sienne, sinon celle du calque de la scène 3D"""
    k = du(c)
    return duree(o) or (T().span_of(k, c) if k is not None else (c.frame_start, c.frame_end))


def _se_voit(o):
    return o.library is None and (o.type != "EMPTY" or o.instance_type == "COLLECTION")


def _voulus(o):
    """Ce que lisent ses liens : son œil, puis le début et la fin de chacun de ceux qui en ont, lui et ses parents"""
    L = [q for q in (o, *montants(o)) if duree(q)][:6]
    return [(o, f'["{OEIL}"]')] + [(q, f'["{p}"]') for q in L for p in (DEBUT, FIN)] if L else []


def _bien(o):
    V, D = _voulus(o), liens(o)
    if not V:
        return not D
    return len(D) == 2 and all([(v.targets[0].id, v.targets[0].data_path) for v in d.driver.variables] == V for d in D)


def _libre(o):
    """Sa visibilité n'est-elle ni animée ni pilotée par quelqu'un d'autre ?"""
    a = o.animation_data
    return not a or not any(f.data_path in VUES for f in T().curves_of(o)) and not [d for d in a.drivers if d.data_path in VUES and d not in liens(o)]


def _relie(o):
    V, D = _voulus(o), liens(o)
    if not D and V:
        o[OEIL] = int(o.hide_render)
    for d in D:
        o.animation_data.drivers.remove(d)
    if not V:
        o.hide_render = o.hide_viewport = bool(o.pop(OEIL, 0))
        return
    for vue in VUES:
        d = o.driver_add(vue).driver
        d.type = "SCRIPTED"
        for n, (q, chemin) in enumerate(V):
            v = d.variables.new()
            v.name = f"{NOM}{n}"
            v.targets[0].id, v.targets[0].data_path = q, chemin
        d.expression = " or ".join([f"{NOM}0 > 0"] + [f"frame < {NOM}{n} or frame > {NOM}{n + 1}" for n in range(1, len(V), 2)])


def accorde(s):
    """Un objet rangé dans un groupe qui a une durée, ou qui en sort → a-t-on touché à quelque chose ?"""
    L = [o for o in s.objects if o is not None and _se_voit(o) and not _bien(o) and _libre(o)]
    if L:
        for q in {q for o in L for q in (o, *montants(o))}:
            q.update_tag()
        bpy.context.view_layer.update()                 # les réglages neufs existent avant qu'on les lise
    for o in L:
        _relie(o)
        matiere3d.relit(o)
    return bool(L)


def donne(c, o, a, b):
    """Pose le début et la fin. La première fois, les liens se font"""
    neuf = duree(o) is None
    o[DEBUT], o[FIN] = round(a), max(round(a), round(b))
    if neuf:
        accorde(o.users_scene[0])
        return [q for q in (o, *o.children_recursive) if _se_voit(q) and not _libre(q)]
    o.update_tag(refresh={"OBJECT"})
    return []


def rend(o):
    """Il dure de nouveau autant que la scène 3D"""
    for p in (DEBUT, FIN):
        o.pop(p, None)
    accorde(o.users_scene[0])
