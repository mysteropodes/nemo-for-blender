"""Le cadre d'un calque avant ses effets"""
import bpy
import numpy as np
from .comp import size_units

_box = {}
LUS = ("size", "space_character", "space_word", "space_line", "align_x", "align_y", "offset_x", "offset_y", "shear", "overflow", "extrude", "bevel_depth", "offset", "resolution_u")      # ce qui change la place d'un texte ou d'un tracé


def drawn(o):
    """Le cadre de tout ce qui est dessiné à la main sur ce calque, dessins cachés compris. Il change à chaque trait : rien n'est retenu"""
    L = []
    for f in (f for lay in o.data.layers for f in lay.frames):
        a = f.drawing.attributes.get("position")
        if a is not None and len(a.data):
            v = np.empty(len(a.data) * 3, np.float32)
            a.data.foreach_get("vector", v)
            L.append(v.reshape(-1, 3)[:, :2])
    if not L:
        return -.5, -.5, .5, .5
    P = np.concatenate(L)
    return *map(float, P.min(0)), *map(float, P.max(0))


def frame(o):
    """Cadre du calque avant ses effets, dans son repère : gauche, bas, droite, haut"""
    if "ak_ctl" in o:
        w, h = size_units(bpy.context.scene)
        return -w / 2, -h / 2, w / 2, h / 2
    d = o.data
    if o.type == "GREASEPENCIL":
        return drawn(o)
    if o.type == "MESH":                                # assez rapide pour être relu à chaque fois
        if not len(d.vertices):
            return -.5, -.5, .5, .5
        P = np.empty(len(d.vertices) * 3, np.float32)
        d.vertices.foreach_get("co", P)
        P = P.reshape(-1, 3)
        return *map(float, P.min(0)[:2]), *map(float, P.max(0)[:2])
    key = (o.name, d.name, getattr(d, "body", ""), tuple(getattr(d, k, 0) for k in LUS), getattr(getattr(d, "font", None), "name", ""),
           tuple((b.x, b.y, b.width, b.height) for b in getattr(d, "text_boxes", ())),
           tuple(round(v, 4) for s in getattr(d, "splines", ()) for p in (s.bezier_points or s.points) for q in ((p.handle_left, p.co, p.handle_right) if s.type == "BEZIER" else (p.co,)) for v in q) if o.type == "CURVE" else 0)
    if key not in _box:
        if len(_box) > 60:
            _box.clear()
        m = o.to_mesh()
        P = [v.co for v in m.vertices] if m else []
        _box[key] = (min(p.x for p in P), min(p.y for p in P), max(p.x for p in P), max(p.y for p in P)) if P else (-.5, -.5, .5, .5)
        o.to_mesh_clear()
    return _box[key]
