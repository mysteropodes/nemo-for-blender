"""Effecteur de copies, tube et corde, extrusion : trois outils de Blender habillés en effets d'After, en nœuds de géométrie."""
from .fx_geo import join, position, px, split
from .fx_path import either, exact, flatten, greater, load, outside, push, right, store

MID, ZONE, TONE = "ak_milieu", "ak_zone", "ak_ton"


def vector(net, name):
    return net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type="FLOAT_VECTOR").outputs["Attribute"]


def keep(net, geo, name, v, domain="POINT"):
    return net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": name, "Value": v}, data_type="FLOAT_VECTOR", domain=domain).outputs[0]


def pick(net, on, a, b, kind="FLOAT"):
    return net("GeometryNodeSwitch", {0: on, 1: a, 2: b}, input_type=kind).outputs[0]


# ---------------------------------------------------------------- effecteur
def piece(net, geo):
    """Le calque entier en une seule pièce, qui retient où est son milieu"""
    b = net("GeometryNodeBoundBox", {0: net("GeometryNodeRealizeInstances", {0: geo}).outputs[0]}).outputs
    return keep(net, net("GeometryNodeGeometryToInstance", {0: geo}).outputs[0], MID, net.vec("MULTIPLY", net.vec("ADD", b["Min"], b["Max"]), (.5, .5, .5)), "INSTANCE")


def effector(i, whole, band, out):
    """Chaque pièce change selon sa distance à la zone. whole : le calque n'est pas encore en pièces. band : une bande au lieu d'un cercle. out : agit en dehors"""
    def body(net, geo, I):
        m, sub = (lambda x, y: net.math("MULTIPLY", x, y)), (lambda x, y: net.math("SUBTRACT", x, y))
        geo = piece(net, geo) if whole else geo
        M = net("GeometryNodeInstanceTransform").outputs[0]
        p = net("FunctionNodeTransformPoint", {"Vector": vector(net, MID), "Transform": M}).outputs[0]
        zone = net("GeometryNodeObjectInfo", {0: I["Dossier"]}, transform_space="RELATIVE").outputs["Transform"]
        q = net("FunctionNodeTransformPoint", {"Vector": p, "Transform": net("FunctionNodeInvertMatrix", {0: zone}).outputs[0]}).outputs[0]
        d = net.math("ABSOLUTE", net("ShaderNodeSeparateXYZ", {0: q}).outputs[0]) if band else net.vec("LENGTH", net.vec("MULTIPLY", q, (1.0, 1.0, 0.0)))
        r = px(net, I["Rayon"], .01)
        soft = net.math("MAXIMUM", m(r, m(I["Bord doux"], .01)), .001)
        w = net("ShaderNodeMapRange", {0: sub(r, d), 1: 0.0, 2: soft}, interpolation_type="SMOOTHERSTEP").outputs[0]
        if out:
            w = sub(1.0, w)
        geo = store(net, geo, f"{ZONE}{i}", w, "INSTANCE")
        w = load(net, f"{ZONE}{i}")
        s = net.math("MAXIMUM", net.math("ADD", 1.0, m(w, sub(m(I["Échelle"], .01), 1.0))), .0001)
        turn = net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, m(net.math("RADIANS", I["Rotation"]), m(w, -1.0)))}).outputs[0]
        slip = net("FunctionNodeTransformDirection", {"Direction": net.xyz(m(px(net, I["Position X"]), w), m(px(net, I["Position Y"]), m(w, -1.0))), "Transform": zone}).outputs[0]      # en pixels de la zone, pas du calque
        go = net.vec("ADD", p, slip)
        A = net("FunctionNodeCombineTransform", {"Translation": go, "Rotation": turn, "Scale": net.xyz(s, s, 1.0)}).outputs[0]
        B = net("FunctionNodeCombineTransform", {"Translation": net.vec("MULTIPLY", p, (-1.0, -1.0, -1.0))}).outputs[0]
        T = net("FunctionNodeMatrixMultiply", {0: A, 1: net("FunctionNodeMatrixMultiply", {0: B, 1: M}).outputs[0]}).outputs[0]
        return net("GeometryNodeSetInstanceTransform", {0: geo, "Transform": T}).outputs[0]
    return body


def zoned(net, i):
    """Dans une matière : à quel point cette pièce est dans la zone de l'effecteur i"""
    return net("ShaderNodeAttribute", attribute_type="INSTANCER", attribute_name=f"{ZONE}{i}").outputs["Fac"]


# ---------------------------------------------------------------- tube, corde, tresse, ressort
SORTS = ("tube", "corde", "tresse", "ressort")


