"""Le contour progressif à largeur variable : la largeur se règle point par point, elle passe de l'une à l'autre le long du tracé.
Elle est rangée dans l'inclinaison des points du tracé, dont une forme à plat ne se sert pas : copiée, annulée et animée avec lui."""
import json
from . import fx_pile
from .caches import DRAWN
from .comp import PX
from .fx_geo import border, grown, join, letter, mask, split
from .reperes import T

WAY = 1e-3                                              # une inclinaison de 1 = 1000 pixels ; plus de zéro : vers l'extérieur


def widths(sp):
    """La largeur à chaque point d'un tracé, en pixels"""
    return [p.tilt / WAY for p in sp.bezier_points]


def set_widths(sp, W):
    for p, w in zip(sp.bezier_points, W):
        if abs(p.tilt - w * WAY) > 1e-7:
            p.tilt = w * WAY


def used(o):
    """Le fondu de ce tracé se dessine-t-il ici ? Oui dès qu'il a des largeurs ; pour un masque dessiné sur un calque, dès que son contour progressif sert"""
    return wide(o) or DRAWN in o and faded(o)


def idle(o, i):
    """L'effet Masque d'un masque dessiné, tant qu'il ne change rien à son tracé : ni fondu, ni extension, ni clé"""
    P = [("doux", 0), ("ext", 0), ("opacite", 100), ("inverse", 0)]
    led = {d.data_path for d in o.animation_data.drivers} if o.animation_data else ()
    return DRAWN in o and not used(o) and all(abs(o.get(fx_pile.prop(i, k), v) - v) < .01 and fx_pile.path(i, k) not in led and not T().curves_for(o, fx_pile.path(i, k)) for k, v in P)


def faded(o):
    """Le contour progressif de ce masque quitte-t-il zéro, maintenant ou plus tard ?"""
    ad = o.animation_data
    for i, kind, on, _home in fx_pile.full(o):
        p = fx_pile.path(i, "doux")
        if on and kind == "mask" and (abs(o.get(fx_pile.prop(i, "doux"), 0)) > .01 or T().curves_for(o, p) or ad and any(d.data_path == p for d in ad.drivers)):
            return True
    return False


def wide(o):
    """Ce tracé a-t-il des largeurs, maintenant ou dans une de ses poses ?"""
    if o.type != "CURVE":
        return False
    if any(p.tilt for sp in o.data.splines for p in sp.bezier_points):
        return True
    try:
        return any(len(p) > 7 and p[7] for sh in json.loads(o.get("ak_poses", "{}")).values() for sp in sh for p in sp[1:])
    except (TypeError, ValueError):
        return False


# ---------------------------------------------------------------- en nœuds
EDGE = .012                                             # le fondu d'un bord sans largeur : un bon pixel de chaque côté
TINY = 1e-5                                             # les anneaux ne servent qu'aux images : réduits à un point, ils ne se voient pas dans la compo
RINGS = (.17, .33, .5, .67, .83, 1.0)                   # où redécouper une image pour y suivre le fondu


