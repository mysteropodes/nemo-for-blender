"""Pont avec Kease (add-on de Davide Boscolo, installé à part) : dans une compo, il travaille sur les clés choisies dans la timeline.
Kease demande normalement cette liste à l'éditeur de Blender, qui la rend vide quand notre timeline dessine les calques à sa place."""
import sys
import bpy
from . import traj
from .units import T, in_comp

TREE = "KeaseNodeTree"
_original = _end = None
_quiet = [False]


def there():
    """Kease est installé et activé"""
    return any(k == "kease" or k.endswith(".kease") for k in bpy.context.preferences.addons.keys())


def drawing(c):
    """En animation 2D sur un calque de dessin : Kease règle le rythme entre deux dessins"""
    from . import anim2d
    return bool(c.scene.ak_2d and anim2d.drawn(c.object))


def _finished(channels, message):
    from . import tween
    if channels and channels[0].fcurve.id_data.name == tween.LENT:
        tween.take(bpy.context)
    if not _quiet[0]:
        _end(channels, message)


def press():
    """Applique la courbe affichée dans Kease, comme son bouton. Rend ce qui l'empêche, ou rien"""
    M = {n.rsplit(".kease.", 1)[-1]: m for n, m in sys.modules.items() if ".kease." in n and m}
    try:
        p, run = M["ui.panel"].get(), M["backend"].run
        curve, prefs = p.curve, p.prefs
    except (KeyError, AttributeError):
        return "Ouvrir d'abord le volet Kease"
    _quiet[0] = True
    try:
        run("apply_curve", prefs, curve=curve, section=None)
    except Exception as e:                              # il explique lui-même son refus
        return str(e)
    finally:
        _quiet[0] = False


def _fcurves():
    c, t = bpy.context, T()
    if not t or not in_comp(c.scene):
        return _original()
    from . import drawings, tween
    if drawing(c):
        return tween.lend(c)
    objs = [o for o in t.layers(c) if not o.hide_select]
    traj.guard([o for o in objs if o.select_get()])
    return [f for f in t.all_curves(objs) if not drawings.mine(f) and len(f.keyframe_points) and not f.lock and not (f.group and f.group.lock)]


def _module():
    return next((m for n, m in list(sys.modules.items()) if n.endswith(".kease.keyframes") and hasattr(m, "_visible_fcurves")), None)


def hook():
    """Appelée régulièrement : Kease peut être activé, mis à jour ou coupé à tout moment"""
    global _original, _end
    m = _module() if there() else None
    if m and m._visible_fcurves is not _fcurves:
        _original = m._visible_fcurves
        m._visible_fcurves = _fcurves
        _end, m._finish = m._finish, _finished


def register():
    pass


def unregister():
    m = _module()
    if m and _original and m._visible_fcurves is _fcurves:
        m._visible_fcurves, m._finish = _original, _end
