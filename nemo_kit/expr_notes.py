"""Les expressions rangées sur un calque, et leurs derniers résultats"""
import json

KEY, TEXT = "ak_exprs", '["ak_texte"]'
_deps, _sig, _res, _off = {}, {}, {}, {}                # (calque, propriété) → ce qu'elle lit, son empreinte, son résultat ; courbure des trajectoires
_held = set()                                           # (calque, propriété) qu'on est en train d'écrire : une faute de frappe garde le dernier résultat bon à l'écran


# ---------------------------------------------------------------- rangement
def recs(o):
    try:
        return json.loads(o.get(KEY, "{}"))
    except (TypeError, ValueError):
        return {}


def rec(o, p):
    return recs(o).get(p) if KEY in o else None


def on(o, p):
    """Cette propriété est-elle commandée par une expression qui marche ?"""
    r = rec(o, p)
    return bool(r and r["on"] and (not r.get("err") or (o.name, p) in _held and (o.name, p) in _res))


def _save(o, R):
    if R:
        o[KEY] = json.dumps(R)
    elif KEY in o:
        del o[KEY]


MINE = {"NOISE", "CYCLES"}


_E = []                                                 # le moteur d'expressions : il s'inscrit ici de lui-même, voir exprs.py


def E():
    """Le moteur d'expressions, pour ceux qu'il lit lui-même : les parents d'un calque, le tracé qu'il suit"""
    return _E[0]
