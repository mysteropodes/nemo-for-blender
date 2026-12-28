"""D'un tracé lu dans un fichier à une forme : la courbe, son remplissage, ses trous"""
import heapq
import math
import bpy
import numpy as np
from .comp import PX
from .net import Net
from .shapes2d import bounds, flatten, segments, shoelace, straight


# ---------------------------------------------------------------- tracés
def _enum(name):
    I = bpy.types.BezierSplinePoint.bl_rna.properties["handle_left_type"].enum_items
    return I[name].value


def write(cu, subs, ox, oy, closed=None):
    """Écrit d'un coup des tracés du document dans une courbe de Blender"""
    free, vect, align = (_enum(k) for k in ("FREE", "VECTOR", "ALIGNED"))
    X, Y = (lambda v: (v - ox) / PX), (lambda v: (oy - v) / PX)
    worst = 0.0
    for s in subs:
        P = s[1]
        n = len(P)
        z = s[0] if closed is None else closed
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(n - 1)
        co, L, R, lt, rt = [], [], [], [vect] * n, [vect] * n
        for i, (a, b) in enumerate(segments((z, P))):
            if not straight(a, b):
                j = (i + 1) % n
                rt[i], lt[j] = free, free
                worst = max(worst, math.hypot(a[0] - 2 * a[4] + b[2], a[1] - 2 * a[5] + b[3]), math.hypot(a[4] - 2 * b[2] + b[0], a[5] - 2 * b[3] + b[1]))
        for i, p in enumerate(P):
            u, v, w, t = p[0] - p[2], p[1] - p[3], p[4] - p[0], p[5] - p[1]
            q = math.hypot(u, v) * math.hypot(w, t)
            if lt[i] == rt[i] == free and q > 1e-6 and u * w + v * t > 0 and abs(u * t - v * w) < .004 * q:
                lt[i] = rt[i] = align
            co += X(p[0]), Y(p[1]), 0
            L += X(p[2]), Y(p[3]), 0
            R += X(p[4]), Y(p[5]), 0
        B = sp.bezier_points
        B.foreach_set("handle_left_type", lt)
        B.foreach_set("handle_right_type", rt)
        for k, v in (("co", co), ("handle_left", L), ("handle_right", R), ("radius", [0.0] * n)):
            B.foreach_set(k, v)
        sp.use_cyclic_u = z
    cu.resolution_u = min(24, max(4, math.ceil(math.sqrt(.75 * worst / .05))))


def triangles(subs, rule, most=80000):
    """Découpe la forme partout où elle se croise → (points, triangles pleins), ou None"""
    from mathutils.geometry import delaunay_2d_cdt
    from mathutils import Vector
    polys = [q for q in (flatten((True, s[1]), .05) for s in subs) if len(q) > 2]
    n = sum(map(len, polys))
    if not n or n > most:
        return None
    cx, cy = polys[0][0]                                # autour de zéro, les calculs perdent moins de précision
    polys = [[(x - cx, y - cy) for x, y in q] for q in polys]
    E, i = [], 0
    for q in polys:
        E += [(i + k, i + (k + 1) % len(q)) for k in range(len(q))]
        i += len(q)
    V, L, F, _ov, from_, *_r = delaunay_2d_cdt([Vector(p) for q in polys for p in q], E, [], 0, 1e-5)
    V, P = [tuple(v) for v in V], [p for q in polys for p in q]
    F = [f if shoelace([V[i] for i in f]) > 0 else f[::-1] for f in F]
    jump, side = {}, {}                                 # de combien le nombre de tours augmente en passant à gauche de l'arête
    for (a, b), src in zip(L, from_):
        k = 0
        for e in src:
            if e < len(E):
                p, q = P[E[e][0]], P[E[e][1]]
                k += 1 if (q[0] - p[0]) * (V[b][0] - V[a][0]) + (q[1] - p[1]) * (V[b][1] - V[a][1]) > 0 else -1
        jump[a, b], jump[b, a] = k, -k
    for i, f in enumerate(F):
        for e in zip(f, (*f[1:], f[0])):
            side[e] = i
    turns = [None] * len(F)
    todo = []
    for i, f in enumerate(F):
        for a, b in zip(f, (*f[1:], f[0])):
            if (b, a) not in side and turns[i] is None: # au bord : dehors, le compte est à zéro
                turns[i] = jump.get((a, b), 0)
                todo.append(i)
    while todo:
        i = todo.pop()
        f = F[i]
        for a, b in zip(f, (*f[1:], f[0])):
            j = side.get((b, a))
            if j is not None and turns[j] is None:
                turns[j] = turns[i] + jump.get((b, a), 0)
                todo.append(j)
    if any(turns[i] != turns[side[b, a]] + jump.get((a, b), 0) for (a, b), i in side.items() if (b, a) in side):
        turns = recount(V, F, side, jump)        # deux points confondus ont faussé le compte de proche en proche
    full = [f for f, n in zip(F, turns) if n is not None and (n != 0 if rule == "nonzero" else n % 2)]
    return ([(x + cx, y + cy) for x, y in V], full) if full else None


