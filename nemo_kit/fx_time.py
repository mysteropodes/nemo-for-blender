"""Effets de temps : écho et postérisation temporelle.
L'écho lit la trace du calque : un maillage caché, un point par image, qui porte la place du calque à cette image. Tout est natif, donc
le rendu marche sans Nemo Kit. La postérisation pose un palier sur toutes les courbes du calque."""
import bpy
from . import ancre, exprs, follow, fx_pile, parents_lus, parents_passages
from .courbes import lanes
from .reperes import ROT, T, in_comp

TRACE, STEP = "AK Trace · ", "ak_pas"
_sig, _busy = {}, [False]
TRACES = {}                                             # sorte d'effet → (mettre ses traces à jour, tout oublier), donné par l'effet lui-même


# ---------------------------------------------------------------- la trace
def holder(o, key="ak_passe", tag=TRACE):
    """L'objet caché qui garde la trace du calque ; un calque dupliqué reçoit le sien"""
    h = o.get(key)
    if h is not None and h.get("ak_de") != o.name:
        other = bpy.data.objects.get(h.get("ak_de", ""))
        if other is not None and other is not o and other.get(key) == h:
            h = None
        else:
            h["ak_de"] = o.name
    if h is None:
        h = bpy.data.objects.new(tag + o.name, bpy.data.meshes.new(tag + o.name))
        h["ak_de"], h["ak_interne"] = o.name, 1
        o[key] = h
        if key == "ak_passe":
            _sig.pop(o.name, None)
    return h


def sign(o, s):
    out = [s.frame_start, s.frame_end, s.render.fps, s.render.fps_base]
    for q in parents_lus.line(o)[:12]:
        out.append(repr([exprs._prop_sig(q, p) for p in ("location", ROT, "scale")]))
        if ancre.on(q):
            out.append(repr(exprs._prop_sig(q, ancre.PATH)))
        out.append(tuple(round(v, 5) for r in q.matrix_parent_inverse for v in r) if q.parent else 0)
        k = follow.spec(q)
        if k:
            out.append(repr([follow.at(q, f)[:] for f in range(s.frame_start, s.frame_end + 1, 3) if follow.at(q, f)]))
        if parents_lus.on(q):
            out.append(parents_passages.sign(q))
    return out


def trace(o, s):
    h = holder(o)
    k = sign(o, s)
    if _sig.get(o.name) == k and len(h.data.vertices):
        return
    F = range(s.frame_start, s.frame_end + 2)
    M = [exprs.matrix(o, f) for f in F]
    me = h.data
    me.clear_geometry()
    me.vertices.add(len(M))
    me.vertices.foreach_set("co", [v for m in M for v in m.translation])
    me.attributes.new("ak_place", "FLOAT4X4", "POINT").data.foreach_set("value", [v for m in M for c in m.transposed() for v in c])
    me.attributes.new("ak_image", "FLOAT", "POINT").data.foreach_set("value", [float(f) for f in F])
    me.update()
    h.update_tag()
    _sig[o.name] = k


# ---------------------------------------------------------------- les paliers
def rate(o, above):
    """Cadence demandée par le calque, ou par un calque d'effets posé au-dessus"""
    r = [o.get(fx_pile.prop(i, "ips"), 12) for i, k, on in fx_pile.stack(o) if k == "poster" and on]
    rank = getattr(o, "ak_ordre", 0)
    r += [v for n, v in above if n < rank]
    return min(r) if r else 0


def stepped(o, step, start):
    from . import temps_video, video_branche
    for c in lanes(o):
        m = next((m for m in c.modifiers if m.type == "STEPPED" and not m.name.startswith("AK net")), None)
        if step > 1.001:
            if m is None:
                m = c.modifiers.new("STEPPED")
                if not hasattr(c, "driver"):
                    o["ak_paliers"] = 1
            if abs(m.frame_step - step) > 1e-4 or m.frame_offset != start:
                m.frame_step, m.frame_offset = step, start
                o.update_tag()
        elif m is not None:
            c.modifiers.remove(m)
            o.update_tag()
    if abs(o.get(STEP, 1.0) - step) > 1e-4:
        o[STEP] = float(step)
        if temps_video.source(o) == o:
            video_branche.bind(o)


def settle(s=None):
    s = s or bpy.context.scene
    if _busy[0] or not T() or not in_comp(s):
        return
    _busy[0] = True
    try:
        fps, stacks = s.render.fps / s.render.fps_base, [(o, o.get("ak_fx", "")) for o in s.objects]
        for o, st in stacks:
            for k, (more, _clear) in TRACES.items():
                if f'"{k}"' in st:
                    more(o, s)
            if ('"echo"' in st or '"cloneur"' in st or '"particles"' in st) and o.type in {"MESH", "CURVE", "FONT", "GREASEPENCIL"}:
                trace(o, s)
        poster = any('"poster"' in st for _o, st in stacks)
        above = [(getattr(o, "ak_ordre", 0), o.get(fx_pile.prop(i, "ips"), 12)) for o, st in stacks if poster and o.get("ak_adjust") and o.ak_visible for i, k, on in fx_pile.stack(o) if k == "poster" and on]
        for o, _st in stacks:
            if poster or STEP in o:
                r = rate(o, above) if poster and o.type != "CAMERA" and not o.get("ak_adjust") else 0
                step = max(1.0, fps / max(r, .1)) if r else 1.0
                if step > 1.001 or STEP in o:
                    stepped(o, step, float(s.frame_start))
                    if step <= 1.001:
                        o.pop(STEP, None)
    finally:
        _busy[0] = False


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    try:
        if hasattr(scene, "objects") and scene == bpy.context.scene:
            settle(scene)
            follow.settle(scene)
    except ReferenceError:
        pass


@bpy.app.handlers.persistent
def _loaded(*_a):
    _sig.clear()
    for _f, clear in TRACES.values():
        clear()


HOOKS = (("depsgraph_update_post", _watch), ("load_post", _loaded), ("undo_post", _loaded), ("redo_post", _loaded))


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
