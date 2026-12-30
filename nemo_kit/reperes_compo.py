"""Les repères de la compo : leur place, en pixels ou en pourcentage, et leur couleur.
« ak_guides » garde ce que toutes les versions du kit savent lire, l'axe et les pixels. Ce qui s'y ajoute est à côté, dans « ak_reperes » : un vieux projet et un vieux kit n'y perdent rien."""
import json

BLEU = "19B5FE"
VIEUX, PLUS = "ak_guides", "ak_reperes"


def _json(s, k):
    try:
        v = json.loads(s.get(k, "[]"))
        return v if isinstance(v, list) else []
    except (TypeError, ValueError):
        return []


def cote(s, axe):
    return s.render.resolution_x if axe == "x" else s.render.resolution_y


def place(s, axe, pour):
    """Un pourcentage de la compo, en pixels"""
    v = round(pour * cote(s, axe) / 100, 2)
    return int(v) if v == int(v) else v


def tous(s):
    """[{"axe": "x" ou "y", "px", "pc": pourcentage ou None, "couleur"}]"""
    L = [q for q in _json(s, VIEUX) if isinstance(q, list) and len(q) > 1 and q[0] in ("x", "y")]
    D = [q for q in _json(s, PLUS) if isinstance(q, dict)]
    out = []
    for a, v in (q[:2] for q in L):
        k = next((i for i, q in enumerate(D) if q.get("axe") == a and q.get("px") == v), None)       # un kit d'avant a pu en ajouter, en ôter, en bouger
        d = D.pop(k) if k is not None else {}
        p = d.get("pc")
        out.append({"axe": a, "px": v if p is None else place(s, a, p), "pc": p, "couleur": d.get("couleur", BLEU)})
    return out


def garde(s, L):
    s[VIEUX] = json.dumps([[q["axe"], q["px"]] for q in L])
    D = [q for q in L if q["pc"] is not None or q["couleur"] != BLEU]
    if D:
        s[PLUS] = json.dumps(D)
    elif PLUS in s:
        del s[PLUS]


def neuf(axe, px, pour=None, couleur=BLEU):
    return {"axe": axe, "px": px, "pc": pour, "couleur": couleur}


def bouge(s, q, px, rond=False):
    """Le même repère, ailleurs. Celui qui est en pourcentage le reste"""
    if q["pc"] is None:
        return {**q, "px": round(px / 10) * 10 if rond else round(px)}
    p = px / cote(s, q["axe"]) * 100
    p = round(p / 5) * 5 if rond else round(p, 1)
    return {**q, "pc": p, "px": place(s, q["axe"], p)}


def dit(q):
    """« X : 480 px », « Y : 33.3 % »"""
    return f"{q['axe'].upper()} : {q['px']:g} px" if q["pc"] is None else f"{q['axe'].upper()} : {q["pc"]:g} %"
