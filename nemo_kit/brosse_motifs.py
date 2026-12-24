"""Les textures de brosse du kit, calculées ici : une image de la quantité d'encre, de 0 à 1, qui se répète sans couture. Des nombres seulement, rien de Blender.
Une matière casse l'encre d'un trait (papier, craie) ; un motif est un dessin répété le long du trait (chevrons, perles, corde), qui va d'un bord à l'autre."""
import numpy as np

COTE = 256


def _grille(w, h):
    """u et v au centre des pixels, de 0 à 1 ; v vers le haut"""
    return np.meshgrid((np.arange(w) + .5) / w, 1 - (np.arange(h) + .5) / h)


def _bruit(w, h, fu, fv, graine, pente=0):
    """Un hasard lissé qui se répète : fu et fv, combien de grains en travers de l'image ; pente : 0 des grains de même taille, 1 des grains de toutes les tailles → 0 à 1, bien réparti"""
    g = np.fft.fft2(np.random.default_rng(graine).normal(size=(h, w)))
    x, y = np.fft.fftfreq(w, 1 / w) / fu, np.fft.fftfreq(h, 1 / h)[:, None] / fv
    d = np.sqrt(x * x + y * y)
    a = np.fft.ifft2(g * (np.exp(-d * d) if not pente else 1 / np.maximum(d, 1) ** (1 + pente) * (d > 0))).real
    return np.argsort(np.argsort(a.ravel())).reshape(h, w) / (w * h)


def _bord(d, w):
    """Une forme d'après sa distance au bord, positive dedans, lissée sur un pixel et demi"""
    return np.clip(d * w / 1.5 + .5, 0, 1)


def _papier():
    return np.clip((_bruit(1024, COTE, 150, 37.5, 1) * .6 + _bruit(1024, COTE, 40, 10, 2) * .4 - .34) * 5, 0, 1)


def _craie():
    return np.clip((_bruit(1024, COTE, 100, 25, 3) * .55 + _bruit(1024, COTE, 26, 6.5, 4, .6) * .45 - .47) * 9, 0, 1)


def _toile():
    u, v = _grille(1024, COTE)
    a, b = np.sin(u * 2 * np.pi * 32) ** 2, np.sin(v * 2 * np.pi * 8) ** 2
    fil = np.where((np.floor(u * 64) + np.floor(v * 16)) % 2 > 0, a, b)
    return np.clip(.25 + 1.1 * fil - .5 * _bruit(1024, COTE, 30, 7.5, 5), 0, 1)


def _soies():
    return np.clip((_bruit(1024, COTE, 5, 34, 6) * .75 + _bruit(1024, COTE, 40, 60, 7) * .25 - .36) * 6, 0, 1)


def _eponge():
    a = _bruit(1024, COTE, 60, 15, 8)
    b = _bruit(1024, COTE, 130, 32, 9)
    return np.clip((np.abs(a - .5) * 1.5 + np.abs(b - .5) * .8 - .2) * 6, 0, 1)


def _chevrons():
    u, v = _grille(COTE, COTE)
    d = (u - .5 * (1 - np.abs(2 * v - 1)) + .0) % 1
    return _bord(np.minimum(np.minimum(d, .5 - d), np.minimum(v, 1 - v)), COTE)


def _perles():
    u, v = _grille(COTE, COTE)
    return _bord(.47 - np.hypot(u - .5, v - .5), COTE)


def _couture():
    u, v = _grille(COTE * 2, COTE)
    x, y = np.abs(u - .5) * 2, np.abs(v - .5)           # en largeurs de trait : la maille fait 2 × 1
    return _bord(.22 - np.hypot(np.maximum(x - .45, 0), y), COTE)


def _chaine():
    u, v = _grille(COTE * 2, COTE)
    def maillon(c, a, b, e):
        x = np.abs((u - c + .5) % 1 - .5) * 2
        d = np.hypot(np.maximum(x - (a - b), 0), v - .5) - b
        return np.minimum(-d, d + e)
    return _bord(np.maximum(maillon(.5, .66, .44, .15), np.minimum(.075 - np.abs(v - .5), .46 - np.abs((u + .5) % 1 - .5) * 2)), COTE)


def _corde():
    u, v = _grille(COTE, COTE)
    y = 2 * v - 1
    s = (2 * u + np.arcsin(np.clip(y, -1, 1)) / np.pi) % 1
    brin = np.minimum(s, 1 - s)
    return _bord(np.minimum(brin - .07, .5 * (1 - np.abs(y)) + .04), COTE)


def _zigzag():
    u, v = _grille(COTE * 2, COTE)
    y = .5 + .36 * (1 - 4 * np.abs(u - .5))             # une dent par maille, large de deux
    return _bord((.13 - np.abs(v - y)) * .57 + .04, COTE)


def _vague():
    u, v = _grille(COTE * 2, COTE)
    k = .34 * np.pi * np.cos(2 * np.pi * u)
    return _bord(.12 - np.abs(v - .5 - .34 * np.sin(2 * np.pi * u)) / np.sqrt(1 + k * k), COTE)


def _hachures():
    u, v = _grille(COTE, COTE)
    s = (2 * u + v) % 1
    return _bord((np.minimum(s, 1 - s) - .22) * .45, COTE)


# nom de code (celui que garde une brosse, le même dans toutes les langues) : (nom affiché, calcul)
MATIERES = {"papier": ("Papier", _papier), "craie": ("Craie", _craie), "toile": ("Toile", _toile), "soies": ("Soies", _soies), "eponge": ("Éponge", _eponge)}
MOTIFS = {"chevrons": ("Chevrons", _chevrons), "perles": ("Perles", _perles), "couture": ("Couture", _couture), "chaine": ("Chaîne", _chaine), "corde": ("Corde", _corde), "zigzag": ("Zigzag", _zigzag),
          "vague": ("Vague", _vague), "hachures": ("Hachures", _hachures)}
_faits = {}


def encre(nom):
    """La quantité d'encre (hauteur, largeur), ligne du haut d'abord. None : ce nom n'est pas au kit"""
    q = MATIERES.get(nom) or MOTIFS.get(nom)
    if q and nom not in _faits:
        _faits[nom] = q[1]().astype(np.float32)
    return _faits.get(nom)


def titre(nom):
    """Le nom affiché"""
    return (MATIERES.get(nom) or MOTIFS.get(nom) or (nom,))[0]
