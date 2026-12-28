"""Les fondus d'un son : il monte à son début, descend à sa fin. Deux longueurs en images sur le calque, et rien tant qu'on n'en veut pas.
La courbe est à puissance égale : deux sons qui se croisent sur la même longueur gardent la même force au milieu.
Le pilote du volume les calcule seul, avec des nombres écrits dedans : le projet s'entend pareil sans l'extension."""
import math
from contextlib import contextmanager
import bpy
from .reperes import T

DEBUT, FIN = "ak_fondu_a", "ak_fondu_z"                 # sur le calque, en images ; absents : pas de fondu
SUR = "ak_fondu"                                        # sur la bande : [début, fin, longueur au début, longueur à la fin], en images de la compo
MONTE = "sin(1.5708*min(1,max(0,({0})/{1})))"


def a(o):
    return bool(o.get(DEBUT) or o.get(FIN))


def met(o, k, n):
    """Donne cette longueur, ou retire le fondu à zéro"""
    if n > 0:
        o[k] = int(n)
    elif k in o:
        del o[k]


def cadence(o, k):
    """La compo change d'images par seconde : le fondu garde sa durée"""
    for n in (DEBUT, FIN):
        if n in o:
            met(o, n, max(1, round(o[n] * k)))


def places(o, x0, x1):
    """(début, fin, longueur au début, longueur à la fin) du son entendu entre les images x0 et x1, ou None sans fondu"""
    n = x1 - x0
    return (x0, x1, *(min(o.get(k, 0), n) for k in (DEBUT, FIN))) if n > 0 and a(o) else None


# ---------------------------------------------------------------- la même courbe, en nombres et en formule
def gain(q, f):
    """Force du son à l'image f, de 0 à 1"""
    if not q:
        return 1.0
    x0, x1, n, m = q
    v = math.sin(math.pi / 2 * min(1, max(0, (f - x0) / n))) if n else 1.0
    return v * math.sin(math.pi / 2 * min(1, max(0, (x1 - f) / m))) if m else v


def formule(q, noms=None):
    """Ce qui multiplie le volume dans un pilote. noms : des variables à lire à la place des nombres"""
    x0, x1, n, m = noms or [round(v) for v in q]
    return ("*" + MONTE.format(f"frame-{x0}" if noms or x0 >= 0 else f"frame+{-x0}", n) if q[2] else "") + ("*" + MONTE.format(f"{x1}-frame", m) if q[3] else "")


def accorde(x, d, base, q):
    """Met la bande x et son pilote d'accord avec ces fondus. Une bande qui n'en a jamais eu garde le sien, à la lettre près"""
    q = [float(v) for v in q] if q else None
    if (list(x[SUR]) if SUR in x else None) == q:
        return
    if q:
        x[SUR] = q
    else:
        del x[SUR]
    d.driver.expression = f"({base}){formule(q)}" if q else base


def suivi(x, V, a, b):
    """Les volumes V des images a à b (ou un seul, constant), avec les fondus de la bande"""
    if SUR not in x:
        return V
    q = list(x[SUR])
    return [v * gain(q, f) for v, f in zip(V if len(V) > 1 else V * (b + 1 - a), range(a, b + 1))]


# ---------------------------------------------------------------- écrire le son seul
def _bouge(x, scene, niveau):
    """Le volume de cette bande change-t-il d'une image à l'autre ?"""
    if SUR in x:
        return True
    o = next((o for o in scene.objects if o.get("ak_sid") == x.name), None)
    ad = o.animation_data if o else None
    return bool(ad) and (any(c.data_path == niveau for c in T().curves_of(o)) or any(d.data_path == niveau for d in ad.drivers))


@contextmanager
def ecoute(scene, niveau):
    """Quand il écrit un son seul, Blender ne suit que les volumes qui ont une clé : un pilote y resterait à sa valeur du moment.
    Le temps d'écrire, chaque volume qui bouge reçoit donc une clé, que son pilote recouvre."""
    se, ad = scene.sequence_editor, scene.animation_data
    pris = {d.data_path for d in ad.drivers} if ad else set()
    L = [x for x in se.strips_all if x.type == "SOUND" and not x.mute and f'sequence_editor.strips_all["{x.name}"].volume' in pris and _bouge(x, scene, niveau)] if se else []
    was, f = ad.action if ad else None, scene.frame_current
    for x in L:
        x.keyframe_insert("volume", frame=f)
    try:
        yield
    finally:
        for x in L:
            x.keyframe_delete("volume", frame=f)
        if L and was is None and ad.action:
            tmp, ad.action = ad.action, None
            bpy.data.actions.remove(tmp)
        if L:
            bpy.ops.sound.update_animation_flags()
