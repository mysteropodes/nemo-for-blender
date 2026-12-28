"""Valeurs affichées comme dans After : position en pixels depuis le coin haut gauche, échelle en %, rotation en tours + degrés."""
import bpy
from bpy.props import BoolProperty, FloatProperty
from mathutils import Vector
from .reperes import OLD_SPACE, OPA, ROT, SPACE, T, _T, ae, at_space, backstage, bow, comp_view, comps, fr, gesture, in_comp, in_timeline, is_3d, ours, point, show, space
from .valeurs import from_ae, to_ae


def set_value(o, p, i, d):
    vec = getattr(o, p)
    new = from_ae(o, p, i, d) - bow(o, p, i)
    from . import expr_notes, expr_valeurs, exprs
    if expr_notes.on(o, p):
        new = exprs.nudge(o, p, i, new)
        if p == "scale" and not o.ak_scale_free:
            b = expr_valeurs.base(o, p)
            for j in comps(o, p):
                if j != i:
                    exprs.nudge(o, p, j, b[j] * new / b[i] if abs(b[i]) > 1e-6 else new)
    if p == "scale" and not o.ak_scale_free:            # échelle liée : garde les proportions
        old = vec[i]
        k = new / old if abs(old) > 1e-6 else None
        for j in comps(o, p):
            vec[j] = vec[j] * k if k is not None else new
    else:
        vec[i] = new


def _key(o, p, i):
    t = T()
    if t:
        t.key_if_animated(bpy.context, o, p, i)


def _slider(p, i):
    def get(o):
        return to_ae(o, p, i, getattr(o, p)[i] + bow(o, p, i))

    def put(o, v):
        set_value(o, p, i, v)
        _key(o, p, i)
    return get, put


def _opa_get(o):
    return o.get("ak_opacite", 100.0)


def _opa_set(o, v):
    if T():
        T().prepare_opacity(o)
    from . import decor_marques, expr_notes, exprs
    o["ak_opacite"] = float(exprs.nudge(o, OPA, None, v) if expr_notes.on(o, OPA) else v)
    decor_marques.rafraichit(o)
    _key(o, OPA, None)


FIELDS = {"ak_x": ("location", 0, "X"), "ak_y": ("location", 1, "Y"), "ak_z": ("location", 2, "Z"),
          "ak_sx": ("scale", 0, "Échelle X"), "ak_sy": ("scale", 1, "Échelle Y"), "ak_sz": ("scale", 2, "Échelle Z"),
          "ak_rx": (ROT, 0, "Rotation X"), "ak_ry": (ROT, 1, "Rotation Y"), "ak_r": (ROT, 2, "Rotation")}


def register():
    O = bpy.types.Object
    O.ak_opacity = FloatProperty(name="Opacité", get=_opa_get, set=_opa_set, min=0, max=100, precision=0, subtype="PERCENTAGE", options={"SKIP_SAVE"})
    O.ak_scale_free = BoolProperty(name="Dissocier X et Y", default=False)
    for name, (p, i, label) in FIELDS.items():
        g, s = _slider(p, i)
        setattr(O, name, FloatProperty(name=label, get=g, set=s, precision=1, step=100 if p != "scale" else 50, options={"SKIP_SAVE"}))


def unregister():
    for name in (*FIELDS, "ak_scale_free", "ak_opacity"):
        delattr(bpy.types.Object, name)
