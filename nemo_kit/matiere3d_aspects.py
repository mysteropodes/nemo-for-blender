"""Les aspects tout prêts d'un objet 3D : mat, métal, verre, néon… Un aspect n'est qu'un jeu de valeurs de sa matière (fx_table_3d.py)."""
from . import fx, fx_pile, fx_table_3d as table, matiere3d
from .reperes import T


def numero(o):
    """Le numéro de sa matière dans ses effets, ou None"""
    return next((i for i, k, _on in fx_pile.stack(o) if k == "matiere"), None)


def aspect(context, o, cle):
    """Un aspect tout prêt. Ce qui est animé reçoit une clé : on passe d'un aspect à l'autre en douceur"""
    i, d = numero(o), {**table.NEUTRE, **table.ASPECTS[cle][1]}
    neuf = i is None
    if neuf:
        i = fx.add(context, o, "matiere")
        if i is None:
            return None
    la = tuple(o[fx_pile.prop(i, "couleur")])
    if "couleur" in d:
        d["colore"] = 100
    elif neuf or any(max(abs(a - b) for a, b in zip(la, c)) < 1e-4 for c in table.IMPOSEES):       # la couleur venait d'un autre aspect
        d["colore"], d["couleur"] = 0, matiere3d.sienne(o) or la
    for q in table.FX["matiere"][3]:
        if q[0] in d:
            fx.set_param(o, i, q, d[q[0]])
            T().key_if_animated(context, o, fx_pile.path(i, q[0]), None)
    matiere3d.refait(o)
    return i


def porte(o):
    """L'aspect tout prêt que montre cet objet à cette image, ou None s'il a été réglé à la main"""
    i = numero(o)
    if i is None:
        return None
    lu = {q[0]: o.get(fx_pile.prop(i, q[0])) for q in table.FX["matiere"][3]}
    return next((k for k, (_n, d) in table.ASPECTS.items() if all(k2 == "couleur" or lu[k2] is not None and abs(lu[k2] - v) < .01 for k2, v in {**table.NEUTRE, **d}.items())), None)


def muets(o, i):
    """Les réglages qui n'agissent pas en dessin animé, et ceux du dégradé tant qu'il n'y en a pas"""
    utiles = {q[0] for q in fx_pile.params("matiere", o, i)}
    return {q[0] for q in table.FX["matiere"][3]} - utiles | ({"metal", "verre", "irise"} if o.get(fx_pile.prop(i, "rendu")) == 1 else set())


def retire(o):
    """Ses effets de matière s'en vont, avec leurs clés : l'objet reprend la sienne"""
    for i, k, _on in fx_pile.stack(o):
        if k == "matiere":
            fx.save(o, [s for s in fx_pile.stack(o) if s[0] != i])
            fx.drop(o, i)
    matiere3d.refait(o)
