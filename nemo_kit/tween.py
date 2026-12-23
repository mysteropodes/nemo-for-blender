"""Intervalles automatiques, comme dans Nemo : entre deux dessins clés, les intermédiaires se calculent, et se refont tout seuls
dès qu'on retouche, déplace ou remplace un des deux. Dessiner sur un intermédiaire en fait un dessin clé.
Les réglages sont rangés dans les traits du dessin de départ : ils suivent donc la case qu'on déplace, copie ou annule."""
import json
import time
import zlib
from functools import lru_cache
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
from . import anim2d, bucket, inbetween, kease, units
from .flow import FLOW, is_flow
from .gfx import Pen, text, width
from .inbetween import LINK
from .style import rgb
from .units import T, gesture, in_comp

AUTO, CURVE, ARC, SIG, OWN, PTS = "ak_auto", "ak_curve", "ak_arc", "ak_sig", "ak_own", "ak_points"
BOOK = "ak_courbes"                                    # courbes à plusieurs points, rangées dans le dessin ; le trait n'en porte que le numéro
KIND = {PTS: "INT", AUTO: "INT", CURVE: "FLOAT_COLOR", ARC: "FLOAT", SIG: "INT", OWN: "INT", LINK: "INT"}
SOFT = (.65, 0.0, .35, 1.0)
EASES = (("FLOW", "Enchaîné", FLOW), ("SOFT", "Doux", SOFT), ("LINEAR", "Régulier", (0, 0, 1, 1)), ("OUT", "Part doucement", (.7, 0, .84, 1)), ("IN", "Arrive doucement", (.16, 0, .3, 1)), ("HARD", "Très marqué", (.87, 0, .13, 1)), ("OVER", "Dépasse puis revient", (.34, 0, .5, 1.45)))
SEEN = {"position", "radius", "opacity", "fill_opacity", "vertex_color", "fill_color", "material_index", "cyclic", "handle_left", "handle_right", "curve_type", "pot_couleur2", "pot_debut", "pot_fin"}


# ---------------------------------------------------------------- réglages d'un intervalle
def at(o, k):
    """Les dessins du calque à l'image clé k, un par sous-calque"""
    return [f.drawing for lay in o.data.layers for f in lay.frames if f.frame_number == k and f.drawing]


def get(dr, name):
    a = dr.attributes.get(name)
    if a is None or not len(a.data) or a.domain != "CURVE":
        return None
    f, w, typ = anim2d.FIELD[a.data_type]
    v = np.empty(len(a.data) * w, typ)
    a.data.foreach_get(f, v)
    return v.reshape(-1, w)


def put(dr, name, v):
    n = len(dr.strokes)
    if not n:
        return
    a = dr.attributes.get(name) or dr.attributes.new(name, KIND[name], "CURVE")
    f, w, typ = anim2d.FIELD[KIND[name]]
    a.data.foreach_set(f, np.tile(np.asarray(v, typ).reshape(1, w), (n, 1)).ravel())


def read(o, k):
    """{pas (0 : pas d'intervalle), direct, courbe, arc, empreinte}"""
    out = {"step": 0, "live": False, "curve": SOFT, "arc": 0.0, "sig": 0, "pts": None}
    for dr in at(o, k):
        v = get(dr, AUTO)
        if v is None or not v.any():
            continue
        i = int(np.flatnonzero(v[:, 0])[0])             # un trait ajouté depuis n'a pas encore les réglages
        n = int(v[i, 0])
        c, a, s = get(dr, CURVE), get(dr, ARC), get(dr, SIG)
        out.update(step=abs(n), live=n > 0, curve=tuple(round(float(x), 4) for x in c[i]) if c is not None and c[i].any() else SOFT, arc=float(a[i, 0]) if a is not None else 0.0, sig=int(s[i, 0]) if s is not None else 0)
        n = get(dr, PTS)
        out["pts"] = book(o, int(n[i, 0])) if n is not None and n[i, 0] else None
        break
    return out


