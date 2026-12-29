"""Le trait qui relie les clés d'une propriété : violet au repos, bleu et plus épais entre deux clés choisies, orange pendant qu'on les tire"""
from . import gestes_dessin
from .style import ACCENT_HI, VIOLET, rgb
from .units import T

TIRE = "FFB86C"                                         # l'orange du repère d'aimantation : ce qui bouge


def choisis(kinds):
    """[(début, fin)] des morceaux dont les deux bouts sont choisis ; ceux qui se suivent n'en font qu'un"""
    out, L = [], sorted(kinds)
    for a, b in zip(L, L[1:]):
        if kinds[a][0] and kinds[b][0]:
            if out and out[-1][1] == a:
                out[-1] = out[-1][0], b
            else:
                out.append((a, b))
    return out


def draw(p, kinds, cy, px):
    """kinds : {image: (choisie ?, ...)}, comme tl_keys.key_shapes"""
    if len(kinds) < 2:
        return
    p.rect(px(min(kinds)), cy - .75, px(max(kinds)), cy + .75, rgb(VIOLET, .55))
    e = T().px(1.75)
    for a, b in choisis(kinds):
        p.rect(px(a), cy - e, px(b), cy + e, rgb(TIRE if gestes_dessin.tire else ACCENT_HI), e)
