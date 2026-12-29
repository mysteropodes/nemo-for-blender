"""Hachures croisées et craie, arrivées avec la 0.8.8 : comment une clarté devient des traits ou du pigment. Des formules seules ; les surfaces qui les reçoivent sont dans fx_encre.py.
Les longueurs sont en pixels, y vers le bas. z est le numéro du dessin : le changer retrace tout, d'une autre main."""
from .fx_papier import noise
from .fx_plus import N, rgb, turned

TRAITS = ((0.0, .07, 1.7), (62.0, .4, 5.3), (-47.0, .56, 9.1))      # les trois directions : de combien elles tournent, à partir de quel sombre elles viennent, leur hasard


def bruit(net, x, y, size, z, detail=0.0, rough=.5):
    """Autour de zéro, de -0,5 à 0,5 au plus"""
    return N(net, noise(net, x, y, size, z, detail, rough)["Fac"]) - .5


def sombre(k, v):
    """Clarté vue, de 0 à 1 → part d'encre voulue"""
    return ((.5 - k) * (1 + v("contraste") * .01) + .5 - v("lum") * .01).least(0).most(1)


def croise(net, v, x, y, dark, flow, z):
    """Trois directions de traits de plume, qui viennent l'une après l'autre quand le ton fonce. flow : la clarté tout autour, les traits se courbent avec elle"""
    gap, out = v("taille").least(2), N(net, 0.0)
    a, b, c = rgb(net, noise(net, x, y, gap * 15, z, 1.0)["Color"])       # la main dérive : trois courbes lentes, une par direction
    bend = (flow - .5) * v("relief") * .045 * gap
    for (turn, start, seed), slow in zip(TRAITS, (a, b, c)):
        X, Y = turned(x, y, -(v("angle") + turn).rad())
        hand = (slow - .5) * 4.2 + bruit(net, X, Y, gap * 4.5, z + seed) * .75
        q = (Y + bend) / gap + hand * v("ondule") * .01
        row = q.floor()
        life = bruit(net, X / (gap * 6.5), row * 5.37 + seed, 1.0, z)      # la pression, trait par trait : dans un ton clair, elle le lève par endroits
        press = dark - start + life * .5
        wide = (press.span(0, .1) * .13 + press.span(0, .5) * .26) * gap * v("epais") * .01
        side = (row * 12.9898 + seed + z * 1.37).sin() * .13              # les écarts ne sont jamais tout à fait les mêmes
        off = abs(q.fract() - .5 - side) * gap
        line = (1 - off.span(wide * .5 - .5, wide * .5 + .5)) * (wide / .8).most(1)
        out = out.least(line)
    return out


def craie(net, v, x, y, dark, flow, z):
    """Le bâton posé en biais : le pigment accroche les bosses du papier, en passages serrés. Plus le ton fonce, plus les creux se remplissent"""
    s = v("taille").least(.5)
    X, Y = turned(x, y, -v("angle").rad())
    Y = Y + bruit(net, X, Y, s * 60, z) * s * 9                           # le bras ne va pas tout droit
    passage = bruit(net, X / (s * 22), Y / (s * 2.2), 1.0, z + 2.3, 1.0)  # les passages du bâton
    tooth = bruit(net, X / (s * 2.4), Y / (s * .95), 1.0, z + 6.1)        # les bosses, étirées par le geste
    grain = bruit(net, x, y, s * 1.15, z + 11.7, 2.0, .6)
    rub = passage * v("traits") * .017 + tooth * 1.5 + grain * 2.1
    at = 1 / (1 + (rub * -7.2).op("EXPONENT"))                            # réparti de 0 à 1 : la part couverte suit le ton
    need = 1 - dark * 1.03
    full = (at - need).span(-.05, .07)
    veil = (at - need).span(-.2, -.04) * dark.span(.1, .75) * .42         # dans les ombres, un voile de poudre reste dans les creux
    return full.least(veil) * .97


def tremble(net, v, x, y, z, much):
    """De combien la main s'écarte du bord qu'elle suit → deux pixels d'écart"""
    a, b, _c = rgb(net, noise(net, x, y, 70.0, z + 3.9, 1.0)["Color"])
    return (a - .5) * much, (b - .5) * much


DESSINS = {"croise": croise, "craie": craie}
