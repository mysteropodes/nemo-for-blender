"""Pluie sur la vitre : l'eau elle-même. Des formules seules ; les surfaces qui la reçoivent sont dans fx_pluie.py.
Les longueurs sont en pixels, y vers le bas. Une goutte est une petite loupe : elle montre à l'envers ce qui est derrière elle.
Ce qui la tire suit l'inclinaison de la vitre et le vent : sur une vitre droite, des perles et de longues coulures ; sur un pare-brise couché, de l'eau étalée qui remonte dès qu'on roule."""
import math
from .fx_papier import noise
from .fx_plus import TAU, N, dist, rgb
from .fx_remue import rand, turning
from .net_boucle import a_part

PERLES = ((.85, 2.3, .10, .45), (2.1, 5.9, .07, -.7), (4.4, 9.7, .05, .2))       # trois tailles de gouttes posées : la case (en tailles de goutte), le hasard, combien de vies par seconde, de combien la grille est tournée
COULURES = ((4.6, 3.7, .16, .085), (9.5, 8.1, .13, .13))            # deux largeurs de coulures : la case, le hasard, la grosseur dans sa case, la vitesse
POUVOIR = 120.0                                         # de combien une goutte va lire plus loin, à 100 %


def bruit(net, x, y, size, z, detail=0.0, rough=.5):
    """Deux bruits autour de zéro"""
    a, b, _c = rgb(net, noise(net, x, y, size, z, detail, rough)["Color"])
    return a - .5, b - .5


class Eau:
    """Ce qu'il y a sur la vitre en un point. Les gouttes ne font d'abord que se recouvrir ; loupe() calcule à la fin, une seule fois, ce que montre celle du dessus"""

    def __init__(self, net):
        zero = N(net, 0.0)
        self.net, self.mouille, self.a, self.l, self.k = net, zero, zero, zero, zero      # 1 dans l'eau ; la place dans la goutte, de -1 à 1, en travers et le long de la pente ; sa force
        self.dx = self.dy = self.eclat = self.lave = self.lame = zero
        self.ombre = N(net, 1.0)

    def pose(self, m, a, l, k):
        """Une goutte recouvre ce qui est dessous. m : 1 dans la goutte"""
        rest = 1 - m
        self.a, self.l, self.k = self.a * rest + a * m, self.l * rest + l * m, self.k * rest + m * k
        self.mouille = self.mouille * rest + m

    def loupe(self, g):
        """La goutte montre à l'envers ce qui est derrière. Le ciel est en haut : elle est claire en bas, sombre en haut, avec un éclat"""
        m = self.mouille
        some = m.least(.01)
        nx, ny = g.retour(self.a / some, self.l / some)
        d2 = (nx * nx + ny * ny).most(1)
        k = (.3 + d2 * .7) * g.force * self.k * -1      # self.k porte déjà m : au bord, la goutte se fond
        shade = (1 + (ny * (.35 + d2 * .75) - d2 * d2 * .3) * g.reflet * 1.3).least(.04)
        rest = 1 - m
        self.dx, self.dy = self.dx * rest + nx * k, self.dy * rest + ny * k
        self.ombre = self.ombre * rest + shade * m
        self.eclat = (1 - dist(nx + .3, ny + .42).span(.1, .3, True)) * g.reflet * m


