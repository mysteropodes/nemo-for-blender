"""Lire et écrire les points d'un tracé, en ajouter un"""
import itertools
import json
import bpy
from mathutils import Vector
from .aplats import flat_material
from .empile import add_layer


MOVED = []                                              # prévenus quand des points changent de numéro : nuls_points.py s'inscrit ici
_who, _next = {}, itertools.count(1)                    # {courbe: qui est chacun de ses points}, le temps d'un geste


# [point, poignée gauche, poignée droite, lisse], qui se reconnaît d'une lecture à l'écriture : des nuls peuvent le tirer ou le suivre
class Pt(list):
    who = None


# ---------------------------------------------------------------- lire et écrire un tracé
def _sizes(cu):
    return [len(sp.bezier_points) for sp in cu.splines if sp.type == "BEZIER"]


def _known(cu):
    L = _who.get(cu.name_full)
    if L is None or [len(q) for q in L] != _sizes(cu):
        L = _who[cu.name_full] = [[next(_next) for _k in range(n)] for n in _sizes(cu)]
        while len(_who) > 40:
            _who.pop(next(iter(_who)))
    return L


def read(cu):
    """[{"closed", "pts": [[point, poignée gauche, poignée droite, lisse], …], "plume": largeurs du contour progressif}, …]"""
    out = [{"closed": sp.use_cyclic_u, "plume": [p.tilt for p in sp.bezier_points], "pts": [Pt((p.co.copy(), p.handle_left.copy(), p.handle_right.copy(), p.handle_left_type == "ALIGNED")) for p in sp.bezier_points]}
           for sp in cu.splines if sp.type == "BEZIER"]
    for q, L in zip(out, _known(cu)):
        for p, w in zip(q["pts"], L):
            p.who = w
    return out


def _again(p, L):
    p, w = Pt(L), getattr(p, "who", None)
    p.who = w
    return p


def copy(paths):
    """Les mêmes tracés, à part : à remettre si le geste est annulé"""
    return [{**q, "pts": [_again(p, (*(v.copy() for v in p[:3]), p[3])) for p in q["pts"]], **({"plume": list(q["plume"])} if q.get("plume") else {})} for q in paths]


def flip(q):
    """Le même tracé, parcouru dans l'autre sens"""
    q["pts"] = [_again(p, (p[0], p[2], p[1], p[3])) for p in reversed(q["pts"])]
    if q.get("plume"):
        q["plume"] = q["plume"][::-1]


def _follow(cu, paths):
    """Points ajoutés, enlevés ou retournés : ce qui les tenait par leur numéro suit"""
    old, new = _known(cu), [[getattr(p, "who", None) for p in q["pts"]] for q in paths]
    if new == old or not any(w for q in new for w in q):
        return
    if [len(q) for q in new] == [len(q) for q in old] and any(w is None for q in new for w in q):       # refaits un par un, à la même place
        return
    at = {w: (s, i) for s, q in enumerate(new) for i, w in enumerate(q) if w}
    for f in MOVED:
        f(cu, [[at.get(w) for w in q] for q in old], [len(q) for q in new])
    _who[cu.name_full] = [[w or next(_next) for w in q] for q in new]


def write(cu, paths):
    _follow(cu, paths)
    same = [len(sp.bezier_points) for sp in cu.splines] == [len(q["pts"]) for q in paths]
    if not same:
        cu.splines.clear()
        for q in paths:
            cu.splines.new("BEZIER").bezier_points.add(len(q["pts"]) - 1)
    for sp, q in zip(cu.splines, paths):
        sp.use_cyclic_u = q["closed"]
        for p, (co, hl, hr, smooth) in zip(sp.bezier_points, q["pts"]):
            p.handle_left_type = p.handle_right_type = "ALIGNED" if smooth else "FREE"
            p.co, p.handle_left, p.handle_right, p.radius = co, hl, hr, 0
        for p, w in zip(sp.bezier_points, q.get("plume") or ()):
            if p.tilt != w:
                p.tilt = w
    cu.update_tag()


def segments(q):
    P = q["pts"]
    n = len(P)
    return [(i, (i + 1) % n) for i in range(n if q["closed"] and n > 1 else n - 1)]


def drawn(q, i, h):
    """Cette poignée du point i se voit-elle ? follow.ends en avance d'un millième du segment, que personne n'a tirées"""
    P = q["pts"]
    near = [(P[j % len(P)][0] - P[i][0]).length for j in (i - 1, i + 1) if q["closed"] or 0 <= j < len(P)]
    return (h - P[i][0]).length > max(1e-5, max(near, default=0) * 1.1e-3)


def insert(q, a, t):
    """Ajoute un point sur le tracé sans changer sa forme"""
    b = (a + 1) % len(q["pts"])
    A, B = q["pts"][a], q["pts"][b]
    p0, p1, p2, p3 = A[0], A[2], B[1], B[0]
    W = q.get("plume")
    if W:
        W.insert(a + 1, W[a] + (W[b] - W[a]) * t)
    tiny = max(1e-6, (p3 - p0).length * 1.1e-3)                            # follow.ends avance d'un millième celles des bouts
    if (p1 - p0).length < tiny and (p2 - p3).length < tiny:                # segment droit : point d'angle
        c = p0.lerp(p3, t)
        q["pts"].insert(a + 1, [c, c.copy(), c.copy(), False])
        return a + 1
    m, n, o = p0.lerp(p1, t), p1.lerp(p2, t), p2.lerp(p3, t)
    d, e = m.lerp(n, t), n.lerp(o, t)
    A[2], B[1] = m, o
    q["pts"].insert(a + 1, [d.lerp(e, t), d, e, True])
    return a + 1


def new_layer(context, src=None):
    cu = bpy.data.curves.new("Forme", "CURVE")
    cu.dimensions, cu.fill_mode, cu.resolution_u = "2D", "NONE" if src else "BOTH", 24
    o = add_layer(context, bpy.data.objects.new("Forme", cu), flat_material("Forme", (.8, .8, .8)))
    o["ak_trace"] = 0.0
    if src:
        o["ak_roto"] = src.name
    return o


def hooked(o):
    """Les attaches des points de cette forme à des nuls"""
    return [m for m in o.modifiers if m.type == "HOOK" and m.name.startswith("Point ")] if o.type == "CURVE" else []


def shown(o):
    """Le tracé tel qu'il s'affiche, points tirés par leurs nuls compris"""
    P, H, k = read(o.data), {m.name: m for m in hooked(o)}, 0
    for q in P if H else ():
        for p in q["pts"]:
            k += 1
            m = H.get(f"Point {k}")
            if m and m.object:
                M = o.matrix_world.inverted() @ m.object.matrix_world @ m.matrix_inverse
                p[:3] = [Vector((*(M @ v)[:2], 0)) for v in p[:3]]
    return P


def poses(o):
    try:
        return json.loads(o.get("ak_poses", "{}"))
    except (TypeError, ValueError):
        return {}
