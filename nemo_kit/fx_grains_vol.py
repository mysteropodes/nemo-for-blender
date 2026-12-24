"""Où est un grain à un âge donné : une formule, sans mémoire. Il vole, freine, tombe, suit les tourbillons, tourne, contourne une sphère.
Tout est compté dans la compo, en unités de la scène ; le calque peut bouger, les grains déjà nés restent où ils sont."""
import math
from .fx_geo import position
from .fx_pieces import named, store
from .fx_plus import N, u, xy


def put(net, geo, name, v, kind="FLOAT"):
    return store(net, geo, name, v.v if isinstance(v, N) else v, kind, "POINT")


def num(net, name):
    return N(net, named(net, name))


def vector(net, name):
    return named(net, name, "FLOAT_VECTOR")


def scale(net, v, k):
    return net("ShaderNodeVectorMath", {0: v, "Scale": k.v if isinstance(k, N) else k}, operation="SCALE").outputs["Vector"]


def add(net, *L):
    out = L[0]
    for v in L[1:]:
        out = net.vec("ADD", out, v)
    return out


def blend(net, k, a, b):
    """Passe de a à b, deux vecteurs"""
    return net("ShaderNodeMix", {0: k.v if isinstance(k, N) else k, 4: a, 5: b}, data_type="VECTOR").outputs[1]


def pick(net, test, a, b, kind="FLOAT"):
    """b si test, sinon a"""
    v = lambda q: q.v if isinstance(q, N) else q
    return net("GeometryNodeSwitch", {0: net("FunctionNodeCompare", {0: v(test), 1: .5}, data_type="FLOAT", operation="GREATER_THAN").outputs[0], 1: v(a), 2: v(b)}, input_type=kind).outputs[0]


class Air:
    """Ce qui freine, lu une fois : S(âge) = chemin d'un grain lancé à 1, H(âge) = chemin sous une gravité de 1"""

    def __init__(self, net, I):
        self.k = N(net, I["Frein de l'air"]) * .06
        self.free = self.k.under(.02)
        self.net, self.safe = net, self.k.least(.02)

    def fade(self, a):
        return (a * self.k * -1).op("EXPONENT")

    def run(self, a):
        return N(self.net, pick(self.net, self.free, (1 - (a * self.safe * -1).op("EXPONENT")) / self.safe, a))

    def fall(self, a, S):
        return N(self.net, pick(self.net, self.free, (a - S) / self.safe, a * a * .5))


def turn(net, p, mid, angle):
    """Fait tourner p autour de mid, dans le plan de la compo"""
    x, y = xy(net, net.vec("SUBTRACT", p, mid))
    c, s = angle.cos(), angle.sin()
    z = net("ShaderNodeSeparateXYZ", {0: p}).outputs[2]
    mx, my = xy(net, mid)
    return net.xyz((mx + x * c + y * s).v, (my + y * c - x * s).v, z)


def flat(net):
    """1 si des grains quittent le plan du calque, 0 sinon : dans une compo 2D, la profondeur ne doit pas les faire passer derrière un autre calque"""
    return (num(net, "g_relief") + num(net, "g_prof")).over(1e-4)


def lazy(net, on, geo, other):
    """other si on est au-dessus de zéro : ce qui est éteint n'est pas calculé"""
    test = net("FunctionNodeCompare", {0: on, 1: 0.0}, data_type="FLOAT", operation="NOT_EQUAL").outputs[0]
    return net("GeometryNodeSwitch", {0: test, 1: geo, 2: other}, input_type="GEOMETRY").outputs[0]


def swirl(net, I, p, when, a):
    """Les tourbillons : un champ qui évolue, le même pour deux grains voisins"""
    size = u(net, I, "Taille des tourbillons").least(.01)
    n = net("ShaderNodeTexNoise", {"Vector": scale(net, p, 1 / size), "W": (when * N(net, I["Évolution des tourbillons"]) * .02 + N(net, I["Hasard"]) * 7.3).v, "Scale": 1.0, "Detail": 1.5, "Roughness": .5}, noise_dimensions="4D", normalize=False).outputs["Color"]
    late = N(net, I["Arrivée des tourbillons (secondes)"])
    k = u(net, I, "Force des tourbillons") * a.span(0.0, late.least(.001), True) * 1.6
    return net.vec("MULTIPLY", scale(net, n, k), net.xyz(1.0, 1.0, flat(net).v))


def around(net, I, p):
    """La sphère de force : au-dessus de zéro elle vide sa place, en dessous elle attire vers son centre"""
    s, r = N(net, I["Force de la sphère"]) * .01, u(net, I, "Rayon de la sphère").least(.001)
    x, y = xy(net, p)
    mid = net.xyz(u(net, I, "Sphère X").v, (u(net, I, "Sphère Y") * -1).v, net("ShaderNodeSeparateXYZ", {0: p}).outputs[2])
    d = net.vec("SUBTRACT", p, mid)
    n = N(net, net.vec("LENGTH", d)).least(1e-5)
    e = N(net, pick(net, s.over(0), 1 - s * 3, 1 - s * .96))
    far = r * (n / r).most(1) ** e
    return N(net, n.under(r).v), add(net, mid, scale(net, d, far / n))


def fly(net, I, geo, a):
    """Pose chaque point à l'âge a. Rend la géométrie, avec sa vitesse dans « g_v »"""
    air = Air(net, I)
    move = lambda q, p, how="Position": net("GeometryNodeSetPosition", {0: q, how: p}).outputs[0]
    geo = put(net, geo, "g_age", a)
    a = num(net, "g_age")
    S = air.run(a)
    g = net.xyz(0.0, num(net, "g_g").v, 0.0)
    v0, w = vector(net, "g_v0"), vector(net, "g_w")
    geo = put(net, geo, "g_v", add(net, scale(net, v0, air.fade(a)), scale(net, g, S), w), "FLOAT_VECTOR")
    geo = move(geo, add(net, vector(net, "g_p0"), scale(net, v0, S), scale(net, g, air.fall(a, S)), scale(net, w, a)))
    spin = I["Tourner autour de l'émetteur"]
    geo = lazy(net, spin, geo, move(geo, turn(net, position(net), vector(net, "g_mid"), N(net, spin).rad() * a)))
    geo = lazy(net, I["Force des tourbillons"], geo, move(geo, swirl(net, I, position(net), num(net, "g_tb") + a, a), "Offset"))
    inside, q = around(net, I, position(net))
    return lazy(net, I["Force de la sphère"], geo, move(geo, blend(net, inside, position(net), q)))


def aim(net, I, mode, draw, away, matrix):
    """La direction où part un grain, dans la compo, longueur 1"""
    lift = num(net, "g_relief") * .01 * draw(-math.pi / 2, math.pi / 2)
    if mode == 0:
        t = num(net, "g_angle").rad() + num(net, "g_cone").rad() * draw(-.5, .5)
        d = net("FunctionNodeTransformDirection", {"Direction": net.xyz(t.sin().v, t.cos().v), "Transform": matrix}).outputs[0]
    else:
        t = draw(-math.pi, math.pi)
        d = net.xyz(t.sin().v, t.cos().v)
        if mode > 1:                                    # né pile au centre, un grain n'a pas de dehors : il part au hasard
            d = blend(net, N(net, net.vec("LENGTH", away)).over(1e-4), d, scale(net, away, 1.0 if mode == 2 else -1.0))
    d = net.vec("NORMALIZE", d)
    return add(net, scale(net, d, lift.cos()), net.xyz(0.0, 0.0, lift.sin().v))
