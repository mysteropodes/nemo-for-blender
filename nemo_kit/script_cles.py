"""Les valeurs, les clés et les vitesses, telles qu'un script d'After les lit et les écrit"""
import bpy
from mathutils import Matrix, Vector
from . import anchor, ancre, expr_notes, expr_valeurs, exprs, fx, fx_pile, parents_passages, reperes, source_text, traj, traj_cles
from .comp import PX
from .reperes import OPA, ROT, T
from .script_reperes import f2t, fps, home, shifted, space, spot, t2f
from .valeurs import from_ae, to_ae


def idx(o, k):
    p, i = spot(o, k)
    if i is not None:
        return [i]
    if p == "location" or p == "scale":
        return [0, 1, 2]
    if p in (OPA, expr_notes.TEXT):
        return [None]
    if k == "A":
        return [0, 1, 2]
    v = o.path_resolve(p)
    return list(range(len(v))) if hasattr(v, "__len__") else [None]


def give(o, k, v):
    """Unités Blender → After"""
    p, i = spot(o, k)
    if i is not None:
        return round(to_ae(o, p, i, v[i]), 4)
    if p in {"location", "scale"}:
        return [round(to_ae(o, p, j, v[j]), 4) for j in range(3)]
    if k == "A":
        return [round(x + a, 4) for x, a in zip(v, shifted(o))]
    if hasattr(v, "__len__") and not isinstance(v, str):
        return [round(x, 5) for x in v]
    return round(v, 5) if isinstance(v, float) else v


def num(v):
    """[[1]] ou « 12 » : ExtendScript accepte tout ça comme un nombre"""
    while isinstance(v, list):
        v = v[0] if v else 0
    return float(v or 0)


def take(o, k, v):
    """After → {composante: valeur Blender}"""
    p, i = spot(o, k)
    if i is not None:
        return {i: from_ae(o, p, i, num(v))}
    if p in {"location", "scale"}:
        v = v if isinstance(v, list) else [v, v]
        return {j: from_ae(o, p, j, num(x)) for j, x in enumerate(v[:3]) if x is not None}
    if k == "A":
        return {j: num(x) - a for j, (x, a) in enumerate(zip(v if isinstance(v, list) else [v, v], shifted(o)))}
    if isinstance(v, list) and idx(o, k) != [None]:
        n = len(idx(o, k))
        return dict(enumerate([num(x) for x in v][:n] + [1.0] * (n - len(v))))
    return {None: num(v)}


def value(o, k, t=None, own=False):
    s = home(o)
    f = s.frame_current_final if t is None else t2f(s, t)
    if k == "X":
        v = source_text.body(o, f) if not own else source_text.at(o, f)
        return o.data.body if v is None else v
    if k == "A" and not ancre.on(o):
        return space(o)
    return give(o, k, (expr_valeurs.raw if own else exprs.post)(o, spot(o, k)[0], f))


def curves(o, k):
    p, i = spot(o, k)
    return [c for c in T().curves_for(o, p) if i is None or c.array_index == i]


def frames(o, k):
    if k == "X":
        return [f for f, _v in source_text.keys(o)]
    return sorted({round(q.co.x, 3) for c in curves(o, k) for q in c.keyframe_points})


def key_of(o, k, n):
    F = frames(o, k)
    if not 1 <= n <= len(F):
        raise ValueError(f"Value {n} out of range 1 to {len(F)}")
    return F[n - 1]


def pts(o, k, f):
    return [(c, q) for c in curves(o, k) for q in c.keyframe_points if abs(q.co.x - f) < .02]


