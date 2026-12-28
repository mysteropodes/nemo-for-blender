"""Opérations sur les tracés d'une forme ou d'un texte : fusion, angles arrondis, contraction, zigzag, décalage, réduction, et le trait lui-même.
Chacune rend des tracés (un tracé ouvert le reste) ; le remplissage vient après."""
import math
from .comp import PX
from .fx_geo import join, position, px, refill, split

EPS = 1e-5


def remake(net, geo, I, letters, change):
    """Applique change(tracés, silhouette pleine) → tracés. Les lettres animées sont remplies tout de suite, pour garder leur couleur"""
    _main, solid, curves, halos = split(net, geo, I["Matière"])
    out = change(curves, solid)
    return join(net, refill(net, out, I["Matière"], True) if letters else out, halos)


def fond(net, geo, I):
    """Dernier geste : remplir les tracés laissés nus par les étapes d'avant"""
    main, _solid, _curves, halos = split(net, geo, I["Matière"])
    return join(net, main, halos)


KEEP = "ak_part"


def frozen(net, geo):
    """→ (fond mis à part, le reste)"""
    sep = net("GeometryNodeSeparateComponents", {0: geo}).outputs
    p = net("GeometryNodeSeparateGeometry", {0: sep["Mesh"], 1: greater(net, load(net, KEEP), .5)}, domain="FACE").outputs
    return p[0], join(net, p[1], sep["Curve"], sep["Instances"], sep["Grease Pencil"])


def part(net, geo, I):
    """Met le fond de côté, déjà rempli, à côté des tracés nus que le trait suivra"""
    main, _solid, curves, halos = split(net, geo, I["Matière"])
    main = store(net, net("GeometryNodeRealizeInstances", {0: main}).outputs[0], KEEP, 1.0)
    return join(net, main, curves, halos)


def only(body, way):
    """body n'agit que sur le fond (1) ou que sur les tracés du contour (2)"""
    def run(net, geo, I):
        sep = net("GeometryNodeSeparateComponents", {0: geo}).outputs
        if way == 2:
            return join(net, sep["Mesh"], body(net, sep["Curve"], I), sep["Instances"])
        from .fx_geo import border
        out = body(net, net("GeometryNodeMeshToCurve", {0: sep["Mesh"], 1: border(net)}).outputs[0], I)
        return join(net, store(net, refill(net, out, I["Matière"], False), KEEP, 1.0), sep["Curve"], sep["Instances"])
    return run


def exact(net, curves):
    """Le tracé tel qu'il se dessine, angles compris, en points droits"""
    n = net("GeometryNodeResampleCurve", {0: curves})
    n.inputs["Mode"].default_value = "Evaluated"
    return n.outputs[0]


def greater(net, a, b):
    return net("FunctionNodeCompare", {0: a, 1: b}, data_type="FLOAT", operation="GREATER_THAN").outputs[0]


def either(net, on, a, b, kind="GEOMETRY"):
    """b si on, sinon a (None : rien)"""
    return net("GeometryNodeSwitch", {0: on, **({} if a is None else {1: a}), 2: b}, input_type=kind).outputs[0]


def store(net, geo, name, v, domain="POINT"):
    return net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": name, "Value": v}, data_type="FLOAT", domain=domain).outputs[0]


def load(net, name):
    return net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type="FLOAT").outputs["Attribute"]


# ---------------------------------------------------------------- fusion
OPS = ("Ajouter", "Soustraire", "Intersection", "Exclure l'intersection")


def flatten(net, geo):
    return net("GeometryNodeSetPosition", {0: geo, "Position": net.vec("MULTIPLY", position(net), (1.0, 1.0, 0.0))}).outputs[0]


def total(net, v):
    """Signe de la somme d'une valeur sur tout le tracé"""
    return net.math("SIGN", net("GeometryNodeAccumulateField", {0: v, 1: net("GeometryNodeCurveOfPoint").outputs[0]}, data_type="FLOAT", domain="POINT").outputs["Total"])


def outside(net, solid, n):
    """1 si la direction n sort de la matière, -1 si elle y entre : un vote de tous les points du tracé, trous compris"""
    probe = net.vec("ADD", net.vec("MULTIPLY", position(net), (1.0, 1.0, 0.0)), net.vec("MULTIPLY", net.vec("NORMALIZE", n), (.004, .004, 0.0)))
    far = net("GeometryNodeProximity", {0: flatten(net, solid), "Sample Position": probe}, target_element="FACES").outputs["Distance"]
    return total(net, net.math("SUBTRACT", net.math("MULTIPLY", net.math("GREATER_THAN", far, .0008), 2.0), 1.0))


def right(net):
    """Normale à droite du tracé"""
    t = net("ShaderNodeSeparateXYZ", {0: net("GeometryNodeInputTangent").outputs[0]}).outputs
    return net.xyz(t[1], net.math("MULTIPLY", t[0], -1.0))


def boole(op, alone, text=False):
    """alone : le premier tracé du calque avec ses suivants ; sinon tout le calque avec le calque choisi.
    Tous les tracés sont triangulés ensemble, tournés dans le même sens ; on garde ensuite les faces dont on veut."""
    def body(net, geo, I, letters=False):
        _main, solid, curves, halos = split(net, geo, I["Matière"])

        def fill(c, **k):
            n = net("GeometryNodeFillCurve", {0: c, **k})
            n.inputs["Fill Rule"].default_value = "Non-Zero"
            return n.outputs[0]
        if alone:
            curves = flatten(net, exact(net, curves))
            if text and not op:                         # un texte seul : les lettres se fondent, le trou d'un « A » reste
                c = net("GeometryNodeReverseCurve", {0: curves, 1: greater(net, 0.0, outside(net, solid, right(net)))}).outputs[0]
                return join(net, net("GeometryNodeSetMaterial", {"Geometry": fill(c), "Material": I["Matière"]}).outputs[0], halos)
            turn = net("ShaderNodeSeparateXYZ", {0: net.vec("CROSS_PRODUCT", position(net), net("GeometryNodeInputTangent").outputs[0])}).outputs[2]
            curves = net("GeometryNodeReverseCurve", {0: curves, 1: greater(net, 0.0, total(net, turn))}).outputs[0]
            one = net("GeometryNodeSeparateGeometry", {0: curves, 1: net("FunctionNodeCompare", {0: net("GeometryNodeInputIndex").outputs[0], 1: 0}, data_type="INT", operation="EQUAL").outputs[0]}, domain="CURVE").outputs
            a, b = fill(one[0]), fill(one[1])
        else:
            far = net("GeometryNodeObjectInfo", {0: I["Dossier"]}, transform_space="RELATIVE").outputs["Geometry"]
            _m, b, more, _h = split(net, far, I["Matière"])
            a, both = solid, []
            for c, own in ((curves, a), (more, b)):
                c = flatten(net, exact(net, c))
                both.append(net("GeometryNodeReverseCurve", {0: c, 1: greater(net, 0.0, outside(net, own, right(net)))}).outputs[0])
            curves = join(net, *both)
            a, b = flatten(net, a), flatten(net, b)
        out = fill(curves)
        if op:
            in_ = lambda g: net.math("LESS_THAN", net("GeometryNodeProximity", {0: g}, target_element="FACES").outputs["Distance"], 1e-3)
            x, y = in_(a), in_(b)
            keep = (net.math("MULTIPLY", x, net.math("SUBTRACT", 1.0, y)), net.math("MULTIPLY", x, y), net.math("ABSOLUTE", net.math("SUBTRACT", x, y)))[op - 1]
            out = net("GeometryNodeSeparateGeometry", {0: out, 1: greater(net, keep, .5)}, domain="FACE").outputs[0]
        return join(net, net("GeometryNodeSetMaterial", {"Geometry": out, "Material": I["Matière"]}).outputs[0], halos)
    return body


