"""Fond et Contour des formes et des textes, en direct dans le panneau Propriétés. Le contour est l'effet « Contour » : ses autres réglages (tirets, effilé, début, fin) sont dans Options d'effet."""
import bpy
from bpy.props import BoolProperty, FloatProperty, FloatVectorProperty
from . import coins_angles, fx, fx_degrade_ui, panes, peinture
from .coins import angular, corner, round_get, round_set
from .fond_contour import fill_get, fill_set, lay, put, stroke, value
from .layers import color_source
from .units import T


def _line(l, data, on, label):
    v = panes.line(l, label, lambda r: r.prop(data, on, text=""))
    v.active = getattr(data, on)
    return v


def of_line(o):
    """Un dégradé propre au contour ; celui qui couvre tout se montre déjà sous le fond"""
    s = fx_degrade_ui.on(o, 2)
    return s if s and s != fx_degrade_ui.on(o, 1) else None


def draw(l, o):
    c, n = l, color_source(o)
    v = _line(c, o, "ak_fill_on", "Fond")
    if fx_degrade_ui.on(o, 1):
        fx_degrade_ui.name(v, o, 1)
    elif n and n.type == "RGB":
        v.prop(n.outputs[0], "default_value", text="")
        fx_degrade_ui.button(v, o, 1)
    fx_degrade_ui.row(c, o, 1)
    v = _line(c, o, "ak_line_on", "Contour")
    fx_degrade_ui.name(v, o, 2) if of_line(o) else v.prop(o, "ak_line_color", text="")
    v.prop(o, "ak_line_width", text="")
    fx_degrade_ui.button(v, o, 2)
    if of_line(o):
        fx_degrade_ui.row(c, o, 2)
    if coins_angles.draw(c, o):
        return
    if corner(o) or angular(o) or o.type == "FONT":
        s = corner(o)

        def watch(r):                                   # une fois arrondis, les coins s'animent comme le reste
            p = fx.path(s[0], "rayon")
            on = bool(T() and T().curves_for(o, p))
            r.operator("nemo_kit.stopwatch", text="", icon="PREVIEW_RANGE", emboss=on, depress=on).path = p
        panes.line(c, "Coins", watch if s else None, coins_angles.button if o.type == "CURVE" else None).prop(o, "ak_round", text="")


def draw_text(l, context):
    """Dans le volet Caractère : les mêmes couleurs, pour tous les textes choisis"""
    s = context.scene
    for k, name in ((peinture.FILL, "Fond"), (peinture.LINE, "Contour")):
        p = peinture.PROP[k]
        v = _line(l, s, p + "_on", name)
        if peinture.read(context, k).mixed:
            v.label(text="", icon="QUESTION")
        v.prop(s, p, text="")
    v.prop(s, "ak_peint_largeur", text="")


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
    O.ak_fill_on = BoolProperty(name="Fond", description="Remplir la forme. Sans fond, il reste le contour", get=fill_get, set=fill_set, **skip)
    O.ak_line_on = BoolProperty(name="Contour", description="Un trait autour de la forme. Tirets, effilé, début et fin : dans Options d'effet", get=lambda o: bool((s := stroke(o)) and s[2]), set=lay, **skip)
    O.ak_line_color = FloatVectorProperty(name="Couleur du contour", subtype="COLOR", size=4, min=0, max=1, get=lambda o: (*value(o, "couleur"), 1.0)[:4], set=lambda o, v: (lay(o, True), put(o, "couleur", v)) and None, **skip)
    O.ak_line_width = FloatProperty(name="Épaisseur du contour", description="En pixels", min=0, max=500, precision=1, step=100, get=lambda o: value(o, "largeur"), set=lambda o, v: (lay(o, True), put(o, "largeur", v)) and None, **skip)
    O.ak_round = FloatProperty(name="Coins arrondis", description="Rayon des angles, en pixels. Dans la vue : tirer la petite poignée ronde près de l'angle", min=0, max=5000, soft_max=500, precision=1, step=100, get=round_get, set=round_set, **skip)
    W.ak_new_fill = BoolProperty(name="Fond", default=True)
    W.ak_new_color = FloatVectorProperty(name="Couleur du fond", subtype="COLOR", size=3, min=0, max=1, default=(.8, .8, .8))
    W.ak_new_stroke = BoolProperty(name="Contour")
    W.ak_new_line = FloatVectorProperty(name="Couleur du contour", subtype="COLOR", size=3, min=0, max=1, default=(1, 1, 1))
    W.ak_new_width = FloatProperty(name="Épaisseur du contour", description="En pixels", default=8, min=0, max=500, precision=1, step=100)


def unregister():
    O, W = bpy.types.Object, bpy.types.WindowManager
    del O.ak_round, O.ak_fill_on, O.ak_line_on, O.ak_line_color, O.ak_line_width, W.ak_new_fill, W.ak_new_color, W.ak_new_stroke, W.ak_new_line, W.ak_new_width
