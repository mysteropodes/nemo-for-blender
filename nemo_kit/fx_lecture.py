"""Lire ce qui entoure un point, pour les effets arrivés avec la 0.9 : une même formule sert à l'image d'un calque, à une forme ou un texte, et à un calque d'effets.
Une image relit ses pixels, avec les effets de couleur posés avant ; un calque d'effets relit l'image de ce qui est dessous ; une forme n'a que sa couleur et sa place.
Une formule reçoit un de ces lecteurs et rend (couleur, transparence). Les places sont en pixels depuis le centre, y vers le bas ; une couleur lue est déjà multipliée par sa transparence."""
import math
from . import fx_plus, legeres
from .fx_edge import ground, tap
from .fx_noeuds import attr, chained, lookup
from .fx_pile import prop
from .fx_plus import N, times
from .media_noeuds import sorties
from .net_boucle import ailleurs, boucle

GOLD = math.pi * (3 - 5 ** .5)
TAPS, BOKEH, FIN = 32, 128, 96                           # points lus dans une image : pour une moyenne, pour un disque, et là où le moindre grain se verrait


def add(net, a, b, k=1.0):
    """a + b × k"""
    return net.vec("ADD", a, b if isinstance(k, float) and k == 1 else times(net, b, k))


def flat(net, c, a):
    """La couleur d'un point, sans sa transparence"""
    return times(net, c, 1 / a.least(1e-3))


class Lecteur:
    forme = compo = calme = False
    bord = "CLIP"                                       # au-delà de l'image : rien, ou « EXTEND », son dernier pixel. calme : presque pas de hasard, là où le grain se verrait plus qu'un léger motif

    def __init__(self, net, x, y, w, h, opt):
        self.net, self.x, self.y, self.w, self.h, self.opt = net, x, y, w, h, opt

    def n(self, v):
        return v if isinstance(v, N) else N(self.net, float(v))

    def clarte(self, c):
        """La clarté telle qu'on la voit, de 0 à 1"""
        return self.lum(c) ** (1 / 2.2)

    def lum(self, c):
        return N(self.net, self.net.vec("DOT_PRODUCT", c, (.2126, .7152, .0722))).least(0)


class Forme(Lecteur):
    """Une forme ou un texte : la même couleur partout, rien à lire autour"""
    forme = True

    def at(self, X, Y, edge="CLIP"):
        return self.src, self.a

    def soft(self, r, f=None, at=None, taps=0):
        return f(self, self.src, self.a) if f else (self.src, self.a)

    def halo(self, r, f=None, teinte=None):
        return self.soft(r, f)