class Vitre:
    """La vitre, et ce qui tire l'eau. x, y : le point de l'image ; w, h : sa taille"""

    def __init__(self, net, v, x, y, w, h):
        self.net, self.v, self.w, self.h = net, v, w, h
        t, f = v("biais").rad(), w * 1.1                # la vitre tourne autour de la verticale : on retrouve le point qu'on voit
        c, s = t.cos(), t.sin()
        self.x = x * f / (c * f - x * s).least(f * .12)
        self.y = y * (1 + self.x * s / f)
        lean = v("incline").rad()
        self.debout, self.couche = lean.sin(), lean.cos()
        gx, gy = v("vent") * .01, self.debout - v("face") * .01 + .002
        self.tire = dist(gx, gy).least(.002)            # rien ne tire l'eau sur une vitre à plat, sans vent
        self.ux, self.uy = gx / self.tire, gy / self.tire
        self.tire = self.tire.most(2)
        self.a, self.l = self.travers(self.x, self.y)
        self.t, self.s = turning(net, v), v("taille").least(2)
        self.z, self.n = v("graine") * 3.17, (v("graine") + .5).floor() * 101      # n : un entier. Un tirage au sort sur un nombre à virgule change d'une carte graphique à l'autre
        self.force = v("refraction") * .01 * POUVOIR * (.45 + self.debout * .55)      # couchée, l'eau s'aplatit : elle déforme moins
        self.reflet = v("reflets") * .01

    def travers(self, x, y):
        """→ en travers de la pente, le long de la pente"""
        return x * self.uy - y * self.ux, x * self.ux + y * self.uy

    def retour(self, a, l):
        return a * self.uy + l * self.ux, l * self.uy - a * self.ux


def essuie(g):
    """L'essuie-glace va et vient, puis attend → secondes depuis son dernier passage ici, et la place de sa lame"""
    net, v = g.net, g.v
    many = v("essuie")
    turn, trip = 60 / many.least(.5), 1.5                # secondes d'un départ à l'autre, et d'un aller-retour
    trip = turn.most(trip)
    now = (g.t / turn).fract() * turn
    X, Y = g.x, g.y - g.h * .62                         # l'axe, sous l'image
    r = dist(X, Y).least(1)
    at = (X.op("ARCTAN2", -Y) / 2.9 + .5)               # 0 d'un côté de l'éventail, 1 de l'autre
    when = (1 - at.least(0).most(1) * 2).op("ARCCOSINE") / TAU * trip      # elle ralentit au bout de sa course
    since = ((now - when) / turn).fract().most(((now - trip + when) / turn).fract()) * turn
    inside = at.over(0) * at.under(1) * r.under(g.h * 1.18) * r.over(g.h * .16) * many.over(.01)
    here = (1 - (now.most(trip) / trip * TAU).cos()) * .5
    off = abs((at - here) * 2.9 * r)
    wide = g.h * .011
    blade = (1 - off.span(0, wide * 2.4, True)) * (1 - r.span(g.h * 1.15, g.h * 1.19)) * many.over(.01)
    return since * inside + (1 - inside) * 999, blade


def perles(g, cell, seed, rate, turn, dry, since):
    """Des gouttes posées, une par case. Elle tombe d'un coup, grossit un peu, puis sèche ; une autre tombe ailleurs dans la case. dry : ce qui vient d'être balayé par une coulure → la goutte à poser"""
    net, v = g.net, g.v
    size, tirage = g.s * cell, round(seed * 10)
    c, s = math.cos(turn), math.sin(turn)               # chaque grille penche à sa façon : aucune rangée ne se devine
    p, q = (g.x * c - g.y * s) / size + seed, (g.x * s + g.y * c) / size + seed * 1.7
    ci, cj = p.floor(), q.floor()
    first, second, luck = rand(net, ci, cj, g.n + tirage)
    life = g.t * rate * (.5 + second) + first
    born, age = life.floor(), life.fract()
    a, b, c = rand(net, ci + born * 173, cj, g.n + tirage + 44)
    n1, n2 = bruit(net, g.x, g.y, size * .3, g.z + seed)
    r = (.09 + c * c * .16) * age.span(0, .012) * (.86 + age.most(.4) * .35) * (1 - age.span(.93, 1))
    r = r * luck.under(v("quantite") * .0125) * (1 + g.couche * .25) * (since - a * 7).span(.1, .5) * (1 - dry)
    some = r.least(.004)
    x, y = p - ci - .5 - (a - .5) * .5, q - cj - .5 - (b - .5) * .5
    A, l = g.travers(x * math.cos(turn) + y * math.sin(turn) + n1 * some * 1.1, y * math.cos(turn) - x * math.sin(turn) + n2 * some * 1.1)
    A, l = A / some, l / some
    A = A * (1.12 - (l * .3).most(.4).least(-.4) * g.tire.most(1))      # l'eau s'amasse en bas de la goutte
    l = l / (1 + g.tire * .28)
    d = dist(A, l)
    edge = .9 / (some * size)
    m = (1 - d.span(1 - edge, 1 + edge)) * (r * size).span(.5, 1.2)
    return m, A, l


