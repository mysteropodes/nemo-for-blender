"""Les formes, les tracés et les masques, tels qu'un script d'After les lit et les écrit"""
import json
import math
import bpy
from mathutils import Matrix, Vector
from . import caches, fx, fx_pile, fx_table, masques, mattes
from .comp import PX
from .reperes import T
from .script_calques import read
from .script_reperes import f2t, home, note, paint, space, t2f


# ---------------------------------------------------------------- contenu des formes
def content(o):
    """Le contenu d'un calque de forme, comme After le montre : groupes, tracés, fond, contour"""
    if "ak_contenu" in o:
        return json.loads(o["ak_contenu"])
    from .pen_points import read as paths
    G = {"t": "group", "n": o.name, "c": [], "tr": {}}
    for i, q in enumerate(paths(o.data), 1):
        G["c"].append({"t": "path", "n": f"Tracé {i}", "v": shape_js(q)})
    st = next((i for i, k, _on in fx_pile.stack(o) if k == "stroke"), None)
    if st:
        G["c"].append({"t": "stroke", "n": "Contour 1", "color": list(o[fx_pile.prop(st, "couleur")])[:3], "w": o[fx_pile.prop(st, "largeur")], "cap": 1 if o.get(fx_pile.prop(st, "bout"), 0) > .5 else 2})
    G["c"].append({"t": "fill", "n": "Fond 1", "color": read(o, "color")})
    for i, k, _on in fx_pile.stack(o):
        if k in fx_table.PATHS:
            G["c"].append({"t": "filtre", "n": fx_table.TITLES[k][0] + " 1", "m": fx_table.TITLES[k][-1], "i": i})
    return [G]


def shape_js(q):
    V, A, B = [], [], []
    for co, hl, hr, _s in q["pts"]:
        V.append([co.x * PX, -co.y * PX])
        A.append([(hl.x - co.x) * PX, -(hl.y - co.y) * PX])
        B.append([(hr.x - co.x) * PX, -(hr.y - co.y) * PX])
    return {"vertices": V, "inTangents": A, "outTangents": B, "closed": q["closed"]}


def outline(it):
    """Un tracé, un rectangle, une ellipse ou une étoile → sommets et tangentes en pixels"""
    t = it["t"]
    if t == "path":
        v = it.get("v") or {"vertices": [], "closed": True}
        n = len(v["vertices"])
        return v["vertices"], v.get("inTangents") or [[0, 0]] * n, v.get("outTangents") or [[0, 0]] * n, v.get("closed", True)
    x, y = (it.get("pos") or [0, 0])[:2]
    if t == "star":
        n, R, r, a0, poly = int(it.get("points", 5)), it.get("outer", 100), it.get("inner", 50), it.get("rot", 0), it.get("poly")
        m = n if poly else 2 * n
        V = [[x + (R if poly or i % 2 == 0 else r) * math.sin(math.radians(a0) + 2 * math.pi * i / m), y - (R if poly or i % 2 == 0 else r) * math.cos(math.radians(a0) + 2 * math.pi * i / m)] for i in range(m)]
        return V, [[0, 0]] * m, [[0, 0]] * m, True
    w, h = [v / 2 for v in (it.get("size") or [100, 100])[:2]]
    K = .5522847498
    if t == "ellipse":
        V = [[x, y - h], [x + w, y], [x, y + h], [x - w, y]]
        O = [[w * K, 0], [0, h * K], [-w * K, 0], [0, -h * K]]
        return V, [[-a, -b] for a, b in O], O, True
    r = min(it.get("round", 0) or 0, abs(w), abs(h))
    if r <= .01:
        return [[x + w, y - h], [x + w, y + h], [x - w, y + h], [x - w, y - h]], [[0, 0]] * 4, [[0, 0]] * 4, True
    k, V, A, B = r * K, [], [], []
    for sx, sy, first in ((1, -1, 0), (1, 1, 1), (-1, 1, 0), (-1, -1, 1)):
        a, b = [x + sx * (w - r), y + sy * h], [x + sx * w, y + sy * (h - r)]
        ta, tb = [sx * k, 0], [0, sy * k]
        P = ((a, ta), (b, tb)) if first == 0 else ((b, tb), (a, ta))
        V += [P[0][0], P[1][0]]
        A += [[0, 0], P[1][1]]
        B += [P[0][1], [0, 0]]
    return V, A, B, True


