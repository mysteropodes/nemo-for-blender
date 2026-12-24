"""Le cadre d'un texte dont les nœuds placent les lettres : posé sur un tracé, ou à plusieurs styles"""
import bpy


def frame(o):
    """Le cadre du texte là où ses lettres sont posées ; Blender, lui, garde celui du texte droit"""
    import numpy as np
    from mathutils import Vector
    dg = bpy.context.view_layer.depsgraph
    e = o.evaluated_get(dg) if dg else o
    g = e.evaluated_geometry() if e.is_evaluated else None          # à garder : la surface disparaît avec lui
    me = g.mesh if g else None
    if me is None or not len(me.vertices):
        return None
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    a, b = v.reshape(-1, 3).min(0), v.reshape(-1, 3).max(0)
    return [Vector((float(x), float(y), float(z))) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])]
