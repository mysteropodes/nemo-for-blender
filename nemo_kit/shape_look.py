"""Fond et Contour des formes et des textes, en direct dans le panneau Propriétés. Le contour est l'effet « Contour » : ses autres réglages (tirets, effilé, début, fin) sont dans Options d'effet."""
import bpy
from bpy.props import BoolProperty, FloatProperty, FloatVectorProperty
from . import fx, panes
from .layers import color_source
from .units import T


def able(o):
    return o is not None and o.type in {"CURVE", "FONT"} and fx.fits(o, "stroke")


def stroke(o):
    """[numéro, sorte, actif] du premier contour, ou None"""
    return next((s for s in fx.stack(o) if s[1] == "stroke"), None)


def _q(k):
    return next(q for q in fx.FX["stroke"][3] if q[0] == k)


def _value(o, k):
    s = stroke(o)
    return o.get(fx.prop(s[0], k), _q(k)[3]) if s else _q(k)[3]


def _put(o, k, v, key=True):
    s = stroke(o)
    if s:
        fx.set_param(o, s[0], _q(k), v)
        if key and T():
            T().key_if_animated(bpy.context, o, fx.path(s[0], k), None)


def lay(o, on):
    """Allume ou éteint le contour ; le pose la première fois"""
    s = stroke(o)
    if s is None:
        if not on:
            return
        w = bpy.context.window_manager
        i = fx.add(bpy.context, o, "stroke")
        if i is None:
            return
        fx.set_param(o, i, _q("couleur"), (*w.ak_new_line, 1))
        fx.set_param(o, i, _q("largeur"), w.ak_new_width)
    else:
        if s[2] == on:
            return
        fx.save(o, [[n, k, on if n == s[0] else x] for n, k, x in fx.stack(o)])
    fx.rebuild(o)


def _fill_get(o):
    s = stroke(o)
    return not s or not s[2] or _value(o, "fond") > 0


def _fill_set(o, on):
    if not on:                                          # une forme sans fond garde son contour, sinon on ne la voit plus
        lay(o, True)
    _put(o, "fond", 100.0 if on else 0.0)


def dress(o):
    """Fond et contour choisis pour les nouvelles formes"""
    w, n = bpy.context.window_manager, color_source(o)
    if n and n.type == "RGB":
        n.outputs[0].default_value = (*w.ak_new_color, 1)
    if w.ak_new_stroke or not w.ak_new_fill:
        lay(o, True)
    if not w.ak_new_fill:
        _fill_set(o, False)


def corner(o):
    """[numéro, sorte, actif] de l'arrondi, ou None"""
    return next((s for s in fx.stack(o) if s[1] == "corner"), None)


def angular(o):
    """Une forme à quelques vrais angles : elle montre sa poignée d'arrondi même sans effet"""
    return o.type == "CURVE" and len(o.data.splines) == 1 and 3 <= len(P := o.data.splines[0].bezier_points or o.data.splines[0].points) <= 16 and (o.data.splines[0].type == "POLY" or any(
        p.handle_left_type in {"VECTOR", "FREE"} and (p.co - p.handle_left).normalized().dot((p.handle_right - p.co).normalized()) < .99 for p in P))


def round_get(o):
    s = corner(o)
    return o.get(fx.prop(s[0], "rayon"), 0.0) if s and s[2] else 0.0


def round_set(o, v):
    s, q = corner(o), fx.FX["corner"][3][0]
    if s is None:
        if v <= 0:
            return
        i = fx.add(bpy.context, o, "corner")
        if i is None:
            return
        s = [i, "corner", True]
    elif not s[2]:
        fx.save(o, [[n, k, on or n == s[0]] for n, k, on in fx.stack(o)])
    fx.set_param(o, s[0], q, v)
    if T():
        T().key_if_animated(bpy.context, o, fx.path(s[0], "rayon"), None)


def _line(l, data, on, label):
    v = panes.line(l, label, lambda r: r.prop(data, on, text=""))
    v.active = getattr(data, on)
    return v


def draw(l, o):
    c, n = l, color_source(o)
    v = _line(c, o, "ak_fill_on", "Fond")
    if n and n.type == "RGB":
        v.prop(n.outputs[0], "default_value", text="")
    v = _line(c, o, "ak_line_on", "Contour")
    v.prop(o, "ak_line_color", text="")
    v.prop(o, "ak_line_width", text="")
    if corner(o) or angular(o) or o.type == "FONT":
        s = corner(o)

        def watch(r):                                   # une fois arrondis, les coins s'animent comme le reste
            p = fx.path(s[0], "rayon")
            on = bool(T() and T().curves_for(o, p))
            r.operator("nemo_kit.stopwatch", text="", icon="PREVIEW_RANGE", emboss=on, depress=on).path = p
        panes.line(c, "Coins", watch if s else None).prop(o, "ak_round", text="")


def draw_new(l, context):
    """Rien de choisi et un outil de forme en main : à quoi ressembleront les prochaines"""
    w = context.window_manager
    c = l.column(align=True)
    c.label(text="Nouvelles formes")
    _line(c, w, "ak_new_fill", "Fond").prop(w, "ak_new_color", text="")
    v = _line(c, w, "ak_new_stroke", "Contour")
    v.prop(w, "ak_new_line", text="")
    v.prop(w, "ak_new_width", text="")


def register():
    O, W = bpy.types.Object, bpy.types.WindowManager
    skip = {"options": {"SKIP_SAVE"}}
    O.ak_fill_on = BoolProperty(name="Fond", description="Remplir la forme. Sans fond, il reste le contour", get=_fill_get, set=_fill_set, **skip)
    O.ak_line_on = BoolProperty(name="Contour", description="Un trait autour de la forme. Tirets, effilé, début et fin : dans Options d'effet", get=lambda o: bool((s := stroke(o)) and s[2]), set=lay, **skip)
    O.ak_line_color = FloatVectorProperty(name="Couleur du contour", subtype="COLOR", size=4, min=0, max=1, get=lambda o: (*_value(o, "couleur"), 1.0)[:4], set=lambda o, v: (lay(o, True), _put(o, "couleur", v)) and None, **skip)
    O.ak_line_width = FloatProperty(name="Épaisseur du contour", description="En pixels", min=0, max=500, precision=1, step=100, get=lambda o: _value(o, "largeur"), set=lambda o, v: (lay(o, True), _put(o, "largeur", v)) and None, **skip)
    O.ak_round = FloatProperty(name="Coins arrondis", description="Rayon des angles, en pixels. Dans la vue : tirer la petite poignée ronde près de l'angle", min=0, max=5000, soft_max=500, precision=1, step=100, get=round_get, set=round_set, **skip)
    W.ak_new_fill = BoolProperty(name="Fond", default=True)
    W.ak_new_color = FloatVectorProperty(name="Couleur du fond", subtype="COLOR", size=3, min=0, max=1, default=(.8, .8, .8))
    W.ak_new_stroke = BoolProperty(name="Contour")
    W.ak_new_line = FloatVectorProperty(name="Couleur du contour", subtype="COLOR", size=3, min=0, max=1, default=(1, 1, 1))
    W.ak_new_width = FloatProperty(name="Épaisseur du contour", description="En pixels", default=8, min=0, max=500, precision=1, step=100)


def unregister():
    O, W = bpy.types.Object, bpy.types.WindowManager
    del O.ak_round, O.ak_fill_on, O.ak_line_on, O.ak_line_color, O.ak_line_width, W.ak_new_fill, W.ak_new_color, W.ak_new_stroke, W.ak_new_line, W.ak_new_width
