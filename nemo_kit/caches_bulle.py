"""Les bulles des caches : sur le badge d'un calque qui sert de cache, ceux qui s'en servent ; sur l'icône Cache d'un calque qui en a plusieurs, ses caches"""
from . import bulle, caches_lecture
from .bulle import Line


def users(context, _o, x):
    """x : le calque ou le dossier qui sert de cache"""
    return "Sert de cache à", [Line(o, caches_lecture.title(o), *caches_lecture.words(q)) for o, q in caches_lecture.users(context, x)]


def own(_context, o, _x):
    """Un seul cache se lit déjà dans la colonne : pas de bulle"""
    L = caches_lecture.own(o)
    return "Caches", [Line(x, caches_lecture.title(x), *caches_lecture.words(q, n > 0)) for n, (x, q) in enumerate(L)] if len(L) > 1 else []


def register():
    bulle.reads.update(MASK=users, MATTE=own)


def unregister():
    for k in ("MASK", "MATTE"):
        bulle.reads.pop(k, None)
