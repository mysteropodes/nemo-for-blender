"""Ce qui se lit près du bord d'un calque, vers l'intérieur : ombre intérieure et bords en relief. Et ce qui s'étend d'un pixel à ses voisins : le clair ou le sombre.
Une forme ou un texte reçoit un voile fin par-dessus, dont chaque point connaît sa distance au bord ; une image lit sa propre transparence tout autour."""
import math
from . import fx_plus, legeres
from .comp import PX
from .fx_pile import prop
from .fx_plus import N, u

KINDS, IMAGE = ("inner", "relief"), {"inner", "relief", "minmax", "rvb"}
TONE, TAPS = "ak_jour", 12                              # clair ou sombre, de 0 à 1, sur le voile d'un relief ; points lus autour de chaque pixel d'une image
LEVEL = {"inner": .0011, "relief": .0016}               # au-dessus du fond, sous le contour


# ---------------------------------------------------------------- formes et textes
def shape(net, geo, mat):
    """→ (tout, la surface du fond seul). Après un flou, sa grille transparente ne compte pas"""
    from .fx_geo import split
    main, solid, _curves, halos = split(net, geo, mat)
    f = net("GeometryNodeInputNamedAttribute", {"Name": "ak_a"}, data_type="FLOAT").outputs
    seen = net("GeometryNodeSwitch", {0: f["Exists"], 1: 1.0, 2: f["Attribute"]}, input_type="FLOAT").outputs[0]
    good = net("FunctionNodeBooleanMath", {0: net("GeometryNodeMaterialSelection", {0: mat}).outputs[0], 1: net.math("GREATER_THAN", seen, .5)}, operation="AND").outputs[0]
    return main, net("GeometryNodeSeparateGeometry", {0: solid, 1: good}, domain="FACE").outputs[0], halos


def edge(net, solid):
    """→ depth(place ou rien) : (distance au bord en unités, positive dedans ; le point du bord le plus proche)"""
    from .fx_geo import border
    edges = net("GeometryNodeSeparateGeometry", {0: solid, 1: border(net)}, domain="EDGE").outputs[0]

    def depth(at=None):
        more = {} if at is None else {"Sample Position": at}
        away = net("GeometryNodeProximity", {0: solid, **more}, target_element="FACES").outputs["Distance"]
        near = net("GeometryNodeProximity", {0: edges, **more}, target_element="EDGES").outputs
        within = net("FunctionNodeCompare", {0: away, 1: 1e-4}, data_type="FLOAT", operation="LESS_THAN").outputs[0]
        d = net("GeometryNodeSwitch", {0: within, 1: net.math("MULTIPLY", near["Distance"], -1.0), 2: near["Distance"]}, input_type="FLOAT").outputs[0]
        return N(net, d), near["Position"]
    return depth


def way(net, I, name):
    t = N(net, I[name]).rad()
    return t.sin(), t.cos()


def finish(net, I, kind, grid, cell, d, letters, solid, main, halos):
    """Ne garde du voile que ce qui touche le calque, et le pose juste au-dessus"""
    from .fx_geo import join, letter
    from .fx_path import DEEP, ZERO, keep_depth, load
    grid = keep_depth(net, grid, d.v)
    some = (N(net, load(net, DEEP)) - ZERO).over(cell * -PX)
    grid = net("GeometryNodeSeparateGeometry", {0: grid, 1: some.v}, domain="FACE").outputs[0]
    if letters:
        grid = letter(net, grid, solid)
    grid = net("GeometryNodeSetPosition", {0: grid, "Offset": (0.0, 0.0, LEVEL[kind])}).outputs[0]
    return join(net, main, net("GeometryNodeSetMaterial", {"Geometry": grid, "Material": I["Matière 2"]}).outputs[0], halos)


def inner(net, geo, I, letters=False):
    from .fx_geo import position
    from .fx_path import store
    from .fx_rough import sheet
    main, solid, halos = shape(net, geo, I["Matière"])
    grid, cell = sheet(net, solid)
    cell, depth = N(net, cell), edge(net, solid)
    d, _p = depth()
    sx, sy = way(net, I, "Direction")
    far, soft = u(net, I, "Distance"), u(net, I, "Lissage").least(cell * .7)
    q, _p = depth(net.vec("SUBTRACT", position(net), net.xyz((sx * far).v, (sy * far).v)))      # l'ombre au point p vient du bord décalé
    grid = store(net, grid, "ak_a", (1 - q.span(soft * -1, soft, True)).v)
    return finish(net, I, "inner", grid, cell, d, letters, solid, main, halos)


