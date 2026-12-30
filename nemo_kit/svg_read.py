"""Ce que l'export SVG lit dans Blender : le dégradé d'une matière, retrouvé dans ses nœuds, et la géométrie d'un calque telle que ses effets l'ont faite"""
import math
import bpy
import numpy as np
from mathutils import Matrix
from .couleurs import srgb
from .comp import PX


# ---------------------------------------------------------------- lire un dégradé dans ses nœuds
def ev(s, p, box):
    """Ce que vaut une prise de nœud au point p du calque (en unités)"""
    if not s.is_linked:
        v = s.default_value
        return tuple(v) if hasattr(v, "__len__") else v
    f = s.links[0].from_socket
    n = f.node
    a = lambda i: ev(n.inputs[i], p, box)
    if n.type == "TEX_COORD":
        if f.name == "Object":
            return (p[0], p[1], 0.0)
        return ((p[0] - box[0]) / max(box[2] - box[0], 1e-9), (p[1] - box[1]) / max(box[3] - box[1], 1e-9), 0.0)
    if n.type == "SEPXYZ":
        return a(0)["XYZ".index(f.name)]
    if n.type == "COMBXYZ":
        return a(0), a(1), a(2)
    if n.type == "VECT_MATH" and n.operation in ("DOT_PRODUCT", "LENGTH"):
        return sum(x * y for x, y in zip(a(0), a(1))) if n.operation == "DOT_PRODUCT" else math.hypot(*a(0))
    if n.type == "MATH" and n.operation in ("ADD", "SUBTRACT", "MULTIPLY", "DIVIDE"):
        x, y = a(0), a(1)
        return {"ADD": x + y, "SUBTRACT": x - y, "MULTIPLY": x * y, "DIVIDE": x / (y or 1e-9)}[n.operation]
    raise ValueError(n.type)


def plane(f):
    """f(p) = a·x + b·y + c en pixels du calque, Y vers le bas ; ValueError si f n'est pas droite"""
    c, x, y, z = f((0, 0)), f((1, 0)), f((0, 1)), f((1, 1))
    if abs(x + y - c - z) > 1e-3 * max(1.0, abs(z)):
        raise ValueError("pas droite")
    return (x - c) / PX, -(y - c) / PX, c


def read_ramp(n, box):
    """Le dégradé d'une matière (build2d.gradient, layers.make_gradient) → ce qu'il faut pour l'écrire. ValueError si on ne le reconnaît pas"""
    ramp, s = n.color_ramp, n.inputs[0]
    g = {"f": lambda t: (*(srgb(v) for v in ramp.evaluate(t)[:3]), ramp.evaluate(t)[3]), "spread": "pad", "focal": (0, 0), "inner": 0.0,
         "knots": [q for e in ramp.elements for q in ((e.position,) if ramp.interpolation != "CONSTANT" else (e.position - 1e-4, e.position))]}
    if ramp.interpolation == "CONSTANT":
        g["hard"] = True
    if not s.is_linked:
        raise ValueError("sans axe")
    up = lambda s: s.links[0].from_node if s.is_linked else None
    k = up(s)
    if k.type == "MATH" and k.operation in ("PINGPONG", "FRACT"):
        g["spread"] = "reflect" if k.operation == "PINGPONG" else "repeat"
        s = k.inputs[0]
        k = up(s)
    if k.type == "MATH" and k.operation == "DIVIDE":
        j = up(k.inputs[0])
        if j and j.type == "MATH" and j.operation == "SUBTRACT" and up(j.inputs[0]) and up(j.inputs[0]).type == "VECT_MATH":
            g["inner"], k = j.inputs[1].default_value, up(j.inputs[0])
        elif j and j.type == "MATH" and j.operation == "ADD":       # foyer décentré
            j = up(j.inputs[0])
            q = [up(up(j.inputs[i]).inputs[0]) for i in (0, 1)]
            g["focal"] = tuple(e.inputs[1].default_value for e in q)
            return {**g, "uv": [plane(lambda p, e=e: ev(e.inputs[0], p, box)) for e in q]}
    if k.type == "VECT_MATH" and k.operation == "LENGTH":
        return {**g, "uv": [plane(lambda p, i=i: ev(k.inputs[0], p, box)[i]) for i in (0, 1)]}
    return {**g, "axis": plane(lambda p: ev(s, p, box))}


