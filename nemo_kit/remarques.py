"""Les commentaires à l'image : leur forme, et comment deux listes se réunissent sans rien perdre. Que du calcul, rien de Blender.
Un commentaire est un dictionnaire : id, image (entier, None pour une remarque générale), texte, auteur, date (ISO, UTC), fait, source (« equipe », « kitsu »…), version, reponses [{id, auteur, texte, date}],
place ([u, v] dans l'image, depuis le coin haut gauche, ou None), traits (notes dessinées : [{teinte, epais, points [u, v, u, v…]}]), teinte (couleur de l'auteur), tour (nombre de retouches), efface.
Deux personnes peuvent écrire en même temps : pour un même commentaire, la retouche la plus récente l'emporte, et les réponses des deux côtés sont gardées. Un commentaire effacé reste noté, sinon il reviendrait de chez l'autre."""
import json
import re
import uuid
from datetime import datetime, timezone

TEXTE, NOM, REPONSES, TRAITS, POINTS, TOUS = 4000, 60, 200, 200, 4000, 5000      # au-delà, on coupe : une liste reçue ne peut pas remplir la mémoire
NEUVES, UN, PLACE, RESTE = 500, 2 ** 18, 2 ** 20, 50              # d'une personne qui ne fait que commenter, pendant un partage : ses remarques, octets d'un commentaire avec ses réponses, octets en tout, réponses qu'elle laisse aux autres sous une remarque qui n'est pas la sienne
TEINTE = re.compile(r"[0-9A-Fa-f]{6}\Z")
TOURS = 10 ** 9


def maintenant():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def numero():
    return uuid.uuid4().hex[:16]


def neuf(texte, image=None, auteur="", source="equipe", teinte="3F6BF5", place=None, traits=(), **plus):
    return propre({"id": numero(), "image": image, "texte": texte, "auteur": auteur, "date": maintenant(), "source": source, "teinte": teinte, "place": place, "traits": list(traits), **plus})


# ---------------------------------------------------------------- vérifier ce qui arrive d'ailleurs
def _mots(v, n):
    """Un texte, sans caractère de commande, coupé à n signes"""
    return "".join(c for c in str(v if v is not None else "")[:n] if c == "\n" or c.isprintable())


