"""Mode Animation 2D, comme dans Nemo : la même compo et les mêmes calques, mais une timeline de cases pour dessiner image par image.
Ici : ce que font les touches F5, F6, F7… et le passage d'un mode à l'autre. La grille est dans cells.py."""
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty
from . import paint
from .units import T, in_comp

FAR = 1_000_000                                        # rangement provisoire pendant un déplacement
FIELD = {"FLOAT": ("value", 1, np.float32), "INT": ("value", 1, np.int32), "INT8": ("value", 1, np.int32), "BOOLEAN": ("value", 1, bool), "FLOAT_VECTOR": ("vector", 3, np.float32),
         "FLOAT2": ("vector", 2, np.float32), "FLOAT_COLOR": ("color", 4, np.float32), "BYTE_COLOR": ("color", 4, np.float32), "QUATERNION": ("value", 4, np.float32)}


def drawn(o):
    """Est-ce un calque de dessin ?"""
    return o is not None and o.type == "GREASEPENCIL"


def busy(f):
    return f.drawing is not None and len(f.drawing.strokes) > 0


def keys(o):
    """{image: "FULL", "EMPTY" ou "TWEEN"} des images clés du calque"""
    out = {}
    for lay in o.data.layers:
        for f in lay.frames:
            n = f.frame_number
            k = "TWEEN" if f.keyframe_type == "BREAKDOWN" else "FULL" if busy(f) else "EMPTY"
            if out.get(n, "EMPTY") == "EMPTY":
                out[n] = k
    return dict(sorted(out.items()))


def holder(ks, f):
    """L'image clé affichée à l'image f"""
    return max((k for k in ks if k <= f), default=None)


def after(ks, f):
    return min((k for k in ks if k > f), default=None)


def remap(o, move):
    """Déplace des images clés {ancienne: nouvelle}, toutes ensemble ; celles qui sont à l'arrivée sont remplacées"""
    from . import drawings
    move = {a: b for a, b in move.items() if a != b}
    for lay in o.data.layers:
        have = {f.frame_number for f in lay.frames}
        mine = {a: b for a, b in move.items() if a in have}
        for b in set(mine.values()) & (have - set(mine)):
            lay.frames.remove(b)
        for a in mine:
            lay.frames.move(a, a + FAR)
        for a, b in mine.items():
            lay.frames.move(a + FAR, b)
    drawings.follow(o, move)
    touch(o)


def shift(o, start, d):
    remap(o, {k: k + d for k in keys(o) if k >= start})


def drop(o, frames):
    from . import drawings
    for lay in o.data.layers:
        have = {f.frame_number for f in lay.frames}
        for f in frames:
            if f in have:
                lay.frames.remove(f)
    drawings.follow(o, {}, frames)
    touch(o)


def touch(o):
    o.data.update_tag()
    o.update_tag()


def copy_key(o, a, b):
    """Copie le dessin de l'image clé a en b"""
    for lay in o.data.layers:
        have = {f.frame_number for f in lay.frames}
        if a in have:
            if b in have:
                lay.frames.remove(b)
            lay.frames.copy(a, b)
    touch(o)


def blank(o, f):
    for lay in o.data.layers:
        if f in {q.frame_number for q in lay.frames}:
            lay.frames.remove(f)
        lay.frames.new(f)
    touch(o)


def cut_in(o, f):
    """Coupe l'image tenue en f : le dessin y devient une image clé. Vrai si c'était à faire"""
    ks = keys(o)
    if ks.get(f) == "TWEEN":                            # un intermédiaire devient un dessin clé
        from . import tween
        tween.promote(o, f)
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


# ---------------------------------------------------------------- presse-papiers, d'un calque à l'autre
def pack(dr):
    if dr is None:
        return None
    out = {"sizes": [len(s.points) for s in dr.strokes], "attrs": []}
    for a in dr.attributes:
        if a.data_type in FIELD and len(a.data):
            name, n, kind = FIELD[a.data_type]
            v = np.empty(len(a.data) * n, kind)
            a.data.foreach_get(name, v)
            out["attrs"].append((a.name, a.data_type, a.domain, v))
    return out


