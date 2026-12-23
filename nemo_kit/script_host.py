"""Ce que les scripts d'After demandent, fait sur les compositions de Blender. Appelé par scripts.py, toujours dans le fil principal."""
import json
import math
import os
import bpy
from mathutils import Matrix, Vector
from . import anchor, exprs, folders, fx, mattes, multiparent, source_text, traj, units
from .comp import PX
from .fusion_modes import ORDER
from .langue import other
from .precomp import folder, is_ctl
from .units import OPA, ROT, T, from_ae, to_ae

SPOT = {"A": (anchor.PATH, None), "P": ("location", None), "S": ("scale", None), "R": (ROT, 2), "RX": (ROT, 0), "RY": (ROT, 1), "T": (OPA, None), "X": (exprs.TEXT, None)}
notes = []                                             # ce que le script a demandé et qui n'existe pas ici


def note(m):
    if m not in notes:
        notes.append(m)


# ---------------------------------------------------------------- repères
def scene(i=None):
    if i is None:
        return bpy.context.scene
    s = next((s for s in bpy.data.scenes if s.session_uid == i), None)
    if s is None:
        raise ValueError("Cette composition n'existe plus")
    return s


def layer(i):
    o = _known.get(i)
    try:
        if o and o.session_uid == i and o.users_scene:
            return o
    except ReferenceError:
        pass
    o = _known[i] = next((o for o in bpy.data.objects if o.session_uid == i), None)
    if o is None or not o.users_scene:
        raise ValueError("Object is invalid")          # le message d'After quand un calque a été supprimé
    return o


_known = {}


def home(o):
    s = bpy.context.scene
    return s if s in o.users_scene else o.users_scene[0]


def order(s):
    if s == bpy.context.scene:
        return [o for o in T().layers(bpy.context) if o.type != "CAMERA"]
    return [o for o in folders.ordered(s) if o.type != "CAMERA"]


def fps(s):
    return s.render.fps / s.render.fps_base


def t2f(s, t):
    f = t * fps(s) + s.frame_start
    return round(f) if abs(f - round(f)) < .02 else f


def f2t(s, f):
    return (f - s.frame_start) / fps(s)


def here(s):
    """Exécute dans la composition s, même si ce n'est pas celle qu'on voit"""
    if s == bpy.context.scene:
        return bpy.context.temp_override()
    return bpy.context.temp_override(scene=s, view_layer=s.view_layers[0], collection=s.collection)


# ---------------------------------------------------------------- propriétés
def spot(o, k):
    if k in SPOT:
        return SPOT[k]
    if k.startswith("fx"):                              # « fx3_rayon »
        return f'["{k}"]', None
    raise ValueError("Propriété inconnue : " + k)


def idx(o, k):
    p, i = spot(o, k)
    if i is not None:
        return [i]
    if p == "location" or p == "scale":
        return [0, 1, 2]
    if p in (OPA, exprs.TEXT):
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
    if k == "A" and not anchor.on(o):
        return space(o)
    return give(o, k, (exprs.raw if own else exprs.post)(o, spot(o, k)[0], f))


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
        if t is None and not anchor.on(o):
            return set_anchor(o, v)
        anchor.ensure(o)
    if p == "scale":
        o.ak_scale_free = True
    if p == "location" and isinstance(v, list) and len(v) > 2 and not units.is_3d(o):
        v = v[:2]
    new = take(o, k, v)
    if t is None and frames(o, k):
        t = f2t(s, s.frame_current)                    # After pose alors une clé à l'instant affiché
    if t is not None:
        f, had = t2f(s, t), frames(o, k)
        for i, x in new.items():
            fresh = not any(abs(q.co.x - f) < .02 for c in curves(o, k) if i is None or c.array_index == i for q in c.keyframe_points)
            if fresh:
                r = exprs.rec(o, p)
                if r and p != "location":              # une propriété commandée : la clé garde la valeur d'avant l'expression
                    exprs._put(o, p, x if i is None else [new.get(j, w) for j, w in enumerate(exprs.base(o, p))])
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
    if exprs.on(o, p) and p != "location":
        for i, x in new.items():
            new[i] = exprs.nudge(o, p, i, x)
    z = fx.spec(o, p)
    if z:
        cur = o.path_resolve(p)
        fx.set_param(o, z[0], z[2], new[None] if None in new else [new.get(j, w) for j, w in enumerate(cur)])
    elif p == OPA:
        o["ak_opacite"] = max(0.0, min(100.0, new[None]))
    elif k == "A":
        o[anchor.KEY] = [new.get(j, w) for j, w in enumerate(o[anchor.KEY])]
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
    if k == "P" and not traj.on(o) and len(curves(o, k)) > 1:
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


