"""Le cadre d'un calque avant ses effets"""
import bpy
from .comp import size_units

_box = {}


def frame(o):
    """Cadre du calque avant ses effets, dans son repère : gauche, bas, droite, haut"""
    if "ak_ctl" in o:
        w, h = size_units(bpy.context.scene)
        return -w / 2, -h / 2, w / 2, h / 2
    d = o.data
    key = (o.name, d.name, getattr(d, "body", ""), tuple(getattr(d, k, 0) for k in ("size", "space_character", "space_line", "extrude")), len(getattr(d, "vertices", ())),
           tuple(round(v, 4) for s in getattr(d, "splines", ()) for p in (s.bezier_points or s.points) for v in p.co) if o.type == "CURVE" else 0)
    if key not in _box:
        if len(_box) > 60:
            _box.clear()
        m = d if o.type == "MESH" else o.to_mesh()
        P = [v.co for v in m.vertices] if m else []
        _box[key] = (min(p.x for p in P), min(p.y for p in P), max(p.x for p in P), max(p.y for p in P)) if P else (-.5, -.5, .5, .5)
        if o.type != "MESH":
            o.to_mesh_clear()
    return _box[key]
