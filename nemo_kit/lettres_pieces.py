"""Un texte à plusieurs styles, coupé en morceaux : la place vraie de chaque lettre, et le style que chaque morceau emporte"""
import bpy
from mathutils import Matrix, Vector
from . import lettres
from .aplats import color_source


def corners(context, o):
    """{rang de la lettre: son coin bas gauche}, telle que les nœuds l'écrivent, avant animateurs et effets"""
    import numpy as np
    x = o.copy()
    x.data = o.data.copy()
    x.animation_data_clear()
    x.parent, x.matrix_parent_inverse = None, Matrix()
    for m in [m for m in x.modifiers if m.name not in {"AK Texte", lettres.MOD, "AK Lettres"}]:
        x.modifiers.remove(m)
    context.scene.collection.objects.link(x)
    try:
        context.view_layer.update()
        g = x.evaluated_get(context.evaluated_depsgraph_get()).evaluated_geometry()
        me = g.mesh
        a = me.attributes.get("ak_l0") if me else None
        if a is None or a.domain != "POINT":
            return {}
        r, v = np.empty(len(a.data), np.int32), np.empty(len(me.vertices) * 3, np.float32)
        a.data.foreach_get("value", r)
        me.vertices.foreach_get("co", v)
        v = v.reshape(-1, 3)
        return {int(k): Vector((float(q[0]), float(q[1]), 0)) for k in np.unique(r) for q in [v[r == k].min(0)]}
    finally:
        d = x.data
        bpy.data.objects.remove(x)
        bpy.data.curves.remove(d)


def as_drawn(context, o, data, i):
    """Le style de la lettre i, posé sur un texte qui n'écrit qu'elle"""
    k = lettres.marks(o)[i]
    L = lettres.styles(o)
    _c, z, face, _x = L[k - 1] if k else lettres.NU
    if lettres.petite(L, k, o.data.body[i]):
        z, data.body = z * lettres.PETITES, o.data.body[i].upper()
    if face is not None:
        data.font = face
    data.size *= z / 100


def _tint(o, c):
    n = color_source(o)
    if c and n is not None and n.type == "RGB":
        n.outputs[0].default_value = (*c, 1.0)


def give(o, n, ranks):
    """Au morceau n les styles de ces lettres. D'un seul style, il devient un texte ordinaire ; une forme prend la couleur la plus portée"""
    L, M = lettres.styles(o), [lettres.marks(o)[i] for i in ranks]
    one = L[M[0] - 1] if M and M[0] and len(set(M)) == 1 else None
    if n.type != "FONT":
        k = max(M, key=M.count)
        return _tint(n, L[k - 1][0] if k else None)
    if len(set(M)) > 1 or one and any(one[3]):
        lettres.replace(n, L, M)
        return None
    lettres.replace(n, [], [0] * len(M))
    if one:
        _tint(n, one[0])
        n.data.size *= one[1] / 100
        n.data.font = one[2] or n.data.font
    return None
