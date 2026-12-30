"""Effets arrivés avec la 0.8. Les formules s'écrivent une fois : elles servent à la matière d'un calque, à sa géométrie et au composite d'un calque d'effets.
Partout ici, une place se compte en pixels depuis le centre du calque, y vers le bas, comme dans After."""
import math
from . import legeres, reperes
from .comp import PX
from .fx_noeuds import visible
from .reperes import scenes

TAU = 2 * math.pi
TONE = {"bw", "vib", "swap", "photo", "balance", "mixer", "palette", "sansnoir", "garde"}                            # une couleur en devient une autre
LIGHT = {"degrade", "rramp", "sweep", "flare", "bolt", "ondes", "caustic", "trame", "tramage", "ascii", "crt", "cannele", "cells", "speed", "stars", "fluide", "brule", "fuites", "volutes"}             # une couleur qui dépend de la place
CUT = {"gwipe", "iris", "luma", "blocks", "hatch", "transfo", "brule", "sansnoir"}      # ce qu'on ne voit plus
BEND = ("warp", "bezier", "maille", "bend", "polar", "lens", "haze", "transfo", "glitch", "ripple", "boil", "secousse")             # la forme bouge
FOLD = ("mirror", "kaleido")                            # sur une forme : des copies dont chacune ne montre qu'un morceau
UV = {"polar", "mirror", "kaleido", "cards", "lens", "haze", "glitch", "ripple", "boil", "etire", "cannele", "tramage", "ascii"}            # sur une image : chaque pixel va lire ailleurs
MOVED = {"transfo", "mirror", "kaleido", "polar", "lens", "haze", "glitch", "ripple", "boil", "etire", "cannele"}       # sur un calque d'effets : déplacent l'image, transparence comprise
ONLY = {"edges", "cartoon", "rays", "minmax", "aqua", "rvb", "vhs", "croise", "craie"}                     # calque d'effets seulement
MIDDLE = {"mirror", "kaleido", "iris", "rramp", "sweep", "lens", "ondes", "ripple", "etire", "speed", "stars", "fluide", "verre", "progressif", "encre", "loupe", "sphere"}      # leur centre se pose au milieu du calque
TONES, LIGHTS, CUTS, KEYS, SOURCES, WHOLE, SURFACES = {}, {}, {}, {}, {}, {}, {}         # calculs rangés dans leurs fichiers (fx_tons, fx_lentille, fx_dedans, fx_papier, fx_trames…) : sorte → fonction
POSES = {}                                              # réglages de départ rangés de même (fx_encre) : sorte → fonction


class N:
    """Un nombre dans les nœuds : « x * 2 + y » pose les nœuds qui le calculent"""
    __slots__ = ("net", "v")

    def __init__(self, net, v):
        self.net, self.v = net, v

    def op(self, name, *o):
        return N(self.net, self.net.math(name, self.v, *(q.v if isinstance(q, N) else float(q) for q in o)))

    def of(self, v):
        return N(self.net, float(v))

    __add__ = __radd__ = lambda s, o: s.op("ADD", o)
    __mul__ = __rmul__ = lambda s, o: s.op("MULTIPLY", o)
    __sub__ = lambda s, o: s.op("SUBTRACT", o)
    __rsub__ = lambda s, o: s.of(o).op("SUBTRACT", s)
    __truediv__ = lambda s, o: s.op("DIVIDE", o)
    __rtruediv__ = lambda s, o: s.of(o).op("DIVIDE", s)
    __pow__ = lambda s, o: s.op("POWER", o)
    __mod__ = lambda s, o: s.op("FLOORED_MODULO", o)
    __neg__ = lambda s: s * -1
    __abs__ = lambda s: s.op("ABSOLUTE")

    def least(self, o):
        return self.op("MAXIMUM", o)

    def most(self, o):
        return self.op("MINIMUM", o)

    def over(self, o):
        return self.op("GREATER_THAN", o)

    def under(self, o):
        return self.op("LESS_THAN", o)

    sin = lambda s: s.op("SINE")
    cos = lambda s: s.op("COSINE")
    rad = lambda s: s.op("RADIANS")
    floor = lambda s: s.op("FLOOR")
    round = lambda s: s.op("ROUND")
    fract = lambda s: s.op("FRACT")
    root = lambda s: s.op("SQRT")

    def span(self, a, b, soft=False):
        """0 avant a, 1 après b"""
        v = lambda q: q.v if isinstance(q, N) else float(q)
        return N(self.net, self.net("ShaderNodeMapRange", {0: self.v, 1: v(a), 2: v(b)}, interpolation_type="SMOOTHSTEP" if soft else "LINEAR").outputs[0])


