"""Ce qu'un calque peut laisser régler : son texte, sa police, ses couleurs, son image, sa place, et les réglages de ses effets. Pour les montrer d'un clic dans l'image (expose_choisir.py). Ne change rien au projet."""
from . import expose, expose_propose as propose, fx_dosage_lu, fx_pile, fx_table
from .expose import COL, IMG, OPA, POL, TXT
from .reperes import ROT

SAUF = {"stroke", "texte"}                              # le contour a déjà sa couleur avec celles du calque


def _pareils(s, c):
    """[(calque, propriété, axe)] : tout ce qui a cette couleur dans la compo"""
    return [(o, p, None) for o in propose._layers(s) for p, v in propose._colors(o) if expose.same([round(x, 3) for x in v[:3]], [round(x, 3) for x in c[:3]]) and not expose.why_not(o, p)]


def _couleurs(s, o):
    out = []
    for p, c in propose._colors(o):
        nom, L = "Couleur" if p == COL else "Couleur du contour", _pareils(s, c)
        if len({q[0] for q in L}) > 1 and (o, p, None) in L:
            L.sort(key=lambda q: (q[0], q[1]) != (o, p))
            out.append((COL, propose.color_name(c), L))
        out.append((COL, nom, [(o, p, None)]))
    return out


def principaux(s, o):
    """[(genre, nom, cibles)] : ce qui sert presque toujours. Une couleur que d'autres calques ont aussi vient d'abord pour eux tous"""
    out = [(p, n, [(o, p, None)]) for p, n in ((TXT, "Texte"), (POL, "Police"), (IMG, "Image")) if expose.raw(o, p) is not None]
    return out + _couleurs(s, o)


def place(o):
    return [(expose.shape(o, p)[0], n, [(o, p, None)]) for p, n in (("location", "Position"), ("scale", "Échelle"), (ROT, "Rotation"), (OPA, "Opacité"))]


def effets(o):
    """[(nom de l'effet, [(genre, nom, cibles)])], sans les réglages qui ne s'exposent pas"""
    out = []
    for i, kind, _on in fx_pile.stack(o):
        if kind in SAUF or kind not in fx_table.FX:
            continue
        L = [(fx_pile.path(i, q[0]), q) for q in fx_dosage_lu.tous(kind, o, i)]
        L = [(expose.shape(o, p)[0], fx_pile.label(o, p), [(o, p, None)]) for p, q in L if expose.raw(o, p) is not None and not expose.why_not(o, p)]
        if L:
            out.append((fx_pile.title(o, i, kind), L))
    return out


def pris(s, L):
    """Le réglage qui commande déjà ces cibles, ou None"""
    o, p, ci = L[0]
    e = expose.find(s, o, p, expose.shape(o, p, ci)[2])
    return e if e is not None and len(expose.live(s, e)) >= len(L) else None


def combien(s, o):
    """Combien de réglages exposés commandent ce calque"""
    return sum(any(c.calque == o for c in e.cibles) for e in s.ak_expose)
