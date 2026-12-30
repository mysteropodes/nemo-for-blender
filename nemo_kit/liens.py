"""Dessins liés : un seul dessin, posé sur plusieurs images. Le corriger à un endroit le corrige partout. C'est un partage de Blender : il tient sans le kit.
Les réglages d'un intervalle sont rangés dans les traits de son dessin de départ. Un dessin lié ouvre plusieurs intervalles à la fois :
les siens sont alors rangés ici, par image clé, sans quoi l'un écraserait ceux de l'autre."""
import json
from functools import lru_cache
from . import feuille_numeros

BOOK = "ak_liens"                                      # sur le calque : {image clé: {"q": réglages, "suit": SAME, BACK ou rien}}
SAME, BACK = "PAREIL", "RETOUR"                        # l'intervalle reprend celui d'un autre endroit, dans le même sens ou à l'envers
APART = 1_045_000                                      # rangement provisoire, au-delà de celui d'anim2d
_shelf = lru_cache(32)(json.loads)


# ---------------------------------------------------------------- les réglages, image clé par image clé
def notes(d):
    return {int(k): v for k, v in _shelf(d.get(BOOK, "{}")).items()}


def note(d, new):
    """Range {image clé: réglages}, rien pour enlever"""
    C = {str(k): v for k, v in sorted({**notes(d), **new}.items()) if v}
    if C:
        d[BOOK] = json.dumps(C)
    elif BOOK in d:
        del d[BOOK]


def follow(d, move, gone=()):
    """Les réglages et les numéros suivent leur image clé (appelé par anim2d)"""
    feuille_numeros.follow(d, move, gone)
    C = notes(d)
    if C:
        there = set(move.values())
        note(d, {**{k: None for k in C if k in move or k in there or k in gone}, **{move[k]: v for k, v in C.items() if k in move and k not in gone}})


def copied(d, a, b):
    """Le dessin de a vient d'être copié en b : il emmène ses réglages, sans rien suivre"""
    feuille_numeros.follow(d, {}, [b])
    C = notes(d)
    if a in C or b in C:
        note(d, {b: {"q": C[a]["q"]} if a in C else None})


# ---------------------------------------------------------------- les dessins
def who(o):
    """{image clé: ce qui reconnaît son dessin}"""
    out = {}
    for n, lay in enumerate(o.data.layers):
        for f in lay.frames:
            if f.drawing:
                out.setdefault(f.frame_number, []).append((n, f.drawing.as_pointer()))
    return {f: tuple(v) for f, v in out.items()}


def groups(o):
    """{image clé: toutes celles qui ont le même dessin}, pour les dessins liés seulement"""
    W, L = who(o), {}
    for f, w in sorted(W.items()):
        L.setdefault(w, []).append(f)
    return {f: L[w] for f, w in W.items() if len(L[w]) > 1}


def once(frames):
    """Chaque dessin une seule fois, même posé sur plusieurs images : pour qui modifie tout un calque"""
    seen = set()
    for f in frames:
        p = f.drawing.as_pointer() if f.drawing else None
        if p is None or p not in seen:
            seen.add(p)
            yield f


def put(o, a, b):
    """Pose en b le dessin de a, le même et non une copie"""
    for lay in o.data.layers:
        have = {f.frame_number for f in lay.frames}
        if a in have:
            if b in have:
                lay.frames.remove(b)
            lay.frames.copy(a, b, instance_drawing=True)
    note(o.data, {b: None})
    feuille_numeros.follow(o.data, {}, [b])


def free(o, frames):
    """Ces images reprennent chacune leur propre dessin → celles qui étaient liées"""
    out = []
    for k in sorted(frames):
        if k not in groups(o):
            continue
        for lay in o.data.layers:
            if any(f.frame_number == k for f in lay.frames):
                lay.frames.copy(k, APART)
                lay.frames.remove(k)
                lay.frames.move(APART, k)
        feuille_numeros.follow(o.data, {}, [k])         # un dessin à lui : un numéro à lui
        out.append(k)
    return out