_shelf = lru_cache(16)(json.loads)                      # relu à chaque dessin de la timeline


def book(o, n):
    """La courbe numéro n ; un dessin collé d'un autre calque amène la sienne"""
    for d in [o.data, *bpy.data.grease_pencils]:
        P = _shelf(d.get(BOOK, "{}")).get(str(n))
        if P:
            return tuple(tuple(p) for p in P)
    return None


def shelve(o, P):
    if not P:
        return 0
    n = zlib.crc32(repr(P).encode()) & 0x7FFFFFFF or 1
    B = json.loads(o.data.get(BOOK, "{}"))
    if str(n) not in B:
        o.data[BOOK] = json.dumps({**B, str(n): P})
    return n


def write(o, k, q):
    n = shelve(o, q.get("pts"))
    for dr in at(o, k):
        if n or get(dr, PTS) is not None:
            put(dr, PTS, n)
        for name, v in ((AUTO, q["step"] if q["live"] else -q["step"]), (CURVE, q["curve"]), (ARC, q["arc"]), (SIG, q["sig"])):
            put(dr, name, v)


def crc(dr, seed=0):
    """Empreinte d'un dessin : change dès qu'un trait bouge, pas quand on le sélectionne"""
    src = anim2d.pack(dr)
    if not src or not src["sizes"]:
        return seed
    seed = zlib.crc32(np.asarray(src["sizes"], np.int32).tobytes(), seed)
    for name, _k, _d, v in sorted(src["attrs"], key=lambda q: q[0]):
        if name in SEEN and (name == "position" or v.any()) and not ("opacity" in name and (v == 1).all()):
            seed = zlib.crc32(np.ascontiguousarray(v).tobytes(), zlib.crc32(name.encode(), seed))
        elif name == LINK and v.any():
            seed = zlib.crc32(np.ascontiguousarray(v).tobytes(), seed)
    return seed


def around(o, k, e):
    """Pour un intervalle enchaîné : les dessins d'avant et d'après, si l'intervalle voisin est enchaîné lui aussi"""
    ks = anim2d.keys(o)
    real = [f for f, v in ks.items() if v != "TWEEN"]
    full = lambda *f: all(q is not None and ks[q] == "FULL" for q in f)
    p, n = max((f for f in real if f < k), default=None), next((f for f in real if f > e), None)
    a, b = read(o, p) if full(p) else None, read(o, e) if full(e, n) else None
    return (p, a["arc"]) if a and is_flow(a) else None, (n, b["arc"]) if b and is_flow(b) else None


def mark(o, k, e, q):
    near = around(o, k, e) if is_flow(q) else ()
    s = zlib.crc32(repr((e - k, q["step"], [round(float(x), 3) + 0.0 for x in (*q["curve"], q["arc"])], *([q["pts"]] if q.get("pts") else []), *([[r and (r[0] - k, round(r[1], 3)) for r in near]] if near else []))).encode())
    for f in (k, e, *(r[0] for r in near if r)):
        for dr in at(o, f):
            s = crc(dr, s)
    return s & 0x7FFFFFFF or 1


def seal(dr):
    put(dr, OWN, crc(dr) & 0x7FFFFFFF or 1)


def touched(dr):
    """Un intermédiaire calculé, puis retouché à la main"""
    v = get(dr, OWN)
    return v is not None and v.any() and int(v.max()) != (crc(dr) & 0x7FFFFFFF or 1)


def spans(o):
    """[(clé, clé suivante ou rien, [intermédiaires])]"""
    ks = anim2d.keys(o)
    real = [k for k, v in ks.items() if v != "TWEEN"]
    return [(k, e, [f for f, v in ks.items() if v == "TWEEN" and k < f and (e is None or f < e)]) for k, e in zip(real, real[1:] + [None])], ks


def ease_of(q):
    """La courbe de l'intervalle, telle que le calcul s'en sert : part du temps → part du chemin"""
    return inbetween.points_ease(q["pts"]) if q.get("pts") else inbetween.bezier_ease(q["curve"])


