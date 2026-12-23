"""Effets de forme : contour, ombre, lueur, flou des bords et déformations, en nœuds de géométrie."""
import bpy
from .blending import image_node
from .langue import fr
from .comp import PX
from .fx import F, FX, GEO, aim, full, prop
from . import fx_plus
from .net import Net

VERSION = "16"
NAME = "Nemo Kit – {} v" + VERSION
MOD = "AK "


def group(name, floats, body, home=False):
    """Crée une fois le groupe ; body(net, géométrie, entrées) → géométrie. Entrées : réglages, puis « Matière » et « Matière 2 »."""
    full = NAME.format(name)
    g = bpy.data.node_groups.get(full)
    if g:
        return g
    g = bpy.data.node_groups.new(full, "GeometryNodeTree")
    g.is_modifier = True
    for n, t, way in [("Géométrie", "Geometry", "INPUT")] + [(f, "Float", "INPUT") for f in floats] + [("Matière", "Material", "INPUT"), ("Matière 2", "Material", "INPUT"), ("Matière 3", "Material", "INPUT")] + [("Dossier", "Object", "INPUT")] * home + [("Géométrie", "Geometry", "OUTPUT")]:
        g.interface.new_socket(n, in_out=way, socket_type="NodeSocket" + t)
    net = Net(g)
    gi = net("NodeGroupInput")
    res = body(net, gi.outputs[0], {s.name: s for s in gi.outputs if s.name and s.name != "Géométrie"})
    net("NodeGroupOutput", {0: res})
    return g


def refill(net, curves, mat, letters):
    """Remplit des tracés. Sur un texte animé, chaque point reprend l'opacité et la couleur de sa lettre : le remplissage les oublie"""
    f = net("GeometryNodeSetMaterial", {"Geometry": net("GeometryNodeFillCurve", {0: curves}).outputs[0], "Material": mat}).outputs[0]
    return letter(net, f, net("GeometryNodeCurveToMesh", {0: curves}).outputs[0]) if letters else f


def letter(net, geo, src, melt=0):
    """Donne à chaque point l'opacité et la couleur de la lettre la plus proche ; melt : passage adouci d'une lettre à l'autre"""
    from .text_range import A, COL
    at = net("GeometryNodeSampleNearest", {0: src}, domain="POINT").outputs[0]
    for name, kind in ((A, "FLOAT"), (COL, "FLOAT_COLOR")):
        v = net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type=kind).outputs["Attribute"]
        v = net("GeometryNodeSampleIndex", {0: src, 1: v, 2: at}, data_type=kind, domain="POINT").outputs[0]
        if melt:
            v = net("GeometryNodeBlurAttribute", {0: v, 1: melt}, data_type=kind).outputs[0]
        geo = net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": name, "Value": v}, data_type=kind, domain="POINT").outputs[0]
    return geo


def split(net, geo, mat):
    """→ (à montrer tel quel, silhouette pleine, tracés du contour, ombres et lueurs déjà posées).
    Accepte tracés, surfaces ou lettres instanciées."""
    sep = net("GeometryNodeSeparateComponents", {0: geo})
    mark = net("GeometryNodeInputNamedAttribute", {"Name": "ak_halo"}, data_type="BOOLEAN").outputs["Attribute"]
    part = net("GeometryNodeSeparateGeometry", {0: sep.outputs["Instances"], 1: mark}, domain="INSTANCE").outputs
    halos, letters = part[0], part[1]
    fill = net("GeometryNodeSetMaterial", {"Geometry": net("GeometryNodeFillCurve", {0: sep.outputs["Curve"]}).outputs[0], "Material": mat}).outputs[0]
    main = join(net, fill, sep.outputs["Mesh"], letters)
    solid = net("GeometryNodeRealizeInstances", {0: main}).outputs[0]
    inst = net("GeometryNodeRealizeInstances", {0: join(net, sep.outputs["Mesh"], letters)}).outputs[0]
    curves = join(net, sep.outputs["Curve"], net("GeometryNodeMeshToCurve", {0: inst, 1: border(net)}).outputs[0])
    return main, solid, curves, join(net, halos, sep.outputs["Grease Pencil"])      # traits bruts invisibles : le cadre du calque


def border(net):
    n = net("GeometryNodeInputMeshEdgeNeighbors").outputs[0]
    return net("FunctionNodeCompare", {0: n, 1: 1}, data_type="INT", operation="EQUAL").outputs[0]


def join(net, *geos):
    n = net("GeometryNodeJoinGeometry")
    for g in reversed(geos):                            # le dernier branché passe en premier : le premier cité se dessine dessous
        net.tree.links.new(g, n.inputs[0])
    return n.outputs[0]


def position(net):
    return net("GeometryNodeInputPosition").outputs[0]


def outline(net, geo, mat, offset, letters=False):
    """Forme ou texte : on déplace le contour, puis on le remplit. Déplacer la surface la replierait sur elle-même."""
    main, _solid, curves, halos = split(net, geo, mat)
    res = net("GeometryNodeResampleCurve", {0: curves})
    res.inputs["Mode"].default_value = "Length"
    res.inputs["Length"].default_value = .03
    moved = net("GeometryNodeSetPosition", {0: res.outputs[0], "Offset": offset(position(net))}).outputs[0]
    return join(net, refill(net, moved, mat, letters), halos)


def outline_bare(net, geo, mat, offset):
    """Comme outline, mais rend les tracés : un tracé ouvert déformé reste ouvert pour le Contour qui suit"""
    _main, _solid, curves, halos = split(net, geo, mat)
    res = net("GeometryNodeResampleCurve", {0: curves})
    res.inputs["Mode"].default_value = "Length"
    res.inputs["Length"].default_value = .03
    return join(net, net("GeometryNodeSetPosition", {0: res.outputs[0], "Offset": offset(position(net))}).outputs[0], halos)


def by_letter(net, geo, mat, offset):
    return outline(net, geo, mat, offset, True)


