"""Les coins arrondis d'une forme"""
import bpy
from . import fx, fx_pile, fx_table
from .reperes import T


def corner(o):
    """[numéro, sorte, actif] de l'arrondi, ou None"""
    return next((s for s in fx_pile.stack(o) if s[1] == "corner"), None)


def angular(o):
    """Une forme à quelques vrais angles : elle montre sa poignée d'arrondi même sans effet"""
    return o.type == "CURVE" and len(o.data.splines) == 1 and 3 <= len(P := o.data.splines[0].bezier_points or o.data.splines[0].points) <= 16 and (o.data.splines[0].type == "POLY" or any(
        p.handle_left_type in {"VECTOR", "FREE"} and (p.co - p.handle_left).normalized().dot((p.handle_right - p.co).normalized()) < .99 for p in P))


def round_get(o):
    s = corner(o)
    return o.get(fx_pile.prop(s[0], "rayon"), 0.0) if s and s[2] else 0.0


def round_set(o, v):
    s, q = corner(o), fx_table.FX["corner"][3][0]
    if s is None:
        if v <= 0:
            return
        i = fx.add(bpy.context, o, "corner")
        if i is None:
            return
        s = [i, "corner", True]
    elif not s[2]:
        fx.save(o, [[n, k, on or n == s[0]] for n, k, on in fx_pile.stack(o)])
    fx.set_param(o, s[0], q, v)
    if T():
        T().key_if_animated(bpy.context, o, fx_pile.path(s[0], "rayon"), None)