# ---------------------------------------------------------------- calques
def space(o):
    """Point d'ancrage dans l'espace du calque : au milieu pour une image ou un solide, à zéro pour une forme ou un texte"""
    if "ak_ancre" in o:
        return list(o["ak_ancre"])
    if o.type == "MESH":
        x, y, _w, _h = exprs.rect(o)
        return [round(-x, 3), round(-y, 3), 0.0]
    return [0.0, 0.0, 0.0]


def shifted(o):
    """Du panneau, compté depuis le coin du calque, au repère des scripts"""
    return [a - b for a, b in zip(space(o), o[anchor.HOME])]


def set_anchor(o, v):
    if anchor.on(o):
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
        if not multiparent.push(c, d):
            c.matrix_parent_inverse = d @ c.matrix_parent_inverse
    o["ak_ancre"] = [*new, 0.0]
    bpy.context.view_layer.update()


def kind(o):
    if o.type == "LIGHT":
        return "LIGHT"
    return {"FONT": "TEXT", "CURVE": "SHAPE", "CAMERA": "CAMERA"}.get(o.type, "AV")


def read(o, n):
    s, t = home(o), T()
    if n in {"inPoint", "outPoint", "startTime"}:
        r = t.span_of(o, s)
        if n == "startTime" and "ak_start" in o:
            return f2t(s, o["ak_start"])
        return f2t(s, r[1] + 1 if n == "outPoint" else r[0])
    if n in {"width", "height"}:
        if kind(o) in {"TEXT", "SHAPE"}:                # comme dans After : la taille de la compo
            return getattr(s.render, "resolution_" + ("x" if n == "width" else "y"))
        return round(exprs.rect(o)[2 if n == "width" else 3], 2)
    if n == "index":
        L = order(s)
        return L.index(o) + 1 if o in L else 0
    if n == "blend":
        x = folder(o, s) if is_ctl(o) else o.active_material
        return x.ak_mode.replace("SILHOUETTE_ALPHA", "SILHOUETE_ALPHA") if x else "NORMAL"      # une faute de frappe d'After, que les scripts gardent
    if n == "matte":
        m = next((q for q in getattr(o, "ak_mattes", ()) if q.obj), None)
        return [m.obj.session_uid, m.mode, bool(m.invert)] if m else None
    if n == "zoom":
        return round(o.data.lens / o.data.sensor_width * s.render.resolution_x, 3)
    if n == "focus":
        return round(o.data.dof.focus_distance * PX, 3)
    if n == "color":
        from .layers import flat_color
        return [round(c, 5) for c in flat_color(o)[:3]]
    if n == "file":
        from .blending import image_node
        q = image_node(o)
        return bpy.path.abspath(q.image.filepath) if q and q.image else o.get("ak_son") or None
    return {"name": lambda: o.name, "selected": lambda: o.select_get() if s == bpy.context.scene else False, "locked": lambda: o.hide_select, "enabled": lambda: bool(o.ak_visible), "shy": lambda: bool(getattr(o, "ak_shy", False)),
            "threeDLayer": lambda: units.is_3d(o), "nullLayer": lambda: o.type == "EMPTY", "adjustmentLayer": lambda: bool(o.get("ak_adjust")), "label": lambda: int(o.get("ak_label", 0) or 0),
            "comment": lambda: o.get("ak_note", ""), "autoOrient": lambda: bool(getattr(o, "ak_orient", False)), "hasAudio": lambda: o.type == "SPEAKER" or bool(o.get("ak_son")), "hasVideo": lambda: o.type != "SPEAKER",
            "parent": lambda: getattr(multiparent.main(o), "session_uid", None), "comp": lambda: s.session_uid, "kind": lambda: kind(o), "solid": lambda: bool(o.type == "MESH" and not read(o, "file")),
            "stretch": lambda: 100.0 / (o.get("ak_vitesse", 1) or 1), "time": lambda: f2t(s, s.frame_current), "guideLayer": lambda: bool(o.ak_guide), "solo": lambda: False, "motionBlur": lambda: bool(o.ak_flou)}[n]()


