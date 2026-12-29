"""L'effet Curseur de frappe : une barre qui clignote juste après la dernière lettre visible du texte. Elle suit la lettre : retapée, déplacée, tournée ou agrandie.
C'est une lettre de plus, ajoutée avant le remplissage : elle prend la matière du texte, son contour et ses ombres"""
from . import fx_pile, fx_table
from .fx_geo import join
from .text_noeuds import A, COL, _named, _store, _tree, inputs

KIND, NAME, MESURE = "frappe", "AK Curseur de frappe", "AK Place des lettres"
PAS, NUM = "ak_pas", "ak_l0"                             # la place que prend chaque lettre, son numéro
SPEC = {q[0]: q for q in fx_table.FX[KIND][3]}
LUS = {"forme": "Forme", "epais": "Épaisseur", "haut": "Hauteur", "ecart": "Écart", "rythme": "Rythme", "opacite": "Opacité", "part": "Part de couleur", "couleur": "Couleur"}
SOCKETS = [*((n, "Color" if k == "couleur" else "Float") for k, n in LUS.items()), ("Taille", "Float"), ("En colonne", "Float")]
BAS, DESSOUS = -.2, -.12                                 # en parts de la taille du texte : le pied de la barre, le trait du dessous


def mine(o):
    """Le numéro de l'effet s'il est allumé, ou None"""
    return next((i for i, k, on in fx_pile.stack(o) if k == KIND and on), None)


# ---------------------------------------------------------------- nœuds
def _place(net, geo, _I):
    """Avant les animateurs, tant que les lettres sont à leur place"""
    from .lettres_noeuds import _advance
    ech = net("ShaderNodeSeparateXYZ", {0: net("GeometryNodeInputInstanceScale").outputs[0]}).outputs[0]       # une lettre d'une autre taille agrandit aussi son curseur
    return _store(net, geo, PAS, net.math("DIVIDE", _advance(net), net.math("MAXIMUM", ech, 1e-4)), "FLOAT")


