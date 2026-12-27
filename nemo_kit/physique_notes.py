"""Ce qu'un calque était avant une simulation, noté sur lui : la note suit ses changements de temps et d'ancrage."""
import json

KEEP = "ak_physique_avant"                              # la note : {a: image de départ, p, r: place et angle, k: les clés, avant: la note de la chute d'avant}


def notes(o):
    """Les notes de ce calque, de la dernière chute à la première"""
    d = json.loads(o[KEEP]) if KEEP in o else None
    while d:
        yield d
        d = d.get("avant")


def revise(o, when=None, by=None):
    """Le calque a changé de temps (when : une image → la nouvelle, et le rapport des durées) ou d'ancrage (by : décalage x, y) : les clés notées suivent, pour revenir à leur place"""
    L = list(notes(o))
    for d in L:
        if when:
            f, k = when
            d["a"] = f(d["a"])
            for v in (v for q in d.get("k", ()) for v in q["k"]):
                x = f(v[0])
                v[2], v[4], v[0] = x + (v[2] - v[0]) * k, x + (v[4] - v[0]) * k, x
        if by:
            d["p"] = [d["p"][i] + by[i] for i in (0, 1)]
            for q in d.get("k", ()):
                for v in q["k"] if q["p"] == "location" else ():
                    for n in (1, 3, 5):
                        v[n] += by[q["i"]]
    if L:
        o[KEEP] = json.dumps(L[0])
