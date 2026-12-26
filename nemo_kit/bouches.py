"""La planche de bouches : quel dessin du calque sert à quel son, puis la suite de bouches posée sous une voix.
Les bouches sont des dessins de la planche, posés en dessins liés : en corriger une la corrige partout. Tout est écrit en images clés ordinaires, à retoucher à la main."""
import bpy
from . import anim2d, jumeaux, liens, planche, repetes, tween, tween_lu, voix
from .tl_durees import span_of

ROLES = (("CLOSED", "Fermée", "m, b, p"), ("TEETH", "Dents", "i, s, ch"), ("SMALL", "Entrouverte", "é, t, k"), ("WIDE", "Grande ouverte", "a, an"),
         ("ROUND", "Ronde", "o, on"), ("OO", "Avancée", "ou, u"), ("BITE", "Lèvre mordue", "f, v"), ("TONGUE", "Langue levée", "l"))      # les deux dernières se posent à la main
NEAR = {"TEETH": ("SMALL", "WIDE", "CLOSED"), "SMALL": ("TEETH", "WIDE", "ROUND"), "WIDE": ("SMALL", "ROUND", "TEETH"), "ROUND": ("OO", "WIDE", "SMALL"), "OO": ("ROUND", "SMALL", "CLOSED"), "CLOSED": ("TEETH", "OO")}
KEY = "ak_bouches"                                      # sur le calque : {son: numéro du nom du dessin}
_heard = {}                                             # la dernière voix écoutée


def table(o, L=None):
    """{son: carte de la planche} des bouches déjà choisies"""
    B, N = o.data.get(KEY) or {}, planche.names(o.data)
    by = {}
    for c in planche.cards(o) if L is None else L:
        by.setdefault(c.name, c)
    return {k: by[N[B[k]]] for k, _n, _s in ROLES if B.get(k) in N and N[B[k]] in by}


def choose(o, role, card, name):
    """Ce dessin sert désormais à ce son. Sans nom, il prend celui de la bouche"""
    if not card.name:
        planche.rename(o, card, name)
        card.name = name
    k = next(k for k, v in planche.names(o.data).items() if v == card.name)
    B = o.data.get(KEY)
    o.data[KEY] = {**(B.to_dict() if B else {}), role: k}


def near(role, have):
    """La bouche la plus proche parmi celles qu'on a"""
    return role if role in have else next((q for q in NEAR[role] if q in have), next(iter(have)))


def voices(scene):
    return [o for o in scene.objects if o.get("ak_son")]


def suite(scene, v, a, b, step, early):
    """[(image, son)] entre les images a et b, d'après le calque son v"""
    import aud
    import numpy as np
    path = bpy.path.abspath(v["ak_son"])
    if path not in _heard:
        snd = aud.Sound(path)
        d = np.asarray(snd.data(), np.float32)
        _heard.clear()
        _heard[path] = voix.listen(d.reshape(len(d), -1).mean(1), snd.specs[0])
    fps = scene.render.fps / scene.render.fps_base
    x, y = span_of(v, scene)                            # ce que le calque son laisse entendre
    L = voix.frames(_heard[path], fps, b - a + 1, (a - v.get("ak_start", 0.0)) / fps, step, early)
    L = [(a + f, m) for f, m in L if x - early <= a + f <= y] or [(a, "CLOSED")]
    return L + [(b, "CLOSED")] if y <= b and L[-1][1] != "CLOSED" and L[-1][0] < b else L      # la voix s'arrête : la bouche se ferme


def lay(o, L, a, b):
    """Pose cette suite de bouches des images a à b, à la place de ce qui y était → combien. Un dessin remplacé qui n'est plus nulle part est mis de côté"""
    have = table(o)
    L = [(f, near(m, have)) for f, m in L]
    L = [q for i, q in enumerate(L) if not i or L[i - 1][1] != q[1]]
    repetes.cut(o, a, b)
    have = table(o)
    far, hold = max([b, *anim2d.keys(o)]) + 1000, {}
    for i, m in enumerate(dict.fromkeys(m for _f, m in L)):
        hold[m] = t = far + i
        c = have[m]
        if c.frames:
            liens.put(o, c.frames[0], t)
        else:                                           # elle était mise de côté : elle revient sur le calque
            planche.back(o, c, t)
    for c in planche.cards(o):                          # les dessins qui ne sont qu'ici : on en garde un
        if c.frames and all(a <= f <= b for f in c.frames):
            anim2d.drop(o, c.frames[1:])
            planche.put_aside(o, c.frames[0])
    anim2d.drop(o, [f for f in anim2d.keys(o) if a <= f <= b])
    for f, m in L:
        liens.put(o, hold[m], f)
        tween_lu.write(o, f, {**tween_lu.read(o, f), "step": 0, "live": False, "sig": 0}, "")
    anim2d.drop(o, list(hold.values()))
    jumeaux.align(o)
    anim2d.touch(o)
    tween.soon(o)
    return len(L)
