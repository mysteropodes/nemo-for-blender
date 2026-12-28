"""Intervalles automatiques, comme dans Nemo : entre deux dessins clés, les intermédiaires se calculent, et se refont tout seuls
dès qu'on retouche, déplace ou remplace un des deux. Dessiner sur un intermédiaire en fait un dessin clé.
Les réglages sont rangés dans les traits du dessin de départ : ils suivent donc la case qu'on déplace, copie ou annule."""
import time
import zlib
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
from . import anim2d, bow, bucket, couleur, inbetween, jumeaux, kease_appel, liens, ties
from .anim2d import blank, copy_key, holder, keys
from .flow import FLOW, is_flow
from .gfx import Pen, text, width
from .reperes import T, gesture, in_comp
from .style import rgb
from .tween_coupe import ease_of, promote, share
from .tween_lu import OWN, SOFT, at, get, put, read, spans, write

EASES = (("FLOW", "Enchaîné", FLOW), ("SOFT", "Doux", SOFT), ("LINEAR", "Régulier", (0, 0, 1, 1)), ("OUT", "Part doucement", (.7, 0, .84, 1)), ("IN", "Arrive doucement", (.16, 0, .3, 1)), ("HARD", "Très marqué", (.87, 0, .13, 1)), ("OVER", "Dépasse puis revient", (.34, 0, .5, 1.45)))
SEEN = {"position", "radius", "opacity", "fill_opacity", "vertex_color", "fill_color", "material_index", "cyclic", "handle_left", "handle_right", "curve_type", "pot_couleur2", "pot_debut", "pot_fin"}


def crc(dr, seed=0):
    """Empreinte d'un dessin : change dès qu'un trait bouge, pas quand on le sélectionne"""
    src = anim2d.pack(dr)
    if not src or not src["sizes"]:
        return seed
    seed = zlib.crc32(np.asarray(src["sizes"], np.int32).tobytes(), seed)
    for name, _k, _d, v in sorted(src["attrs"], key=lambda q: q[0]):
        if name in SEEN and (name == "position" or v.any()) and not ("opacity" in name and (v == 1).all()):
            seed = zlib.crc32(np.ascontiguousarray(v).tobytes(), zlib.crc32(name.encode(), seed))
        elif name in (*ties.MARKS, *bow.NAMES) and v.any():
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


def compute(o, k, e, q, mid=None, ready=None):
    anim2d.drop(o, mid if mid is not None else next((m for a, _b, m in spans(o)[0] if a == k), []))
    held = {}
    done = inbetween.fill(o, k, e, max(1, q["step"]), ease_of(q), q["arc"], seal, around(o, k, e) if is_flow(q) else None, crc, ready, held)
    bucket.intervals(bpy.context, o, k, [f for f, v in anim2d.keys(o).items() if v == "TWEEN" and k < f < e], seal, held)
    q["sig"] = mark(o, k, e, q)
    write(o, k, q)
    jumeaux.align(o)
    anim2d.touch(o)
    return done


def apply(L, new, ready=None):
    """Donne ces réglages à plusieurs intervalles [(calque, clé, clé suivante)] et recalcule. ready : {(calque, clé): paires déjà cherchées}"""
    told = {}
    for o, k, e in L:                                   # un jumeau se règle chez celui qu'il suit
        a, b, back = jumeaux.lead(o, k, e)
        told.setdefault((o.name, a), (o, a, b, jumeaux.flipped(new) if back else new))
    L = [q[:3] for q in told.values()]
    chain = {o for o, _k, _e in L if any(is_flow({"step": 1, "curve": (0,), **q}) for q in (new, *(read(o, a) for a, _e, _m in spans(o)[0])))} if L else ()
    for o, k, _e in L:                                  # d'abord les réglages : un intervalle enchaîné regarde ses voisins
        q = read(o, k)
        write(o, k, {**q, **told[o.name, k][3], "live": q["live"] or not q["step"], "step": max(1, q["step"]), "sig": 0})
    for o, k, e in L:
        if e - k > 1:
            compute(o, k, e, read(o, k), ready=(ready or {}).get((o.name, k)))
    for o in chain:
        check(o)


def check(o):
    """Refait les intervalles directs qui ne correspondent plus à leurs deux dessins → combien"""
    n = jumeaux.align(o)
    L, ks = spans(o)
    if not any(v == "TWEEN" for v in ks.values()) and not any(read(o, k)["live"] for k, _e, _m in L):
        return n
    ties_ = {k for k, r in liens.notes(o.data).items() if r.get("suit")}          # leurs intermédiaires sont ceux d'un autre
    hand = [(f, k) for k, _e, mid in L if mid and k not in ties_ and read(o, k)["live"] for f in mid if any(touched(dr) for dr in at(o, f))]
    for k, e, mid in L if hand else ():
        F = [f for f, a in hand if a == k]
        if F:
            share(o, k, e, F)
    for f, k in hand:
        promote(o, f, k)
    if hand:
        n += jumeaux.align(o)
        L, ks = spans(o)
        ties_ = {k for k, r in liens.notes(o.data).items() if r.get("suit")}
    for k, e, mid in L:
        if k in ties_:
            continue
        q = read(o, k)
        old = [f for f in mid if any((v := get(dr, OWN)) is not None and v.any() for dr in at(o, f))]
        if q["live"] and e is not None and ks[e] == "FULL" and e - k > 1:
            if q["sig"] != mark(o, k, e, q) or not mid and e - k > max(1, q["step"]):      # un pas plus long que l'intervalle n'y pose rien
                compute(o, k, e, q, mid)
                n += 1
        elif old and (q["live"] or not q["step"]):      # la clé d'arrivée ou de départ a disparu : ses intermédiaires aussi
            anim2d.drop(o, old)
            jumeaux.align(o)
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
                some, more = couleur.check(bpy.context, o)
                _cost[0] = time.time() - t0 if k else _cost[0]
                n += k + some
                if more:                                # longue suite à colorier : le reste au prochain tour
                    _todo.add(o.name)
            except (ValueError, IndexError, RuntimeError) as err:
                print("Nemo Kit, intervalles :", err)
    if n:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                a.tag_redraw()
    return .02 if _todo else None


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
        k, e, back = jumeaux.lead(o, k, e)
        q = jumeaux.flipped(q) if back else q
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
            err = kease_appel.press()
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
    from . import cases
    out = []
    if cases.span is not None:
        a, b = cases.range_of(context)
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
        k, e, back = jumeaux.lead(o, k, e)
        compute(o, k, e, jumeaux.flipped(q) if back else q)


# ---------------------------------------------------------------- choisir les paires à la main


def seg(x, y, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / max(dx * dx + dy * dy, 1e-9)))
    return ((x - a[0] - dx * t) ** 2 + (y - a[1] - dy * t) ** 2) ** .5


def cut_in(o, f):
    """Coupe l'image tenue en f : le dessin y devient une image clé. Vrai si c'était à faire"""
    ks = keys(o)
    if ks.get(f) == "TWEEN":                            # un intermédiaire devient un dessin clé
        promote(o, f)
        return True
    if f in ks:
        return False
    k = holder(ks, f)
    blank(o, f) if k is None else copy_key(o, k, f)
    for lay in o.data.layers:
        for q in lay.frames:
            if q.frame_number == f:
                q.keyframe_type = "KEYFRAME"
    return True


classes = (AK_OT_ease2d,)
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