def carry(net, geo, I, letters=False, grow=False):
    """Le masque, plus son tracé avec une largeur à chaque point, et des anneaux tout autour pour découper une image. grow : les anneaux suivent aussi l'Extension"""
    m = net.math
    named = lambda n: net("GeometryNodeInputNamedAttribute", {"Name": n}, data_type="FLOAT").outputs["Attribute"]
    _main, _solid, curves, _halos = split(net, geo, I["Matière"])
    line = net("GeometryNodeStoreNamedAttribute", {0: curves, "Name": "ak_pl", "Value": m("MULTIPLY", net("GeometryNodeInputCurveTilt").outputs[0], 1 / WAY / PX)}, data_type="FLOAT", domain="POINT").outputs[0]
    line = net("GeometryNodeSubdivideCurve", {0: net("GeometryNodeSetCurveTilt", {0: line, "Tilt": 0.0}).outputs[0], "Cuts": 3}).outputs[0]      # assez de points, sans rogner les angles
    line = grown(net, line, I) if grow else line
    t = net("ShaderNodeSeparateXYZ", {0: net("GeometryNodeInputTangent").outputs[0]}).outputs
    line = net("GeometryNodeCaptureAttribute", {0: line})
    line.capture_items.new("VECTOR", "n")
    net.tree.links.new(net.xyz(t[1], m("MULTIPLY", t[0], -1.0)), line.inputs["n"])
    path, normal = net("GeometryNodeCurveToMesh", {0: line.outputs[0]}).outputs[0], line.outputs["n"]
    fine = net("GeometryNodeCurveToMesh", {0: net("GeometryNodeResampleCurve", {"Curve": line.outputs[0], "Count": 512}).outputs[0]}).outputs[0]      # serré, sinon la largeur avance par marches
    fine = net("GeometryNodeStoreNamedAttribute", {0: fine, "Name": "ak_pl", "Value": net("GeometryNodeBlurAttribute", {0: named("ak_pl"), 1: 12}, data_type="FLOAT").outputs[0]}, data_type="FLOAT", domain="POINT").outputs[0]
    near = net("GeometryNodeSampleNearest", {0: fine}, domain="POINT").outputs[0]
    w = net("GeometryNodeSampleIndex", {0: fine, 1: named("ak_pl"), 2: near}, data_type="FLOAT", domain="POINT").outputs[0]
    path = net("GeometryNodeStoreNamedAttribute", {0: path, "Name": "ak_pl", "Value": w}, data_type="FLOAT", domain="POINT").outputs[0]
    base = m("DIVIDE", I["Contour progressif"], PX)
    reach = m("ADD", base, m("ADD", m("ABSOLUTE", named("ak_pl")), EDGE))
    far = net("GeometryNodeAttributeStatistic", {0: fine, 2: m("ABSOLUTE", named("ak_pl"))}, data_type="FLOAT", domain="POINT").outputs["Max"]
    last = m("ADD", m("MULTIPLY", m("ADD", base, far), 1.1), 2 * EDGE)      # au-delà de la plus grande largeur : le fondu y est fini partout, rien ne bave sur le reste de l'image
    shift = lambda d: net("GeometryNodeSetPosition", {0: path, "Offset": net.vec("MULTIPLY", normal, net.xyz(d, d, 0.0))}).outputs[0]
    rings = join(net, *(shift(m("MULTIPLY", reach, k * s)) for k in RINGS for s in (1.0, -1.0)), shift(EDGE), shift(-EDGE), shift(last), shift(m("MULTIPLY", last, -1.0)))
    out = [mask(net, net("GeometryNodeSetCurveTilt", {0: geo, "Tilt": 0.0}).outputs[0], I, letters)]
    for part, name in ((fine, "ak_repere"), (rings, "ak_anneau")):
        part = net("GeometryNodeGeometryToInstance", {0: part}).outputs[0]
        for n in (name, "ak_halo"):                     # marqués comme une ombre : les autres effets les laissent passer
            part = net("GeometryNodeStoreNamedAttribute", {0: part, "Name": n, "Value": True}, data_type="BOOLEAN", domain="INSTANCE").outputs[0]
        out.append(net("GeometryNodeScaleInstances", {0: part, "Scale": (TINY,) * 3}).outputs[0] if name == "ak_anneau" else part)
    return join(net, *out)


def follow(net, geo, I, letters=False):
    """Le même, pour un masque dessiné sur un calque : son fondu part du bord une fois étendu"""
    return carry(net, geo, I, letters, True)