def _curseur(net, geo, I):
    m = net.math
    part = lambda n: m("MULTIPLY", m("MULTIPLY", I[n], .01), I["Taille"])
    rang = net("GeometryNodeInputIndex").outputs[0]
    vu = m("GREATER_THAN", _named(net, A, "FLOAT"), .1)                                # dès qu'elle commence à paraître : la barre reste devant elle
    fin = net("GeometryNodeFieldMinAndMax", {0: m("SUBTRACT", m("MULTIPLY", vu, m("ADD", rang, 1.0)), 1.0)}, data_type="FLOAT", domain="INSTANCE").outputs["Max"]
    lire = lambda v, kind, i: net("GeometryNodeSampleIndex", {0: geo, 1: v, 2: i}, data_type=kind, domain="INSTANCE").outputs[0]
    fin = lire(fin, "FLOAT", 0)                          # -1 : rien n'est encore tapé, il attend devant la première lettre
    qui, tape = m("MAXIMUM", fin, 0.0), m("GREATER_THAN", fin, -.5)
    avance, colonne = lire(_named(net, PAS, "FLOAT"), "FLOAT", qui), I["En colonne"]
    selon = lambda a, b: m("ADD", m("MULTIPLY", m("SUBTRACT", 1.0, colonne), a), m("MULTIPLY", colonne, b))
    genre = lambda n: m("COMPARE", I["Forme"], float(n), .5)
    barre, trait = genre(0), genre(1)
    large = m("ADD", m("MULTIPLY", barre, part("Épaisseur")), m("MULTIPLY", m("SUBTRACT", 1.0, barre), m("MULTIPLY", I["Taille"], .5)))
    haut = m("ADD", m("MULTIPLY", trait, part("Épaisseur")), m("MULTIPLY", m("SUBTRACT", 1.0, trait), part("Hauteur")))
    pied = m("MULTIPLY", I["Taille"], m("ADD", BAS, m("MULTIPLY", trait, DESSOUS - BAS)))
    plat = m("MAXIMUM", barre, trait)                    # en colonne, il se couche sous la lettre ; devant la première, au-dessus d'elle
    large, haut = selon(large, m("ADD", m("MULTIPLY", barre, part("Hauteur")), m("MULTIPLY", m("SUBTRACT", 1.0, barre), large))), selon(haut, m("ADD", m("MULTIPLY", plat, part("Épaisseur")), m("MULTIPLY", m("SUBTRACT", 1.0, plat), haut)))
    x = selon(m("ADD", m("MULTIPLY", tape, m("ADD", avance, part("Écart"))), m("MULTIPLY", large, .5)), m("MULTIPLY", avance, .5))
    loin = m("ADD", part("Écart"), m("MULTIPLY", haut, .5))
    y = selon(m("ADD", pied, m("MULTIPLY", haut, .5)), m("ADD", m("MULTIPLY", I["Taille"], m("SUBTRACT", 1 + BAS, tape)), m("MULTIPLY", loin, m("SUBTRACT", 1.0, m("MULTIPLY", tape, 2.0)))))
    boite = net("GeometryNodeCurvePrimitiveQuadrilateral", {"Width": large, "Height": haut}).outputs[0]
    boite = net("GeometryNodeSetPosition", {0: boite, "Offset": net.xyz(x, y, 0.0)}).outputs[0]
    lui = net("GeometryNodeGeometryToInstance", {0: boite}).outputs[0]
    lui = net("GeometryNodeSetInstanceTransform", {0: lui, "Transform": lire(net("GeometryNodeInstanceTransform").outputs[0], "FLOAT4X4", qui)}).outputs[0]
    fois = m("MULTIPLY", net("GeometryNodeInputSceneTime").outputs["Seconds"], I["Rythme"])
    allume = m("LESS_THAN", m("FRACT", m("ADD", fois, 1e-4)), .5)
    c, p = net("FunctionNodeSeparateColor", {0: I["Couleur"]}).outputs, m("MULTIPLY", I["Part de couleur"], .01)
    teinte = net("FunctionNodeCombineColor", {**{n: m("MULTIPLY", c[n], p) for n in range(3)}, 3: p}).outputs[0]
    for n, v, kind in ((NUM, m("ADD", lire(net("GeometryNodeFieldMinAndMax", {0: _named(net, NUM, "INT")}, data_type="INT", domain="INSTANCE").outputs["Max"], "INT", 0), 1.0), "INT"),
                       (A, m("MULTIPLY", I["Opacité"], .01), "FLOAT"), (COL, teinte, "FLOAT_COLOR")):
        lui = _store(net, lui, n, v, kind)
    lui = net("GeometryNodeSwitch", {0: m("MAXIMUM", allume, m("LESS_THAN", I["Rythme"], 1e-4)), 2: lui}, input_type="GEOMETRY").outputs[0]
    return join(net, geo, lui)


# ---------------------------------------------------------------- pose sur le calque
def avant(o, add):
    """Une fois les lettres à leur place ; add vient de text_range.build"""
    if mine(o) is not None:
        add(MESURE, _tree("Place des lettres", [], _place))


def pose(o, add):
    """Une fois les lettres animées, avant qu'elles se remplissent"""
    from . import text_vertical
    from .fx_noeuds import drive
    i = mine(o)
    if i is None:
        return
    m, ids = add(NAME, _tree("Curseur de frappe", SOCKETS, _curseur))
    for k, n in LUS.items():
        for c in range(4) if k == "couleur" else (None,):
            drive(o, m, ids[n], fx_pile.prop(i, k), *(() if c is None else (c,)))
    inputs(m)["Taille"].value, inputs(m)["En colonne"].value = o.data.size, float(text_vertical.on(o))


def follow(o):
    """Le texte a changé de taille. Vrai si quelque chose a bougé"""
    m = o.modifiers.get(NAME)
    q = inputs(m)["Taille"] if m and m.node_group else None
    if q is None or abs(q.value - o.data.size) < 1e-6:
        return False
    q.value = o.data.size
    return True
