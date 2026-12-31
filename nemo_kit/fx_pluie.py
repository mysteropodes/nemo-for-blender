"""Pluie sur la vitre : une image, une vidéo ou tout ce qui est dessous, vus à travers une vitre mouillée. L'eau et la buée se calculent dans fx_pluie_eau.py ; ici, ce que chaque surface en fait.
Une image passe par la lecture fine des flous (fx_flou_image.py) : chaque échantillon la lit en beaucoup d'endroits, déplacés par l'eau et écartés par la buée. Un calque d'effets lit l'image de ce qui est dessous."""
import math
from . import fx_dosage, fx_plus, legeres
from .fx_plus import N, dist, lum, times
from .fx_pluie_eau import Vitre, buee, couvre
from .net_boucle import a_part, ailleurs as dehors

KIND = "pluie"
VOILE = 26.0                                            # l'écart de lecture dans la buée la plus épaisse, en pixels
PETITS = ("taille", "flou")                             # réglages en pixels, à la mesure de l'image


class Regard:
    """Tout ce qu'il faut savoir d'un point de l'image, calculé une fois"""

    def __init__(self, net, v, x, y, w, h):
        g = Vitre(net, v, x, y, w, h)
        self.net, self.eau = net, couvre(g)
        self.buee, = a_part(net, lambda: [buee(g, self.eau)])
        self.flou, self.bloc = v("flou").least(0), (0.0, 0.0)

    @property
    def rayon(self):
        """De combien la lecture s'écarte : le flou du fond et celui de la buée ; une goutte, elle, est nette"""
        return dist(self.flou, self.buee * VOILE) * (1 - self.eau.mouille * .9)


def eclaire(net, src, look, col):
    """La lumière : le voile de la buée, l'ombre et l'éclat des gouttes, la lame de l'essuie-glace"""
    e = look.eau
    k = lum(net, src).most(1)
    veil = times(net, col("couleur"), .035 + k ** 1.6 * .8)      # la buée prend la clarté de ce qui est derrière : elle ne brille pas la nuit
    out = net.mix((look.buee * .62).v, src, veil)
    out = net.vec("ADD", times(net, out, e.ombre), times(net, (.9, .95, 1), e.eclat * (.12 + k * .6)))
    return times(net, out, 1 - e.lame * .93)


# ---------------------------------------------------------------- matière d'une image
def regard(net, node, i, home):
    """Le regard d'un effet, le même pour sa lecture et pour sa lumière"""
    from .fx_noeuds import attr
    from .fx_pile import prop
    known = net.__dict__.setdefault("pluies", {})
    if i not in known:
        w, h = (float(k or n) for k, n in zip(legeres.taille(node.image) if node is not None and node.image else (0, 0), (1920, 1080)))
        x, y = fx_plus.here(net, home)
        apres = net.__dict__.get("apres")
        x, y, *bloc = apres(i, x, y, w, h) if apres and node is not None else (x, y, 0.0, 0.0)      # un flou ou une mosaïque posés après passent aussi sur l'eau
        known[i] = Regard(net, dehors(net, lambda k: N(net, attr(net, prop(i, k)))), x, y, w, h), w, h
        known[i][0].bloc = bloc
    return known[i]


def ailleurs(net, node, i, home, at, xi):
    """→ où lire l'image. xi : deux nombres de 0 à 1, propres à cette lecture"""
    look, w, h = regard(net, node, i, home)
    far = N(net, net.math("SQRT", net.math("MULTIPLY", net.math("LOGARITHM", xi[0].least(1e-4).v, math.e), -2.0))) * look.rayon * .5
    t = xi[1] * fx_plus.TAU
    return net.vec("ADD", at, net.xyz(((look.eau.dx + far * t.cos() + look.bloc[0]) / w).v, ((look.eau.dy + far * t.sin() + look.bloc[1]) / -h).v))


def une(net, node, i, home):
    """Quand un autre effet lit aussi l'image ailleurs : une seule lecture, au hasard, par échantillon"""
    from .fx_noeuds import chained, lookup
    old = lookup(net, node)
    q = net("ShaderNodeSeparateColor", {0: net("ShaderNodeTexWhiteNoise", {0: net.vec("MULTIPLY", net("ShaderNodeTexCoord").outputs["Window"], (6997.0, 8513.0, 1.0))}, noise_dimensions="3D").outputs["Color"]}).outputs
    last = chained(net("ShaderNodeMix", {4: old, 5: ailleurs(net, node, i, home, old, (N(net, q[0]), N(net, q[1])))}, data_type="VECTOR"), 4)
    last.inputs[0].default_value = 1.0
    net.put(node.inputs[0], last.outputs[1])


def borde(node):
    """Une goutte au bord de l'image lit au-delà : elle y retrouve le bord"""
    node["ak_bords"], node.extension = node.get("ak_bords", node.extension), "EXTEND"


def surface(net, node, i, home, src, fine, lues=None, k=None):
    """La couleur du calque sous la pluie. fine : la lecture fine s'occupe déjà de déplacer l'image ; lues : ses lectures (fx_dosage_images) ; k : la part de l'effet, s'il est dosé"""
    from .fx_noeuds import attr, chained
    from .fx_pile import prop
    if node is not None:
        borde(node)
        if not fine:
            lues.passe(lambda n: une(net, n, i, home), k)
    out = chained(net("ShaderNodeMix", {0: 1.0, 6: src}, data_type="RGBA"), 6)      # garde la couleur d'origine à portée : refaire les effets repart d'elle
    net.put(out.inputs[7], eclaire(net, src, regard(net, node, i, home)[0], lambda k: attr(net, prop(i, k), True)))
    return out.outputs[2] if k is None else fx_dosage.mele(net, k, src, out.outputs[2])


def pose(o, i):
    """À la pose : une grande photo réduite dans la compo reçoit des gouttes de la même taille à l'écran que les autres calques"""
    from .fx_pile import prop
    k = sum(abs(q) for q in o.matrix_world.to_scale()[:2]) / 2
    if k > .001 and abs(k - 1) > .05:
        for key in PETITS:
            o[prop(i, key)] = round(float(o[prop(i, key)]) / k, 1)


# ---------------------------------------------------------------- calque d'effets
def layer(net, img, v, col, x, y, w, h, read, size, _opt):
    look = Regard(net, dehors(net, v), x, y, w, h)
    X, Y = x + look.eau.dx, y + look.eau.dy

    def soft(r):
        q = size((r * 1.35).v)
        return net("CompositorNodeBlur", {"Image": img, "Size": net.xyz(q, q), "Extend Bounds": False}).outputs[0]
    clear, back, fog = (read(X, Y, im, "Extend") for im in (img, soft(look.flou), soft(dist(look.flou, N(net, VOILE)))))
    out = net.mix((look.buee.span(0, .7)).v, back, fog)
    out = net.mix((look.eau.mouille * .9).v, out, clear)
    alpha = net("CompositorNodeSeparateColor", {0: out}).outputs["Alpha"]
    flat = net("CompositorNodePremulKey", {"Image": out, "Type": "To Straight"}).outputs[0]
    return net("CompositorNodeSetAlpha", {"Image": eclaire(net, flat, look, col), "Alpha": alpha, "Type": "Apply Mask"}).outputs[0]


fx_plus.WHOLE[KIND] = layer
fx_plus.POSES[KIND] = pose