def light(net, I, n):
    """Clarté d'une surface tournée vers n, de 0 à 1"""
    a = net.math("RADIANS", I["Direction de la lumière"])
    d = net.vec("DOT_PRODUCT", n, net.vec("NORMALIZE", net.xyz(net.math("SINE", a), net.math("COSINE", a), .75)))
    return net("ShaderNodeClamp", {0: net.math("ADD", net.math("MULTIPLY", d, .5), .5)}).outputs[0]


def tube(sort):
    def body(net, geo, I):
        m, add, sub, div = (lambda x, y: net.math("MULTIPLY", x, y)), (lambda x, y: net.math("ADD", x, y)), (lambda x, y: net.math("SUBTRACT", x, y)), (lambda x, y: net.math("DIVIDE", x, y))
        main, _solid, curves, halos = split(net, geo, I["Matière"])
        half = net.math("MAXIMUM", m(I["Largeur"], .005), 1e-4)
        turn, ring = px(net, I["Longueur d'un tour"], .04), net("GeometryNodeInputSplineCyclic").outputs[0]
        ln = net("GeometryNodeSplineLength").outputs[0]
        step = net.math("MAXIMUM", net.math("MINIMUM", .05, div(half, 6.0) if sort == "tube" else div(turn, 28.0)), .008)
        line = exact(net, curves)
        line = net("GeometryNodeSeparateGeometry", {0: line, 1: greater(net, ln, .001)}, domain="CURVE").outputs[0]
        line = net("GeometryNodeResampleCurve", {0: line, "Count": net.math("MINIMUM", add(net.math("CEIL", div(ln, step)), 2.0), 3000.0)}).outputs[0]
        # bouts arrondis d'un tracé ouvert : tout se referme sur la dernière demi-largeur
        far = net("GeometryNodeSplineParameter").outputs[1]
        near = net("ShaderNodeClamp", {0: div(net.math("MINIMUM", far, sub(ln, far)), half)}).outputs[0]
        q = m(near, 1.5707963)
        slip = pick(net, ring, m(m(half, sub(sub(1.0, net.math("COSINE", q)), near)), net.math("SIGN", sub(m(ln, .5), far))), 0.0)      # points resserrés au bout : un vrai demi-cercle
        line = store(net, line, "ak_bout", pick(net, ring, net.math("SINE", q), 1.0))
        if sort != "ressort":
            line = store(net, line, "ak_glisse", slip)
            t = net("ShaderNodeSeparateXYZ", {0: net("GeometryNodeInputTangent").outputs[0]}).outputs
            line = net("GeometryNodeSetPosition", {0: line, "Offset": net.xyz(m(t[0], load(net, "ak_glisse")), m(t[1], load(net, "ak_glisse")))}).outputs[0]
        cap = load(net, "ak_bout")
        thick = half
        if sort != "tube":
            count = net.math("ROUND", I["Brins"])
            n = net.math("MAXIMUM", count, {"corde": 2.0, "tresse": 3.0}[sort]) if sort != "ressort" else 1
            dup = net("GeometryNodeDuplicateElements", {0: line, 2: n}, domain="SPLINE")
            line = store(net, dup.outputs[0], "ak_brin", div(dup.outputs[1], n), "CURVE")
            turns = div(ln, turn)
            turns = pick(net, ring, turns, net.math("MAXIMUM", net.math("ROUND", turns), 1.0))      # un tracé fermé fait un nombre entier de tours : pas de couture
            a = m(add(add(m(turns, net("GeometryNodeSplineParameter").outputs[0]), load(net, "ak_brin")), div(I["Rotation"], 360.0)), 6.2831853)
            if sort == "corde":
                k = net.math("SINE", div(3.14159265, n))
                thick = m(half, div(k, add(1.0, k)))
                thick = m(thick, 1.12)                  # les brins se touchent, sans jour entre eux
                wide = high = sub(half, thick)
                side, up = m(net.math("COSINE", a), wide), m(net.math("SINE", a), high)
            elif sort == "tresse":
                thick = m(half, div(1.15, n))
                side, up = m(net.math("SINE", a), sub(half, thick)), m(net.math("SINE", m(a, 2.0)), thick)
            else:
                thick = net.math("MINIMUM", m(I["Épaisseur du fil"], .005), half)
                side, up = m(net.math("COSINE", a), sub(half, thick)), m(net.math("SINE", a), sub(half, thick))
            t = net("ShaderNodeSeparateXYZ", {0: net("GeometryNodeInputTangent").outputs[0]}).outputs
            if sort != "ressort":
                side, up = m(side, cap), m(up, cap)
            line = net("GeometryNodeSetPosition", {0: line, "Offset": net.xyz(m(m(t[1], side), -1.0), m(t[0], side), up)}).outputs[0]
        if sort != "ressort":
            thick = m(thick, cap)
        disc = net("GeometryNodeCurvePrimitiveCircle", {0: 10 if sort == "ressort" else 16}, mode="RADIUS")
        disc.inputs["Radius"].default_value = 1.0
        skin = net("GeometryNodeCurveToMesh", {0: line, 1: disc.outputs[0], "Scale": thick, "Fill Caps": sort == "ressort"}).outputs[0]
        nor, at = net("GeometryNodeInputNormal").outputs[0], net("ShaderNodeSeparateXYZ", {0: position(net)}).outputs
        tone = light(net, I, nor)
        if sort != "tube":                              # ce qui passe derrière est plus sombre
            tone = m(tone, net("ShaderNodeMapRange", {0: at[2], 1: m(half, -.8), 2: m(half, .3), 3: .35 if sort == "ressort" else .6, 4: 1.0}).outputs[0])
        skin = store(net, skin, TONE, tone)
        skin = net("GeometryNodeDeleteGeometry", {0: skin, 1: greater(net, 0.0, net("ShaderNodeSeparateXYZ", {0: nor}).outputs[2])}, domain="FACE").outputs[0]
        skin = net("GeometryNodeSortElements", {0: skin, "Sort Weight": at[2]}, domain="FACE").outputs[0]      # le fond d'abord : Blender dessine dans cet ordre
        skin = net("GeometryNodeSetPosition", {0: skin, "Position": net.xyz(at[0], at[1], net.math("ADD", .003, net("ShaderNodeClamp", {0: div(m(at[2], .001), half), 1: -.001, 2: .001}).outputs[0]))}).outputs[0]      # presque à plat, sinon il percerait les calques du dessus
        skin = net("GeometryNodeSetMaterial", {"Geometry": skin, "Material": I["Matière 2"]}).outputs[0]
        skin = either(net, greater(net, I["Largeur"], .01), None, skin)
        return join(net, either(net, greater(net, I["Garder le fond"], 50.0), None, main), skin, halos)
    return body


