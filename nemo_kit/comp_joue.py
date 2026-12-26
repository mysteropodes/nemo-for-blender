"""Comment une compo posée se lit : une fois, en boucle, en aller-retour, à l'envers ou sur une seule image, à sa vitesse, d'une image à une autre.
Rien de neuf dans le projet : ce sont les clés du temps de la compo (folder_time.py), et le modificateur « Cycles » de Blender quand elle recommence. Elle se lit donc pareil sans l'extension."""
import bpy
from . import folder_time
from .comp_lu import comp_of
from .courbes import _drop
from .reperes import T
from .temps_lecture import KEY, PATH, ZERO, image, rate

MODES = ONCE, LOOP, BOUNCE, BACK, STILL = range(5)
STATE = "ak_lecture"                                    # sur le contrôle : les réglages, pour les retrouver
START = {"mode": ONCE, "vitesse": 100.0, "debut": 0, "fin": 0, "decale": 0, "tours": 0, "anime": 0}      # debut, fin : comptées dans la compo, 0 = son début, sa fin


def values(k):
    v = k.get(STATE)
    return {**START, **(v.to_dict() if v is not None else {})}


def bounds(k, v):
    """La première et la dernière image lues"""
    s = comp_of(k)
    a = min(max(v["debut"] or s.frame_start, s.frame_start), s.frame_end)
    return a, max(a, min(v["fin"] or s.frame_end, s.frame_end))


def keys(v, a, b, q):
    """[(image de la compo parente, comptée du départ ; image lue)]. q : images lues à chaque image. Un tour tombe toujours sur un nombre entier d'images : la boucle ne glisse jamais"""
    n = b - a + 1
    if v["mode"] == STILL:
        return [(0, a)]
    if v["mode"] == BOUNCE:                             # les deux bouts ne se voient qu'une fois
        t = max(1, round((n - 1) / q))
        return [(0, a), (t, b), (2 * t, a)]
    t = max(1, round(n / q))
    first, last = a, a + (t - 1) * n / t
    if v["mode"] == BACK:
        first, last = b, b - (t - 1) * n / t
    return [(0, first), (t - 1, last), (t, first)] if v["mode"] == LOOP and t > 1 else [(0, first), (max(t - 1, 1), last)]


def shown(k, scene):
    """L'image montrée à la tête de lecture"""
    return round(image(k, scene.frame_current, scene))


def swap(k, scene, x):
    """« Une seule image » animée : l'image change ici, et tient jusqu'à la clé suivante"""
    k[KEY] = (x - k.get(ZERO, 1)) / rate(scene, k)
    k.keyframe_insert(PATH, frame=scene.frame_current)
    for fc in T().curves_for(k, PATH):
        for q in fc.keyframe_points:
            q.interpolation = "CONSTANT"
        fc.update()
    folder_time.sync(scene)
    scene.frame_set(scene.frame_current)


def play(k, scene, **new):
    """Pose les clés qui donnent cette lecture, depuis l'entrée du calque"""
    v = {**values(k), **new}
    if v["mode"] == STILL and v["anime"] and "debut" in new:
        s = comp_of(k)
        return swap(k, scene, min(max(new["debut"], s.frame_start), s.frame_end))
    if "mode" in new:
        v["anime"] = 0
    k[STATE] = v
    a, b = bounds(k, v)
    ips, z, (start, end) = rate(scene, k), k.get(ZERO, 1), T().span_of(k, scene)
    P = keys(v, a, b, ips / rate(scene) * v["vitesse"] / 100)
    whole = P[-1][0]
    begin = start - (v["decale"] % whole if v["mode"] in (LOOP, BOUNCE) else 0)
    if T().curves_for(k, PATH):
        _drop(k, PATH)
    for f, x in P:
        k[KEY] = (x - z) / ips
        k.keyframe_insert(PATH, frame=begin + f)
    fc = T().curves_for(k, PATH)[0]
    fc.extrapolation = "CONSTANT"
    for q in fc.keyframe_points:
        q.interpolation = "LINEAR"
    if v["mode"] == LOOP and len(P) > 2:
        fc.keyframe_points[-2].interpolation = "CONSTANT"       # d'un coup, sans repasser par le milieu
    if v["mode"] in (LOOP, BOUNCE) and len(P) > 1:
        fc.modifiers.new("CYCLES")
    fc.update()
    T().give_span(k, scene)
    if v["mode"] in (ONCE, BACK):
        end = start + whole
    elif v["mode"] != STILL and v["tours"]:
        end = start + v["tours"] * whole - 1
    elif {"mode", "tours"} & set(new):                  # une barre raccourcie à la main le reste quand on règle la vitesse
        end = max(end, scene.frame_end)
    T().set_span(k, start, max(start, end))
    folder_time.wire(k, scene)
    folder_time.sync(scene)
    scene.frame_set(scene.frame_current)


def reset(k, scene):
    """La lecture ordinaire"""
    if STATE in k:
        del k[STATE]
    folder_time.off(k, scene)
    scene.frame_set(scene.frame_current)


def loops(k):
    return values(k)["mode"] in (LOOP, BOUNCE)


def placed(o):
    """Ce contrôle est-il celui d'une compo posée ?"""
    return bool(o is not None and isinstance(o, bpy.types.Object) and comp_of(o))
