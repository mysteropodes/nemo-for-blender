"""Contours bruts : ronge les bords du calque, comme une encre sèche, un papier déchiré ou de la rouille.
La géométrie range sur chaque point sa profondeur, la distance au bord en pixels ; la matière la compare à un bruit et ne garde que ce qui dépasse.
Tout se calcule donc au pixel, à n'importe quel zoom, et rien ne dépend de l'horloge : seule Évolution fait bouger le bord."""
from .comp import PX
from .fx import prop

DEEP, ZERO = "ak_prof", 1000.0          # la profondeur est rangée décalée : 0 veut dire « ce calque n'en a pas », il reste entier
TYPES = ("Rugueux", "Couper", "Pointes", "Rouille")
GRAIN = 22.0                            # taille des creux, en pixels, à l'échelle 100
TAPS = 24


# ---------------------------------------------------------------- la matière
def noise(net, i, home, attr):
    """→ f(taille, détails ajoutés, décalage) : bruit de 0 à 1, calé sur le calque (ou sur le dossier)"""
    a = lambda k: attr(net, prop(i, k))
    p = net.vec("MULTIPLY", net("ShaderNodeTexCoord", object=home).outputs["Object"], (PX, PX, 0.0))
    seed = net.math("MULTIPLY", net.math("ROUND", a("graine")), 37.7)
    size = net.math("MULTIPLY", net.math("MAXIMUM", a("taille"), 1.0), GRAIN / 100)
    more, w = net.math("SUBTRACT", a("detail"), 1.0), net.math("DIVIDE", a("evolution"), 180.0)

    def at(k, off):
        s = net.math("MULTIPLY", size, k)
        return net.vec("ADD", net.vec("DIVIDE", p, net.xyz(s, s, 1.0)), net.xyz(net.math("ADD", seed, off), net.math("MULTIPLY", seed, .61)))

    def cloud(k=1.0, extra=0.0, off=0.0, gain=2.1):
        t = net("ShaderNodeTexNoise", {"Vector": at(k, off), "W": w, "Scale": 1.0, "Detail": net.math("ADD", more, extra), "Roughness": .62}, noise_dimensions="4D").outputs[0]
        return net("ShaderNodeClamp", {0: net.math("ADD", net.math("MULTIPLY", net.math("SUBTRACT", t, .5), gain), .5)}).outputs[0]

    def facets():
        """Chaque morceau est coupé droit, à sa profondeur et de biais à sa façon : des ciseaux, pas une déchirure"""
        def cut(k, off):
            v = net.vec("ADD", at(k, off), net.xyz(0.0, 0.0, w))
            n = net("ShaderNodeTexVoronoi", {"Vector": v, "Scale": 1.0}, voronoi_dimensions="3D", feature="F1", distance="EUCLIDEAN").outputs
            slope = net.vec("DOT_PRODUCT", net.vec("MULTIPLY", net.vec("SUBTRACT", v, n["Position"]), (1.0, 1.0, 0.0)), net.vec("SUBTRACT", n["Color"], (.5, .5, .5)))
            return net.math("ADD", net("ShaderNodeSeparateColor", {0: n["Color"]}).outputs[2], net.math("MULTIPLY", slope, 1.6))
        small = net.math("MINIMUM", net.math("MULTIPLY", more, .28), .6)
        n = net.math("ADD", cut(2.2, 0.0), net.math("MULTIPLY", net.math("SUBTRACT", cut(.8, 5.7), .5), small))
        return net("ShaderNodeClamp", {0: n}).outputs[0]
    return cloud, facets


