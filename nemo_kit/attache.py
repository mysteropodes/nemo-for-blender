"""Changer le parent d'un calque sans rien changer à l'image ni aux clés"""
from mathutils import Matrix
from . import ancre, traj_cles
from .reperes import T


def _identity(m):
    return all(abs(m[i][j] - (i == j)) < 1e-6 for i in range(4) for j in range(4))


def shift_keys(o, base):
    """Les clés de place, d'échelle et de rotation prennent à leur compte un décalage du repère"""
    for fc in T().curves_of(o):
        i, k = fc.array_index, None
        if fc.data_path == "location" and abs(base[0][1]) + abs(base[1][0]) < 1e-5:
            k = base[i][i], base[i][3]
        elif fc.data_path == "scale":
            k = base.to_scale()[i], 0
        elif fc.data_path == "rotation_euler" and i == 2:
            k = 1, base.to_euler().z
        if k:
            for q in fc.keyframe_points:
                q.handle_left.y, q.handle_right.y, q.co.y = q.handle_left.y * k[0] + k[1], q.handle_right.y * k[0] + k[1], q.co.y * k[0] + k[1]
                if fc.data_path == "location" and q.amplitude > 512:
                    traj_cles.put(q, *(v * k[0] for v in traj_cles.tangent(q)))
            fc.update()


def attach(o, p):
    """Change le parent sans rien changer à l'image ni aux clés"""
    base = o.parent.matrix_world @ o.matrix_parent_inverse if o.parent else Matrix()
    if p:
        o.parent, o.parent_type = p, "OBJECT"
        o.matrix_parent_inverse = p.matrix_world.inverted_safe() @ base
        return
    w = ancre.mat(o)
    o.parent = None
    if _identity(base):
        return
    shift_keys(o, base)
    z = o.delta_location.z
    o.delta_location.z = 0
    o.matrix_world = w
    o.location.z -= z
    o.delta_location.z = z
