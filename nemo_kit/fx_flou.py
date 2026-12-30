"""Le flou fin d'une forme ou d'un texte : une vraie cloche, calculée sur une grille serrée, au lieu d'un dégradé selon la distance au bord, qui laissait des marches et des arêtes.
Un flou plus petit que les mailles se finit pixel par pixel dans la matière."""
from .fx_geo import border, group, halo, letter
from .fx_pile import prop
from .fx_plus import N, rank

INPUTS = ["Rayon", "Direction", "Distance", "Sorte", "Large", "Bords mêlés"]
MOST = 160000, 24000                                    # points de la grille, au plus : au rendu, puis dans la vue, où le flou se refait à chaque image
SPREAD = .447                                           # l'écart de la cloche pour un rayon de 1 : celui du dégradé d'avant, un même rayon garde la même ampleur
CELL = .17                                              # une maille pour un rayon de 1
SEAT = "ak_lieu"                                        # de 0 à 1, la place dans le cadre du calque
SHARP, NEAR = "ak_doux", "ak_fini"                      # le dégradé à finir dans la matière ; 1 : c'est lui qui compte, 2 : lui, resserré comme une lueur


def fine(o, i, home=None):
    """Cet effet est-il en qualité fine ? Ceux d'un projet d'avant ne le sont pas"""
    x = home or o
    return x.get(prop(rank(x, i, "qualite"), "qualite"), 0) > .5


def grid(net, solid, room, cell, most=MOST):
    """Une grille qui couvre la silhouette et ce qui l'entoure → (grille, taille de ses mailles)"""
    box = net("GeometryNodeBoundBox", {0: solid}).outputs
    lo, hi = net.vec("SUBTRACT", box["Min"], net.xyz(room.v, room.v)), net.vec("ADD", box["Max"], net.xyz(room.v, room.v))
    w, h = (N(net, s) for s in tuple(net("ShaderNodeSeparateXYZ", {0: net.vec("SUBTRACT", hi, lo)}).outputs)[:2])
    most = N(net, net("GeometryNodeSwitch", {0: net("GeometryNodeIsViewport").outputs[0], 1: float(most[0]), 2: float(most[1])}, input_type="FLOAT").outputs[0])
    cell = cell.least((w * h / most).root())
    count = lambda s: N(net, net.math("CEIL", (s / cell).v)) + 1
    nx, ny = count(w).least(2), count(h).least(2)
    g = net("GeometryNodeMeshGrid", {0: (cell * (nx - 1)).v, 1: (cell * (ny - 1)).v, 2: nx.v, 3: ny.v}).outputs[0]      # des mailles carrées : la cloche reste ronde
    return net("GeometryNodeSetPosition", {0: g, "Offset": net.vec("MULTIPLY", net.vec("ADD", lo, hi), (.5, .5, .5))}).outputs[0], cell


def bell(net, v, spread, cell):
    """v, adouci par une cloche d'écart « spread ». Le poids des voisins suit le rayon : il s'anime sans à-coups"""
    wide = (spread / cell) ** 2
    n = N(net, net.math("CEIL", (wide / .4).v)).least(1)
    q = wide / n                                        # ce que chaque passage ajoute à la largeur : 2p / (1 + 4p) pour un poids p
    return N(net, net("GeometryNodeBlurAttribute", {0: v.v, 1: n.v, 2: (q / (2 - q * 4)).v}, data_type="FLOAT").outputs[0])


def ease(v):
    v = v.least(0).most(1)
    return v * v * (3 - v * 2)


def store(net, geo, name, v):
    return net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": name, "Value": v.v}, data_type="FLOAT", domain="POINT").outputs[0]


