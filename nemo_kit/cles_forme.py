"""La forme d'une accélération, sans son temps ni sa valeur : chaque poignée est comptée en part de l'intervalle voisin.
Lue sur une clé, elle se repose sur une autre, plus rapide, plus lente ou d'une autre propriété."""
TRONCON = ("interpolation", "easing", "back")
PLAT = 1e-6


def rangees(fc):
    """Les clés de la courbe, dans l'ordre du temps"""
    return sorted(fc.keyframe_points, key=lambda k: k.co.x)


def _cote(k, voisine, sens):
    """Un côté de la clé. Rien de l'autre côté : pas d'accélération à lire"""
    if voisine is None:
        return None
    seg, h, dx, dy = k if sens == "OUT" else voisine, k.handle_right if sens == "OUT" else k.handle_left, voisine.co.x - k.co.x, voisine.co.y - k.co.y
    return {"seg": {n: getattr(seg, n) for n in TRONCON}, "x": (h.x - k.co.x) / dx if abs(dx) > PLAT else 0,
            "y": (h.y - k.co.y) / dy if abs(dy) > PLAT else None}


def lit(L, i):
    """La forme de la clé i de cette liste rangée : ce qui y arrive, ce qui en part"""
    k = L[i]
    return {"IN": _cote(k, L[i - 1] if i else None, "IN"), "OUT": _cote(k, L[i + 1] if i + 1 < len(L) else None, "OUT")}


def lues(fc):
    """{image: forme} de toutes les clés de cette courbe"""
    L = rangees(fc)
    return {round(k.co.x, 3): lit(L, i) for i, k in enumerate(L)}


def bouge(f):
    """Cette clé borne-t-elle un vrai changement ? Un axe immobile n'a pas d'accélération à copier"""
    return any(c and (c["y"] is not None) for c in f.values())


def poignee(k, voisine, sens, c):
    """Remet une poignée à sa part de l'intervalle"""
    d = voisine.co - k.co
    setattr(k, "handle_right" if sens == "OUT" else "handle_left", (k.co.x + c["x"] * d.x, k.co.y + (c["y"] or 0) * d.y))


def pose(L, C):
    """Donne ces formes aux clés d'une courbe. L : ses clés rangées ; C : {rang: forme}. Un côté absent garde le sien"""
    travail = [(i, sens, f[sens]) for sens in ("IN", "OUT") for i, f in C.items() if f[sens] and 0 <= i + (1 if sens == "OUT" else -1) < len(L)]
    for i, sens, c in travail:                          # d'abord les tronçons : un bout que personne ne règle reste droit
        a, b = (L[i], L[i + 1]) if sens == "OUT" else (L[i - 1], L[i])
        if c["seg"]["interpolation"] == "BEZIER" and a.interpolation != "BEZIER":
            for q, cote in (a, "right"), (b, "left"):
                for s in ("left", "right"):
                    if getattr(q, f"handle_{s}_type") == "ALIGNED":
                        setattr(q, f"handle_{s}_type", "FREE")
                setattr(q, f"handle_{cote}_type", "VECTOR")
        for n, v in c["seg"].items():
            setattr(a, n, v)
    for i, sens, c in travail:
        if c["seg"]["interpolation"] == "BEZIER":
            k = L[i]
            for s in ("left", "right"):                 # figée où elle est : l'autre poignée ne doit pas suivre
                if getattr(k, f"handle_{s}_type") != "VECTOR" or s == ("right" if sens == "OUT" else "left"):
                    setattr(k, f"handle_{s}_type", "FREE")
            poignee(k, L[i + (1 if sens == "OUT" else -1)], sens, c)


def valeurs(L, V):
    """Change la valeur de ces clés, {rang: valeur}, en gardant la forme des accélérations autour"""
    F = {i: lit(L, i) for i in {j for i in V for j in (i - 1, i, i + 1) if 0 <= j < len(L)}}
    for i, v in V.items():
        d = v - L[i].co.y
        L[i].co.y = v
        L[i].handle_left.y += d
        L[i].handle_right.y += d
    for i, f in F.items():
        for sens, cote, j in ("IN", "left", i - 1), ("OUT", "right", i + 1):
            if f[sens] and getattr(L[i], f"handle_{cote}_type") in {"FREE", "ALIGNED"}:
                poignee(L[i], L[j], sens, f[sens])
