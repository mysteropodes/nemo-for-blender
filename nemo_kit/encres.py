"""La couleur des dessins d'un calque, rangée avec eux"""


PATH, INK = "ak_dessins", "ak_couleurs"                # la propriété ; la couleur des clés, rangée avec les dessins


def inks(d):
    return {int(f): n for f, n in d[INK].items()} if INK in d else {}


def ink(d, new):
    """Range des couleurs {image: numéro} ; 0 l'enlève"""
    C = {f: n for f, n in {**inks(d), **new}.items() if n}
    if C:
        d[INK] = {str(f): n for f, n in C.items()}
    elif INK in d:
        del d[INK]


def follow(o, move, gone=()):
    """La couleur suit le dessin, d'où que vienne le déplacement (appelé par anim2d)"""
    C = inks(o.data)
    if C:
        there = set(move.values())
        ink(o.data, {**{f: 0 for f in C if f in move or f in there or f in gone}, **{move[f]: n for f, n in C.items() if f in move and f not in gone}})
