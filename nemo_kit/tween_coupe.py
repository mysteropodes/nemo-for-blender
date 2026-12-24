"""Couper un intervalle : un intermédiaire devient un dessin clé, et chaque moitié garde ses réglages et son bout de trajectoire"""
from . import anim2d, bow, inbetween
from .ease_curve import bezier_ease, points_ease
from .flow import is_flow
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
    """Un intermédiaire devient un dessin clé ; il hérite des réglages de l'intervalle, coupé en deux"""
    if k is None:
        k, e = next(((a, e) for a, e, mid in spans(o)[0] if f in mid), (None, None))
        if k is not None:
            share(o, k, e, [f])
    for lay in o.data.layers:
        for q in lay.frames:
            if q.frame_number == f:
                q.keyframe_type = "KEYFRAME"
                put(q.drawing, OWN, 0)
    if k is not None:
        q = read(o, k)
        q["sig"] = 0
        if q["step"]:
            write(o, f, q)
    anim2d.touch(o)