def put(o, n, v):
    s, t = home(o), T()
    r = t.span_of(o, s)
    if n == "name":
        o.name = str(v)
    elif n == "selected":
        if not o.hide_select:
            o.select_set(bool(v))
            if v:
                bpy.context.view_layer.objects.active = o
    elif n == "locked":
        o.hide_select = bool(v)
    elif n == "enabled":
        o.ak_visible = bool(v)
    elif n == "inPoint":
        t.give_span(o, s)
        t.set_span(o, min(r[1], round(t2f(s, v))), r[1])
    elif n == "outPoint":
        v = num(v)
        t.give_span(o, s)
        t.set_span(o, r[0], max(r[0], round(t2f(s, v)) - 1))
    elif n == "startTime":
        v = num(v)
        t.give_span(o, s)
        t.move_span(o, round(t2f(s, v)) - round(t2f(s, read(o, "startTime"))), True)
    elif n == "threeDLayer":
        if bool(v) != units.is_3d(o):
            from .layers import set_3d
            set_3d(s, [o], bool(v))
    elif n == "shy":
        o.ak_shy = bool(v)
    elif n == "autoOrient":
        o.ak_orient = bool(v)
    elif n == "comment":
        o["ak_note"] = str(v)
    elif n == "blend":
        x, k = folder(o, s) if is_ctl(o) else o.active_material, str(v).replace("SILHOUETE", "SILHOUETTE")
        if x:
            if k in ORDER:
                x.ak_mode = k
            else:
                note(f"mode de fusion {v}")
    elif n == "color":
        paint(o, v)
    elif n == "zoom":
        o.data.lens = max(1.0, float(v) / s.render.resolution_x * o.data.sensor_width)
    elif n == "focus":
        o.data.dof.focus_distance = float(v) / PX
    elif n == "label":
        o["ak_label"] = int(v)
    elif n == "motionBlur":
        o.ak_flou = bool(v)
    elif n == "guideLayer":
        o.ak_guide = bool(v)
    elif n not in {"solo", "quality", "stretch"}:
        raise ValueError(f"« {n} » ne se change pas")
    else:
        note(n)


def paint(o, v):
    from .layers import color_source
    q = color_source(o)
    if q and q.type == "RGB":
        q.outputs[0].default_value = (*[float(x) for x in v[:3]], 1)


def only(o, fn):
    """Une commande qui travaille sur la sélection, pour ce seul calque"""
    vl = bpy.context.view_layer
    old, act = [q for q in vl.objects if q.select_get()], vl.objects.active
    for q in old:
        q.select_set(False)
    o.select_set(True)
    vl.objects.active = o
    fn()
    new = [q for q in vl.objects if q.select_get()]
    for q in vl.objects:
        if q.select_get():
            q.select_set(False)
    for q in old:
        try:
            q.select_set(True)
        except (ReferenceError, RuntimeError):
            pass
    try:
        vl.objects.active = act
    except ReferenceError:
        pass
    return new


def parent(o, p, jump=False):
    s = home(o)
    if o.parent == p:
        return
    if p is not None:
        if multiparent.reaches(p, o):
            raise ValueError("Un calque ne peut pas être son propre parent")
    f = s.frame_current
    if multiparent.on(o):
        multiparent.free(o)
    w = exprs.matrix(o, f)
    was = value(o, "P")
    o.parent = p
    if p:
        o.parent_type = "OBJECT"
        o.matrix_parent_inverse = Matrix() if jump else exprs.matrix(p, f).inverted_safe()
    elif not jump and not T().curves_of(o):
        z = o.delta_location.z
        o.matrix_basis = w @ Matrix.Translation(anchor.point(o))
        o.location.z -= z
    o["ak_js_pos"] = 0
    if jump:
        write(o, "P", was)
    del o["ak_js_pos"]
    bpy.context.view_layer.update()


