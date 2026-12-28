"""Valeurs affichées comme dans After : position en pixels depuis le coin haut gauche, échelle en %, rotation en degrés. Un objet d'une scène 3D garde les mesures et les axes de sa scène"""
import math
import bpy
from .comp import PX
from .decor_marques import ailleurs


def _up(o):
    from .parents_lus import up
    return up(o)


def _chez_lui(p, v, lire):
    """Un objet d'une scène 3D : ses unités, ses degrés, et l'échelle en %"""
    if p == "location":
        return v
    return (v * 100 if lire else v / 100) if p == "scale" else (math.degrees if lire else math.radians)(v)


def to_ae(o, p, i, v):
    if ailleurs(o):
        return _chez_lui(p, v, True)
    r = bpy.context.scene.render
    if p == "location":
        if i == 0:
            return v * PX + (0 if _up(o) else r.resolution_x / 2)
        return -v * PX + (0 if _up(o) or i == 2 else r.resolution_y / 2)
    if p == "scale":
        return v * 100
    return math.degrees(v) * (1 if i == 0 else -1)


def from_ae(o, p, i, d):
    if ailleurs(o):
        return _chez_lui(p, d, False)
    r = bpy.context.scene.render
    if p == "location":
        if i == 0:
            return (d - (0 if _up(o) else r.resolution_x / 2)) / PX
        return -(d - (0 if _up(o) or i == 2 else r.resolution_y / 2)) / PX
    if p == "scale":
        return d / 100
    return math.radians(d) * (1 if i == 0 else -1)
