"""Les numéros des dessins, comme sur une feuille d'exposition : rangés sur le calque, image clé par image clé, ils suivent leur dessin quand il change d'image.
Un numéro peut attendre son dessin : la case est encore vide, mais on sait déjà lequel viendra. Rien de Blender ici."""
import json
from functools import lru_cache

BOOK = "ak_numeros"                                     # sur le calque : {image clé: numéro}
_shelf = lru_cache(64)(json.loads)
memo = {}                                               # calque : (ce qu'on y a lu, ses numéros) ; oublié dès qu'un dessin change de nom


def notes(d):
    return {int(k): v for k, v in _shelf(d.get(BOOK, "{}")).items()}


def note(d, new):
    """Range {image clé: numéro}, rien pour enlever"""
    C = {str(k): v for k, v in sorted({**notes(d), **new}.items()) if v}
    if C:
        d[BOOK] = json.dumps(C)
    elif BOOK in d:
        del d[BOOK]


def follow(d, move, gone=()):
    """Les numéros suivent leur image clé ; un dessin remplacé ou enlevé rend le sien (appelé par liens.py et anim2d.py)"""
    C = notes(d)
    if C:
        there = set(move.values())
        note(d, {**{k: None for k in C if k in move or k in there or k in gone}, **{move[k]: v for k, v in C.items() if k in move and k not in gone}})


def entier(t):
    return int(t) if t.isdecimal() else 0


def range_(cases, pris=()):
    """Le numéro de chaque dessin. cases : [(image clé, ce qui reconnaît son dessin, numéro écrit ou « », le dessin est-il fait)] ; pris : ceux qu'on ne redonne pas.
    Le même dessin a partout le même numéro ; un dessin sans numéro prend le premier après le plus grand ; deux dessins de même nom se distinguent par une apostrophe"""
    par, vus = {}, set()
    for _f, q, t, _fait in cases:
        if t and q not in par:
            while t in vus:
                t += "'"
            par[q] = t
            vus.add(t)
    n = max(map(entier, (*vus, *pris)), default=0)
    out = {}
    for f, q, _t, fait in cases:
        if q not in par and fait:
            n += 1
            par[q] = str(n)
        if q in par:
            out[f] = par[q]
    return out
