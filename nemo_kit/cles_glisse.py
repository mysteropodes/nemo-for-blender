"""Les losanges de la liste : un clic pose ou retire la clé à la tête de lecture, et le glissé fait pareil sur chaque losange survolé.
C'est le premier qui décide : s'il pose une clé, tous en posent ; s'il en retire une, tous en retirent."""
from . import anim2d, drawings, source_text, tl_gestes, tl_keys, trace
from .reperes import T
from .temps_lecture import case, clock

LOSANGE = "\x00losange"                                 # à la place du nom d'une case, dans le glissé de la liste
SEULES = {source_text.PATH: source_text, trace.PATH: trace}         # le texte et le tracé ont leur propre façon de poser une clé


def heure(context, o, p):
    f = context.scene.frame_current
    return f if p == drawings.PATH else T().here(context, o, p) if p in SEULES else case(clock(context.scene, f)(o))


def posee(context, o, p, ci=None):
    """Y a-t-il une clé à la tête de lecture ?"""
    f = heure(context, o, p)
    if p == drawings.PATH:
        return anim2d.keys(o).get(f, "TWEEN") != "TWEEN"
    return any(abs(k - f) < tl_keys.BY_FRAME for k, _s in T().key_marks(o, p, ci))


def bascule(op, context, o, p, ci=None):
    if p == drawings.PATH:
        drawings.run(op, context, o, "TOGGLE")
    elif p in SEULES and T().key_marks(o, p, ci):
        f = heure(context, o, p)
        if posee(context, o, p, ci):
            o.keyframe_delete(p, frame=f)
        else:
            SEULES[p].key(o, f)
    else:
        tl_gestes.flip_key(context, o, p, ci)


def debut(op, context, o, p, ci=None):
    """Le losange cliqué → ce que le glissé retient"""
    pose = not posee(context, o, p, ci)
    bascule(op, context, o, p, ci)
    return LOSANGE, pose, {(o.session_uid, p, ci)}


def passe(op, context, subs, bas, haut):
    """Le même geste sur les lignes entre ces deux hauteurs, une fois chacune. Une ligne sans clé n'a pas de losange, une ligne verrouillée garde les siennes"""
    _l, pose, vues = op.paint
    for o, p, y0, y1, ci in subs:
        k = o.session_uid, p, ci
        if y0 < haut and y1 > bas and k not in vues and not p.startswith("\x00") and not o.hide_select and T().key_marks(o, p, ci):
            vues.add(k)
            if posee(context, o, p, ci) != pose:
                bascule(op, context, o, p, ci)
