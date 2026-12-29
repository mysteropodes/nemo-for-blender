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
