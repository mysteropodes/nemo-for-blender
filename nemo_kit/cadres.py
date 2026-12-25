"""Le cadre d'un calque ou d'un dossier, dans son propre repère"""
import bpy
from mathutils import Vector
from . import dossier
from .comp_lu import box as frame
from .dossier import folder, inner

POSES = ("AK Tracé", "AK Styles", "AK Vertical")       # textes dont les nœuds placent les lettres : Blender garde le cadre du texte droit


def placed(o):
    return o.type == "FONT" and any(k in o.modifiers for k in POSES)


def box(o):
    """Le cadre d'un calque. Pour un dossier : celui de son contenu. Pour un dessin : celui de l'image affichée, que Blender ne remet pas à jour une fois les traits convertis"""
    if "ak_ctl" in o:
        return tour(o)
    if placed(o):
        from .text_cadre import frame
        return frame(o) or [Vector(c) for c in o.bound_box]
    if o.type != "GREASEPENCIL":
        return [Vector(c) for c in o.bound_box]
    import numpy as np
    f, lo, hi = bpy.context.scene.frame_current, [], []
    for lay in o.data.layers:
        q = max((k for k in lay.frames if k.frame_number <= f), key=lambda k: k.frame_number, default=None)
        a = q.drawing.attributes.get("position") if q and not lay.hide else None
        if a is None or not len(a.data):
            continue
        v = np.empty(len(a.data) * 3, np.float32)
        a.data.foreach_get("vector", v)
        v, r = v.reshape(-1, 3), q.drawing.attributes.get("radius")
        w = np.full(len(v), .01, np.float32)
        if r is not None and len(r.data) == len(v):
            r.data.foreach_get("value", w)
        lo.append((v - w[:, None]).min(0))
        hi.append((v + w[:, None]).max(0))
    if not lo:
        return [Vector(c) for c in o.bound_box]
    a, b = np.min(lo, 0), np.max(hi, 0)
    return [Vector((float(x), float(y), float(z))) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])]


def tour(o):
    """Cadre d'un dossier, dans son propre repère : celui de ce qu'on y voit"""
    c = folder(o)
    if "ak_cp" in o:                                    # une compo posée : son cadre, comme dans After
        P = frame(o)
        if P:
            return P
    inv, P = o.matrix_world.inverted_safe(), []
    for x in (c.all_objects if c else ()):
        if not inner(x) and x.type not in {"EMPTY", "CAMERA", "LIGHT"} and not x.hide_viewport:
            m = inv @ x.matrix_world
            P += [m @ v for v in box(x)]
    if not P:
        P = [Vector((-.5, -.5, 0)), Vector((.5, .5, 0))]
    a, b = (Vector([f(p[i] for p in P) for i in range(3)]) for f in (min, max))
    return [Vector((x, y, z)) for x in (a.x, b.x) for y in (a.y, b.y) for z in (a.z, b.z)]


def center(o):
    """Le milieu du calque dans la compo, en unités"""
    if o.type == "EMPTY" and not dossier.is_ctl(o):
        return o.matrix_world.translation.copy()
    B = [o.matrix_world @ c for c in box(o)]
    return Vector((min(p.x for p in B) + max(p.x for p in B), min(p.y for p in B) + max(p.y for p in B), 0)) / 2