def dist(x, y):
    return (x * x + y * y).root()


def turned(x, y, t):
    """Tourne de t dans le sens des aiguilles d'une montre, y vers le bas"""
    c, s = t.cos(), t.sin()
    return x * c - y * s, x * s + y * c


def rgb(net, c):
    return [N(net, s) for s in net("ShaderNodeSeparateXYZ", {0: c}).outputs]


def grey(net, k):
    k = k.v if isinstance(k, N) else k
    return net.xyz(k, k, k)


def times(net, c, k):
    return net.vec("MULTIPLY", c, grey(net, k))


def seen(net, c, back=False):
    from .fx_noeuds import visible
    return visible(net, c, back)


def lum(net, c):
    """Clarté d'une couleur telle qu'on la voit, de 0 à 1"""
    return N(net, net.vec("DOT_PRODUCT", c, (.2126, .7152, .0722))).least(0) ** (1 / 2.2)


def here(net, home):
    """La place dans le calque, ou dans le dossier d'où vient l'effet"""
    g = net("ShaderNodeSeparateXYZ", {0: net("ShaderNodeTexCoord", object=home).outputs["Object"]}).outputs
    return N(net, g[0]) * PX, N(net, g[1]) * -PX


# ---------------------------------------------------------------- couleur
def tone(net, kind, src, val, col):
    """Couleur d'arrivée. val(réglage) → nombre, col(réglage) → couleur"""
    v = lambda k: N(net, val(k))
    if kind in TONES:
        return TONES[kind](net, src, v, col)
    if kind == "swap":                                  # on compare les teintes : l'ombre et la lumière de l'objet restent
        def hue(c):
            r, g, b = rgb(net, c)
            return times(net, c, 1 / (r + g + b + .02))
        d = N(net, net.vec("DISTANCE", hue(src), hue(col("c1"))))
        lo = v("tol") * .01
        k = 1 - d.span(lo, lo + (v("doux") * .01).least(.001), True)
        y = lambda c: N(net, net.vec("DOT_PRODUCT", c, (.2126, .7152, .0722)))
        light = 1 + (y(src) / y(col("c1")).least(.005) - 1) * (v("lumiere") * .01)
        return net.mix(k.v, src, times(net, col("c2"), light.least(0)))
    c = net.vec("MAXIMUM", seen(net, net.vec("MAXIMUM", src, (0, 0, 0))), (0, 0, 0))
    r, g, b = rgb(net, c)
    hi, lo = r.least(g).least(b), r.most(g).most(b)
    if kind == "bw":
        mid = r + g + b - hi - lo
        w = lambda k: v(k) * .01
        pick = lambda on, a, z: on * a + (1 - on) * z
        first = pick(r.op("GREATER_THAN", hi - 1e-5), w("r"), pick(g.op("GREATER_THAN", hi - 1e-5), w("v"), w("b")))
        second = pick(b.op("LESS_THAN", lo + 1e-5), w("j"), pick(r.op("LESS_THAN", lo + 1e-5), w("c"), w("m")))
        k = (lo + (mid - lo) * second + (hi - mid) * first).least(0)
        tint = seen(net, col("teinte_nb"))
        y = N(net, net.vec("DOT_PRODUCT", tint, (.2126, .7152, .0722))).least(.02).most(.98)
        low, high = times(net, tint, k / y), net.vec("SUBTRACT", (1, 1, 1), times(net, net.vec("SUBTRACT", (1, 1, 1), tint), (1 - k) / (1 - y)))
        toned = net.vec("MAXIMUM", net.mix(k.over(y).v, low, high), (0, 0, 0))
        return seen(net, net.mix((v("teinter") * .01).v, grey(net, k), toned), True)
    sat = (hi - lo) / hi.least(.001)                    # vibrance : les couleurs ternes bougent plus que les vives
    k = (1 + v("vib") * .01 * (1 - sat) * 1.5).least(0) * (1 + v("sat") * .01).least(0)
    y = grey(net, net.vec("DOT_PRODUCT", c, (.299, .587, .114)))
    return seen(net, net.vec("MAXIMUM", net.vec("ADD", y, times(net, net.vec("SUBTRACT", c, y), k)), (0, 0, 0)), True)


