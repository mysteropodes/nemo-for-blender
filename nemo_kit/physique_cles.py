"""Les clés qu'un calque avait avant une simulation : rangées avec lui, coupées là où la chute commence, remises quand on enlève la physique."""
import math
from .poses_faites import T_remove
from .reperes import ROT, T

NET = "AK net"                                         # posé et repris par le flou de bougé (blur.py)
SIDE = (("location", (0, 1)), (ROT, (2,)))              # ce qu'une simulation écrit
KEY = ("interpolation", "easing", "handle_left_type", "handle_right_type", "back", "amplitude", "period")


def curves(o):
    return [fc for p, I in SIDE for fc in list(T().curves_for(o, p)) if fc.array_index in I]


def _simple(m):
    L = [p for p in m.bl_rna.properties if not p.is_readonly and p.type in {"BOOLEAN", "INT", "FLOAT", "ENUM"} and p.identifier != "active"]
    many = lambda p: bool(getattr(p, "is_array", False))
    return {p.identifier: list(getattr(m, p.identifier)) if many(p) else getattr(m, p.identifier) for p in sorted(L, key=many)}      # les listes à la fin : leur longueur dépend des autres réglages


def read(o):
    """Toutes ces courbes, en nombres"""
    return [{"p": fc.data_path, "i": fc.array_index, "bout": fc.extrapolation, "mute": fc.mute, "mods": [[m.type, _simple(m)] for m in fc.modifiers if not m.name.startswith(NET)],
             "k": [[*k.co, *k.handle_left, *k.handle_right, *(getattr(k, n) for n in KEY)] for k in fc.keyframe_points]} for fc in curves(o)]


def drop(o):
    for fc in curves(o):
        T_remove(o, fc)


def restore(o, L):
    """Remet ces courbes à la place de celles d'aujourd'hui"""
    drop(o)
    for q in L:
        if not q["k"]:
            continue
        o.keyframe_insert(q["p"], index=q["i"], frame=q["k"][0][0])
        fc = next(c for c in T().curves_for(o, q["p"]) if c.array_index == q["i"])
        P = fc.keyframe_points
        P.clear()
        P.add(len(q["k"]))
        for k, v in zip(P, q["k"]):
            k.co = v[:2]
            for n, x in zip(KEY, v[6:]):
                setattr(k, n, x)
        for k, v in zip(P, q["k"]):
            k.handle_left, k.handle_right = v[2:4], v[4:6]
        fc.extrapolation, fc.mute = q["bout"], q.get("mute", False)
        while fc.modifiers:                             # « keyframe_insert » a pu en trouver
            fc.modifiers.remove(fc.modifiers[0])
        for kind, d in q["mods"]:
            m = fc.modifiers.new(kind)
            for n, x in d.items():
                try:
                    setattr(m, n, x)
                except (AttributeError, TypeError):
                    pass
        fc.update()


def _written(fc, V):
    """La courbe devient ces valeurs, image par image"""
    P = fc.keyframe_points
    P.clear()
    P.add(len(V))
    for k, v in zip(P, V):
        k.co, k.interpolation = v, "LINEAR"
        k.handle_left_type = k.handle_right_type = "VECTOR"


def _eased(fc, a):
    """Un rebond ou un élastique coupé au milieu changerait d'allure : ce segment-là s'écrit image par image, jusqu'à l'image a"""
    P = fc.keyframe_points
    k = next((k for k, n in zip(P, P[1:]) if k.co.x < a - .01 and n.co.x > a + .01), None)
    if k is None or k.interpolation in {"CONSTANT", "LINEAR", "BEZIER"}:
        return
    x = k.co.x
    V = [(f, fc.evaluate(f)) for f in range(math.floor(x) + 1, a + 1)]
    k.interpolation = "LINEAR"
    for f, v in V:
        P.insert(f, v).interpolation = "LINEAR"


def cut(o, a, first):
    """Ce qui précède l'image a reste comme il était ; la suite est libre pour la simulation → les poignées d'arrivée, à rendre à join"""
    left = {}
    for fc in curves(o):
        P = fc.keyframe_points
        for m in [m for m in fc.modifiers if m.name.startswith(NET)]:
            fc.modifiers.remove(m)
        if len(P) and any(not m.mute for m in fc.modifiers) and first < a and not fc.mute:      # une boucle ou un tremblement s'ajouterait à la chute : ce qu'il donnait avant elle s'écrit image par image
            V = [(f, fc.evaluate(f)) for f in range(first, a + 1)]
            while fc.modifiers:
                fc.modifiers.remove(fc.modifiers[0])
            _written(fc, V)
        if fc.mute or not len(P) or P[0].co.x >= a - .01 and fc.extrapolation != "LINEAR":
            T_remove(o, fc)
            continue
        while fc.modifiers:
            fc.modifiers.remove(fc.modifiers[0])
        here = fc.evaluate(a)
        if fc.extrapolation == "LINEAR":                # il arrivait et repartait tout droit : ces deux bouts deviennent des clés
            for k in (P[0], P[-1]):
                k.handle_left_type = k.handle_right_type = "FREE"
            v = fc.evaluate(first)
            if P[-1].co.x < a - .01:
                P[-1].interpolation = "LINEAR"
            if P[0].co.x > first:
                P.insert(first, v).interpolation = "LINEAR"
        fc.extrapolation = "CONSTANT"                   # la chute finie, il ne repart pas tout droit
        _eased(fc, a)
        q = next((k for k in P if abs(k.co.x - a) < .01), None) or P.insert(a, here)
        q.handle_left_type = q.handle_right_type = "FREE"
        left[fc.data_path, fc.array_index] = list(q.handle_left)
        for n in reversed(range(len(P))):
            if P[n].co.x > a + .01:
                P.remove(P[n], fast=True)
        fc.update()
    return left


def join(o, a, left):
    """La clé où la chute commence garde l'arrivée du mouvement d'avant"""
    for fc in curves(o):
        h = left.get((fc.data_path, fc.array_index))
        q = next((k for k in fc.keyframe_points if abs(k.co.x - a) < .01), None)
        if h and q:
            q.handle_left_type, q.handle_left = "FREE", h
            fc.update()