def write(o, k, v, t=None):
    s = home(o)
    if k == "X":
        v = str(v)
        if t is None and not source_text.keys(o):
            o.data.body = v
        else:
            source_text.key(o, s.frame_current if t is None else t2f(s, t), v)
        return
    p, _i = spot(o, k)
    if p == OPA:
        T().prepare_opacity(o)
    if k == "A":
        if t is None and not ancre.on(o):
            return set_anchor(o, v)
        anchor.ensure(o)
    if p == "scale":
        o.ak_scale_free = True
    if p == "location" and isinstance(v, list) and len(v) > 2 and not reperes.is_3d(o):
        v = v[:2]
    new = take(o, k, v)
    if t is None and frames(o, k):
        t = f2t(s, s.frame_current)                    # After pose alors une clé à l'instant affiché
    if t is not None:
        f, had = t2f(s, t), frames(o, k)
        for i, x in new.items():
            fresh = not any(abs(q.co.x - f) < .02 for c in curves(o, k) if i is None or c.array_index == i for q in c.keyframe_points)
            if fresh:
                r = expr_notes.rec(o, p)
                if r and p != "location":              # une propriété commandée : la clé garde la valeur d'avant l'expression
                    expr_valeurs._put(o, p, x if i is None else [new.get(j, w) for j, w in enumerate(expr_valeurs.base(o, p))])
                o.keyframe_insert(p, frame=f, **({} if i is None else {"index": i}))
            for c in curves(o, k):
                if i is None or c.array_index == i:
                    for q in c.keyframe_points:
                        if abs(q.co.x - f) < .02:
                            d = x - q.co.y
                            q.co.y, q.handle_left.y, q.handle_right.y = x, q.handle_left.y + d, q.handle_right.y + d
                            if fresh and not any(abs(g - f) < .02 for g in had):
                                q.interpolation = "LINEAR"
                    c.update()
        return
    if expr_notes.on(o, p) and p != "location":
        for i, x in new.items():
            new[i] = exprs.nudge(o, p, i, x)
    z = fx_pile.spec(o, p)
    if z:
        cur = o.path_resolve(p)
        fx.set_param(o, z[0], z[2], new[None] if None in new else [new.get(j, w) for j, w in enumerate(cur)])
    elif p == OPA:
        o["ak_opacite"] = max(0.0, min(100.0, new[None]))
    elif k == "A":
        o[ancre.KEY] = [new.get(j, w) for j, w in enumerate(o[ancre.KEY])]
        o.update_tag()
    else:
        for i, x in new.items():
            getattr(o, p)[i] = x


# ---------------------------------------------------------------- courbes de vitesse
def scale_of(o, k, i):
    """Combien d'unités After pour une unité Blender"""
    p, _i = spot(o, k)
    return to_ae(o, p, i, 1.0) - to_ae(o, p, i, 0.0) if p in {"location", "scale", ROT} else 1.0


def path_len(o, f, side):
    s = traj.model(o).seg(f, side)
    return s.L * PX if s else 0.0


def ease(o, k, n, side):
    """[{vitesse, influence}, …] : une seule pour une position, une par composante sinon"""
    s, f = home(o), key_of(o, k, n)
    out = []
    for c, q in sorted(pts(o, k, f), key=lambda a: a[0].array_index):
        K = list(c.keyframe_points)
        a = next(j for j, x in enumerate(K) if abs(x.co.x - f) < .02)
        far = K[a + side] if 0 <= a + side < len(K) else None
        if far is None:
            out.append([0.0, 16.666666667])
            continue
        left = q if side > 0 else far
        if left.interpolation == "CONSTANT":
            out.append([0.0, 16.666666667])
            continue
        h = q.handle_right if side > 0 else q.handle_left
        if left.interpolation == "BEZIER" and abs(h.x - f) > 1e-5:
            sl, inf = (h.y - q.co.y) / (h.x - f), abs(h.x - f) / abs(far.co.x - f) * 100
        else:
            sl, inf = (far.co.y - q.co.y) / (far.co.x - f), 16.666666667
        i = None if c.data_path not in {"location", "scale", ROT} else c.array_index
        out.append([sl * (scale_of(o, k, i) if i is not None else 1) * fps(s), min(100.0, inf)])
    if k == "P":
        v = traj.pace(o, f, side) * PX * fps(s)
        return [[v, out[0][1] if out else 16.666666667]]
    out = out or [[0.0, 16.666666667]]
    return out + [out[-1]] * (3 - len(out)) if k == "S" else out


def straight(a, b):
    """Donne des poignées à un tronçon droit sans changer son allure"""
    if a.interpolation != "BEZIER":
        th = (b.co - a.co) / 6 if a.interpolation == "LINEAR" else Vector(((b.co.x - a.co.x) / 6, 0))
        a.interpolation = "BEZIER"
        a.handle_right_type = b.handle_left_type = "FREE"
        a.handle_right, b.handle_left = a.co + th, b.co - th


