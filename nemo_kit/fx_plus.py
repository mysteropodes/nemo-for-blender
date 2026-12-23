"""Effets arrivés avec la 0.8. Les formules s'écrivent une fois : elles servent à la matière d'un calque, à sa géométrie et au composite d'un calque d'effets.
Partout ici, une place se compte en pixels depuis le centre du calque, y vers le bas, comme dans After."""
import math
from .comp import PX

TAU = 2 * math.pi
TONE = {"bw", "vib", "swap"}                            # une couleur en devient une autre
LIGHT = {"rramp", "sweep", "flare", "bolt"}             # une couleur qui dépend de la place
CUT = {"gwipe", "iris", "luma", "blocks", "hatch", "transfo"}      # ce qu'on ne voit plus
BEND = ("warp", "bend", "polar", "transfo")             # la forme bouge
FOLD = ("mirror", "kaleido")                            # sur une forme : des copies dont chacune ne montre qu'un morceau
UV = {"polar", "mirror", "kaleido", "cards"}            # sur une image : chaque pixel va lire ailleurs
MOVED = {"transfo", "mirror", "kaleido", "polar"}       # sur un calque d'effets : déplacent l'image, transparence comprise
ONLY = {"edges", "cartoon", "rays"}                     # calque d'effets seulement
MIDDLE = {"mirror", "kaleido", "iris", "rramp", "sweep"}      # leur centre se pose au milieu du calque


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
    from .fx_color import visible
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


def light(net, kind, src, val, col, x, y):
    v = lambda k: N(net, val(k))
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
    if kind == "luma":
        y, inv = lum(net, src) * 255, v("inverse")
        k = y.span(v("noir") - v("dn").least(.5), v("noir"), True) * (1 - y.span(v("blanc"), v("blanc") + v("db").least(.5), True))
        return (k + inv * (1 - k * 2)).v
    if kind == "gwipe":
        from types import SimpleNamespace
        from .blending import image_node
        from .mattes import gradient, grey as flat, read_image
        from .fx import prop
        x = owner.get(prop(i, "carte")) if owner else None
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
    from .fx_color import place
    g = net("ShaderNodeSeparateXYZ", {0: place(net, home, size)}).outputs
    t = v("angle").rad()
    c, s = t.cos(), t.sin()
    along = (N(net, g[1]) * -1 * c - N(net, g[0]) * s) / (abs(c) + abs(s)) + .5      # 0 à la première ligne, 1 à la dernière
    return (out * along.under(v("fin") * .0101)).v


# ---------------------------------------------------------------- place : où chaque pixel va lire
def source(net, kind, v, x, y, w, h, opt):
    """(x, y) d'arrivée → (x, y) de départ, et ce qui reste visible ou rien"""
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


EDGE = {"polar": "EXTEND", "mirror": "CLIP", "kaleido": "MIRROR", "cards": "EXTEND"}


def choices(o, i, kind):
    """Les réglages à liste, lus maintenant : ils changent les nœuds"""
    from .fx import CHOICE, FX, prop
    return {q[0]: int(min(max(o.get(prop(i, q[0]), q[3]), 0), len(CHOICE[kind, q[0]]) - 1)) for q in FX[kind][3] if (kind, q[0]) in CHOICE}


def unfold(net, node, i, kind, o):
    """Une image : son nœud lit ailleurs → ce qui reste visible, ou rien"""
    from .fx import prop
    from .fx_color import attr, chained, lookup
    old = lookup(net, node)
    w, h = node.image.size if node.image else (0, 0)
    w, h = float(w or 1920), float(h or 1080)
    g = net("ShaderNodeSeparateXYZ", {0: chained(net("ShaderNodeVectorMath", {0: old, 1: (.5, .5, 0)}, operation="SUBTRACT"), 0).outputs[0]}).outputs
    x, y, ok = source(net, kind, lambda k: N(net, attr(net, prop(i, k))), N(net, g[0]) * w, N(net, g[1]) * -h, w, h, choices(o, i, kind))
    last = chained(net("ShaderNodeMix", {4: old, 5: net.xyz((x / w + .5).v, (.5 - y / h).v)}, data_type="VECTOR"), 4)
    last.inputs[0].default_value = 1.0
    net.put(node.inputs[0], last.outputs[1])
    node["ak_bords"], node.extension = node.get("ak_bords", node.extension), EDGE[kind]
    return ok.v if ok else None


