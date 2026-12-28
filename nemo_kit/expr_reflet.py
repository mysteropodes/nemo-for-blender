"""Les expressions des calques d'une compo posée. Leur texte nomme les calques de la compo d'origine et compte dans son temps : c'est là qu'elles se calculent,
et le reflet en reprend le résultat. Seul un exemplaire qui a ses propres réglages exposés calcule les siennes, entre ses reflets à lui."""
import contextlib
import bpy
import numpy as np
from . import comp_lu, dossier
from .expr_notes import E, TEXT, _res, on, rec
from .expr_valeurs import _curve, shape
from .reperes import ROT, in_comp, scenes

_vus = {}                                               # le temps d'un accord : {calque: (sa compo d'origine, les reflets de son exemplaire, a-t-il ses réglages)}


def _souche(o):
    """Ce calque, celui dont il est le reflet, et ainsi de suite à travers les compos posées l'une dans l'autre"""
    out = [o]
    while len(out) < 12 and isinstance(out[-1].get(comp_lu.OF), bpy.types.Object):
        out.append(out[-1][comp_lu.OF])
    return out


def racine(o):
    return _souche(o)[-1]


def oublie():
    _vus.clear()


def _exemplaire(o):
    if o.name not in _vus:
        x, L = racine(o), ()
        for s in scenes(o):
            for k in comp_lu.uses(s):
                c = dossier.folder_any(k)
                if c is not None and o.name in c.all_objects:
                    L = list(c.all_objects)
        _vus[o.name] = next((s for s in scenes(x) if in_comp(s) and s.library is None), None), L, any(comp_lu.HABIT in q for q in L)
    return _vus[o.name]


@contextlib.contextmanager
def chez(s):
    """Les expressions se lisent depuis la compo du contexte : le temps de les calculer, celle-ci"""
    if s == bpy.context.scene:
        yield
        return
    memo = E()._memo
    garde = dict(memo)
    memo.clear()
    try:
        with bpy.context.temp_override(scene=s, view_layer=s.view_layers[0]):
            yield
    finally:
        memo.clear()
        memo.update(garde)


def frere(o, x):
    """Le reflet de x dans le même exemplaire que o ; x lui-même s'il n'y est pas"""
    return next((q for q in _exemplaire(o)[1] if x in _souche(q)), x) if comp_lu.OF in o else x


def suit(o, p):
    """Tient à jour l'expression d'un reflet. Faux si ce n'en est pas un, ou si on vient d'y changer l'expression : elle se calcule alors comme les autres"""
    x = racine(o)
    if x == o:
        return False
    s, _L, regle = _exemplaire(o)
    r, q = rec(o, p), rec(x, p)
    if s is None or not q or not q["on"] or q["t"] != r["t"]:
        return False
    with chez(s):
        E().ensure(x, p)
        if regle:
            E().ensure(o, p, True)
            return True
    if on(x, p) and (x.name, p) in _res:
        _res[o.name, p] = _res[x.name, p]
        if p != TEXT:                                   # un texte se recopie avec son calque
            _reprend(x, o, p)
    return True


def _reprend(x, o, p):
    q, S = "delta_location" if p == "location" else p, [2] if p == ROT else shape(x, p)
    for d in x.animation_data.drivers if x.animation_data else ():
        if d.data_path == q and d.driver.expression == "frame" and (S is None or d.array_index in S) and len(d.keyframe_points):
            co = np.empty(len(d.keyframe_points) * 2, np.float32)
            d.keyframe_points.foreach_get("co", co)
            _curve(o, q, None if S is None else d.array_index, int(round(co[0])), co[1::2])