def compute(o, k, e, q, mid=None, ready=None):
    anim2d.drop(o, mid if mid is not None else next((m for a, _b, m in spans(o)[0] if a == k), []))
    held = {}
    done = inbetween.fill(o, k, e, max(1, q["step"]), ease_of(q), q["arc"], seal, around(o, k, e) if is_flow(q) else None, crc, ready, held)
    bucket.intervals(bpy.context, o, k, [f for f, v in anim2d.keys(o).items() if v == "TWEEN" and k < f < e], seal, held)
    q["sig"] = mark(o, k, e, q)
    write(o, k, q)
    anim2d.touch(o)
    return done


def apply(L, new, ready=None):
    """Donne ces réglages à plusieurs intervalles [(calque, clé, clé suivante)] et recalcule. ready : {(calque, clé): paires déjà cherchées}"""
    chain = {o for o, _k, _e in L if any(is_flow({"step": 1, "curve": (0,), **q}) for q in (new, *(read(o, a) for a, _e, _m in spans(o)[0])))} if L else ()
    for o, k, _e in L:                                  # d'abord les réglages : un intervalle enchaîné regarde ses voisins
        q = read(o, k)
        write(o, k, {**q, **new, "live": q["live"] or not q["step"], "step": max(1, q["step"]), "sig": 0})
    for o, k, e in L:
        if e - k > 1:
            compute(o, k, e, read(o, k), ready=(ready or {}).get((o.name, k)))
    for o in chain:
        check(o)


def promote(o, f, k=None):
    """Un intermédiaire devient un dessin clé ; il hérite des réglages de l'intervalle, coupé en deux"""
    if k is None:
        k = max((a for a, _e, mid in spans(o)[0] if f in mid), default=None)
    for lay in o.data.layers:
        for q in lay.frames:
            if q.frame_number == f:
                q.keyframe_type = "KEYFRAME"
                put(q.drawing, OWN, 0)
    if k is not None:
        q = read(o, k)
        q["sig"] = 0
        if q["step"]:
            write(o, f, q)
    anim2d.touch(o)


def check(o):
    """Refait les intervalles directs qui ne correspondent plus à leurs deux dessins → combien"""
    n = 0
    L, ks = spans(o)
    if not any(v == "TWEEN" for v in ks.values()) and not any(read(o, k)["live"] for k, _e, _m in L):
        return 0
    hand = [(f, k) for k, _e, mid in L if mid and read(o, k)["live"] for f in mid if any(touched(dr) for dr in at(o, f))]
    for f, k in hand:
        promote(o, f, k)
    if hand:
        L, ks = spans(o)
    for k, e, mid in L:
        q = read(o, k)
        old = [f for f in mid if any((v := get(dr, OWN)) is not None and v.any() for dr in at(o, f))]
        if q["live"] and e is not None and ks[e] == "FULL" and e - k > 1:
            if q["sig"] != mark(o, k, e, q) or not mid:
                compute(o, k, e, q, mid)
                n += 1
        elif old and (q["live"] or not q["step"]):      # la clé d'arrivée ou de départ a disparu : ses intermédiaires aussi
            anim2d.drop(o, old)
            n += 1
    return n


# ---------------------------------------------------------------- tout seul
_todo, _last, _cost = set(), [0.0], [0.0]           # calques à revoir, quand, et combien de temps a pris le dernier calcul


def soon(o, wait=.2):
    _todo.add(o.name)
    _last[0] = time.time() + max(wait, min(2.5, _cost[0]))  # dessin lourd : on attend une vraie pause
    if not bpy.app.timers.is_registered(_run):
        bpy.app.timers.register(_run, first_interval=wait)


def _busy():
    wm = bpy.context.window_manager
    return any(w.screen.is_animation_playing for w in wm.windows) or gesture("NEMO_KIT_OT_pairs")