def light(net, kind, src, val, col, x, y, opt=None):
    v = lambda k: N(net, val(k))
    if kind in LIGHTS:
        return LIGHTS[kind](net, src, v, col, x, y, opt or {})
    plus = lambda c, k: net.vec("ADD", src, times(net, c, k))
    if kind == "bolt":
        return bolt(net, src, v, col, x, y)
    X, Y = x - v("x"), y - v("y")
    if kind == "rramp":
        f = (dist(X, Y) / v("rayon").least(.01)).most(1)
        return net.mix((v("melange") * .01).v, net.mix(f.v, col("a"), col("b")), src)
    if kind == "sweep":
        t, half = v("angle").rad(), v("largeur").least(.01) * .5
        d = abs(X * t.cos() + Y * t.sin())
        return plus(col("couleur"), (1 - d.span(half * (1 - v("doux") * .01), half + .01, True)) * v("force") * .01)
    s, c, d = v("taille").least(1), col("couleur"), dist(X, Y)      # reflet d'objectif
    bell = lambda q, w: 1 / (1 + (q / w) * (q / w))
    ring = 1 - (abs(d - s * .72) / (s * .07)).span(0, 1, True)
    k = bell(d, s * .11) ** 1.4 * 2.2 + bell(d, s * .5) ** 2 * .35 + bell(Y, s * .012) * bell(X, s * .8) * .7 + ring * .16
    out = times(net, net.mix((bell(d, s * .09)).v, c, (1, 1, 1, 1)), k)
    for at, size, tint, a in ((.55, .10, (1, .8, .5), .22), (.8, .045, (.6, .9, 1), .35), (1.3, .16, (.6, 1, .75), .13), (1.62, .075, (1, .6, .9), .25), (2.1, .3, (.6, .7, 1), .09)):      # sur la ligne qui passe par le milieu
        q = dist(x - v("x") * (1 - at), y - v("y") * (1 - at))
        spot = (1 - q.span(s * size * .86, s * size, True)) * (.45 + (q / (s * size)).most(1) * .55) * a
        out = net.vec("ADD", out, times(net, net.vec("MULTIPLY", tint, c), spot))
    return net.vec("ADD", src, times(net, out, v("force") * .01))


def bolt(net, src, v, col, x, y):
    ax, ay = v("fx") - v("dx"), v("fy") - v("dy")
    L = dist(ax, ay).least(1)
    ax, ay = ax / L, ay / L
    X, Y = x - v("dx"), y - v("dy")
    t, n = X * ax + Y * ay, Y * ax - X * ay
    amp, size, when, wide = v("agit"), v("cassure").least(2), v("evolution") / 180, v("largeur").least(.1)

    def jag(at, seed):
        q = net("ShaderNodeTexNoise", {"Vector": net.xyz((at / size).v, seed, when.v), "Scale": 1.0, "Detail": 4.0, "Roughness": .62}, noise_dimensions="3D")
        return (N(net, q.outputs[0]) - .5) * 2 * amp

    def line(t, n, length, seed, thin):
        """Lumière d'un trait qui part de 0 et finit à length ; il ne s'agite pas à ses deux bouts"""
        u = (t / length).least(0).most(1)
        d = dist(n - jag(t, seed) * (u * (1 - u) * 4).root(), (-t).least(t - length).least(0))
        w = wide * thin
        return 1 - d.span(w * .35, w * .75 + .8, True), (1 + d / (w * 1.1)) ** -1.9
    core, halo = line(t, n, L, 3.7, 1.0)
    for j, (at, side, reach) in enumerate(((.28, .55, .42), (.52, -.7, .34), (.68, .42, .26), (.14, -.38, .3))):      # les branches partent du trait principal
        on = v("branches").over(j + .5)
        s = L * at
        X, Y = t - s, n - jag(s, 3.7) * math.sqrt(at * (1 - at) * 4)
        a, b = line(X * math.cos(side) + Y * math.sin(side), Y * math.cos(side) - X * math.sin(side), L * reach, 11.3 + j * 5.1, .5)
        core, halo = core.least(a * on), halo.least(b * on * .7)
    c = net.vec("ADD", times(net, col("couleur"), halo * 1.5), times(net, col("coeur"), core * 1.6))
    return net.vec("ADD", src, times(net, c, v("force") * .01))


