"""Partir en poussière, arrivé avec la 0.9 : le bord s'effrite grain par grain, le vent emporte des grains ronds de toutes tailles, et une brume de la même couleur les suit"""
from . import fx_plus
from .fx_lecture import flat, range_
from .fx_papier import noise
from .fx_plus import N, dist, times
from .fx_remue import rand
from .fx_verre import over

ETAPES = 14


def poussiere(L):
    net, v = L.net, L.v
    t = v("angle").rad()
    nx, ny = t.sin(), t.cos() * -1
    s, far, tear, seed = v("taille").least(1), v("distance").least(1), v("dechire"), v("graine") * 2.9
    half = (abs(nx) * L.w + abs(ny) * L.h) * .5
    front = v("fin") * .01 * (half * 2 + far * 1.5 + tear) - half - tear * .5       # il traverse, puis les derniers grains s'éteignent

    def reste(X, Y):
        """Combien de pixels il reste avant que le front n'arrive ici"""
        return X * nx + Y * ny + (N(net, noise(net, X, Y, 60.0, seed, 4.0, .62)["Fac"]) - .5) * tear * 1.7 - front
    fuzz = N(net, noise(net, L.x, L.y, s * .5, seed + 5.5, 1.0)["Fac"]) - .5
    crumb = rand(net, (L.x / s * 1.7 + fuzz * 2.6).floor(), (L.y / s * 1.7 - fuzz * 2.2).floor(), seed)[0] ** 3
    keep = (reste(L.x, L.y) + fuzz * (tear * .4).most(50) - crumb * tear * .55).span(-.8, .8)
    c, a = times(net, L.src, L.a * keep), L.a * keep
    c, a = brume(L, reste, nx, ny, far, c, a)
    haze, whole = c, a

    def etape(k, suite):
        turn, f = k * 2.4, k / ETAPES
        size = s * ((k * .618034 + .93).fract() + .55) * (1.35 - f * .35)      # des gros, des fins, mêlés
        co, si = turn.cos(), turn.sin()
        px, py = L.x * co - L.y * si + k * 37.3, L.x * si + L.y * co + k * 53.9         # une grille par étape, chacune tournée : aucun alignement ne se voit
        gx, gy = (px / size).floor(), (py / size).floor()
        p, q, r = rand(net, gx, gy, k * 3.7 + 1.1)
        m, n, o = rand(net, gx, gy, k * 5.1 + 7.9)
        ax, ay = (gx + .2 + m * .6) * size - k * 37.3, (gy + .2 + n * .6) * size - k * 53.9
        cx, cy = ax * co + ay * si, ay * co - ax * si
        go = (k + p) / ETAPES
        go = go * (.45 + go * .55)                      # le vent les prend peu à peu
        w, u, _z = fx_plus.rgb(net, noise(net, cx, cy, 90.0, seed + go * 1.4, 3.0, .6)["Color"])
        side, along = (w - .5) * v("remous") * go * 3.2, far * go * (.8 + u * .4)
        X, Y = cx + along * nx - side * ny, cy + along * ny + side * nx                 # d'où vient ce grain
        age = reste(X, Y) * -1                          # depuis combien de pixels le front est passé sur lui
        on = (1 - abs(age - far * 1.5 * go).span(far * .05, far * (.1 + go * .12), True)) * age.over(0) * q.over(go * .6)
        ray = size * (.1 + r * r * .34) * (1 - go * .35) + fuzz * size * .32
        dx, dy = L.x - cx, L.y - cy
        run, across = dx * nx + dy * ny, dy * nx - dx * ny
        spot = 1 - dist(run / (1 + go * o * 1.6), across).span(ray - .55, ray + .55)     # il file : un peu étiré dans le sens du vent
        g, w = L.at(X, Y)
        lit = .72 + o * .62                             # chacun prend la lumière à sa façon
        on = on * spot * (1 - go * .55)
        c, a = over(L, suite["C"], suite["A"], times(net, g, on * lit), w * on)
        return {"C": c, "A": a}
    suite = L.sums({"C": "VECTOR", "A": "FLOAT"}, etape, ETAPES)
    c, a = over(L, haze, whole, suite["C"], suite["A"])
    return flat(net, c, a), a


def brume(L, reste, nx, ny, far, c, a):
    """La poussière trop fine pour se voir grain à grain"""
    net, seed = L.net, L.v("graine")
    for go in (.12, .3):
        w = N(net, noise(net, L.x, L.y, 120.0, seed + go * 5, 5.0, .65)["Fac"])
        q = (w - .5) * L.v("remous") * go * 3
        X, Y = L.x + far * go * nx - q * ny, L.y + far * go * ny + q * nx
        age = reste(X, Y) * -1
        on = (1 - abs(age - far * go * 1.5).span(0, far * .34, True)) * age.over(0) * w.span(.38, .72, True) * (.34 - go * .5)
        g, b = L.at(X, Y)
        c, a = over(L, c, a, times(net, g, on), b * on)
    return c, a


range_("poussiere", poussiere, decoupe=True)
