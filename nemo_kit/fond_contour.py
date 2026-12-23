"""Le fond et le contour d'une forme ou d'un texte. Le contour est l'effet « Contour »"""
import bpy
from . import fx
from .layers import color_source
from .units import T


def able(o):
    return o is not None and o.type in {"CURVE", "FONT"} and fx.fits(o, "stroke")


def stroke(o):
    """[numéro, sorte, actif] du premier contour, ou None"""
    return next((s for s in fx.stack(o) if s[1] == "stroke"), None)


def _q(k):
    return next(q for q in fx.FX["stroke"][3] if q[0] == k)


def value(o, k):
    s = stroke(o)
    return o.get(fx.prop(s[0], k), _q(k)[3]) if s else _q(k)[3]


def put(o, k, v, key=True):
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


def fill_get(o):
    s = stroke(o)
    return not s or not s[2] or value(o, "fond") > 0


def fill_set(o, on):
    if not on:                                          # une forme sans fond garde son contour, sinon on ne la voit plus
        lay(o, True)
    put(o, "fond", 100.0 if on else 0.0)


def dress(o):
    """Fond et contour choisis pour les nouvelles formes"""
    w, n = bpy.context.window_manager, color_source(o)
    if n and n.type == "RGB":
        n.outputs[0].default_value = (*w.ak_new_color, 1)
    if w.ak_new_stroke or not w.ak_new_fill:
        lay(o, True)
    if not w.ak_new_fill:
        fill_set(o, False)