class Image(Lecteur):
    """La matière d'une image. avant : les effets de couleur déjà posés, à refaire sur chaque point lu"""

    def __init__(self, net, x, y, node, o, opt, avant):
        w, h = (float(k or n) for k, n in zip(legeres.taille(node.image), (1920, 1080)))
        super().__init__(net, x, y, w, h, opt)
        self.node, self.o, self.avant, self.old, self.pre = node, o, avant, lookup(net, node), {}

    def at(self, X, Y, edge=None):
        net = self.net
        t = tap(net, self.o, self.node, net.vec("ADD", self.old, net.xyz(((X - self.x) / self.w).v, ((Y - self.y) / -self.h).v)))
        t.extension = edge or self.bord
        c, a = self.avant(net.vec("MAXIMUM", t.outputs["Color"], (0, 0, 0)), N(net, t.outputs["Alpha"]))
        return times(net, c, a), a

    def xi(self, seed=0):
        """Deux hasards par échantillon du rendu : leur moyenne ne laisse presque plus de grain. Ils viennent de la place dans le calque, qui bouge un peu d'un échantillon à l'autre ; celle dans l'écran reste la même, et le grain avec elle"""
        net = self.net
        q = net("ShaderNodeTexWhiteNoise", {0: net.xyz((self.x * 917).v, (self.y * 853).v, float(seed))}, noise_dimensions="3D").outputs["Color"]
        a, b, _c = fx_plus.rgb(net, q)
        return a, b * .08 if self.calme else b

    def sums(self, names, step, taps=TAPS):
        """Une boucle : step(rang, {nom : somme en cours}) → {nom : somme suivante}. names : nom → « VECTOR » ou « FLOAT »"""
        net = self.net
        start, end = net("GeometryNodeRepeatInput", {"Iterations": taps}), net("GeometryNodeRepeatOutput")
        start.pair_with_output(end)
        for n, k in names.items():
            end.repeat_items.new(k, n)
            start.inputs[n].default_value = (0, 0, 0) if k == "VECTOR" else 0.0
        out = step(N(net, start.outputs["Iteration"]), {n: start.outputs[n] if k == "VECTOR" else N(net, start.outputs[n]) for n, k in names.items()})
        for n, v in out.items():
            net.put(end.inputs[n], v.v if isinstance(v, N) else v)
        return {n: end.outputs[n] if k == "VECTOR" else N(net, end.outputs[n]) for n, k in names.items()}

    def varie(self, r, part):
        """Un flou dont le rayon va de 0 à r selon la place"""
        return self.soft(part * r)

    def mean(self, reach, f=None, at=None, taps=TAPS, seed=0, part=1.0, teinte=None):
        """La moyenne sur des points tirés autour. reach(rang de 0 à 1) → rayon ; part : la part de tour laissée au hasard"""
        net, (a, b), (X, Y) = self.net, self.xi(seed), at or (self.x, self.y)

        def one(k, s):
            r, t = reach((k + a) / taps), k * GOLD + b * part * fx_plus.TAU
            c, q = self.at(X + r * t.cos(), Y + r * t.sin())
            c, q = f(self, c, q) if f else (c, q)
            c = net.vec("MULTIPLY", c, teinte((k + a) / taps)) if teinte else c
            return {"Couleur": add(net, s["Couleur"], c), "Transparence": s["Transparence"] + q}
        out = self.sums({"Couleur": "VECTOR", "Transparence": "FLOAT"}, one, taps)
        return times(net, out["Couleur"], 1 / taps), out["Transparence"] / taps

    def soft(self, r, f=None, at=None, taps=TAPS):
        """Un flou en cloche de rayon r ; f(lecteur, couleur, transparence) change d'abord chaque point"""
        r = self.n(r)
        return self.mean(lambda t: (N(self.net, self.net.math("LOGARITHM", t.least(1e-6).v, math.e)) * -2).root() * r * .5, f, at, taps)

    def halo(self, r, f=None, teinte=None):
        """Une lueur : serrée au centre, longue au loin. teinte(rang de 0 à 1) → ce que devient sa couleur en s'éloignant"""
        return self.mean(lambda t: (t ** 2.4) * self.n(r) * 1.2, f, taps=BOKEH, seed=57, teinte=teinte)

    def disque(self, r, cotes, tour, f):
        """Le flou d'un objectif : un disque plein, ou un polygone. cotes sous 3 : un cercle"""
        net, (a, b), half = self.net, self.xi(), math.pi / cotes.round().least(3)

        def one(k, s):
            t = k * GOLD + b * fx_plus.TAU
            g = ((t - tour.rad()) % (half * 2)) - half
            edge = 1 - (1 - half.cos() / g.cos()) * cotes.over(2.5)
            d = ((k + a) / BOKEH).root() * r * edge
            c, q = f(self, *self.at(self.x + d * t.cos(), self.y + d * t.sin()))
            return {"Couleur": add(net, s["Couleur"], c), "Transparence": s["Transparence"] + q}
        out = self.sums({"Couleur": "VECTOR", "Transparence": "FLOAT"}, one, BOKEH)
        return times(net, out["Couleur"], 1 / BOKEH), out["Transparence"] / BOKEH

    def pente(self, r, f):
        """→ (pente en largeur, pente en hauteur, hauteur) de ce que donne f, adouci sur r pixels"""
        net, (a, b), r = self.net, self.xi(23), self.n(r).least(.5)

        def one(k, s):
            d, t = (N(net, net.math("LOGARITHM", ((k + a) / FIN).least(1e-6).v, math.e)) * -2).root() * .5, k * GOLD + b * fx_plus.TAU
            x, y = d * t.cos(), d * t.sin()
            q = f(self, *self.at(self.x + x * r, self.y + y * r))
            u, v = self.at(self.x - x * r, self.y - y * r)
            q2 = f(self, u, v)                          # par paires opposées : à plat, la pente vaut exactement zéro
            return {"X": s["X"] + x * (q - q2), "Y": s["Y"] + y * (q - q2), "H": s["H"] + (q + q2) * .5}
        out = self.sums({"X": "FLOAT", "Y": "FLOAT", "H": "FLOAT"}, one, FIN)
        return out["X"] * 2 / (r * FIN), out["Y"] * 2 / (r * FIN), out["H"] / FIN


