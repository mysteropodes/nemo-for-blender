"""Dessiner les grains : un carré tourné vers la caméra par grain, dont la matière tire un rond, une lueur, un nuage, une étoile ; ou un calque."""
import math
from .fx_geo import position
from .fx_grains_vol import num, put, scale, vector
from .fx_noeuds import attr
from .fx_pieces import named, stamp as layer_stamp, store
from .fx_pile import prop
from .fx_plus import N, xy

ROND, BOULE, NUAGE, ETOILE, CARRE, TRAIT, CALQUE, BULLE = range(8)
TINT, WHO, UV = "ak_teinte", "ak_grain", "ak_uv"


# ---------------------------------------------------------------- la géométrie
def stamp(net, I, look, own):
    """Le dessin d'un grain, de taille 1. own : le calque semé garde ses propres couleurs"""
    if look == CALQUE:
        g = layer_stamp(net, I, "Un calque")
        return g if own else net("GeometryNodeSetMaterial", {"Geometry": g, "Material": I["Matière 2"]}).outputs[0]
    g = net("GeometryNodeMeshGrid", {0: 1.0, 1: .12 if look == TRAIT else 1.0, 2: 2, 3: 2}).outputs[0]
    g = store(net, g, UV, net.vec("MULTIPLY", position(net), (2.0, 2 / .12 if look == TRAIT else 2.0, 0.0)), "FLOAT_VECTOR", "POINT")
    return net("GeometryNodeSetMaterial", {"Geometry": g, "Material": I["Matière 2"]}).outputs[0]


def eye(net):
    """La caméra : (sa rotation, sa place)"""
    n = net("GeometryNodeObjectInfo", {0: net("GeometryNodeInputActiveCamera").outputs[0]}, transform_space="ORIGINAL").outputs
    return n["Rotation"], n["Location"]


def sort(net, geo, order, place):
    """Le dernier de la liste se dessine devant"""
    if order == 0:
        return geo
    w = num(net, "g_no") * -1 if order == 1 else N(net, net.vec("DISTANCE", position(net), place)) * -1
    return net("GeometryNodeSortElements", {0: geo, "Sort Weight": w.v}, domain="POINT").outputs[0]


def draw(net, I, pts, pose):
    """Les points → des surfaces. pose : les listes de l'effet"""
    look, along = pose["dessin"], pose["oriente"]
    turn, place = eye(net)
    pts = sort(net, pts, pose["ordre"], place)
    v = net("FunctionNodeRotateVector", {"Vector": vector(net, "g_v"), "Rotation": net("FunctionNodeInvertRotation", {0: turn}).outputs[0]}).outputs[0]
    vx, vy = xy(net, v)
    size = num(net, "g_size")
    pts = put(net, pts, "g_an", vy.op("ARCTAN2", vx + 1e-6) if along else num(net, "g_rot"))
    pts = put(net, pts, "g_long", size + (vx * vx + vy * vy).root() * N(net, I["Étirer avec la vitesse"]) * .0008)
    wide = size * (num(net, "g_volt").cos() if look != CALQUE else 1)
    pts = put(net, pts, "g_large", wide)
    spin = net("FunctionNodeAxisAngleToRotation", {"Axis": (0.0, 0.0, 1.0), "Angle": num(net, "g_an").v}).outputs[0]
    spin = net("FunctionNodeRotateRotation", {0: spin, 1: turn}, rotation_space="GLOBAL").outputs[0]
    pts = put(net, pts, "g_q", spin, "QUATERNION")
    out = net("GeometryNodeInstanceOnPoints", {"Points": pts, "Instance": stamp(net, I, look, pose["teinte"] == 4), "Rotation": named(net, "g_q", "QUATERNION"),
                                               "Scale": net.xyz(num(net, "g_long").v, num(net, "g_large").v, num(net, "g_long").v if look == CALQUE else 1.0)}).outputs[0]
    out = net("GeometryNodeRemoveAttribute", {0: out, "Pattern Mode": "Wildcard", "Name": "g_*"}).outputs[0]
    return net("GeometryNodeRealizeInstances", {0: out}).outputs[0]


# ---------------------------------------------------------------- la matière
def cover(net, i, look):
    """→ (ce que le grain couvre, éclat ajouté au centre ou None)"""
    read = lambda n: net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=n).outputs
    p = read(UV)["Vector"]
    x, y = xy(net, p)
    soft = (N(net, attr(net, prop(i, "doux"))) * .01).least(.03).most(1)
    if look == CARRE:
        d = abs(x).least(abs(y))
        return d.span(1, 1 - soft, True), None
    if look == TRAIT:                                   # les bouts s'affinent, le milieu est plein
        return abs(y).span(1, .2, True) * abs(x).span(1, .25, True), None
    d = N(net, net.vec("LENGTH", p))
    if look == ROND:
        return d.span(1, 1 - soft, True), None
    if look == BULLE:                                   # un bord fin, un voile, un reflet en haut à gauche
        rim = d.span(.72, .95, True) * d.span(1, .96, True)
        shine = ((x + .38) * (x + .38) * 6 + (y - .42) * (y - .42) * 14).span(.32, .08, True)
        return (rim * .75 + d.span(1, .96, True) * .08 + shine * .9).most(1), shine
    if look == BOULE:
        k = (1 - d).least(0)
        return (k ** 2.2 * .75 + d.span(.42, .12, True)).most(1), d.span(.42, .05, True)
    if look == ETOILE:                                  # quatre branches fines et un cœur
        ax, ay = abs(x).least(1e-4), abs(y).least(1e-4)
        s = (ax ** .5 + ay ** .5).span(1.02, .82, True)
        return s.least((1 - d).least(0) ** 4), d.span(.4, .02, True)
    who = N(net, read(WHO)["Fac"])
    at = net.vec("ADD", scale(net, p, 1.15), net.xyz((who * 37).v, (who * 91).v, (who * 17).v))
    n = lambda size, detail: N(net, net("ShaderNodeTexNoise", {"Vector": at, "Scale": size, "Detail": detail, "Roughness": .55}, noise_dimensions="3D").outputs[0])
    puff = (d + (n(1.1, 3.0) - .5) * 1.1).span(.95, .1, True)
    return puff * d.span(1, .62, True) * (n(2.3, 4.0) * .9 + .45).most(1), None


