"""Les clés qu'un calque avait avant une simulation : rangées avec lui, coupées là où la chute commence, remises quand on enlève la physique."""
from .poses_faites import T_remove
from .reperes import ROT, T

SIDE = (("location", (0, 1)), (ROT, (2,)))              # ce qu'une simulation écrit
KEY = ("interpolation", "easing", "handle_left_type", "handle_right_type", "back", "amplitude", "period")


def curves(o):
    return [fc for p, I in SIDE for fc in list(T().curves_for(o, p)) if fc.array_index in I]


def _simple(m):
    return {p.identifier: getattr(m, p.identifier) for p in m.bl_rna.properties if not p.is_readonly and p.type in {"BOOLEAN", "INT", "FLOAT", "ENUM"} and not getattr(p, "is_array", False) and p.identifier != "active"}


def read(o):
    """Toutes ces courbes, en nombres"""
    return [{"p": fc.data_path, "i": fc.array_index, "bout": fc.extrapolation, "mods": [[m.type, _simple(m)] for m in fc.modifiers],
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
        fc.extrapolation = q["bout"]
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


def cut(o, a):
    """Ce qui précède l'image a reste comme il était ; la suite est libre pour la simulation → les poignées d'arrivée, à rendre à join"""
    left = {}
    for fc in curves(o):
        P = fc.keyframe_points
        if fc.modifiers or not len(P) or P[0].co.x >= a - .01:      # une boucle ou un tremblement s'ajouterait à la chute
            T_remove(o, fc)
            continue
        v = fc.evaluate(a)
        q = next((k for k in P if abs(k.co.x - a) < .01), None) or P.insert(a, v)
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
