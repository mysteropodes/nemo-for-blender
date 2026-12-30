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
    """La lumière garde sa couleur : elle rougit un peu en s'éloignant, comme dans un objectif, et s'ajoute sans brûler ce qui est déjà clair"""
    net, v = L.net, L.v
    low = v("seuil") * .01

    def f(L, c, a):
        k = L.clarte(c).span(low - .2, (low + .2).least(.02), True)
        return times(net, c, k * (1 + k ** 3 * .5)), a * k      # un point brûlé sur la photo était, en vrai, bien plus clair que blanc
    c, _a = L.halo(v("rayon").least(.1), f, lambda t: net.xyz(1.0, (1.06 - t * .34).v, (1.12 - t * .62).v))
    glow = times(net, net.vec("MULTIPLY", c, L.col("couleur")), v("force") * .12)
    glow = times(net, glow, 1 / (1 + peak(net, glow) * .4))
    base = times(net, L.src, L.a)
    out, a = net.vec("ADD", base, times(net, glow, 1 - peak(net, base).most(1) * .55)), L.a.least(peak(net, glow).most(1))
    return flat(net, out, a), a


# ---------------------------------------------------------------- néon
def flicker(net, v):
    """Un tube qui a des ratés : de petites baisses, et parfois une vraie coupure"""
    a, b, _c = rand(net, tic(net, 24), 3.7)
    k = v("scintille") * .01
    return 1 - k * (a * .22 + b.under(k * .12) * .65)


def gaz(net, v, x, y):
    """Le gaz ne brille pas partout pareil : un peu plus ici, un peu moins là, et cela bouge à peine"""
    return .86 + N(net, noise(net, x, y, 90.0, tic(net, 12) * .05, 1.0)["Fac"]) * .28


def tube(net, v, col, d, x, y):
    """d : distance au milieu du tube, en pixels → lumière ajoutée. Le gaz est presque blanc au cœur, sa couleur ne se voit que vers le verre et autour"""
    wide, far = v("epais").least(.2) * .5 + .4, v("rayon").least(1)
    g, k = gaz(net, v, x, y), v("force") * .01
    q = (d / wide).most(4)
    coeur = 1 - q.span(.05, .62, True)
    corps = 1 - q.span(.7, 1.12, True)
    verre = q.span(1.0, 1.25, True) * (1 - q.span(1.45, 1.75, True))      # l'épaisseur du verre : un anneau à peine éclairé
    pres = 1 / (1 + (d / wide * .62) ** 2.1) * .62
    loin = 1 / (1 + (d / far * 3.4) ** 2) * .3 + 1 / (1 + (d / far * 9) ** 2) * .28
    halo = (pres + loin) * (1 - (d / (far * 1.6)).most(1)) ** 1.5 * (1 - verre * .15)
    c = net.vec("ADD", times(net, col("couleur"), (halo + corps * .85) * g * k), times(net, col("coeur"), coeur * .95 * g * k.most(1)))
    return net.vec("ADD", c, times(net, col("coeur"), verre * .015 * k.most(1)))


def neon(L):
    """Le bord de la silhouette devient un tube ; la distance au bord se lit dans des flous de plus en plus larges"""
    net, v = L.net, L.v
    wide, far, k = v("epais").least(.5), v("rayon").least(1), v("force") * .01
    ring = lambda r: (lambda s: (s * (1 - s) * 4).least(0))(L.soft(r, silhouette)[1])
    fin, pres, loin = ring(wide * .95), ring(far * .24), ring(far * .85)
    g = gaz(net, v, L.x, L.y)
    coeur, corps = fin.span(.62, .97, True), fin.span(.22, .62, True)
    light = corps * 1.1 + fin ** 1.4 * .35 + pres ** 1.3 * .42 + loin ** 1.3 * .26
    c = net.vec("ADD", times(net, L.col("couleur"), light * k), times(net, L.col("coeur"), coeur * k.most(1)))
    c = times(net, c, flicker(net, v) * g)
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
    q = net("ShaderNodeSeparateColor", {0: net("ShaderNodeTexWhiteNoise", {0: net.vec("MULTIPLY", net("ShaderNodeTexCoord").outputs["Object"], (59270.0, 74810.0, 1.0))}, noise_dimensions="3D").outputs["Color"]}).outputs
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
    """La lumière entrée dans l'appareil : presque blanche là où elle a brûlé le film, puis dorée, orange, et rouge sombre sur les bords"""
    s, t = v("taille").least(1), turning(net, v, .22)
    wx, wy, _w = fx_plus.rgb(net, noise(net, x * .7, y * .4, s * 1.1, t * .7 + 9.1, 1.0)["Color"])
    X, Y = x + (wx - .5) * s * .9, y + (wy - .5) * s * .7
    one = lambda z, k, p: N(net, noise(net, X * .95 * k + Y * p, Y * .3 * k, s, t + z, 1.5, .4)["Fac"])
    a, b = one(1.7, 1.0, .22).span(.36, .72), one(31.3, 1.5, -.3).span(.4, .84)
    side = 1 - v("bords") * .01 * (1 - (dist(x, y * .6) / (s * 1.3)).span(.12, 1, True))
    a, b = a * side, b * side
    light = add(net, times(net, col("b"), (b ** 1.15) * 1.1), col("a"), (a ** 1.15) * 1.45)
    light = add(net, light, col("c"), (a ** 2.6) * 2.2 + a * b * .9)
    light = add(net, light, (1.0, .82, .45), (a ** 5) * 3)
    light = times(net, light, v("force") * .01)
    keep = net.vec("SUBTRACT", (1, 1, 1), net.vec("MINIMUM", light, (1, 1, 1)))      # en écran : rien ne brûle d'un coup
    return net.vec("ADD", net.vec("MULTIPLY", src, keep), light)


range_("lueur", lueur, decoupe=True)
range_("neon", neon, forme=lambda L: (L.src, L.a * L.v("fond") * .01), decoupe=True)
range_("eclaire", eclaire, decoupe=True)
range_("bord", bord, effets=False, forme=lambda L: (accord(L.net, L.v, L.src, *behind(L.net, L.owner, L.i, L.col, L.v("rayon") * 1.5), N(L.net, 0.0)), L.a))
fx_plus.LIGHTS["fuites"] = fuites