def add(s, what, a):
    with here(s):
        if what == "CAMERA":
            bpy.ops.nemo_kit.camera()
        elif what == "COMP":
            from . import comp_layer
            src = scene(a["comp"])
            k = comp_layer.place(bpy.context, src)
            if k is None:
                raise ValueError(f"« {src.name} » ne se pose pas ici : elle se retrouverait dans elle-même")
            return k.session_uid
        elif what == "MEDIA":
            if bpy.ops.nemo_kit.place(path=a["path"]) != {"FINISHED"}:
                raise ValueError("Fichier illisible : " + a["path"])
        else:
            kw = {"color": [max(0.0, min(1.0, float(c))) for c in a["color"][:3]]} if a.get("color") else {}
            bpy.ops.nemo_kit.add_layer(kind="RECT" if what == "SHAPE" else what, **kw)
        o = s.view_layers[0].objects.active             # context.object resterait celui de la compo qu'on voit
        if what == "SOLID" and a.get("w"):
            w, h = exprs.rect(o)[2:]
            if w and h and (abs(w - a["w"]) > .5 or abs(h - a["h"]) > .5):
                o.data.transform(Matrix.Diagonal((a["w"] / w, a["h"] / h, 1, 1)))
                o.data.update()
                bpy.context.view_layer.update()
        if what == "SHAPE":
            o["ak_contenu"] = "[]"
            o.data.splines.clear()
            o["ak_trace"] = 0.0
        if what == "TEXT":
            o.data.body = a.get("text", "")
        if a.get("name"):
            o.name = a["name"]
        T().give_span(o, s)
    return o.session_uid


# ---------------------------------------------------------------- contenu des formes
def content(o):
    """Le contenu d'un calque de forme, comme After le montre : groupes, tracés, fond, contour"""
    if "ak_contenu" in o:
        return json.loads(o["ak_contenu"])
    from .pen import read as paths
    G = {"t": "group", "n": o.name, "c": [], "tr": {}}
    for i, q in enumerate(paths(o.data), 1):
        G["c"].append({"t": "path", "n": f"Tracé {i}", "v": shape_js(q)})
    st = next((i for i, k, _on in fx.stack(o) if k == "stroke"), None)
    if st:
        G["c"].append({"t": "stroke", "n": "Contour 1", "color": list(o[fx.prop(st, "couleur")])[:3], "w": o[fx.prop(st, "largeur")], "cap": 1 if o.get(fx.prop(st, "bout"), 0) > .5 else 2})
    G["c"].append({"t": "fill", "n": "Fond 1", "color": read(o, "color")})
    for i, k, _on in fx.stack(o):
        if k in fx.PATHS:
            G["c"].append({"t": "filtre", "n": fx.TITLES[k][0] + " 1", "m": fx.TITLES[k][-1], "i": i})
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
    from .pen import write as put_paths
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
    i = next((i for i, k, _on in fx.stack(o) if k == "stroke"), None)
    if st:
        if i is None:
            i = fx.add(bpy.context, o, "stroke")
        q = {q[0]: q for q in fx.FX["stroke"][3]}
        fx.set_param(o, i, q["couleur"], [*(st.get("color") or [1, 1, 1])[:3], 1])
        fx.set_param(o, i, q["largeur"], st.get("w", 2))
        fx.set_param(o, i, q["fond"], 100 if fill else 0)
        fx.set_param(o, i, q["bout"], 1 if st.get("cap", 1) == 1 else 0)
    elif i is not None:
        fx.drop(o, i)
        fx.save(o, [x for x in fx.stack(o) if x[0] != i])
    fx.rebuild(o)
    o["ak_contenu"] = json.dumps(C)
    o.update_tag()


def mask(o, v):
    """Un masque dessiné par un script : une forme posée en cache, comme avec la plume"""
    from .pen import new_layer, write as put_paths
    if o.type != "MESH":
        raise ValueError("Un masque se pose sur une image, une vidéo ou un solide")
    a = space(o)
    x = new_layer(bpy.context, o)
    x.data.fill_mode = "BOTH"
    P = []
    n = len(v["vertices"])
    for c, l, h in zip(v["vertices"], v.get("inTangents") or [[0, 0]] * n, v.get("outTangents") or [[0, 0]] * n):
        P.append([Vector(((c[0] + d[0] - a[0]) / PX, -(c[1] + d[1] - a[1]) / PX, 0)) for d in ((0, 0), l, h)] + [False])
    put_paths(x.data, [{"closed": True, "pts": P}])
    x.matrix_world = o.matrix_world
    del x["ak_roto"]
    err = mattes.give(bpy.context, o, x, "ALPHA", False)
    if err:
        raise ValueError(err)
    x.name = f"{o.name} – masque"
    fx.add(bpy.context, x, "mask")
    return x.session_uid


