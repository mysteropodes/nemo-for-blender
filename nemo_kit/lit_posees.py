"""Les compos posées dans celle que lit le moteur 2D, pour l'aperçu : on ne lit que celles qui se voient. Un film monté en contient des dizaines, l'une après l'autre ; les ouvrir toutes prendrait plus de temps que de les dessiner.
Et le temps de chaque calque : celui de la compo posée où il est."""
import contextlib
import bpy
from . import comp_lu, film_marques, refus_2d, temps_lecture

TEMPS = {'["ak_remap"]', '["ak_image"]', '["ak_case"]'}  # le temps d'une compo posée : Blender le calcule, son contenu le suit
_serie = {}                                             # pendant une série d'images : les compos posées de celle qu'on regarde
_heure = [None, None]                                   # (compo, image), et la fonction calque → son image


# ---------------------------------------------------------------- le temps
def image(o):
    """L'image, parfois entre deux, que joue ce calque"""
    s = bpy.context.scene
    if not temps_lecture.used(s):
        return s.frame_current_final
    cle = s.session_uid, s.frame_current_final
    if _heure[0] != cle:
        _heure[:] = cle, temps_lecture.clock(s, s.frame_current_final)
    return _heure[1](o)


def case(o):
    """La même, entière : celle où un calque entre et sort"""
    s = bpy.context.scene
    return temps_lecture.case(image(o)) if temps_lecture.used(s) else s.frame_current


def oublie():
    _heure[:] = None, None


# ---------------------------------------------------------------- lesquelles
def groupes(scene):
    """{contrôle d'une compo posée ici: ce qu'elle dessine}. Celles qu'elle contient elle-même en font partie. Lu une fois par série d'images : l'aperçu, pendant ce temps, est seul à toucher au projet"""
    if _serie.get("compo") == scene.session_uid:
        return _serie["groupes"]
    out, D = {}, None

    def walk(c):
        nonlocal D
        for q in c.children:
            k = comp_lu.dossier.ctl(q)
            if comp_lu.comp_of(k) is None:
                walk(q)
                continue
            p = k.get(film_marques.SHEET) if film_marques.filmed_(k) else None
            D = D or {o for o in refus_2d.kit("fusion_ordre").drawn(scene, lambda o: o.type != "EMPTY" and not comp_lu.dossier.is_ctl(o))}
            out[k] = [p] if p is not None else [o for o in q.all_objects if o in D]
    walk(scene.collection)
    if "ouverte" in _serie:
        _serie.update(compo=scene.session_uid, groupes=out)
    return out


@contextlib.contextmanager
def serie():
    """Une série d'images de l'aperçu"""
    _serie.clear()
    _serie["ouverte"] = True
    try:
        yield
    finally:
        _serie.clear()


def montree(o):
    """Choisi hors de sa durée, un calque n'est qu'en fil de fer"""
    return not o.hide_render or not o.hide_viewport and o.display_type != "WIRE"


def montrees(G):
    """Celles qui se voient à l'image où l'on est"""
    return frozenset(k.session_uid for k, L in G.items() if any(map(montree, L)))


def hors(scene):
    """→ (ce qui appartient aux compos posées qui ne se voient pas ici, leurs calques d'effets et leur contrôle compris ; ce qui, en se montrant, dira que l'une d'elles arrive)"""
    G = groupes(scene)
    vues, out = montrees(G), set()
    for c in scene.collection.children_recursive if G else ():
        k = comp_lu.dossier.ctl(c)
        if k in G and k.session_uid not in vues:
            out |= {k, *c.all_objects, *G[k]}
    return out, [o for k, L in G.items() if k.session_uid not in vues for o in L]