def coulures(g, cell, seed, big, rate, since):
    """Des gouttes qui descendent, une par colonne : elles s'arrêtent, repartent, et laissent un filet qui se défait en perles → les gouttes à poser, et ce qu'elles ont nettoyé"""
    net, v = g.net, g.v
    W, tirage = g.s * cell, round(seed * 10)
    col = (g.a / W + seed * .37).floor()
    r1, r2, r3 = rand(net, col, tirage, g.n + 22)
    run = W * (6 + r1 * 7)                              # d'une goutte à la suivante, le long de la pente
    k = g.t * rate * (.5 + r2) * g.tire.most(1.6) * 1.6 + r1 * 7.7
    k = k + (k * TAU * 3 + r2 * 9).sin() * .043         # elle s'arrête, puis repart
    lane = g.l / run
    back = (k - lane).fract()                           # 0 à la goutte, 1 au bout de sa traîne
    far = back * run
    w1, w2 = bruit(net, g.l, col * 71.3 * W, W * 1.9, g.z + seed, 2.0, .55)
    mid = ((w1 * 1.1 + (r3 - .5) * .35) * W).most(W * .33).least(W * -.33)      # le filet suit toujours le même chemin
    x = (g.a / W + seed * .37 - col - .5) * W - mid
    on = ((r3 * 5.77).fract() ).under(v("coulures") * .01) * since.span(1.2, 2.6) * g.tire.span(.03, .2)
    R = W * big * (.62 + r2 * .6)
    late = (1 - back)
    wide = R * .62 * late * (.75 + w2 * 1.2).least(.2)
    # le filet : un trait d'eau, plein derrière la goutte, qui s'amincit et se coupe
    thin = far.span(R * .8, R * 1.6) * (late * 1.5 - .62 + w2).span(0, .16) * on
    line = (1 - abs(x).span(wide - .8, wide + .8)) * thin * wide.span(.4, 1)
    p = (x / wide.least(.5)).least(-1).most(1)
    # les perles qu'il laisse, de plus en plus petites
    step = R * 1.9
    row = (g.l / step).floor()
    a, b, c = rand(net, row, col, g.n + tirage + 66)
    r = (R * (.16 + c * .42) * (late * 1.3).most(1) ** .5 * b.under(.72) * on * far.span(R * 2, R * 3)).least(.05)
    X, Y = x - (a - .5) * R * .7, g.l - (row + .5) * step - (b - .36) * step * .5
    d = dist(X, Y / 1.2) / r
    edge = .9 / r
    left = (1 - d.span(1 - edge, 1 + edge)) * r.span(.6, 1.3), X / r, Y / (r * 1.2)
    # la goutte
    Y = (R * 1.45 - far) / 1.45
    X = x * (1.05 - (Y / R).least(-1).most(1) * .28)    # plus étroite en haut
    d = dist(X, Y) / R
    edge = .9 / R
    clean = (1 - abs(x).span(R * .55, R * 1.25, True)) * on * far.span(R * .3, R * 1.4) * late
    return [(line, p, N(net, 0.0)), left, ((1 - d.span(1 - edge, 1 + edge)) * on, X / R, Y / R)], clean


