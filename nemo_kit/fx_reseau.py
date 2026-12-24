"""Réseau de points : des points qui flottent dans la forme, reliés dès qu'ils sont assez près. Chaque lien pâlit en s'étirant : aucun n'apparaît d'un coup."""
from .fx_geo import join, position, split
from .fx_pieces import AGE, GONE, named, store
from .fx_plus import N, choices, u, xy
from .fx_tons import turns

MORE = {"reseau": ()}                                   # aucune entrée à part ses réglages
NAMES = {"vitesse": "Vitesse", "evolution": "Évolution"}
WHO, MOST = "ak_qui", 420                               # le numéro d'un point, qui ne change pas quand on en ajoute ; points reliés, au plus


def seeds(net, I, solid, whole):
    """Les points au repos, semés régulièrement : en ajouter ne déplace pas les autres"""
    b = net("GeometryNodeBoundBox", {0: solid}).outputs
    (x0, y0), (x1, y1) = xy(net, b["Min"]), xy(net, b["Max"])
    w, h = (x1 - x0).least(1e-3), (y1 - y0).least(1e-3)
    n, k = N(net, I["Points"]).round().least(2).most(300), N(net, net("GeometryNodeInputIndex").outputs[0])
    area = net("GeometryNodeAttributeStatistic", {0: solid, "Attribute": net("GeometryNodeInputMeshFaceArea").outputs[0]}, data_type="FLOAT", domain="FACE").outputs["Sum"]
    many = n if whole else (n * w * h / N(net, area).least(1e-4)).most(6000).round()
    start = N(net, I["Hasard des points"]).round() * .3819
    shake = N(net, net("FunctionNodeRandomValue", {"Min": 0.0, "Max": 1.0, "ID": k.v, "Seed": 7}, data_type="FLOAT").outputs["Value"])
    px, py = (k * .7548776662 + start + shake * .02).fract(), (k * .5698402909 + start * 1.7 + shake * .05).fract()
    g = store(net, net("GeometryNodePoints", {0: many.v, 1: net.xyz((x0 + w * px).v, (y0 + h * py).v)}).outputs[0], WHO, k.v, domain="POINT")
    if not whole:
        away = net("GeometryNodeProximity", {0: solid}, target_element="FACES").outputs["Distance"]
        g = net("GeometryNodeDeleteGeometry", {0: g, 1: N(net, away).over(1e-4).v}, domain="POINT").outputs[0]
    return g


def drift(net, I, g):
    """Chaque point suit son propre chemin, sans jamais sauter"""
    t = turns(net, lambda k: N(net, I[NAMES[k]]))
    c = net("ShaderNodeTexNoise", {"Vector": net.xyz((N(net, named(net, WHO)) * 3.17 + .5).v, (t * .35).v, 2.2), "Scale": 1.0, "Detail": 1.0}, noise_dimensions="3D").outputs["Color"]
    x, y = xy(net, c)
    k = u(net, I, "Agitation") * 3.2
    return net("GeometryNodeSetPosition", {0: g, "Offset": net.xyz(((x - .5) * k).v, ((y - .5) * k).v)}).outputs[0]


def links(net, I, g):
    """Un trait par paire de points assez proches"""
    count = N(net, net("GeometryNodeAttributeDomainSize", {0: g}, component="POINTCLOUD").outputs["Point Count"]).most(MOST)
    k = N(net, net("GeometryNodeInputIndex").outputs[0])
    a = (k / count.least(1) + 1e-5).floor()
    b = (k - a * count).round()
    at = lambda i: net("GeometryNodeSampleIndex", {0: g, 1: position(net), 2: i.v}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
    p, q, far = at(a), at(b), u(net, I, "Longueur des liens").least(1e-4)
    x, y = xy(net, net.vec("SUBTRACT", q, p))
    d = (x * x + y * y).root()
    pairs = net("GeometryNodePoints", {0: (count * count).v, 1: net.vec("MULTIPLY", net.vec("ADD", p, q), (.5, .5, .5))}).outputs[0]
    for name, v in (("ak_l", d), ("ak_an", y.op("ARCTAN2", x + 1e-9)), (GONE, (d / far) ** 1.6), ("ak_pair", b.over(a + .5) * d.under(far))):
        pairs = store(net, pairs, name, v.v, domain="POINT")
    pairs = net("GeometryNodeDeleteGeometry", {0: pairs, 1: N(net, named(net, "ak_pair")).under(.5).v}, domain="POINT").outputs[0]
    bar = net("GeometryNodeMeshGrid", {0: 1.0, 1: 1.0, 2: 2, 3: 2}).outputs[0]
    turn = net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, named(net, "ak_an"))}).outputs[0]
    out = net("GeometryNodeInstanceOnPoints", {"Points": pairs, "Instance": bar, "Rotation": turn, "Scale": net.xyz(named(net, "ak_l"), u(net, I, "Épaisseur des liens").least(0).v, 1.0)}).outputs[0]
    return store(net, net("GeometryNodeRealizeInstances", {0: out}).outputs[0], AGE, 1.0, domain="POINT")


def network(whole):
    def body(net, geo, I):
        main, solid, _curves, halos = split(net, geo, I["Matière"])
        g = drift(net, I, seeds(net, I, solid, whole))
        dot = net("GeometryNodeMeshCircle", {"Vertices": 20, "Radius": .5}, fill_type="NGON").outputs[0]
        size = u(net, I, "Taille des points").least(0) * (N(net, net("FunctionNodeRandomValue", {"Min": .55, "Max": 1.25, "ID": named(net, WHO), "Seed": 3}, data_type="FLOAT").outputs["Value"]))
        dots = net("GeometryNodeInstanceOnPoints", {"Points": g, "Instance": dot, "Scale": net.xyz(size.v, size.v, 1.0)}).outputs[0]
        dots = store(net, store(net, net("GeometryNodeRealizeInstances", {0: dots}).outputs[0], AGE, 0.0, domain="POINT"), GONE, 0.0, domain="POINT")
        dots = net("GeometryNodeSetPosition", {0: dots, "Offset": (0.0, 0.0, .0008)}).outputs[0]
        out = net("GeometryNodeSetMaterial", {"Geometry": join(net, links(net, I, g), dots), "Material": I["Matière 2"]}).outputs[0]
        out = net("GeometryNodeSetPosition", {0: out, "Offset": (0.0, 0.0, .002)}).outputs[0]
        keep = net("FunctionNodeCompare", {0: I["Garder le calque"], 1: 50.0}, data_type="FLOAT", operation="GREATER_EQUAL").outputs[0]
        return join(net, net("GeometryNodeSwitch", {0: keep, 2: main}, input_type="GEOMETRY").outputs[0], out, halos)
    return body


def recipe(o, i, kind, name, _letters):
    whole = choices(o, i, kind)["zone"] == 1
    return network(whole), name + " (cadre)" * whole