# ---------------------------------------------------------------- transparence
def cut(net, kind, i, src, home, owner, a, size=(1, 1)):
    """Un nombre entre 0 et 1. a(réglage) → sa prise"""
    v = lambda k: N(net, a(k))
    gone = lambda q, f: q.span(v("fin") * .01 * (1 + f) - f, v("fin") * .01 * (1 + f), True).v
    soft = lambda: (v("doux") * .01).least(.001)
    if kind == "transfo":
        return (v("opacite") * .01).v
    if kind in KEYS:                                    # d'après la couleur, pas la place
        return KEYS[kind](net, src, v).v
    if kind == "luma":
        y, inv = lum(net, src) * 255, v("inverse")
        k = y.span(v("noir") - v("dn").least(.5), v("noir"), True) * (1 - y.span(v("blanc"), v("blanc") + v("db").least(.5), True))
        return (k + inv * (1 - k * 2)).v
    if kind == "gwipe":
        from types import SimpleNamespace
        from .fx_noeuds import image_node
        from .mattes_image import gradient, grey as flat, read_image
        from .fx_pile import prop
        x = owner.get(prop(rank(owner, i, "fin"), "carte")) if owner else None
        if x is None or x == owner:
            y = lum(net, src)
        elif image_node(x) or gradient(x):
            y = N(net, read_image(net, SimpleNamespace(obj=x, mode="LUMA")))
        else:
            k = flat(net, x)
            y = N(net, float(k) if isinstance(k, (int, float)) else k)
        y = y.most(1)
        return gone(y + v("inverse") * (1 - y * 2), soft())
    x, y = here(net, home)
    if kind in CUTS:
        return CUTS[kind](net, v, x, y).v
    if kind == "blocks":
        q = net.xyz((x / v("largeur").least(1)).floor().v, (y / v("hauteur").least(1)).floor().v, 4.2)
        return gone(N(net, net("ShaderNodeTexWhiteNoise", {"Vector": q}, noise_dimensions="3D").outputs["Value"]), soft())
    if kind == "iris":
        X, Y = turned(x - v("x"), y - v("y"), -v("rot").rad())
        n = v("points").round().least(3)
        half = math.pi / n
        f, d = abs((X.op("ARCTAN2", -Y) + half) % (half * 2) - half), dist(X, Y)      # la première pointe est en haut
        R = v("rayon").least(0)
        r = R * half.cos() * v("dedans") * .01
        px, py, qx, qy = d * f.cos(), d * f.sin(), r * half.cos(), r * half.sin()
        ex, ey = qx - R, qy
        away = ((px - R) * ey - py * ex) / dist(ex, ey).least(.001)      # distance au bord : positive dehors
        away = away + R.under(.01) * 1e6
        k, inv = away.span(-v("doux").least(1), 0, True), v("sens")
        return (k + inv * (1 - k * 2)).v
    X, Y = turned(x, y, -v("angle").rad())              # hachures
    gap, wide = v("ecart").least(1), v("largeur").least(.1)
    row, out = (Y / gap).round(), None
    for j in (-1, 0, 1):                                # une ligne qui ondule peut déborder chez sa voisine
        k = row + j
        q = net("ShaderNodeTexNoise", {"Vector": net.xyz((X / 90).v, (k * 7.31).v, (v("evolution") / 180).v), "Scale": 1.0, "Detail": 2.0}, noise_dimensions="3D").outputs[0]
        d = abs(Y - k * gap - (N(net, q) - .5) * 2 * v("tremble"))
        on = 1 - d.span(wide * .5 - .5, wide * .5 + .5)
        out = on if out is None else out.least(on)
    from .fx_noeuds import place
    g = net("ShaderNodeSeparateXYZ", {0: place(net, home, size)}).outputs
    t = v("angle").rad()
    c, s = t.cos(), t.sin()
    along = (N(net, g[1]) * -1 * c - N(net, g[0]) * s) / (abs(c) + abs(s)) + .5      # 0 à la première ligne, 1 à la dernière
    return (out * along.under(v("fin") * .0101)).v


