"""Un texte animé suit ses réglages et la forme sur laquelle il est posé"""
import bpy
from bpy.props import EnumProperty
from . import fx, fx_pile, lettres, text_noeuds
from .text_path import KIND, NAME, SPEC, feed, mine, spec
from .text_range import FIRST, follow

BY = ("Lettres", "Mots", "Lignes")


@bpy.app.handlers.persistent
def _tick(scene, *_a):
    from . import text_path
    for o in scene.objects:
        if o.type == "FONT" and (FIRST in o.modifiers or text_path.mine(o) or lettres.on(o)):
            tick(o)
            still = o.mode == "OBJECT"
            if still and lettres.on(o):
                lettres.keep(o)
            if (not follow(o) or lettres.on(o) != (lettres.MOD in o.modifiers)) and still:
                fx.rebuild(o)


def tick(o):
    """La forme suivie a changé de données, ou elle a disparu"""
    q, m = spec(o), o.modifiers.get(NAME)
    if (q is None) != (m is None):
        fx.rebuild(o)
    elif q and m.node_group and feed(text_noeuds.inputs(m), q[1], o.get(fx_pile.prop(q[0], "c_inverse"), 0) > .5):
        o.update_tag()


# ---------------------------------------------------------------- choix du tracé
def attach(context, o, x):
    """Le texte prend ce tracé ; x None : il redevient droit"""
    q = mine(o)
    if x is None:
        if q:
            fx.drop(o, q[0])
            fx.save(o, [s for s in fx_pile.stack(o) if s[0] != q[0]])
        return True
    if not fx_pile.able(o, KIND, x):
        return False
    i = q[0] if q else fx.add(context, o, KIND)
    if i is None:
        return False
    fx.set_param(o, i, SPEC["c_trace"], x)
    o.update_tag()
    return True


HOOKS = ("depsgraph_update_post", "frame_change_post")


def register():
    W = bpy.types.WindowManager
    W.ak_txt_by = EnumProperty(name="Selon", items=[(str(n), v, "") for n, v in enumerate(BY)])
    W.ak_txt_out = EnumProperty(name="Sens", items=[("IN", "Apparition", "Le texte arrive à partir de la tête de lecture"), ("OUT", "Disparition", "Le texte s'en va à partir de la tête de lecture")])
    for h in HOOKS:
        getattr(bpy.app.handlers, h).append(_tick)


def unregister():
    for h in HOOKS:
        if _tick in getattr(bpy.app.handlers, h):
            getattr(bpy.app.handlers, h).remove(_tick)
    del bpy.types.WindowManager.ak_txt_by, bpy.types.WindowManager.ak_txt_out
