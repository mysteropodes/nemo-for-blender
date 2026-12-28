"""Renommer un calque, et le faire suivre dans les expressions qui le citent"""
import re
import bpy
from . import expr_commandes, expr_notes


def cite(text, names, call="layer"):
    """Change les noms cités par layer("…") ou comp("…") dans une expression"""
    return re.sub(r"(\b" + call + r"\s*\(\s*)([\"'])((?:\\.|(?!\2).)*)\2", lambda m: m[1] + m[2] + names.get(m[3].replace("\\" + m[2], m[2]), m[3]).replace(m[2], "\\" + m[2]) + m[2], text)


def follow(names, objs, call="layer"):
    """Les expressions de ces calques citent les nouveaux noms"""
    n = 0
    for o in objs:
        for p, r in expr_notes.recs(o).items():
            t = cite(r["t"], names, call)
            if t != r["t"]:
                on = r.get("on", True)
                expr_commandes.put(o, p, t, comme=r)
                if not on:
                    expr_commandes.switch(o, p, False)
                n += 1
    return n


def rename(pairs):
    """[(calque, dossier ou compo, nouveau nom)] ; deux passes, pour que deux noms puissent s'échanger"""
    old = {x: x.name for x, _n in pairs}
    for k, (x, _n) in enumerate(pairs):
        x.name = f"~{k}~"
    for x, n in pairs:
        x.name = n
    L = {old[x]: x.name for x in old if isinstance(x, bpy.types.Object)}
    C = {old[x]: x.name for x in old if isinstance(x, bpy.types.Scene)}
    for q in (L, C):
        if q:
            follow(q, [o for o in bpy.data.objects if expr_notes.KEY in o], "layer" if q is L else "comp")
    return sum(old[x] != x.name for x in old)
