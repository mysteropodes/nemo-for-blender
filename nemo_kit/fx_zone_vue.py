"""La zone d'un effet dosé, dans la vue : son contour, son centre et ses deux tailles, qu'on tire à la souris. Le geste est celui des points d'effet (fx_points.py)."""
import math
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
from . import fx, fx_dosage_lu as lu, fx_ops, fx_pile
from .comp import PX

TAILLES = ("z_l", "z_h")
VUE = "zone"


def _lue(o, i):
    """→ (centre, moitié de largeur, moitié de hauteur, angle, bord doux) en pixels, y vers le bas"""
    x, y, w, h, a, d = (float(o.get(lu.cle(i, k), 0)) for k in lu.CLES[1:])
    return Vector((x, y)), w / 2, h / 2, math.radians(a), d


def _axe(k, a):
    """La direction de la largeur, ou de la hauteur, une fois la zone tournée"""
    return Vector((math.cos(a), math.sin(a))) if k == "z_l" else Vector((-math.sin(a), math.cos(a)))


def _place(v):
    return Vector((v.x / PX, -v.y / PX, 0))


def _zones(o):
    return [i for i, _k, on in fx_pile.stack(o) if on and lu.on(o, i) and lu.genre(o, i) in (lu.ELLIPSE, lu.RECTANGLE)]


def points(o):
    """Comme fx_points.points : le centre, puis une poignée au bout de la largeur et une au bout de la hauteur"""
    out = []
    for i in _zones(o):
        c, w, h, a, _d = _lue(o, i)
        out += [(i, k, k, _place(c + _axe(k, a) * n), VUE) for k, n in zip(TAILLES, (w, h))]
        out.append((i, "z_x", "z_y", _place(c), "centre"))
    return out


def depart(o, i, k):
    """Où est la poignée au début du geste, en pixels"""
    c, w, h, a, _d = _lue(o, i)
    return list(c + _axe(k, a) * (w if k == "z_l" else h))


def tire(o, i, k, v):
    """La poignée est amenée en v : la taille suit, des deux côtés du centre"""
    c, _w, _h, a, _d = _lue(o, i)
    fx.set_param(o, i, lu.SPEC[k], round(max(2.0, 2 * abs((Vector(v) - c).dot(_axe(k, a)))), 1))
    fx_ops._key(o, fx_pile.path(i, k))


def draw(c, p, o, u, dark, blue):
    """Le bord de chaque zone, et en plus clair les deux bouts de son bord doux"""
    for i in _zones(o):
        m, w, h, a, doux = _lue(o, i)
        for k, force in ((0, 1), (-doux / 2, .4), (doux / 2, .4)) if doux > 2 else ((0, 1),):
            x, y = max(0, w + k), max(0, h + k)
            if lu.genre(o, i) == lu.ELLIPSE:
                L = [(x * math.cos(t * math.pi / 32), y * math.sin(t * math.pi / 32)) for t in range(65)]
            else:
                L = [(-x, -y), (x, -y), (x, y), (-x, y), (-x, -y)]
            S = [location_3d_to_region_2d(c.region, c.region_data, o.matrix_world @ _place(m + _axe("z_l", a) * s + _axe("z_h", a) * t)) for s, t in L]
            if all(S):
                p.line(S, dark[:3] + (.4 * force,), u(2.6))
                p.line(S, blue[:3] + (force,), u(1.2))
