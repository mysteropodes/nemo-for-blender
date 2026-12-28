"""Où est le point d'un tracé qu'un nul suit, à une image donnée : pour les expressions et les calculs de position"""
from mathutils import Vector
from . import dossier, trace
from .expr_notes import E

ON, WHICH = "AK Point", "ak_point"                      # la contrainte du nul, et le point suivi : [tracé, rang]
APART = "ak_point_seul"                                 # sur le nul : le déplacement de son dossier est déjà dans celui du point


def wire(e):
    """Les pilotes de la contrainte : la matrice du calque fois le point, donc juste même en miroir, penché ou en 3D.
    Rangé dans un dossier, le nul en reçoit déjà le déplacement : il se retire, sinon il compterait deux fois"""
    c = e.constraints.get(ON)
    o = c.target if c else None
    if o is None or WHICH not in e:
        return
    (s, i), k, T = e[WHICH], e.parent if dossier.is_ctl(e.parent) else None, e.matrix_parent_inverse.translation
    for n, axis in enumerate("xyz" if o.get("ak_3d") else "xy"):
        for end in ("to_min_", "to_max_"):
            c.driver_remove(end + axis)
            d = c.driver_add(end + axis).driver
            d.type = "SCRIPTED"
            at = f"data.splines[{s}].bezier_points[{i}].co"
            L = [("a", o, f"matrix_world[0][{n}]"), ("b", o, f"matrix_world[1][{n}]"), ("c", o, f"matrix_world[3][{n}]"), ("x", o, at + "[0]"), ("y", o, at + "[1]")]
            for v, x, path in L + ([(f"k{j}", k, f"matrix_world[{j}][{n}]") for j in range(4)] if k else []):
                q = d.variables.new()
                q.name = v
                q.targets[0].id, q.targets[0].data_path = x, path
            d.expression = "a*x+b*y+c" + (f"-(k0*{T.x:.7g}+k1*{T.y:.7g}+k2*{T.z:.7g}+k3)" if k else "")
    if k:
        e[APART] = 1
    elif APART in e:
        del e[APART]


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
    p = E().matrix(o, f) @ p
    return p - (E().matrix(e.parent, f) @ e.matrix_parent_inverse).translation if APART in e and e.parent else p