def relief(net, geo, I, letters=False):
    from .fx_geo import position
    from .fx_path import store
    from .fx_plus import xy
    from .fx_rough import sheet
    main, solid, halos = shape(net, geo, I["Matière"])
    grid, cell = sheet(net, solid)
    cell, (d, at) = N(net, cell), edge(net, solid)()
    wide = u(net, I, "Largeur du relief").least(cell)
    out = net.vec("SUBTRACT", at, position(net))
    x, y = xy(net, out)
    r, sign = (x * x + y * y).root().least(1e-5), d.over(0) * 2 - 1
    lx, ly = way(net, I, "Direction de la lumière")
    smooth = N(net, I["Douceur"]) * .01
    # le flanc : droit et vif, ou arrondi
    t = (d / wide).least(0).most(1)
    slope = d.under(wide + cell * .5) * (1 - smooth) + (1 - t * t) * smooth
    k = (x * lx + y * ly) / r * sign * slope
    turns = (smooth * wide / cell * .8 + 1).most(24).round()
    k = net("GeometryNodeBlurAttribute", {0: k.v, 1: turns.v}, data_type="FLOAT").outputs[0]
    grid = store(net, grid, TONE, (N(net, k) * .5 + .5).v)
    return finish(net, I, "relief", grid, cell, d, letters, solid, main, halos)


BODY = {"inner": inner, "relief": relief}
PAINT = {}                                              # la matière d'un voile rangée ailleurs (fx_encre.py) : sorte → fonction


def within(net):
    """Ce que la matière garde du voile : rien au-delà du bord, au pixel près"""
    from .fx_path import DEEP, ZERO
    d = N(net, net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=DEEP).outputs["Fac"]) - ZERO
    return (d + .5).least(0).most(1)


def lit(net, i, k, sens):
    """→ (couleur, force) d'un relief dont la pente vaut k, de -1 (à l'ombre) à 1 (face à la lumière)"""
    from .fx_noeuds import attr
    k = -k if sens else k
    color = net("ShaderNodeMix", {0: k.over(0).v, 6: attr(net, prop(i, "sombre"), True), 7: attr(net, prop(i, "clair"), True)}, data_type="RGBA").outputs[2]
    return color, (abs(k) * N(net, attr(net, prop(i, "force"))) * .01).most(1)


def paint(net, kind, i, o, al, color):
    """Matière du voile → (opacité, couleur)"""
    from .fx_noeuds import attr
    if kind in PAINT:
        return PAINT[kind](net, i, o, al)
    al = N(net, al) * within(net)
    if kind == "inner":
        return (al * N(net, attr(net, prop(i, "opacite"))) * .01).v, color
    k = N(net, net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=TONE).outputs["Fac"]) * 2 - 1
    color, force = lit(net, i, k, fx_plus.opts(o, i, kind).get("sens"))
    return (al * force).v, color


