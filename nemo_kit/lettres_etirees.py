"""Les lettres d'un texte qui s'étirent : en largeur ou en hauteur, ou dans un seul sens avec une traînée qui s'efface.
La traînée garde les traits de la lettre bien droits : une moitié reste en place, l'autre s'éloigne, et l'espace entre les deux se remplit"""
from . import fx_pile
from .fx_geo import join
from .langue import fr
from .text_lu import SPEC, SUITE, used
from .text_noeuds import PIV, _named, _store, _tree, inputs

KEY, ECH = "t_tire", ("t_ex", "t_ey")
VERS, FONDU, RESTE = "ak_trv", "ak_trf", "ak_tr"        # sur la lettre : jusqu'où elle s'étire, part de la traînée qui s'efface ; sur ses points : ce qui se voit encore, à ramener entre 0 et 1
COUPES = 64                                             # sur chaque trait de biais que la coupe traverse


def _echelle(net, geo, I):
    """Juste après l'animateur, dans le sens de la lettre même si elle a tourné. Son poids, son centre et son déplacement sont encore notés dessus"""
    m, w = net.math, _named(net, "ak_w", "FLOAT")
    c = net.vec("ADD", _named(net, "ak_c", "FLOAT_VECTOR"), _named(net, "ak_d", "FLOAT_VECTOR"))
    pose = lambda: net("GeometryNodeInstanceTransform").outputs[0]
    dedans = net("FunctionNodeInvertMatrix", {0: pose()}).outputs[0]
    ici = lambda p: net("FunctionNodeTransformPoint", {0: p, 1: dedans}).outputs[0]
    taille = net.xyz(*(m("ADD", 1.0, m("MULTIPLY", w, m("SUBTRACT", m("MULTIPLY", I[fr(SPEC[k][1])], .01), 1.0))) for k in ECH), 1.0)
    for name, v in (("ak_c4", ici(c)), ("ak_p4", ici(_named(net, PIV, "FLOAT_VECTOR"))), ("ak_t4", taille)):
        geo = _store(net, geo, name, v, "FLOAT_VECTOR")
    c, p, taille = (_named(net, n, "FLOAT_VECTOR") for n in ("ak_c4", "ak_p4", "ak_t4"))
    geo = net("GeometryNodeScaleInstances", {0: geo, "Scale": taille, "Center": c, "Local Space": True}).outputs[0]
    return _store(net, geo, PIV, net("FunctionNodeTransformPoint", {0: p, 1: pose()}).outputs[0], "FLOAT_VECTOR")


def _part(net, geo, I):
    """Juste après l'animateur : ce qu'il ajoute à l'étirement de chaque lettre"""
    m, w = net.math, _named(net, "ak_w", "FLOAT")
    a, d = m("RADIANS", I[fr(SPEC["t_tdir"][1])]), m("MULTIPLY", w, m("MULTIPLY", I[fr(SPEC[KEY][1])], .01))
    geo = _store(net, geo, VERS, net.vec("ADD", _named(net, VERS, "FLOAT_VECTOR"), net.xyz(m("MULTIPLY", d, m("COSINE", a)), m("MULTIPLY", d, m("MULTIPLY", m("SINE", a), -1.0)))), "FLOAT_VECTOR")
    touche = m("GREATER_THAN", m("ABSOLUTE", _named(net, "ak_w", "FLOAT")), 1e-5)
    return _store(net, geo, FONDU, net("GeometryNodeSwitch", {0: touche, 1: _named(net, FONDU, "FLOAT"), 2: m("MULTIPLY", I[fr(SPEC["t_tfond"][1])], .01)}, input_type="FLOAT").outputs[0], "FLOAT")


