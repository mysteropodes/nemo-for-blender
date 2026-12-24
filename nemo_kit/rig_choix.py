"""Shapper : les pins choisis, celui sous la souris, et les points du tracé"""
import numpy as np
from mathutils import Vector
from . import pen, rig
from .comp import PX
from .reperes import T

unit = lambda v=1: T().px(v) if T() else v


def picked(o):
    return [c for c in rig.pins(o) if c.select_get()] if o else []


def pick(context, L, extend=False):
    if not extend:
        for x in context.selected_objects:
            x.select_set(False)
    for c in L:
        c.select_set(True)
    if L:
        context.view_layer.objects.active = L[-1]


def at(context, o, p):
    """Un point du calque, en pixels de calque → pixels d'écran"""
    return pen.screen(context.region, context.region_data, o, Vector((p[0] / PX, p[1] / PX, 0)))


def verts(o):
    """Points du tracé au repos, en pixels, avec leur adresse"""
    if o.type != "CURVE":
        return np.zeros((0, 2)), []
    A = [(s, i) for s, sp in enumerate(o.data.splines) for i in range(len(sp.bezier_points))]
    return np.array([o.data.splines[s].bezier_points[i].co[:2] for s, i in A], float).reshape(-1, 2) * PX, A


def nearest(context, o, P, x, y, r=11):
    d = [(at(context, o, p) - Vector((x, y))).length for p in P]
    k = min(range(len(d)), key=d.__getitem__, default=None)
    return k if k is not None and d[k] < unit(r) else None
