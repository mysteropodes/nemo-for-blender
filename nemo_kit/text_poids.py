"""Les nœuds du sélecteur d'un animateur de texte : ce qu'il donne à chaque lettre"""
from .langue import fr
from .text_lu import SPEC
from .text_noeuds import _named


def _out(node):
    return next(s for s in node.outputs if s.enabled)


def _switch(net, i, vals, kind):
    n = net("GeometryNodeIndexSwitch", data_type=kind)
    while len(n.index_switch_items) < len(vals):
        n.index_switch_items.new()
    for s, v in zip([n.inputs[0], *[q for q in n.inputs if q.name.isdigit()]], [i, *vals]):
        net.put(s, v)
    return n.outputs[0]


def poids(net, I):
    """Ce que l'animateur donne à chaque lettre, de -1 à 1 → (poids, son numéro de lettre, de mot ou de ligne, sa ligne)"""
    m, clamp = net.math, lambda v: net("ShaderNodeClamp", {0: v}).outputs[0]
    P = lambda k: m("MULTIPLY", I[fr(SPEC[k][1])], .01)
    pick = lambda i, vals, kind: _switch(net, i, vals, kind)
    lig = _named(net, "ak_l2", "INT")
    unit = pick(I["Selon"], [_named(net, "ak_l0", "INT"), _named(net, "ak_l1", "INT"), lig], "INT")
    count = m("ADD", net("GeometryNodeFieldMinAndMax", {0: unit}, data_type="INT", domain="INSTANCE").outputs["Max"], 1.0)
    luck = net("FunctionNodeRandomValue", {"ID": unit, "Seed": I["Graine"]}, data_type="FLOAT")
    at = net("GeometryNodeSwitch", {0: I["Mélanger"], 1: unit, 2: m("MULTIPLY", _out(luck), m("SUBTRACT", count, 1.0))}, input_type="FLOAT").outputs[0]
    # la plage, en nombre de lettres (formules de Lottie, reprises de Nemo)
    a, b = (m("MULTIPLY", m("ADD", P(k), P("t_decalage")), count) for k in ("t_debut", "t_fin"))
    lo, hi = m("MINIMUM", a, b), m("MAXIMUM", a, b)
    x = clamp(m("DIVIDE", m("SUBTRACT", m("ADD", at, .5), lo), m("MAXIMUM", m("SUBTRACT", hi, lo), 1e-4)))
    two = m("SUBTRACT", m("MULTIPLY", x, 2.0), 1.0)
    square = clamp(m("SUBTRACT", m("MINIMUM", m("ADD", at, 1.0), hi), m("MAXIMUM", at, lo)))
    w = pick(I["Forme"], [square, x, m("SUBTRACT", 1.0, x), m("SUBTRACT", 1.0, m("ABSOLUTE", two)), m("SQRT", m("MAXIMUM", m("SUBTRACT", 1.0, m("MULTIPLY", two, two)), 0.0)),
                          m("MULTIPLY", m("ADD", 1.0, m("COSINE", m("MULTIPLY", two, 3.14159265))), .5)], "FLOAT")
    # lissages : la pente à chaque bout de la courbe, 1 au repos, 0 à 100 %
    d0, d1 = m("SUBTRACT", 1.0, P("t_bas")), m("SUBTRACT", 1.0, P("t_haut"))
    w2, w3 = m("MULTIPLY", w, w), m("MULTIPLY", m("MULTIPLY", w, w), w)
    w = m("ADD", m("ADD", m("MULTIPLY", d0, m("ADD", m("SUBTRACT", w3, m("MULTIPLY", w2, 2.0)), w)), m("MULTIPLY", d1, m("SUBTRACT", w3, w2))), m("SUBTRACT", m("MULTIPLY", w2, 3.0), m("MULTIPLY", w3, 2.0)))
    t = m("MULTIPLY", net("GeometryNodeInputSceneTime").outputs["Seconds"], I[fr(SPEC["t_vitesse"][1])])
    n = net("ShaderNodeTexNoise", {"Vector": net.xyz(m("MULTIPLY", unit, m("MULTIPLY", m("SUBTRACT", 1.0, P("t_correl")), 1.37)), m("MULTIPLY", I["Graine"], 7.31), .5), "W": t, "Scale": 1.0, "Detail": 0.0}, noise_dimensions="4D").outputs[0]
    shake = m("MINIMUM", m("MAXIMUM", m("MULTIPLY", m("SUBTRACT", n, .5), 3.2), -1.0), 1.0)
    w = net("GeometryNodeSwitch", {0: I["Trembler"], 1: w, 2: m("MULTIPLY", w, shake)}, input_type="FLOAT").outputs[0]
    return m("MULTIPLY", w, P("t_quantite")), unit, lig