def deform(net, geo, mat, offset):
    """offset(position) → décalage. Les tracés sont redécoupés finement, les images quadrillées."""
    sep = net("GeometryNodeSeparateComponents", {0: geo})
    res = net("GeometryNodeResampleCurve", {0: sep.outputs["Curve"]})
    res.inputs["Mode"].default_value = "Length"
    res.inputs["Length"].default_value = .05
    faces = net("GeometryNodeAttributeDomainSize", {0: sep.outputs["Mesh"]}, component="MESH").outputs["Face Count"]
    level = net("GeometryNodeSwitch", {0: net("FunctionNodeCompare", {0: faces, 1: 5}, data_type="INT", operation="LESS_THAN").outputs[0], 1: 0, 2: 6}, input_type="INT").outputs[0]
    fine = net("GeometryNodeSubdivideMesh", {0: sep.outputs["Mesh"], 1: level}).outputs[0]
    d = offset(position(net))
    curve = net("GeometryNodeSetPosition", {0: res.outputs[0], "Offset": d}).outputs[0]
    mesh = net("GeometryNodeSetPosition", {0: fine, "Offset": d}).outputs[0]
    fill = net("GeometryNodeSetMaterial", {"Geometry": net("GeometryNodeFillCurve", {0: curve}).outputs[0], "Material": mat}).outputs[0]
    return join(net, fill, mesh, sep.outputs["Instances"])


def from_home(how):
    """Même déformation, calculée dans le repère du dossier : elle traverse tous ses calques d'un seul tenant"""
    def run(net, geo, mat, offset):
        m = net("GeometryNodeObjectInfo", {0: run.home}, transform_space="RELATIVE").outputs["Transform"]
        back = net("FunctionNodeInvertMatrix", {0: m}).outputs[0]

        def moved(p):
            q = net.vec("MULTIPLY", net("FunctionNodeTransformPoint", {"Vector": p, "Transform": back}).outputs[0], (1.0, 1.0, 0.0))
            return net("FunctionNodeTransformDirection", {"Direction": offset(q), "Transform": m}).outputs[0]
        return how(net, geo, mat, moved)
    return run


def px(net, s, lo=None):
    v = net.math("MULTIPLY", s, .01)
    return net.math("MAXIMUM", v, lo) if lo is not None else v


def turb(net, geo, I, how=deform):
    def off(p):
        n = net("ShaderNodeTexNoise", {"Vector": net.vec("SCALE", p), "W": net.math("DIVIDE", I["Évolution"], 180.0), "Scale": 1.0, "Detail": 1.0}, noise_dimensions="4D")
        sc = n.inputs["Vector"].links[0].from_node
        net.put(sc.inputs["Scale"], net.math("DIVIDE", 1.0, px(net, I["Taille"], .02)))
        d = net.vec("MULTIPLY", net.vec("SUBTRACT", n.outputs["Color"], (.5, .5, .5)), (4.0, 4.0, 0.0))
        s = net("ShaderNodeVectorMath", {0: d}, operation="SCALE")
        net.put(s.inputs["Scale"], px(net, I["Quantité"]))
        return s.outputs[0]
    return how(net, geo, I["Matière"], off)


def wave(net, geo, I, how=deform):
    def off(p):
        x = net("ShaderNodeSeparateXYZ", {0: p}).outputs[0]
        t = net.math("MULTIPLY", net("GeometryNodeInputSceneTime").outputs["Seconds"], I["Vitesse"])
        turns = net.math("SUBTRACT", net.math("DIVIDE", x, px(net, I["Largeur"], .02)), net.math("ADD", t, net.math("DIVIDE", I["Phase"], 360.0)))
        return net.xyz(0.0, net.math("MULTIPLY", net.math("SINE", net.math("MULTIPLY", turns, 6.2831853)), px(net, I["Hauteur"])))
    return how(net, geo, I["Matière"], off)


def around(net, I, p):
    """→ (écart au centre, distance au bord de 1 au centre à 0 sur le rayon)"""
    d = net.vec("SUBTRACT", net.vec("MULTIPLY", p, (1.0, 1.0, 0.0)), net.xyz(px(net, I["Centre X"]), net.math("MULTIPLY", px(net, I["Centre Y"]), -1.0)))
    k = net.math("SUBTRACT", 1.0, net.math("DIVIDE", net.vec("LENGTH", d), px(net, I["Rayon"], .01)))
    return d, net.math("MAXIMUM", k, 0.0)


def twirl(net, geo, I, how=deform):
    def off(p):
        d, k = around(net, I, p)
        a = net.math("MULTIPLY", net.math("RADIANS", I["Angle"]), net.math("MULTIPLY", net.math("MULTIPLY", k, k), -1.0))
        turned = net("ShaderNodeVectorRotate", {"Vector": d, "Angle": a}, rotation_type="Z_AXIS").outputs[0]
        return net.vec("SUBTRACT", turned, d)
    return how(net, geo, I["Matière"], off)


def bulge(net, geo, I, how=deform):
    def off(p):
        d, k = around(net, I, p)
        s = net("ShaderNodeVectorMath", {0: d}, operation="SCALE")
        net.put(s.inputs["Scale"], net.math("MULTIPLY", net.math("MULTIPLY", k, k), net.math("MULTIPLY", I["Hauteur"], .01)))
        return s.outputs[0]
    return how(net, geo, I["Matière"], off)


def pin(net, geo, I, how=deform):
    """Quatre coins : la perspective vraie qui envoie le cadre du calque sur ses quatre coins déplacés"""
    if getattr(how, "frame", None):                     # sur un dossier, les coins sont ceux de la compo
        w, h = how.frame
        lo, hi = (-w / 2, -h / 2, 0.0), (w / 2, h / 2, 0.0)
    else:
        b = net("GeometryNodeBoundBox", {0: net("GeometryNodeRealizeInstances", {0: geo}).outputs[0]}).outputs
        lo, hi = b["Min"], b["Max"]
    size = net.vec("MAXIMUM", net.vec("SUBTRACT", hi, lo), (1e-4, 1e-4, 1e-4))
    m, a, s = (lambda x, y: net.math("MULTIPLY", x, y)), (lambda x, y: net.math("ADD", x, y)), (lambda x, y: net.math("SUBTRACT", x, y))
    L, H = net("ShaderNodeSeparateXYZ", {0: lo}).outputs, net("ShaderNodeSeparateXYZ", {0: hi}).outputs
    at = lambda x, y, n: (a(x, px(net, I[n + " X"])), s(y, px(net, I[n + " Y"])))
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = at(L[0], L[1], "Bas gauche"), at(H[0], L[1], "Bas droite"), at(H[0], H[1], "Haut droite"), at(L[0], H[1], "Haut gauche")
    ax, ay, bx, by = s(x1, x2), s(y1, y2), s(x3, x2), s(y3, y2)
    sx, sy = a(s(x0, x1), s(x2, x3)), a(s(y0, y1), s(y2, y3))
    den = s(m(ax, by), m(bx, ay))
    g, h = net.math("DIVIDE", s(m(sx, by), m(bx, sy)), den), net.math("DIVIDE", s(m(ax, sy), m(sx, ay)), den)

    def off(p):
        q = net("ShaderNodeSeparateXYZ", {0: net.vec("DIVIDE", net.vec("SUBTRACT", p, lo), size)}).outputs
        u, v = q[0], q[1]
        w = a(a(m(g, u), m(h, v)), 1.0)
        w = net.math("MULTIPLY", net.math("SIGN", w), net.math("MAXIMUM", net.math("ABSOLUTE", w), .02))
        one = lambda o, i, j: net.math("DIVIDE", a(a(m(a(s(i, o), m(g, i)), u), m(a(s(j, o), m(h, j)), v)), o), w)
        r = net("ShaderNodeSeparateXYZ", {0: p}).outputs
        return net.xyz(s(one(x0, x1, x3), r[0]), s(one(y0, y1, y3), r[1]))
    return how(net, geo, I["Matière"], off)


