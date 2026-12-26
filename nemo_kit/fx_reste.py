"""Ce que la géométrie laisse à la matière : les morceaux d'une copie qui ne doivent pas se voir"""
from . import fx_bend, fx_plus
from .fx_geo import join, px
from .fx_pile import prop


def leftover(net, sorts):
    """Ce que la matière garde : l'intérieur de la sortie d'une mosaïque, l'intensité d'un écho. Rien si le calque n'en a pas"""
    out = []
    if "tile" in sorts:
        p = net("ShaderNodeSeparateXYZ", {0: net.vec("ABSOLUTE", net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="ak_case").outputs["Vector"])}).outputs
        out.append(net.math("LESS_THAN", net.math("MAXIMUM", p[0], p[1]), .5))
    if "echo" in sorts:
        out.append(net.math("SUBTRACT", 1.0, net("ShaderNodeAttribute", attribute_type="INSTANCER", attribute_name="ak_echo").outputs["Fac"]))
    out += [fx_bend.left(net, s) for s in sorted(sorts) if s.startswith(fx_plus.FOLD)]
    for i in sorted(int(s[7:]) for s in sorts if s.startswith("cloneur")):
        from .fx_cloneur import SEEN, shade
        out.append(shade(net, SEEN))
    for i in sorted(int(s[8:]) for s in sorts if s.startswith("effector")):
        from .fx_noeuds import attr
        from .fx_more import zoned
        out.append(net.math("SUBTRACT", 1.0, net.math("MULTIPLY", zoned(net, i), net.math("SUBTRACT", 1.0, net.math("MULTIPLY", attr(net, prop(i, "opacite")), .01)))))
    return out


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
