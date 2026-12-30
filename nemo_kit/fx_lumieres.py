"""Les lumières arrivées avec la 0.9 : lueur riche, néon, lampe qui éclaire un dessin, bords qui prennent la couleur du fond, fuites de lumière.
Pour une forme ou un texte, la lumière qui déborde est posée par fx_auras.py."""
import bpy
from . import fx_plus
from .fx_lecture import add, flat, range_, silhouette
from .fx_noeuds import image_node
from .fx_papier import noise
from .fx_pile import prop
from .fx_plus import N, dist, times
from .fx_remue import rand, tic, turning


def peak(net, c):
    r, g, b = fx_plus.rgb(net, c)
    return r.least(g).least(b)


def lueur(L):
    net, v = L.net, L.v
    low = v("seuil") * .01

    def f(L, c, a):
        k = L.clarte(c).span(low - .2, (low + .2).least(.02), True)
        return times(net, c, k), a * k
    c, _a = L.halo(v("rayon").least(.1), f)
    glow = times(net, net.vec("MULTIPLY", c, L.col("couleur")), v("force") * .025)
    out, a = net.vec("ADD", times(net, L.src, L.a), glow), L.a.least(peak(net, glow).most(1))
    return flat(net, out, a), a


# ---------------------------------------------------------------- néon
def flicker(net, v):
    """Un tube qui a des ratés : de petites baisses, et parfois une vraie coupure"""
    a, b, _c = rand(net, tic(net, 24), 3.7)
    k = v("scintille") * .01
    return 1 - k * (a * .22 + b.under(k * .12) * .65)


def tube(net, v, col, d):
    """d : distance au tube, en pixels → lumière ajoutée"""
    wide, far = v("epais").least(.2), v("rayon").least(1)
    core = 1 - d.span(wide * .28, wide * .62 + .6, True)
    halo = 1 / (1 + (d / wide * .9) ** 1.7) * .9 + 1 / (1 + (d / far * 3.2) ** 2) * .34
    halo = halo * (1 - (d / (far * 1.6)).most(1)) ** 1.5
    return net.vec("ADD", times(net, col("couleur"), halo * v("force") * .012), times(net, col("coeur"), core)), core


def neon(L):
    """Le bord de la silhouette devient un tube ; la distance au bord se lit dans des flous de plus en plus larges"""
    net, v = L.net, L.v
    wide, far, light, core = v("epais").least(.5), v("rayon").least(1), N(net, 0.0), None
    ring = lambda r: L.soft(r, silhouette)[1]
    for r, k in ((wide * .9, 1.0), (far * .22, .42), (far * .8, .3)):
        s = ring(r)
        b = (s * (1 - s) * 4).least(0) ** 1.3
        core = b if core is None else core
        light = light + b * k
    core = core.span(.55, .95, True)
    c = net.vec("ADD", times(net, L.col("couleur"), light * v("force") * .013), times(net, L.col("coeur"), core))
    c = times(net, c, flicker(net, v))
    keep = L.a * v("fond") * .01
    out, a = net.vec("ADD", times(net, L.src, keep), c), keep.least(peak(net, c).most(1))
    return flat(net, out, a), a


# ---------------------------------------------------------------- lampe
def lampe(net, v, col, x, y, nx, ny):
    """Une lampe posée devant le dessin, à une certaine hauteur. nx, ny : de combien la surface penche → lumière reçue, avec l'ambiance"""
    X, Y, Z = v("x") - x, v("y") - y, v("haut").least(1)
    D, n = (X * X + Y * Y + Z * Z).root(), (nx * nx + ny * ny + 1).root()
    k = ((nx * X + ny * Y + Z) / (n * D)).least(0)
    k = k.span(.12, 1, True) * 1 / (1 + (D / v("portee").least(1)) ** 2) * v("force") * .016
    return k


def eclaire(L):
    net, v, L.calme = L.net, L.v, True
    part = v("dessin") * .01
    gx, gy, _h = L.pente(v("rayon").least(.5), lambda L, c, a: a + (L.clarte(c) * part - part * .5) * a)
    k = v("relief") * .16 * (v("rayon").least(4) / 14)
    lit = lampe(net, v, L.col, L.x, L.y, gx * -k, gy * -k)
    c = net.vec("ADD", L.col("ambiance"), times(net, L.col("couleur"), lit))
    return net.vec("MULTIPLY", L.src, c), L.a