def recount(V, F, side, jump):
    """Le compte de tours de chaque triangle, en passant d'abord par les plus longs côtés : les petits, où des points se confondent, viennent en dernier"""
    turns, todo = [None] * len(F), []

    def push(a, b, i, n):
        heapq.heappush(todo, (-math.dist(V[a], V[b]), i, n))
    for (a, b), i in side.items():
        if (b, a) not in side:
            push(a, b, i, jump.get((a, b), 0))
    while todo:
        _d, i, n = heapq.heappop(todo)
        if turns[i] is None:
            turns[i], f = n, F[i]
            for a, b in zip(f, (*f[1:], f[0])):
                j = side.get((b, a))
                if j is not None and turns[j] is None:
                    push(a, b, j, n + jump.get((b, a), 0))
    return turns


def weld(V, full):
    """Pourtour de ce qui est plein. Les courbes deviennent de petits segments"""
    E, after, out = {(a, b) for f in full for a, b in zip(f, (*f[1:], f[0]))}, {}, []
    for a, b in E:
        if (b, a) not in E:
            after.setdefault(a, []).append(b)
    while after:
        a = next(iter(after))
        loop, cur = [a], a
        while cur in after:
            n = after[cur].pop()
            if not after[cur]:
                del after[cur]
            if n == a:
                break
            loop.append(n)
            cur = n
        P = [V[i] for i in loop]
        cross = lambda p, q, r: (q[0] - p[0]) * (r[1] - q[1]) - (q[1] - p[1]) * (r[0] - q[0])
        keep = [p for i, p in enumerate(P) if abs(cross(P[i - 1], p, P[(i + 1) % len(P)])) > 1e-6]
        if len(keep) > 2 and abs(shoelace(keep)) > .002:
            out.append((True, [[x, y] * 3 for x, y in keep]))
    return out


def sure_fill(o, m):
    """Le remplissage simple de Blender échoue sur certains tracés qui se touchent : celui des nœuds de géométrie y arrive"""
    g = bpy.data.node_groups.get("Nemo Kit · remplissage")
    if g is None:
        g = bpy.data.node_groups.new("Nemo Kit · remplissage", "GeometryNodeTree")
        g.is_modifier = True
        for way, kind in (("INPUT", "Geometry"), ("INPUT", "Material"), ("OUTPUT", "Geometry")):
            g.interface.new_socket(kind, in_out=way, socket_type="NodeSocket" + kind)
        net = Net(g)
        i = net("NodeGroupInput").outputs
        net("NodeGroupOutput", {0: net("GeometryNodeSetMaterial", {"Geometry": net("GeometryNodeFillCurve", {0: i[0]}).outputs[0], "Material": i[1]}).outputs[0]})
    o.data.fill_mode = "NONE"                           # voir fx_build.build
    mod = o.modifiers.new("Remplissage", "NODES")
    mod.node_group = g
    getattr(mod.properties.inputs, next(s.identifier for s in g.interface.items_tree if s.item_type == "SOCKET" and s.socket_type == "NodeSocketMaterial")).value = m


def filled(o):
    """Aire que Blender remplit vraiment, en pixels carrés"""
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()) if o.modifiers else o
    P = e.to_mesh().polygons
    A = np.zeros(len(P), np.float32)
    P.foreach_get("area", A)
    e.to_mesh_clear()
    return float(A.sum(dtype=np.float64)) * PX * PX


def touching(S):
    B = [bounds(s.subs) for s in S]
    return any(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3] for i, a in enumerate(B) for b in B[i + 1:]) if len(B) < 200 else True
