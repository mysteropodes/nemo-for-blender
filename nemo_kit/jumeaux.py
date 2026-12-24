"""Intervalles jumeaux : entre deux dessins liés à deux autres, les intermédiaires sont les mêmes. Un seul des deux se calcule, l'autre reprend ses dessins,
dans le même sens (répétition) ou à l'envers (aller-retour). Si l'un change de durée ou de dessin, ils se séparent et chacun garde ses réglages."""
from . import anim2d, bow, liens, ties
from .flow import is_flow
from .liens import BACK, SAME
from .tween_lu import at, get, read, spans, write


def flipped(q):
    """Les réglages d'un intervalle lu à l'envers. q peut n'en contenir qu'une partie"""
    out = dict(q)
    if "curve" in q and q["curve"][0] > -.5:            # enchaîné : pareil dans les deux sens
        a, b, c, d = q["curve"]
        out["curve"] = (1 - c, 1 - d, 1 - a, 1 - b)
    if q.get("pts"):
        P = q["pts"]
        out["pts"] = tuple((*(1 - v for v in (*p[:2], *p[4:6], *p[2:4])), P[max(0, n - 1)][6]) for n, p in reversed(list(enumerate(P))))
    if "arc" in q:
        out["arc"] = -q["arc"]
    return out


def by_hand(o, k):
    """Des paires ou des trajectoires réglées à la main partent de ce dessin : elles ne se retournent pas"""
    return any(v is not None and v.any() for dr in at(o, k) for v in (get(dr, x) for x in (ties.LINK, ties.SENSE, *bow.NAMES)))


def table(o):
    """(intervalles, images clés, réglages rangés, {ce qui reconnaît un intervalle: (clé, clé suivante, intermédiaires)} de ceux qui se calculent)"""
    (L, ks), N, W = spans(o), liens.notes(o.data), liens.who(o)
    return L, N, W, {(W.get(k), W.get(e), e - k): (k, e, mid) for k, e, mid in reversed(L) if e is not None and not N.get(k, {}).get("suit")}


def source(M, W, k, e, way):
    return M.get((W.get(k), W.get(e), e - k) if way == SAME else (W.get(e), W.get(k), e - k)) if e is not None else None


def lead(o, k, e):
    """(clé, clé suivante, à l'envers) de l'intervalle à régler pour changer celui-ci : lui-même s'il ne suit personne"""
    L, N, W, M = table(o)
    way = N.get(k, {}).get("suit")
    m = source(M, W, k, e, way) if way else None
    return (*m[:2], way == BACK) if m else (k, e, False)


def align(o):
    """Les intervalles qui en suivent un autre reprennent ses dessins ; ceux qui n'ont plus personne à suivre deviennent libres → combien ont changé"""
    L, N, W, M = table(o)
    n = 0
    for k, e, mid in L:
        way = N.get(k, {}).get("suit")
        if not way:
            continue
        m = source(M, W, k, e, way)
        if m is None:                                   # plus personne à suivre : il se calcule lui-même, et les suivants le suivent
            q = read(o, k)
            write(o, k, {**q, "live": q["live"] and not (way == BACK and by_hand(o, k)), "sig": 0}, "")
            if e is not None:
                M[(W[k], W[e], e - k)] = k, e, mid
            n += 1
            continue
        a, b, src = m
        want = {k + (f - a if way == SAME else b - f): f for f in src}
        if {f: W[f] for f in mid} != {f: W[g] for f, g in want.items()}:
            anim2d.drop(o, mid)
            for f, g in want.items():
                liens.put(o, g, f)
            n += 1
        q = {**read(o, a), "sig": 0}
        q = flipped(q) if way == BACK else q
        if q != read(o, k):
            write(o, k, q)
    if n:
        anim2d.touch(o)
    return n