def eaten(net, i, depth, home, sort, attr):
    """Ce qui reste, de 0 à 1, à cette profondeur du bord"""
    a = lambda k: attr(net, prop(i, k))
    edge = net.math("MAXIMUM", a("bord"), .001)
    cloud, facets = noise(net, i, home, attr)

    def keep(d, limit):                                 # une rampe d'un pixel, plus large si Netteté baisse
        return net("ShaderNodeClamp", {0: net.math("ADD", net.math("MULTIPLY", net.math("SUBTRACT", d, limit), net.math("MAXIMUM", a("net"), .01)), .5)}).outputs[0]
    if sort == 1:
        n = facets()
    elif sort == 2:                                     # des crêtes fines restent debout, le reste recule
        ridge = net.math("ABSOLUTE", net.math("SUBTRACT", net.math("MULTIPLY", cloud(.8, 0.0, 0.0, 1.6), 2.0), 1.0))
        n = net("ShaderNodeClamp", {0: net.math("POWER", net.math("MULTIPLY", ridge, 1.9), .55)}).outputs[0]
    else:
        n = cloud()
    out = keep(depth, net.math("MULTIPLY", n, edge))
    if sort == 3:                                       # la rouille pique aussi l'intérieur, de moins en moins loin du bord
        far = net("ShaderNodeClamp", {0: net.math("DIVIDE", depth, net.math("MULTIPLY", edge, 4.0))}).outputs[0]
        pits = cloud(.3, 2.0, 11.3, 2.6)
        rest = net.math("SUBTRACT", net.math("ADD", .56, net.math("MULTIPLY", far, .5)), pits)
        out = net.math("MULTIPLY", out, net("ShaderNodeClamp", {0: net.math("ADD", net.math("MULTIPLY", rest, net.math("MULTIPLY", net.math("MAXIMUM", a("net"), .01), 9.0)), .5)}).outputs[0])
    return net("ShaderNodeMix", {0: net.math("GREATER_THAN", a("bord"), .001), 2: 1.0, 3: out}).outputs[0]


def sort_of(owner, i):
    """Type de bord, lu là où l'effet est posé : sur le calque ou sur son dossier"""
    return int(owner.get(prop(i, "genre"), owner.get(prop(i % 100, "genre"), 0)))


def shade(net, i, home, owner):
    """Forme, texte ou contour : la profondeur vient de la géométrie"""
    from .fx_color import attr
    raw = net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=DEEP).outputs["Fac"]
    return net.math("MAXIMUM", eaten(net, i, net.math("SUBTRACT", raw, ZERO), home, sort_of(owner, i), attr), net.math("LESS_THAN", raw, .5))


def image(net, node, i, home, owner):
    """Image : la profondeur se lit dans sa transparence, à la ronde ; sans transparence (ou sur une vidéo), c'est la distance au cadre"""
    from .fx_color import attr, lookup
    pic, uv = node.image, lookup(net, node)
    w, h = (float(v or n) for v, n in zip(pic.size if pic else (0, 0), (1920, 1080)))
    edge = net.math("MAXIMUM", attr(net, prop(i, "bord")), .001)
    if pic is None or pic.source not in {"FILE", "GENERATED"} or pic.channels < 4 or pic.depth not in {32, 64, 128}:
        g = net("ShaderNodeSeparateXYZ", {0: uv}).outputs
        side = lambda v, n: net.math("MULTIPLY", net.math("MINIMUM", v, net.math("SUBTRACT", 1.0, v)), n)
        depth = net.math("MINIMUM", side(g[0], w), side(g[1], h))
        return eaten(net, i, depth, home, sort_of(owner, i), attr)
    total = None
    for n in range(TAPS):                               # points semés en tournesol sur un disque du rayon de la bordure
        r, t = ((n + .5) / TAPS) ** .5, n * 2.399963
        from math import cos, sin
        off = net.vec("MULTIPLY", (r * cos(t) / w, r * sin(t) / h, 0.0), net.xyz(edge, edge, 0.0))
        tap = net("ShaderNodeTexImage", {0: net.vec("ADD", uv, off)}, image=pic, extension="CLIP", interpolation=node.interpolation).outputs["Alpha"]
        total = tap if total is None else net.math("ADD", total, tap)
    x = net.math("SUBTRACT", net.math("MULTIPLY", total, 2.0 / TAPS), 1.0)      # -1 dehors, 0 au bord, 1 dedans
    x = net.math("MULTIPLY", x, net.math("ADD", .79, net.math("MULTIPLY", net.math("MULTIPLY", x, x), .21)))
    return eaten(net, i, net.math("MULTIPLY", x, edge), home, sort_of(owner, i), attr)


# ---------------------------------------------------------------- la géométrie
def keep_depth(net, geo, units):
    from .fx_path import store
    return store(net, geo, DEEP, net.math("ADD", net.math("MULTIPLY", units, PX), ZERO))


