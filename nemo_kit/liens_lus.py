"""Les liens et les expressions simples d'un calque : les lire, les retirer"""
import json
import bpy
from . import anchor, ancre, expr_notes, exprs
from .reperes import T


def notes(o):
    try:
        return json.loads(o.get("ak_links", "{}"))
    except ValueError:
        return {}


def drivers(o, p):
    ad = o.animation_data
    return [d for d in ad.drivers if d.data_path == p and d.driver.expression != "frame"] if ad else []


def remove(o, p, keep=True):
    """Retire l'expression en gardant la valeur du moment"""
    if drivers(o, p) and not expr_notes.rec(o, p):
        v = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).path_resolve(p) if keep else None
        v = v.copy() if hasattr(v, "copy") else v
        o.driver_remove(p)
        if keep:
            try:
                setattr(o, p, v)
            except (AttributeError, TypeError):
                o[p[2:-2]] = v
    exprs.remove(o, p)
    n = notes(o)
    if n.pop(p, None):
        o["ak_links"] = json.dumps(n)
    for fc in T().curves_for(o, p):
        for m in [m for m in fc.modifiers if m.type in expr_notes.MINE]:
            fc.modifiers.remove(m)
    if p == ancre.PATH and keep:
        anchor.rest(o)
    o.update_tag()