def _run():
    left = _last[0] - time.time()
    if left > 0:
        return left
    if _busy():                                         # pendant un tracé ou la lecture, on attend
        return .25
    names = list(_todo)
    _todo.clear()
    n = 0
    for o in filter(None, map(bpy.data.objects.get, names)):
        if anim2d.drawn(o):
            try:
                t0 = time.time()
                k = check(o)
                _cost[0] = time.time() - t0 if k else _cost[0]
                n += k
            except (ValueError, IndexError, RuntimeError) as err:
                print("Nemo Kit, intervalles :", err)
    if n:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                a.tag_redraw()
    return None


@bpy.app.handlers.persistent
def _hook(scene, deps=None, *_a):
    if not in_comp(scene):
        return
    if deps is None or not hasattr(deps, "updates"):    # annuler, rétablir
        for o in scene.objects:
            if anim2d.drawn(o):
                soon(o)
        return
    if not deps.id_type_updated("GREASEPENCIL") and not deps.id_type_updated("OBJECT"):
        return
    data = {u.id.original for u in deps.updates if u.is_updated_geometry and isinstance(u.id, (bpy.types.GreasePencil, bpy.types.Object))}
    if data:
        for o in scene.objects:
            if anim2d.drawn(o) and (o in data or o.data in data):
                soon(o)


# ---------------------------------------------------------------- réglages à l'écran
def here(context):
    """(calque, clé de départ, clé d'arrivée) de l'intervalle sous la tête de lecture"""
    o = context.object
    if not anim2d.drawn(o):
        return None
    f = context.scene.frame_current
    L, ks = spans(o)
    k, e = next(((k, e) for k, e, _m in L if k <= f and (e is None or f < e)), (None, None))
    return (o, k, e) if e is not None and "EMPTY" not in (ks[k], ks[e]) else None


def _prop(kind, key, **kw):
    def read_it(self):
        h = here(bpy.context)
        q = read(h[0], h[1]) if h else {"step": 1, "live": False, "curve": SOFT, "arc": 0}
        return {"live": q["live"], "step": max(1, q["step"]), "arc": q["arc"] * 100, "out": max(0, q["curve"][0]) * 100, "in": (1 - q["curve"][2]) * 100 if q["curve"][2] >= 0 else 0}[key]

    def write_it(self, v):
        h = here(bpy.context)
        if not h:
            return
        o, k, e = h
        q = read(o, k)
        x1, y1, x2, y2 = SOFT if key in {"out", "in"} and is_flow(q) else q["curve"]
        q.update({"live": {"live": bool(v), "step": max(1, q["step"])}, "step": {"step": v, "live": q["live"] or not q["step"]}, "arc": {"arc": v / 100}, "out": {"curve": (v / 100, 0, x2, y2)}, "in": {"curve": (x1, y1, 1 - v / 100, 1)}}[key])
        q["step"] = max(1, q["step"])
        q["sig"] = 0
        if key in {"out", "in"}:
            q["pts"] = None
        write(o, k, q)
        if q["live"]:
            soon(o, .08)
        elif key != "live":
            compute(o, k, e, q)
    return kind(get=read_it, set=write_it, **kw)


def cut_curve(q):
    return "PTS" if q["pts"] else next((k for k, _n, c in EASES if all(abs(x - y) < .006 for x, y in zip(c, q["curve"]))), "")


class AK_OT_ease2d(bpy.types.Operator):
    "Rythme de l'intervalle"
    bl_idname = "nemo_kit.ease2d"
    bl_label = "Rythme de l'intervalle"
    bl_options = {"REGISTER", "UNDO"}
    kind: EnumProperty(items=[(k, n, "") for k, n, _c in EASES] + [("KEASE", "Courbe de Kease", "")])

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and here(context) is not None

    def execute(self, context):
        if self.kind == "KEASE":
            err = kease.press()
            if err:
                self.report({"INFO"}, err)
            return {"CANCELLED" if err else "FINISHED"}
        apply(chosen(context), {"curve": next(c for n, _t, c in EASES if n == self.kind), "pts": None})
        return {"FINISHED"}