# ---------------------------------------------------------------- le bord prend la couleur du fond
def behind(net, o, i, col, r):
    """La couleur du calque de fond à cet endroit, floue ; sans calque choisi, une couleur au choix"""
    from .mattes_image import image_at
    x = o.get(prop(i, "carte"))
    if not (isinstance(x, bpy.types.Object) and x != o and image_node(x)):
        return col("couleur"), N(net, 1.0)
    from .comp import PX
    import math
    q = net("ShaderNodeSeparateColor", {0: net("ShaderNodeTexWhiteNoise", {0: net.vec("MULTIPLY", net("ShaderNodeTexCoord").outputs["Window"], (5927.0, 7481.0, 1.0))}, noise_dimensions="3D").outputs["Color"]}).outputs
    a, b, c, w = N(net, q[0]), N(net, q[1]), None, None
    for k in range(8):
        t = image_at(net, x)
        n = next(n for n in reversed(net.tree.nodes) if n.type == "TEX_IMAGE" and n.name.startswith("AK_fx_cache"))
        d, u = ((a + k) / 8).root() * r, b * fx_plus.TAU + k * 2.4
        n.inputs[0].links[0].from_node.inputs[1].default_value = (0, 0, 0)
        width, height = (float(s or 1) for s in taille(n.image))
        at = net("ShaderNodeTexCoord", object=x).outputs["Object"]
        at = net.vec("ADD", net.vec("MULTIPLY", at, (PX / width, PX / height, 0)), net.xyz((d * u.cos() / width + .5).v, (d * u.sin() / height + .5).v))
        net.put(n.inputs[0], at)
        e = N(net, t.outputs["Alpha"])
        one = times(net, t.outputs["Color"], e)
        c, w = (one, e) if c is None else (net.vec("ADD", c, one), w + e)
    return times(net, c, 1 / w.least(.01)), w / 8


def taille(img):
    from .legeres import taille as lue
    return lue(img)


def accord(net, v, src, far, seen, near):
    """near : 1 sur le bord, 0 au cœur du calque"""
    tint = (v("accord") * .01 * seen).most(1)
    c = net.mix(tint.v, src, net.vec("MULTIPLY", src, net.vec("ADD", (.35, .35, .35), times(net, far, 1.3))))
    k = (near * v("force") * .01 * seen).most(1)
    return net.mix(k.v, c, net.vec("ADD", net.vec("MULTIPLY", c, (.35, .35, .35)), times(net, far, 1.05)))


def bord(L):
    net, v = L.net, L.v
    far, seen = behind(net, L.owner, L.i, L.col, v("rayon") * 1.5)
    s = L.soft(v("rayon").least(.5), silhouette)[1]
    return accord(net, v, L.src, far, seen, ((1 - s) * 1.9).least(0).most(1) ** 1.2), L.a


# ---------------------------------------------------------------- fuites de lumière
def fuites(net, src, v, col, x, y, _opt):
    """Des voiles chauds qui glissent sur l'image, plus forts loin du milieu ; ils s'ajoutent comme sur un film voilé"""
    s, t = v("taille").least(1), turning(net, v, .22)
    one = lambda z, k: N(net, noise(net, x * .62 * k, y * .26 * k, s, t + z, 1.0, .45)["Fac"])
    a, b = one(1.7, 1.0).span(.4, .72, True), one(31.3, 1.35).span(.43, .75, True)
    side = 1 - v("bords") * .01 * (1 - (dist(x, y * .5) / (s * 1.35)).span(.15, 1, True))
    light = add(net, times(net, col("a"), a * side), col("b"), b * side * .75)
    light = add(net, light, col("c"), (a * b).span(.1, .55, True) * side)
    light = times(net, light, v("force") * .01)
    keep = net.vec("SUBTRACT", (1, 1, 1), net.vec("MINIMUM", light, (1, 1, 1)))      # en écran : rien ne brûle d'un coup
    return net.vec("ADD", net.vec("MULTIPLY", src, keep), light)


range_("lueur", lueur, decoupe=True)
range_("neon", neon, forme=lambda L: (L.src, L.a * L.v("fond") * .01), decoupe=True)
range_("eclaire", eclaire, decoupe=True)
range_("bord", bord, effets=False, forme=lambda L: (accord(L.net, L.v, L.src, *behind(L.net, L.owner, L.i, L.col, L.v("rayon") * 1.5), N(L.net, 0.0)), L.a))
fx_plus.LIGHTS["fuites"] = fuites