def demele(net, img, back, a, on):
    """L'image sans le fond peint. Le pixel du bord est déjà mêlé au fond : on retrouve sa part, et la couleur de ce qui est juste à côté"""
    keep = lambda c, k, how: net("CompositorNodeSetAlpha", {"Image": c, "Alpha": k.v, "Type": how}).outputs[0]
    split = lambda c: [N(net, q) for q in net("CompositorNodeSeparateColor", {0: c}).outputs][:4]
    solid = N(net, net("CompositorNodeBlur", {"Image": a.v, "Size": (4.0, 4.0)}).outputs[0]).over(.985)
    flat_ = net("CompositorNodePremulKey", {"Image": img, "Type": "To Straight"}).outputs[0]
    near = net("CompositorNodeInpaint", {"Image": keep(flat_, solid, "Apply Mask"), "Size": 12}).outputs[0]
    c, b, n = split(img), split(back), split(near)
    d = [q - p for p, q in zip(b, n)][:3]
    part = sum(((p - q) * r for p, q, r in zip(c, b, d)), N(net, 0.0)) / sum((r * r for r in d), N(net, 0.0)).least(1e-4)
    rim = (1 - solid) * a.over(.001) * n[3].over(.5) * on
    whole = a + (part.least(0).most(1).most(a) - a) * rim
    out = net.mix(rim.v, keep(flat_, N(net, 1.0), "Replace Alpha"), keep(near, N(net, 1.0), "Replace Alpha"))
    return keep(out, whole, "Apply Mask")


class Compo(Lecteur):
    """L'image de ce qui est sous un calque d'effets. decoupe : le fond peint de la compo est mis à part, pour connaître la silhouette de ce qui est dessiné"""
    compo = True

    def __init__(self, net, img, x, y, w, h, size, opt, decoupe):
        super().__init__(net, x, y, w, h, opt)
        self.size, self.under = size, None
        if decoupe:
            back, on = ground(net, net.scene, getattr(net, "apart", False))
            cut = lambda c: [N(net, q) for q in net("CompositorNodeSeparateColor", {0: c}).outputs][:4]
            c, b, on = cut(img), cut(back), N(net, on)
            off = sum((abs(p - q) for p, q in zip(c[:3], b[:3])), N(net, 0.0))
            self.under = net("CompositorNodeSetAlpha", {"Image": back, "Alpha": on.v, "Type": "Apply Mask"}).outputs[0]
            img = demele(net, img, back, c[3] * (1 - (1 - off.span(.004, .02)) * on), on)
        self.img, self.done = img, {}
        self.a = N(net, net("CompositorNodeSeparateColor", {0: img}).outputs["Alpha"])
        self.src = net("CompositorNodePremulKey", {"Image": img, "Type": "To Straight"}).outputs[0]

    def read(self, X, Y, img, edge):
        net = self.net
        q = net("CompositorNodeMapUV", {"Image": img, "UV": net.xyz((X / self.w + .5).v, (.5 - Y / self.h).v, 1.0)})
        for k in ("Extension X", "Extension Y"):
            q.inputs[k].default_value = {"CLIP": "Clip", "EXTEND": "Extend"}[edge]
        return q.outputs[0], N(net, net("CompositorNodeSeparateColor", {0: q.outputs[0]}).outputs["Alpha"])

    def at(self, X, Y, edge="CLIP"):
        return self.read(X, Y, self.img, edge)

    def through(self, f, img=None):
        """L'image une fois passée par f"""
        if f is None:
            return self.img
        if f not in self.done:
            c, a = f(self, self.img, self.a)
            self.done[f] = self.net("CompositorNodeSetAlpha", {"Image": c, "Alpha": a.v, "Type": "Replace Alpha"}).outputs[0]
        return self.done[f]

    def blur(self, r, f=None):
        r = self.size(self.n(r).least(0).v)
        return self.net("CompositorNodeBlur", {"Image": self.through(f), "Size": self.net.xyz(r, r)}).outputs[0]

    def varie(self, r, part):
        net, out, before = self.net, self.img, 0.0
        for k in (.05, .14, .3, .58, 1.0):              # du net au plus flou, chaque degré se fond dans le suivant
            out, before = net.mix(part.span(before, k).v, out, self.blur(r * k)), k
        return self.alpha(out)

    def sums(self, names, step, taps=TAPS):
        """La même boucle que pour une image"""
        faits = dict(self.done)
        out = boucle(self.net, names, step, taps)
        self.done = faits                               # une image préparée pendant le tour reste dans son groupe
        return out

    def alpha(self, c):
        return c, N(self.net, self.net("CompositorNodeSeparateColor", {0: c}).outputs["Alpha"])

    def soft(self, r, f=None, at=None, taps=0):
        c = self.blur(r, f)
        return self.read(*at, c, "CLIP") if at else self.alpha(c)

    def halo(self, r, f=None, teinte=None):
        net, out = self.net, None
        for k, part in ((.04, .3), (.1, .24), (.24, .2), (.5, .15), (1.0, .11)):
            c = net.vec("MULTIPLY", self.blur(self.n(r) * k, f), (part,) * 3)
            c = net.vec("MULTIPLY", c, teinte(N(net, k ** .42))) if teinte else c
            out = c if out is None else net.vec("ADD", out, c)
        return out, self.lum(out)

    def disque(self, r, cotes, tour, f):
        net, round_ = self.net, cotes.under(2.5)
        shape = net("CompositorNodeBokehImage", {"Flaps": (cotes.round().least(3) + .1).v, "Angle": tour.rad().v, "Roundness": round_.v}).outputs[0]
        n = net("CompositorNodeBokehBlur", {"Image": self.through(f), "Bokeh": shape, "Size": self.size(r.v)})
        return self.alpha(n.outputs[0])

    def pente(self, r, f):
        net = self.net
        q = f(self, self.img, self.a)
        rr = self.size(self.n(r).least(.5).v)
        c = net("CompositorNodeBlur", {"Image": net.xyz(q.v, q.v, q.v), "Size": net.xyz(rr, rr)}).outputs[0]
        one = lambda X, Y: fx_plus.rgb(net, self.read(X, Y, c, "EXTEND")[0])[0]
        x, y = self.x, self.y
        return (one(x + 1, y) - one(x - 1, y)) * .5, (one(x, y + 1) - one(x, y - 1)) * .5, fx_plus.rgb(net, c)[0]


