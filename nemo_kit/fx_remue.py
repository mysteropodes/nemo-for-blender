"""Mouvements arrivés avec la 0.8.5 : bandes brouillées, ronds dans l'eau, dessin qui tremble, pixels étirés, verre cannelé, couleurs décalées.
Chaque fonction dit où un pixel d'une image va lire ; les trois premières déplacent aussi les points d'une forme."""
from . import fx_dedans, fx_plus, legeres
from .comp import PX
from .fx_bend import BODY, box, deform
from .fx_plus import N, dist, turned, u, xy
from .fx_tons import clock
from .media_noeuds import sorties


def rand(net, a, b=0.0, c=0.0):
    """Trois hasards, de 0 à 1, toujours les mêmes pour les mêmes nombres"""
    p = net.xyz(*(q.v if isinstance(q, N) else float(q) for q in (a, b, c)))
    return fx_plus.rgb(net, net("ShaderNodeTexWhiteNoise", {"Vector": p}, noise_dimensions="3D").outputs["Color"])


def tic(net, rate):
    """Le numéro du dessin : il change tant de fois par seconde, et reste entre-temps"""
    return (clock(net) * rate + .001).floor()


def turning(net, v, rate=1.0):
    """Combien de tours : sa vitesse (rate tours par seconde à 100 %), et ce qu'ajoute son évolution (360 = un tour)"""
    return clock(net) * v("vitesse") * (.01 * rate) + v("evolution") / 360


def jumps(net, v, y):
    """Bandes brouillées : de larges bandes, et de plus fines qui les recoupent → décalage en largeur"""
    size, now, out = v("taille").least(1), tic(net, v("cadence")), N(net, 0.0)
    for k, share, seed in ((1.0, 1.0, 3.1), (.31, .45, 8.7)):
        a, b, _c = rand(net, (y / (size * k)).floor(), now, v("graine") * 13.7 + seed)
        out = out + a.under(v("chance") * .01 * share) * (b - .5) * 2 * share
    return out * v("quantite")


def glitch(net, v, x, y, w, h):
    return x - jumps(net, v, y), y, None


def swell(net, v, X, Y):
    """Ronds dans l'eau : chaque point avance et recule le long du rayon → décalage"""
    d, gap = dist(X, Y), v("ecart").least(1)
    wave = ((d / gap - turning(net, v)) * fx_plus.TAU).sin() * v("hauteur")
    k = wave * (1 - (d / v("portee").least(1)).span(0, 1, True)) * d.span(0, gap * .5, True) / d.least(.01)
    return X * k, Y * k


def ripple(net, v, x, y, w, h):
    dx, dy = swell(net, v, x - v("x"), y - v("y"))
    return x - dx, y - dy, None


def redrawn(net, v, x, y):
    """Dessin qui tremble : quelques versions du même trait, montrées à tour de rôle → décalage"""
    s, turn = v("taille").least(1), tic(net, v("cadence")) % v("n").round().least(1)
    p = net.xyz((x / s).v, (y / s).v, (turn * 7.31 + v("graine") * 3.17).v)
    a, b, _c = fx_plus.rgb(net, net("ShaderNodeTexNoise", {"Vector": p, "Scale": 1.0, "Detail": 0.0}, noise_dimensions="3D").outputs["Color"])
    k = v("quantite") * 4
    return (a - .5) * k, (b - .5) * k


def boil(net, v, x, y, w, h):
    dx, dy = redrawn(net, v, x, y)
    return x - dx, y - dy, None


def etire(net, v, x, y, w, h):
    """Une ligne de pixels s'étale sur toute la longueur, puis l'image reprend"""
    t = v("angle").rad()
    c, s = t.sin(), -t.cos()
    d, far = (x - v("x")) * c + (y - v("y")) * s, v("longueur").least(0)
    back = d.least(0).most(far)
    return x - back * c, y - back * s, None


def flute(net, v, x, y):
    """→ place en travers des cannelures, et place dans la sienne, de -0,5 à 0,5"""
    X, _Y = turned(x, y, -v("angle").rad())
    return X, ((X + v("decal")) / v("largeur").least(1)).fract() - .5