def tile_image(net, geo, I):
    """Image : le rectangle prend la taille de sortie, la matière répète l'image dedans"""
    b = net("GeometryNodeBoundBox", {0: geo}).outputs
    mid = net.vec("MULTIPLY", net.vec("ADD", b["Min"], b["Max"]), (.5, .5, .5))
    k = net.xyz(net.math("MULTIPLY", I["Largeur de sortie"], .01), net.math("MULTIPLY", I["Hauteur de sortie"], .01), 1.0)
    return net("GeometryNodeSetPosition", {0: geo, "Position": net.vec("ADD", mid, net.vec("MULTIPLY", net.vec("SUBTRACT", position(net), mid), k))}).outputs[0]


def tile(net, geo, I):
    """Forme ou texte : des copies en grille. Chaque point retient sa place dans la sortie, que la matière coupe net"""
    _main, solid, _c, _h = split(net, geo, I["Matière"])
    m, a, s, d = (lambda x, y: net.math("MULTIPLY", x, y)), (lambda x, y: net.math("ADD", x, y)), (lambda x, y: net.math("SUBTRACT", x, y)), (lambda x, y: net.math("DIVIDE", x, y))
    b = net("GeometryNodeBoundBox", {0: solid}).outputs
    mid = net.vec("MULTIPLY", net.vec("ADD", b["Min"], b["Max"]), (.5, .5, 0.0))
    size = net("ShaderNodeSeparateXYZ", {0: net.vec("SUBTRACT", b["Max"], b["Min"])}).outputs
    lk, hk, sl, sh = (m(I[n], .01) for n in ("Largeur de la mosaïque", "Hauteur de la mosaïque", "Largeur de sortie", "Hauteur de sortie"))
    w, h = net.math("MAXIMUM", m(size[0], lk), .01), net.math("MAXIMUM", m(size[1], hk), .01)
    count = lambda out, one: net.math("MINIMUM", a(m(net.math("CEIL", a(d(d(out, one), 2.0), .5)), 2.0), 1.0), 61.0)
    nx, ny = a(count(sl, lk), 2.0), count(sh, hk)
    dup = net("GeometryNodeDuplicateElements", {0: net("GeometryNodeGeometryToInstance", {0: geo}).outputs[0]}, domain="INSTANCE")
    net.put(dup.inputs["Amount"], m(nx, ny))
    n = dup.outputs["Duplicate Index"]
    col, row = s(net.math("FLOORED_MODULO", n, nx), d(s(nx, 1.0), 2.0)), s(net.math("FLOOR", d(a(n, .001), nx)), d(s(ny, 1.0), 2.0))
    cx, cy = px(net, I["Centre X"]), m(px(net, I["Centre Y"]), -1.0)
    tx, ty = net.math("ROUND", d(cx, w)), net.math("ROUND", d(cy, h))          # le défilement repart d'un cran sans saut
    odd = lambda v: net.math("ROUND", net.math("FLOORED_MODULO", v, 2.0))
    ic, ir = s(col, tx), s(row, ty)                     # numéro vrai de la case
    ph = m(net.math("FRACT", d(I["Phase"], 360.0)), odd(ir))
    x, y = m(w, a(s(col, tx), a(ph, 0.0))), m(h, s(row, ty))
    x, y = a(cx, x), a(cy, y)
    flip = net.math("GREATER_THAN", I["Bords miroir"], 50.0)
    sign_ = lambda v: s(1.0, m(m(odd(v), flip), 2.0))
    k = net.xyz(m(lk, sign_(ic)), m(hk, sign_(ir)), 1.0)
    out = net("GeometryNodeScaleInstances", {0: dup.outputs[0], "Scale": k, "Center": mid, "Local Space": False}).outputs[0]
    out = net("GeometryNodeTranslateInstances", {0: out, "Translation": net.xyz(x, y), "Local Space": False}).outputs[0]
    ox, oy = m(size[0], sl), m(size[1], sh)
    far = net("FunctionNodeBooleanMath", {0: net.math("GREATER_THAN", net.math("ABSOLUTE", x), a(m(ox, .5), m(w, .75))), 1: net.math("GREATER_THAN", net.math("ABSOLUTE", y), a(m(oy, .5), m(h, .75)))}, operation="OR").outputs[0]
    out = net("GeometryNodeDeleteGeometry", {0: out, 1: far}, domain="INSTANCE").outputs[0]
    out = net("GeometryNodeRealizeInstances", {0: out}).outputs[0]
    sep = net("GeometryNodeSeparateComponents", {0: out})                   # les tracés se remplissent ici, avant la coupe
    out = join(net, net("GeometryNodeSetMaterial", {"Geometry": net("GeometryNodeFillCurve", {0: sep.outputs["Curve"]}).outputs[0], "Material": I["Matière"]}).outputs[0], sep.outputs["Mesh"])
    at = net.vec("DIVIDE", net.vec("SUBTRACT", net.vec("MULTIPLY", position(net), (1.0, 1.0, 0.0)), mid), net.xyz(net.math("MAXIMUM", ox, 1e-4), net.math("MAXIMUM", oy, 1e-4), 1.0))
    return net("GeometryNodeStoreNamedAttribute", {0: out, "Name": "ak_case", "Value": at}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]