# ---------------------------------------------------------------- images
def around(net, o, node, i, radius, shift=None):
    """L'image lue sur un disque autour de chaque point → [(x, y, couleur, transparence)], x et y de -1 à 1. Le disque tourne au hasard : la moyenne des échantillons du rendu est lisse"""
    from .fx_edge import tap
    from .fx_noeuds import lookup
    old = lookup(net, node)
    w, h = (float(v or n) for v, n in zip(legeres.taille(node.image), (1920, 1080)))
    if shift:
        old = net.vec("ADD", old, net.xyz((shift[0] / w).v, (shift[1] / h).v))
    q = net("ShaderNodeSeparateColor", {0: net("ShaderNodeTexWhiteNoise", {0: net.vec("MULTIPLY", net("ShaderNodeTexCoord").outputs["Window"], (4391.0 + i, 8087.0, 1.0))}, noise_dimensions="3D").outputs["Color"]}).outputs
    spin, out = N(net, q[0]) * fx_plus.TAU, []
    for n in range(TAPS):                               # par paires opposées : là où tout est plein, un relief vaut exactement zéro
        if n % 2:
            x, y = x * -1, y * -1
        else:
            r, t = ((N(net, q[1]) + n / 2) / (TAPS // 2)).root(), spin + n * 1.1999815
            x, y = r * t.cos(), r * t.sin()
        s = tap(net, o, node, net.vec("ADD", old, net.xyz((x * radius / w).v, (y * radius / h).v)))
        s.extension = "CLIP"
        out.append((x, y, s.outputs["Color"], N(net, s.outputs["Alpha"])))
    return out


def image(net, node, kind, i, owner, o, src):
    """La couleur d'une image, assombrie ou éclairée près de ses bords ; ou étendue de proche en proche"""
    from .fx_noeuds import attr, chained
    if node.image is None:
        return src
    v = lambda k: N(net, attr(net, prop(i, k)))
    if kind in SPREADS:
        return SPREADS[kind](net, node, i, owner, o, src, v)
    t = v("direction").rad()
    sx, sy = t.sin(), t.cos()
    if kind == "inner":
        far = v("distance")
        L = around(net, o, node, i, v("lissage").least(.5), (sx * far * -1, sy * far * -1))
        k = (1 - sum((a for *_q, a in L), N(net, 0.0)) / TAPS).least(0).most(1)
        color, k = attr(net, prop(i, "couleur"), True), k * v("opacite") * .01
    else:
        L = around(net, o, node, i, v("epais"))
        k = sum(((x * sx + y * sy) * a for x, y, _c, a in L), N(net, 0.0)) * (-1 / TAPS / .2122)
        k = k.least(-1).most(1)
        k = k + (abs(k) ** .55 * k.op("SIGN") - k) * (1 - v("doux") * .01)      # vif : le flanc garde sa clarté jusqu'en bas
        color, k = lit(net, i, k, fx_plus.opts(owner, i, kind).get("sens"))
    n = chained(net("ShaderNodeMix", data_type="RGBA"), 6)
    for s, q in ((0, k.v), (6, src), (7, color)):
        net.put(n.inputs[s], q)
    return n.outputs[2]


def spread(net, node, i, owner, o, src, v):
    """Le plus clair (ou le plus sombre) de ce qui est lu sur trois cercles"""
    from .fx_edge import tap
    from .fx_noeuds import chained, lookup
    opt = fx_plus.opts(owner, i, "minmax")
    old, r = lookup(net, node), v("rayon")
    w, h = (float(q or n) for q, n in zip(legeres.taille(node.image), (1920, 1080)))
    best, how = src, "MINIMUM" if opt["sens"] else "MAXIMUM"
    for count, k in ((16, 1.0), (10, .66), (6, .33)):
        for n in range(count):
            t = (n + k) * fx_plus.TAU / count
            x, y = math.cos(t), math.sin(t)
            if opt["forme"]:
                m = max(abs(x), abs(y))
                x, y = x / m, y / m
            s = tap(net, o, node, net.vec("ADD", old, net.vec("MULTIPLY", (x * k / w, y * k / h, 0.0), fx_plus.grey(net, r))))
            s.extension = "EXTEND"
            c = s.outputs["Color"]
            if node.image.channels == 4:                # hors de l'image, rien à prendre
                c = net.mix(s.outputs["Alpha"], src, c)
            best = net.vec(how, best, c)
    n = chained(net("ShaderNodeMix", data_type="RGBA"), 6)
    for s, q in ((0, (1 - v("melange") * .01).v), (6, src), (7, best)):
        net.put(n.inputs[s], q)
    return n.outputs[2]


SPREADS = {"minmax": spread}                            # une image lue plusieurs fois : sorte → fonction


# ---------------------------------------------------------------- calque d'effets
def layer(net, img, v, _col, _x, _y, _w, _h, _read, size, opt):
    r = N(net, size(v("rayon").v)) * (-1 if opt["sens"] else 1)
    c = net("CompositorNodeSeparateColor", {0: img}).outputs
    out = []
    for k in range(4):
        n = net("CompositorNodeDilateErode", {"Mask": c[k], "Size": r.round().v})
        n.inputs["Type"].default_value = "Steps" if opt["forme"] else "Distance"
        out.append(n.outputs[0])
    return net.mix((v("melange") * .01).v, net("CompositorNodeCombineColor", dict(enumerate(out))).outputs[0], img)


fx_plus.WHOLE["minmax"] = layer