def shade(net, i, al, look, mode):
    """La surface du grain. mode : 0 normal, 1 addition, 2 écran"""
    n = net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=TINT).outputs
    color, k = n["Color"], N(net, al) * N(net, n["Alpha"])
    if look != CALQUE:
        a, heart = cover(net, i, look)
        k = k * a
        if heart is not None:
            color = net("ShaderNodeMix", {0: (heart * .85).v, 6: color, 7: (1, 1, 1, 1)}, data_type="RGBA").outputs[2]
    k = k.most(1).least(0)
    if mode == 0:
        return net("ShaderNodeMixShader", {0: k.v, 1: net("ShaderNodeBsdfTransparent", {0: (1, 1, 1, 1)}).outputs[0], 2: net("ShaderNodeEmission", {0: color, 1: 1.0}).outputs[0]}).outputs[0]
    behind = (1, 1, 1, 1)
    if mode == 2:                                       # écran : ce qu'il y a derrière laisse la place à la lumière du grain
        behind = net.vec("SUBTRACT", (1.0, 1.0, 1.0), net.vec("MINIMUM", scale(net, color, k), (1.0, 1.0, 1.0)))
    return net("ShaderNodeAddShader", {0: net("ShaderNodeBsdfTransparent", {0: behind}).outputs[0], 1: net("ShaderNodeEmission", {0: color, 1: k.v}).outputs[0]}).outputs[0]


# ---------------------------------------------------------------- ce que chaque grain a de propre
def looks(net, I, pts, pose, dice, ratio, vie, child=False):
    """Taille, opacité, couleur, angle d'un grain à cet instant de sa vie"""
    a = num(net, "g_age")
    life = net("GeometryNodeGroup")
    life.node_tree = vie
    net.put(life.inputs[0], ratio.v)
    grow, show, hue = N(net, life.outputs[0]), N(net, life.outputs[1]), life.outputs[2]
    size, op = num(net, "g_taille") * (1 - N(net, I["Hasard de la taille"]) * .01 * dice()), num(net, "g_opacite") * .01 * (1 - N(net, I["Hasard de l'opacité"]) * .01 * dice())
    tint = pose["teinte"]
    if tint == 1:
        hue = net("ShaderNodeMix", {0: dice().v, 6: vector4(net, "g_couleur"), 7: vector4(net, "g_couleur2")}, data_type="RGBA").outputs[2]
    elif tint in (0, 4):
        hue = vector4(net, "g_couleur") if tint == 0 else vector4(net, "g_peau")
    elif tint == 3:
        ramp = net("GeometryNodeGroup")
        ramp.node_tree = vie
        net.put(ramp.inputs[0], dice().v)
        hue = ramp.outputs[2]
    if child:
        size, grow, show = size * N(net, I["Taille des enfants"]) * .01, 1 - ratio * .6, 1 - ratio * ratio
        if pose["eteinte"]:
            hue = vector4(net, "g_ecouleur")
    blink = N(net, I["Scintillement"]) * .01
    beat = (((a * N(net, I["Éclats par seconde"]) + dice() * 9) * 2 * math.pi).sin() * .5 + .5) ** 2
    op = op * show * (1 - blink * beat)
    pts = put(net, pts, "g_size", size * grow)
    c = net("FunctionNodeSeparateColor", {0: hue}).outputs
    pts = put(net, pts, TINT, net("FunctionNodeCombineColor", {0: c[0], 1: c[1], 2: c[2], 3: op.v}).outputs[0], "FLOAT_COLOR")
    pts = put(net, pts, WHO, dice())
    spin = N(net, I["Rotation par seconde"]).rad() * (1 - N(net, I["Hasard de la rotation"]) * .01 * dice(0.0, 2.0))
    pts = put(net, pts, "g_rot", (N(net, I["Angle de départ"]).rad() + N(net, I["Hasard de l'angle"]) * .01 * dice(-math.pi, math.pi) + spin * a) * -1)
    volt = N(net, I["Voltige par seconde"])
    pts = put(net, pts, "g_volt", volt.rad() * a * dice(.6, 1.4) + abs(volt).most(1) * dice(0.0, 2 * math.pi))
    return net("GeometryNodeDeleteGeometry", {0: pts, 1: N(net, num(net, "g_size").under(1e-5).least(op.under(.002)).v).over(.5).v}, domain="POINT").outputs[0]


def vector4(net, name):
    return named(net, name, "FLOAT_COLOR")
