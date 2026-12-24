"""Dimensions séparées : lesquelles, et leur chronomètre"""
import bpy
from . import reperes
from .reperes import ROT, T

PARTS = ("location", "scale", ROT)


def can(o, p):
    return bool(o and T() and p in PARTS and reperes.ae(o, p) and len(reperes.comps(o, p)) > 1)


def divided(o, p):
    return can(o, p) and p in T().split_of(o)


def stopwatch(o, p, i):
    """Le chronomètre d'un seul axe"""
    from .courbes import _drop
    t = T()
    if t.curves_for(o, p, i):
        v = getattr(o, p)[i]
        _drop(o, p, i)
        getattr(o, p)[i] = v
        o.update_tag()
    else:
        o.keyframe_insert(p, index=i, frame=bpy.context.scene.frame_current)