def displace(img):
    """Forme ou texte : les points bougent selon le rouge et le vert de la carte ; le gris moyen ne bouge rien"""
    w, h = img.size

    def body(net, geo, I, how=deform):
        info = net("GeometryNodeObjectInfo", {0: I["Dossier"]}, transform_space="RELATIVE").outputs["Transform"]
        back = net("FunctionNodeInvertMatrix", {0: info}).outputs[0]

        def off(p):
            q = net("FunctionNodeTransformPoint", {"Vector": p, "Transform": back}).outputs[0]
            t = net("GeometryNodeImageTexture", {"Vector": net.vec("ADD", net.vec("MULTIPLY", q, (PX / (w or 1), PX / (h or 1), 0.0)), (.5, .5, 0.0)), "Frame": net("GeometryNodeInputSceneTime").outputs["Frame"]})
            t.inputs["Image"].default_value, t.extension = img, "CLIP"
            c, al = net("FunctionNodeSeparateColor", {0: t.outputs["Color"]}).outputs, t.outputs["Alpha"]
            one = lambda v, n, sgn: net.math("MULTIPLY", net.math("MULTIPLY", net.math("SUBTRACT", net.math("POWER", net.math("MAXIMUM", v, 0.0), 1 / 2.2), .5), al), net.math("MULTIPLY", px(net, I[n]), sgn))
            return net.xyz(one(c[0], "Déplacement horizontal", 2.0), one(c[1], "Déplacement vertical", -2.0))
        return how(net, geo, I["Matière"], off)
    return body


def echo(net, geo, I):
    """Copies du calque là où il était, lues dans sa trace"""
    tr = net("GeometryNodeObjectInfo", {0: I["Dossier"]}, transform_space="ORIGINAL").outputs["Geometry"]
    last = net.math("SUBTRACT", net("GeometryNodeAttributeDomainSize", {0: tr}, component="MESH").outputs["Point Count"], 1.0)
    first = net("GeometryNodeSampleIndex", {0: tr, 1: net("GeometryNodeInputNamedAttribute", {"Name": "ak_image"}, data_type="FLOAT").outputs["Attribute"], 2: 0}, data_type="FLOAT", domain="POINT").outputs[0]
    now = net.math("SUBTRACT", net("GeometryNodeInputSceneTime").outputs["Frame"], first)
    place = net("GeometryNodeInputNamedAttribute", {"Name": "ak_place"}, data_type="FLOAT4X4").outputs["Attribute"]
    at = lambda n: net("GeometryNodeSampleIndex", {0: tr, 1: place, 2: net.math("MAXIMUM", net.math("MINIMUM", net.math("ROUND", n), last), 0.0)}, data_type="FLOAT4X4", domain="POINT").outputs[0]
    dup = net("GeometryNodeDuplicateElements", {0: net("GeometryNodeGeometryToInstance", {0: geo}).outputs[0]}, domain="INSTANCE")
    net.put(dup.inputs["Amount"], net.math("ROUND", I["Nombre d'échos"]))
    k = net.math("ADD", dup.outputs["Duplicate Index"], 1.0)
    then = net.math("SUBTRACT", now, net.math("MULTIPLY", k, I["Écart en images"]))
    rel = net("FunctionNodeMatrixMultiply", {0: net("FunctionNodeInvertMatrix", {0: at(now)}).outputs[0], 1: at(then)}).outputs[0]
    fade = net.math("MULTIPLY", net.math("MULTIPLY", I["Intensité de départ"], .01), net.math("POWER", net.math("MULTIPLY", I["Affaiblissement"], .01), net.math("SUBTRACT", k, 1.0)))
    out = net("GeometryNodeStoreNamedAttribute", {0: dup.outputs[0], "Name": "ak_echo", "Value": net.math("SUBTRACT", 1.0, fade)}, data_type="FLOAT", domain="INSTANCE").outputs[0]
    out = net("GeometryNodeSetInstanceTransform", {0: out, "Transform": rel}).outputs[0]
    out = net("GeometryNodeTranslateInstances", {0: out, "Translation": net.xyz(0.0, 0.0, net.math("MULTIPLY", k, -.0004)), "Local Space": False}).outputs[0]
    gone = net("FunctionNodeBooleanMath", {0: net.math("LESS_THAN", then, -.4), 1: net.math("GREATER_THAN", then, net.math("ADD", last, .4))}, operation="OR").outputs[0]
    out = net("GeometryNodeDeleteGeometry", {0: out, 1: gone}, domain="INSTANCE").outputs[0]
    return join(net, out, geo)


def leftover(net, sorts):
    """Ce que la matière garde : l'intérieur de la sortie d'une mosaïque, l'intensité d'un écho. Rien si le calque n'en a pas"""
    out = []
    if "tile" in sorts:
        p = net("ShaderNodeSeparateXYZ", {0: net.vec("ABSOLUTE", net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="ak_case").outputs["Vector"])}).outputs
        out.append(net.math("LESS_THAN", net.math("MAXIMUM", p[0], p[1]), .5))
    if "echo" in sorts:
        out.append(net.math("SUBTRACT", 1.0, net("ShaderNodeAttribute", attribute_type="INSTANCER", attribute_name="ak_echo").outputs["Fac"]))
    out += [fx_plus.left(net, s) for s in sorted(sorts) if s.startswith(fx_plus.FOLD)]
    for i in sorted(int(s[8:]) for s in sorts if s.startswith("effector")):
        from .fx_color import attr
        from .fx_more import zoned
        out.append(net.math("SUBTRACT", 1.0, net.math("MULTIPLY", zoned(net, i), net.math("SUBTRACT", 1.0, net.math("MULTIPLY", attr(net, prop(i, "opacite")), .01)))))
    return out


def mask(net, geo, I, letters=False):
    """Extension : le contour avance ou recule le long de sa normale. Inverser : un grand cadre autour, dont la forme devient le trou."""
    _main, _solid, curves, halos = split(net, geo, I["Matière"])
    res = net("GeometryNodeResampleCurve", {0: curves})
    res.inputs["Mode"].default_value = "Length"
    res.inputs["Length"].default_value = .03
    tan, p = net("GeometryNodeInputTangent").outputs[0], position(net)
    t = net("ShaderNodeSeparateXYZ", {0: tan}).outputs
    turn = net("ShaderNodeSeparateXYZ", {0: net.vec("CROSS_PRODUCT", p, tan)}).outputs[2]                # sens du tracé : l'extérieur est à droite ou à gauche
    area = net("GeometryNodeAccumulateField", {"Value": turn, "Group ID": net("GeometryNodeCurveOfPoint").outputs[0]}, data_type="FLOAT", domain="POINT").outputs["Total"]
    d = net.math("MULTIPLY", px(net, I["Extension"]), net.math("SIGN", area))
    moved = net("GeometryNodeSetPosition", {0: res.outputs[0], "Offset": net.xyz(net.math("MULTIPLY", t[1], d), net.math("MULTIPLY", t[0], net.math("MULTIPLY", d, -1.0)))}).outputs[0]
    some = net("FunctionNodeCompare", {0: net.math("ABSOLUTE", I["Extension"]), 1: .01}, data_type="FLOAT", operation="GREATER_THAN").outputs[0]
    shape = net("GeometryNodeSwitch", {0: some, 1: curves, 2: moved}, input_type="GEOMETRY").outputs[0]
    flip = net("FunctionNodeCompare", {0: I["Inverser"], 1: 50.0}, data_type="FLOAT", operation="GREATER_EQUAL").outputs[0]
    big = net("GeometryNodeCurvePrimitiveQuadrilateral", {"Width": 60.0, "Height": 60.0}).outputs[0]
    shape = net("GeometryNodeSwitch", {0: flip, 1: shape, 2: join(net, shape, big)}, input_type="GEOMETRY").outputs[0]
    return join(net, refill(net, shape, I["Matière"], letters), halos)


