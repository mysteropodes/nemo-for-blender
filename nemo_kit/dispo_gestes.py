"""Lâcher quelque chose quelque part : quelle zone de dépôt est visée, et la disposition qui en sort. Que du calcul, rien de Blender.
Ce qu'on tient : ("volet", identifiant), ("onglet", groupe, nom) ou ("zone", nom) — un groupe entier, la compo, la timeline, Kease.
Où on le lâche : {"do": "DANS"} entre deux volets, "ONGLET" dans un groupe, "COTE" contre une zone, "BORD" contre un bord de la fenêtre, "ECHANGE" à la place d'une zone, "FENETRE" dehors."""
import copy
from . import dispo_arbre as arbre
from .dispositions import base, ferme, fenetre, find, groupe, neuf, ou, put

LARGE, HAUT = 280, 220                                  # taille d'un groupe posé à côté de la compo, dessus ou dessous, en points d'interface


def vise(r, x, y, u=1):
    """Dans un rectangle, la zone de dépôt sous la souris : un des quatre côtés, ou "" pour le milieu. Un bord fait un quart de la zone, ni trop mince ni trop large"""
    w, h = max(1, r[2] - r[0]), max(1, r[3] - r[1])
    bx, by = (min(max(q * .25, 26 * u), 150 * u, q * .4) for q in (w, h))
    D = {"gauche": (x - r[0]) / bx, "droite": (r[2] - x) / bx, "bas": (y - r[1]) / by, "haut": (r[3] - y) / by}
    c = min(D, key=D.get)
    return c if D[c] < 1 else ""


def moitie(r, cote, taille=None):
    """Le rectangle que prendrait ce qu'on lâche de ce côté"""
    x0, y0, x1, y1 = r
    if cote in ("gauche", "droite"):
        t = min(taille or 1e9, (x1 - x0) / 2)
        return (x0, y0, x0 + t, y1) if cote == "gauche" else (x1 - t, y0, x1, y1)
    t = min(taille or 1e9, (y1 - y0) / 2)
    return (x0, y0, x1, y0 + t) if cote == "bas" else (x0, y1 - t, x1, y1)


def contenu(d, quoi):
    """Les volets tenus"""
    if quoi[0] == "volet":
        return [quoi[1]]
    return [k for t in d["G"].get(quoi[1], []) if quoi[0] == "zone" or t[0] == quoi[2] for k in t[1]]


def seul(d, quoi):
    """Ce qu'on tient fait-il à lui seul tout son groupe ? Alors c'est la zone entière qui se déplace"""
    if quoi[0] == "zone":
        return quoi[1]
    if quoi[0] == "onglet":
        return quoi[1] if len(d["G"].get(quoi[1], ())) == 1 else None
    g, t, _i = find(d, quoi[1]) or (None, None, 0)
    return g if t and len(t[1]) == 1 and len(d["G"][g]) == 1 else None


def inutile(d, quoi, ou_):
    """Ce dépôt ne changerait rien"""
    z = seul(d, quoi)
    if ou_["do"] in ("COTE", "ECHANGE"):
        return z == ou_["zone"]
    if ou_["do"] == "ONGLET":
        g = quoi[1] if quoi[0] != "volet" else (find(d, quoi[1]) or [None])[0]
        return z == ou_["zone"] or quoi[0] == "zone" and not groupe(quoi[1]) or quoi[0] != "volet" and g == ou_["zone"] and ou_.get("rang") is None
    return ou_["do"] == "DANS" and quoi[0] != "volet"


def taille(d, quoi, cote, contre):
    """La place que prend ce qu'on pose, en points d'interface ; None : la moitié"""
    z, large = seul(d, quoi), cote in ("gauche", "droite")
    if z in ("VIEW", "TIME") or z == "KEASE" and not large:
        return None
    if z == "KEASE":
        return 345
    if contre is None or base(contre) in ("VIEW", "TIME"):
        return LARGE if large else HAUT
    return None


def _groupe(d, quoi):
    """Met ce qu'on tient dans un groupe à lui, et rend son nom"""
    z = seul(d, quoi)
    if z:
        return z
    g = neuf(d)
    _entre(d, quoi, g)
    return g


