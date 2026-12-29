"""Le chronomètre d'une propriété : une première clé, ou plus aucune"""
from . import anchor, ancre, decor_marques, expr_notes, expr_valeurs, fx, fx_pile, index, reperes, source_text, trace, traj, traj_cles
from .courbes import _drop
from .decor_objets import porte
from .reperes import T


def stopwatch(context, o, p):
    """Chronomètre : pose une première clé, ou efface toutes les clés en gardant la valeur du moment."""
    t = T()
    now = t.here(context, o, p)
    if p == trace.PATH:
        _drop(o, p) if t.curves_for(o, p) else trace.key(o, now)
        return
    if p == source_text.PATH:
        source_text.clear(o) if t.curves_for(o, p) else source_text.key(o, now)
        return
    if p == index.PATH:
        index.watch(o, now)
        return
    if p == ancre.PATH:
        anchor.watch(context, o)
        return
    if t.curves_for(o, p):
        if expr_notes.on(o, p) and p != "location":          # la valeur d'avant l'expression reste
            v = expr_valeurs.raw(o, p, now)
            _drop(o, p)
            for i, w in enumerate(v if isinstance(v, list) else [v]):
                R = expr_notes.recs(o)
                if isinstance(v, list):
                    R[p]["base"][i] = w
                else:
                    R[p]["base"] = w
                expr_notes._save(o, R)
            decor_marques.rafraichit(o)
            return
        v = o.path_resolve(p)
        v = v.copy() if hasattr(v, "copy") else v
        if traj_cles.on(o) and p == "location":
            _drop(o, p)
            traj.forget(o)
            return
        _drop(o, p)
        try:
            setattr(*porte(o, p), v)
        except (AttributeError, TypeError):
            o[p[2:-2]] = v
            decor_marques.rafraichit(o)
        return
    if p == reperes.OPA:
        t.prepare_opacity(o)
    if p.startswith('["fx') and p[2:-2] not in o:       # un réglage arrivé après l'effet, dans un projet d'avant : ni lui ni ses nœuds n'y sont encore
        fx.rebuild(o)
    f = now
    v = expr_valeurs.raw(o, p, f) if expr_notes.on(o, p) and p != "location" else None
    b, q = porte(o, p)
    b.keyframe_insert(q, frame=f)
    fx_pile.hold(o, p, f)
    if v is not None:                                  # la clé porte la valeur d'avant l'expression, pas son résultat
        for fc in t.curves_for(o, p):
            for k in fc.keyframe_points:
                k.co.y = v[fc.array_index] if isinstance(v, list) else v
            fc.update()