def repeat(net, geo, I, apart=False):
    """Copies posées sous l'original, chacune décalée, tournée et mise à l'échelle un cran de plus. apart : l'original est une pièce comme les autres, pour un effecteur"""
    one = net.math("ROUND", I["Copies"])
    n = net.math("SUBTRACT", net.math("MULTIPLY", one, net.math("ROUND", I["Rangées"])), 1.0)
    if apart:
        from .fx_more import piece
        geo = piece(net, geo)
    dup = net("GeometryNodeDuplicateElements", {0: geo if apart else net("GeometryNodeGeometryToInstance", {0: geo}).outputs[0]}, domain="INSTANCE")
    net.put(dup.inputs["Amount"], n)
    rank = net.math("ADD", dup.outputs["Duplicate Index"], 1.0)
    row = net.math("FLOOR", net.math("ADD", net.math("DIVIDE", rank, one), 1e-4))
    k = net.math("SUBTRACT", rank, net.math("MULTIPLY", row, one))
    down = net.math("ADD", net.math("MULTIPLY", px(net, I["Position Y"]), k), net.math("MULTIPLY", px(net, I["Écart des rangées"]), row))
    at = net.xyz(net.math("MULTIPLY", px(net, I["Position X"]), k), net.math("MULTIPLY", down, -1.0), net.math("MULTIPLY", rank, -.0004))
    s = net.math("POWER", net.math("MULTIPLY", I["Échelle"], .01), k)
    out = net("GeometryNodeScaleInstances", {0: dup.outputs[0], "Scale": net.xyz(s, s, 1.0), "Local Space": False}).outputs[0]
    ang = net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, net.math("MULTIPLY", net.math("RADIANS", I["Rotation"]), net.math("MULTIPLY", k, -1.0)))}).outputs[0]
    out = net("GeometryNodeRotateInstances", {0: out, "Rotation": ang, "Local Space": False}).outputs[0]
    out = net("GeometryNodeTranslateInstances", {0: out, "Translation": at, "Local Space": False}).outputs[0]
    return join(net, out, geo)


def soft(net, solid, blur, mode, letters=False):
    """Grille couvrant la silhouette, avec dans « ak_a » une transparence qui s'éteint sur « blur » autour du bord."""
    box = net("GeometryNodeBoundBox", {0: solid}).outputs
    lo, hi = net.vec("SUBTRACT", box["Min"], net.xyz(blur, blur)), net.vec("ADD", box["Max"], net.xyz(blur, blur))
    size = net("ShaderNodeSeparateXYZ", {0: net.vec("SUBTRACT", hi, lo)}).outputs
    cell = net.math("MAXIMUM", net.math("DIVIDE", net.math("MAXIMUM", size[0], size[1]), 260.0), net.math("DIVIDE", blur, 6.0))
    count = lambda s: net.math("ADD", net.math("CEIL", net.math("DIVIDE", s, cell)), 2.0)
    grid = net("GeometryNodeMeshGrid", {0: size[0], 1: size[1], 2: count(size[0]), 3: count(size[1])}).outputs[0]
    mid = net.vec("MULTIPLY", net.vec("ADD", lo, hi), (.5, .5, .5))
    grid = net("GeometryNodeSetPosition", {0: grid, "Offset": mid}).outputs[0]
    out = net("GeometryNodeProximity", {0: solid}, target_element="FACES").outputs["Distance"]
    edges = net("GeometryNodeSeparateGeometry", {0: solid, 1: border(net)}, domain="EDGE").outputs[0]
    inn = net("GeometryNodeProximity", {0: edges}, target_element="EDGES").outputs["Distance"]
    inside = net("FunctionNodeCompare", {0: out, 1: 1e-4}, data_type="FLOAT", operation="LESS_THAN").outputs[0]
    sd = net("GeometryNodeSwitch", {0: inside, 1: net.math("MULTIPLY", inn, -1.0), 2: inn}, input_type="FLOAT").outputs[0]
    sharp = net("ShaderNodeMapRange", {0: sd, 1: net.math("MULTIPLY", blur, -1.0), 2: blur}, interpolation_type="SMOOTHSTEP").outputs[0]
    wide = net("ShaderNodeMapRange", {0: net.math("MULTIPLY", out, -1.0), 1: net.math("MULTIPLY", blur, -1.0), 2: 0.0}, interpolation_type="SMOOTHSTEP").outputs[0]
    wide = net.math("POWER", wide, 2.6)
    a = net("GeometryNodeSwitch", {0: net("FunctionNodeCompare", {0: mode, 1: .5}, data_type="FLOAT", operation="GREATER_THAN").outputs[0], 1: sharp, 2: wide}, input_type="FLOAT").outputs[0]
    grid = net("GeometryNodeStoreNamedAttribute", {0: grid, "Name": "ak_a", "Value": a}, data_type="FLOAT", domain="POINT").outputs[0]
    return letter(net, grid, solid, 16) if letters else grid


