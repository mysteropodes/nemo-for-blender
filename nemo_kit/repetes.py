"""Répéter des images et faire l'aller-retour, avec des dessins liés ou des copies ; rendre des dessins indépendants"""
from . import anim2d, jumeaux, liens
from .tween import cut_in
from .tween_lu import read, spans, write


def lay(o, a, b, linked):
    """Pose en b le dessin de a"""
    (liens.put if linked else anim2d.copy_key)(o, a, b)


def cut(o, a, b):
    """Détache les images a à b de ce qui les entoure → leurs images clés"""
    cut_in(o, a)
    if anim2d.after(anim2d.keys(o), b) is not None:
        cut_in(o, b + 1)
    return {k: v for k, v in anim2d.keys(o).items() if a <= k <= b}


def repeat(o, a, b, times, linked):
    """Répète les images a à b à la suite, en poussant le reste"""
    n, ks = b - a + 1, cut(o, a, b)
    N = liens.notes(o.data)
    Q = {k: read(o, k) for k, v in ks.items() if v == "FULL"}
    anim2d.shift(o, b + 1, n * times)
    for i in range(1, times + 1):
        for k in ks:
            lay(o, k, k + n * i, linked)
            if linked and k in Q:
                write(o, k + n * i, {**Q[k], "sig": 0}, N.get(k, {}).get("suit") or liens.SAME)
    anim2d.touch(o)


def back(o, a, b, linked, times=1):
    """Aller-retour : 1-2-3 devient 1-2-3-2-1, autant de fois que demandé, sans doubler le dessin de la jonction.
    Chaque dessin garde sa durée ; un intervalle calculé revient à l'envers → fait"""
    ks = cut(o, a, b)
    last = max(ks)
    if ks[last] == "TWEEN":
        cut_in(o, last)
    mine = {k: (e, mid) for k, e, mid in spans(o)[0] if a <= k <= b}
    P = list(mine)
    if len(P) < 2:
        return False
    hold = {k: min([b + 1, *(f for f in ks if f > k)]) - k for k in P}
    plan, notes, at, end = [], {}, last, b + 1             # [(d'où, où)], réglages des départs, dernière pose posée et première image libre
    for k, e in reversed(list(zip(P, P[1:]))):
        mid = mine[k][1]
        if mid:
            if end - 1 > at:                               # le dessin est tenu : il repart de la dernière image de sa tenue
                plan.append((e, end - 1))
                notes[at] = {**read(o, e), "step": 0, "live": False, "sig": 0}, ""
                at = end - 1
            q = read(o, k)
            notes[at] = {**jumeaux.flipped(q), "sig": 0, "live": q["live"] and (linked or not jumeaux.by_hand(o, k))}, liens.BACK if linked else ""
            plan += [(f, at + e - f) for f in reversed(mid)] + [(k, at + e - k)]
            at = at + e - k
            end = at + (1 if P.index(k) and mine[P[P.index(k) - 1]][1] else hold[k])
        else:
            plan.append((k, end))
            notes.setdefault(at, ({**read(o, e), "step": 0, "live": False, "sig": 0}, ""))
            at, end = end, end + hold[k]
    notes[at] = {**read(o, P[0]), "step": 0, "live": False, "sig": 0}, ""
    anim2d.shift(o, b + 1, end - b - 1)
    for src, f in plan:
        lay(o, src, f, linked)
    for k, (q, suit) in notes.items():
        write(o, k, q, suit if linked or suit else None)
    if times > 1:                                      # un tour va jusqu'à la veille du dernier dessin, qui est aussi le premier du suivant
        repeat(o, a, at - 1, times - 1, linked)
    anim2d.touch(o)
    return True


def free(o, a, b):
    """Les images a à b reprennent chacune leur propre dessin → combien étaient liées"""
    ks = anim2d.keys(o)
    done = liens.free(o, [k for k in ks if a <= k <= b] or [k for k in [anim2d.holder(ks, a)] if k is not None])
    for k in done:
        if liens.notes(o.data).get(k, {}).get("suit"):
            write(o, k, {**read(o, k), "sig": 0}, "")
    if done:
        jumeaux.align(o)
        anim2d.touch(o)
    return len([k for k in done if ks[k] != "TWEEN"]) or len(done)