# ---------------------------------------------------------------- effets
def effects(o):
    return [[i, k, bool(on), fx.title(o, i, k), fx.TITLES.get(k, (fx.FX[k][0],))[-1], [[q[0], q[1], [*fx.WORDS.get((k, q[0]), ()), other(q[1])], q[2]] for q in fx.params(k, o, i) if q[2] not in {fx.S, fx.J}]] for i, k, on in fx.stack(o) if k in fx.FX]


def find_fx(name):
    n = name.lower().strip()
    for k, v in fx.FX.items():
        if n in {x.lower() for x in (v[0], *fx.spoken(k))}:
            return k
    return {"adbe box blur2": "blur", "fast blur": "blur", "adbe fast blur": "blur", "gaussian blur": "blur", "adbe gaussian blur": "blur", "adbe motion blur": "dblur", "adbe brightness & contrast 2": "bright", "adbe invert": "invert", "adbe tile": "tile",
            "adbe stroke": "stroke", "adbe ramp": "ramp", "gradient ramp": "ramp", "adbe wave warp": "wave", "adbe twirl": "twirl", "adbe bulge": "bulge", "adbe mosaic": "mosaic", "adbe echo": "echo", "adbe posterize time": "poster", "adbe corner pin": "pin",
            "adbe displacement map": "disp", "adbe easy levels2": "levels", "adbe pro levels2": "levels", "adbe curvescustom": "curves", "adbe noise": "grain", "adbe slider control": "slider"}.get(n) if n else None


