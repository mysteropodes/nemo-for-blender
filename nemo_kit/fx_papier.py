"""Aquarelle : tout ce qui est dessous devient un lavis sur du papier. Rien n'est tiré au hasard d'une image à l'autre : le papier ne bouge pas."""
from . import fx_plus
from .fx_plus import N, dist, grey, lum, seen, times


def noise(net, x, y, size, z, detail=2.0, rough=.5):
    s = size if isinstance(size, N) else N(net, float(size))
    n = net("ShaderNodeTexNoise", {"Vector": net.xyz((x / s).v, (y / s).v, z.v if isinstance(z, N) else float(z)), "Scale": 1.0, "Detail": detail, "Roughness": rough}, noise_dimensions="3D")
    return n.outputs


def blurred(net, img, r):
    return net("CompositorNodeBlur", {"Image": img, "Size": net.xyz(r, r)}).outputs[0]


def aqua(net, img, v, col, x, y, w, h, read, size, _opt):
    t = v("evolution") / 180
    # la main tremble : grandes boucles, puis petites dents
    a, b = (fx_plus.rgb(net, noise(net, x, y, s, t + z)["Color"]) for s, z in ((85.0, 1.3), (17.0, 5.1)))
    k = v("bave")
    X, Y = x + (a[0] - .5) * k * 3 + (b[0] - .5) * k * .9, y + (a[1] - .5) * k * 3 + (b[1] - .5) * k * .9
    soft = net("CompositorNodeKuwahara", {"Image": read(X, Y, edge="Extend"), "Size": size(v("taille").v), "Uniformity": 4, "Sharpness": .7, "Eccentricity": 1.0})
    soft.inputs["Type"].default_value = "Anisotropic"
    wet = soft.outputs[0]
    flat = seen(net, net.vec("MAXIMUM", wet, (0, 0, 0)))
    # le pigment glisse vers le bord des taches : là où l'image tranche avec son voisinage, elle fonce
    near = blurred(net, wet, size((v("taille") * .55 + 2.5).v))
    d = net.vec("ABSOLUTE", net.vec("SUBTRACT", seen(net, net.vec("MAXIMUM", near, (0, 0, 0))), flat))
    r, g, c = fx_plus.rgb(net, d)
    rim = (r.least(g).least(c) - .03).least(0).most(.35) * v("bord") * .034
    # les flaques, puis les creux du papier où le grain se dépose
    pool = (N(net, noise(net, x, y, 210.0, t * .6 + 2.7, 3.0, .55)["Fac"]) - .5) * v("nuage") * .03
    tooth = N(net, noise(net, x, y, 3.2, 8.8, 3.0, .7)["Fac"]) - .5
    grain = tooth * v("grain") * .016
    wash = (v("taille") * .12).most(1)                   # à zéro, l'image d'origine
    ink = (1 - wash * .18 + rim + pool + grain).least(.15)       # un lavis laisse passer le papier : plus clair que l'image
    paper = seen(net, col("papier"))
    sheet = times(net, paper, 1 + tooth * v("grain") * .0016)
    light = net.vec("ADD", net.vec("MULTIPLY", flat, grey(net, 1 - wash * .1)), grey(net, wash * .1))      # l'encre reste transparente : jamais noire
    out = net.vec("MULTIPLY", net.vec("POWER", net.vec("MAXIMUM", light, (.001, .001, .001)), grey(net, ink)), sheet)
    # une marge de papier, au bord déchiqueté par le pinceau
    m = v("marge")
    edge = (w * .5 - abs(x)).most(h * .5 - abs(y))
    rag = (a[2] - .5) * 1.5 + (b[2] - .5) * .35 + tooth * .12
    e = edge - m * (1 + rag * 1.2)
    on = e.span(-1.2, 1.2, True)
    dark = (1 - e.span(0, m * .12 + 3, True)) * on * v("bord") * .004      # la goutte sèche au bout du coup de pinceau
    out = net.vec("MULTIPLY", out, grey(net, 1 - dark))
    out = net.mix((on * m.over(.5) + (1 - m.over(.5))).v, sheet, out)
    return seen(net, net.vec("MAXIMUM", out, (0, 0, 0)), True)


fx_plus.WHOLE["aqua"] = aqua
