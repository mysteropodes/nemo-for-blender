"""Travailler à plusieurs dans le bac à sable d'Edit : vérifier ce qui arrive. Un message, un plan entier ou une souris n'en sort qu'avec ses champs connus, des nombres bornés et des textes coupés."""
import json
import re
from . import edit_plan as plan, remarques

NUMERO, COMPO, FICHE = re.compile(r"[zelkn][0-9]{1,8}(_[0-9]{1,6})?"), re.compile(r"[0-9a-f]{12}"), re.compile(r"[0-9a-f]{16}")
MAXI, LOIN = 3000, 1e7                                  # éléments par message ; points du plan
ZONES = 400                                             # zones, au plus, dans un bac à sable commun
SORTES = {"I": "images", "S": "sounds"}
SOURCES = {"FILE", "MOVIE", "SEQUENCE"}
TEXTE = "ak_plan"                                       # voir edit_range.py


# ---------------------------------------------------------------- vérifier ce qui arrive
def _x(v, a=-LOIN, b=LOIN):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError("nombre refusé")
    return max(a, min(b, v)) if v == v else a


def _id(i, genres="zelkn"):
    if not isinstance(i, str) or not NUMERO.fullmatch(i) or i[0] not in genres:
        raise ValueError("numéro refusé")
    return i


def _mots(v, n):
    return remarques._mots(v, n)


def element(o):
    """Un élément du plan, avec ses seuls champs connus"""
    g = _id(o["id"])[0]
    if g == "l":
        if o["k"] not in plan.TRANS:
            raise ValueError("transition refusée")
        return {"id": o["id"], "a": _id(o["a"], "e"), "b": _id(o["b"], "e"), "k": o["k"], "d": _x(o["d"], 0, 60)}
    q = {"id": o["id"], "x": _x(o["x"]), "y": _x(o["y"])}
    if g in "zn":
        q.update(w=_x(o["w"], 20), h=_x(o["h"], 20))
    if g == "z":
        q.update(n=_mots(o["n"], 200), compo=int(bool(o["compo"])))
    elif g == "n":
        q["t"] = _mots(o["t"], 2000)
    elif g == "k" and o.get("muet"):
        q["muet"] = 1
    return q


def _but(b):
    """Ce que montre un élément : une compo, un fichier annoncé, ou un média rangé dans le projet"""
    if b is None:
        return None
    if b[0] == "c" and COMPO.fullmatch(b[1]):
        return ["c", b[1]]
    if b[0] == "m" and FICHE.fullmatch(b[1]) and b[3] in SORTES and b[4] in SOURCES:
        return ["m", b[1], str(b[2])[:255], b[3], b[4]]
    if b[0] == "p" and b[1] in SORTES:
        return ["p", b[1], str(b[2])[:255]]
    raise ValueError("média refusé")


def propre(m):
    """Le message dans la forme attendue ; lève une erreur sinon"""
    if len(m["o"]) + len(m["x"]) > MAXI:
        raise ValueError("trop d'éléments")
    if any(o["id"][0] == "e" and b is not None and b[0] != "c" for o, b in m["o"]):
        raise ValueError("un montage ne montre qu'une compo")
    out = {"t": "bac", "de": int(m.get("de", 0)), "o": [[element(o), _but(b)] for o, b in m["o"]], "x": [_id(i) for i in m["x"]], "k": int(m.get("k", 0))}
    if m.get("a"):
        out["a"] = [int(v) for v in m["a"][:2]]
    if "medias" in m:
        out["medias"] = m["medias"]
    return out


def compte(i):
    """Où en est la numérotation après cet élément. Un numéro démesuré ne compte pas : il ne resterait plus de place pour les suivants"""
    n = int(i[1:].split("_")[0])
    return n if n < 10 ** 7 else 0


# ---------------------------------------------------------------- un projet entier
def plan_sur(texte):
    """Le plan d'un projet reçu, sans rien que le kit n'y aurait écrit"""
    d, vus = plan.vide(), set()
    try:
        lu = json.loads(texte)
        for L in plan.GENRES.values():
            for o in lu.get(L, ()):
                try:
                    q = element(o)
                except (KeyError, TypeError, ValueError):
                    continue
                if plan.GENRES[q["id"][0]] == L and q["id"] not in vus and (L != "zones" or len(d[L]) < ZONES):
                    vus.add(q["id"])
                    d[L].append(q)
        d["n"] = max([0, *(compte(o["id"]) for L in plan.GENRES.values() for o in d[L])])
    except (AttributeError, TypeError, ValueError, RecursionError):
        return plan.vide()
    ici = {o["id"] for o in d["edits"]}
    d["liens"] = [q for q in d["liens"] if q["a"] in ici and q["b"] in ici]
    return d


def desarme(L, entier=False):
    """entier : le projet qu'on rejoint, son plan est vérifié. Sinon un colis de calques : il n'apporte jamais de plan"""
    for x in L:
        if TEXTE in x:
            if entier and isinstance(x[TEXTE], str):
                x[TEXTE] = json.dumps(plan_sur(x[TEXTE]), ensure_ascii=False)
            else:
                del x[TEXTE]


# ---------------------------------------------------------------- la main des autres
def main(v):
    """Où est quelqu'un dans le bac à sable, tel qu'il le dit : sa souris, ce qu'il a choisi, ce qu'il tient"""
    if not isinstance(v, dict):
        return None
    out = {"s": [_id(i) for i in v.get("s", ())[:100]], "g": [[_id(i, "zekn"), _x(x), _x(y)] for i, x, y in v.get("g", ())[:200]]}
    if v.get("p"):
        x, y = v["p"]
        out["p"] = [_x(x), _x(y)]
    if v.get("m"):
        i, t, r, f = v["m"]
        out["m"] = [_id(i, "ez"), _x(t, 0), _x(r, -1, 200), _x(f, -5, 5)]
    if v.get("l"):
        out["l"] = _id(v["l"], "e")
    return out