# ---------------------------------------------------------------- géométrie
def deform(*a):
    from .fx_geo import deform as plain
    return plain(*a)


def u(net, I, name):
    """Un réglage en pixels, en unités de la scène"""
    return N(net, I[name]) / PX


def xy(net, p):
    return [N(net, s) for s in net("ShaderNodeSeparateXYZ", {0: p}).outputs][:2]


def box(net, geo, how):
    """→ centre x, centre y, demi-largeur, demi-hauteur de ce qui se déforme"""
    if getattr(how, "frame", None):
        w, h = how.frame
        return (N(net, 0.0), N(net, 0.0), N(net, w / 2), N(net, h / 2))
    b = net("GeometryNodeBoundBox", {0: net("GeometryNodeRealizeInstances", {0: geo}).outputs[0]}).outputs
    (x0, y0), (x1, y1) = xy(net, b["Min"]), xy(net, b["Max"])
    return (x0 + x1) * .5, (y0 + y1) * .5, ((x1 - x0) * .5).least(1e-4), ((y1 - y0) * .5).least(1e-4)


def transfo(net, geo, I, how=None):
    ax, ay = u(net, I, "Ancre X"), -u(net, I, "Ancre Y")

    def off(p):
        x, y = xy(net, p)
        X, Y = (x - ax) * N(net, I["Échelle en largeur"]) * .01, (ay - y) * N(net, I["Échelle en hauteur"]) * .01      # y vers le bas
        t = N(net, I["Axe d'inclinaison"]).rad()
        X, Y = turned(X, Y, -t)
        X, Y = turned(X - Y * N(net, I["Inclinaison"]).rad().op("TANGENT"), Y, t)
        X, Y = turned(X, Y, N(net, I["Rotation"]).rad())
        return net.xyz((X + ax + u(net, I, "Position X") - x).v, (ay - Y - u(net, I, "Position Y") - y).v)
    return (how or deform)(net, geo, I["Matière"], off)


def bend(net, geo, I, how=None):
    """Entre les deux points, le calque suit un arc ; après le second, il continue tout droit"""
    sx, sy, ex, ey = u(net, I, "Début X"), -u(net, I, "Début Y"), u(net, I, "Fin X"), -u(net, I, "Fin Y")
    L = dist(ex - sx, ey - sy).least(1e-3)
    ax, ay = (ex - sx) / L, (ey - sy) / L
    a = N(net, I["Courbure"]).rad()
    a = a + abs(a).under(1e-3) * 2e-3

    def off(p):
        x, y = xy(net, p)
        X, Y = x - sx, y - sy
        t, n = X * ax + Y * ay, X * ay - Y * ax         # n : à droite de l'axe
        k = t.least(0).most(L)
        f = a * k / L
        c, s, r = f.cos(), f.sin(), L / a
        T, M = r * s - n * s + (t - k) * c, r * (1 - c) + n * c + (t - k) * s
        return net.xyz((sx + ax * T + ay * M - x).v, (sy + ay * T - ax * M - y).v)
    return (how or deform)(net, geo, I["Matière"], off)


