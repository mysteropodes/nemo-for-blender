"""Hachures croisées et craie, arrivées avec la 0.8.8 : un calque redessiné à l'encre sur du papier. Le dessin est dans fx_encre_dessin.py ; ici, ce que chaque surface lui donne (sa clarté, ses bords) et ce qu'elle en garde.
Une image lit ses propres pixels tout autour ; une forme ou un texte reçoit son contour d'un voile fin (fx_dedans.py) ; un calque d'effets lit l'image de ce qui est dessous."""
import math
from . import fx_dedans, fx_plus, legeres
from .fx_encre_dessin import DESSINS, bruit, sombre, tremble
from .fx_pile import full, prop
from .fx_plus import N, lum, rgb, seen, times
from .media_noeuds import sorties

KINDS = tuple(DESSINS)
TAPS, SIDES = 18, 4                                     # points lus autour de chaque pixel pour la clarté du voisinage ; paires de points opposés pour un bord
SOLID = (8, 16, 24, 48, 96)                            # bits par pixel d'une image sans transparence
HAND = {"croise": ((3.0, 0.0), (6.5, 40.0)), "craie": ((2.5, 0.0),)}     # une ligne de contour par passage : de combien la main tremble, et son hasard


def drawing(net, v):
    """Le numéro du dessin : toujours le même, ou un neuf toutes les tant d'images"""
    kind = net.tree.bl_idname
    if kind == "ShaderNodeTree":
        n = net("ShaderNodeValue").outputs[0]
        d = n.driver_add("default_value").driver
        d.type, d.expression = "SCRIPTED", "frame"
    else:
        n = net("CompositorNodeSceneTime").outputs["Frame"]
    hold = v("tenue").round()
    return ((N(net, n) + .01) / hold.least(1)).floor() * hold.over(.5) * 7.31 + v("graine") * 3.17


def ring(n, count, k=1.0):
    t = (n + .5) * math.pi / count
    return math.cos(t) * k, math.sin(t) * k


def edges(net, v, read, x, y, z, kind):
    """Là où la couleur ou la transparence change d'un côté à l'autre du point → 1 sur le trait de contour. read(dx, dy) → (couleur vue, déjà multipliée par sa transparence ; transparence)"""
    wide, out = v("contour").least(0), N(net, 0.0)
    fine = 1 - v("details") * .01
    low = fine * fine * .9 + .035                       # à zéro détail, la silhouette seule
    for much, seed in HAND[kind]:
        dx, dy = tremble(net, v, x, y, z + seed, much)
        r = wide * (.5 + bruit(net, x, y, 34.0, z + seed + 1.1) * .7)      # la plume appuie plus ou moins
        if kind == "craie":
            r = r + bruit(net, x, y, 3.2, z + 5.5, 1.0) * wide.most(6) * .32
        step = N(net, 0.0)
        for n in range(SIDES):
            a, b = ring(n, SIDES)
            (c1, a1), (c2, a2) = (read(dx + r * a * s, dy + r * b * s) for s in (1, -1))
            p, q, w = rgb(net, net.vec("ABSOLUTE", net.vec("SUBTRACT", c1, c2)))
            step = step.least(p.least(q).least(w).span(low, low + .07)).least(abs(a1 - a2).span(.35, .65))
        out = out.least(step)
    return out * wide.over(.05)


def paint(net, v, col, src, ink, clear=None):
    """→ (couleur, ce qui reste visible) : l'encre sur son papier, plus ou moins transparent. clear : la transparence du calque ; une ombre à demi effacée devient un ton clair, tracé à pleine encre"""
    old = v("melange") * .01
    paper = (v("fond") * .01).least(0).most(1)
    if clear is not None:                               # le calque multiplie ensuite par sa transparence : l'encre y échappe
        some, ink = clear.least(.02), ink * clear.over(.02)
        whole = ink + paper * clear * (1 - ink)
        out = net.mix((ink / whole.least(1e-4)).v, col("papier"), col("encre"))
        return net.mix(old.v, out, src), whole / some * (1 - old) + old
    seen_ = ink + paper * (1 - ink)
    out = net.mix((ink / seen_.least(1e-4)).v, col("papier"), col("encre"))
    return net.mix(old.v, out, src), seen_ + (1 - seen_) * old


