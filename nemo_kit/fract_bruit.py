"""Le bruit fractal complet : des couches de bruit de plus en plus fines, chacune tournée, décalée et pliée comme on veut"""
import math
from . import fx_plus
from .fx_plus import N, TAU, dist, seen, times, turned
from .fract_noeuds import pose, lit, range_, tours

DOUX, TURBULENT, CRETES, BILLES, NUAGES, MARBRE, FILS, ROCHE, TERRASSES, CELLULES = range(10)
COUCHES = 10


def fin(net, x, y, z, w, detail=0.0):
    """Un bruit, de 0 à 1 et de moyenne un demi"""
    n = net("ShaderNodeTexNoise", {"Vector": pose(net, x, y, z), "W": w.v if isinstance(w, N) else float(w), "Scale": 1.0, "Detail": detail, "Roughness": .5}, noise_dimensions="4D")
    return N(net, n.outputs[0])


def points(net, x, y, z, w, bord=False):
    """La distance au point le plus proche, ou au bord de sa case"""
    n = net("ShaderNodeTexVoronoi", {"Vector": pose(net, x, y, z), "W": w.v, "Scale": 1.0}, voronoi_dimensions="4D", feature="DISTANCE_TO_EDGE" if bord else "F1")
    return N(net, n.outputs["Distance"])


def couche(F, x, y, z, w):
    """Une seule épaisseur de ce type de bruit, de 0 à 1"""
    net, g, k = F.net, F.opt["genre"], F.v("force") * .01
    if g in (BILLES, ROCHE, CELLULES):
        d = points(net, x, y, z, w, g == CELLULES)
        return 1 - d if g == BILLES else (d * k).most(1) if g == ROCHE else (d * 3 * k).most(1)
    n = fin(net, x, y, z, w)
    if g == TURBULENT:
        return .5 + (abs(n - .5) * 3.4 - .5) * k
    if g in (CRETES, FILS):
        r = 1 - (abs(n - .5) * (4 if g == CRETES else 9)).most(1)
        return r ** (1 + k)
    return n


def champ(F, x, y):
    """La hauteur du bruit en ce point, de 0 à 1 à peu près"""
    net, v, g = F.net, F.v, F.opt["genre"]
    t, tours_ = v("evolution") / 360, F.tour("vitesse", .25)
    long = v("boucle")                                  # une boucle parfaite : le temps fait un rond, et revient d'où il est parti
    a = F.heure / long.least(.01) * TAU
    on, r = long.over(.01), v("vitesse") * .0025 * long / TAU
    z = (t + tours_) * (1 - on) + on * (a.cos() * r + t)
    w = v("graine") * 7.31 + on * a.sin() * r
    if g in (NUAGES, MARBRE):                           # un premier bruit pousse le second
        k = v("force") * .01 * (.9 if g == NUAGES else 1.5)
        dx, dy = fin(net, x, y, z, w + 11.3, 2.0) - .5, fin(net, x, y, z, w + 27.9, 2.0) - .5
        x, y = x + dx * k * 2, y + dy * k * 2
        dx, dy = fin(net, x * 1.7, y * 1.7, z, w + 41.7, 1.0) - .5, fin(net, x * 1.7, y * 1.7, z, w + 63.1, 1.0) - .5
        x, y = x + dx * k, y + dy * k

    def step(rang, s):
        p, q = lit(net, s["P"]), lit(net, s["S"])
        k = (v("etapes") - rang).least(0).most(1) * q[2]
        h = couche(F, p[0], p[1], z + rang * 3.7, w)
        X, Y = turned(p[0] + v("sx") * .01, p[1] + v("sy") * .01, v("srot").rad())
        small = (v("staille") * .01).least(.05)
        return {"P": pose(net, X / small, Y / small, 0), "S": pose(net, q[0] + h * k, q[1] + k, q[2] * v("sforce") * .01)}
    s = lit(net, tours(net, COUCHES, {"P": ("VECTOR", pose(net, x, y, 0)), "S": ("VECTOR", pose(net, 0, 0, 1))}, step)["S"])
    h = s[0] / s[1].least(1e-4)
    if g == MARBRE:
        h = (h * 26 * (.4 + v("force") * .006)).sin() * .5 + .5
    if g == TERRASSES:
        n = 7.0
        h = ((h - .5) * 1.6 + .5) * n
        h = (h.floor() + h.fract().span(.5 - .5 / (1 + v("force") * .03).least(1), 1, True)) / n
    return h


CENTRES = {DOUX: (.5, 2.3), TURBULENT: (.32, 1.9), CRETES: (.42, 1.5), BILLES: (.5, 1.5), NUAGES: (.5, 2.6), MARBRE: (.5, 1.0), FILS: (.2, 1.9), ROCHE: (.5, 1.7), TERRASSES: (.5, 1.5), CELLULES: (.3, 1.7)}


def melange(F, c):
    """Le bruit posé sur le calque. Ajouter, multiplier… se comptent sur les couleurs telles qu'on les voit"""
    net, m, src = F.net, F.opt["melange"], F.L.src
    if m in (0, 6):
        return c
    a, b = seen(net, net.vec("MAXIMUM", src, (0, 0, 0))), seen(net, c)
    sorte = {1: "ADD", 2: "MULTIPLY", 3: "SCREEN", 4: "OVERLAY", 5: "SOFT_LIGHT"}[m]
    return seen(net, net.vec("MAXIMUM", net.mix(1.0, a, b, sorte), (0, 0, 0)), True)


def bruit(F):
    net, v, o = F.net, F.v, F.opt
    t, s = F.heure, v("taille").least(1)
    x, y = turned(F.L.x - v("x") - t * v("defile"), F.L.y - v("y") - t * v("monte"), -v("rot").rad())
    if o["blocs"]:
        x, y = ((x / (s * .06)).floor() + .5) * s * .06, ((y / (s * .06)).floor() + .5) * s * .06
    h = champ(F, x / (s * (v("l") * .01).least(.01)), y / (s * (v("h") * .01).least(.01)))
    mid, gain = CENTRES[o["genre"]]
    h = (h - mid) * gain * v("con") * .01 + .5 + v("lum") * .01
    h = 1 - h if o["inverse"] else h
    h = (h.least(0).most(1), h.op("PINGPONG", 1.0), h.fract())[o["sortie"]]
    if o["melange"] == 6:
        return F.sortie(F.L.src, h)
    c = F.palette_ouverte(h)
    return F.sortie(melange(F, c))


range_("bruit", bruit)
