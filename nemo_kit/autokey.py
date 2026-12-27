"""Comme dans After, toucher une propriété déjà animée pose une clé, au clavier, à la souris ou dans un champ ; les autres restent sans clé.
Blender sait le faire (clés automatiques limitées aux propriétés animées) mais par un réglage commun à toutes les scènes :
on ne l'allume que dans les compos, et on remet le sien ailleurs."""
import contextlib
import json
import os
import bpy
from bpy.props import BoolProperty
from .reperes import T, gesture, in_comp
from . import rangement

PREFS = ("use_keyframe_insert_available", "use_auto_keyframe_insert_needed", "use_auto_keying_warning")
_garde = {}                                             # les mêmes en mémoire : un second Blender ouvert partage le fichier, et l'efface en quittant sa compo


def _file():
    return os.path.join(rangement.dossier(), "cles_auto.json")


def _mine():
    """Réglages de l'utilisateur, mis de côté la première fois qu'on entre dans une compo"""
    try:
        with open(_file(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def every(scene):
    """« Clés automatiques » allumé : toute propriété touchée reçoit une clé, même sans chronomètre"""
    return scene.tool_settings.use_keyframe_insert_auto and (scene.ak_key_all or scene.ak_2d or not in_comp(scene))


def sync(scene=None):
    scene = scene or bpy.context.scene
    if scene is None or not hasattr(scene, "ak_key_all"):
        return
    e, ts = bpy.context.preferences.edit, scene.tool_settings
    if in_comp(scene) and not scene.ak_2d:
        want = {PREFS[0]: not scene.ak_key_all, PREFS[1]: True, PREFS[2]: False}
        if any(getattr(e, k) != v for k, v in want.items()):
            if _mine() is None:
                _garde.update({k: getattr(e, k) for k in PREFS})
                with open(_file(), "w", encoding="utf-8") as f:
                    json.dump(_garde, f)
            for k, v in want.items():
                setattr(e, k, v)
        if not ts.use_keyframe_insert_auto:
            ts.use_keyframe_insert_auto = True
    else:
        q = _mine() or dict(_garde)
        _garde.clear()
        if q:
            for k in PREFS:
                setattr(e, k, bool(q.get(k)))
            if os.path.exists(_file()):
                os.remove(_file())


@bpy.app.handlers.persistent
def _watch(*_a):
    if not bpy.app.timers.is_registered(_later):
        bpy.app.timers.register(_later, first_interval=0)


def whole(context):
    """Blender ne pose la clé que sur l'axe qui a changé ; dans After, X, Y et Z vont ensemble"""
    t, f = T(), context.scene.frame_current
    if not t or not in_comp(context.scene) or context.scene.ak_2d:
        return
    for o in context.selected_objects:
        for p in ("location", "scale"):
            C = [fc for fc in t.curves_for(o, p)] if o.animation_data and o.animation_data.action else []
            if len(C) > 1 and p not in t.split_of(o):
                has = [any(abs(k.co.x - f) < .01 for k in fc.keyframe_points[max(0, len(fc.keyframe_points) - 400):]) for fc in C]
                if any(has) and not all(has):
                    for fc, y in zip(C, has):
                        if not y and len(fc.keyframe_points):
                            fc.keyframe_points.insert(f, fc.evaluate(f))


def _later():
    try:
        sync()
        if gesture():                                  # la clé manquante attendra la fin du geste
            return .1
        whole(bpy.context)
    except (AttributeError, RuntimeError, OSError):
        pass


def _tick():
    """Passer d'une scène à l'autre ne prévient personne"""
    try:
        sync()
    except (AttributeError, RuntimeError, OSError):
        pass
    return 1.0


HOOKS = ("depsgraph_update_post", "load_post", "undo_post", "redo_post")


def register():
    bpy.types.Scene.ak_key_all = BoolProperty(name="Tout animer", description="Pose une clé sur toute propriété touchée, même sans chronomètre. Éteint, seules les propriétés déjà animées reçoivent une clé", update=lambda s, c: sync(c.scene))
    if not bpy.app.background:
        for h in HOOKS:
            getattr(bpy.app.handlers, h).append(_watch)
        bpy.app.timers.register(_tick, first_interval=1, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    for h in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if _watch in q:
            q.remove(_watch)
    q = _mine()
    if q is not None:
        for k in PREFS:
            setattr(bpy.context.preferences.edit, k, bool(q.get(k)))
        with contextlib.suppress(OSError):              # un autre Blender, qui se ferme en même temps, l'enlève aussi
            os.remove(_file())
    del bpy.types.Scene.ak_key_all
