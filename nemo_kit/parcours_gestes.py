"""Parcours guidés : de quoi écrire une leçon. L'étape et la leçon, ce qui se mesure, et ce qui remet l'exemple dans l'état qu'une étape demande.
Une étape : titre, texte, where (ce qu'on encadre), measure (ce qu'on mesure), done (ce qui compte comme fait ; sans lui, tout changement), before (ce qu'elle suppose déjà fait : on a pu passer la précédente)."""
import bpy
from . import apercu_lecture, outil_actif, viewer
from .parcours_lieux import obj
from .reperes import T

LOC, SCA, OPA = "location", "scale", '["ak_opacite"]'


class Step:
    def __init__(self, title, text, where, measure, done=None, before=None):
        self.title, self.text, self.where, self.measure, self.done, self.before = title, text, where, measure, done, before


class Course:
    def __init__(self, name, title, make, steps, end="", tip=""):
        self.name, self.title, self.make, self.steps, self.end, self.tip = name, title, make, steps, end, tip
        self.theme = self.next = ""


# ---------------------------------------------------------------- mesures
S = lambda: bpy.context.scene


def picked():
    return tuple(sorted(o.name for o in S().objects if o.select_get()))


def is_picked(name):
    return lambda: bool(obj(name)) and picked() == (obj(name).name,)


def keys(name, prop):
    """Les images des clés"""
    o = obj(name)
    return tuple(f for f, _s in T().key_marks(o, prop, None)) if o else ()


def pose(name, prop=LOC):
    o = obj(name)
    v = T().curves_for(o, prop, None) if o else ()
    return tuple(round(q.evaluate(S().frame_current), 3) for q in v) or (tuple(round(q, 3) for q in getattr(o, prop)) if o and hasattr(o, prop) else ())


def shows(name, prop):
    o = obj(name)
    return bool(o) and prop in T().shown(o)


yes = lambda was, now: bool(now) and not was            # c'est devenu vrai
more = lambda was, now: len(now) > len(was)             # il y en a plus


# ---------------------------------------------------------------- remise en place
def pick(*names):
    """Choisit ces calques. Faux si c'était déjà le cas : rien à retenir"""
    L = [obj(n) for n in names if obj(n)]
    if set(picked()) == {o.name for o in L}:
        return False
    T().pick(bpy.context, L)
    return True


def show(name, *props):
    """Montre ces lignes sous le calque, et le choisit"""
    o = obj(name)
    if not o:
        return False
    changed = pick(name)
    if set(T().shown(o)) >= set(props):
        return changed
    T().prepare_opacity(o)
    T().show(o, props)
    return True


def key(name, prop, f, v=None):
    """Une clé à cette image, si elle manque. v : la valeur, en unités d'After"""
    from . import valeurs
    o = obj(name)
    if not o or f in keys(name, prop):
        return False
    if v is not None:
        for i, q in enumerate(v):
            getattr(o, prop)[i] = valeurs.from_ae(o, prop, i, q)
    o.keyframe_insert(prop, frame=f)
    return True


def head(f):
    if S().frame_current == f:
        return False
    S().frame_set(f)
    return True


def every(*done):
    """Vrai si une seule de ces remises en place a changé quelque chose"""
    return any(done)


def choose(name, prop):
    """Choisit toutes les clés de cette propriété"""
    from . import tl_keys
    if all(k for _f, k in T().key_marks(obj(name), prop, None)):
        return False
    for c in T().curves_for(obj(name), prop, None):
        for k in c.keyframe_points:
            tl_keys.pick_key(k, True)
    return True


# ---------------------------------------------------------------- d'autres mesures
ROT = "rotation_euler"


def spans(name):
    o = obj(name)
    return tuple(T().span_of(o, S())) if o else ()


def number():
    return len(T().layers(bpy.context))


def folder():
    """Le dossier de la leçon : son nom dépend de ceux du projet"""
    return next((c for c in S().collection.children_recursive if c.get("ak_dossier")), None)


def zoom():
    return round(viewer.percent(bpy.context, *viewer.window(bpy.context)[1:]) or 0, 1)


def hold():
    return outil_actif.current(bpy.context)


def playing():
    return bpy.context.screen.is_animation_playing or apercu_lecture.en_lecture()


def quiet():
    """La lecture arrêtée : l'étape demande de la lancer. Faux : il n'y a rien à retenir pour l'annulation"""
    if apercu_lecture.en_lecture():
        apercu_lecture.arrete(True)
    elif playing():
        bpy.ops.screen.animation_cancel(restore_frame=False)


def take(k):
    """L'outil de l'étape. Faux : il n'y a rien à retenir pour l'annulation"""
    if hold() != k:
        bpy.ops.nemo_kit.tool(tool=k)
    return False


fewer = lambda was, now: now < was
bigger = lambda was, now: now > was
off = lambda was, now: was and not now