# ---------------------------------------------------------------- extrusion et biseau
SLICES = 14


def inward(net, line, solid, b):
    """De combien chaque point du bord rentre pour le biseau : pas plus loin que le milieu de la forme, sinon il ressortirait de l'autre côté d'une pointe"""
    p, wire = position(net), net("GeometryNodeCurveToMesh", {0: line}).outputs[0]
    m = net.vec("SUBTRACT", net("GeometryNodeSampleIndex", {0: push(net, line, solid, -1.0), 1: p, 2: net("GeometryNodeInputIndex").outputs[0]}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0], p)
    face, go = flatten(net, solid), lambda t: net.vec("MULTIPLY", m, net.xyz(t, t, 0.0))

    def room(t):
        q = net.vec("ADD", p, go(t))
        d = net("GeometryNodeProximity", {0: wire, "Sample Position": q}, target_element="EDGES").outputs["Distance"]
        out = net("GeometryNodeProximity", {0: face, "Sample Position": q}, target_element="FACES").outputs["Distance"]
        return greater(net, net.math("SUBTRACT", d, net.math("MULTIPLY", net.math("GREATER_THAN", out, .001), 1e4)), net.math("SUBTRACT", net.math("MULTIPLY", t, .99), 2e-4))      # dehors : jamais assez de place
    lo, hi = 0.0, b
    for _k in range(9):
        t = net.math("MULTIPLY", net.math("ADD", lo, hi), .5)
        ok = room(t)
        lo, hi = pick(net, ok, lo, t), pick(net, ok, t, hi)
    return go(pick(net, room(b), lo, b))


