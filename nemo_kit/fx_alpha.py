"""Les effets qui ne changent que la transparence d'une matière"""
from . import fx_plus
from .comp import PX
from .fx_noeuds import BOX, attr, place
from .fx_pile import prop


def pct(net, name):
    return net.math("MULTIPLY", attr(net, name), .01)


def alpha_step(net, kind, i, src, flat, home=None, size=(1, 1), owner=None):
    """Ce que l'effet cache : un nombre entre 0 et 1, ou rien"""
    a, p = (lambda k, color=False: attr(net, prop(i, k), color)), (lambda k: pct(net, prop(i, k)))
    if kind == "mask":
        return p("opacite")
    if kind in fx_plus.CUT:
        return fx_plus.cut(net, kind, i, src, home, owner, a, size)
    if kind == "rough" and not flat:
        from .fx_rough import shade
        return shade(net, i, home, owner)
    if kind == "stores":
        g = net("ShaderNodeSeparateXYZ", {0: net("ShaderNodeTexCoord", object=home).outputs["Object"]}).outputs
        t = net.math("RADIANS", a("angle"))
        u = net.math("ADD", net.math("MULTIPLY", g[0], net.math("COSINE", t)), net.math("MULTIPLY", g[1], net.math("MULTIPLY", net.math("SINE", t), -1.0)))
        u = net.math("FRACT", net.math("DIVIDE", net.math("MULTIPLY", u, PX), net.math("MAXIMUM", a("largeur"), 1.0)))
        f = net.math("MAXIMUM", p("doux"), .001)
        lo = net.math("SUBTRACT", net.math("MULTIPLY", p("fin"), net.math("ADD", 1.0, f)), f)
        return net("ShaderNodeMapRange", {0: u, 1: lo, 2: net.math("ADD", lo, f)}).outputs[0]
    if kind in ("wipe", "radial"):
        tc = net("ShaderNodeTexCoord", object=home).outputs          # une image est centrée sur son origine : l'angle y reste vrai même si elle est large
        g = net("ShaderNodeSeparateXYZ", {0: tc["Object"] if kind == "radial" and (flat or home and not home.get(BOX)) else place(net, home, size)}).outputs
        t = net.math("RADIANS", a("angle"))
        if kind == "wipe":
            x, y = net.math("SINE", t), net.math("COSINE", t)
            u = net.math("ADD", net.math("MULTIPLY", g[0], x), net.math("MULTIPLY", g[1], y))
            u = net.math("ADD", net.math("DIVIDE", u, net.math("ADD", net.math("ABSOLUTE", x), net.math("ABSOLUTE", y))), .5)
        else:
            u = net.math("FRACT", net.math("DIVIDE", net.math("SUBTRACT", net.math("ARCTAN2", g[0], g[1]), t), 6.2831853))
        f = net.math("MAXIMUM", p("doux"), .001)
        lo = net.math("SUBTRACT", net.math("MULTIPLY", p("fin"), net.math("ADD", 1.0, f)), f)
        return net("ShaderNodeMapRange", {0: u, 1: lo, 2: net.math("ADD", lo, f)}).outputs[0]
    if kind == "key":                                   # on compare les teintes, pas la lumière : un fond mal éclairé part aussi
        def hue(c):
            s = net("ShaderNodeSeparateColor", {0: c}).outputs
            t = net.math("ADD", net.math("ADD", s[0], s[1]), net.math("ADD", s[2], .02))
            return net.vec("DIVIDE", c, net.xyz(t, t, t))
        d = net.vec("DISTANCE", hue(src), hue(a("couleur", True)))
        lo = p("tol")
        return net("ShaderNodeMapRange", {0: d, 1: lo, 2: net.math("ADD", lo, net.math("MAXIMUM", p("doux"), .001))}, interpolation_type="SMOOTHSTEP").outputs[0]
    return None