# ---------------------------------------------------------------- les demandes
def host(op, *a):
    s0 = bpy.context.scene
    if op == "comps":
        return [s.session_uid for s in sorted(bpy.data.scenes, key=lambda s: s.name) if units.in_comp(s)]
    if op == "active":
        return s0.session_uid if units.in_comp(s0) else None
    if op == "medias":
        return [[i.session_uid, i.name, bpy.path.abspath(i.filepath), i.size[0], i.size[1], i.source == "MOVIE", i.frame_duration if i.source == "MOVIE" else 0] for i in bpy.data.images if i.filepath and i.source in {"FILE", "MOVIE", "SEQUENCE"} and i.type != "RENDER_RESULT"]
    if op == "newcomp":
        from . import comp
        n, w, h, dur, f = a
        s = bpy.data.scenes.new(n)
        comp.setup(s, int(w), int(h), max(1, round(f)), dur, (0, 0, 0), "2D")
        if hasattr(s, "ak_timeline"):
            s.ak_timeline = True
        return s.session_uid
    if op == "delcomp":
        s = scene(a[0])
        for o in list(s.objects):
            if len(o.users_scene) == 1:
                bpy.data.objects.remove(o)
        bpy.data.scenes.remove(s)
        return None
    if op == "open":
        if bpy.context.window:
            bpy.context.window.scene = scene(a[0])
        return None
    if op in {"cget", "cput", "layers", "select"}:
        s = scene(a[0])
        if op == "layers":
            return [o.session_uid for o in order(s)]
        if op == "select":
            for o in order(s):
                if o.select_get() != (o.session_uid in a[1]) and not o.hide_select:
                    o.select_set(o.session_uid in a[1])
            return None
        return comp_get(s, a[1]) if op == "cget" else comp_put(s, *a[1:])
    if op == "add":
        return add(scene(a[0]), a[1], a[2])
    if op == "precomp":
        s = scene(a[0])
        L = [o for o in (layer(i) for i in a[1])]
        c = folders.new(bpy.context, L, a[2] or "Précomp")
        from . import precomp
        k = precomp.ctl(c)
        if a[2] and a[2] not in bpy.data.collections:
            c.name = a[2]
        return k.session_uid if k else None
    if op == "menu":
        return menu(a[0])
    if op == "run":
        return run_menu(a[0])
    if op == "marks":
        return [[f2t(s0, m.frame), m.name] for m in sorted(s0.timeline_markers, key=lambda m: m.frame)]
    if op == "mark":
        f = round(t2f(s0, a[0]))
        m = next((m for m in s0.timeline_markers if m.frame == f), None) or s0.timeline_markers.new(a[1], frame=f)
        m.name = a[1]
        return None
    if op == "unmark":
        for m in [m for m in s0.timeline_markers if abs(f2t(s0, m.frame) - a[0]) < .5 / fps(s0)]:
            s0.timeline_markers.remove(m)
        return None
    if op == "effects":
        return [[v[0], fx.TITLES.get(k, (v[0],))[-1], v[1]] for k, v in fx.FX.items()]
    if op == "note":
        return note(a[0])
    o = layer(a[0])
    if op == "get":
        return read(o, a[1])
    if op == "put":
        return put(o, a[1], a[2])
    if op == "parent":
        return parent(o, layer(a[1]) if a[1] else None, a[2])
    if op == "move":
        s = home(o)
        up = folders.parents(folders.tree(s))
        x = layer(a[1]) if a[1] else None
        L = [q for q in order(s) if q != o]
        if x is None:
            if not L:
                return None
            x = L[0] if not a[2] else L[-1]
        folders.put(s, [o], up.get(x), x, bool(a[2]))
        T().renumber(bpy.context, folders.ordered(s)) if s == s0 else None
        return None
    if op == "dup":
        return only(o, lambda: bpy.ops.nemo_kit.duplicate())[0].session_uid
    if op == "del":
        _known.pop(a[0], None)
        from . import precomp
        if precomp.is_ctl(o):
            precomp.wipe(home(o), precomp.folder(o))
        else:
            multiparent.leave(home(o), o)
            for c in [c for c in o.children if "passages" not in c]:
                parent(c, None)
            bpy.data.objects.remove(o)
        return None
    if op == "rect":
        f = home(o).frame_current
        if o.type == "FONT" and o.data.body != "" and len(a) > 1:
            bpy.context.view_layer.update()
        x, y, w, h = exprs.rect(o)
        A = space(o)
        return {"left": x + A[0], "top": y + A[1], "width": w, "height": h} if f is not None else None
    if op == "mat":
        s = home(o)
        x, y = s.render.resolution_x / 2, s.render.resolution_y / 2
        A = space(o)
        m = Matrix(((PX, 0, 0, x), (0, -PX, 0, y), (0, 0, -PX, 0), (0, 0, 0, 1))) @ exprs.matrix(o, t2f(s, a[1])) @ Matrix.Diagonal((1 / PX, -1 / PX, -1 / PX, 1)) @ Matrix.Translation((-A[0], -A[1], 0))
        return [list(r) for r in (m.inverted_safe() if a[2] else m)[:3]]
    if op == "matte":
        if a[1] is None:
            return mattes.free(o) and None
        err = mattes.give(bpy.context, o, layer(a[1]), a[2], a[3])
        if err:
            raise ValueError(err)
        return None
    if op == "fx":
        return effects(o)
    if op == "addfx":
        k = find_fx(a[1])
        if k is None or not (k in fx.CONTROL or fx.fits(o, k)):
            raise ValueError(f"L'effet « {a[1]} » n'existe pas ici" if k is None else f"« {fx.FX[k][0]} » ne se pose pas sur ce calque")
        return fx.add(bpy.context, o, k)
    if op == "canfx":
        k = find_fx(a[1])
        return bool(k and (k in fx.CONTROL or fx.fits(o, k)))
    if op == "fxput":
        st = fx.stack(o)
        if a[2] == "name":
            return fx.rename(o, a[1], str(a[3]))
        if a[2] == "enabled":
            return fx.save(o, [[i, k, bool(a[3]) if i == a[1] else on] for i, k, on in st])
        if a[2] == "items":
            return fx.put_text(o, a[1], fx.FX["menu"][3][1], "\n".join(str(t).replace("\n", " ") for t in a[3]))
        if a[2] == "remove":
            fx.drop(o, a[1])
            return fx.save(o, [x for x in st if x[0] != a[1]])
        if a[2] == "move":
            x = next(x for x in st if x[0] == a[1])
            st.remove(x)
            st.insert(max(0, a[3] - 1), x)
            return fx.save(o, st)
    if op == "target":
        q = o.get(a[1])
        return read(q, "index") if isinstance(q, bpy.types.Object) else 0
    if op == "settarget":
        z = fx.spec(o, f'["{a[1]}"]')
        L = order(home(o))
        return fx.set_param(o, z[0], z[2], L[a[2] - 1] if 1 <= a[2] <= len(L) else None)
    if op == "pose":
        return pose(layer(a[0]), *a[1:])
    if op == "content":
        return content(o)
    if op == "setcontent":
        return draw_content(o, a[1])
    if op == "mask":
        return mask(o, a[1])
    if op == "font":
        d = o.data
        from .layers import flat_color
        return {"fontSize": d.size * PX, "font": d.font.name if d.font else "", "fillColor": [round(c, 5) for c in flat_color(o)[:3]], "tracking": (d.space_character - 1) * 1000, "leading": d.space_line * d.size * PX, "justification": d.align_x}
    if op == "setfont":
        d, n, v = o.data, a[1], a[2]
        if n == "fontSize":
            d.size = float(v) / PX
        elif n == "fillColor":
            paint(o, v)
        elif n == "tracking":
            d.space_character = 1 + float(v) / 1000
        elif n == "leading":
            d.space_line = float(v) / PX / d.size
        elif n == "justification":
            d.align_x = v
        elif n == "font":
            f = next((f for f in bpy.data.fonts if f.name == v), None)
            if f:
                d.font = f
            else:
                note(f"police {v}")
        return None
    return props(o, op, *a[1:])