def _entre(d, quoi, g, rang=None):
    """Fait entrer ce qu'on tient dans un groupe, en onglets"""
    if quoi[0] == "volet":
        n = put(d, quoi[1], g)
        T = [t for t in d["G"][g] if t[0] == n]
    elif quoi[0] == "onglet":
        T = [t for t in d["G"][quoi[1]] if t[0] == quoi[2]]
    else:
        T = list(d["G"][quoi[1]]) if quoi[1] != g else []
    if not T:
        return
    L, de = d["G"][g], d["G"][quoi[1]] if quoi[0] != "volet" else d["G"][g]
    if rang is not None and de is L:
        rang -= sum(1 for t in L[:rang] if t in T)
    for t in T:
        de.remove(t)
    rang = len(L) if rang is None else rang
    L[rang:rang] = T
    d["devant"][g] = T[0][0]


def _arbre(d, w):
    return d["arbre"] if not w else fenetre(d, w)["a"]


def _pose(d, w, n):
    if w:
        fenetre(d, w)["a"] = n
    else:
        d["arbre"] = n


def lache(d, quoi, ou_):
    """La disposition une fois lâché, ou None si rien ne change. ou_["fen"] : la fenêtre visée, « » pour la principale"""
    d, do, w = copy.deepcopy(d), ou_["do"], ou_.get("fen", "")
    if inutile(d, quoi, ou_):
        return None
    if do == "DANS":
        g, tab = ou_["zone"], ou_["onglet"]
        t = next((t for t in d["G"][g] if t[0] == tab), None)
        if t is None:
            return None
        at = t[1].index(ou_["avant"]) if ou_.get("avant") in t[1] else t[1].index(ou_["apres"]) + 1 if ou_.get("apres") in t[1] else len(t[1])
        put(d, quoi[1], g, tab, at)
        d["devant"][g] = tab
        return d
    if do == "ONGLET":
        _entre(d, quoi, ou_["zone"], ou_.get("rang"))
        return d
    if do == "ECHANGE":
        a, b = quoi[1], ou_["zone"]
        v = ou(d, a)
        if v is None:
            return None
        for f in {v, w}:                                # d'une fenêtre à l'autre aussi
            _pose(d, f, arbre.echange(_arbre(d, f), a, b))
        return d
    if do == "FENETRE":
        return detache(d, quoi, ou_.get("r"))
    box = d["boite"] if not w else None
    t = taille(d, quoi, ou_["cote"], ou_.get("zone"))
    if box and t:                                       # au bord d'une petite fenêtre, ou dans une petite zone, jamais plus de la moitié
        q = arbre.rects(_arbre(d, w), (0, 0, *box)).get(ou_["zone"]) if do == "COTE" else (0, 0, *box)
        t = min(t, ((q[2] - q[0]) if ou_["cote"] in ("gauche", "droite") else q[3] - q[1]) / 2)
    k = _groupe(d, quoi)
    if w and _derniere(d, k):
        return None
    if ou(d, k) is not None:
        if w and _arbre(d, w) == k:
            return None
        ferme(d, k)
    d["souvenir"].pop(k, None)
    _pose(d, w, arbre.pose(_arbre(d, w), k, [ou_["zone"]] if do == "COTE" else None, ou_["cote"], t, box))
    return d


def _derniere(d, k):
    """Cette zone est-elle la seule de la fenêtre principale ? Elle doit alors y rester"""
    return arbre.feuilles(d["arbre"]) == [k]


def seule_dans(d, quoi):
    """La fenêtre détachée dont on tient tout le contenu, ou None"""
    z = seul(d, quoi)
    w = ou(d, z) if z else None
    return w if w and arbre.feuilles(fenetre(d, w)["a"]) == [z] else None


def detache(d, quoi, r=None):
    """Dans sa propre fenêtre"""
    w = seule_dans(d, quoi)
    if w:
        fenetre(d, w)["r"] = r or fenetre(d, w)["r"]
        return d                                        # déjà seule dans sa fenêtre : elle se déplace
    if _derniere(d, seul(d, quoi)):
        return None
    de = quoi[1] if quoi[0] == "onglet" else (find(d, quoi[1]) or [None])[0] if quoi[0] == "volet" else quoi[1]
    rang = 99
    if quoi[0] != "zone":
        t = next((t for t in d["G"].get(de, ()) if quoi[0] == "onglet" and t[0] == quoi[2] or quoi[0] == "volet" and quoi[1] in t[1]), None)
        rang = d["G"][de].index(t) if t else 99
    g = _groupe(d, quoi)
    if groupe(g) and g != de:
        d["retour"][g] = [de, rang]
    if ou(d, g) is not None:
        ferme(d, g)
    i = 1
    while fenetre(d, f"W{i}"):
        i += 1
    d["fen"].append({"id": f"W{i}", "a": g, "r": r})
    return d