# ---------------------------------------------------------------- une géométrie évaluée
class Piece:
    """Un maillage tel qu'il se dessine : points dans le repère du calque, faces, matières, et ce que portent ses copies"""

    def __init__(self, me, M, halo, tags):
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        self.co = co.reshape(-1, 3).astype(float) @ np.array(M.to_3x3()).T + np.array(M.translation)
        a, b = (np.empty(len(me.polygons), np.int32) for _ in range(2))
        me.polygons.foreach_get("loop_start", a)
        me.polygons.foreach_get("loop_total", b)
        v = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", v)
        self.faces = [v[i:i + k] for i, k in zip(a.tolist(), b.tolist())]
        m = np.zeros(len(a), np.int32)
        me.polygons.foreach_get("material_index", m)
        names = [q.name if q else None for q in me.materials] or [None]
        self.mat = [names[i] if i < len(names) else None for i in m.tolist()]
        self.halo, self.tags, self.at = halo and any(m and m.startswith("AK ") for m in names), tags, {}      # une forme masquée arrive aussi en copie, avec sa propre matière
        for k, size, key in (("ak_lettre", 1, "value"), ("ak_lcoul", 4, "color"), ("ak_gr", 1, "value")):
            q = me.attributes.get(k)
            if q and q.domain in ("POINT", "CORNER"):
                x = np.empty(len(q.data) * size, np.float32)
                q.data.foreach_get(key, x)
                self.at[k] = x.reshape(-1, size)
                if q.domain == "CORNER":                # un texte animé sous un cache : chaque point prend la valeur d'un de ses coins
                    self.at[k] = np.zeros((n, size), np.float32)
                    self.at[k][v] = x.reshape(-1, size)


def pieces(o, dg):
    out, x = [], o.evaluated_get(dg)
    # une matière tenue par le calque et non par son dessin : la géométrie garde le nom de celle du dessin
    swap = {o.data.materials[i].name: q.material.name for i, q in enumerate(o.material_slots) if q.link == "OBJECT" and q.material and i < len(o.data.materials) and o.data.materials[i]} if o.type != "EMPTY" else {}

    def read(g, M, halo, tags):
        if g.mesh is not None and len(g.mesh.polygons):
            out.append(Piece(g.mesh, M, halo, tags))
        p = g.instances_pointcloud()
        if p is None or not len(p.points):
            return
        n, refs, A = len(p.points), g.instance_references(), p.attributes
        i, t = np.empty(n, np.int32), np.empty(n * 16, np.float32)
        A[".reference_index"].data.foreach_get("value", i)
        A["instance_transform"].data.foreach_get("value", t)
        more = {}
        for q in A:
            if q.data_type in ("FLOAT", "BOOLEAN") and q.name.startswith("ak_"):
                more[q.name] = [d.value for d in q.data]
        for k in range(n):
            r, m = refs[i[k]], M @ Matrix(t[k * 16:k * 16 + 16].reshape(4, 4).tolist()).transposed()
            tag = {**tags, **{q: v[k] for q, v in more.items()}}
            h = halo or bool(tag.get("ak_halo"))
            if hasattr(r, "instances_pointcloud"):
                read(r, m, h, tag)
            elif isinstance(r, bpy.types.Object) and r.type == "MESH" and r.data:
                out.append(Piece(r.data, m @ r.matrix_world, h, tag))
    read(x.evaluated_geometry(), Matrix(), False, {})
    if swap:
        for p in out:
            p.mat = [swap.get(m, m) for m in p.mat]
    return out