def polar(back):
    def body(net, geo, I, how=None):
        cx, cy, a, b = box(net, geo, how)
        k = N(net, I["Enroulement"]) * .01

        def off(p):
            x, y = xy(net, p)
            if back:
                R = a.least(b)
                X, Y = x - cx, y - cy
                nx, ny = cx + (((-X).op("ARCTAN2", Y) / TAU).fract() - .5) * R * math.pi, cy + R * .5 - dist(X, Y)
            else:                                       # le tour a la longueur du calque : un texte garde sa taille
                R = (a / math.pi + b).least(b * 2)
                t, r = (x - cx + a) / a * math.pi, R - (y - cy + b)
                nx, ny = cx - r * t.sin(), cy + r * t.cos()
            return net.xyz(((nx - x) * k).v, ((ny - y) * k).v)
        return (how or deform)(net, geo, I["Matière"], off)
    return body


def _arc(U, V, a, b, k):
    t = k * math.pi / 2
    t = t + abs(t).under(1e-3) * 2e-3
    r, f = (a / abs(t)).least(b) * t.op("SIGN"), U * t      # le milieu garde sa longueur, sauf si le petit côté devait passer derrière le centre
    return (r + V * b) * f.sin() - U * a, (r + V * b) * f.cos() - r - V * b


def _twist(U, V, a, b, k):
    t = k * math.pi * (1 - (U * U + V * V).root().most(1)) ** 1.5
    x, y = U * a, V * b
    return x * t.cos() + y * t.sin() - x, y * t.cos() - x * t.sin() - y


def _fish(U, V, a, b, k):
    s = k * (1 - (U * U + V * V).most(1)) * .75
    return U * a * s, V * b * s


# U, V : de -1 à 1 dans le cadre, V vers le haut ; a, b : ses demi-côtés ; k : l'inflexion → décalage
_hump = lambda U: 1 - U * U
STYLES = (
    ("Arc", _arc),
    ("Arc en bas", lambda U, V, a, b, k: (None, -k * b * _hump(U) * (1 - V) * .5)),
    ("Arc en haut", lambda U, V, a, b, k: (None, k * b * _hump(U) * (1 + V) * .5)),
    ("Arche", lambda U, V, a, b, k: (None, k * b * (_hump(U) - .5) * 1.4)),
    ("Renflement", lambda U, V, a, b, k: (None, k * b * V * _hump(U))),
    ("Coquille en bas", lambda U, V, a, b, k: (k * a * U * (1 - V) * .3, -k * b * _hump(U) * (1 - V) * .4)),
    ("Coquille en haut", lambda U, V, a, b, k: (k * a * U * (1 + V) * .3, k * b * _hump(U) * (1 + V) * .4)),
    ("Drapeau", lambda U, V, a, b, k: (None, k * b * (U * math.pi).sin())),
    ("Vague", lambda U, V, a, b, k: (None, k * b * (U * math.pi).sin() * _hump(V))),
    ("Poisson", lambda U, V, a, b, k: (None, -k * b * V * (U * math.pi).sin() * .8)),
    ("Montée", lambda U, V, a, b, k: (None, k * b * (U * math.pi / 2).sin())),
    ("Œil de poisson", _fish),
    ("Gonflé", lambda U, V, a, b, k: (k * a * U * _hump(V) * .5, k * b * V * _hump(U) * .5)),
    ("Pressé", lambda U, V, a, b, k: (-k * a * U * _hump(V) * .5, k * b * V * _hump(U) * .5)),
    ("Torsion", _twist))


def warp(style, side):
    how_, name = STYLES[style][1], STYLES[style][0]

    def body(net, geo, I, how=None):
        cx, cy, a, b = box(net, geo, how)
        k, dh, dv = (N(net, I[n]) * .01 for n in ("Inflexion", "Distorsion horizontale", "Distorsion verticale"))

        def off(p):
            x, y = xy(net, p)
            U, V = (x - cx) / a, (y - cy) / b
            X, Y = how_(V, U, b, a, k) if side else how_(U, V, a, b, k)
            X, Y = (Y, X) if side else (X, Y)
            zero = N(net, 0.0)
            X, Y = X if X is not None else zero, Y if Y is not None else zero
            X, Y = U * a + X, V * b + Y
            return net.xyz((X * (1 - dv * V) + cx - x).v, (Y * (1 + dh * U) + cy - y).v)
        return (how or deform)(net, geo, I["Matière"], off)
    return body, f" ({name}{', debout' if side else ''})"