def halo(net, geo, I, letters=False):
    """Ombre, lueur ou flou. « Sorte » : 0 = derrière le calque, 1 = remplace le calque."""
    main, solid, _c, halos = split(net, geo, I["Matière"])
    alone = net("FunctionNodeCompare", {0: I["Sorte"], 1: .5}, data_type="FLOAT", operation="GREATER_THAN").outputs[0]
    # le flou remplace le remplissage ; un contour garde sa couleur et reste net par-dessus
    line, inside = net("GeometryNodeSeparateGeometry", {0: solid, 1: net("GeometryNodeMaterialSelection", {0: I["Matière 3"]}).outputs[0]}, domain="FACE").outputs
    whole = solid
    solid = net("GeometryNodeSwitch", {0: alone, 1: solid, 2: inside}, input_type="GEOMETRY").outputs[0]
    blur = px(net, I["Rayon"])
    plain = net("GeometryNodeStoreNamedAttribute", {0: solid, "Name": "ak_a", "Value": 1.0}, data_type="FLOAT", domain="POINT").outputs[0]
    is_soft = net("FunctionNodeCompare", {0: blur, 1: .005}, data_type="FLOAT", operation="GREATER_THAN").outputs[0]
    shape = net("GeometryNodeSwitch", {0: is_soft, 1: plain, 2: soft(net, solid, net.math("MAXIMUM", blur, .005), I["Large"], letters)}, input_type="GEOMETRY").outputs[0]
    t = net.math("RADIANS", I["Direction"])
    d = px(net, I["Distance"])
    off = net.xyz(net.math("MULTIPLY", net.math("SINE", t), d), net.math("MULTIPLY", net.math("COSINE", t), d), net.math("MULTIPLY", net.math("SUBTRACT", I["Sorte"], 1.0), .003))
    shape = net("GeometryNodeSetMaterial", {"Geometry": shape, "Material": I["Matière 2"]}).outputs[0]
    # en instance : le cadre du calque ne compte pas l'ombre, et Blender la trie derrière lui
    shape = net("GeometryNodeTranslateInstances", {0: net("GeometryNodeGeometryToInstance", {0: shape}).outputs[0], "Translation": off, "Local Space": False}).outputs[0]
    shape = net("GeometryNodeStoreNamedAttribute", {0: shape, "Name": "ak_halo", "Value": True}, data_type="BOOLEAN", domain="INSTANCE").outputs[0]
    box = net("GeometryNodeBoundBox", {0: whole}).outputs
    dot = net("GeometryNodeMeshCircle", {0: 3, 1: 1e-5}, fill_type="NGON").outputs[0]      # deux facettes invisibles, qui donnent son cadre au calque flou
    frame = join(net, *(net("GeometryNodeSetPosition", {0: dot, "Offset": box[k]}).outputs[0] for k in ("Min", "Max")))
    return join(net, halos, shape, net("GeometryNodeSwitch", {0: alone, 1: main, 2: join(net, frame, line)}, input_type="GEOMETRY").outputs[0])


HOLES = ("wipe", "radial", "stores", "rough", *sorted(fx_plus.CUT))


def tints_of(o, i):
    """Effets de couleur qui agissent sur le contour i : ceux placés après lui, ceux des dossiers, et tous les volets"""
    from .fx_color import COLORS
    out, past = [], False
    for n, k, on, home in full(o):
        past |= n == i
        a = 0 if home else aim(o, n, k)
        if on and a != 1 and (k in HOLES or k in COLORS and (past or home or a == 2)):
            out.append((n, k, home))
    return out


def material(kind, i, o=None, letters=False, extra=(), tints=(), size=(1, 1)):
    """Matière d'un contour, d'une ombre ou d'une lueur : lit ses réglages sur le calque, donc partagée entre calques.
    Un calque qui a des caches ou des effets de couleur (o) reçoit la sienne, découpée et teintée comme lui.
    tints : [(numéro, sorte, dossier ou None), …], les effets qui agissent aussi sur ce contour"""
    name = f"AK {fr(FX[kind][0])} {i} v{VERSION}" + " (lettres)" * letters + "".join(f" ({e})" for e in sorted(extra)) + (f" · {o.name}" if o else "")
    m = bpy.data.materials.get(name)
    if m and o:
        bpy.data.materials.remove(m)
        m = None
    if m:
        return m
    from .fx_color import alpha_step, attr, color_step
    m = bpy.data.materials.new(name)
    m["ak_interne"] = True
    m.surface_render_method = "BLENDED"
    m.use_transparency_overlap = kind != "tube"         # à demi transparente, une corde ne montre pas ses brins l'un à travers l'autre
    nt = m.node_tree
    nt.nodes.clear()
    net = Net(nt)
    al = net.math("MULTIPLY", net.math("MULTIPLY", attr(net, "ak_opacite"), .01), net.math("SUBTRACT", 1.0, attr(net, "ak_trans")))
    from .comp_layer import holes
    from .mattes import live, shade
    if o and live(o):
        al = net.math("MULTIPLY", al, shade(net, o))
    for k in holes(net, o) if o else ():                # une compo posée est rognée à son cadre, contours et ombres compris
        al = net.math("MULTIPLY", al, k)
    for k in leftover(net, extra):
        al = net.math("MULTIPLY", al, k)
    if letters:
        al = net.math("MULTIPLY", al, net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="ak_lettre").outputs["Fac"])
    if kind not in {"stroke", "tube", "extrude"}:
        al = net.math("MULTIPLY", al, net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="ak_a").outputs["Fac"])
    if kind == "shadow":
        al = net.math("MULTIPLY", al, net.math("MULTIPLY", attr(net, prop(i, "opacite")), .01))
    color = attr(net, prop(i, "couleur"), True)
    if kind == "stroke":                                # dégradé : « ak_gr » va de 0 à 1 dans la géométrie du trait
        color = net("ShaderNodeMix", {0: net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="ak_gr").outputs["Fac"], 6: color, 7: attr(net, prop(i, "couleur2"), True)}, data_type="RGBA").outputs[2]
    if kind in {"tube", "extrude"}:                     # clarté calculée dans la géométrie : en aplats, ou en passage doux
        tone = net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="ak_ton").outputs["Fac"]
        ease = lambda a, b: net("ShaderNodeMapRange", {0: tone, 1: a, 2: b}, interpolation_type="SMOOTHSTEP").outputs[0]
        k, shine = ease(.15, .9), None
        if kind == "tube":
            hard = net.math("GREATER_THAN", attr(net, prop(i, "rendu")), .5)
            both = lambda a, b: net("ShaderNodeMix", {0: hard, 2: a, 3: b}).outputs[0]
            k, shine = both(k, ease(.56, .59)), both(ease(.86, 1.0), ease(.935, .95))
        color = net("ShaderNodeMix", {0: k, 6: attr(net, prop(i, "ombre"), True), 7: color}, data_type="RGBA").outputs[2]
        if shine is not None:
            color = net("ShaderNodeMix", {0: net.math("MULTIPLY", shine, net.math("MULTIPLY", attr(net, prop(i, "reflet")), .01)), 6: color, 7: (1, 1, 1, 1)}, data_type="RGBA").outputs[2]
    clear = net("ShaderNodeBsdfTransparent", {0: (1, 1, 1, 1)}).outputs[0]
    for n, k, home in tints:
        hole = alpha_step(net, k, n, color, False, home, size, home or o) if k in HOLES else None
        color = color_step(net, k, n, color, home, size, home or o)
        if hole is not None:
            al = net.math("MULTIPLY", al, hole)
    from .fx_color import touched
    color = touched(net, extra, color)
    if kind == "glow":                                  # la lueur s'ajoute à ce qu'il y a derrière
        k = net.math("MULTIPLY", al, net.math("MULTIPLY", attr(net, prop(i, "force")), .01))
        sh = net("ShaderNodeAddShader", {0: net("ShaderNodeEmission", {0: color, 1: k}).outputs[0], 1: clear}).outputs[0]
    else:
        sh = net("ShaderNodeMixShader", {0: al, 1: clear, 2: net("ShaderNodeEmission", {0: color, 1: 1.0}).outputs[0]}).outputs[0]
    net("ShaderNodeOutputMaterial", {0: sh})
    return m


