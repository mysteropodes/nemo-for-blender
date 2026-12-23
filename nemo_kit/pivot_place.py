"""Déplacer le pivot d'un calque sans que son dessin bouge"""
import json
from mathutils import Matrix, Vector
from . import anchor, exprs, multiparent, precomp, rig, trace, units
from .comp import PX
from .units import T


def able(o):
    return o is not None and (o.type in {"MESH", "CURVE", "FONT", "GREASEPENCIL"} or precomp.is_ctl(o))


def spot(o, k):
    """Un des neuf points du cadre, dans le repère du calque"""
    x, y = _bare(o)
    f = {"L": 0, "C": .5, "R": 1, "T": 1, "M": .5, "B": 0}
    return Vector((min(x) + (max(x) - min(x)) * f[k[1]], min(y) + (max(y) - min(y)) * f[k[0]], 0))


def _bare(o):
    """Le cadre du dessin seul : un contour ou une ombre l'agrandit, l'ancrage n'en tient pas compte"""
    if o.type in {"MESH", "CURVE", "FONT"} and o.modifiers and "ak_ctl" not in o:
        me = o.data if o.type == "MESH" else o.to_mesh()
        n = len(me.vertices) if me else 0
        if n:
            import numpy as np
            v = np.empty(n * 3, np.float32)
            me.vertices.foreach_get("co", v)
            v = v.reshape(-1, 3)
            x, y = [(float(v[:, i].min()), float(v[:, i].max())) for i in (0, 1)]
        if o.type != "MESH":
            o.to_mesh_clear()
        if n:
            return x, y
    B = units.box(o)
    return [b.x for b in B], [b.y for b in B]


def _drawing(o, p):
    import numpy as np
    for lay in o.data.layers:
        for f in lay.frames:
            for n in ("position", "handle_left", "handle_right"):
                a = f.drawing.attributes.get(n)
                if a is not None and len(a.data):
                    v = np.empty(len(a.data) * 3, np.float32)
                    a.data.foreach_get("vector", v)
                    v = v.reshape(-1, 3) - np.array((p.x, p.y, 0), np.float32)
                    a.data.foreach_set("vector", v.ravel())
            f.drawing.tag_positions_changed()


def shift(o, p):
    """Met l'ancrage au point p du calque : le dessin recule d'autant, ce qui est attaché ne bouge pas"""
    d = Matrix.Translation((-p.x, -p.y, 0))
    if not precomp.is_ctl(o):
        note = "ak_ancre" in o or o.type != "MESH"
        if o.data.users > 1:
            o.data = o.data.copy()
        if o.type == "FONT":
            o.data.offset_x -= p.x
            o.data.offset_y -= p.y
        elif o.type == "GREASEPENCIL":
            _drawing(o, p)
        else:
            o.data.transform(d)
        if note:
            a = o.get("ak_ancre", (0, 0, 0))
            o["ak_ancre"] = [a[0] + p.x * PX, a[1] - p.y * PX, 0.0]
        ps = trace.poses(o)
        if ps:                                          # les clés de tracé gardent chaque forme en nombres
            for sh in ps.values():
                for _c, *P in sh:
                    for q in P:
                        q[1:] = [round(v - (p.x, p.y)[i % 2], 5) for i, v in enumerate(q[1:])]
            o["ak_poses"] = json.dumps(ps)
        o.data.update_tag()
    L = rig.pins(o)
    for c in o.children:
        if not multiparent.push(c, d):
            c.matrix_parent_inverse = d @ c.matrix_parent_inverse
    if L:                                               # Shapper : la pose de départ des pins se compte depuis l'ancrage
        for c in L:
            m = c.matrix_parent_inverse.to_translation()
            c.matrix_parent_inverse = Matrix()
            _offset(c, m)
            r = c["ak_rest"]
            c["ak_rest"] = (r[0] - p.x, r[1] - p.y, 0.0)
        rig.build(o)
    o.update_tag()


def _offset(o, d):
    """Décale la position et toutes ses clés"""
    for fc in T().curves_for(o, "location", None):
        if fc.array_index < 2 + units.is_3d(o):
            for q in fc.keyframe_points:
                for h in ("co", "handle_left", "handle_right"):
                    getattr(q, h).y += d[fc.array_index]
            fc.update()
    if exprs.on(o, "location"):                         # l'expression écrit la position : l'écart va à côté
        o.delta_location.x += d[0]
        o.delta_location.y += d[1]
    else:
        o.location.x += d[0]
        o.location.y += d[1]
        if units.is_3d(o):
            o.location.z += d[2]


def move(o, p):
    """Même chose, sans que le calque bouge à l'image : la position absorbe l'écart"""
    if anchor.on(o):
        return anchor.place(o, p)
    d = o.matrix_basis.to_3x3() @ Vector((p.x, p.y, 0))
    shift(o, p)
    _offset(o, d)


def _home(o):
    """L'ancrage de départ quand il n'est pas au milieu : la ligne de base d'un texte, le centre de la feuille d'un dessin"""
    if o.type == "FONT":
        return Vector((o.data.offset_x, o.data.offset_y, 0))
    if o.type == "GREASEPENCIL":
        a = o.get("ak_ancre", (0, 0, 0))
        return Vector((-a[0] / PX, a[1] / PX, 0))
    return None
