"""Les retraits d'un texte : la première ligne de chaque paragraphe, ses deux bords, et l'espace entre deux paragraphes, en pixels.
Ils s'ajoutent au nœud qui écrit les lettres. Dans un cadre, la première ligne porte de vraies espaces devant elle : elle se coupe au bon mot. Elles s'en vont ensuite, et le numéro de chaque lettre ne change pas."""
from .text_noeuds import PIV, _named, _source, _store, _tree

PX = 100.0                                              # pixels de la compo pour une unité (comp.py)
CLES = ("premier", "gauche", "droite", "avant")          # la première ligne, les deux bords, l'espace entre deux paragraphes
TETE = "ak_par_"                                        # sur le calque, en pixels ; absents : pas de retrait
PRISES = [("Retrait", "Float"), ("Avant", "Float"), ("Ancrage", "Float"), ("Appui", "Float"), ("Justifié", "Float")]
MOST = 200                                              # espaces devant une ligne, au plus


def lit(o, k):
    return float(o.get(TETE + k, 0.0))


def met(o, k, v):
    """Donne ce retrait, ou l'oublie à zéro → vrai s'il faut refaire les nœuds du calque"""
    avant = on(o)
    if abs(v) > 1e-4:
        o[TETE + k] = float(v)
    elif TETE + k in o:
        del o[TETE + k]
    return on(o) != avant


def on(o):
    """Ce texte a-t-il des retraits ? Posé sur un tracé, il n'a qu'une ligne : ils attendent"""
    from .text_path import spec
    return o.type == "FONT" and any(TETE + k in o for k in CLES) and spec(o) is None


def faits(o, base):
    """Ce que ses retraits changent à ce que le texte dit de lui-même (text_range.facts)"""
    if not on(o):
        return base
    a, b, d = lit(o, "gauche") / PX, lit(o, "droite") / PX, o.data
    cadre, cote = base["Cadre L"], {"CENTER": .5, "RIGHT": 1.0}.get(d.align_x, 0.0)
    return {**base, "Cadre L": max(cadre - a - b, d.size * .1) if cadre else 0.0, "Décalage X": base["Décalage X"] + (a if cadre else a * (1 - cote) - b * cote),
            "Retrait": lit(o, "premier") / PX, "Avant": lit(o, "avant") / PX, "Ancrage": cote,
            "Appui": {"CENTER": .5, "BOTTOM": 1.0, "BOTTOM_BASELINE": 1.0}.get(d.align_y, 0.0), "Justifié": {"JUSTIFY": 1.0, "FLUSH": 2.0}.get(d.align_x, 0.0)}


# ---------------------------------------------------------------- nœuds
def _espaces(net, I):
    """→ (la chaîne d'espaces à mettre devant un paragraphe, combien, leur largeur)"""
    m = net.math
    deux = net("GeometryNodeStringToCurves", {"String": "n n", "Font": I["Police"], "Size": I["Taille"], "Character Spacing": I["Approche"], "Word Spacing": I["Mots"]})
    x = net("ShaderNodeSeparateXYZ", {0: net("GeometryNodeInputPosition").outputs[0]}).outputs[0]
    la = lambda i: net("GeometryNodeSampleIndex", {0: deux.outputs[0], 1: x, 2: i}, data_type="FLOAT", domain="INSTANCE").outputs[0]
    une = m("MAXIMUM", m("SUBTRACT", la(2), la(1)), m("MULTIPLY", I["Taille"], .01))
    n = m("MULTIPLY", m("GREATER_THAN", I["Cadre L"], 1e-6), m("ROUND", m("DIVIDE", I["Retrait"], une)))
    n = m("MINIMUM", m("MAXIMUM", n, 0.0), float(MOST))
    return net("FunctionNodeSliceString", {"String": " " * MOST, "Position": 0, "Length": n}).outputs[0], n, m("MULTIPLY", n, une)


