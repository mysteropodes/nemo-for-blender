"""Texte vertical : les lettres restent droites et descendent l'une sous l'autre, chaque ligne devient une colonne.
C'est un effet « vertical » de la pile du texte : ses écarts ont leurs lignes et leurs clés dans la timeline. Les lettres sont posées avant les animateurs, qui partent donc de leur place en colonne.
Un texte posé sur un tracé suit le tracé : la colonne attend."""
from . import fx_pile, fx_table, text_noeuds

KIND, NAME, DELTA = "vertical", "AK Vertical", "ak_vd"
SPEC = {q[0]: q for q in fx_table.FX[KIND][3]}
SOCKETS = [("Taille", "Float"), ("Écart", "Float"), ("Colonnes", "Float"), ("Sens", "Float"), ("Ancrage", "Float"), ("Appui", "Float"), ("Décalage X", "Float")]


def mine(o):
    """Le numéro de l'effet et s'il est allumé, ou None"""
    return next(((i, on) for i, k, on in fx_pile.stack(o) if k == KIND), None)


def on(o):
    """Ses lettres descendent-elles ?"""
    from .text_path import spec
    q = mine(o) if o.type == "FONT" else None
    return bool(q and q[1]) and spec(o) is None


# ---------------------------------------------------------------- nœuds
def place(net, geo, I):
    """Une lettre par cran, une colonne par ligne. La première lettre garde sa ligne de base ; « Ancrage » dit quelle part de la colonne est au-dessus d'elle.
    « Appui » : la ligne qui ne bouge pas quand on en ajoute une, 0 la première, 1 la dernière"""
    from .text_noeuds import PIV, _named, _store
    m = net.math
    line = _named(net, "ak_l2", "INT")
    ends = lambda v, group: net("GeometryNodeFieldMinAndMax", {0: v, **({1: line} if group else {})}, data_type="FLOAT", domain="INSTANCE").outputs
    own = net("GeometryNodeInputNamedAttribute", {"Name": "ak_sz"}, data_type="FLOAT")       # la taille d'un style de lettres, s'il y en a
    size = net("GeometryNodeSwitch", {0: own.outputs["Exists"], 1: 1.0, 2: own.outputs["Attribute"]}, input_type="FLOAT").outputs[0]
    run = net("GeometryNodeAccumulateField", {"Value": size, "Group ID": line}, data_type="FLOAT", domain="INSTANCE").outputs["Leading"]
    b = net("GeometryNodeInputInstanceBounds", {"Use Radius": False}).outputs                                    # une espace est une lettre vide : elle descend d'un cran
    ink = net("FunctionNodeCompare", {0: net.vec("DISTANCE", b["Min"], b["Max"]), 1: 1e-6}, operation="GREATER_THAN").outputs[0]
    first = ends(run, True)["Min"]
    last = ends(net("GeometryNodeSwitch", {0: ink, 1: first, 2: run}, input_type="FLOAT").outputs[0], True)["Max"]       # sans les espaces du bout, ni le retour à la ligne
    step = m("MULTIPLY", I["Taille"], m("DIVIDE", I["Écart"], 100.0))
    x, y, _z = net("ShaderNodeSeparateXYZ", {0: net("GeometryNodeInputPosition").outputs[0]}).outputs
    middle = net("ShaderNodeSeparateXYZ", {0: _named(net, PIV, "FLOAT_VECTOR")}).outputs[0]
    down = m("SUBTRACT", m("SUBTRACT", run, first), m("MULTIPLY", m("SUBTRACT", last, first), I["Ancrage"]))
    rest = ends(y, False)
    still = m("ADD", m("MULTIPLY", rest["Max"], m("SUBTRACT", 1.0, I["Appui"])), m("MULTIPLY", rest["Min"], I["Appui"]))
    to_y = m("SUBTRACT", still, m("MULTIPLY", down, step))
    way = m("SUBTRACT", m("MULTIPLY", I["Sens"], 2.0), 1.0)                    # 0 : de droite à gauche, 1 : de gauche à droite
    to_x = m("ADD", I["Décalage X"], m("MULTIPLY", m("MULTIPLY", line, way), m("MULTIPLY", I["Taille"], m("DIVIDE", I["Colonnes"], 100.0))))
    geo = _store(net, geo, DELTA, net.xyz(m("SUBTRACT", to_x, middle), m("SUBTRACT", to_y, y), 0.0), "FLOAT_VECTOR")       # mesuré avant de bouger
    move = _named(net, DELTA, "FLOAT_VECTOR")
    geo = _store(net, geo, PIV, net.vec("ADD", _named(net, PIV, "FLOAT_VECTOR"), move), "FLOAT_VECTOR")
    return net("GeometryNodeTranslateInstances", {0: geo, "Translation": move, "Local Space": False}).outputs[0]


def pose(o, add):
    """Le modificateur, juste après les lettres ; add vient de text_range.build"""
    from .fx_noeuds import drive
    if not on(o):
        return
    i = mine(o)[0]
    m, ids = add(NAME, text_noeuds._tree("Texte vertical", SOCKETS, place))
    for k, n in (("v_ecart", "Écart"), ("v_colonne", "Colonnes"), ("v_sens", "Sens")):
        drive(o, m, ids[n], fx_pile.prop(i, k))


def follow(o, facts):
    """La taille et l'alignement du texte arrivent aux nœuds. Vrai si quelque chose a changé"""
    m = o.modifiers.get(NAME)
    if m is None or m.node_group is None:
        return False
    I, moved = text_noeuds.inputs(m), False
    for k, v in (("Taille", facts["Taille"]), ("Décalage X", facts["Décalage X"]), ("Ancrage", {"CENTER": .5, "RIGHT": 1.0}.get(o.data.align_x, 0.0)),
                 ("Appui", {"CENTER": .5, "BOTTOM": 1.0, "BOTTOM_BASELINE": 1.0}.get(o.data.align_y, 0.0))):
        if abs(I[k].value - v) > 1e-6:
            I[k].value, moved = v, True
    return moved