# ---------------------------------------------------------------- matière d'une image, d'une forme, d'un texte
def around(net, o, node):
    """L'image lue à un écart en pixels → read(dx, dy) : (couleur vue × transparence, transparence)"""
    from .fx_edge import tap
    from .fx_noeuds import lookup
    old = lookup(net, node)
    w, h = (float(k or n) for k, n in zip(legeres.taille(node.image), (1920, 1080)))

    def read(dx, dy):
        t = tap(net, o, node, net.vec("ADD", old, net.xyz((dx / w).v, (dy / -h).v)))
        t.extension = "CLIP"
        a = N(net, t.outputs["Alpha"])
        return times(net, seen(net, net.vec("MAXIMUM", t.outputs["Color"], (0, 0, 0))), a), a
    return read


def rim(net, v, read, x, y, z, kind):
    """Le contour de la silhouette d'une image, entier du côté plein : elle ne peut rien montrer au-dehors"""
    wide, out = v("contour").least(0), N(net, 1.0)
    dx, dy = tremble(net, v, x, y, z, HAND[kind][0][0])
    r = wide * (1 + bruit(net, x, y, 34.0, z + 1.1) * .7)
    if kind == "craie":
        r = r + bruit(net, x, y, 3.2, z + 5.5, 1.0) * wide.most(6) * .5
    for n in range(SIDES * 2):
        a, b = ring(n, SIDES)
        out = out.most(read(dx + r * a, dy + r * b)[1])
    return (1 - out.span(.35, .65)) * wide.over(.05)


def near(net, read, r):
    """La clarté moyenne sur un disque, sans ce qui est transparent"""
    light, much = N(net, 0.0), N(net, 0.0)
    for n in range(TAPS):
        d, t = math.sqrt((n + .5) / TAPS), n * 2.3999632
        c, a = read(r * (d * math.cos(t)), r * (d * math.sin(t)))
        k = 1 - d ** 2 * .9                              # les points du bord comptent peu : en franchissant une limite, la moyenne ne saute pas
        light, much = light + N(net, net.vec("DOT_PRODUCT", c, (.299, .587, .114))) * k, much + a * k
    return light / much.least(.01)


def surface(net, node, kind, i, home, o, src):
    """Couleur et transparence du calque une fois dessiné. node : le nœud de son image, None pour une forme ou un texte"""
    from .fx_noeuds import attr, chained
    v, col = lambda k: N(net, attr(net, prop(i, k))), lambda k: attr(net, prop(i, k), True)
    x, y = fx_plus.here(net, home)
    z, k = drawing(net, v), lum(net, src).most(1)
    line, clear = N(net, 0.0), None
    if node is not None and node.image:
        read = around(net, o, node)
        flow = near(net, read, v("taille") * 2.4) if kind == "croise" else k
        line = edges(net, v, read, x, y, z, kind)
        if node.image.depth not in SOLID:
            line = line.least(rim(net, v, read, x, y, z, kind))
            clear = N(net, sorties(node)[1]).most(1)
    else:
        flow = N(net, .5)
    dark = sombre(k, v)
    ink = DESSINS[kind](net, v, x, y, dark if clear is None else dark * clear, flow, z).least(line)
    out, left = paint(net, v, col, src, ink, clear)
    n = chained(net("ShaderNodeMix", {0: 1.0}, data_type="RGBA"), 6)
    net.put(n.inputs[6], src)
    net.put(n.inputs[7], out)
    return n.outputs[2], left.v


