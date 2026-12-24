"""Valeurs affichées comme dans After : position en pixels depuis le coin haut gauche, échelle en %, rotation en degrés"""
import math
import bpy
from .comp import PX


def _up(o):
    from .parents_lus import up
    return up(o)


def to_ae(o, p, i, v):
    r = bpy.context.scene.render
    if p == "location":
        if i == 0:
            return v * PX + (0 if _up(o) else r.resolution_x / 2)
        return -v * PX + (0 if _up(o) or i == 2 else r.resolution_y / 2)
    if p == "scale":
        return v * 100
    return math.degrees(v) * (1 if i == 0 else -1)


def from_ae(o, p, i, d):
    r = bpy.context.scene.render
    if p == "location":
        if i == 0:
            return (d - (0 if _up(o) else r.resolution_x / 2)) / PX
        return -(d - (0 if _up(o) or i == 2 else r.resolution_y / 2)) / PX
    if p == "scale":
        return d / 100
    return math.radians(d) * (1 if i == 0 else -1)