def pose(o, do, *a):
    """Clés d'un tracé dessiné : elles valent pour tout le calque, comme avec la plume"""
    from . import trace
    s = home(o)
    fc = trace.curve(o)
    K = [k.co.x for k in fc.keyframe_points] if fc else []
    if do == "times":
        return [f2t(s, f) for f in K]
    if do == "read":                                    # la forme du tracé n° a[0] au temps a[1]
        sh = trace.at(o, t2f(s, a[1]))
        if sh is None or a[0] >= len(sh):
            return None
        c, *P = sh[a[0]]
        return shape_js({"closed": bool(c), "pts": [[Vector((*p[i:i + 2], 0)) for i in (1, 3, 5)] + [p[0]] for p in P]})
    if do == "key":
        trace.key(o, round(t2f(s, a[0]), 3))
    elif do == "unkey" and 0 < a[0] <= len(K):
        fc.keyframe_points.remove(fc.keyframe_points[a[0] - 1])
        if not fc.keyframe_points:
            for x in T().curves_of(o):
                if x == fc:
                    o.keyframe_delete(trace.PATH)
                    break
    now = trace.at(o, s.frame_current_final)
    if now is not None and do != "key":
        trace.put(o, now)
    return None


def draw_content(o, C):
    from .pen_points import write as put_paths
    out, look = [], {}

    def walk(L, m):
        for it in L:
            if it.get("off"):
                continue
            if it["t"] == "group":
                tr = it.get("tr", {})
                p, a, s, r = tr.get("pos") or [0, 0], tr.get("anchor") or [0, 0], tr.get("scale") or [100, 100], tr.get("rot") or 0
                q = Matrix.Translation((p[0], p[1], 0)) @ Matrix.Rotation(math.radians(r), 4, "Z") @ Matrix.Diagonal((s[0] / 100, s[1] / 100, 1, 1)) @ Matrix.Translation((-a[0], -a[1], 0))
                walk(it.get("c", []), m @ q)
            elif it["t"] in {"path", "rect", "ellipse", "star"}:
                V, A, B, closed = outline(it)
                if len(V) < 2:
                    continue
                P = []
                for v, a, b in zip(V, A, B):
                    c, l, h = (m @ Vector((*(x + y for x, y in zip(v, d)), 0)) for d in ((0, 0), a, b))
                    P.append([Vector((q.x / PX, -q.y / PX, 0)) for q in (c, l, h)] + [False])
                out.append({"closed": closed, "pts": P})
            elif it["t"] in {"fill", "stroke"}:
                look.setdefault(it["t"], it)
            elif it["t"] != "filtre":                   # Réduire les tracés et ses voisins sont des effets du calque
                note("forme : " + it["n"])
    walk(C, Matrix())
    put_paths(o.data, out)
    fill, st = look.get("fill"), look.get("stroke")
    o.data.fill_mode = "BOTH"
    if fill:
        paint(o, fill.get("color") or [1, 0, 0])
    i = next((i for i, k, _on in fx_pile.stack(o) if k == "stroke"), None)
    if st:
        if i is None:
            i = fx.add(bpy.context, o, "stroke")
        q = {q[0]: q for q in fx_table.FX["stroke"][3]}
        fx.set_param(o, i, q["couleur"], [*(st.get("color") or [1, 1, 1])[:3], 1])
        fx.set_param(o, i, q["largeur"], st.get("w", 2))
        fx.set_param(o, i, q["fond"], 100 if fill else 0)
        fx.set_param(o, i, q["bout"], 1 if st.get("cap", 1) == 1 else 0)
    elif i is not None:
        fx.drop(o, i)
        fx.save(o, [x for x in fx_pile.stack(o) if x[0] != i])
    fx.rebuild(o)
    o["ak_contenu"] = json.dumps(C)
    o.update_tag()


MASKS = {"NONE": "NONE", "SUBTRACT": "SUB", "INTERSECT": "INTER", "DARKEN": "INTER", "DIFFERENCE": "DIFF"}      # les autres s'ajoutent


def mask(o, v, mode="ADD", invert=False):
    """Un masque dessiné par un script : un de ceux du calque, comme avec la plume"""
    from .pen_points import new_layer, write as put_paths
    if not masques.able(o):
        raise ValueError("Un masque se pose sur une image, une vidéo, une forme, un texte ou un solide")
    a = space(o)
    x = new_layer(bpy.context, o)
    P = []
    n = len(v["vertices"])
    for c, l, h in zip(v["vertices"], v.get("inTangents") or [[0, 0]] * n, v.get("outTangents") or [[0, 0]] * n):
        P.append([Vector(((c[0] + d[0] - a[0]) / PX, -(c[1] + d[1] - a[1]) / PX, 0)) for d in ((0, 0), l, h)] + [False])
    put_paths(x.data, [{"closed": True, "pts": P}])
    x.matrix_world = o.matrix_world
    err = mattes.give(bpy.context, o, x, "ALPHA", bool(invert), MASKS.get(mode, "ADD"), True)
    if err:
        bpy.data.objects.remove(x)
        raise ValueError(err)
    return x.session_uid


def mask_mode(x, mode, invert):
    """Le mode d'un masque déjà posé"""
    q = next(q for _i, q in caches.drawn(caches.owner(x)) if q.obj == x)
    q.op, q.invert = MASKS.get(mode, "ADD"), bool(invert)