# ---------------------------------------------------------------- brancher une formule
def range_(kind, calcul, image=True, effets=True, forme=None, decoupe=False):
    """Range une formule là où la matière d'un calque (fx_color.py) et le composite (fx_comp.py) la cherchent. forme : celle d'une forme ou d'un texte, si sa matière change"""
    if effets:
        fx_plus.WHOLE[kind] = composite(calcul, decoupe)
        fx_plus.ONLY.add(kind)
    if image or forme:
        fx_plus.SURFACES[kind] = surface(calcul if image else None, forme)


def composite(calcul, decoupe):
    def whole(net, img, v, col, x, y, w, h, _read, size, opt):
        L = Compo(net, img, x, y, w, h, size, opt, decoupe)
        L.v, L.col = ailleurs(net, v), ailleurs(net, col)      # les réglages restent dans l'arbre de la compo
        c, a = calcul(L)
        a = a.least(0).most(1)
        out = net("CompositorNodeSetAlpha", {"Image": net.vec("MAXIMUM", c, (0, 0, 0)), "Alpha": a.v, "Type": "Apply Mask"}).outputs[0]
        return net("CompositorNodeAlphaOver", {"Background": L.under, "Foreground": out}).outputs[0] if L.under is not None else out
    return whole


def surface(calcul, forme):
    def faite(net, node, kind, i, home, o, src):
        """→ (couleur, ce qui reste visible). node : le nœud de son image, None pour une forme ou un texte"""
        photo = node is not None and node.image is not None
        faire = calcul if photo else forme
        if faire is None:
            return src, None
        x, y = fx_plus.here(net, home)
        opt = fx_plus.opts(home or o, i, kind)
        if photo:
            L = Image(net, x, y, node, o, opt, net.avant)
            L.a = N(net, tap(net, o, node, L.old).outputs["Alpha"])
        else:
            L = Forme(net, x, y, None, None, opt)
            L.a = N(net, 1.0)
        L.src, L.col = src, lambda k: attr(net, prop(i, k), True)
        L.v = lambda k: N(net, attr(net, prop(i, k)))
        L.owner, L.i = home or o, i
        c, a = faire(L)
        n = chained(net("ShaderNodeMix", {0: 1.0}, data_type="RGBA"), 6)
        net.put(n.inputs[6], src)
        net.put(n.inputs[7], net.vec("MAXIMUM", c, (0, 0, 0)))
        a = a.least(0).most(1)
        if not L.forme:
            whole = a.least(L.a)
            grown(net, node, a)
            a = a / whole.least(1e-3)
        return n.outputs[2], a.v
    return faite


def grown(net, node, a):
    """L'image se voit aussi là où elle est transparente, si l'effet y dessine : ses voisins le liront après elle"""
    s = sorties(node)[1]
    to = [l.to_socket for l in s.links]
    if not to:
        return
    m = chained(net("ShaderNodeMath", {1: a.v}, operation="MAXIMUM"), 0)
    m["ak_rend"] = 1
    net.tree.links.new(s, m.inputs[0])
    for q in to:
        net.tree.links.new(m.outputs[0], q)


def silhouette(L, _c, a):
    """À donner à une moyenne : la forme de ce qui est dessiné, sans ses couleurs"""
    return times(L.net, (1, 1, 1), a), a