def unpack(dr, src):
    if not src or not src["sizes"]:
        return
    dr.add_strokes(src["sizes"])
    for name, kind, domain, v in src["attrs"]:
        if name == "curve_type":
            for t, word in enumerate(("CATMULL_ROM", "POLY", "BEZIER", "NURBS")):
                i = [int(q) for q in np.flatnonzero(v == t)]
                if i:
                    dr.set_types(type=word, indices=i)
            continue
        a = dr.attributes.get(name) or dr.attributes.new(name, kind, domain)
        if len(a.data) * FIELD[kind][1] == len(v):
            a.data.foreach_set(FIELD[kind][0], v)
    dr.tag_positions_changed()


# ---------------------------------------------------------------- calques et mode
def drawings(context):
    return [o for o in T().layers(context) if drawn(o)]


def targets(context):
    """Les calques de dessin choisis et non verrouillés"""
    return [o for o in drawings(context) if (o.select_get() or o == context.object) and not o.hide_select]


def pick(context, o, extend=False):
    """Choisit un calque sans quitter le pinceau en cours"""
    old, mode = context.object, context.mode
    if old == o and o.select_get():
        return
    if mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    if not extend:
        for q in context.view_layer.objects.selected:
            q.select_set(False)
    o.select_set(True)
    context.view_layer.objects.active = o
    if mode == "PAINT_GREASE_PENCIL" and drawn(o):
        bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL")


def view(context):
    for a in context.screen.areas:
        if a.type == "VIEW_3D":
            return a, next(r for r in a.regions if r.type == "WINDOW")
    return None, None


def sync():
    """Pelure d'oignon et affichage : seul le calque qu'on dessine est montré en traits bruts, les autres comme au rendu"""
    c = bpy.context
    w = c.window or c.window_manager.windows[0]
    s = w.scene
    if not in_comp(s):
        return
    act, play = w.view_layer.objects.active, w.screen.is_animation_playing
    from .outil_actif import current
    for o in s.objects:
        if not drawn(o) or not o.modifiers.get(paint.MOD):
            continue
        raw = o == act and not (o.mode != "OBJECT" and current(c) == "BUCKET") and (s.ak_2d and not play and (s.ak_onion or o.mode != "OBJECT"))
        if s.ak_2d or o.mode == "OBJECT":
            paint.bake_view(o, not raw)
        if not (o.modifiers[paint.MOD].node_group or o).name.startswith(paint.fx_geo.NAME.format(paint.GROUP)):
            paint.fresh(o)
        d = o.data
        want = {"onion_mode": "RELATIVE" if s.ak_onion_by == "DRAWING" else "ABSOLUTE", "ghost_before_range": s.ak_onion_in, "ghost_after_range": s.ak_onion_out,
                "onion_factor": s.ak_onion_opacity, "use_ghost_custom_colors": True, "use_onion_fade": True}
        for k, v in want.items():
            if getattr(d, k) != v and not (isinstance(v, float) and abs(getattr(d, k) - v) < 1e-5):
                setattr(d, k, v)
        if d.before_color[1] > .1 or d.after_color[0] > .1:
            d.before_color, d.after_color = (1, .07, .07), (.07, .27, 1)
        for lay in d.layers:
            if lay.use_onion_skinning != s.ak_onion:
                lay.use_onion_skinning = s.ak_onion
    for a in w.screen.areas:
        if a.type == "VIEW_3D":
            v = a.spaces.active.overlay
            if v.use_gpencil_onion_skin != (s.ak_2d and s.ak_onion):
                v.use_gpencil_onion_skin = s.ak_2d and s.ak_onion


_seen = None