BODY = {"pin": pin, "tile": tile, "disp": None, "echo": echo, "boole": None, "mask": mask, "repeat": repeat, "turb": turb, "wave": wave, "twirl": twirl, "bulge": bulge}
BARE = {"rope", "corner", "pucker", "zigzag", "offset", "trim", "turb", "wave", "twirl", "bulge", "disp", "pin", *fx_plus.BEND}      # rendent des tracés, pas une surface
BEND = ("turb", "wave", "twirl", "bulge", "disp", "pin", *fx_plus.BEND)
HALO = ["Rayon", "Direction", "Distance", "Sorte", "Large"]


def drive(o, m, sid, name, part=None):
    c = o.driver_add(f'modifiers["{m.name}"].properties.inputs.{sid}.value', *(() if part is None else (part,)))
    for k in list(c.modifiers):
        c.modifiers.remove(k)
    d = c.driver
    d.type = "SUM"
    v = d.variables.new()
    v.targets[0].id, v.targets[0].data_path = o, f'["{name}"]' + ("" if part is None else f"[{part}]")


def fusible(o, i):
    """Une fusion a besoin d'un autre calque, ou d'au moins deux tracés dans celui-ci"""
    return isinstance(o.get(prop(i, "avec")), bpy.types.Object) or o.type == "FONT" or len(o.data.splines) > 1


def carte(o, i):
    """Le calque qui sert de carte de déplacement, s'il porte une image"""
    x = o.get(prop(i, "carte"))
    return x if isinstance(x, bpy.types.Object) and x != o and image_node(x) else None