def _entier(v, bas=-10 ** 7, haut=10 ** 7):
    return min(haut, max(bas, int(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf") else None


def _nombre(v, bas, haut, sinon):
    return min(haut, max(bas, float(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else sinon


def _teinte(v):
    return v if isinstance(v, str) and TEINTE.match(v) else "3F6BF5"


def _place(v):
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        return None
    return [round(_nombre(x, -4, 5, .5), 5) for x in v]


def _trait(t):
    P = t.get("points") if isinstance(t, dict) else None
    if not isinstance(P, (list, tuple)) or len(P) < 2:
        return None
    P = [round(_nombre(x, -4, 5, 0), 5) for x in P[:POINTS * 2]]
    return {"teinte": _teinte(t.get("teinte")), "epais": _nombre(t.get("epais"), .0005, .2, .004), "points": P[:len(P) // 2 * 2]}


def _reponse(r):
    if not isinstance(r, dict):
        return None
    return {"id": _mots(r.get("id"), 64) or numero(), "auteur": _mots(r.get("auteur"), NOM), "texte": _mots(r.get("texte"), TEXTE), "date": _mots(r.get("date"), 32)}


def _liste(L, f, n):
    return [q for x in (L if isinstance(L, (list, tuple)) else ())[:n] if (q := f(x)) is not None]


def propre(r):
    """Un commentaire venu d'ailleurs, remis dans sa forme : rien d'autre que ce qui est attendu, dans des tailles raisonnables. None s'il n'est pas lisible"""
    if not isinstance(r, dict) or not _mots(r.get("id"), 64):
        return None
    return {"id": _mots(r["id"], 64), "image": _entier(r.get("image")), "texte": _mots(r.get("texte"), TEXTE), "auteur": _mots(r.get("auteur"), NOM), "date": _mots(r.get("date"), 32), "fait": r.get("fait") is True,
            "source": _mots(r.get("source"), 20) or "equipe", "version": _entier(r.get("version")), "reponses": _liste(r.get("reponses"), _reponse, REPONSES), "place": _place(r.get("place")),
            "traits": _liste(r.get("traits"), _trait, TRAITS), "teinte": _teinte(r.get("teinte")), "tour": _entier(r.get("tour"), 0, TOURS) or 0, "efface": r.get("efface") is True}


# ---------------------------------------------------------------- réunir
def _poids(r):
    """Ce qui départage deux versions d'un même commentaire, pareil sur toutes les machines"""
    return r["tour"], r["efface"], json.dumps({k: v for k, v in r.items() if k != "reponses"}, sort_keys=True, ensure_ascii=False)


def reunit(a, b):
    """Deux versions du même commentaire → une seule. L'ordre ne compte pas"""
    haut = max(a, b, key=_poids)
    R = {}
    for q in sorted((*a["reponses"], *b["reponses"]), key=lambda q: json.dumps(q, sort_keys=True, ensure_ascii=False)):
        R[q["id"]] = q
    return {**haut, "reponses": sorted(R.values(), key=lambda q: (q["date"], q["id"]))[:REPONSES]}


def reunis(A, B):
    """Deux listes → une seule, chaque commentaire une fois"""
    D = {}
    for r in (*A, *B):
        D[r["id"]] = reunit(D[r["id"]], r) if r["id"] in D else r
    return range_(D.values())


def range_(L):
    """Dans l'ordre des images ; les remarques générales d'abord"""
    return sorted(L, key=lambda r: (r["image"] is not None, r["image"] or 0, r["date"], r["id"]))[:TOUS]


def remplace(L, source, nouveaux):
    """Tous les commentaires d'une source, remplacés d'un coup ; ceux des autres ne bougent pas. Celui qui n'y est plus reste noté effacé, sinon il reviendrait de chez ceux avec qui l'on travaille"""
    N = [q for x in nouveaux if (q := propre({**x, "source": source})) is not None]
    la = {q["id"] for q in N}
    partis = [r if r["efface"] else change(r, efface=True, texte="", traits=[], reponses=[]) for r in L if r["source"] == source and r["id"] not in la]
    return range_([*(r for r in L if r["source"] != source), *N, *partis])


# ---------------------------------------------------------------- retoucher
def change(r, **k):
    """Le même commentaire, retouché"""
    return propre({**r, **k, "tour": r["tour"] + 1})


def repond(r, auteur, texte):
    """Une réponse de plus. Ce n'est pas une retouche : celle d'un autre, au même moment, n'en efface aucune"""
    return propre({**r, "reponses": [*r["reponses"], {"id": numero(), "auteur": auteur, "texte": texte, "date": maintenant()}]})


def octets(r):
    return len(json.dumps(r, ensure_ascii=False).encode())


def admet(ici, r, siennes, nom, place=PLACE, compo="", fois=1):
    """fois : ses retouches réunies en une. Ce qu'une personne qui ne fait que commenter peut changer : ses propres remarques, la coche « fait », et répondre. ici : la version connue, ou None ;
    siennes : {(compo, numéro): octets ajoutés}, ce qu'elle a déjà écrit pendant ce partage ; un numéro ne vaut que dans sa compo. Le compte ne redescend jamais : alléger une remarque n'efface pas les réponses déjà rangées → le commentaire à prendre (celui d'ici s'il n'y a rien de neuf), ou None"""
    a_elle = ici is None or (compo, r["id"]) in siennes
    if ici is None and len(siennes) >= NEUVES or ici is not None and ici["source"] != "equipe":
        return None
    if a_elle:
        base = {**r, "auteur": nom, "source": "equipe", "tour": min(r["tour"], ici["tour"] + fois if ici else fois - 1)}
    else:
        base = {**ici, "fait": r["fait"], "tour": max(ici["tour"] + (r["fait"] != ici["fait"]), min(r["tour"], ici["tour"] + fois))}
    dites = ici["reponses"] if ici else []
    la = {q["id"] for q in dites}
    libre = REPONSES - len(dites) - (0 if a_elle else RESTE)      # au-delà, elles pousseraient dehors celles des autres
    neuves = [{**q, "auteur": nom} for q in r["reponses"] if q["id"] not in la][:max(0, min(20, libre))]
    out = {**base, "reponses": [*dites, *neuves]}
    if out == ici:
        return ici
    poids = octets(out)
    plus = max(0, poids - (octets(ici) if ici else 0))
    if plus and (poids > UN or sum(siennes.values()) + plus > place):
        return None
    k = (compo, r["id"]) if a_elle else (compo, r["id"], 1)
    if a_elle or plus:
        siennes[k] = siennes.get(k, 0) + plus
    return out


def visibles(L, faits=True):
    return [r for r in L if not r["efface"] and (faits or not r["fait"])]


def lit(texte):
    """La liste écrite dans un projet ; une liste abîmée est vide"""
    try:
        L = json.loads(texte)
    except (ValueError, TypeError, RecursionError):
        return []
    return range_(_liste(L, propre, TOUS))


def ecrit(L):
    return json.dumps(L, ensure_ascii=False, separators=(",", ":"))
