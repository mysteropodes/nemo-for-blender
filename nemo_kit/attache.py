"""Changer le parent d'un calque sans rien changer à l'image ni aux clés"""
from mathutils import Matrix, Vector
from . import ancre, caches, dossier, nul_suit, traj_cles
from .parents_lus import MARK
from .reperes import T
from .rig_shape import AT


def _identity(m):
    return all(abs(m[i][j] - (i == j)) < 1e-6 for i in range(4) for j in range(4))


def _twin(o, i, like):
    """La courbe de position de l'axe i, faite sur le modèle d'une autre s'il n'en a pas"""
    o.keyframe_insert("location", index=i, frame=like.keyframe_points[0].co.x)
    fc = next(c for c in T().curves_for(o, "location") if c.array_index == i)
    P, y = fc.keyframe_points, o.location[i]
    P.add(len(like.keyframe_points) - 1)
    for q, k in zip(P, like.keyframe_points):
        q.co = k.co.x, y
        q.handle_left_type = q.handle_right_type = "FREE"
        q.handle_left, q.handle_right = (k.handle_left.x, y), (k.handle_right.x, y)
        q.interpolation, q.easing, q.back, q.amplitude, q.period = k.interpolation, k.easing, k.back, *((k.amplitude, k.period) if traj_cles.flat(k) else (traj_cles.BASE, traj_cles.BASE))
    return fc


def _same(a, b):
    near = lambda x, y: abs(x - y) < 1e-3
    return len(a.keyframe_points) == len(b.keyframe_points) and all(p.interpolation == q.interpolation and p.easing == q.easing and near(p.co.x, q.co.x) and near(p.handle_left.x, q.handle_left.x) and near(p.handle_right.x, q.handle_right.x) for p, q in zip(a.keyframe_points, b.keyframe_points))


def _turned(o, base):
    """Les clés de position dans un repère tourné : les axes se mélangent, leurs clés changent ensemble"""
    C = {fc.array_index: fc for fc in T().curves_for(o, "location") if len(fc.keyframe_points)}
    if not C:
        return
    axes = (0, 1, 2) if max(abs(base[i][j]) for i, j in ((0, 2), (1, 2), (2, 0), (2, 1))) > 1e-5 else (0, 1)
    like = C.get(0) or C.get(1) or C[2]
    for i in axes:
        C[i] = C.get(i) or _twin(o, i, like)
    m = Matrix([[base[i][j] for j in axes] for i in axes])
    d = Vector([base[i][3] for i in axes])
    put = lambda L: m @ Vector(L) + d
    if all(_same(C[axes[0]], C[i]) for i in axes[1:]):
        for K in zip(*(C[i].keyframe_points for i in axes)):
            for k in K:                                 # une poignée automatique se replacerait d'elle-même
                k.handle_left_type = k.handle_right_type = "FREE" if {k.handle_left_type, k.handle_right_type} & {"AUTO", "AUTO_CLAMPED", "VECTOR"} else k.handle_left_type
            co, hl, hr = (put([getattr(k, n).y for k in K]) for n in ("co", "handle_left", "handle_right"))
            bent = [traj_cles.tangent(k) for k in K] if any(not traj_cles.flat(k) for k in K) else None
            for n, k in enumerate(K):
                k.co.y, k.handle_left.y, k.handle_right.y = co[n], hl[n], hr[n]
            if bent:
                a, b = (m @ Vector([t[s] for t in bent]) for s in (0, 1))
                for n, k in enumerate(K):
                    traj_cles.put(k, a[n], b[n])
    else:                                               # des axes aux clés différentes : une clé par image garde le même trajet
        X = [k.co.x for i in axes for k in C[i].keyframe_points]
        F = range(int(min(X)), int(max(X)) + 2)
        V = [put([C[i].evaluate(f) for i in axes]) for f in F]
        for n, i in enumerate(axes):
            P = C[i].keyframe_points
            P.clear()
            P.add(len(F))
            P.foreach_set("co", [w for f, v in zip(F, V) for w in (f, v[n])])
            P.foreach_set("interpolation", [1] * len(F))
    for i in axes:
        C[i].update()


def shift_keys(o, base):
    """Les clés de place, d'échelle et de rotation prennent à leur compte un décalage du repère"""
    turned = abs(base[0][1]) + abs(base[1][0]) >= 1e-5
    if turned:
        _turned(o, base)
    for fc in T().curves_of(o):
        i, k = fc.array_index, None
        if fc.data_path == "location" and not turned:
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
    leave(o, base, ancre.mat(o))


def orphans(scene, gone):
    """Ces calques vont disparaître : ceux qui les avaient pour parent restent où ils sont"""
    gone = set(gone)
    held = {q for p in gone for q in caches.forms(p)}   # ses masques partent avec lui
    for o in [o for o in scene.objects if o and o not in gone and o not in held and o.parent in gone]:
        if not dossier.inner(o) and not any(k in o for k in ("ak_pin", AT, dossier.LOW, MARK)):
            T().attach(o, None)


def leave(o, base, w):
    """Le calque quitte son parent. base : la place que celui-ci lui donnait ; w : celle du calque à l'image affichée"""
    o.parent = None
    if nul_suit.WHICH in o:                             # sa place vient du point qu'il suit : seule la sienne, ajoutée, tourne et change de taille
        base = base.to_3x3().to_4x4()
        w = base @ o.matrix_basis
    if _identity(base):
        return
    shift_keys(o, base)
    z = o.delta_location.z
    o.delta_location.z = 0
    o.matrix_world = w
    o.location.z -= z
    o.delta_location.z = z
