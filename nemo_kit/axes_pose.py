"""Les modificateurs d'une police variable sur un calque texte : la part de chaque animateur, puis le mélange des dessins"""
from . import axes_noeuds
from .axes import TETE, arbre, choix
from .langue import fr
from .text_lu import AXES, RANGE, SPEC, WIG, get, used
from .text_poids import poids
from .text_noeuds import _named, _store, _tree, inputs

NOM = "AK Police variable"


def _part(tag):
    def corps(net, geo, I):
        """Un animateur amène l'axe de chaque lettre vers sa valeur, selon le poids de la lettre"""
        w, _u, _l = poids(net, I)
        k = axes_noeuds.PLUS + tag
        deja = _named(net, k, "FLOAT")
        return _store(net, geo, k, net.math("ADD", deja, net.math("MULTIPLY", w, net.math("SUBTRACT", I["Voulu"], net.math("ADD", I["Calque"], deja)))), "FLOAT")
    return corps


PARTS = [(fr(SPEC[k][1]), "Float") for k in RANGE + WIG] + [("Selon", "Int"), ("Forme", "Int"), ("Trembler", "Bool"), ("Mélanger", "Bool"), ("Graine", "Int"), ("Calque", "Float"), ("Voulu", "Float")]


def pose(o, add, animateurs):
    """Les modificateurs, juste après les lettres ; add vient de text_range.build"""
    from . import fx_pile
    from .fx_noeuds import drive
    tags = [t for t in choix(o) if TETE + t in o]
    if not tags:
        return
    for i, _k, on in animateurs:
        for k, t in AXES.items():
            if not on or t not in tags or k not in used(o, i):
                continue
            m, ids = add(f"AK Axe {t} {i}", _tree(f"Axe {t} par lettre", PARTS, _part(t)))
            I = inputs(m)
            for q in RANGE + WIG:
                drive(o, m, ids[fr(SPEC[q][1])], fx_pile.prop(i, q))
            drive(o, m, ids["Voulu"], fx_pile.prop(i, k))
            drive(o, m, ids["Calque"], TETE + t)
            for n, v in (("Selon", int(get(o, i, "by"))), ("Forme", int(get(o, i, "shape"))), ("Trembler", bool(get(o, i, "sel"))), ("Mélanger", bool(get(o, i, "rand"))), ("Graine", int(get(o, i, "seed", 1)))):
                I[n].value = v
    m, ids = add(NOM, arbre(o))
    for t in tags:
        if t in ids:                                    # un axe sans effet sur aucun dessin n'a pas d'entrée
            drive(o, m, ids[t], TETE + t)


def suit(o, faits):
    """Le texte a été retapé ou agrandi → vrai si quelque chose a bougé"""
    m, moved = o.modifiers.get(NOM), False
    if m and m.node_group:
        I = inputs(m)
        for k, v in {**{k: faits[k] for k in axes_noeuds.REPRIS}, "Ancrage": {"CENTER": .5, "RIGHT": 1.0}.get(o.data.align_x, 0.0)}.items():
            if (abs(I[k].value - v) > 1e-6) if isinstance(v, float) else I[k].value != v:
                I[k].value, moved = v, True
    return moved


def perdu(o):
    """La police a changé : le mélange d'avant ne vaut plus"""
    return (NOM in o.modifiers) != bool([t for t in choix(o) if TETE + t in o])
