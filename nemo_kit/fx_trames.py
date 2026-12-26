"""Trames arrivées avec la 0.8.5 : points d'imprimerie, pixels tramés, image en caractères, écran cathodique."""
from . import fx_plus
from .fx_palette import shown
from .fx_plus import N, dist, lum, rgb, seen, times, turned
from .fx_remue import clock, rand, turning

INKS = (((0, .42, .82, 1), 15), ((.82, .01, .22, 1), 75), ((1, .78, .01, 1), 0), ((.012, .012, .016, 1), 45))      # cyan, magenta, jaune, noir, et l'angle de chacun


# ---------------------------------------------------------------- impression
def dot(net, k, x, y, size, turn, shape):
    """Un point d'encre par case, d'autant plus gros que k est grand → 1 dans l'encre"""
    X, Y = turned(x, y, -turn)
    a, b = abs((X / size).fract() - .5), abs((Y / size).fract() - .5)
    k = k.least(0).most(1)
    if shape == 0:                                      # l'aire du rond suit l'encre ; vers le noir, les ronds se touchent et bouchent les coins
        d, r = dist(a, b), (k / 3.14159).root() + k ** 8 * .16
    elif shape == 1:
        d, r = b, k * .5
    else:
        d, r = a.least(b), k.root() * .5
    return (1 - ((d - r) * size).span(-.5, .5)) * (k * 40).most(1).least((k - .999).over(0))


def trame(net, src, v, col, x, y, opt):
    size, turn, shape = v("taille").least(1), v("angle"), opt.get("forme", 0)
    punch = lambda k: (k - .5) * (1 + v("contraste") * .01) + .5
    paper = col("papier")
    if opt.get("encres") == 2:
        c = [1 - q for q in rgb(net, shown(net, src))]
        black = c[0].most(c[1]).most(c[2]).least(0)
        out = paper
        for n, (ink, angle) in enumerate(INKS):
            k = black ** 2.2 if n == 3 else (c[n] - black * .35) / (1 - black * .35)
            out = net.vec("MULTIPLY", out, net.mix(dot(net, punch(k), x, y, size, (turn + angle - 45).rad(), shape).v, (1, 1, 1, 1), ink))
    else:
        own = opt.get("encres") == 1
        k = 1 - lum(net, src).most(1) * (.8 if own else 1)
        out = net.mix(dot(net, punch(k), x, y, size, turn.rad(), shape).v, paper, src if own else col("encre"))
    return net.mix((v("melange") * .01).v, out, src)


# ---------------------------------------------------------------- pixels
def middle(x, size):
    return ((x / size).floor() + .5) * size


def tramage_at(net, v, x, y, w, h):
    s = v("taille").least(1)
    return middle(x, s), middle(y, s), None


def bayer(x, y):
    """Le seuil de chaque pixel dans un carreau de 8 sur 8, de 0 à 1 : ses 64 valeurs sont réparties au mieux"""
    out, share = 0, 1.0
    for _n in range(3):
        out = (x * .5 + y % 2.0 * .75).fract() * share + out
        x, y, share = (x * .5).floor(), (y * .5).floor(), share * .25
    return out


def tramage(net, src, v, col, x, y, opt):
    s, steps = v("taille").least(1), v("niveaux").round().least(2) - 1
    b = bayer((x / s).floor(), (y / s).floor())
    cut = lambda k: ((k + v("lum") * .01).least(0).most(1) * steps + b * .98 + .005).floor() / steps
    if opt.get("encres") == 1:
        out = seen(net, net.xyz(*(cut(q).v for q in rgb(net, shown(net, src)))), True)
    else:
        out = net.mix(cut(lum(net, src)).v, col("sombre"), col("clair"))
    return net.mix((v("melange") * .01).v, out, src)