def nappe(g, eau, since):
    """L'eau étalée : elle ondule et glisse, l'image flotte derrière. Après la lame, un film fin qui se referme"""
    net, v = g.net, g.v
    much = v("nappe") * .01 * (.35 + g.couche * .9)
    go = g.t * g.s * g.tire * 3.2
    a1, a2 = bruit(net, g.a, (g.l - go) * .34, g.s * 1.7, g.z + g.t * .11 + 20.0, 1.0, .45)
    b1, b2 = bruit(net, g.a, (g.l - go * 1.7) * .22, g.s * 4.6, g.z + g.t * .07 + 31.0)
    where = (N(net, noise(net, g.a, (g.l - go * .5) * .4, g.s * 13, g.z + g.t * .05 + 44.0, 1.0)["Fac"])).span(.38, .62, True)
    thick = much * (.25 + where * .75) * since.span(.05, 2.5) + (1 - since.span(0, .9)) * .35 * much.most(1)
    a, l = (a1 + b1 * 1.3) * thick * g.s * 4.2, (a2 + b2 * 1.3) * thick * g.s * 3
    eau.dx, eau.dy = g.retour(a, l)
    k = g.v("refraction") * .01
    eau.dx, eau.dy = eau.dx * k, eau.dy * k
    eau.ombre = 1 + (a2 + b2 * .5) * thick.most(1.5) * g.reflet * .8


def plat(drops, clean):
    """Les trois gouttes d'une coulure et ce qu'elle a nettoyé, en une seule suite de nombres"""
    return [n for q in drops for n in q] + [clean]


def couvre(g):
    """Toute l'eau de la vitre"""
    net = g.net
    eau = Eau(net)
    since, eau.lame = essuie(g)
    nappe(g, eau, since)
    drops = []
    for c in COULURES:
        *some, clean = a_part(net, lambda c=c: plat(*coulures(g, *c, since)))
        drops += [(*some[i:i + 3], k) for i, k in ((0, .5), (3, .6), (6, 1.0))]
        eau.lave = eau.lave.least(clean)
    dry = eau.lave.span(.12, .3)                        # elles emportent les gouttes posées sur leur chemin
    for c in PERLES:
        eau.pose(*a_part(net, lambda c=c: perles(g, *c, dry, since)), .55 + .1 * c[0])
    for q in drops:
        eau.pose(*q)
    eau.loupe(g)
    return eau


def buee(g, eau):
    """Combien de buée ici, de 0 à 1 : par nappes, essuyée d'un revers de main par endroits, ouverte là où l'eau a coulé"""
    net, v = g.net, g.v
    b = v("buee") * .01
    cloud = N(net, noise(net, g.x, g.y, g.h * .42, g.z + 60.0 + g.t * .012, 3.0, .55)["Fac"])
    fog = (cloud + b * 1.25 - 1).span(-.28, .3, True) * b.most(1).span(0, .15)
    hand = N(net, 0.0)
    for px, py, reach, seed in ((.34, .62, .5, 1.7), (-.3, .5, .42, 7.9)):      # deux gestes en arc : des sillons fins autour de l'épaule
        X, Y = g.x - g.w * px, g.y - g.h * py
        r, turn = dist(X, Y), X.op("ARCTAN2", -Y)
        wave = N(net, noise(net, turn, turn * 0, .55, g.z + seed)["Fac"]) - .5
        r2 = r + wave * g.h * .07
        band = 1 - abs(r2 - g.h * reach).span(g.h * .1, g.h * .21, True)
        band = band * (1 - abs(turn).span(.75, 1.25, True))
        fine = N(net, noise(net, r2, turn * g.h * .02, g.h * .0065, g.z + seed, 2.0, .6)["Fac"]).span(.42, .58)
        hand = hand.least(band * (.25 + fine * .75))
    fog = fog * (1 - hand * v("traces") * .01)
    grain = N(net, noise(net, g.x, g.y, 2.6, g.z + 70.0)["Fac"]) - .5      # de près, de toutes petites gouttes
    return (fog * (1 + grain * .3) * (1 - eau.lave.span(0, .5) * .92) * (1 - eau.mouille)).least(0).most(1)
