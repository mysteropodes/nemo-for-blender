"""Des lettres tirées au hasard à la place des vraies : elles défilent, puis chacune s'arrête sur la bonne"""
import string
from . import fx_pile
from .langue import fr
from .text_lu import RANGE, SPEC, WIG, get, used
from .text_noeuds import PIV, _named, _store, _tree, inputs
from .text_poids import poids

KEY = "t_hasard"
NOM = "AK Hasard "
CADENCE = 12.0                                          # tirages par seconde
REPRIS = ("Police", "Taille")
SOCKETS = [(fr(SPEC[k][1]), "Float") for k in RANGE + WIG] + [("Selon", "Int"), ("Forme", "Int"), ("Trembler", "Bool"), ("Mélanger", "Bool"), ("Graine", "Int"), ("Part", "Float"),
                                                              ("Tirage", "String"), ("Nombre", "Int"), ("Police", "Font"), ("Taille", "Float")]


def tirage(texte):
    """Ce qui défile ressemble au texte : la sorte de signe qu'il a le plus, majuscules, minuscules ou chiffres ; dans une autre écriture, ses propres signes"""
    L = [c for c in texte if not c.isspace()]
    n, q = max((sum(c in q for c in L), q) for q in (string.ascii_uppercase, string.ascii_lowercase, string.digits))
    return q if n else "".join(dict.fromkeys(L)) or "X"


def _hasard(net, geo, I):
    m = net.math
    w, _u, _l = poids(net, I)
    n = _named(net, "ak_l0", "INT")
    sort = lambda graine: next(s for s in net("FunctionNodeRandomValue", {"ID": n, "Seed": graine}, data_type="FLOAT").outputs if s.enabled)
    geo = _store(net, geo, "ak_ha", m("LESS_THAN", m("ADD", sort(m("ADD", I["Graine"], 73.0)), .001), m("MULTIPLY", m("ABSOLUTE", w), m("MULTIPLY", I["Part"], .01001))), "FLOAT")
    b = net("GeometryNodeInputInstanceBounds").outputs
    encre = m("GREATER_THAN", net.vec("DISTANCE", b["Min"], b["Max"]), 1e-5)               # une espace reste une espace
    part = net("GeometryNodeSeparateGeometry", {0: geo, 1: m("MULTIPLY", _named(net, "ak_ha", "FLOAT"), encre)}, domain="INSTANCE").outputs
    # l'alphabet : chaque signe sur sa propre origine, son milieu noté à côté
    abc = net("GeometryNodeStringToCurves", {"String": I["Tirage"], "Font": I["Police"], "Size": I["Taille"]})
    abc.inputs["Pivot Point"].default_value = "Midpoint"
    signes = net("GeometryNodeSetPosition", {0: abc.outputs[0], "Position": net.xyz()}).outputs[0]
    fois = m("FLOOR", m("MULTIPLY", net("GeometryNodeInputSceneTime").outputs["Seconds"], CADENCE))
    rang = m("FLOOR", m("MULTIPLY", sort(m("ADD", m("MULTIPLY", fois, 131.0), I["Graine"])), m("SUBTRACT", I["Nombre"], .001)))
    pts = net("GeometryNodeInstancesToPoints", {0: part[0]}).outputs[0]
    mil = net("GeometryNodeSampleIndex", {0: abc.outputs[0], 1: abc.outputs["Pivot Point"], 2: rang}, data_type="FLOAT_VECTOR", domain="INSTANCE").outputs[0]
    ici = net("GeometryNodeInputPosition").outputs[0]
    ecart = net.vec("MULTIPLY", net.vec("SUBTRACT", net.vec("SUBTRACT", _named(net, PIV, "FLOAT_VECTOR"), ici), mil), (1, 0, 0))          # au milieu de la place de la vraie lettre, sur sa ligne
    pts = net("GeometryNodeSetPosition", {0: pts, "Offset": ecart}).outputs[0]
    faux = net("GeometryNodeInstanceOnPoints", {0: pts, "Instance": signes, "Pick Instance": True, "Instance Index": rang}).outputs[0]
    j = net("GeometryNodeJoinGeometry")
    for g in (faux, part[1]):
        net.tree.links.new(g, j.inputs[0])
    return j.outputs[0]


def _donne(I, faits):
    """→ vrai si quelque chose a changé"""
    t, moved = tirage(faits["Texte"]), False
    for k, v in {**{k: faits[k] for k in REPRIS}, "Tirage": t, "Nombre": len(t)}.items():
        if (abs(I[k].value - v) > 1e-6) if isinstance(v, float) else I[k].value != v:
            I[k].value, moved = v, True
    return moved


def pose(o, add, animateurs, faits):
    """Avant les animateurs, qui bougent ensuite la lettre tirée comme la vraie ; add vient de text_range.build"""
    from .fx_noeuds import drive
    for i, _k, on in animateurs:
        if not on or KEY not in used(o, i):
            continue
        m, ids = add(f"{NOM}{i}", _tree("Lettres au hasard", SOCKETS, _hasard))
        I = inputs(m)
        for q in RANGE + WIG:
            drive(o, m, ids[fr(SPEC[q][1])], fx_pile.prop(i, q))
        drive(o, m, ids["Part"], fx_pile.prop(i, KEY))
        for n, v in (("Selon", int(get(o, i, "by"))), ("Forme", int(get(o, i, "shape"))), ("Trembler", bool(get(o, i, "sel"))), ("Mélanger", bool(get(o, i, "rand"))), ("Graine", int(get(o, i, "seed", 1)))):
            I[n].value = v
        _donne(I, faits)


def suit(o, faits):
    """Le texte a été retapé, sa police changée → vrai si quelque chose a bougé"""
    L = [_donne(inputs(m), faits) for m in o.modifiers if m.name.startswith(NOM) and m.node_group]
    return any(L)