def _ecrit(net, geo, I, cut=False):
    m, ecart = net.math, lambda v, g, q: net("GeometryNodeFieldMinAndMax", {0: v, 1: g}, data_type="FLOAT", domain="INSTANCE").outputs[q]
    vide, n, large = _espaces(net, I)
    suite = net("GeometryNodeStringJoin")
    saute = net("FunctionNodeReplaceString", {"String": "\n.", "Find": ".", "Replace": vide}).outputs[0]
    for s in (net("FunctionNodeReplaceString", {"String": I["Texte"], "Find": "\n", "Replace": saute}).outputs[0], vide):         # le dernier branché passe devant
        net.tree.links.new(s, suite.inputs["Strings"])
    texte = suite.outputs[0]
    geo = _source(net, geo, {**I, "Texte": texte}, cut)
    idx, lig = net("GeometryNodeInputIndex").outputs[0], _named(net, "ak_l2", "INT")
    saut = net("FunctionNodeCompare", data_type="STRING", operation="EQUAL")
    net.put(next(s for s in saut.inputs if s.enabled and s.type == "STRING"), net("FunctionNodeSliceString", {"String": texte, "Position": idx, "Length": 1}).outputs[0])
    net.put([s for s in saut.inputs if s.enabled and s.type == "STRING"][1], "\n")
    par = net("GeometryNodeAccumulateField", {"Value": saut.outputs[0]}, data_type="FLOAT", domain="INSTANCE").outputs["Trailing"]
    geo = _store(net, geo, "ak_p", par, "INT")          # le numéro du paragraphe
    par = _named(net, "ak_p", "INT")
    geo = _store(net, geo, "ak_px", m("LESS_THAN", m("SUBTRACT", idx, ecart(idx, par, "Min")), m("SUBTRACT", n, .5)), "FLOAT")        # une espace ajoutée
    neuve = _named(net, "ak_px", "FLOAT")
    x = net("ShaderNodeSeparateXYZ", {0: net("GeometryNodeInputPosition").outputs[0]}).outputs[0]
    tete = m("COMPARE", lig, ecart(lig, par, "Min"), .1)
    pousse = m("MULTIPLY", tete, m("MULTIPLY", m("SUBTRACT", I["Retrait"], large), m("SUBTRACT", 1.0, I["Ancrage"])))
    # une ligne justifiée a étiré ces espaces : elle se resserre entre son retrait et le bord droit
    pleine = m("MULTIPLY", tete, m("ADD", m("MULTIPLY", m("COMPARE", I["Justifié"], 1.0, .1), m("SUBTRACT", 1.0, m("COMPARE", lig, ecart(lig, par, "Max"), .1))), m("COMPARE", I["Justifié"], 2.0, .1)))
    gauche = ecart(x, lig, "Min")
    droite = m("ADD", gauche, I["Cadre L"])
    debut = ecart(m("ADD", x, m("MULTIPLY", neuve, 1e6)), lig, "Min")
    juste = m("DIVIDE", m("SUBTRACT", m("SUBTRACT", droite, gauche), I["Retrait"]), m("MAXIMUM", m("SUBTRACT", droite, debut), 1e-4))
    serre = m("SUBTRACT", m("SUBTRACT", droite, m("MULTIPLY", m("SUBTRACT", droite, x), juste)), x)
    dx = m("ADD", m("MULTIPLY", m("SUBTRACT", 1.0, pleine), pousse), m("MULTIPLY", pleine, serre))
    nb = net("GeometryNodeFieldMinAndMax", {0: par}, data_type="FLOAT", domain="INSTANCE").outputs["Max"]
    dy = m("MULTIPLY", I["Avant"], m("SUBTRACT", m("MULTIPLY", nb, I["Appui"]), par))
    geo = _store(net, geo, "ak_pd", net.xyz(dx, dy, 0.0), "FLOAT_VECTOR")            # mesuré avant de bouger
    d = _named(net, "ak_pd", "FLOAT_VECTOR")
    geo = _store(net, geo, PIV, net.vec("ADD", _named(net, PIV, "FLOAT_VECTOR"), d), "FLOAT_VECTOR")
    geo = net("GeometryNodeTranslateInstances", {0: geo, "Translation": d, "Local Space": False}).outputs[0]
    geo = net("GeometryNodeDeleteGeometry", {0: geo, 1: m("GREATER_THAN", neuve, .5)}, domain="INSTANCE").outputs[0]
    # les lettres et les mots se comptent de nouveau, sans les espaces ajoutées
    geo = _store(net, geo, "ak_l0", idx, "INT")
    mot = _named(net, "ak_l1", "INT")
    avant = net("GeometryNodeFieldAtIndex", {"Index": m("MAXIMUM", m("SUBTRACT", idx, 1.0), 0.0), "Value": mot}, data_type="INT", domain="INSTANCE").outputs[0]
    change = m("SUBTRACT", 1.0, m("COMPARE", mot, avant, .1))
    return _store(net, geo, "ak_l1", net("GeometryNodeAccumulateField", {"Value": change}, data_type="FLOAT", domain="INSTANCE").outputs["Leading"], "INT")


def _coupe(net, geo, I):
    return _ecrit(net, geo, I, True)


def arbre(prises, coupe):
    """Le nœud qui écrit les lettres, avec leurs retraits"""
    return _tree("Texte coupé en paragraphes", prises + PRISES, _coupe) if coupe else _tree("Texte en paragraphes", prises + PRISES, _ecrit)