def soft(net, solid, blur, large, loose, letters=False, most=MOST):
    """La grille et ses transparences. large : une lueur, pleine sous le calque et qui s'éteint au dehors ; loose : des bords passent à l'intérieur de la silhouette, seule compte la distance du dehors"""
    blur = N(net, blur)
    large, loose = N(net, large).over(.5), N(net, loose).over(.5)
    pick = lambda k, a, b: a + (b - a) * k
    g, cell = grid(net, solid, blur * pick(large, N(net, 1.5), N(net, 1.2)), blur * pick(large, N(net, CELL), N(net, .085)), most)
    out = N(net, net("GeometryNodeProximity", {0: solid}, target_element="FACES").outputs["Distance"])
    edges = net("GeometryNodeSeparateGeometry", {0: solid, 1: border(net)}, domain="EDGE").outputs[0]
    inn = N(net, net("GeometryNodeProximity", {0: edges}, target_element="EDGES").outputs["Distance"])
    sd = pick(out.under(1e-4), out * -1, inn)
    whole = pick(loose, sd / cell + .5, 1 - out / cell).least(0).most(1)
    glow = ease(1 - out / blur) ** 2.6
    a = bell(net, pick(large, whole, glow), blur * pick(large, N(net, SPREAD), N(net, .125)), cell)
    ramp = pick(large.least(loose), sd / blur * .5 + .5, 1 - out / blur)
    tight = (blur / cell).under(3)                      # trop peu de mailles pour la cloche : la matière prend le relais
    near = pick(large, ease(ramp), glow)
    g = store(net, g, "ak_a", pick(tight, a, near))
    g = store(net, store(net, g, SHARP, ramp), NEAR, tight * (large + 1))
    return letter(net, g, solid, 16) if letters else g


def seat(net, geo, whole):
    """Retient sur le flou où l'on est dans le calque, et 1 pour dire que c'est noté : un dégradé ou un volet gardent ainsi leur cadre, au lieu de s'étirer avec le halo"""
    box, at = net("GeometryNodeBoundBox", {0: whole}).outputs, net("GeometryNodeInputPosition").outputs[0]
    v = net.vec("DIVIDE", net.vec("SUBTRACT", at, box["Min"]), net.vec("MAXIMUM", net.vec("SUBTRACT", box["Max"], box["Min"]), (1e-6,) * 3))
    q = net("ShaderNodeSeparateXYZ", {0: v}).outputs
    return net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": SEAT, "Value": net.xyz(q[0], q[1], 1.0)}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]


def seated(net):
    """Dans une matière : ce qui se plaçait dans le cadre du halo se place dans celui du calque"""
    old = [n for n in net.tree.nodes if n.type == "TEX_COORD" and n.name.startswith(net.tag) and n.outputs["Generated"].is_linked]
    for n in old:
        to = [l.to_socket for l in n.outputs["Generated"].links]
        at = net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=SEAT).outputs["Vector"]
        z = net("ShaderNodeSeparateXYZ", {0: at}).outputs[2]
        v = net("ShaderNodeMix", {0: z, 4: n.outputs["Generated"], 5: at}, data_type="VECTOR").outputs[1]
        for q in to:
            net.tree.links.new(v, q)


def veil(net):
    """Dans une matière : la transparence du flou, finie pixel par pixel quand il est plus petit que les mailles"""
    read = lambda n: N(net, net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=n).outputs["Fac"])
    a, k, v = read("ak_a"), read(NEAR), ease(read(SHARP))
    v = v + (v ** 2.6 - v) * k.over(1.5)
    return (a + (v - a) * k.over(.5)).v


def partial(net, blur, k, loose):
    """Le même flou, qui ne compte que pour k : entre le bord net de la forme et son bord fondu. blur : son rayon en pixels ; loose : le fondu ne se mesure que dehors"""
    ramp, r = N(net, net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=SHARP).outputs["Fac"]), N(net, blur)
    crisp = ((ramp - 1) * r + 1 if loose else (ramp - .5) * r * 2 + .5).least(0).most(1)
    return (crisp + (N(net, veil(net)) - crisp) * k).v


def pose(letters, under, place=None):
    """Le groupe d'une ombre, d'une lueur ou d'un flou fins"""
    name = "Halo fin" + " (lettres)" * bool(letters) + " (sous le contour)" * under + (place.nom if place else "")
    return group(name, INPUTS, lambda net, geo, I: halo(net, geo, I, letters, under, lambda s, blur, whole: seat(net, soft(net, s, blur, I["Large"], I["Bords mêlés"], letters), whole), place))