# ---------------------------------------------------------------- Kease : chaque intervalle lui est présenté comme une courbe de 0 à 1
LENT = ".AK intervalles"
_lent = []                                              # [(calque, dessin de départ, dessin d'arrivée)], une par courbe prêtée


def chosen(context):
    """Les intervalles choisis dans la timeline, sinon celui où l'on est"""
    from . import cells
    out = []
    if cells.span is not None:
        a, b = cells.range_of(context)
        for o in anim2d.targets(context):
            L, ks = spans(o)
            out += [(o, k, e) for k, e, _m in L if e is not None and k <= b and e > a and "EMPTY" not in (ks[k], ks[e])]
    h = here(context)
    return out or ([h] if h else [])


def lend(context):
    """Des courbes ordinaires, dans une action cachée : Kease les lit et les règle comme les autres"""
    act = bpy.data.actions.get(LENT) or bpy.data.actions.new(LENT)
    if not act.layers:
        act.slots.new("OBJECT", "Intervalles")
        act.layers.new("Intervalles").strips.new(type="KEYFRAME")
    F = act.layers[0].strips[0].channelbag(act.slots[0], ensure=True).fcurves
    for fc in list(F):
        F.remove(fc)
    _lent[:] = chosen(context)
    out = []
    for n, (o, k, e) in enumerate(_lent):
        q = read(o, k)
        x1, y1, x2, y2 = SOFT if is_flow(q) else q["curve"]
        P = q["pts"] or ((0, 0, 0, 0, x1, y1, "BEZIER"), (1, 1, x2, y2, 1, 1, "BEZIER"))
        fc, d = F.new(f'["intervalle_{n}"]', index=0), e - k
        fc.keyframe_points.add(len(P))
        for i, p in enumerate(P):
            key = fc.keyframe_points[i]
            key.co, key.interpolation = (k + p[0] * d, p[1]), p[6]
            key.handle_left_type = key.handle_right_type = "FREE"
            key.handle_left, key.handle_right = (k + p[2] * d, p[3]), (k + p[4] * d, p[5])
            key.select_control_point = key.select_left_handle = key.select_right_handle = True
        fc.update()
        out.append(fc)
    return out


def take(context):
    """Kease a réglé les courbes prêtées : les intervalles les reprennent"""
    act = bpy.data.actions.get(LENT)
    for n, (o, k, e) in enumerate(_lent if act else ()):
        fc = next((c for c in act.layers[0].strips[0].channelbag(act.slots[0]).fcurves if c.data_path == f'["intervalle_{n}"]'), None)
        K = [p for p in fc.keyframe_points if k - .01 <= p.co.x <= e + .01] if fc else []
        if len(K) < 2 or abs(K[-1].co.y - K[0].co.y) < 1e-6:
            continue
        v0, dv, d = K[0].co.y, K[-1].co.y - K[0].co.y, e - k
        at_ = lambda c: (round((c.x - k) / d, 5), round((c.y - v0) / dv, 5))
        P = tuple((*at_(p.co), *at_(p.handle_left), *at_(p.handle_right), p.interpolation) for p in K)
        q = read(o, k)
        if len(P) == 2 and P[0][6] == "BEZIER":
            q.update(curve=(*P[0][4:6], *P[1][2:4]), pts=None)
        elif len(P) == 2 and P[0][6] == "LINEAR":
            q.update(curve=(0, 0, 1, 1), pts=None)
        else:
            q["pts"] = P
        q.update(live=q["live"] or not q["step"], step=max(1, q["step"]))
        compute(o, k, e, q)