def filled(net, geo, mat):
    """Tout en surfaces réelles"""
    from .fx_geo import join
    sep = net("GeometryNodeSeparateComponents", {0: net("GeometryNodeRealizeInstances", {0: geo}).outputs[0]})
    return join(net, net("GeometryNodeSetMaterial", {"Geometry": net("GeometryNodeFillCurve", {0: sep.outputs["Curve"]}).outputs[0], "Material": mat}).outputs[0], sep.outputs["Mesh"])


def keep(net, geo, name, v, kind):
    return net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": name, "Value": v}, data_type=kind, domain="POINT").outputs[0]


def mirror(i):
    """La forme et son reflet : la matière ne montre de chacun que son côté"""
    def body(net, geo, I):
        from .fx_geo import join, position
        x, y = xy(net, position(net))
        t = N(net, I["Angle"]).rad()
        c, s = t.cos(), -t.sin()
        d = (x - u(net, I, "Centre X")) * c + (y + u(net, I, "Centre Y")) * s
        geo = keep(net, filled(net, geo, I["Matière"]), f"ak_cote{i}", (-d).v, "FLOAT")
        return join(net, geo, net("GeometryNodeSetPosition", {0: geo, "Offset": net.xyz((d * c * -2).v, (d * s * -2).v)}).outputs[0])
    return body


def kaleido(i):
    def body(net, geo, I):
        from .fx_geo import position
        cx, cy = u(net, I, "Centre X"), -u(net, I, "Centre Y")
        x, y = xy(net, position(net))
        X, Y = turned(x - cx, cy - y, -N(net, I["Rotation"]).rad())
        q = net.xyz(X.v, Y.v)
        k = N(net, I["Échelle"]) * .01
        geo = keep(net, filled(net, geo, I["Matière"]), f"ak_part{i}", q, "FLOAT_VECTOR")
        q = net("GeometryNodeInputNamedAttribute", {"Name": f"ak_part{i}"}, data_type="FLOAT_VECTOR").outputs["Attribute"]
        geo = net("GeometryNodeSetPosition", {0: geo, "Position": net.vec("MULTIPLY", q, net.xyz(k.v, (-k).v, 0.0))}).outputs[0]
        n = N(net, I["Branches"]).round().least(1)
        dup = net("GeometryNodeDuplicateElements", {0: net("GeometryNodeGeometryToInstance", {0: geo}).outputs[0]}, domain="INSTANCE")
        net.put(dup.inputs["Amount"], (n * 2).v)
        j = N(net, dup.outputs["Duplicate Index"])
        out = net("GeometryNodeScaleInstances", {0: dup.outputs[0], "Scale": net.xyz(1.0, (1 - (j % 2).round() * 2).v, 1.0), "Local Space": False}).outputs[0]
        out = net("GeometryNodeRotateInstances", {0: out, "Rotation": net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, ((j / 2 + .01).floor() * TAU / n).v)}).outputs[0], "Local Space": False}).outputs[0]
        out = net("GeometryNodeTranslateInstances", {0: out, "Translation": net.xyz(cx.v, cy.v), "Local Space": False}).outputs[0]
        return net("GeometryNodeRealizeInstances", {0: out}).outputs[0]
    return body


def left(net, sort):
    """Ce que la matière garde d'un reflet ou d'un kaléidoscope posé sur une forme"""
    from .fx import prop
    from .fx_color import attr
    read = lambda n: net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=n).outputs
    if sort.startswith("mirror"):
        return N(net, read("ak_cote" + sort[6:])["Fac"]).over(-1e-4).v
    x, y = xy(net, read("ak_part" + sort[7:])["Vector"])
    a = y.op("ARCTAN2", x)
    return (a.over(-.0015) * a.under(math.pi / N(net, attr(net, prop(int(sort[7:]), "branches"))).round().least(1) + .0015)).v


