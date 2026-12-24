"""La durée d'un calque et l'espace de travail de la compo"""
import bpy
from contextlib import contextmanager
from .reperes import T

_hold = [False]                                         # vrai pendant qu'on pose deux bornes ensemble


# ---------------------------------------------------------------- la durée
def span_of(o, scene):
    """Première et dernière image visibles"""
    return (o.ak_entree, o.ak_sortie) if o.ak_duree else tuple(o.get("ak_cp_bornes") or (scene.frame_start, scene.frame_end))      # dans une compo posée : la durée de celle-ci


def ensure_span(o):
    """Les quatre valeurs que lit un pilote, écrites même à leur défaut : sans elles il serait en panne"""
    for k, v in READ.items():
        if k not in o:
            o[k] = v


def set_span(o, a, b):
    """Les deux bornes ensemble : corrigées l'une après l'autre, elles raccourciraient un calque qu'on emmène loin"""
    a, b = round(a), round(b)
    with quiet():
        if o.ak_entree != a:
            o.ak_entree = a
        if o.ak_sortie != b:
            o.ak_sortie = b
    if not _hold[0]:
        T().refresh_visibility(bpy.context.scene, [o])


@contextmanager
def quiet():
    """Pendant un geste sur beaucoup de calques : la visibilité se refait une seule fois, à la fin"""
    was, _hold[0] = _hold[0], True
    try:
        yield
    finally:
        _hold[0] = was


def give_span(o, scene):
    """Première retouche : le calque reçoit une durée à lui, celle de la compo, et garde la couleur qu'il montrait"""
    if o.ak_duree:
        return
    c = T().tint_of(o)
    with quiet():
        o.ak_teinte = c
        set_span(o, scene.frame_start, scene.frame_end)
        o.ak_duree = True


def move_span(o, delta, with_keys):
    if o.ak_duree:
        set_span(o, o.ak_entree + delta, o.ak_sortie + delta)
    if with_keys:
        T().move_keys([o], delta)


def work_span(scene):
    """La zone de travail est la plage d'aperçu de Blender"""
    return (scene.frame_preview_start, scene.frame_preview_end) if scene.use_preview_range else (scene.frame_start, scene.frame_end)


def set_work(scene, a, b):
    a, b = max(0, round(a)), max(0, round(b))
    scene.use_preview_range = True
    if b < scene.frame_preview_start:                   # Blender ne laisse jamais la fin passer avant le début
        scene.frame_preview_start, scene.frame_preview_end = a, b
    else:
        scene.frame_preview_end, scene.frame_preview_start = b, a


READ = {"ak_duree": False, "ak_entree": 1, "ak_sortie": 250, "ak_visible": True}
