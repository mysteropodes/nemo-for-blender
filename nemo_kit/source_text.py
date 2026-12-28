"""« Texte source » d'After : le texte change dans le temps, par clés (toujours maintenues) ou par une expression."""
import json
import bpy
from .reperes import T, gesture

KEY, PATH = "ak_textes", '["ak_texte"]'                 # les textes, et le numéro animé de celui qui s'affiche
_seen = {}                                              # {calque: (ses clés, la compo et son image, l'instant lu)}, tels qu'on les a vus la dernière fois


def texts(o):
    try:
        return json.loads(o.get(KEY, "[]"))
    except (TypeError, ValueError):
        return []


def keys(o):
    """[(image, texte), …]"""
    L = texts(o)
    fc = next(iter(T().curves_for(o, PATH)), None) if L and T() else None
    return [(k.co.x, L[min(len(L) - 1, max(0, round(k.co.y)))]) for k in fc.keyframe_points] if fc else []


def at(o, f):
    K = keys(o)
    return next((v for g, v in reversed(K) if g <= f + .01), K[0][1]) if K else None


def key(o, f, body=None):
    """Pose une clé de texte à l'image f"""
    L, body = texts(o), o.data.body if body is None else body
    if body not in L:
        L.append(body)
    o[KEY] = json.dumps(L)
    o["ak_texte"] = float(L.index(body))
    o.keyframe_insert(PATH, frame=f)
    for fc in T().curves_for(o, PATH):
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"
    apply(o)
    _seen[o.name] = keys(o), *_when(o)


def clear(o):
    from .courbes import _drop
    if o.animation_data and o.animation_data.action:
        _drop(o, PATH)
    for k in (KEY, "ak_texte"):
        if k in o:
            del o[k]


def body(o, f):
    """Le texte à montrer à l'image f, ou None s'il est fixe"""
    from . import expr_notes
    r = expr_notes.rec(o, expr_notes.TEXT)
    if r and r["on"] and not r.get("err") and r.get("vals"):
        return next((v for g, v in reversed(r["vals"]) if g <= f), r["vals"][0][1])
    v = at(o, f)
    return r.get("base") if v is None and r else v


def here(o):
    """L'image courante, ou celle que son dossier remappé montre"""
    from .temps_lecture import case, clock
    s = bpy.context.scene
    return case(clock(s, s.frame_current)(o))


def _when(o):
    """(la compo et son image, l'instant que le texte y lit)"""
    s = bpy.context.scene
    return (s.name, s.frame_current), here(o)


def apply(o, f=None):
    if o.type != "FONT":
        return
    v = body(o, here(o) if f is None else f)
    if v is not None and o.data.body != v and o.mode == "OBJECT":
        o.data.body = v


def edited(o):
    """Après une retouche du texte à la main : nouvelle clé si le texte est animé"""
    from . import expr_notes
    now, f = _when(o)
    K = keys(o)
    if K:
        K_, now_, f_ = _seen.get(o.name, (K, now, f))
        moved = K_ != K or now_ == now and f_ != f      # ce sont les clés qui ont bougé, ou le temps d'un dossier, pas le texte : c'est lui qui les suit
        if moved:
            apply(o)
        elif at(o, f) != o.data.body:
            if gesture():
                return
            key(o, f)
            K = keys(o)
        _seen[o.name] = K, now, f
    elif expr_notes.rec(o, expr_notes.TEXT) and body(o, f) != o.data.body:
        R = expr_notes.recs(o)
        R[expr_notes.TEXT]["base"] = o.data.body
        expr_notes._save(o, R)


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    """Le texte vient d'être retouché, à l'écran ou dans le champ : c'est la clé du moment qui change"""
    for o in getattr(scene, "objects", ()):
        if o.type == "FONT" and (KEY in o or "ak_exprs" in o) and o.mode == "OBJECT":
            edited(o)


@bpy.app.handlers.persistent
def _frame(scene, *_a):
    from .temps_lecture import case, clock
    from .blur import whole
    at_ = clock(scene, whole(scene))
    for o in scene.objects:
        if o.type == "FONT" and (KEY in o or "ak_exprs" in o):
            apply(o, case(at_(o)))


HOOKS = (("frame_change_pre", _frame), ("depsgraph_update_post", _watch))


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