def melt(net, geo, I, letters=False):
    """Le flou du bord : la largeur du réglage partout, et celle de la plume à l'endroit le plus proche du contour.
    « ak_a » dépasse exprès 0 et 1 loin du bord : bornée à la lecture, elle donne un bord net entre deux mailles."""
    named = lambda n, t: net("GeometryNodeInputNamedAttribute", {"Name": n}, data_type=t).outputs["Attribute"]
    _main, solid, _c, halos = split(net, geo, I["Matière"])
    marks, halos = net("GeometryNodeSeparateGeometry", {0: halos, 1: named("ak_repere", "BOOLEAN")}, domain="INSTANCE").outputs
    marks = net("GeometryNodeRealizeInstances", {0: marks}).outputs[0]
    m, base = net.math, net.math("MAXIMUM", net.math("DIVIDE", I["Rayon"], PX), 0.0)
    far = net("GeometryNodeAttributeStatistic", {0: marks, 2: m("ABSOLUTE", named("ak_pl", "FLOAT"))}, data_type="FLOAT", domain="POINT").outputs["Max"]
    room = m("ADD", m("ADD", base, far), .06)
    box = net("GeometryNodeBoundBox", {0: solid}).outputs
    lo, hi = net.vec("SUBTRACT", box["Min"], net.xyz(room, room)), net.vec("ADD", box["Max"], net.xyz(room, room))
    size = net("ShaderNodeSeparateXYZ", {0: net.vec("SUBTRACT", hi, lo)}).outputs
    cell = m("DIVIDE", m("MAXIMUM", size[0], size[1]), 300.0)
    count = lambda s: m("ADD", m("CEIL", m("DIVIDE", s, cell)), 2.0)
    grid = net("GeometryNodeMeshGrid", {0: size[0], 1: size[1], 2: count(size[0]), 3: count(size[1])}).outputs[0]
    grid = net("GeometryNodeSetPosition", {0: grid, "Offset": net.vec("MULTIPLY", net.vec("ADD", lo, hi), (.5, .5, .5))}).outputs[0]
    out = net("GeometryNodeProximity", {0: solid}, target_element="FACES").outputs["Distance"]
    edges = net("GeometryNodeSeparateGeometry", {0: solid, 1: border(net)}, domain="EDGE").outputs[0]
    inn = net("GeometryNodeProximity", {0: edges}, target_element="EDGES").outputs["Distance"]
    inside = net("FunctionNodeCompare", {0: out, 1: 1e-4}, data_type="FLOAT", operation="LESS_THAN").outputs[0]
    sd = net("GeometryNodeSwitch", {0: inside, 1: m("MULTIPLY", inn, -1.0), 2: inn}, input_type="FLOAT").outputs[0]        # plus de zéro à l'intérieur
    near = net("GeometryNodeSampleNearest", {0: marks}, domain="POINT").outputs[0]
    w = net("GeometryNodeSampleIndex", {0: marks, 1: named("ak_pl", "FLOAT"), 2: near}, data_type="FLOAT", domain="POINT").outputs[0]
    w = net("GeometryNodeBlurAttribute", {0: w, 1: 6}, data_type="FLOAT").outputs[0]        # au loin, le point le plus proche change d'un coup : on adoucit son passage
    a = m("ADD", m("ADD", base, m("MAXIMUM", w, 0.0)), EDGE)
    b = m("ADD", m("ADD", base, m("MAXIMUM", m("MULTIPLY", w, -1.0), 0.0)), EDGE)
    v = m("DIVIDE", m("ADD", sd, a), m("ADD", a, b))
    v01 = net("ShaderNodeClamp", {0: v}).outputs[0]
    smooth = m("MULTIPLY", m("MULTIPLY", v01, v01), m("SUBTRACT", 3.0, m("MULTIPLY", v01, 2.0)))
    v = m("ADD", smooth, m("SUBTRACT", v, v01))
    grid = net("GeometryNodeStoreNamedAttribute", {0: grid, "Name": "ak_a", "Value": v}, data_type="FLOAT", domain="POINT").outputs[0]
    grid = letter(net, grid, solid, 16) if letters else grid
    grid = net("GeometryNodeSetMaterial", {"Geometry": grid, "Material": I["Matière 2"]}).outputs[0]
    grid = net("GeometryNodeStoreNamedAttribute", {0: net("GeometryNodeGeometryToInstance", {0: grid}).outputs[0], "Name": "ak_halo", "Value": True}, data_type="BOOLEAN", domain="INSTANCE").outputs[0]
    whole = net("GeometryNodeBoundBox", {0: solid}).outputs
    dot = net("GeometryNodeMeshCircle", {0: 3, 1: 1e-5}, fill_type="NGON").outputs[0]
    return join(net, halos, grid, *(net("GeometryNodeSetPosition", {0: dot, "Offset": whole[k]}).outputs[0] for k in ("Min", "Max")))


def lines(net, geo):
    """Le tracé et ses anneaux, pour redécouper une image le long du fondu"""
    ring = net("GeometryNodeInputNamedAttribute", {"Name": "ak_anneau"}, data_type="BOOLEAN").outputs["Attribute"]
    geo = net("GeometryNodeScaleInstances", {0: geo, "Selection": ring, "Scale": (1 / TINY,) * 3}).outputs[0]
    mesh = net("GeometryNodeSeparateComponents", {0: net("GeometryNodeRealizeInstances", {0: geo}).outputs[0]}).outputs["Mesh"]
    alone = net("FunctionNodeCompare", {0: net("GeometryNodeInputMeshEdgeNeighbors").outputs[0], 1: 0}, data_type="INT", operation="EQUAL").outputs[0]
    return net("GeometryNodeMeshToCurve", {0: mesh, 1: alone}).outputs[0]
