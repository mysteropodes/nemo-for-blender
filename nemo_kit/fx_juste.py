"""Deux effets rendus faux avant la 0.8.8, justes sur un effet ajouté depuis. Celui d'un projet d'avant garde son ancienne image : il faut l'enlever et le remettre.
Une marque sur l'effet dit lequel : « Luminosité et contraste » d'un calque d'effets comptait cent fois trop peu, et l'ombre d'un calque penché passait devant lui."""
from .fx_pile import prop
from .fx_plus import rank

KINDS = "bright", "shadow"
MARK = "juste"


def marque(o, i, kind):
    """Pour un effet tout neuf"""
    if kind in KINDS:
        o[prop(i, MARK)] = 1


def ancien(o, i, raw):
    """L'effet collé vient d'un projet d'avant : il garde son image"""
    if MARK not in raw:
        o.pop(prop(i, MARK), None)


def est(o, i, home=None):
    x = home or o
    return prop(rank(x, i, MARK), MARK) in x


def contraste(net, img, lum, con):
    """La même droite que la matière d'un calque : (1 + contraste) × couleur + luminosité - contraste / 2. Le nœud du compositeur compte sur cent, et resserre sa pente autrement"""
    a = net.math("MAXIMUM", net.math("ADD", con, 1.0), 1e-4)
    c = net.math("DIVIDE", net.math("MULTIPLY", con, 100.0), net.math("MAXIMUM", a, 1.0))
    x = net("CompositorNodeBrightContrast", {"Image": img, "Brightness": net.math("DIVIDE", net.math("MULTIPLY", lum, 100.0), a), "Contrast": c}).outputs[0]
    return net.mix(1.0, x, (0.0, 0.0, 0.0, 1.0), "LIGHTEN")     # comme la matière : jamais plus noir que le noir


def pose(net, shape, off):
    """L'ombre décalée dans son propre dessin, et non en déplaçant son origine : Blender trie les calques sur leur origine, et celle d'une ombre penchée passait devant"""
    q = net("ShaderNodeSeparateXYZ", {0: off}).outputs
    shape = net("GeometryNodeSetPosition", {0: shape, "Offset": net.xyz(q[0], q[1], 0.0)}).outputs[0]
    return shape, net.xyz(0.0, 0.0, q[2])


pose.nom = " (penché)"
PAS = .0002             # moins que l'écart entre deux échos (.0004)


def etage(order, i, place=None):
    """La place d'une ombre dont le calque a aussi une lueur, ou une autre ombre plus loin dans sa liste : un rien plus bas.
    À la même profondeur, Blender dessinait l'une ou l'autre en dernier, au hasard d'un lancement à l'autre. L'ordre est celui d'un dossier, du moteur 2D et du SVG"""
    n = [q for q, k in order if k == "shadow"]
    n = len(n) - 1 - n.index(i) + any(k == "glow" for _q, k in order)
    if not n:
        return place

    def plus_bas(net, shape, off):
        q = net("ShaderNodeSeparateXYZ", {0: off}).outputs
        off = net.xyz(q[0], q[1], net.math("SUBTRACT", q[2], n * PAS))
        return place(net, shape, off) if place else (shape, off)
    plus_bas.nom = (place.nom if place else "") + f" (rang {n})"
    return plus_bas


def dessous(net, shape, inst, off):
    """L'ombre d'un dossier entier, décalée dans son dessin. Son origine se met sur celle du calque le plus loin de la caméra, un rien plus bas : elle passe derrière tous"""
    cam = net("GeometryNodeObjectInfo", {0: net("GeometryNodeInputActiveCamera").outputs[0]}, transform_space="RELATIVE").outputs["Rotation"]
    vue = net("FunctionNodeRotateVector", {0: (0.0, 0.0, -1.0), 1: cam}).outputs[0]
    ici = net("GeometryNodeInputPosition").outputs[0]
    loin = net("ShaderNodeVectorMath", {0: ici, 1: vue}, operation="DOT_PRODUCT").outputs["Value"]
    tri = net("GeometryNodeSortElements", {0: inst, "Sort Weight": loin}, domain="INSTANCE").outputs[0]
    n = net.math("SUBTRACT", net("GeometryNodeAttributeDomainSize", {0: inst}, component="INSTANCES").outputs["Instance Count"], 1.0)
    bout = net("GeometryNodeSampleIndex", {0: tri, "Value": ici, "Index": n}, data_type="FLOAT_VECTOR", domain="INSTANCE").outputs[0]
    q = net("ShaderNodeSeparateXYZ", {0: bout}).outputs
    d = net("ShaderNodeSeparateXYZ", {0: off}).outputs
    ou = net.xyz(q[0], q[1], d[2])
    shape = net("GeometryNodeSetPosition", {0: shape, "Offset": net("ShaderNodeVectorMath", {0: off, 1: ou}, operation="SUBTRACT").outputs[0]}).outputs[0]
    return net("GeometryNodeTranslateInstances", {0: net("GeometryNodeGeometryToInstance", {0: shape}).outputs[0], "Translation": ou, "Local Space": False}).outputs[0]