BODY = {"transfo": transfo, "bend": bend, "warp": None, "polar": None, "mirror": None, "kaleido": None}


def recipe(o, i, kind, body, name):
    """→ (corps, nom du groupe) : un groupe par style, puisque les nœuds y sont différents"""
    c = choices(o, i, kind)
    if kind == "warp":
        body, more = warp(c["style"], c["axe"])
        return body, name + more
    if kind == "polar":
        return polar(c["sens"]), name + " (retour)" * c["sens"]
    if kind in FOLD:
        return {"mirror": mirror, "kaleido": kaleido}[kind](i), f"{name} {i}"
    return body, name


# ---------------------------------------------------------------- calque d'effets
def step(net, o, i, kind, img, scene, v, col, size):
    """Dans le composite. v(réglage), col(réglage) ; size : des pixels de la compo à ceux de l'image"""
    if kind in TONE:
        return tone(net, kind, img, v, col)
    w, h = float(scene.render.resolution_x), float(scene.render.resolution_y)
    g = net("ShaderNodeSeparateXYZ", {0: net("CompositorNodeImageCoordinates", {0: img}).outputs["Normalized"]}).outputs
    x, y = (N(net, g[0]) - .5) * w, (.5 - N(net, g[1])) * h
    if kind in LIGHT:
        return light(net, kind, img, v, col, x, y)
    n = lambda k: N(net, v(k))

    def read(X, Y, im=img, edge="Clip"):
        q = net("CompositorNodeMapUV", {"Image": im, "UV": net.xyz((X / w + .5).v, (.5 - Y / h).v, 1.0)})      # la troisième composante : la transparence
        for k in ("Extension X", "Extension Y"):
            q.inputs[k].default_value = edge
        return q.outputs[0]
    if kind in MOVED:
        X, Y, _ok = source(net, kind, n, x, y, w, h, choices(o, i, kind))
        if kind == "kaleido":                           # au-delà du cadre, l'image se replie
            X, Y = (X + w * .5).op("PINGPONG", w) - w * .5, (Y + h * .5).op("PINGPONG", h) - h * .5
        out = read(X, Y, edge="Clip" if kind in {"transfo", "mirror"} else "Extend")
        return net.mix((n("opacite") * .01).v, img, out) if kind == "transfo" else out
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
    from .fx_color import simple
    r, g, b = rgb(net, both)
    line = r.least(g).least(b).span(n("seuil") * .01, n("seuil") * .01 + .12, True) * n("trait") * .01
    return net.mix(line.v, simple(net, "postcol", base, v, col), col("couleur"))


# ---------------------------------------------------------------- à la pose
def start(o, i, kind):
    """Le centre ou les deux points de l'effet se placent d'après le calque : un texte n'a pas son origine au milieu"""
    from .fx import prop
    from .fx_points import frame
    if o.type not in {"MESH", "CURVE", "FONT"} and "ak_ctl" not in o:
        return
    x0, y0, x1, y1 = (v * PX for v in frame(o))
    put = lambda k, v: o.__setitem__(prop(i, k), round(float(v), 1))
    cx, cy = (x0 + x1) / 2, -(y0 + y1) / 2
    if kind in MIDDLE or kind == "transfo":
        a = "a" if kind == "transfo" else ""
        put(a + "x", cx)
        put(a + "y", cy)
    if kind == "rramp":
        put("rayon", max(10, max(x1 - x0, y1 - y0) / 2))
    if kind == "bolt":
        put("dx", x0), put("fx", x1), put("dy", cy), put("fy", cy)
    if kind == "bend":                                  # de bas en haut s'il est haut, de gauche à droite s'il est large
        tall = y1 - y0 > x1 - x0
        put("dx", cx if tall else x0), put("fx", cx if tall else x1), put("dy", -y0 if tall else cy), put("fy", -y1 if tall else cy)
    if kind == "flare":
        put("x", cx + (x0 - x1) * .22), put("y", cy + (y0 - y1) * .2)