def fond(reach=0.0, blurred=False):
    """Le fond passe sur une grille qui connaît la distance au bord. reach : le contour déborde d'autant de demi-largeurs, le bord du calque est alors plus loin.
    blurred : le fond est déjà flou, sa transparence donne la profondeur"""
    def body(net, geo, I, letters=False):
        from .fx_geo import border, join, letter, px, split
        from .fx_path import load
        main, _s, _c, halos = split(net, geo, I["Matière"])
        if blurred:
            main, halos = join(net, main, halos), None
        main = net("GeometryNodeRealizeInstances", {0: main}).outputs[0]
        mine = net("GeometryNodeMaterialSelection", {0: I["Matière"]}).outputs[0]
        solid, rest = net("GeometryNodeSeparateGeometry", {0: main, 1: mine}, domain="FACE").outputs
        box = net("GeometryNodeBoundBox", {0: solid}).outputs
        size = net("ShaderNodeSeparateXYZ", {0: net.vec("SUBTRACT", box["Max"], box["Min"])}).outputs
        cell = net.math("MAXIMUM", net.math("SQRT", net.math("DIVIDE", net.math("MULTIPLY", size[0], size[1]), 90000.0)), .01)
        cell = net.math("MAXIMUM", cell, net.math("DIVIDE", net.math("MAXIMUM", size[0], size[1]), 1200.0))
        lo, hi = net.vec("SUBTRACT", box["Min"], net.xyz(cell, cell)), net.vec("ADD", box["Max"], net.xyz(cell, cell))
        size = net("ShaderNodeSeparateXYZ", {0: net.vec("SUBTRACT", hi, lo)}).outputs
        count = lambda s: net.math("ADD", net.math("CEIL", net.math("DIVIDE", s, cell)), 1.0)
        grid = net("GeometryNodeMeshGrid", {0: size[0], 1: size[1], 2: count(size[0]), 3: count(size[1])}).outputs[0]
        grid = net("GeometryNodeSetPosition", {0: grid, "Offset": net.vec("MULTIPLY", net.vec("ADD", lo, hi), (.5, .5, .5))}).outputs[0]
        away = net("GeometryNodeProximity", {0: solid}, target_element="FACES").outputs["Distance"]
        edges = net("GeometryNodeSeparateGeometry", {0: solid, 1: border(net)}, domain="EDGE").outputs[0]
        near = net("GeometryNodeProximity", {0: edges}, target_element="EDGES").outputs["Distance"]
        inside = net("FunctionNodeCompare", {0: away, 1: 1e-4}, data_type="FLOAT", operation="LESS_THAN").outputs[0]
        d = net("GeometryNodeSwitch", {0: inside, 1: net.math("MULTIPLY", near, -1.0), 2: near}, input_type="FLOAT").outputs[0]
        if reach:
            d = net.math("MINIMUM", net.math("ADD", d, net.math("MULTIPLY", px(net, I["Contour"]), reach * .5)), net.math("ADD", net.math("MULTIPLY", d, 60.0), .01))      # sans jamais sortir de la forme
        out = keep_depth(net, grid, d)
        deep = net.math("SUBTRACT", load(net, DEEP), ZERO)
        some = net("FunctionNodeCompare", {0: deep, 1: net.math("MULTIPLY", cell, -PX)}, data_type="FLOAT", operation="GREATER_THAN").outputs[0]
        out = net("GeometryNodeSeparateGeometry", {0: out, 1: some}, domain="FACE").outputs[0]
        if letters:
            out = letter(net, out, solid)
        out = net("GeometryNodeSetMaterial", {"Geometry": out, "Material": I["Matière"]}).outputs[0]
        plain = net("FunctionNodeCompare", {0: I["Bordure"], 1: .001}, data_type="FLOAT", operation="GREATER_THAN").outputs[0]
        out = net("GeometryNodeSwitch", {0: plain, 1: solid, 2: out}, input_type="GEOMETRY").outputs[0]
        if blurred:                                     # assez flou, la transparence du bord donne la profondeur
            r = net.math("MULTIPLY", px(net, I["Rayon"]), 2.0)
            veil = keep_depth(net, solid, net.math("MULTIPLY", load(net, "ak_a"), r))
            out = net("GeometryNodeSwitch", {0: net("FunctionNodeCompare", {0: r, 1: .01}, data_type="FLOAT", operation="GREATER_THAN").outputs[0], 1: out, 2: veil}, input_type="GEOMETRY").outputs[0]
        return join(net, *(g for g in (halos if not blurred else rest, out, None if blurred else rest) if g is not None))
    return body


def line(net, geo, centre, half, soldered, solid, hug):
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