def card(l, context):
    """Le contenu du volet « Intervalle »"""
    s, h = context.scene, here(context)
    if not h:
        c = l.column(align=True)
        c.enabled = False
        c.label(text="Se placer entre deux dessins")
        c.label(text="du calque choisi.")
        return
    o, k, e = h
    q = read(o, k)
    l.label(text=f"De l'image {k - s.frame_start} à l'image {e - s.frame_start}" if s.ak_frames else f"Images {k} à {e}")
    r = l.row(align=True)
    r.operator("nemo_kit.frames", text="Refaire" if q["step"] else "Calculer (T)", icon="FILE_REFRESH").do = "TWEEN"
    r.operator("nemo_kit.frames", text="", icon="TRASH").do = "UNTWEEN"
    c = l.column()
    c.active = q["step"] > 0
    c.prop(s, "ak_iv_live")
    c.prop(s, "ak_iv_step", text="Un dessin toutes les")
    now = cut_curve(q)
    g = c.grid_flow(columns=2, even_columns=True, align=True)
    for key, name, _c in EASES:
        g.operator("nemo_kit.ease2d", text=name, depress=key == now).kind = key
    if kease.there():
        c.operator("nemo_kit.ease2d", text="Appliquer la courbe de Kease", icon="CHECKMARK" if now == "PTS" else "NONE").kind = "KEASE"
    if now == "PTS":
        c.label(text="Courbe à plusieurs points")
    g = c.column(align=True)
    g.prop(s, "ak_iv_out", slider=True)
    g.prop(s, "ak_iv_in", slider=True)
    c.prop(s, "ak_iv_arc", slider=True)
    c.operator("nemo_kit.pairs", icon="LINKED")


class AK_PT_tween_pop(bpy.types.Panel):
    bl_label = "Intervalles"
    bl_space_type = "DOPESHEET_EDITOR"
    bl_region_type = "HEADER"
    bl_options = {"INSTANCED"}
    bl_ui_units_x = 13

    def draw(self, context):
        card(self.layout, context)


class _Tween:
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Propriétés"
    bl_label = "Intervalles"
    bl_order = 1

    @classmethod
    def poll(cls, context):
        from . import docking
        return (context.area.type == "VIEW_3D" or docking.here(cls, context)) and in_comp(context.scene) and context.scene.ak_2d and anim2d.drawn(context.object)

    def draw(self, context):
        card(self.layout, context)


AK_PT_tween = type("AK_PT_tween", (_Tween, bpy.types.Panel), {"bl_label": "Intervalles", "bl_idname": "AK_PT_tween"})
AK_PT_tween_3d = type("AK_PT_tween_3d", (_Tween, bpy.types.Panel), {"bl_label": "Intervalles", "bl_idname": "AK_PT_tween_3d", "bl_space_type": "VIEW_3D", "bl_category": units.SPACE})


# ---------------------------------------------------------------- choisir les paires à la main
HUES = ("FF6B8B", "4EA9FF", "59D38A", "E8B64C", "B98CFF", "4FD6D6", "FF9A5C", "C6E05A", "F58BD8", "8FB4FF")