def props(o, op, k, *a):
    s, (p, _i) = home(o), spot(o, k)
    if op == "val":
        return value(o, k, a[0], bool(a[1]) if len(a) > 1 else False)
    if op == "keys":
        return [f2t(s, f) for f in frames(o, k)]
    if op == "set":
        return write(o, k, a[0], a[1])
    if op == "setat":
        return write(o, k, a[1], f2t(s, key_of(o, k, a[0])))
    if op == "unkey":
        f = key_of(o, k, a[0])
        if len(frames(o, k)) == 1:
            v = value(o, k, f2t(s, f), True)
            source_text.clear(o) if k == "X" else [_wipe(o, c) for c in curves(o, k)]
            return write(o, k, v) if k != "X" else setattr(o.data, "body", v)
        for c in (curves(o, k) if k != "X" else T().curves_for(o, p)):
            for q in [q for q in c.keyframe_points if abs(q.co.x - f) < .02]:
                c.keyframe_points.remove(q)
            c.update()
        return None
    if op == "expr":
        r = exprs.rec(o, p)
        if r:
            return [r["t"], r["on"], r.get("err") or ""]
        from . import links
        t = links.notes(o).get(p) if hasattr(links, "notes") else None
        return [t["text"], True, ""] if t and t.get("text") else ["", True, ""]
    if op == "setexpr":
        if not str(a[0]).strip():
            return exprs.remove(o, p)
        err = exprs.put(o, p, str(a[0]).replace("\r\n", "\n").replace("\r", "\n"))
        if err:
            note(f"expression sur « {o.name} » : {err}")
        return None
    if op == "exprs":
        return exprs.switch(o, p, bool(a[0])) if exprs.rec(o, p) else None
    if op == "ease":
        return ease(o, k, *a)
    if op == "setease":
        return set_ease(o, k, *a) if k != "X" else None
    if op == "interp":
        return interp(o, k, *a)
    if op == "setinterp":
        return set_interp(o, k, *a) if k != "X" else None
    if op == "auto":
        return auto(o, k, a[0])
    if op == "tan":
        v = traj.tangents(o, key_of(o, k, a[0])) if traj.on(o) else (Vector((0, 0, 0)), Vector((0, 0, 0)))
        return [[q.x * PX, -q.y * PX, 0.0] for q in v]
    if op == "settan":
        f = key_of(o, k, a[0])
        traj.adopt(o)
        q = [Vector((v[0] / PX, -v[1] / PX, 0)) for v in a[1:3]]
        traj.set_tangents(o, f, *q)
        return traj.settle(o, True)
    if op == "smooth":
        traj.adopt(o)
        return traj.smooth(o, [key_of(o, k, a[0])]) and None
    if op == "rove":
        f = key_of(o, k, a[0])
        if len(a) == 1:
            return any(traj.roving(q) for _c, q in pts(o, k, f))
        traj.adopt(o)
        for _c, q in pts(o, k, f):
            traj.set_roving(q, a[1])
        traj.rove(o, traj.curves(o))
        return traj.settle(o, True)
    if op == "keysel":
        f = key_of(o, k, a[0])
        L = pts(o, k, f)
        if len(a) == 1:
            return any(q.select_control_point for _c, q in L)
        for _c, q in L:
            q.select_control_point = bool(a[1])
        return None
    if op == "selected":
        return any(q.select_control_point for c in (curves(o, k) if k != "X" else T().curves_for(o, p)) for q in c.keyframe_points)
    if op == "select":
        for c in curves(o, k):
            for q in c.keyframe_points:
                q.select_control_point = bool(a[0])
        return None
    if op == "revealed":
        return p in T().shown(o)
    raise ValueError("demande inconnue : " + op)