def pencil(net, geo, I):
    """Dessin à la main : pas de surface à ronger, donc le tracé se redécoupe fin et son épaisseur se creuse"""
    from .fx_geo import position, px
    seed = net.math("MULTIPLY", net.math("ROUND", I["Graine"]), 37.7)
    size = net.math("MAXIMUM", net.math("MULTIPLY", px(net, I["Échelle"]), GRAIN / 100), .01)
    step = net.math("MAXIMUM", net.math("MULTIPLY", size, .22), .01)
    c = net("GeometryNodeResampleCurve", {0: geo, "Length": step})
    c.inputs["Mode"].default_value = "Length"
    p = net.vec("ADD", net.vec("DIVIDE", net.vec("MULTIPLY", position(net), (1.0, 1.0, 0.0)), net.xyz(size, size, 1.0)), net.xyz(seed, net.math("MULTIPLY", seed, .61)))
    n = net("ShaderNodeTexNoise", {"Vector": p, "W": net.math("DIVIDE", I["Évolution"], 180.0), "Scale": 1.0, "Detail": net.math("SUBTRACT", I["Complexité"], 1.0), "Roughness": .62}, noise_dimensions="4D")
    edge = px(net, I["Bordure"], 0.0)
    r = net("GeometryNodeInputRadius").outputs[0]
    cut = net.math("MULTIPLY", net("ShaderNodeClamp", {0: net.math("ADD", net.math("MULTIPLY", net.math("SUBTRACT", n.outputs[0], .5), 2.1), .5)}).outputs[0], net.math("MULTIPLY", edge, .5))
    thin = net("GeometryNodeSetCurveRadius", {0: c.outputs[0], "Radius": net.math("MAXIMUM", net.math("SUBTRACT", r, cut), net.math("MULTIPLY", r, .08))}).outputs[0]
    k = net.math("MULTIPLY", edge, 1.1)
    out = net("GeometryNodeSetPosition", {0: thin, "Offset": net.vec("MULTIPLY", net.vec("SUBTRACT", n.outputs["Color"], (.5, .5, .5)), net.xyz(k, k, 0.0))}).outputs[0]
    return net("GeometryNodeSwitch", {0: net("FunctionNodeCompare", {0: I["Bordure"], 1: .001}, data_type="FLOAT", operation="GREATER_THAN").outputs[0], 1: geo, 2: out}, input_type="GEOMETRY").outputs[0]


def start(o, i):
    """Sur un trait fin, une bordure à sa mesure : 8 px mangeraient presque tout"""
    from .fx import stack
    w = [o.get(prop(n, "largeur"), 8.0) for n, k, on in stack(o) if k == "stroke" and on]
    if w:
        o[prop(i, "bord")] = float(max(1.0, min(8.0, round(min(w) * .4, 1))))


# ---------------------------------------------------------------- branchement
def sort_out(o, order, homes):
    """→ (étapes, vrai si un contour doit connaître sa profondeur). Une seule grille suffit à tous les Contours bruts du calque, posée après le flou, avant les copies"""
    from .blending import image_node
    from .fx import aim
    mine = [q for q in order if q[1] == "rough"]
    if not mine:
        return order, False
    order = [q for q in order if q[1] != "rough"]
    if image_node(o):
        return order, False
    way = {i: aim(o, i, "rough") if homes.get(i) is None else 0 for i, _k in mine}
    inner = [q for q in mine if way[q[0]] != 2]
    if inner:
        at = next((n for n, q in enumerate(order) if q[1] in {"repeat", "effector", "echo"} or q[1] in {"tile", "mirror", "kaleido"}), len(order))
        order[at:at] = inner[:1] if o.type != "GREASEPENCIL" else inner
    return order, any(w != 1 for w in way.values())


def recipe(o, order, i, way):
    """→ (corps, nom du groupe, {réglage: clé}, entrées branchées ailleurs)"""
    if o.type == "GREASEPENCIL":
        return pencil, "Contours bruts (dessin)", {"Bordure": "bord", "Échelle": "taille", "Complexité": "detail", "Évolution": "evolution", "Graine": "graine"}, {}
    blur = next(((n, k) for n, k in order if k in {"blur", "mask"}), None)
    if blur:
        from .fx import prop as p
        return fond(0, True), "Contours bruts (flou)", {"Bordure": "bord", "Rayon": "rayon"}, {"Rayon": p(blur[0], "rayon" if blur[1] == "blur" else "doux")}
    s = next((n for n, k in order if k == "stroke"), None)
    reach = 0 if s is None or way == 1 else (1, 0, 2)[int(o.get(prop(s, "place"), 0))]
    return fond(reach), f"Contours bruts ({reach})", {"Bordure": "bord", **({"Contour": "contour"} if reach else {})}, {"Contour": prop(s, "largeur")} if reach else {}