def build(o):
    from .comp import size_units
    if o.type not in {"MESH", "CURVE", "FONT", "GREASEPENCIL"}:
        return
    ad = o.animation_data
    for c in [c for c in ad.drivers if c.data_path.startswith(f'modifiers["{MOD}')] if ad else ():
        ad.drivers.remove(c)
    for m in [m for m in o.modifiers if m.name.startswith(MOD)]:
        o.modifiers.remove(m)
    from . import comp_layer, mattes, text_range
    on, homes = [(i, k) for i, k, act, _h in full(o) if act], {i: h for i, _k, _on, h in full(o)}
    letters_ = text_range.build(o, o.active_material)
    own = o if mattes.live(o) or comp_layer.frames(o) else None               # avec des caches, ses propres matières
    from . import fx_path
    from . import fx_more, fx_rope, fx_rough
    BODY.update(fx_path.BODY, **fx_plus.BODY, rope=fx_rope.body, tube=fx_more.tube("tube"), extrude=fx_more.extrude, effector=fx_more.effector, stroke=fx_path.stroke, fond=fx_path.fond, part=fx_path.part, rough=fx_rough.fond())
    img = image_node(o)
    order = [(i, k) for g in GEO for i, k in on if k == g and not (k == "disp" and (img or carte(o, i) is None)) and not (k == "tile" and not img) and not (k in fx_plus.UV and img) and not (k == "boole" and not fusible(o, i))]
    if not img:
        blur = [(i, k) for i, k in on if k == "blur"]
        order += (blur or [(i, k) for i, k in on if k == "mask"])[:1]                               # en dernier : l'ombre et la lueur partent de la forme nette
    order += [(i, k) for i, k in on if k == "tile" and not img] + [(i, k) for i, k in on if k in fx_plus.FOLD and not img] + [(i, k) for i, k in on if k == "repeat"] + [(i, k) for i, k in on if k == "effector"] + [(i, k) for i, k in on if k == "echo"]
    if any(k == "tube" for _i, k in order):             # le tube remplace le trait
        order = [q for q in order if q[1] != "stroke"]
    if o.type != "CURVE":
        order = [q for q in order if q[1] != "rope"]
    if o.type in {"CURVE", "FONT"} and not letters_:    # les tracés arrivent nus : les remplir avant de les copier, ou à la fin
        todo, order, bare = order, [], True
        for q in todo:
            if bare and q[1] in {"repeat", "effector", "echo"}:
                order.append((0, "fond"))
            bare = q[1] in BARE
            order.append(q)
        if order and bare:
            order.append((0, "fond"))
    aims = {}
    if not letters_ and any(k == "stroke" for _i, k in order):       # effets réservés au fond ou au contour : juste avant le trait
        aims = {i: a for i, k in order if homes.get(i) is None and k in BARE and (a := aim(o, i, k))}
        late = [q for q in order if q[0] in aims]
        order = [q for q in order if q[0] not in aims]
        at = next(n for n, q in enumerate(order) if q[1] == "stroke")
        order[at:at] = ([(0, "part")] if late else []) + late
    extra = {k if k not in {"effector", *fx_plus.FOLD} else f"{k}{i}" for i, k in order if k in {"echo", "effector", *fx_plus.FOLD} or k == "tile" and not img}
    has_stroke = any(k == "stroke" for _i, k in order)
    mat = o.active_material
    order, rough = fx_rough.sort_out(o, order, homes)
    seen, strokes = set(), {}
    letters = letters_
    for i, kind in order:
        if (i, kind) in seen:                           # deuxième passage du masque : son contour progressif, un flou
            kind = "feather"
        seen.add((i, kind))
        m = o.modifiers.new(f"{MOD}{FX[kind][0] if kind in FX else 'Fond' if kind == 'fond' else 'Fond à part' if kind == 'part' else 'Contour progressif'} {i}", "NODES")
        qs = FX[kind][3] if kind in FX else []
        if kind in BODY:
            body, name = BODY[kind], fr(FX[kind][0]) if kind in FX else "Fond" if kind == "fond" else "Fond à part"
            far = None
            if kind == "rough":
                body, name, ins, more = fx_rough.recipe(o, order, i, aim(o, i, kind) if homes.get(i) is None else 0)
                qs = [(k, n, F) for n, k in ins.items()]
            elif kind == "stroke" and rough:
                body, name = (lambda net, geo, I: fx_path.stroke(net, geo, I, True)), name + " (brut)"
            if kind == "tile" and img:
                body, name = tile_image, name + " (image)"
            elif kind == "disp":
                far = carte(o, i)
                pic = image_node(far).image
                body, name = displace(pic), f"{name} · {pic.name} {pic.size[0]}×{pic.size[1]}"
            elif kind == "echo":
                from .fx_time import holder
                far = holder(o)
            if kind in fx_plus.BODY:
                body, name = fx_plus.recipe(o, i, kind, body, name)
            how, h = deform, homes.get(i)
            if kind in BEND and o.type not in {"MESH", "GREASEPENCIL"}:
                how, name = (by_letter, name + " (lettres)") if letters else (outline_bare, name + " (contour)")
            if kind in BEND and h:
                def body(net, geo, I, f=body, w=from_home(how), size=size_units(next(iter(o.users_scene), bpy.context.scene))):
                    w.home, w.frame = I["Dossier"], size
                    return f(net, geo, I, w)
                name += " (dossier)" + (" {:g}×{:g}".format(*size_units(next(iter(o.users_scene), bpy.context.scene))) if kind == "pin" else "")
            elif how is not deform:
                body = lambda net, geo, I, f=body, w=how: f(net, geo, I, w)
            elif kind == "boole":
                far = o.get(prop(i, "avec"))
                op = int(o.get(prop(i, "mode"), 1))
                body, name = fx_path.boole(op, far is None, o.type == "FONT"), f"{name} ({fx_path.OPS[op]}{', seul' if far is None else ''}{', texte' if o.type == 'FONT' else ''})"
            elif kind == "rope":
                far = fx_rope.holder(o)
            elif kind == "effector":
                far, band, out = o.get(prop(i, "zone")), o.get(prop(i, "genre"), 0) > .5, o.get(prop(i, "agit"), 0) > .5
                far = far if isinstance(far, bpy.types.Object) else None
                whole = next(q for q in order if q[1] in {"repeat", "effector"})[0] == i
                body, name = fx_more.effector(i, whole, band, out), f"{name} {i}" + " (seul)" * whole + " (bande)" * band + " (dehors)" * out
            elif kind == "repeat" and any(k == "effector" for _n, k in order):
                last = [n for n, k in order if k == "repeat"][-1] == i
                body, name = (lambda net, geo, I: repeat(net, geo, I, True)) if last else body, name + " (en pièces)" * last
            elif kind == "tube":
                sort = fx_more.SORTS[int(o.get(prop(i, "genre"), 1))]
                body, name = fx_more.tube(sort), f"{name} ({sort})"
            elif kind in fx_path.BODY or kind == "mask":
                if letters:
                    body, name = (lambda net, geo, I, f=body: f(net, geo, I, True)), name + " (lettres)"
            if i in aims and kind != "part":
                body, name = fx_path.only(body, aims[i]), name + (" (fond seul)" if aims[i] == 1 else " (contour seul)")
            m.node_group = group(name, [fr(q[1]) for q in qs if q[2] == F], body, bool(kind in BEND and h) or far is not None or kind == "effector")
            link = {fr(q[1]): prop(i, q[0]) for q in qs if q[2] == F}
            if kind == "rough":
                link.update(more)
                if o.type == "GREASEPENCIL" and "Encre" in o.modifiers:      # sur les traits, avant qu'ils deviennent des surfaces
                    o.modifiers.move(len(o.modifiers) - 1, o.modifiers.find("Encre"))
            fixed = {"Matière 2": material(kind, i, own or (o if tints_of(o, i) else None), letters, extra, tints_of(o, i), size_units(next(iter(o.users_scene), bpy.context.scene)))} if kind in {"stroke", "tube", "extrude"} else {"Dossier": h or far} if h or far else {}
            if kind in {"stroke", "tube", "extrude"}:
                strokes[i] = fixed["Matière 2"].name
                if kind == "extrude":                   # le biseau se dessine après la forme, les flancs avant : il lui faut sa matière
                    fixed["Matière 3"] = material(kind, i, own or (o if tints_of(o, i) else None), letters, extra | {"biseau"}, tints_of(o, i))
                    strokes[-i] = fixed["Matière 3"].name
        else:
            m.node_group = group("Halo (lettres)", HALO, lambda net, geo, I: halo(net, geo, I, True)) if letters else group("Halo", HALO, halo)
            link = {"Rayon": prop(i, {"shadow": "lissage", "feather": "doux"}.get(kind, "rayon"))}
            fixed = {"Sorte": 1.0 if kind in ("blur", "feather") else 0.0, "Large": 1.0 if kind == "glow" or has_stroke or any(k == "blur" for _i, k in order) and kind != "blur" else 0.0, "Matière 2": mat if kind in ("blur", "feather") else material(kind, i, own, letters, extra)}
            fixed["Matière 3"] = next((bpy.data.materials.get(strokes[n]) for n, k in order if k == "stroke" and n in strokes), None)
            if kind == "shadow":
                link.update({"Direction": prop(i, "direction"), "Distance": prop(i, "distance")})
        for it in m.node_group.interface.items_tree:
            if it.in_out != "INPUT" or it.name == "Géométrie":
                continue
            s = getattr(m.properties.inputs, it.identifier)
            if it.name in link:
                drive(o, m, it.identifier, link[it.name])
            elif it.name == "Matière":
                s.value = mat
            elif it.name in fixed:
                s.value = fixed[it.name]
    if o.type in {"CURVE", "FONT"} and "ak_roto" not in o:      # rempli par Blender, le tracé d'origine serait perdu pour les effets
        want = "NONE" if order and not letters_ or "Remplissage" in o.modifiers else "BOTH"
        if o.data.fill_mode != want:
            o.data.fill_mode = want
    if own:
        mattes.build(o, [bpy.data.materials.get(n) for n in strokes.values()])
