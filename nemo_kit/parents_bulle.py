"""La bulle de l'icône Parent : les parents d'un calque, la part de chacun, celui qui commande et la chaîne au-dessus"""
from . import bulle, parents_lecture
from .bulle import Line


def read(_context, o, _x):
    out = [Line(p, n, f"{round(v)} %", what, lead) for p, n, v, what, lead in parents_lecture.parents(o)]
    return "Parents", out + [Line(p, parents_lecture.title(p), up=True) for p in parents_lecture.above(o)]


def register():
    bulle.reads["PARENT"] = read


def unregister():
    bulle.reads.pop("PARENT", None)