# ---------------------------------------------------------------- formes du tracé
def bezier(net, curves):
    c = net("GeometryNodeCurveSplineType", {0: curves}, spline_type="BEZIER").outputs[0]
    n = net("GeometryNodeCurveSetHandles", {0: c}, handle_type="FREE")
    n.mode = {"LEFT", "RIGHT"}
    return n.outputs[0]


def even(net, curves):
    """Un segment droit sans poignées se parcourt en accélérant : lui en donner, au tiers, pour le couper en parts égales"""
    c = first = bezier(net, curves)
    h, i, p = net("GeometryNodeInputCurveHandlePositions").outputs, net("GeometryNodeInputIndex").outputs[0], position(net)
    for mode, mine, other, k in (("RIGHT", h[1], h[0], 1), ("LEFT", h[0], h[1], -1)):
        n = net("GeometryNodeOffsetPointInCurve", {0: i, 1: k}).outputs[1]
        far = lambda v, k=n: net("GeometryNodeSampleIndex", {0: first, 1: v, 2: k}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
        bare = net.math("ADD", net.vec("DISTANCE", far(mine, i), p), net.vec("DISTANCE", far(other), far(p)))
        step = net.vec("MULTIPLY", net.vec("SUBTRACT", far(p), p), (1 / 3, 1 / 3, 1 / 3))
        c = net("GeometryNodeSetCurveHandlePositions", {0: c, 1: greater(net, EPS, bare), "Position": net.vec("ADD", p, step)}, mode=mode).outputs[0]
    return c


def corner(net, geo, I, letters=False):
    return corner_by(net, geo, I, letters, lambda _curves: px(net, I["Rayon"], 0.0))


def corner_by(net, geo, I, letters, radius):
    """Arrondir les angles : seulement les vrais angles, pas les points déjà lisses. radius(tracés) → le rayon, qui peut changer d'un angle à l'autre"""
    def change(curves, _solid):
        h, p = net("GeometryNodeInputCurveHandlePositions").outputs, position(net)
        flow = net.vec("DOT_PRODUCT", net.vec("NORMALIZE", net.vec("SUBTRACT", p, h[0])), net.vec("NORMALIZE", net.vec("SUBTRACT", h[1], p)))
        near = []                                       # deux arrondis qui se touchent exactement perdent leurs poignées : garder un cheveu
        for k in (-1, 1):
            n = net("GeometryNodeOffsetPointInCurve", {0: net("GeometryNodeInputIndex").outputs[0], 1: k}).outputs[1]
            near.append(net.vec("DISTANCE", p, net("GeometryNodeFieldAtIndex", {"Value": p, "Index": n}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]))
        slope = net.math("SQRT", net.math("DIVIDE", net.math("ADD", 1.0001, flow), net.math("SUBTRACT", 1.0001, flow)))
        most = net.math("MULTIPLY", net.math("MULTIPLY", net.math("MINIMUM", *near), .499), slope)
        r = net.math("MULTIPLY", net.math("MINIMUM", radius(curves), most), net.math("LESS_THAN", flow, .99))
        return net("GeometryNodeFilletCurve", {0: even(net, curves), "Radius": r, "Limit Radius": True}).outputs[0]
    return remake(net, geo, I, letters, change)


def pucker(net, geo, I, letters=False):
    """Contraction et dilatation : les points vont vers le centre, leurs poignées s'en éloignent, ou l'inverse"""
    def change(curves, _solid):
        c = bezier(net, curves)
        b = net("GeometryNodeBoundBox", {0: curves}).outputs
        mid, k = net.vec("MULTIPLY", net.vec("ADD", b["Min"], b["Max"]), (.5, .5, .5)), net.math("MULTIPLY", I["Quantité"], .01)
        h, i = net("GeometryNodeInputCurveHandlePositions").outputs, net("GeometryNodeInputIndex").outputs[0]
        was = lambda v: net("GeometryNodeSampleIndex", {0: c, 1: v, 2: i}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
        around = lambda v, f: net.vec("ADD", mid, net.vec("MULTIPLY", net.vec("SUBTRACT", v, mid), net.xyz(f, f, 1.0)))
        out = net("GeometryNodeSetPosition", {0: c, "Position": around(position(net), net.math("SUBTRACT", 1.0, k))}).outputs[0]
        for mode, v in (("LEFT", h[0]), ("RIGHT", h[1])):
            out = net("GeometryNodeSetCurveHandlePositions", {0: out, "Position": around(was(v), net.math("ADD", 1.0, k))}, mode=mode).outputs[0]
        return out
    return remake(net, geo, I, letters, change)


def zigzag(net, geo, I, letters=False):
    """Zigzag : des crêtes régulières entre les points du tracé, un coup d'un côté, un coup de l'autre"""
    def change(curves, _solid):
        c = net("GeometryNodeSubdivideCurve", {0: even(net, curves), "Cuts": net.math("MAXIMUM", net.math("ROUND", I["Crêtes par segment"]), 0.0)}).outputs[0]
        c = net("GeometryNodeCurveSplineType", {0: c}, spline_type="POLY").outputs[0]
        t = net("ShaderNodeSeparateXYZ", {0: net("GeometryNodeInputTangent").outputs[0]}).outputs
        side = net.math("SUBTRACT", 1.0, net.math("MULTIPLY", net.math("ROUND", net.math("FLOORED_MODULO", net("GeometryNodeCurveOfPoint").outputs[1], 2.0)), 2.0))
        d = net.math("MULTIPLY", px(net, I["Taille"]), side)
        c = net("GeometryNodeSetPosition", {0: c, "Offset": net.xyz(net.math("MULTIPLY", t[1], d), net.math("MULTIPLY", t[0], net.math("MULTIPLY", d, -1.0)))}).outputs[0]
        soft = net("GeometryNodeCurveSetHandles", {0: net("GeometryNodeCurveSplineType", {0: c}, spline_type="BEZIER").outputs[0]}, handle_type="AUTO")
        soft.mode = {"LEFT", "RIGHT"}
        return either(net, greater(net, I["Points lisses"], 50.0), c, soft.outputs[0])
    return remake(net, geo, I, letters, change)


def push(net, curves, solid, dist):
    """Chaque bord avance de dist vers l'extérieur de la matière, les trous rétrécissent, les angles restent vifs"""
    if True:
        c, p, i = exact(net, curves), position(net), net("GeometryNodeInputIndex").outputs[0]

        def to(k):                                      # direction vers le point voisin
            n = net("GeometryNodeOffsetPointInCurve", {0: i, 1: k}).outputs
            q = net("GeometryNodeFieldAtIndex", {"Value": p, "Index": n[1]}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
            v = net.vec("NORMALIZE", net.vec("SUBTRACT", q, p) if k > 0 else net.vec("SUBTRACT", p, q))
            return v, net("GeometryNodeSwitch", {0: n[0], 1: (0, 0, 0), 2: v}, input_type="VECTOR").outputs[0]
        (_a, back), (_b, fwd) = to(-1), to(1)
        back, fwd = (net("GeometryNodeSwitch", {0: greater(net, net.vec("LENGTH", x), .5), 1: y, 2: x}, input_type="VECTOR").outputs[0] for x, y in ((back, fwd), (fwd, back)))
        u, v = net("ShaderNodeSeparateXYZ", {0: back}).outputs, net("ShaderNodeSeparateXYZ", {0: fwd}).outputs
        n = net.xyz(net.math("ADD", u[1], v[1]), net.math("MULTIPLY", net.math("ADD", u[0], v[0]), -1.0))
        w = net.math("MAXIMUM", net.math("ADD", 1.0, net.vec("DOT_PRODUCT", back, fwd)), .12)
        sign = outside(net, solid, n)
        k = net.math("DIVIDE", net.math("MULTIPLY", dist, sign), w)
        return net("GeometryNodeSetPosition", {0: c, "Offset": net.vec("MULTIPLY", n, net.xyz(k, k, 0.0))}).outputs[0]


def offset(net, geo, I, letters=False):
    """Décaler les tracés"""
    return remake(net, geo, I, letters, lambda curves, solid: push(net, curves, solid, px(net, I["Quantité"])))


def choke(net, geo, I, letters=False):
    """Rétrécir ou élargir : chaque point avance de tant, puis ceux qui se retrouvent trop près du contour de départ s'en vont.
    Une branche trop fine disparaît, deux lettres qui se touchent se soudent ; un angle qui s'ouvre s'arrondit, comme sur une image"""
    from .fx_geo import letter
    from .fx_pieces import arrange
    from .fx_plus import N
    main, solid, curves, halos = split(net, geo, I["Matière"])
    d = N(net, px(net, I["Rétrécissement"])) * -1
    step = (abs(d) * .25).least(.002).most(.01)         # finesse des nouveaux angles : un pixel, moins pour un petit réglage
    # deux bords posés sur la même ligne se confondraient : chaque point bouge d'un cinquantième de pixel
    jolt = net("FunctionNodeRandomValue", {0: (-2e-4, -2e-4, 0.0), 1: (2e-4, 2e-4, 0.0), "Seed": 5}, data_type="FLOAT_VECTOR").outputs["Value"]
    line = net("GeometryNodeSetPosition", {0: flatten(net, exact(net, curves)), "Offset": jolt}).outputs[0]
    # la matière à gauche de chaque tracé, trous compris
    own = net("GeometryNodeCurveOfPoint").outputs[0]
    probe = net.vec("ADD", position(net), net.vec("MULTIPLY", right(net), (.004, .004, 0.0)))
    out = N(net, net("GeometryNodeProximity", {0: flatten(net, solid), "Sample Position": probe}, target_element="FACES").outputs["Distance"]).over(.0008) - .5
    vote = net("GeometryNodeAccumulateField", {0: out.v, "Group ID": own}, data_type="FLOAT", domain="POINT").outputs["Total"]
    line = net("GeometryNodeReverseCurve", {0: line, 1: greater(net, 0.0, vote)}).outputs[0]
    way = lambda k: net.vec("NORMALIZE", net.vec("SUBTRACT", net("GeometryNodeFieldAtIndex", {"Value": position(net), "Index": net("GeometryNodeOffsetPointInCurve", {0: net("GeometryNodeInputIndex").outputs[0], 1: k}).outputs[1]}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0], position(net)))
    sharp = greater(net, net.vec("DOT_PRODUCT", way(-1), way(1)), -.96)
    line = store(net, line, "ak_vif", net("GeometryNodeSwitch", {0: sharp, 1: 0.0, 2: 1.0}, input_type="FLOAT").outputs[0])      # plus de 16 degrés : un vrai angle, à arrondir ; moins, c'est une courbe
    wire = net("GeometryNodeCurveToMesh", {0: line}).outputs[0]

    def fine(c):                                        # assez de points pour couper au bon endroit
        after = net("GeometryNodeOffsetPointInCurve", {0: net("GeometryNodeInputIndex").outputs[0], 1: 1}).outputs[1]
        after = net("GeometryNodeFieldAtIndex", {"Value": position(net), "Index": after}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
        cuts = (N(net, net.vec("LENGTH", net.vec("SUBTRACT", after, position(net)))) / step).floor().most(2000)
        return net("GeometryNodeSubdivideCurve", {0: c, 1: cuts.v}).outputs[0]
    new = fine(push(net, fine(line), flatten(net, solid), d.v))      # deux fois : avancer écarte les points autour d'un angle
    turn = net("GeometryNodeMeshCircle", {"Vertices": (abs(d) * 2 * math.pi / step).least(24).most(600).v, "Radius": abs(d).v}).outputs[0]
    turn = net("GeometryNodeRealizeInstances", {0: net("GeometryNodeInstanceOnPoints", {"Points": line, "Selection": greater(net, load(net, "ak_vif"), .5), "Instance": turn}).outputs[0]}).outputs[0]
    far = net("GeometryNodeProximity", {0: wire}, target_element="EDGES").outputs["Distance"]
    gap = N(net, far) - abs(d)
    away = N(net, net("GeometryNodeProximity", {0: flatten(net, solid)}, target_element="FACES").outputs["Distance"]).over(1e-3)
    bad = (gap.under(-2e-5) + gap.over(2e-5 + abs(d) * .012 * N(net, load(net, "ak_vif")).under(.5)) + abs(away - d.over(0))).over(.5)
    new = net("GeometryNodeDeleteGeometry", {0: join(net, net("GeometryNodeCurveToMesh", {0: new}).outputs[0], turn), 1: bad.v}, domain="POINT").outputs[0]
    new = net("GeometryNodeMergeByDistance", {0: new, 1: N(net, net("GeometryNodeInputMeshVertexNeighbors").outputs["Vertex Count"]).under(1.5).v, "Distance": (step * 2.5).v}).outputs[0]
    # la surface se découpe le long des points restants ; chaque facette reste ou part selon sa distance au contour. Rien à recoudre : un raccord manqué ne coûte qu'une facette
    f = arrange(net, join(net, flatten(net, solid), new), net("GeometryNodeMeshToCurve", {0: new}).outputs[0])
    dist = lambda g, kind: N(net, net("GeometryNodeProximity", {0: g}, target_element=kind).outputs["Distance"])
    own = dist(flatten(net, solid), "FACES")
    keep = d.over(0) * own.under(d) + d.under(0) * own.under(1e-4) * dist(wire, "EDGES").over(abs(d))
    f = net("GeometryNodeSeparateGeometry", {0: f, 1: keep.over(.5).v}, domain="FACE").outputs[0]
    f = net("GeometryNodeSetMaterial", {"Geometry": f, "Material": I["Matière"]}).outputs[0]
    f = letter(net, f, net("GeometryNodeCurveToMesh", {0: curves}).outputs[0]) if letters else f
    return join(net, either(net, abs(d).over(EPS).v, main, f), halos)


# ---------------------------------------------------------------- réduire les tracés
def reduced(net, curves, a, b, turn, serial):
    """Garde de a à b (0 à 1), décalé de turn tours. serial : les tracés comptent bout à bout, au lieu de se réduire tous ensemble"""
    m, add, sub, div = (lambda x, y: net.math("MULTIPLY", x, y)), (lambda x, y: net.math("ADD", x, y)), (lambda x, y: net.math("SUBTRACT", x, y)), (lambda x, y: net.math("DIVIDE", x, y))
    size = net.math("ABSOLUTE", sub(b, a))
    s = net.math("FRACT", add(add(net.math("MINIMUM", a, b), turn), 1e-6))
    e = add(s, size)
    ln = net("GeometryNodeSplineLength").outputs[0]
    acc = net("GeometryNodeAccumulateField", {0: ln}, data_type="FLOAT", domain="CURVE").outputs
    whole = net.math("MAXIMUM", acc["Total"], EPS)
    c = store(net, store(net, curves, "ak_t0", m(div(acc["Trailing"], whole), serial), "CURVE"), "ak_t1", add(sub(1.0, serial), m(div(acc["Leading"], whole), serial)), "CURVE")
    ring = net("FunctionNodeBooleanMath", {0: net("GeometryNodeInputSplineCyclic").outputs[0], 1: net("FunctionNodeBooleanMath", {0: greater(net, serial, .5)}, operation="NOT").outputs[0]}, operation="AND").outputs[0]
    parts = net("GeometryNodeSeparateGeometry", {0: c, 1: ring}, domain="CURVE").outputs
    # un tracé fermé fait le tour sans couture : on relit sa place de a à b, à moins d'un pixel près
    loop = parts[0]
    n = net.math("MINIMUM", net.math("CEIL", add(div(m(ln, size), .008), 3.0)), 6000.0)
    res = net("GeometryNodeResampleCurve", {0: loop, "Count": n}).outputs[0]
    pt = net("GeometryNodeCurveOfPoint").outputs
    t = div(pt[1], net.math("MAXIMUM", sub(net("GeometryNodeSplineLength").outputs[1], 1.0), 1.0))
    at = net("GeometryNodeSampleCurve", {0: loop, "Factor": net.math("FRACT", add(s, m(size, t))), "Curve Index": pt[0]}, mode="FACTOR").outputs["Position"]
    ringed = net("GeometryNodeSetSplineCyclic", {0: net("GeometryNodeSetPosition", {0: res, "Position": at}).outputs[0], "Cyclic": False}).outputs[0]

    def piece(lo, hi):
        t0, t1 = load(net, "ak_t0"), load(net, "ak_t1")
        rel = lambda v: net("ShaderNodeClamp", {0: div(sub(v, t0), net.math("MAXIMUM", sub(t1, t0), EPS))}).outputs[0]
        x, y = rel(lo), rel(hi)
        good = net("GeometryNodeSeparateGeometry", {0: parts[1], 1: greater(net, sub(y, x), EPS)}, domain="CURVE").outputs[0]
        return net("GeometryNodeTrimCurve", {0: good, 2: x, 3: y}).outputs[0]
    cut_ = join(net, ringed, piece(s, e), piece(sub(s, 1.0), sub(e, 1.0)))
    cut_ = either(net, greater(net, size, EPS), None, cut_)
    return either(net, greater(net, size, .99999), cut_, curves)


def trim(net, geo, I, letters=False):
    def change(curves, _solid):
        q = lambda n: net.math("MULTIPLY", I[n], .01)
        return reduced(net, curves, q("Début"), q("Fin"), net.math("DIVIDE", I["Décalage"], 360.0), I["Plusieurs tracés"])
    return remake(net, geo, I, letters, change)


# ---------------------------------------------------------------- le trait
def dashes(net, line, I):
    """Tirets : le tracé est copié autant de fois qu'il faut, chaque copie garde le sien"""
    m, sub = (lambda x, y: net.math("MULTIPLY", x, y)), (lambda x, y: net.math("SUBTRACT", x, y))
    dash = net.math("MAXIMUM", px(net, I["Tirets"]), .002)
    gap = net("GeometryNodeSwitch", {0: greater(net, I["Intervalle"], .01), 1: dash, 2: px(net, I["Intervalle"])}, input_type="FLOAT").outputs[0]
    step, ln = net.math("ADD", dash, gap), net("GeometryNodeSplineLength").outputs[0]
    dup = net("GeometryNodeDuplicateElements", {0: line, 2: net.math("MINIMUM", net.math("ADD", net.math("CEIL", net.math("DIVIDE", ln, step)), 1.0), 3000.0)}, domain="SPLINE")
    c = store(net, dup.outputs[0], "ak_t0", sub(m(dup.outputs[1], step), m(net.math("FRACT", net.math("DIVIDE", px(net, I["Décalage des tirets"]), step)), step)), "CURVE")
    a = load(net, "ak_t0")
    b = net.math("MINIMUM", net.math("ADD", a, dash), ln)
    a = net.math("MAXIMUM", a, 0.0)
    good = net("GeometryNodeSeparateGeometry", {0: c, 1: greater(net, sub(b, a), 1e-4)}, domain="CURVE").outputs[0]
    n = net("GeometryNodeTrimCurve", {0: good}, mode="LENGTH")
    net.put(n.inputs[4], a)
    net.put(n.inputs[5], b)
    return n.outputs[0]


def band(net, line, half, I):
    """Le ruban du trait : un quadrilatère par segment, d'épaisseur exacte, puis les angles et les extrémités"""
    m, both = (lambda x, y: net.math("MULTIPLY", x, y)), (lambda op, x, y: net("FunctionNodeBooleanMath", {0: x, 1: y}, operation=op).outputs[0])
    grow = lambda v, k: net.vec("MULTIPLY", v, net.xyz(k, k, 0.0))
    vec = lambda name: net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type="FLOAT_VECTOR").outputs["Attribute"]
    keep = lambda g, name, v: net("GeometryNodeStoreNamedAttribute", {0: g, "Name": name, "Value": v}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
    pick = lambda on, x, y: net("GeometryNodeSwitch", {0: on, 1: x, 2: y}, input_type="VECTOR").outputs[0]
    i, p, way, near = net("GeometryNodeInputIndex").outputs[0], position(net), [], []
    for n in (-1, 1):                                   # normales des deux segments qui se rejoignent ici
        q = net("GeometryNodeFieldAtIndex", {"Value": p, "Index": net("GeometryNodeOffsetPointInCurve", {0: i, 1: n}).outputs[1]}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
        d = net("ShaderNodeSeparateXYZ", {0: net.vec("NORMALIZE", net.vec("SUBTRACT", q, p) if n > 0 else net.vec("SUBTRACT", p, q))}).outputs
        way.append(net.xyz(net.math("MULTIPLY", d[1], -1.0), d[0]))
        near.append(net.vec("DISTANCE", p, q))
    ring = net("GeometryNodeInputSplineCyclic").outputs[0]
    first, last = (both("NIMPLY", net("GeometryNodeCurveEndpointSelection", {0: a, 1: 1 - a}).outputs[0], ring) for a in (1, 0))
    n0, n1 = pick(first, way[0], way[1]), pick(last, way[1], way[0])
    dot = net.vec("DOT_PRODUCT", n0, n1)
    tip = both("OR", first, last)
    sharp = both("NOR", greater(net, dot, .966), tip)                       # au-delà de 15°, un vrai angle
    bend = net.math("SQRT", net.math("DIVIDE", net.math("SUBTRACT", 1.0001, dot), net.math("MAXIMUM", net.math("ADD", 1.0, dot), .001)))
    tight = both("NIMPLY", greater(net, m(m(half, load(net, "ak_ef")), bend), m(net.math("MINIMUM", *near), .45)), tip)      # virage plus serré que le trait : ses segments se croiseraient
    line = store(net, line, "ak_serre", net("GeometryNodeSwitch", {0: tight, 1: 0.0, 2: 1.0}, input_type="FLOAT").outputs[0])
    mitre = grow(net.vec("ADD", n0, n1), net.math("DIVIDE", 1.0, net.math("MAXIMUM", net.math("ADD", 1.0, dot), .02)))
    out = m(half, net.math("COMPARE", I["Extrémités"], 2.0, .5))      # bouts carrés : le trait dépasse d'une demi-épaisseur
    ahead = lambda n, s: grow(net.vec("CROSS_PRODUCT", n, (0.0, 0.0, 1.0)), m(out, s))
    at = net.vec("ADD", p, net.vec("ADD", pick(first, (0, 0, 0), ahead(n0, -1.0)), pick(last, (0, 0, 0), ahead(n0, 1.0))))
    for name, v in (("ak_p", at), ("ak_n0", n0), ("ak_n1", n1), ("ak_nm", mitre)):
        line = keep(line, name, v)
    line = store(net, line, "ak_vif", net("GeometryNodeSwitch", {0: both("OR", sharp, tight), 1: 0.0, 2: 1.0}, input_type="FLOAT").outputs[0])
    size = m(half, load(net, "ak_ef"))
    wire = store_edge(net, net("GeometryNodeCurveToMesh", {0: line}).outputs[0], vec, pick)
    ribs = net("GeometryNodeInstanceOnPoints", {0: net("GeometryNodeMeshToPoints", {0: wire}, mode="EDGES").outputs[0], 2: square(net)}).outputs[0]
    ribs = net("GeometryNodeRealizeInstances", {0: ribs}).outputs[0]
    j = load(net, "ak_i")
    end, side = greater(net, j, 1.5), net.math("SUBTRACT", m(net.math("COMPARE", j, 1.5, .6), 2.0), 1.0)
    ef = net("GeometryNodeSwitch", {0: end, 1: load(net, "ak_e0"), 2: load(net, "ak_e1")}, input_type="FLOAT").outputs[0]
    ribs = net("GeometryNodeSetPosition", {0: ribs, "Position": net.vec("ADD", pick(end, vec("ak_q0"), vec("ak_q1")), grow(pick(end, vec("ak_o0"), vec("ak_o1")), m(m(half, ef), side)))}).outputs[0]
    g0, g1 = load(net, "ak_g0"), load(net, "ak_g1")     # là où un tracé fermé se referme, 1 puis 0 : rester à 1
    last_ = greater(net, net.math("ABSOLUTE", net.math("SUBTRACT", g0, g1)), .5)
    top_ = net.math("MAXIMUM", g0, g1)
    ribs = store(net, ribs, "ak_gr", net("GeometryNodeSwitch", {0: last_, 1: net("GeometryNodeSwitch", {0: end, 1: g0, 2: g1}, input_type="FLOAT").outputs[0], 2: top_}, input_type="FLOAT").outputs[0])
    # les angles : disque, pointe ou biseau ; au-delà de quatre fois l'épaisseur, une pointe devient un biseau, comme dans After
    round_ = both("OR", both("NIMPLY", greater(net, load(net, "ak_serre"), .5), sharp), both("OR", both("AND", sharp, net("FunctionNodeCompare", {0: I["Angles"], 1: .5}, data_type="FLOAT", operation="LESS_THAN").outputs[0]), both("AND", tip, net("FunctionNodeCompare", {0: I["Extrémités"], 1: .5}, data_type="FLOAT", operation="LESS_THAN").outputs[0])))
    ef = load(net, "ak_ef")
    disc = net("GeometryNodeMeshCircle", {0: 32, 1: half}, fill_type="NGON").outputs[0]
    ends = net("GeometryNodeInstanceOnPoints", {0: line, 1: round_, 2: disc, "Scale": net.xyz(ef, ef, 1.0)}).outputs[0]
    wedge = net("GeometryNodeInstanceOnPoints", {0: line, 1: both("AND", sharp, greater(net, I["Angles"], .5)), 2: square(net)}).outputs[0]
    ends, wedge = (net("GeometryNodeRealizeInstances", {0: g}).outputs[0] for g in (ends, wedge))
    a, b = vec("ak_n0"), vec("ak_n1")
    way = m(size, net.math("MULTIPLY", net.math("SIGN", net("ShaderNodeSeparateXYZ", {0: net.vec("CROSS_PRODUCT", a, b)}).outputs[2]), -1.0))      # du côté extérieur
    long_ = net("FunctionNodeCompare", {0: net.vec("DOT_PRODUCT", a, b), 1: -.875}, data_type="FLOAT", operation="GREATER_THAN").outputs[0]
    top = pick(both("AND", long_, net("FunctionNodeCompare", {0: I["Angles"], 1: 1.5}, data_type="FLOAT", operation="LESS_THAN").outputs[0]), grow(net.vec("ADD", a, b), .5), vec("ak_nm"))
    place = pick(greater(net, j, .5), (0, 0, 0), pick(greater(net, j, 1.5), a, pick(greater(net, j, 2.5), top, b)))
    wedge = net("GeometryNodeSetPosition", {0: wedge, "Position": net.vec("ADD", vec("ak_p"), grow(place, way))}).outputs[0]
    return join(net, ribs, ends, wedge)


def square(net):
    """Quatre points numérotés, placés ensuite un par un"""
    q = net("GeometryNodeMeshCircle", {0: 4, 1: .01}, fill_type="NGON").outputs[0]
    return store(net, q, "ak_i", net("GeometryNodeInputIndex").outputs[0])


def store_edge(net, wire, vec, pick):
    """Range sur chaque segment ce qu'il faut à ses deux bouts : à un angle vif sa propre normale, sinon celle qu'il partage avec son voisin"""
    vif, ev = load(net, "ak_vif"), net("GeometryNodeInputMeshEdgeVertices").outputs
    pt = lambda v, k, kind: net("GeometryNodeFieldAtIndex", {"Value": v, "Index": ev[k]}, data_type=kind, domain="POINT").outputs[0]
    for k in (0, 1):
        plain = pick(greater(net, vif, .5), vec("ak_nm"), vec("ak_n1" if k == 0 else "ak_n0"))
        for name, v in ((f"ak_q{k}", vec("ak_p")), (f"ak_o{k}", plain)):
            wire = net("GeometryNodeStoreNamedAttribute", {0: wire, "Name": name, "Value": pt(v, k, "FLOAT_VECTOR")}, data_type="FLOAT_VECTOR", domain="EDGE").outputs[0]
        wire = store(net, wire, f"ak_e{k}", pt(load(net, "ak_ef"), k, "FLOAT"), "EDGE")
        wire = store(net, wire, f"ak_g{k}", pt(load(net, "ak_gr"), k, "FLOAT"), "EDGE")
    return wire


WORK = 6000.0


def union(net, geo, line, half, loose):
    """Soude les morceaux du trait en une seule surface : un trait à demi transparent garde partout la même teinte.
    Trop de morceaux empilés (trait bien plus large que ses segments) prendraient des secondes : ils restent alors séparés.
    Un trait qui serpente (loose, ou virages plus serrés que lui) aussi : la soudure y laisserait des trous"""
    n = net("GeometryNodeAttributeDomainSize", {0: geo}, component="MESH").outputs["Face Count"]
    letters = net("GeometryNodeAttributeStatistic", {0: geo, 2: net("GeometryNodeInputNamedAttribute", {"Name": "ak_lettre"}, data_type="FLOAT").outputs["Exists"]}, data_type="FLOAT", domain="POINT").outputs["Max"]
    few = net("FunctionNodeBooleanMath", {0: net("FunctionNodeCompare", {0: net.math("MULTIPLY", net.math("MULTIPLY", n, n), net.math("DIVIDE", half, net.math("MAXIMUM", net("GeometryNodeCurveLength", {0: line}).outputs[0], .01))), 1: WORK}, data_type="FLOAT", operation="LESS_THAN").outputs[0], 1: greater(net, .5, letters)}, operation="AND").outputs[0]
    c = net("GeometryNodeMeshToCurve", {0: flatten(net, geo)}).outputs[0]
    turn = net("ShaderNodeSeparateXYZ", {0: net.vec("CROSS_PRODUCT", position(net), net("GeometryNodeInputTangent").outputs[0])}).outputs[2]
    c = net("GeometryNodeReverseCurve", {0: c, 1: greater(net, 0.0, total(net, turn))}).outputs[0]
    many = greater(net, net("GeometryNodeAttributeStatistic", {0: geo, 2: load(net, "ak_serre")}, data_type="FLOAT", domain="POINT").outputs["Max"], .5)
    good = net("FunctionNodeBooleanMath", {0: few, 1: net("FunctionNodeBooleanMath", {0: loose, 1: many}, operation="OR").outputs[0]}, operation="NIMPLY").outputs[0]
    f = net("GeometryNodeFillCurve", {0: either(net, good, None, c)})       # rien à remplir s'il ne servira pas : sur des milliers de morceaux, Blender y passerait des secondes, ou se fermerait
    f.inputs["Fill Rule"].default_value = "Non-Zero"
    far = lambda g, target, on: net("GeometryNodeAttributeStatistic", {0: g, 2: net("GeometryNodeProximity", {0: target}, target_element="FACES").outputs["Distance"]}, data_type="FLOAT", domain=on).outputs["Max"]
    laid = either(net, good, None, flatten(net, geo))
    wrong = greater(net, net.math("MAXIMUM", far(f.outputs[0], laid, "FACE"), far(laid, f.outputs[0], "POINT")), net.math("ADD", net.math("MULTIPLY", half, 1.5), 1e-4))
    good = net("FunctionNodeBooleanMath", {0: good, 1: wrong}, operation="NIMPLY").outputs[0]      # chaque face soudée reste contre un morceau (les angles débordent d'un rien), chaque morceau est couvert : sinon Blender a rempli ce que le trait entoure (comparer les surfaces totales ne verrait pas une vitre bouchée parmi cent)
    return either(net, good, geo, f.outputs[0]), good


def swell(net, I):
    """Onde d'épaisseur : le trait gonfle et s'affine. Sur un tracé fermé, un nombre entier d'ondes : aucune couture"""
    ln, at = net("GeometryNodeSplineLength").outputs[0], net("GeometryNodeSplineParameter").outputs[0]
    n = net.math("DIVIDE", ln, px(net, I["Longueur d'onde"], .02))
    n = net("GeometryNodeSwitch", {0: net("GeometryNodeInputSplineCyclic").outputs[0], 1: n, 2: net.math("MAXIMUM", net.math("ROUND", n), 1.0)}, input_type="FLOAT").outputs[0]
    a = net.math("ADD", net.math("MULTIPLY", net.math("MULTIPLY", at, n), 6.2831853), net.math("RADIANS", I["Phase de l'onde"]))
    return net.math("SUBTRACT", 1.0, net.math("MULTIPLY", net.math("MULTIPLY", I["Onde d'épaisseur"], .01), net.math("SUBTRACT", .5, net.math("MULTIPLY", net.math("COSINE", a), .5))))


def shake(net, I):
    """Tremblé : le trait s'écarte un peu du tracé, comme à la main"""
    p = net.vec("DIVIDE", position(net), net.xyz(*(px(net, I["Taille du tremblé"], .02),) * 3))
    n = net("ShaderNodeTexNoise", {"Vector": p, "W": net.math("DIVIDE", I["Évolution du tremblé"], 180.0), "Scale": 1.0, "Detail": 1.0}, noise_dimensions="4D")
    k = net.math("MULTIPLY", px(net, I["Tremblé"]), 4.0)
    return net.vec("MULTIPLY", net.vec("SUBTRACT", n.outputs["Color"], (.5, .5, .5)), net.xyz(k, k, 0.0))


def ramp(net, I, box):
    """Dégradé droit, d'un bord à l'autre de la forme. 0° : du haut vers le bas, 90° : de gauche à droite"""
    a = net.math("RADIANS", I["Angle du dégradé"])
    d = net.xyz(net.math("SINE", a), net.math("MULTIPLY", net.math("COSINE", a), -1.0))
    size, mid = net.vec("SUBTRACT", box["Max"], box["Min"]), net.vec("MULTIPLY", net.vec("ADD", box["Max"], box["Min"]), (.5, .5, .5))
    ln = net.math("MAXIMUM", net.vec("DOT_PRODUCT", net.vec("ABSOLUTE", d), size), EPS)
    return net("ShaderNodeClamp", {0: net.math("ADD", net.math("DIVIDE", net.vec("DOT_PRODUCT", net.vec("SUBTRACT", position(net), mid), d), ln), .5)}).outputs[0]


def stroke(net, geo, I, rough=False):
    kept, geo = frozen(net, geo)
    main, solid, curves, halos = split(net, geo, I["Matière"])
    aside = greater(net, net("GeometryNodeAttributeDomainSize", {0: kept}, component="MESH").outputs["Face Count"], 0)
    main, solid = either(net, aside, main, kept), either(net, aside, solid, kept)
    half = net.math("MULTIPLY", I["Largeur"], .005)
    side = net.math("MULTIPLY", half, net("ShaderNodeMapRange", {0: I["Placement"], 1: 1.0, 2: 2.0, 3: -1.0, 4: 1.0}).outputs[0])
    ring = net("GeometryNodeSwitch", {0: net("GeometryNodeInputSplineCyclic").outputs[0], 1: 0.0, 2: side}, input_type="FLOAT").outputs[0]      # un tracé ouvert n'a ni dedans ni dehors
    curves = either(net, greater(net, I["Placement"], .5), curves, push(net, curves, solid, ring))
    I = {**I, "Angles": net("GeometryNodeSwitch", {0: net("FunctionNodeCompare", {0: I["Placement"], 1: 1.0, "Epsilon": .3}, data_type="FLOAT", operation="EQUAL").outputs[0], 1: I["Angles"], 2: net.math("MAXIMUM", I["Angles"], 1.0)}, input_type="FLOAT").outputs[0]}      # à l'intérieur, le bord du trait est celui de la forme : ses angles restent vifs
    box = net("GeometryNodeBoundBox", {0: curves}).outputs
    trimmed = net("GeometryNodeTrimCurve", {0: curves, 2: net.math("MULTIPLY", I["Début"], .01), 3: net.math("MULTIPLY", I["Fin"], .01)}).outputs[0]
    full_ = net("FunctionNodeBooleanMath", {0: greater(net, I["Début"], .001), 1: greater(net, 99.999, I["Fin"])}, operation="NOR").outputs[0]
    line = either(net, full_, trimmed, curves)          # entier, un tracé fermé n'a pas de bouts
    waved, shaky, along = greater(net, I["Onde d'épaisseur"], .01), greater(net, I["Tremblé"], .01), greater(net, I["Dégradé"], 1.5)
    both = lambda x, y: net("FunctionNodeBooleanMath", {0: x, 1: y}, operation="OR").outputs[0]
    taper = greater(net, net.math("ADD", I["Effilé au début"], I["Effilé à la fin"]), .01)
    thin = both(both(taper, waved), both(shaky, along))
    fine = net("GeometryNodeResampleCurve", {0: line})
    fine.inputs["Mode"].default_value, fine.inputs["Length"].default_value = "Length", .04
    line = either(net, thin, line, fine.outputs[0])
    line = either(net, shaky, line, net("GeometryNodeSetPosition", {0: line, "Offset": shake(net, I)}).outputs[0])
    t = net("GeometryNodeSplineParameter").outputs[0]
    ease = lambda x, n: net("ShaderNodeMapRange", {0: x, 1: 0.0, 2: net.math("MAXIMUM", net.math("MULTIPLY", I[n], .01), 1e-4)}, interpolation_type="SMOOTHSTEP").outputs[0]
    k = net("GeometryNodeSwitch", {0: taper, 1: 1.0, 2: net.math("MULTIPLY", ease(t, "Effilé au début"), ease(net.math("SUBTRACT", 1.0, t), "Effilé à la fin"))}, input_type="FLOAT").outputs[0]
    k = net("GeometryNodeSwitch", {0: waved, 1: k, 2: net.math("MULTIPLY", k, swell(net, I))}, input_type="FLOAT").outputs[0]
    line = store(net, store(net, line, "ak_ef", k), "ak_gr", t)
    line = either(net, greater(net, I["Tirets"], .01), line, dashes(net, line, I))
    centre, tied = line, band(net, exact(net, line), half, I)
    one, good = union(net, tied, line, half, both(waved, shaky))
    line = either(net, along, one, tied)
    if rough:
        line = deep(net, line, exact(net, centre), half, net("FunctionNodeBooleanMath", {0: good, 1: along}, operation="NIMPLY").outputs[0],
                    solid, net("FunctionNodeBooleanMath", {0: greater(net, I["Placement"], 1.5), 1: greater(net, I["Garder le fond"], 50.0 - EPS)}, operation="AND").outputs[0])
    line = net("GeometryNodeSetPosition", {0: line, "Offset": (0, 0, .003)}).outputs[0]
    straight = both(greater(net, .5, I["Dégradé"]), along)
    line = either(net, straight, store(net, line, "ak_gr", ramp(net, I, box)), either(net, along, store(net, line, "ak_gr", 0.0), line))
    line = net("GeometryNodeSetMaterial", {"Geometry": line, "Material": I["Matière 2"]}).outputs[0]
    line = either(net, greater(net, net.math("MULTIPLY", half, net.math("SUBTRACT", I["Fin"], I["Début"])), EPS), None, line)
    bg = net("FunctionNodeCompare", {0: I["Garder le fond"], 1: 50.0}, data_type="FLOAT", operation="GREATER_EQUAL").outputs[0]
    main = net("GeometryNodeRemoveAttribute", {0: main, "Name": KEEP}).outputs[0]
    # sans fond, la matière du calque ne servirait plus à rien et perdrait sa place ; dans une compo posée, le trait en prendrait la couleur. Un point invisible la tient
    spot = net("GeometryNodeSampleIndex", {0: curves, 1: net("GeometryNodeInputPosition").outputs[0], 2: 0}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
    pin = net("GeometryNodeSetMaterial", {"Geometry": net("GeometryNodeMeshLine", {"Count": 1, "Start Location": spot}).outputs[0], "Material": I["Matière"]}).outputs[0]
    return join(net, either(net, bg, pin, main), line, halos)


BODY = {"corner": corner, "pucker": pucker, "zigzag": zigzag, "offset": offset, "choke": choke, "trim": trim}


DEEP, ZERO = "ak_prof", 1000.0          # la profondeur est rangée décalée : 0 veut dire « ce calque n'en a pas », il reste entier


# ---------------------------------------------------------------- la géométrie
def keep_depth(net, geo, units):
    from .fx_path import store
    return store(net, geo, DEEP, net.math("ADD", net.math("MULTIPLY", units, PX), ZERO))


def deep(net, geo, centre, half, soldered, solid, hug):
    """Le ruban d'un contour, coupé fin, avec la distance à son bord. soldered : d'un seul tenant, son bord se lit tel quel ; sinon, d'après sa ligne du milieu.
    hug : posé à l'extérieur du fond, le bord qui le touche n'en est pas un ; rongé, il laisserait un jour entre les deux"""
    from .fx_geo import border
    from .fx_path import flatten, load
    faces = net("GeometryNodeAttributeDomainSize", {0: geo}, component="MESH").outputs["Face Count"]
    under = lambda n: net("FunctionNodeCompare", {0: faces, 1: n}, data_type="INT", operation="LESS_THAN").outputs[0]
    pick = lambda n, a, b: net("GeometryNodeSwitch", {0: under(n), 1: b, 2: a}, input_type="INT").outputs[0]
    fine = net("GeometryNodeSubdivideMesh", {0: geo, 1: pick(300, 4, pick(1500, 3, pick(8000, 2, 1)))}).outputs[0]
    touch = net("FunctionNodeCompare", {0: net("GeometryNodeProximity", {0: solid}, target_element="FACES").outputs["Distance"], 1: .005}, data_type="FLOAT", operation="LESS_THAN").outputs[0]
    both = lambda op, x, y: net("FunctionNodeBooleanMath", {0: x, 1: y}, operation=op).outputs[0]
    edges = net("GeometryNodeSeparateGeometry", {0: geo, 1: both("NIMPLY", border(net), both("AND", hug, touch))}, domain="EDGE").outputs[0]
    a = net("GeometryNodeProximity", {0: edges}, target_element="EDGES").outputs["Distance"]
    wire = net("GeometryNodeCurveToMesh", {0: flatten(net, centre)}).outputs[0]
    at = net("GeometryNodeSampleNearest", {0: wire}, domain="POINT").outputs[0]
    wide = net("GeometryNodeSampleIndex", {0: wire, 1: load(net, "ak_ef"), 2: at}, data_type="FLOAT", domain="POINT").outputs[0]
    b = net.math("SUBTRACT", net.math("MULTIPLY", half, wide), net("GeometryNodeProximity", {0: wire}, target_element="EDGES").outputs["Distance"])
    return keep_depth(net, fine, net("GeometryNodeSwitch", {0: soldered, 1: b, 2: a}, input_type="FLOAT").outputs[0])