def extrude(net, geo, I):
    m = lambda x, y: net.math("MULTIPLY", x, y)
    grow = lambda v, k: net.vec("MULTIPLY", v, net.xyz(k, k, 0.0))
    main, solid, curves, halos = split(net, geo, I["Matière"])
    a = net.math("RADIANS", I["Direction"])
    way = net.xyz(net.math("SINE", a), net.math("COSINE", a))
    far = grow(way, px(net, I["Profondeur"]))
    b = px(net, I["Biseau"], 0.0)
    line = exact(net, curves)

    def dress(faces, mat="Matière 2"):
        return net("GeometryNodeSetMaterial", {"Geometry": faces, "Material": I[mat]}).outputs[0]

    def tone(v, toward, flat=1.0):
        """Clarté du flanc d'arête v ; toward : son côté dehors"""
        t = net("ShaderNodeSeparateXYZ", {0: net.vec("NORMALIZE", v)}).outputs
        n = net.xyz(m(t[1], -1.0), t[0])
        s = net.math("SIGN", net.math("ADD", net.vec("DOT_PRODUCT", n, toward), 1e-7))
        return net.math("ADD", m(light(net, I, grow(n, s)), flat), (1.0 - flat) * .75)      # flat : un biseau est à moitié tourné vers nous, donc moins contrasté
    # les flancs : seulement ceux tournés vers la profondeur, les autres sont cachés par la forme
    wire = net("GeometryNodeCurveToMesh", {0: store(net, line, "ak_dehors", outside(net, solid, right(net)))}).outputs[0]
    ev = net("GeometryNodeInputMeshEdgeVertices").outputs
    t = net("ShaderNodeSeparateXYZ", {0: net.vec("SUBTRACT", ev[3], ev[2])}).outputs
    face = net.vec("DOT_PRODUCT", grow(net.xyz(t[1], m(t[0], -1.0)), load(net, "ak_dehors")), way)
    wire = net("GeometryNodeSeparateGeometry", {0: wire, 1: greater(net, face, 0.0)}, domain="EDGE").outputs[0]
    dup = net("GeometryNodeDuplicateElements", {0: wire, 2: SLICES}, domain="EDGE")
    rows = store(net, dup.outputs[0], "ak_rang", net.math("DIVIDE", dup.outputs[1], float(SLICES)), "EDGE")
    ev = net("GeometryNodeInputMeshEdgeVertices").outputs
    rows = store(net, rows, TONE, tone(net.vec("SUBTRACT", ev[3], ev[2]), way), "EDGE")
    first = lambda name: net("GeometryNodeFieldAtIndex", {"Value": load(net, name), "Index": net("GeometryNodeEdgesOfVertex").outputs[0]}, data_type="FLOAT", domain="EDGE").outputs[0]
    rows = store(net, store(net, rows, "ak_p0", first("ak_rang")), "ak_p1", first(TONE))
    rows = net("GeometryNodeSetPosition", {0: rows, "Offset": grow(far, load(net, "ak_p0"))}).outputs[0]
    ex = net("GeometryNodeExtrudeMesh", {0: rows, "Offset": grow(far, 1.04 / SLICES), "Offset Scale": 1.0}, mode="EDGES")
    side = net("GeometryNodeSeparateGeometry", {0: ex.outputs[0], 1: ex.outputs["Side"]}, domain="FACE").outputs[0]
    side = net("GeometryNodeRemoveAttribute", {0: side, "Name": TONE}).outputs[0]
    side = store(net, side, TONE, load(net, "ak_p1"))
    side = net("GeometryNodeSortElements", {0: side, "Sort Weight": m(load(net, "ak_p0"), -1.0)}, domain="FACE").outputs[0]
    side = either(net, greater(net, I["Profondeur"], .01), None, dress(side))
    # le biseau : une couronne entre le bord et le même tracé rentré
    line = flatten(net, line)
    gap = net.vec("DISTANCE", position(net), net("GeometryNodeFieldAtIndex", {"Value": position(net), "Index": net("GeometryNodeOffsetPointInCurve", {0: net("GeometryNodeInputIndex").outputs[0], 1: 1}).outputs[1]}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0])
    line = net("GeometryNodeSubdivideCurve", {0: line, "Cuts": net.math("MINIMUM", net.math("FLOOR", net.math("DIVIDE", gap, .03)), 40.0)}).outputs[0]      # assez de points pour que deux pentes se rejoignent proprement
    ring = keep(net, line, "ak_creux", inward(net, line, solid, b))
    lone = net("GeometryNodeDuplicateElements", {0: net("GeometryNodeCurveToMesh", {0: ring}).outputs[0], 2: 1}, domain="EDGE").outputs[0]
    ev = net("GeometryNodeInputMeshEdgeVertices").outputs
    hole = net("GeometryNodeFieldOnDomain", {0: vector(net, "ak_creux")}, data_type="FLOAT_VECTOR", domain="EDGE").outputs[0]
    lone = store(net, lone, TONE, tone(net.vec("SUBTRACT", ev[3], ev[2]), grow(hole, -1.0), .7), "EDGE")
    lone = store(net, lone, "ak_p1", first(TONE))
    ex = net("GeometryNodeExtrudeMesh", {0: lone, "Offset": (0.0, 0.0, 0.0), "Offset Scale": 0.0}, mode="EDGES")
    slope = net("GeometryNodeSetPosition", {0: ex.outputs[0], 1: ex.outputs["Top"], "Offset": vector(net, "ak_creux")}).outputs[0]
    slope = net("GeometryNodeSeparateGeometry", {0: slope, 1: net("GeometryNodeInputMeshFaceArea").outputs[0]}, domain="FACE").outputs[0]
    slope = net("GeometryNodeRemoveAttribute", {0: slope, "Name": TONE}).outputs[0]
    slope = dress(store(net, slope, TONE, load(net, "ak_p1")), "Matière 3")
    top = join(net, main, net("GeometryNodeSetPosition", {0: slope, "Offset": (0.0, 0.0, .0008)}).outputs[0])
    return join(net, halos, side, either(net, greater(net, b, .0005), main, top))


BODY = {"extrude": extrude}
