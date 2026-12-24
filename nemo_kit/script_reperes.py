"""Ce qu'un script d'After désigne : une compo, un calque, un temps, une propriété"""
import bpy
from . import ancre, dossiers_lus, expr_notes, expr_valeurs, reperes
from .reperes import OPA, ROT, T

SPOT = {"A": (ancre.PATH, None), "P": ("location", None), "S": ("scale", None), "R": (ROT, 2), "RX": (ROT, 0), "RY": (ROT, 1), "T": (OPA, None), "X": (expr_notes.TEXT, None)}
notes = []                                             # ce que le script a demandé et qui n'existe pas ici


def note(m):
    if m not in notes:
        notes.append(m)


# ---------------------------------------------------------------- repères
def scene(i=None):
    if i is None:
        return bpy.context.scene
    s = next((s for s in bpy.data.scenes if s.session_uid == i), None)
    if s is None:
        raise ValueError("Cette composition n'existe plus")
    return s


def layer(i):
    o = _known.get(i)
    try:
        if o and o.session_uid == i and o.users_scene:
            return o
    except ReferenceError:
        pass
    o = _known[i] = next((o for o in bpy.data.objects if o.session_uid == i), None)
    if o is None or not o.users_scene:
        raise ValueError("Object is invalid")          # le message d'After quand un calque a été supprimé
    return o


_known = {}


def home(o):
    s = bpy.context.scene
    return s if s in o.users_scene else next(iter(reperes.scenes(o)), o.users_scene[0])


def order(s):
    if s == bpy.context.scene:
        return [o for o in T().layers(bpy.context) if o.type != "CAMERA"]
    return [o for o in dossiers_lus.ordered(s) if o.type != "CAMERA"]


def fps(s):
    return s.render.fps / s.render.fps_base


def t2f(s, t):
    f = t * fps(s) + s.frame_start
    return round(f) if abs(f - round(f)) < .02 else f


def f2t(s, f):
    return (f - s.frame_start) / fps(s)


def here(s):
    """Exécute dans la composition s, même si ce n'est pas celle qu'on voit"""
    if s == bpy.context.scene:
        return bpy.context.temp_override()
    return bpy.context.temp_override(scene=s, view_layer=s.view_layers[0], collection=s.collection)


# ---------------------------------------------------------------- propriétés
def spot(o, k):
    if k in SPOT:
        return SPOT[k]
    if k.startswith("fx"):                              # « fx3_rayon »
        return f'["{k}"]', None
    raise ValueError("Propriété inconnue : " + k)


# ---------------------------------------------------------------- calques
def space(o):
    """Point d'ancrage dans l'espace du calque : au milieu pour une image ou un solide, à zéro pour une forme ou un texte"""
    if "ak_ancre" in o:
        return list(o["ak_ancre"])
    if o.type == "MESH":
        x, y, _w, _h = expr_valeurs.rect(o)
        return [round(-x, 3), round(-y, 3), 0.0]
    return [0.0, 0.0, 0.0]


def shifted(o):
    """Du panneau, compté depuis le coin du calque, au repère des scripts"""
    return [a - b for a, b in zip(space(o), o[ancre.HOME])]


def kind(o):
    if o.type == "LIGHT":
        return "LIGHT"
    return {"FONT": "TEXT", "CURVE": "SHAPE", "CAMERA": "CAMERA"}.get(o.type, "AV")


def paint(o, v):
    from .aplats import color_source
    q = color_source(o)
    if q and q.type == "RGB":
        q.outputs[0].default_value = (*[float(x) for x in v[:3]], 1)
