"""Un studio de photo réduit à une formule : ce que renvoie une surface polie selon où elle penche. Le métal liquide, la boule, la loupe et le verre s'y reflètent."""
from .fx_plus import dist


def pave(x, y, a, b, r):
    """Distance au bord d'un rectangle arrondi : négative dedans"""
    p, q = abs(x) - (a - r), abs(y) - (b - r)
    return dist(p.least(0), q.least(0)) + p.least(q).most(0) - r


def renvoi(nx, ny):
    """Une surface qui penche de (nx, ny), vue de face → où part le regard une fois renvoyé, et combien elle nous fait face"""
    z = 1 / (nx * nx + ny * ny + 1).root()
    k = z * z * 2
    return nx * k, ny * k, z


def rasant(z, base=.04):
    """Vue de biais, toute surface polie devient un miroir"""
    return (1 - z).least(0).most(1) ** 5 * (1 - base) + base


def boites(X, Y, w):
    """Deux boîtes à lumière : une grande en haut à gauche, un long tube à droite"""
    grande = 1 - pave(X + .42 + Y * .16, Y + .5 - X * .12, .3, .17, .05).span(w * -.5, w)
    tube = 1 - pave(X - .74, Y + .12 + X * .1, .045, .46, .045).span(w * -.5, w)
    return grande, tube


def studio(X, Y, doux):
    """La lumière qui vient de cette direction : un fond clair en haut, un horizon net, un sol sombre qui s'éclaire près de nous"""
    up, w = Y * -1, doux * .3 + .02
    ciel = 1.05 - up.span(.02, .46, True) * .84 + up.span(.55, 1, True) * .5
    sol = .012 + Y.span(.12, .95, True) * .42
    grande, tube = boites(X, Y, w * 1.6)
    return sol + (ciel - sol) * up.span(w * -1, w, True) + grande * 1.3 + tube * .8


def fenetre(X, Y, doux=.03):
    """Une fenêtre à quatre carreaux, vue dans un verre bombé"""
    vitre = 1 - pave(X, Y, .3, .36, .03).span(-doux, doux)
    croix = abs(X).most(abs(Y + .05)).span(.012, .012 + doux * 1.4)
    return vitre * croix * (.62 + (Y * -1).span(-.4, .4) * .38)
