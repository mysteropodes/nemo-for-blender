"""Couper un intervalle : un intermédiaire devient un dessin clé, et chaque moitié garde ses réglages et son bout de trajectoire.
Tenir et inverser : les réglages suivent les dessins, pour que le recalcul redonne ce qu'on vient de faire"""
from . import anim2d, bow, inbetween, liens
from .ease_curve import bezier_ease, points_ease
from .flow import is_flow
from .jumeaux import by_hand, flipped
from .tween_lu import OWN, put, read, spans, write


def ease_of(q):
    """La courbe de l'intervalle, telle que le calcul s'en sert : part du temps → part du chemin"""
    return points_ease(q["pts"]) if q.get("pts") else bezier_ease(q["curve"])


def share(o, k, e, F):
    """F : les intermédiaires qui deviennent des dessins clés. Chaque morceau garde son bout des trajectoires réglées à la main"""
    q, F = read(o, k), sorted(F)
    if e is None or not q["step"]:
        return
    ease = (lambda t: t) if is_flow(q) else ease_of(q)
    S = [0.0, *(ease((f - k) / (e - k)) for f in F), 1.0]
    for lay in o.data.layers:
        fr = {q.frame_number: q.drawing for q in lay.frames if q.drawing}
        if k not in fr or e not in fr or fr[k].attributes.get(bow.NAMES[0]) is None:
            continue
        A = inbetween.strokes(fr[k])
        L, alone, coats = inbetween.plan(A, inbetween.strokes(fr[e]))
        bare = [(r, bow.marked(q, None), *z) for r, q, *z in alone]                         # un trait seul n'a pas de trajectoire
        V = [bow.read(q) for q in inbetween.between((L, bare, coats), 0.0)]
        for f, a, b in zip((k, *F), S, S[1:]):
            W = [bow.read(q) for q in A] if f == k else V
            if f in fr and len(fr[f].strokes) == len(W):                                    # des traits ajoutés à la main : on ne sait plus qui est qui
                bow.put(fr[f], [bow.cut(v, a, b) if v.any() else v for v in W])


def promote(o, f, k=None):
    """Un intermédiaire devient un dessin clé ; il hérite des réglages de l'intervalle, coupé en deux. Dans un intervalle jumeau, chez tous à la fois"""
    N = liens.notes(o.data)
    same = liens.groups(o).get(f, (f,))
    twins = {q: a for a, _e, mid in spans(o)[0] for q in same if q in mid}
    if k is None or N.get(k, {}).get("suit"):           # le partage des trajectoires se fait une fois, chez celui qui se calcule
        alone = k is None
        f = next((q for q, a in twins.items() if not N.get(a, {}).get("suit")), f)
        k, e = next(((a, e) for a, e, mid in spans(o)[0] if f in mid), (None, None))
        if k is not None and alone:
            share(o, k, e, [f])
    for lay in o.data.layers:
        for q in lay.frames:
            if q.frame_number == f or q.frame_number in twins:
                q.keyframe_type = "KEYFRAME"
                put(q.drawing, OWN, 0)
    if k is not None:
        q = read(o, k)
        q["sig"] = 0
        if q["step"]:
            write(o, f, q)
            for g, a in twins.items():
                if g != f:
                    write(o, g, {**read(o, a), "sig": 0}, N.get(a, {}).get("suit", ""))
    anim2d.touch(o)


def whole(o, mine):
    """Les intervalles calculés dont toutes les images sont dans mine : [(clé, clé suivante, réglages)]"""
    return [(k, e, read(o, k)) for k, e, mid in spans(o)[0] if mid and e is not None and {k, *mid} <= set(mine)]


def held(o, L, move, n):
    """Après « Tenir n images » : un dessin toutes les n images, sinon le recalcul en remettrait un par image"""
    for k, _e, q in L:
        if q["step"]:
            write(o, move.get(k, k), {**q, "step": n, "sig": 0})


def turned(o, L, move, mine):
    """Après « Inverser » : les réglages passent au dessin qui part maintenant, courbe et arc retournés.
    Paires et trajectoires réglées à la main ne se retournent pas : l'intervalle garde ses dessins, et ne se refait plus seul"""
    new = {}
    for k, e, q in L:
        if e not in move or not q["step"]:
            continue
        new[e] = {**flipped(q), "live": q["live"] and not by_hand(o, move[k]), "sig": 0}
    for k in mine:
        q = new.get(k) or {**read(o, move[k]), "step": 0, "live": False, "sig": 0}
        write(o, move[k], q, "" if k in liens.notes(o.data) or move[k] in liens.notes(o.data) else None)