# ---------------------------------------------------------------- place : où chaque pixel va lire
def source(net, kind, v, x, y, w, h, opt):
    """(x, y) d'arrivée → (x, y) de départ, et ce qui reste visible ou rien"""
    if kind in SOURCES:
        return SOURCES[kind](net, v, x, y, w, h)
    if kind == "transfo":
        X, Y = turned(x - v("ax") - v("px"), y - v("ay") - v("py"), -v("rot").rad())
        t = v("saxe").rad()
        X, Y = turned(X, Y, -t)
        X, Y = turned(X + Y * v("skew").rad().op("TANGENT"), Y, t)
        some = lambda q: q + abs(q).under(1e-4) * 1e-4
        return X / some(v("sx") * .01) + v("ax"), Y / some(v("sy") * .01) + v("ay"), None
    if kind == "mirror":
        t = v("angle").rad()
        c, s = t.cos(), t.sin()
        d = ((x - v("x")) * c + (y - v("y")) * s).least(0) * 2
        return x - d * c, y - d * s, None
    if kind == "kaleido":
        X, Y, half = x - v("x"), y - v("y"), math.pi / v("branches").round().least(1)
        a, d = Y.op("ARCTAN2", X).op("PINGPONG", half) + v("rot").rad(), dist(X, Y) / (v("ech") * .01).least(.01)
        return d * a.cos() + v("x"), d * a.sin() + v("y"), None
    if kind == "polar":
        if opt["sens"]:                                 # de cercle à bande
            a, r = (x / w + .5) * TAU, (y / h + .5) * h * .5
            X, Y = -r * a.sin(), -r * a.cos()
        else:
            X, Y = ((-x).op("ARCTAN2", -y) / TAU).fract() * w - w * .5, dist(x, y) * 2 - h * .5
        k = v("part") * .01
        return x + (X - x) * k, y + (Y - y) * k, None
    n, m = v("cols").round().least(1), v("rangs").round().least(1)      # volet en cartes
    cw, ch = w / n, h / m
    ci, ri = ((x + w * .5) / cw).floor().least(0).most(n - 1), ((y + h * .5) / ch).floor().least(0).most(m - 1)
    lx, ly = x + w * .5 - (ci + .5) * cw, y + h * .5 - (ri + .5) * ch
    rank = [lambda: ci / (n - 1).least(1), lambda: 1 - ci / (n - 1).least(1), lambda: ri / (m - 1).least(1), lambda: 1 - ri / (m - 1).least(1),
            lambda: N(net, net("ShaderNodeTexWhiteNoise", {"Vector": net.xyz(ci.v, ri.v, 1.7)}, noise_dimensions="3D").outputs["Value"]), lambda: ci * 0][opt["ordre"]]()
    late = (v("etal") * .01).most(.99)
    k = ((v("fin") * .01 - rank * late) / (1 - late)).least(0).most(1)
    t = k * math.pi / 2
    p, q, size = (ly, lx, ch) if opt["axe"] else (lx, ly, cw)      # p : le long du basculement
    den = t.cos() - p * t.sin() / (size * 4)
    P = p / den.least(1e-4)
    Q = q * (1 + P * t.sin() / (size * 4))
    ok = abs(P).under(size * .5 + .01) * k.under(.9995) * den.over(1e-4)
    X, Y = (Q, P) if opt["axe"] else (P, Q)
    return x - lx + X, y - ly + Y, ok