class AK_OT_pairs(bpy.types.Operator):
    "Voir quel trait devient lequel, et corriger : cliquer un trait du départ, puis celui qu'il doit devenir"
    bl_idname = "nemo_kit.pairs"
    bl_label = "Paires de traits…"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and here(context) is not None

    def lines(self):
        """[(côté, trait dans son dessin, sous-calque, points à l'écran)]"""
        out = []
        for side, f in enumerate((self.k, self.e)):
            for n, lay in enumerate(self.o.data.layers):
                m = self.o.matrix_world @ lay.matrix_local
                for fr in lay.frames:
                    if fr.frame_number == f and fr.drawing:
                        for i, q in enumerate(inbetween.strokes(fr.drawing)):
                            P = inbetween.along(q, inbetween.spots(q, 32))
                            if q["loop"]:
                                P = np.concatenate([P, P[:1]])
                            S = [location_3d_to_region_2d(self.region, self.region.data, m @ Vector(p)) for p in P]
                            if all(S):
                                out.append((side, i, n, S))
        return out

    def read_pairs(self):
        self.pairs = {}
        for n, lay in enumerate(self.o.data.layers):
            fr = {f.frame_number: f.drawing for f in lay.frames}
            if fr.get(self.k) and fr.get(self.e):
                A, B = inbetween.strokes(fr[self.k]), inbetween.strokes(fr[self.e])
                for i, (j, *_r) in inbetween.pairs(A, B)[0].items():
                    self.pairs[n, i] = j

    def near(self, side, x, y):
        best = None
        for s, i, n, P in self.L:
            if s == side:
                d = min((seg(x, y, a, b) for a, b in zip(P, P[1:])), default=1e9)
                if best is None or d < best[0]:
                    best = d, (n, i)
        return best[1] if best and best[0] < T().px(16) else None

    def invoke(self, context, event):
        a, r = anim2d.view(context)
        if a is None:
            return {"CANCELLED"}
        self.area, self.region = a, r
        self.o, self.k, self.e = here(context)
        self.first, self.hot, self.at = None, None, context.scene.frame_current
        self.read_pairs()
        with context.temp_override(area=a, region=r):
            self.L = self.lines()
        self.h = bpy.types.SpaceView3D.draw_handler_add(self.draw_all, (), "WINDOW", "POST_PIXEL")
        context.window_manager.modal_handler_add(self)
        context.window.cursor_modal_set("CROSSHAIR")
        a.tag_redraw()
        return {"RUNNING_MODAL"}

    def color(self, side, key):
        n, i = key
        if side == 1:
            i = next((a for (m, a), b in self.pairs.items() if m == n and b == i), None)
        return None if i is None or (n, i) not in self.pairs else HUES[(i + n * 3) % len(HUES)]

    def draw_all(self):
        if bpy.context.region != self.region:
            return
        p, u = Pen(), T().px
        p.rect(0, 0, self.region.width, self.region.height, rgb("131215", .55))
        mids = {(s, n, i): P[len(P) // 2] for s, i, n, P in self.L}
        for side in (0, 1):
            for s, i, n, P in self.L:
                if s != side:
                    continue
                c = self.color(s, (n, i))
                lit = (s, (n, i)) == self.hot or s == 0 and (n, i) == self.first
                p.line([tuple(q) for q in P], rgb(c or "8F8E90", (1 if lit else .95 if s == 0 else .55)), u(5 if lit else 3 if s == 0 else 2))
        for (n, i), j in self.pairs.items():
            a, b = mids.get((0, n, i)), mids.get((1, n, j))
            if a and b:
                c = HUES[(i + n * 3) % len(HUES)]
                p.line([tuple(a), tuple(b)], rgb(c, .5), u(1.2))
                p.dot(*a, u(3.5), rgb(c))
                p.dot(*b, u(3.5), rgb("131215"), rgb(c), u(1.5))
        if self.first:
            a = mids.get((0, *self.first))
            if a:
                p.line([tuple(a), self.mouse], rgb("FFFFFF", .9), u(1.5))
        p.flush()
        say = "Cliquer le trait d'arrivée, ou à côté pour le laisser seul" if self.first else "Trait plein : départ. Trait fin : arrivée. Cliquer un trait de départ pour changer sa paire. Entrée pour finir"
        mx, my = self.region.width / 2, self.region.height - u(26)
        w = width(say, u(12)) / 2 + u(12)
        p.rect(mx - w, my - u(12), mx + w, my + u(12), rgb("17161A", .95), u(6))
        p.flush()
        text(mx, my - u(4), say, u(12), rgb("ECEAE7"), center=True)

    def modal(self, context, event):
        x, y = event.mouse_x - self.region.x, event.mouse_y - self.region.y
        self.mouse = x, y
        inside = 0 <= x < self.region.width and 0 <= y < self.region.height
        if event.type in {"MIDDLEMOUSE", "WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN", "TRACKPADZOOM"}:
            return {"RUNNING_MODAL"}
        if event.type == "MOUSEMOVE":
            side = 1 if self.first else 0
            k = self.near(side, x, y) if inside else None
            self.hot = (side, k) if k else None
            self.area.tag_redraw()
        elif event.type == "LEFTMOUSE" and event.value == "PRESS" and inside:
            if self.first is None:
                self.first = self.near(0, x, y)
            else:
                self.link(self.first, self.near(1, x, y))
                self.first = self.hot = None
            self.area.tag_redraw()
        elif event.type in {"RET", "NUMPAD_ENTER", "SPACE", "ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            if self.first:
                self.first = None
                self.area.tag_redraw()
                return {"RUNNING_MODAL"}
            bpy.types.SpaceView3D.draw_handler_remove(self.h, "WINDOW")
            context.window.cursor_modal_restore()
            self.area.tag_redraw()
            q = read(self.o, self.k)
            q.update(step=max(1, q["step"]), live=q["live"] or not q["step"])
            compute(self.o, self.k, self.e, q)
            context.scene.frame_set(self.at)
            return {"FINISHED"}
        return {"RUNNING_MODAL"}

    def link(self, a, b):
        tie(self.o, self.k, self.e, a, b if b and b[0] == a[0] else None)
        self.read_pairs()


def tie(o, k, e, a, b):
    """Impose que le trait a = (sous-calque, rang) du départ devienne le trait b de l'arrivée, ou reste seul"""
    lay = o.data.layers[a[0]]
    fr = {f.frame_number: f.drawing for f in lay.frames}
    A, B = fr[k], fr[e]
    va, vb = (get(d, LINK) if get(d, LINK) is not None else np.zeros((len(d.strokes), 1), np.int32) for d in (A, B))
    old = va[a[1], 0]
    if old > 0:
        vb[vb == old] = 0
    if b is None:
        va[a[1]] = -1
    else:
        if vb[b[1], 0] > 0:
            va[va == vb[b[1], 0]] = 0
        n = int(max(va.max(), vb.max(), 0)) + 1
        va[a[1]] = vb[b[1]] = n
    for d, v in ((A, va), (B, vb)):
        q = d.attributes.get(LINK) or d.attributes.new(LINK, "INT", "CURVE")
        q.data.foreach_set("value", v.ravel().astype(np.int32))


def seg(x, y, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / max(dx * dx + dy * dy, 1e-9)))
    return ((x - a[0] - dx * t) ** 2 + (y - a[1] - dy * t) ** 2) ** .5


classes = (AK_OT_ease2d, AK_OT_pairs, AK_PT_tween_pop, AK_PT_tween, AK_PT_tween_3d)
HOOKS = ("depsgraph_update_post", "undo_post", "redo_post")
PROPS = ("ak_iv_live", "ak_iv_step", "ak_iv_out", "ak_iv_in", "ak_iv_arc")


def register():
    Sc = bpy.types.Scene
    Sc.ak_iv_live = _prop(BoolProperty, "live", name="Se refait tout seul", description="Recalcule dès qu'un des deux dessins change ou se déplace")
    Sc.ak_iv_step = _prop(IntProperty, "step", name="Images par dessin", description="1 : un dessin par image. 2 : un dessin toutes les deux images", min=1, max=12)
    Sc.ak_iv_out = _prop(FloatProperty, "out", name="Lent au départ", min=0, max=100, precision=0, subtype="PERCENTAGE")
    Sc.ak_iv_in = _prop(FloatProperty, "in", name="Lent à l'arrivée", min=0, max=100, precision=0, subtype="PERCENTAGE")
    Sc.ak_iv_arc = _prop(FloatProperty, "arc", name="Arc", description="Courbe la trajectoire des traits, d'un côté ou de l'autre", min=-100, max=100, precision=0, subtype="PERCENTAGE")
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        for h in HOOKS:
            getattr(bpy.app.handlers, h).append(_hook)


def unregister():
    for h in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if _hook in q:
            q.remove(_hook)
    if bpy.app.timers.is_registered(_run):
        bpy.app.timers.unregister(_run)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for n in PROPS:
        delattr(bpy.types.Scene, n)
