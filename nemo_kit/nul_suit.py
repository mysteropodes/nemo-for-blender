"""Où est le point d'un tracé qu'un nul suit, à une image donnée : pour les expressions et les calculs de position"""
from mathutils import Vector
from . import trace
from .expr_notes import E

ON, WHICH = "AK Point", "ak_point"                      # la contrainte du nul, et le point suivi : [tracé, rang]


def at(e, f):
    """Le point que ce nul suit, dans la compo, à l'image f ; ou None"""
    c, w = e.constraints.get(ON), e.get(WHICH)
    o = c.target if c else None
    if o is None or w is None or o.type != "CURVE":
        return None
    s, i = w
    sh = trace.at(o, f) if trace.animated(o) else None
    try:
        p = Vector((*sh[s][i + 1][1:3], 0)) if sh else o.data.splines[s].bezier_points[i].co
    except IndexError:
        return None
    return E().matrix(o, f) @ p
