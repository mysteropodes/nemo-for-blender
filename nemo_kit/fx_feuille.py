"""La matière d'une feuille de papier, arrivée avec la 0.9 : un grain très fin éclairé de côté, des nuages plus denses, quelques fibres. Sert au papier découpé et au dos de la page qui tourne."""
from .fx_papier import noise
from .fx_plus import N


def grain(net, x, y, z=0.0):
    """→ relief autour de 0 : environ ± 0,1"""
    one = lambda d: N(net, noise(net, x + d, y - d, 3.0, z, 4.0, .72)["Fac"])
    fin = (one(0) - one(.9)) * .62
    nuage = (N(net, noise(net, x, y, 85.0, z + 4.4, 3.0, .6)["Fac"]) - .5) * .16
    return fin + nuage + fibres(net, x, y, z) * .055


def fibres(net, x, y, z):
    """De fins poils courbes, les uns clairs, les autres sombres : là où un bruit lent passe par zéro, et seulement par endroits"""
    q = N(net, noise(net, x, y, 34.0, z + 8.1, 1.0)["Fac"])
    ou = N(net, noise(net, x, y, 19.0, z + 2.9, 0.0)["Fac"])
    un, deux = (1 - abs(q - m).span(.004, .013) for m in (.44, .57))
    return un * ou.span(.53, .6) - deux * ou.span(.47, .4)


def dechirure(net, x, y, z):
    """De combien la main et les fibres s'écartent du bord : de larges écarts, des dents, puis un duvet → (écart de -1 à 1 environ, duvet)"""
    a, b, c = (N(net, noise(net, x, y, s, z + k, d, .6)["Fac"]) - .5 for s, k, d in ((46.0, 5.1, 2.0), (11.0, 8.3, 3.0), (2.6, 3.7, 2.0)))
    return a * 2.3 + b * 1.1 + c * .35, c
