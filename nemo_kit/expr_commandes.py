"""Écrire, couper, figer une expression"""
import random
import re
import bpy
from . import anchor, ancre, expr_3d, expr_actif, js
from .decor_marques import rafraichit
from .expr_notes import TEXT, _held, _res, _save, _sig, rec, recs
from .expr_valeurs import base, shape, write
from .exprs import _memo, bake, ensure, remove
from .reperes import OPA, ROT, T


# ---------------------------------------------------------------- commandes
def put(o, p, text, hold=False, comme=None):
    """Écrit l'expression. Rend le message d'erreur, ou rien. hold : on est en train de taper, une faute ne fait pas sauter l'image.
    comme : l'expression qu'on recopie ou qu'on recalcule. Écrite avant la 0.8.7, elle n'a pas de marque « v » et garde les calculs d'alors ; 1 : la 0.8.7 (voir expr_actif)"""
    from . import liens_lus
    if not js.available():
        return "Le moteur JavaScript manque à cette installation : seules les expressions simples marchent"
    non = expr_3d.refus(o, p)
    if non:
        return non
    text = re.sub(r"\bvaleur\b", "value", text)
    R = recs(o)
    if p not in R:
        liens_lus.remove(o, p)
        if p == OPA:
            T().prepare_opacity(o)
        if p == TEXT:
            o["ak_texte"] = o.get("ak_texte", 0.0)
        if p == ancre.PATH:
            anchor.ensure(o)
        loin = expr_3d.fiche(o, bpy.context.scene)
        R[p] = {"seed": random.randrange(9973), "base": None if p == "location" and not loin else base(o, p), **loin}
    was = R[p] if comme is None else comme
    v = expr_actif.JUSTE if comme is None and (text != was.get("t") or was.get("err")) else was.get("v")
    if v:
        R[p]["v"] = v
    else:
        R[p].pop("v", None)
    R[p] |= {"t": text, "on": True}
    R[p].pop("err", None)
    _save(o, R)
    _memo.clear()
    if hold:
        _held.add((o.name, p))
    else:
        _held.discard((o.name, p))
        _res.pop((o.name, p), None)
    _sig.pop((o.name, p), None)
    bake(o, p)
    rafraichit(o)
    r = rec(o, p)
    return (f"Ligne {r['line']} : " if r.get("line") else "") + r["err"] if r.get("err") else None


def restore(o, p, r):
    """Rend l'expression telle qu'elle était, ou l'enlève (r vide)"""
    _held.discard((o.name, p))
    if not r:
        remove(o, p)
        return
    R = recs(o)
    R[p] = r
    _save(o, R)
    _memo.clear()
    for D in (_res, _sig):
        D.pop((o.name, p), None)
    bake(o, p) if r["on"] else write(o, p, r)
    rafraichit(o)


def switch(o, p, yes=None):
    """L'interrupteur « = » : éteinte, l'expression reste écrite mais ne commande plus"""
    R = recs(o)
    R[p]["on"] = not R[p]["on"] if yes is None else yes
    R[p].pop("err", None)
    _save(o, R)
    _memo.clear()
    if R[p]["on"]:
        _res.pop((o.name, p), None)
        bake(o, p)
    else:
        write(o, p, R[p])
    rafraichit(o)


def freeze(o, p):
    """Convertir l'expression en images clés : une clé par image, là où la valeur change"""
    ensure(o, p)
    k = (o.name, p)
    if k not in _res or p == TEXT:
        return 0
    f0, rows = _res[k]
    s = bpy.context.scene
    rows = [list(v) if isinstance(v, list) else v for v in rows[:s.frame_end - s.frame_start + 1]]
    S = shape(o, p) if p == ROT and shape(o, p) else [2] if p == ROT else [0, 1, 2] if p in {"location", "scale"} else S_all(o, p)
    for fc in [c for c in T().curves_for(o, p) if S == [None] or c.array_index in S]:       # d'une rotation, l'expression ne donne que celle dans le plan
        T().drop_curve(expr_3d.bloc(o, p)[0], fc) if hasattr(T(), "drop_curve") else _drop(o, fc)
    remove(o, p)
    if p == "location":
        from . import traj, traj_cles
        if traj_cles.on(o):                             # sans trajectoire courbe, rien à ranger
            traj.forget(o)
    calque, chemin, (o, p) = o, p, expr_3d.bloc(o, p)
    for i in S:
        Y = [v if i is None else v[i] for v in rows]
        o.keyframe_insert(p, index=-1 if i is None else i, frame=f0)
        fc = next(c for c in T().curves_for(calque, chemin) if i is None or c.array_index == i)
        P = fc.keyframe_points
        P.clear()
        P.add(len(Y))
        P.foreach_set("co", [w for n, y in enumerate(Y) for w in (f0 + n, y)])
        P.foreach_set("interpolation", [1] * len(Y))
        fc.update()
    rafraichit(calque)
    return len(rows)


def S_all(o, p):
    v = o.path_resolve(p)
    return list(range(len(v))) if hasattr(v, "__len__") else [None]


def _drop(o, fc):
    from .courbes import _drop as drop
    drop(o, fc.data_path, fc.array_index)
