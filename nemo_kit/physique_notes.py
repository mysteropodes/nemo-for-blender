"""Ce qu'un calque était avant une simulation, noté sur lui : la note suit ses changements de temps et d'ancrage."""
import json
import math

KEEP = "ak_physique_avant"                              # la note : {a: image de départ, p, r: place et angle, k: les clés, avant: la note de la chute d'avant}


def notes(o):
    """Les notes de ce calque, de la dernière chute à la première"""
    d = json.loads(o[KEEP]) if KEEP in o else None
    while d:
        yield d
        d = d.get("avant")


def revise(o, when=None, by=None, turn=0.0):
    """Le calque a changé de temps (when : une image → la nouvelle, et le rapport des durées) ou d'ancrage (by : décalage x, y, vu à l'angle turn ; sans angle, un simple déplacement) : les clés notées suivent, pour revenir à leur place"""
    L = list(notes(o))
    for d in L:
        if when:
            f, k = when
            d["a"] = f(d["a"])
            for v in (v for q in d.get("k", ()) for v in q["k"]):
                x = f(v[0])
                v[2], v[4], v[0] = x + (v[2] - v[0]) * k, x + (v[4] - v[0]) * k, x
        if by:
            a = 0.0 if turn is None else d["r"] - turn
            c, s = math.cos(a), math.sin(a)      # la note n'a pas l'angle d'aujourd'hui : le même décalage du dessin y va ailleurs
            by_ = by[0] * c - by[1] * s, by[0] * s + by[1] * c
            d["p"] = [d["p"][i] + by_[i] for i in (0, 1)]
            for q in d.get("k", ()):
                for v in q["k"] if q["p"] == "location" else ():
                    for n in (1, 3, 5):
                        v[n] += by_[q["i"]]
    if L:
        o[KEEP] = json.dumps(L[0])
