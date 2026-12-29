"""Pendant la lecture, les panneaux se redessinent à chaque image. Ce qui coûte à mesurer et ne sert qu'à l'affichage s'y relit quatre fois par seconde ; à l'arrêt, toujours."""
import time
import bpy
from . import anim2d

PAS = .25                                               # secondes
apercu = [False]                                        # l'aperçu lit la compo : apercu_lecture.py le dit
_vus = {}                                               # {de quoi il s'agit: (quand, réponse)}


def lecture():
    """La compo se lit : par Blender, ou par l'aperçu"""
    wm = bpy.context.window_manager
    return apercu[0] or anim2d.reading() or wm is not None and any(w.screen.is_animation_playing for w in wm.windows)


def montre(cle, mesure):
    """La réponse de mesure(), vieille d'un quart de seconde au plus pendant la lecture"""
    if not lecture():
        _vus.clear()
        return mesure()
    t, q = time.perf_counter(), _vus.get(cle)
    if q is None or not 0 <= t - q[0] < PAS:
        q = _vus[cle] = t, mesure()
    return q[1]