def _trainee(net, geo, _I, plein=False):
    """Juste avant le remplissage. Les lettres au repos passent telles quelles ; les autres, une par une, sont coupées en leur milieu et étirées"""
    m = net.math
    point = lambda g, n, v: net("GeometryNodeStoreNamedAttribute", {0: g, "Name": n, "Value": v}, data_type="FLOAT", domain="POINT").outputs[0]
    dur = m("GREATER_THAN", net.vec("LENGTH", _named(net, VERS, "FLOAT_VECTOR")), 1e-4)
    q = net("GeometryNodeSeparateGeometry", {0: geo, 1: dur}, domain="INSTANCE").outputs
    calmes = _store(net, q[1], RESTE, 1.0, "FLOAT")
    zone, bout = net("GeometryNodeForeachGeometryElementInput"), net("GeometryNodeForeachGeometryElementOutput")
    zone.pair_with_output(bout)
    bout.domain = "INSTANCE"
    net.tree.links.new(q[0], zone.inputs["Geometry"])
    une = zone.outputs["Element"]
    sien = lambda n, k: net("GeometryNodeSampleIndex", {0: une, 1: _named(net, n, k), 2: 0}, data_type=k, domain="INSTANCE").outputs[0]
    vers, fondu = sien(VERS, "FLOAT_VECTOR"), sien(FONDU, "FLOAT")
    sens, long_ = net.vec("NORMALIZE", vers), net.vec("LENGTH", vers)
    loin = net.vec("DOT_PRODUCT", net("GeometryNodeInputPosition").outputs[0], sens)
    c = net("GeometryNodeRealizeInstances", {0: une}).outputs[0]
    r = net("GeometryNodeResampleCurve", {"Curve": c})
    r.inputs["Mode"].default_value = "Evaluated"
    bord = net("GeometryNodeAttributeStatistic", {0: r.outputs[0], 2: loin}, data_type="FLOAT", domain="POINT").outputs
    coupe = m("MULTIPLY", m("ADD", bord["Min"], bord["Max"]), .5)
    suivant = net("GeometryNodeOffsetPointInCurve", {"Point Index": net("GeometryNodeInputIndex").outputs[0], "Offset": 1}).outputs["Point Index"]
    apres = net("GeometryNodeFieldAtIndex", {"Index": suivant, "Value": loin}, data_type="FLOAT", domain="POINT").outputs[0]
    croise = m("LESS_THAN", m("MULTIPLY", m("SUBTRACT", loin, coupe), m("SUBTRACT", apres, coupe)), 0.0)
    g = net("GeometryNodeSubdivideCurve", {"Curve": r.outputs[0], "Cuts": m("MULTIPLY", croise, float(COUPES))}).outputs[0]
    au_dela = m("GREATER_THAN", loin, coupe)
    pas = net("ShaderNodeVectorMath", {0: vers}, operation="SCALE")
    net.put(pas.inputs["Scale"], au_dela)
    g = net("GeometryNodeSetPosition", {0: g, "Offset": pas.outputs[0]}).outputs[0]
    f = net("GeometryNodeFillCurve", {0: g})
    if plein:
        f.inputs["Fill Rule"].default_value = "Non-Zero"
    fin = m("ADD", bord["Max"], long_)
    g = point(f.outputs[0], RESTE, m("DIVIDE", m("SUBTRACT", fin, loin), m("MAXIMUM", m("MULTIPLY", long_, fondu), 1e-4)))
    net.tree.links.new(g, [s for s in bout.inputs if s.type == "GEOMETRY"][-1])                   # son nom suit la langue de Blender
    return join(net, calmes, [s for s in bout.outputs if s.type == "GEOMETRY"][-1])


def _trainee_pleine(net, geo, I):
    """Une police variable dessine ses lettres en morceaux qui se recouvrent"""
    return _trainee(net, geo, I, True)


def on(o):
    return any(act and k == "texte" and KEY in used(o, i) for i, k, act in fx_pile.stack(o))


def apres(o, add, i):
    """Juste après l'animateur i ; add vient de text_range.build"""
    from .fx_noeuds import drive
    la = used(o, i)
    if any(k in ECH for k in la):
        m, ids = add(f"AK Largeur et hauteur {i}", _tree("Largeur et hauteur des lettres", [(fr(SPEC[k][1]), "Float") for k in ECH], _echelle))
        for k in ECH:
            if k in la:
                drive(o, m, ids[fr(SPEC[k][1])], fx_pile.prop(i, k))
            else:
                inputs(m)[fr(SPEC[k][1])].value = 100.0
    if KEY in la:
        clefs = (KEY, *SUITE[KEY])
        m, ids = add(f"AK Étirement {i}", _tree("Part d'étirement", [(fr(SPEC[k][1]), "Float") for k in clefs], _part))
        for k in clefs:
            drive(o, m, ids[fr(SPEC[k][1])], fx_pile.prop(i, k))


def avant_remplir(o, add, plein):
    if on(o):
        add("AK Traînées", _tree("Traînées des lettres pleines", [], _trainee_pleine) if plein else _tree("Traînées des lettres", [], _trainee))