EDGE = {"polar": "EXTEND", "mirror": "CLIP", "kaleido": "MIRROR", "cards": "EXTEND", "lens": "CLIP", "haze": "EXTEND", "glitch": "CLIP", "ripple": "EXTEND", "boil": "CLIP", "etire": "CLIP", "cannele": "EXTEND", "tramage": "EXTEND", "ascii": "EXTEND"}


def choices(o, i, kind):
    """Les réglages à liste, lus maintenant : ils changent les nœuds"""
    from .fx_table import CHOICE, FX
    from .fx_pile import prop
    return {q[0]: int(min(max(o.get(prop(i, q[0]), q[3]), 0), len(CHOICE[kind, q[0]]) - 1)) for q in FX[kind][3] if (kind, q[0]) in CHOICE}


def rank(owner, i, key):
    """Le numéro de l'effet là où il est posé : un dossier porte ses réglages sous son propre numéro"""
    from .fx_pile import prop
    return i if owner is None or prop(i, key) in owner else i % 100


def opts(owner, i, kind):
    """Les listes d'un effet, lues sur le calque ou sur son dossier"""
    from .fx_table import CHOICE
    keys = [k for n, k in CHOICE if n == kind]
    return choices(owner, rank(owner, i, keys[0]), kind) if owner is not None and keys else {}


def unfold(net, node, i, kind, o):
    """Une image : son nœud lit ailleurs → ce qui reste visible, ou rien"""
    from .fx_pile import prop
    from .fx_noeuds import attr, chained, lookup
    old = lookup(net, node)
    w, h = legeres.taille(node.image) if node.image else (0, 0)
    w, h = float(w or 1920), float(h or 1080)
    g = net("ShaderNodeSeparateXYZ", {0: chained(net("ShaderNodeVectorMath", {0: old, 1: (.5, .5, 0)}, operation="SUBTRACT"), 0).outputs[0]}).outputs
    x, y, ok = source(net, kind, lambda k: N(net, attr(net, prop(i, k))), N(net, g[0]) * w, N(net, g[1]) * -h, w, h, choices(o, i, kind))
    last = chained(net("ShaderNodeMix", {4: old, 5: net.xyz((x / w + .5).v, (.5 - y / h).v)}, data_type="VECTOR"), 4)
    last.inputs[0].default_value = 1.0
    net.put(node.inputs[0], last.outputs[1])
    node["ak_bords"], node.extension = node.get("ak_bords", node.extension), EDGE[kind]
    return ok.v if ok else None


def u(net, I, name):
    """Un réglage en pixels, en unités de la scène"""
    return N(net, I[name]) / PX


def xy(net, p):
    return [N(net, s) for s in net("ShaderNodeSeparateXYZ", {0: p}).outputs][:2]


