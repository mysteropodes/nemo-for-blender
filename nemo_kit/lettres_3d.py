"""Les lettres d'un texte qui basculent et avancent en profondeur. Tout se passe dans l'épaisseur, puis le texte est remis à plat avec sa perspective :
il garde ainsi ses contours, ses ombres et sa place dans la pile, dans une compo à plat comme en 3D"""
from . import fx_pile
from .langue import fr
from .text_lu import SPEC, used
from .text_noeuds import PIV, _named, _store, _tree, inputs

KEYS = ("t_rx", "t_ry", "t_z")
MILIEU = "ak_mil"                                       # le milieu du texte au repos : ce qui avance grandit autour de lui
LOIN = 12.0                                             # l'œil, à 1200 pixels du texte


def _milieu(net, geo, _I):
    """Relevé avant tout mouvement, sinon la perspective suivrait les lettres"""
    q = net("GeometryNodeFieldMinAndMax", {0: _named(net, PIV, "FLOAT_VECTOR")}, data_type="FLOAT_VECTOR", domain="INSTANCE").outputs
    return _store(net, geo, MILIEU, net.vec("MULTIPLY", net.vec("ADD", q["Min"], q["Max"]), (.5, .5, 0)), "FLOAT_VECTOR")


def _bascule(net, geo, I):
    """Juste après l'animateur : son poids, son centre et son déplacement sont encore notés sur chaque lettre"""
    m, w = net.math, _named(net, "ak_w", "FLOAT")
    c = net.vec("ADD", _named(net, "ak_c", "FLOAT_VECTOR"), _named(net, "ak_d", "FLOAT_VECTOR"))
    tour = net.xyz(*(m("MULTIPLY", m("RADIANS", I[fr(SPEC[k][1])]), m("MULTIPLY", w, sens)) for k, sens in (("t_rx", 1.0), ("t_ry", -1.0))), 0.0)               # les sens des calques en 3D
    fond = net.xyz(0.0, 0.0, m("MULTIPLY", I[fr(SPEC["t_z"][1])], m("MULTIPLY", w, -.01)))
    for name, v in (("ak_c3", c), ("ak_t3", tour), ("ak_z3", fond)):
        geo = _store(net, geo, name, v, "FLOAT_VECTOR")
    c, tour, fond = (_named(net, n, "FLOAT_VECTOR") for n in ("ak_c3", "ak_t3", "ak_z3"))
    geo = net("GeometryNodeRotateInstances", {0: geo, "Rotation": net("FunctionNodeEulerToRotation", {0: tour}).outputs[0], "Pivot Point": c, "Local Space": False}).outputs[0]
    geo = net("GeometryNodeTranslateInstances", {0: geo, "Translation": fond, "Local Space": False}).outputs[0]
    bras = net("ShaderNodeVectorRotate", {"Vector": _named(net, PIV, "FLOAT_VECTOR"), "Center": c, "Rotation": tour}, rotation_type="EULER_XYZ").outputs[0]
    return _store(net, geo, PIV, net.vec("ADD", bras, fond), "FLOAT_VECTOR")


def _plat(net, geo, _I):
    """La vue en perspective, écrite dans le plan du calque"""
    m, mil = net.math, _named(net, MILIEU, "FLOAT_VECTOR")
    p = net("GeometryNodeInputPosition").outputs[0]
    z = net("ShaderNodeSeparateXYZ", {0: p}).outputs[2]
    k = m("DIVIDE", LOIN, m("MAXIMUM", m("SUBTRACT", LOIN, z), LOIN / 20))
    v = net("ShaderNodeVectorMath", {0: net.vec("SUBTRACT", net.vec("MULTIPLY", p, (1, 1, 0)), mil)}, operation="SCALE")
    net.put(v.inputs["Scale"], k)
    return net("GeometryNodeSetPosition", {0: geo, "Position": net.vec("ADD", mil, v.outputs[0])}).outputs[0]


def wanted(o, i):
    return any(k in KEYS for k in used(o, i))


def avant(o, add, animateurs):
    """Juste après les lettres ; add vient de text_range.build"""
    if any(on and wanted(o, i) for i, _k, on in animateurs):
        add("AK Milieu", _tree("Milieu du texte", [], _milieu))


def apres(o, add, i):
    """Juste après l'animateur i"""
    from .fx_noeuds import drive
    if not wanted(o, i):
        return
    m, ids = add(f"AK Bascule {i}", _tree("Bascule des lettres", [(fr(SPEC[k][1]), "Float") for k in KEYS], _bascule))
    for k in KEYS:
        if k in used(o, i):
            drive(o, m, ids[fr(SPEC[k][1])], fx_pile.prop(i, k))
        else:
            inputs(m)[fr(SPEC[k][1])].value = 0.0


def fin(o, add, animateurs):
    """Une fois les lettres remplies"""
    if any(on and wanted(o, i) for i, _k, on in animateurs):
        add("AK À plat", _tree("Lettres à plat", [], _plat))