# ---------------------------------------------------------------- caractères
# dessinés ici, sur 5 colonnes et 7 rangées, du plus vide au plus plein ; « # » : un point allumé
SIGNS = ("|".join(["....."] * 7), ".....|.....|.....|.....|.....|.##..|.##..", ".....|.##..|.##..|.....|.##..|.##..|.....", ".....|.....|.....|#####|.....|.....|.....", ".....|..#..|..#..|#####|..#..|..#..|.....",
         ".....|.....|#####|.....|#####|.....|.....", "..#..|#.#.#|.###.|#####|.###.|#.#.#|..#..", ".#.#.|.#.#.|#####|.#.#.|#####|.#.#.|.#.#.", "##..#|##.#.|.##..|.####|.##.#|#.###|#..##", ".###.|#...#|#.###|#.#.#|#.###|#....|.####")
DIGITS = ("|".join(["....."] * 7), "..#..|.##..|..#..|..#..|..#..|..#..|.###.", "#####|....#|...#.|..#..|.#...|.#...|.#...", ".###.|#...#|....#|..##.|.#...|#....|#####", "...#.|..##.|.#.#.|#..#.|#####|...#.|...#.",
          "#####|#....|####.|....#|....#|#...#|.###.", ".###.|#...#|#...#|.####|....#|...#.|.##..", ".###.|#....|#....|####.|#...#|#...#|.###.", ".###.|#...#|#...#|.###.|#...#|#...#|.###.", ".###.|#...#|#..##|#.#.#|##..#|#...#|.###.")
PARTS = ((0, 3), (3, 5), (5, 7))                        # un nombre par groupe de rangées : assez petit pour rester exact dans les nœuds


def number(sign, first, last):
    return sum(1 << (r - first) * 5 + c for r in range(first, last) for c in range(5) if sign.split("|")[r][c] == "#")


def ascii_at(net, v, x, y, w, h):
    s = v("taille").least(4)
    return middle(x, s * .75), middle(y, s), None


def letters(net, src, v, col, x, y, opt):
    s, signs = v("taille").least(4), DIGITS if opt.get("jeu") == 1 else SIGNS
    k = lum(net, src).most(1)
    k = 1 - k if opt.get("inverse") == 1 else k
    which = (k * (len(signs) - .001)).floor()
    on = [(1 - abs(which - n)).least(0) for n in range(len(signs))]
    c, r = ((x / (s * .75)).fract() * 6).floor(), ((y / s).fract() * 8).floor()      # une colonne et une rangée vides entre deux caractères
    lit = N(net, 0.0)
    for first, last in PARTS:
        n = sum((q * number(g, first, last) for q, g in zip(on, signs) if "#" in g), N(net, 0.0))
        bit = N(net, 2.0) ** ((r - first) * 5 + c).least(0).most(14)
        lit = lit + ((n + .01) / bit.round()).floor() % 2 * r.over(first - .5) * r.under(last - .5)
    lit = lit * c.under(4.5)
    return net.mix((v("melange") * .01).v, net.mix(lit.v, col("fond"), col("couleur") if opt.get("encres") == 1 else src), src)


# ---------------------------------------------------------------- écran
def crt(net, src, v, col, x, y, _opt):
    gap = v("ligne").least(2)
    beam = (.5 - (y / gap * fx_plus.TAU).cos() * .5) ** 1.3      # le faisceau : clair au milieu de sa ligne
    k = 1 - (1 - beam) * v("force") * .01
    roll = 1 - abs((y / 900 - turning(net, v, .25)).fract() - .5).span(0, .22, True)
    flick = rand(net, (clock(net) * v("vitesse") * .3 + v("evolution") / 15 + .001).floor(), 2.9)[0] - .5
    k = k * (1 + roll * v("bande") * .008) * (1 + flick * v("scintille") * .01) * v("gain") * .01
    cell = (x / (gap / 3)).floor() % 3.0                # trois bandes, rouge, verte, bleue
    own = [1 - abs(cell - j).most(1) * v("masque") * .01 for j in range(3)]
    return net.vec("MULTIPLY", times(net, src, k), net.xyz(*(q.v for q in own)))


fx_plus.SOURCES.update(tramage=tramage_at, ascii=ascii_at)
fx_plus.LIGHTS.update(trame=trame, tramage=tramage, ascii=letters, crt=crt)
