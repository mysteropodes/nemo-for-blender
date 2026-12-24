"""Multi Parent : les matrices des parents, à n'importe quelle image"""
import bpy
from mathutils import Matrix, Vector
from . import reperes
from .expr_notes import E
from .parents_lus import EVER, KEY, POS, SIZE, TURN, WORLD, _shares, apart, flags, hook, nums, on, owner


# ---------------------------------------------------------------- matrices, à n'importe quelle image
def _bone(p, bone):
    """Le bout de l'os : c'est là que Blender attache un enfant"""
    b = p.pose.bones.get(bone) if p.pose else None
    if b is None:
        return Matrix()
    if b.bone.use_relative_parent:
        return b.matrix_channel.copy()
    return b.matrix @ Matrix.Translation((0, b.length, 0))


def _place(k, f, now, depth=0):
    """Place du parent de cette attache. À l'image affichée, celle que Blender a calculée ; ailleurs, d'après ses clés (la pose d'un os y reste celle du moment)"""
    p = k.parent
    if p is None:
        return Matrix()
    m = Matrix() if WORLD in p else p.matrix_world if now is not None and abs(f - now) < .004 else E().matrix(p, f, depth + 1)
    return m @ _bone(p, k.parent_bone) if k.parent_type == "BONE" else m.copy()


def _load(k):
    """[(image, écart entre le parent et le calque)] : un par passage chez ce parent, le premier vaut depuis toujours"""
    v = k.get("passages")
    v = list(v) if v is not None else []
    return [(v[n], Matrix([v[n + 1 + r * 4:n + 5 + r * 4] for r in range(4)])) for n in range(0, len(v), 17)] or [(EVER, Matrix())]


def _store(k, L):
    k["passages"] = [float(x) for f, m in L for x in (f, *(v for r in m for v in r))]


def _at(L, f):
    return next((m for g, m in reversed(L) if g <= f + 1e-4), L[0][1])


def _turns(H):
    """[(image, centre du mélange)]"""
    v = H.get("centres")
    v = list(v) if v is not None else [EVER, 0.0, 0.0, 0.0]
    return [(v[n], Vector(v[n + 1:n + 4])) for n in range(0, len(v), 4)]


def _rest(o, w, bits):
    """La part de « aucun parent » : ce qui manque pour faire 100"""
    s = sum(v for i, v in w.items() if flags(hook(o, i)) & bits)
    return max(0.0, 100 - s)


def _blend(base, L, rest, take=None):
    """Le même mélange que les contraintes de Blender, l'une après l'autre"""
    m, s = base.copy(), rest
    for k, w in L:
        s += w
        if w > 1e-9:
            n = take(m, k) if take else k
            m = m.lerp(n, w / s) if w < s * (1 - 1e-7) else n.copy()
    return m


def _only_turn(m, k):
    return Matrix.LocRotScale(m.translation, k.to_quaternion(), m.to_scale())


def _only_size(m, k):
    return Matrix.LocRotScale(m.translation, m.to_quaternion(), k.to_scale())


def _supports(o, f, w, plans, c, now, depth=0):
    """Matrices du support et, si les canaux sont séparés, de celui de la rotation et de l'échelle"""
    H, C = o[KEY], Matrix.Translation(c)
    at = lambda n: _place(H[n], f, now, depth) @ plans(n) @ C
    N = nums(o)
    K = {i: at(f"k{i}") for i in N if w[i] > 0}
    pick = lambda bit: [(K[i], w[i]) for i in N if w[i] > 0 and flags(hook(o, i)) & bit]
    base = at("b0")
    m, j = _blend(base, pick(POS), _rest(o, w, POS)), None
    if apart(o):
        j = _blend(_only_size(_only_turn(base, at("b1")), at("b2")), pick(TURN), _rest(o, w, TURN), _only_turn)
        j = _blend(j, pick(SIZE), _rest(o, w, SIZE), _only_size)
    if not reperes.is_3d(o):
        m.translation.z = 0
    return m, j


def _state(o, f, depth=0):
    """Supports à l'image f, et centre du mélange"""
    from .temps_lecture import clock
    H, s = o[KEY], bpy.context.scene
    now = clock(s, s.frame_current)(o) if depth == 0 else None
    c = next((c for g, c in reversed(_turns(H)) if g <= f + 1e-4), _turns(H)[0][1])
    return (*_supports(o, f, _shares(o, f), lambda n: _at(_load(H[n]), f), c, now, depth), c)


def at(H, f, depth=0):
    """Ce que rend exprs.matrix pour un support : elle est ensuite multipliée par l'écart du calque, qui défait le centre"""
    o = owner(H)
    if o is None or not on(o):
        return H.matrix_world.copy()
    m, _j, c = _state(o, f, max(depth, 1))
    return m @ Matrix.Translation(-c) @ o.matrix_parent_inverse.inverted_safe()


def turn(o, m, f, depth=0):
    """Rotation et échelle, quand elles viennent d'autres parents que la position"""
    if not on(o) or not apart(o):
        return m
    h, j, _c = _state(o, f, max(depth, 1))
    return _dress(h, j, m)


def _dress(h, j, m):
    back = h.inverted_safe()
    a, q = back @ m, back @ j
    n = Matrix.LocRotScale(a.translation, q.to_quaternion() @ a.to_quaternion(), Vector([x * y for x, y in zip(a.to_scale(), q.to_scale())]))
    return h @ n


def _frame(o, h, j, c, f):
    """Une seule matrice qui, posée devant la place du calque, le met où il est"""
    m = h @ Matrix.Translation(-c)
    if j is None:
        return m
    L = Matrix.LocRotScale(Vector(E().post(o, "location", f)), o.rotation_euler, Vector((1, 1, 1)))
    d = _dress(h, j, m @ L).to_3x3() @ L.to_3x3().inverted_safe()
    out = d.to_4x4()
    out.translation = (m @ L).translation - d @ L.translation
    return out


def current(o):
    """La même, mesurée sur ce que Blender affiche"""
    if not on(o):
        if o.parent is None:
            return Matrix()
        m = o.parent.matrix_world.copy()
        return (m @ _bone(o.parent, o.parent_bone) if o.parent_type == "BONE" else m) @ o.matrix_parent_inverse
    s = bpy.context.scene
    from .temps_lecture import clock
    f = clock(s, s.frame_current)(o)
    h, j, c = _state(o, f)
    return _frame(o, h, j, c, f)