def cannele(net, v, x, y, w, h):
    t = v("angle").rad()
    _X, f = flute(net, v, x, y)
    k = f * v("force") * .02 * v("largeur")
    return x + k * t.cos(), y + k * t.sin(), None


def fluted(net, src, v, col, x, y, _opt):
    """Chaque cannelure a son côté à l'ombre et son filet de lumière"""
    _X, f = flute(net, v, x, y)
    shine = 1 - abs(f + .3).span(0, .09, True)
    return fx_plus.times(net, src, (1 + (shine * .9 - f * 1.1 - f * f * 1.2) * v("relief") * .01).least(0))


# ---------------------------------------------------------------- couleurs décalées
def apart(net, v):
    """→ de combien le rouge s'écarte ; le bleu va de l'autre côté"""
    t = v("angle").rad()
    k = v("quantite") * (1 + (rand(net, tic(net, v("cadence")), 5.3)[0] * 2 - 1) * v("tremble") * .01)
    return t.sin() * k, t.cos() * k * -1


def rvb(net, img, v, _col, x, y, _w, _h, read, _size, _opt):
    dx, dy = apart(net, v)
    red, mid, blue = (net("CompositorNodeSeparateColor", {0: q}).outputs for q in (read(x - dx, y - dy), img, read(x + dx, y + dy)))
    a = N(net, red["Alpha"]).least(N(net, mid["Alpha"])).least(N(net, blue["Alpha"]))
    return net("CompositorNodeCombineColor", {0: red[0], 1: mid[1], 2: blue[2], 3: a.v}).outputs[0]


def rvb_image(net, node, i, owner, o, src, v):
    from .fx_edge import tap
    from .fx_noeuds import chained, lookup
    old = lookup(net, node)
    w, h = (float(q or n) for q, n in zip(legeres.taille(node.image), (1920, 1080)))
    dx, dy = apart(net, v)
    move, far = net.xyz((dx / w).v, (dy / h * -1).v), []
    for how in ("SUBTRACT", "ADD"):
        t = tap(net, o, node, net.vec(how, old, move))
        t.extension = "EXTEND"
        far.append(net.vec("SUBTRACT", t.outputs["Color"], sorties(node)[0]))      # ce qui change : les effets d'avant restent
    n = chained(net("ShaderNodeMix", data_type="RGBA", blend_type="ADD"), 6)
    gap = net.vec("ADD", net.vec("MULTIPLY", far[0], (1, 0, 0)), net.vec("MULTIPLY", far[1], (0, 0, 1)))
    for s, q in ((0, 1.0), (6, src), (7, gap)):
        net.put(n.inputs[s], q)
    return chained(net("ShaderNodeVectorMath", {0: n.outputs[2], 1: (0, 0, 0)}, operation="MAXIMUM"), 0).outputs[0]


# ---------------------------------------------------------------- formes et textes
def shape(names, move):
    """Le même décalage, pour les points d'une forme. names : réglage → le nom de sa prise"""
    def body(net, geo, I, how=None):
        cx, cy, _a, _b = box(net, geo, how)

        def off(p):
            x, y = xy(net, p)
            dx, dy = move(net, lambda k: N(net, I[names[k]]), x * PX, y * -PX, cx * PX, cy * -PX)
            return net.xyz((dx / PX).v, (dy / -PX).v)
        return (how or deform)(net, geo, I["Matière"], off)
    return body


def names(kind):
    """Réglage → le nom de sa prise, en français dans toutes les langues"""
    from .fx_table_085 import FX
    from .langue import fr
    return {q[0]: fr(q[1]) for q in FX[kind][3]}


fx_plus.SOURCES.update(glitch=glitch, ripple=ripple, boil=boil, etire=etire, cannele=cannele)
fx_plus.LIGHTS["cannele"] = fluted
fx_plus.WHOLE["rvb"] = rvb
fx_dedans.SPREADS["rvb"] = rvb_image
BODY.update(glitch=shape(names("glitch"), lambda net, v, x, y, cx, cy: (jumps(net, v, y - cy), N(net, 0.0))), boil=shape(names("boil"), lambda net, v, x, y, cx, cy: redrawn(net, v, x, y)),
            ripple=shape(names("ripple"), lambda net, v, x, y, cx, cy: swell(net, v, x - v("x"), y - v("y"))))