def _watch(*_a):
    """Changer de calque ou de mode, ou lancer la lecture, change ce qui est montré en traits bruts"""
    global _seen
    from . import outil_actif
    c = bpy.context
    try:
        w = c.window or c.window_manager.windows[0]
        o = w.view_layer.objects.active
        now = w.scene.name, w.scene.ak_2d, o.name if o else "", o.mode if o else "", w.screen.is_animation_playing, bool(o) and o.mode == "PAINT_GREASE_PENCIL" and outil_actif.current(c) == "BUCKET"
    except (AttributeError, IndexError):
        return
    if now != _seen:
        _seen = now
        bpy.app.timers.register(sync, first_interval=0)


@bpy.app.handlers.persistent
def _hook(*a):
    _watch()


def zoom_cells(context, px):
    """Règle le zoom de la timeline : px pixels d'interface par image, 0 pour voir toute la compo"""
    t, s = T(), context.scene
    for a in context.screen.areas:
        if a.type != "DOPESHEET_EDITOR":
            continue
        r = next(q for q in a.regions if q.type == "WINDOW")
        with context.temp_override(area=a, region=r):
            span = lambda: (r.view2d.region_to_view(0, 0)[0], r.view2d.region_to_view(r.width, 0)[0])
            pad = t.px(28)
            want = r.width / t.px(px) if px else (s.frame_end + 1 - s.frame_start) * r.width / max(1, r.width - 2 * pad)
            for _ in range(8):                          # Blender n'applique qu'une partie du zoom demandé : on recommence jusqu'à y être
                x0, x1 = span()
                if abs(x1 - x0 - want) < want * .01:
                    break
                bpy.ops.view2d.zoom("EXEC_REGION_WIN", deltax=(x1 - x0 - want) / 2)
            left = s.frame_start - pad * want / r.width if not px or (s.frame_current - s.frame_start) < want * .8 else s.frame_current - want / 2
            x0, x1 = span()
            bpy.ops.view2d.pan("EXEC_REGION_WIN", deltax=round((left - x0) * r.width / (x1 - x0)))
        a.tag_redraw()


def _changed(self, context):
    sync()
    for a in context.screen.areas:
        a.tag_redraw()


@bpy.app.handlers.persistent
def _play(*a):
    bpy.app.timers.register(sync, first_interval=.02)      # l'état de lecture change juste après cet appel


PLAY = ("animation_playback_pre", "animation_playback_post")
HOOKS = ("depsgraph_update_post", "undo_post", "redo_post", "load_post")
PROPS = ("ak_2d", "ak_onion", "ak_onion_in", "ak_onion_out", "ak_onion_opacity", "ak_onion_by")


def register():
    Sc = bpy.types.Scene
    Sc.ak_2d = BoolProperty()
    Sc.ak_onion = BoolProperty(name="Pelure d'oignon", default=True, update=_changed)
    Sc.ak_onion_in = IntProperty(name="Avant", description="Combien d'images voir avant, en rouge", min=0, max=120, default=2, update=_changed)
    Sc.ak_onion_out = IntProperty(name="Après", description="Combien d'images voir après, en bleu", min=0, max=120, default=2, update=_changed)
    Sc.ak_onion_opacity = FloatProperty(name="Opacité", min=0, max=1, default=.5, subtype="FACTOR", update=_changed)
    Sc.ak_onion_by = EnumProperty(name="Compter en", items=[("FRAME", "Images", "Les dessins à moins de n images"), ("DRAWING", "Dessins", "Les n dessins d'avant et d'après, quelle que soit leur durée")], default="DRAWING", update=_changed)
    if not bpy.app.background:
        for h in HOOKS:
            getattr(bpy.app.handlers, h).append(_hook)
        for h in PLAY:
            getattr(bpy.app.handlers, h).append(_play)


def unregister():
    for h in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if _hook in q:
            q.remove(_hook)
    for h in PLAY:
        q = getattr(bpy.app.handlers, h)
        if _play in q:
            q.remove(_play)
    for n in PROPS:
        delattr(bpy.types.Scene, n)
