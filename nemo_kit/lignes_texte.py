"""Couper un texte en lignes. Le chinois et le japonais s'écrivent sans espaces : on y passe à la ligne entre deux signes, jamais avant une virgule ni après une parenthèse ouverte."""
import re
import textwrap
from .text_field import cells

SERRE = re.compile(r"[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef]")      # écritures sans espaces, et leur ponctuation
COLLE = set("，。、；：？！）》」』】〉”’…％‰℃·")            # reste avec ce qui précède
TIENT = set("（《「『【〈“‘")                             # reste avec ce qui suit


def serre(t):
    return bool(SERRE.search(t))


def morceaux(t):
    """[(morceau qu'une ligne ne coupe pas, une espace le suit ?)]. ‹P›, une touche, ne se coupe pas non plus"""
    out = []
    for mot in re.findall(r"(?:‹[^›]*›|[^\s‹])+", t):
        L = []
        for u in re.findall(r"‹[^›]*›|[^‹]", mot):
            a = L[-1][-1] if L else ""
            if L and (u[0] in COLLE or a in TIENT or not (serre(u) or serre(a))):
                L[-1] += u
            else:
                L.append(u)
        out += [(m, False) for m in L[:-1]] + [(L[-1], True)]
    return out


def lignes(t, n):
    """Le texte en lignes de n cases ; un signe chinois en prend deux"""
    if not serre(t):
        return textwrap.wrap(t, n)
    out, ici, space = [], "", ""
    for m, apres in morceaux(t):
        if ici and cells(ici + space + m) > n:
            out.append(ici)
            ici = space = ""
        ici += space + m
        space = " " * apres
    return out + [ici] * bool(ici)