# ---------------------------------------------------------------- le contour d'une forme ou d'un texte
def veil(kind):
    def body(net, geo, I, letters=False):
        from .fx_path import store
        from .fx_rough import sheet
        main, solid, halos = fx_dedans.shape(net, geo, I["Matière"])
        grid, cell = sheet(net, solid)
        d, _p = fx_dedans.edge(net, solid)()
        return fx_dedans.finish(net, I, kind, store(net, grid, "ak_a", 1.0), N(net, cell), d, letters, solid, main, halos)
    return body


def outline(net, i, o, al):
    """Matière du voile : l'encre le long du bord, au-dedans"""
    from .fx_noeuds import attr
    from .fx_path import DEEP, ZERO
    kind = next(k for n, k, *_r in full(o) if n == i)
    v = lambda k: N(net, attr(net, prop(i, k)))
    x, y = fx_plus.here(net, None)
    z, wide = drawing(net, v), v("contour").least(0)
    d = N(net, net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=DEEP).outputs["Fac"]) - ZERO
    out = N(net, 0.0)
    for much, seed in HAND[kind]:
        dx, _dy = tremble(net, v, x, y, z + seed, much)
        r = wide * (.5 + bruit(net, x, y, 34.0, z + seed + 1.1) * .7)
        if kind == "craie":
            r = r + bruit(net, x, y, 3.2, z + 5.5, 1.0) * wide.most(6) * .32
        out = out.least(1 - abs(d - wide * .5 - abs(dx)).span(r - .5, r + .5))
    out = out * wide.over(.05) * (1 - v("melange") * .01)
    return (N(net, al) * fx_dedans.within(net) * out).v, attr(net, prop(i, "encre"), True)


for k_ in KINDS:
    fx_dedans.BODY[k_] = veil(k_)
    fx_dedans.PAINT[k_] = outline
    fx_dedans.LEVEL[k_] = .0013


def pose(o, i):
    """À la pose : une grande photo réduite dans la compo, ou un petit logo agrandi, reçoit des traits de la même taille à l'écran que les autres calques"""
    k = sum(abs(q) for q in o.matrix_world.to_scale()[:2]) / 2
    if k > .001 and abs(k - 1) > .05:
        for key in ("taille", "contour"):
            o[prop(i, key)] = round(float(o[prop(i, key)]) / k, 1)


# ---------------------------------------------------------------- calque d'effets
def layer(kind):
    def whole(net, img, v, col, x, y, _w, _h, read, size, _opt):
        def at(dx, dy):
            c = read(x + dx, y + dy)
            a = N(net, net("CompositorNodeSeparateColor", {0: c}).outputs["Alpha"])
            return seen(net, net.vec("MAXIMUM", c, (0, 0, 0))), a
        z = drawing(net, v)
        alpha = N(net, net("CompositorNodeSeparateColor", {0: img}).outputs["Alpha"])
        flat = net("CompositorNodePremulKey", {"Image": img, "Type": "To Straight"}).outputs[0]
        k = lum(net, flat).most(1)
        flow = k
        if kind == "croise":
            r = size((v("taille") * 1.5).v)
            soft = net("CompositorNodeBlur", {"Image": img, "Size": net.xyz(r, r)}).outputs[0]
            flow = lum(net, net("CompositorNodePremulKey", {"Image": soft, "Type": "To Straight"}).outputs[0]).most(1)
        line = edges(net, v, at, x, y, z, kind)
        ink = DESSINS[kind](net, v, x, y, sombre(k, v), flow, z)
        new = 1 - v("melange") * .01
        out = net.mix((v("fond") * .01).v, flat, col("papier"))           # ici, sans papier, l'encre se pose sur l'image elle-même
        out = net.mix(new.v, flat, net.mix(ink.least(line).v, out, col("encre")))
        left = alpha.least(line * new)                  # le trait de contour déborde de moitié sur le vide
        return net("CompositorNodeSetAlpha", {"Image": out, "Alpha": left.v, "Type": "Apply Mask"}).outputs[0]
    return whole


fx_plus.WHOLE.update({k_: layer(k_) for k_ in KINDS})
fx_plus.SURFACES.update({k_: surface for k_ in KINDS})
fx_plus.POSES.update({k_: pose for k_ in KINDS})