def set_ease(o, k, n, ein, eout):
    s, f = home(o), key_of(o, k, n)
    if k == "P" and not traj_cles.on(o) and len(curves(o, k)) > 1:
        traj.adopt(o)
    L = sorted(pts(o, k, f), key=lambda a: a[0].array_index)
    for m, (c, q) in enumerate(L):
        K = list(c.keyframe_points)
        a = next(j for j, x in enumerate(K) if abs(x.co.x - f) < .02)
        for side, E in ((-1, ein), (1, eout)):
            far = K[a + side] if 0 <= a + side < len(K) else None
            if far is None or not E:
                continue
            speed, inf = E[min(m, len(E) - 1)] if k != "P" else E[0]
            straight(*((q, far) if side > 0 else (far, q)))
            q.handle_left_type = q.handle_right_type = "FREE"
            dt = abs(far.co.x - f) * max(.1, min(100.0, inf)) / 100
            if k == "P":
                ln = path_len(o, f, side)
                dy = (far.co.y - q.co.y) * (speed * dt / fps(s) / ln if ln > 1e-6 else 0)
            else:
                i = None if c.data_path not in {"scale", ROT} else c.array_index
                dy = side * speed * dt / fps(s) / (scale_of(o, k, i) if i is not None else 1)
            h = Vector((f + side * dt, q.co.y + dy))
            if side > 0:
                q.handle_right = h
            else:
                q.handle_left = h
        c.update()


def interp(o, k, n, side):
    f = key_of(o, k, n)
    for c, q in pts(o, k, f):
        K = list(c.keyframe_points)
        a = next(j for j, x in enumerate(K) if abs(x.co.x - f) < .02)
        left = q if side > 0 or a == 0 else K[a - 1]
        return {"CONSTANT": 3 if side > 0 else 1, "LINEAR": 1}.get(left.interpolation, 2)
    return 3 if k == "X" else 1


def set_interp(o, k, n, a, b):
    f = key_of(o, k, n)
    for c, q in pts(o, k, f):
        K = list(c.keyframe_points)
        j = next(j for j, x in enumerate(K) if abs(x.co.x - f) < .02)
        nxt, prev = K[j + 1] if j + 1 < len(K) else None, K[j - 1] if j else None
        if b == 3:
            q.interpolation = "CONSTANT"
        elif nxt is None:
            q.interpolation = "LINEAR" if b == 1 else "BEZIER"
        elif b == 1 and q.interpolation in {"CONSTANT", "LINEAR"}:
            q.interpolation = "LINEAR"
        elif b == 1:
            q.handle_right_type = "FREE"
            q.handle_right = q.co + (nxt.co - q.co) / 6
        else:
            straight(q, nxt)
        if prev and prev.interpolation != "CONSTANT" and a != 3:
            if a == 2:
                straight(prev, q)
            elif prev.interpolation == "BEZIER":
                q.handle_left_type = "FREE"
                q.handle_left = q.co - (q.co - prev.co) / 6
        c.update()


def auto(o, k, n):
    for c, q in pts(o, k, key_of(o, k, n)):
        q.interpolation = "BEZIER"
        q.handle_left_type = q.handle_right_type = "AUTO_CLAMPED"
        c.update()


def set_anchor(o, v):
    if ancre.on(o):
        return write(o, "A", v)
    old, new = space(o), [float(x) for x in v[:2]]
    d = Matrix.Translation(((old[0] - new[0]) / PX, -(old[1] - new[1]) / PX, 0))
    if o.type in {"MESH", "CURVE"}:
        if o.data.users > 1:
            o.data = o.data.copy()
        o.data.transform(d)
        o.data.update_tag()
    elif o.type == "FONT":
        o.data.offset_x += d[0][3]
        o.data.offset_y += d[1][3]
    for c in o.children:
        if not parents_passages.push(c, d):
            c.matrix_parent_inverse = d @ c.matrix_parent_inverse
    o["ak_ancre"] = [*new, 0.0]
    bpy.context.view_layer.update()