def _wipe(o, c):
    from .mouse import _drop
    if c.data_path in {x.data_path for x in T().curves_of(o)}:
        _drop(o, c.data_path)


def comp_get(s, n):
    r, f = s.render, fps(s)
    wa = (s.frame_preview_start, s.frame_preview_end) if s.use_preview_range else (s.frame_start, s.frame_end)
    if n == "bgColor":
        from .comp import get_background
        return list(get_background(s))[:3]
    return {"name": s.name, "width": r.resolution_x, "height": r.resolution_y, "frameRate": f, "frameDuration": 1 / f, "duration": (s.frame_end - s.frame_start + 1) / f, "time": f2t(s, s.frame_current_final), "workAreaStart": f2t(s, wa[0]),
            "workAreaDuration": (wa[1] - wa[0] + 1) / f, "motionBlur": r.use_motion_blur, "hideShyLayers": bool(getattr(s, "ak_shy_on", False)), "shutterAngle": round(r.motion_blur_shutter * 360)}[n]


def comp_put(s, n, v):
    r, f = s.render, fps(s)
    if n == "name":
        s.name = str(v)
    elif n in {"width", "height"}:
        setattr(r, "resolution_" + ("x" if n == "width" else "y"), int(v))
        from .comp import comp_camera, place_camera
        cam = comp_camera(s)
        place_camera(s, "3D" if cam and cam.data.type == "PERSP" else "2D")
    elif n == "time":
        s.frame_set(round(t2f(s, max(0, v))))
    elif n == "duration":
        s.frame_end = s.frame_start + max(1, round(v * f)) - 1
    elif n == "frameRate":
        from . import tc
        tc.apply(s, v)
    elif n in {"workAreaStart", "workAreaDuration"}:
        a, d = comp_get(s, "workAreaStart"), comp_get(s, "workAreaDuration")
        a, d = (v, d) if n == "workAreaStart" else (a, v)
        s.use_preview_range = True
        s.frame_preview_start, s.frame_preview_end = round(t2f(s, a)), round(t2f(s, a + d)) - 1
    elif n == "motionBlur":
        r.use_motion_blur = bool(v)
    elif n == "hideShyLayers":
        s.ak_shy_on = bool(v)
    elif n == "shutterAngle":
        r.motion_blur_shutter = v / 360
    elif n == "bgColor":
        from .comp import set_background
        set_background(s, [float(x) for x in v[:3]])


# ---------------------------------------------------------------- commandes de menu
IDS = {16: ("ed.undo", {}, 0), 18: ("nemo_kit.press", {"do": "CUT"}, 0), 19: ("nemo_kit.press", {"do": "COPY"}, 0), 20: ("nemo_kit.press", {"do": "PASTE"}, 0), 21: ("nemo_kit.erase", {}, 1),
       23: ("ALL", {}, 0), 2004: ("NONE", {}, 0), 2080: ("nemo_kit.duplicate", {}, 0)}


def menu(name):
    from .finder import CMDS
    n = name.lower().replace("...", "").replace("…", "").strip()
    for i, (a, b, *_r) in enumerate(CMDS):
        if n == a.lower().rstrip("… ") or n in [x.strip().lower() for x in b.split(",")]:
            return 900000 + i
    return {"copy": 19, "paste": 20, "cut": 18, "select all": 23, "deselect all": 2004, "duplicate": 2080, "undo": 16}.get(n, 0)


def run_menu(i):
    from .finder import CMDS
    if i >= 900000:
        _a, _b, op, args, tl = CMDS[i - 900000]
    elif i in IDS:
        op, args, tl = IDS[i]
    else:
        note(f"commande de menu nº {i}")
        return None
    if op in {"ALL", "NONE"}:
        for o in order(bpy.context.scene):
            if not o.hide_select:
                o.select_set(op == "ALL")
        return None
    m, n = op.split(".")
    try:
        getattr(getattr(bpy.ops, m), n)("EXEC_DEFAULT", **args)
    except (RuntimeError, TypeError) as e:
        note(str(e).strip().splitlines()[-1][:120])
    return None


def tidy():
    """Après le script : tout recalculer et redessiner"""
    s = bpy.context.scene
    for o in s.objects:
        if traj.on(o):
            traj.settle(o)
    if T():
        T().refresh_visibility(s)
    s.frame_set(s.frame_current)
    exprs.settle()
    if T():
        T().redraw()


def exists(path):
    return os.path.exists(path)
