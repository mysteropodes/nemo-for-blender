"""Prendre des traits de crayon, les poser ailleurs, en écrire de nouveaux. Rien d'autre : qui dessine, et pourquoi, c'est dans strokes2d.py"""
import numpy as np
from . import anim2d
from .comp import PX


def plane(o, s):
    """(aller, retour) entre le plan du calque et les pixels de la compo"""
    m = o.matrix_world
    a = np.array([[m[0][0], m[0][1]], [-m[1][0], -m[1][1]]]) * PX
    b = np.array((m[0][3] * PX, -m[1][3] * PX)) + np.array((s.render.resolution_x, s.render.resolution_y)) / 2
    back = np.linalg.pinv(a)
    return (lambda P: np.asarray(P, float)[:, :2] @ a.T + b), (lambda P: (np.asarray(P, float) - b) @ back.T)


def take(dr, rows):
    """Une copie de ces traits, avec tout ce qu'ils portent"""
    n = np.array([len(q.points) for q in dr.strokes], int)
    at = np.r_[0, np.cumsum(n)]
    pts = np.concatenate([np.arange(at[i], at[i + 1]) for i in rows]) if len(rows) else np.zeros(0, int)
    out = {"sizes": [int(n[i]) for i in rows], "attrs": {}}
    for a in dr.attributes:
        if a.name[0] != "." and a.data_type in anim2d.FIELD and len(a.data):
            name, w, kind = anim2d.FIELD[a.data_type]
            v = np.empty(len(a.data) * w, kind)
            a.data.foreach_get(name, v)
            out["attrs"][a.name] = (a.data_type, a.domain, v.reshape(-1, w)[pts if a.domain == "POINT" else list(rows)])
    return out


def add(dr, src):
    """Pose ces traits par-dessus les autres → leurs numéros"""
    n, k = len(dr.strokes), len(src["sizes"])
    if not k:
        return range(n, n)
    at = dr.attributes.get("position")
    p = len(at.data) if at else 0
    dr.add_strokes(src["sizes"])
    for name, (kind, domain, v) in src["attrs"].items():
        if name == "curve_type":
            for t, word in enumerate(("CATMULL_ROM", "POLY", "BEZIER", "NURBS")):
                i = [n + int(q) for q in np.flatnonzero(v[:, 0] == t)]
                if i:
                    dr.set_types(type=word, indices=i)
            continue
        a = dr.attributes.get(name) or dr.attributes.new(name, kind, domain)
        if a.data_type != kind or a.domain != domain:
            continue
        f, w, typ = anim2d.FIELD[kind]
        whole = np.empty(len(a.data) * w, typ)
        a.data.foreach_get(f, whole)
        whole[(p if domain == "POINT" else n) * w:] = v.ravel()
        a.data.foreach_set(f, whole)
    dr.tag_positions_changed()
    return range(n, n + k)


def flat(dr, i):
    return np.array([p.position[:] for p in dr.strokes[i].points], float).reshape(-1, 3)


def rewrite(dr, i, P, closed=None):
    """Donne une autre forme à un trait, avec son épaisseur médiane"""
    st = dr.strokes[i]
    q = st.points[len(st.points) // 2]
    r, a, c, z = float(np.median([p.radius for p in st.points])), q.opacity, tuple(q.vertex_color), q.position[2]
    d = len(P) - len(st.points)
    st.add_points(d) if d > 0 else st.remove_points(-d) if d < 0 else None
    st = dr.strokes[i]
    for p, xy in zip(st.points, P):
        p.position, p.radius, p.opacity, p.vertex_color = (*xy, z), r, a, c
    if closed is not None:
        st.cyclic = closed
        dr.set_types(type="POLY", indices=[i])
    dr.tag_positions_changed()


def write(dr, n, rows, home, colors, material=0, flat_caps=False):
    """Remplace tout ce qui suit le trait n par ces traits (points en pixels de compo, rayons, opacités), une couleur chacun → leurs numéros"""
    if len(dr.strokes) > n:
        dr.remove_strokes(indices=list(range(n, len(dr.strokes))))
    size = [len(q[0]) for q in rows]
    if not size:
        return range(n, n)
    P = home(np.concatenate([q[0] for q in rows]))
    cat = lambda i: np.concatenate([q[i] for q in rows]).astype(np.float32)[:, None]
    col = np.repeat(np.array([(*c[:3], 1) for c in colors], np.float32), size, axis=0)
    m = len(size)
    new = add(dr, {"sizes": size, "attrs": {
        "position": ("FLOAT_VECTOR", "POINT", (P if P.shape[1] == 3 else np.c_[P, np.zeros(len(P))]).astype(np.float32)), "radius": ("FLOAT", "POINT", cat(1)), "opacity": ("FLOAT", "POINT", cat(2)),
        "vertex_color": ("FLOAT_COLOR", "POINT", col), "material_index": ("INT", "CURVE", np.full((m, 1), material, np.int32))}})
    dr.set_types(type="POLY", indices=list(new))
    if flat_caps:
        for i in new:
            dr.strokes[i].start_cap = dr.strokes[i].end_cap = 1
    dr.tag_positions_changed()
    return new