# ---------------------------------------------------------------- calque d'effets
def step(net, o, i, kind, img, scene, v, col, size):
    """Dans le composite. v(réglage), col(réglage) ; size : des pixels de la compo à ceux de l'image"""
    if kind in TONE:
        return tone(net, kind, img, v, col)
    w, h = float(scene.render.resolution_x), float(scene.render.resolution_y)
    g = net("ShaderNodeSeparateXYZ", {0: net("CompositorNodeImageCoordinates", {0: img}).outputs["Normalized"]}).outputs
    x, y = (N(net, g[0]) - .5) * w, (.5 - N(net, g[1])) * h
    n = lambda k: N(net, v(k))

    def read(X, Y, im=img, edge="Clip"):
        q = net("CompositorNodeMapUV", {"Image": im, "UV": net.xyz((X / w + .5).v, (.5 - Y / h).v, 1.0)})      # la troisième composante : la transparence
        for k in ("Extension X", "Extension Y"):
            q.inputs[k].default_value = edge
        return q.outputs[0]
    if kind in LIGHT:
        if kind in UV:                                  # d'abord lire ailleurs, puis éclairer
            img = read(*source(net, kind, n, x, y, w, h, choices(o, i, kind))[:2], edge="Extend")
        out = light(net, kind, img, v, col, x, y, choices(o, i, kind))
        return net("CompositorNodeSetAlpha", {"Image": out, "Alpha": net("CompositorNodeSeparateColor", {0: img}).outputs["Alpha"], "Type": "Replace Alpha"}).outputs[0] if kind in MOVED else out
    if kind in MOVED:
        X, Y, _ok = source(net, kind, n, x, y, w, h, choices(o, i, kind))
        if kind == "kaleido":                           # au-delà du cadre, l'image se replie
            X, Y = (X + w * .5).op("PINGPONG", w) - w * .5, (Y + h * .5).op("PINGPONG", h) - h * .5
        out = read(X, Y, edge="Clip" if kind in {"transfo", "mirror", "lens", "glitch", "etire", "boil"} else "Extend")
        return net.mix((n("opacite") * .01).v, img, out) if kind == "transfo" else out
    if kind in WHOLE:
        return WHOLE[kind](net, img, n, col, x, y, w, h, read, size, choices(o, i, kind))
    if kind == "rays":
        q = net("CompositorNodeGlare", {"Image": img, "Threshold": v("seuil", .01), "Strength": v("force", .01), "Size": v("longueur", .01), "Sun Position": net.xyz((n("x") / w + .5).v, (.5 - n("y") / h).v)})
        q.inputs["Type"].default_value = "Sun Beams"
        return q.outputs[0]
    if kind == "cartoon":
        base = net("CompositorNodeKuwahara", {"Image": img, "Size": size(v("lisse"))})
        base.inputs["Type"].default_value = "Classic"
        base = base.outputs[0]
    else:
        base = img
    d = n("epais").least(.1)
    side = [seen(net, net.vec("MAXIMUM", read(x + d * a, y + d * b, base, "Extend"), (0, 0, 0))) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    slope = [net.vec("ABSOLUTE", net.vec("SUBTRACT", *side[k:k + 2])) for k in (0, 2)]
    both = net.vec("ADD", *slope)
    if kind == "edges":
        both = net.vec("MINIMUM", times(net, both, n("force") * .02), (1, 1, 1))
        out = both if choices(o, i, kind)["fond"] else net.vec("SUBTRACT", (1, 1, 1), both)
        return net.mix((n("melange") * .01).v, seen(net, out, True), img)
    r, g, b = rgb(net, both)
    line = r.least(g).least(b).span(n("seuil") * .01, n("seuil") * .01 + .12, True) * n("trait") * .01
    return net.mix(line.v, simple(net, "postcol", base, v, col), col("couleur"))


# ---------------------------------------------------------------- à la pose
def start(o, i, kind):
    """Le centre ou les deux points de l'effet se placent d'après le calque : un texte n'a pas son origine au milieu"""
    from .fx_pile import prop
    from .fx_cadre import frame
    if o.type not in {"MESH", "CURVE", "FONT"} and "ak_ctl" not in o:
        return
    if kind in POSES:
        return POSES[kind](o, i)
    x0, y0, x1, y1 = (v * PX for v in frame(o))
    put = lambda k, v: o.__setitem__(prop(i, k), round(float(v), 1))
    cx, cy = (x0 + x1) / 2, -(y0 + y1) / 2
    if kind in {"shatter", "particles"}:                # l'effet part de l'image où on le pose
        s = next(iter(reperes.scenes(o)), None)
        if s:
            put("depart", max(0.0, (s.frame_current - s.frame_start) * s.render.fps_base / s.render.fps) if kind == "shatter" else 0.0)
    if kind in MIDDLE or kind == "transfo" or kind == "shatter":
        a = "a" if kind == "transfo" else ""
        put(a + "x", cx)
        put(a + "y", cy)
    if kind in {"spectrum", "scope"}:                   # d'un bord à l'autre, avec le son de la compo s'il n'y en a qu'un
        put("ax", x0), put("bx", x1), put("ay", cy), put("by", cy)
        pick(o, i)
    if kind == "ondes":
        put("portee", max(20, math.hypot(x1 - x0, y1 - y0) / 2))
    if kind == "reseau":                                # sur une image, le réseau vient par-dessus ; une forme lui laisse la place
        from .fx_noeuds import image_node
        put("fond", 100 if image_node(o) else 0)
        n = 220 if o.type == "FONT" else 110
        gap = math.sqrt(max(1.0, (x1 - x0) * (y1 - y0)) * (.3 if o.type == "FONT" else 1) / n)
        put("n", n), put("lien", gap * 1.65), put("taille", min(7, gap * .3)), put("epais", max(.3, min(1.6, gap * .05))), put("agit", min(30, gap * .45))
    if kind == "speed":
        put("dedans", max(20, min(x1 - x0, y1 - y0) * .4))
    if kind in {"fluide", "ripple"}:
        put("taille" if kind == "fluide" else "portee", max(60, math.hypot(x1 - x0, y1 - y0) * (.4 if kind == "fluide" else .6)))
    if kind == "rramp":
        put("rayon", max(10, max(x1 - x0, y1 - y0) / 2))
    if kind == "bolt":
        put("dx", x0), put("fx", x1), put("dy", cy), put("fy", cy)
    if kind == "bend":                                  # de bas en haut s'il est haut, de gauche à droite s'il est large
        tall = y1 - y0 > x1 - x0
        put("dx", cx if tall else x0), put("fx", cx if tall else x1), put("dy", -y0 if tall else cy), put("fy", -y1 if tall else cy)
    if kind == "flare":
        put("x", cx + (x0 - x1) * .22), put("y", cy + (y0 - y1) * .2)


def simple(net, kind, src, val, col):
    """Effets de couleur communs aux calques et au composite de la compo. val(réglage) → nombre, col(réglage) → couleur"""
    if kind in TONE:
        return tone(net, kind, src, val, col)
    grey = lambda x: net.xyz(x, x, x)
    if kind == "expo":
        c = net.vec("MULTIPLY", src, grey(net.math("POWER", 2.0, val("expo"))))
        c = net.vec("MAXIMUM", net.vec("ADD", c, grey(val("decal"))), (0, 0, 0))
        return net("ShaderNodeGamma", {0: c, 1: net.math("DIVIDE", 1.0, net.math("MAXIMUM", val("gamma"), .05))}).outputs[0]
    if kind == "postcol":
        n = net.math("SUBTRACT", net.math("MAXIMUM", net.math("ROUND", val("niveaux")), 2.0), 1.0)
        c = net.vec("MINIMUM", visible(net, src), (.9999, .9999, .9999))
        return visible(net, net.vec("DIVIDE", net.vec("FLOOR", net.vec("MULTIPLY", c, grey(net.math("ADD", n, 1.0)))), grey(n)), True)
    y = net.vec("DOT_PRODUCT", src, (.2126, .7152, .0722))
    y = net.math("POWER", net.math("MAXIMUM", y, 0.0), 1 / 2.2)
    if kind == "seuil":
        return grey(net.math("GREATER_THAN", y, net.math("DIVIDE", net.math("SUBTRACT", val("niveau"), .5), 255.0)))
    low, high = net("ShaderNodeMapRange", {0: y, 1: 0.0, 2: .5}).outputs[0], net("ShaderNodeMapRange", {0: y, 1: .5, 2: 1.0}).outputs[0]
    c = net.mix(high, net.mix(low, visible(net, col("fonce")), visible(net, col("moyen"))), visible(net, col("clair")))      # tri
    return net.mix(net.math("MULTIPLY", val("melange"), .01), visible(net, c, True), src)


def pick(o, i):
    """À la pose : le seul son de la compo est pris tout de suite"""
    from .fx_pile import prop
    s = next(iter(scenes(o)), None)
    L = [x for x in s.objects if x.get("ak_son") and x != o] if s else []
    if len(L) == 1:
        o[prop(i, "carte")] = L[0]
