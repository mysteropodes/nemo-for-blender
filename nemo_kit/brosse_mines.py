"""Les mines de crayon et les encres qui accrochent, calculées ici : une image longue de la quantité d'encre, de 0 à 1, qui va d'un bord à l'autre du trait et se répète sans couture. Des nombres seulement, rien de Blender.
Une matière coupe le trait au ruban : ses bords restent nets. Une mine fond aussi vers les bords : le papier ne prend que là où la mine appuie, le contour lui-même est grenu.
L'image est très longue pour sa hauteur : le grain ne se répète que tous les trente-deux traits de large, et chaque trait commence ailleurs."""
import numpy as np

HAUT, LONG = 96, 3072


def grille(w, h):
    """u et v au centre des pixels, de 0 à 1 ; v vers le haut"""
    return np.meshgrid((np.arange(w) + .5) / w, 1 - (np.arange(h) + .5) / h)


def bruit(w, h, fu, fv, graine, pente=0):
    """Un hasard lissé qui se répète : fu et fv, combien de grains en travers de l'image ; pente : 0 des grains de même taille, 1 des grains de toutes les tailles → 0 à 1, bien réparti"""
    g = np.fft.fft2(np.random.default_rng(graine).normal(size=(h, w)))
    x, y = np.fft.fftfreq(w, 1 / w) / fu, np.fft.fftfreq(h, 1 / h)[:, None] / fv
    d = np.sqrt(x * x + y * y)
    a = np.fft.ifft2(g * (np.exp(-d * d) if not pente else 1 / np.maximum(d, 1) ** (1 + pente) * (d > 0))).real
    return np.argsort(np.argsort(a.ravel())).reshape(h, w) / (w * h)


def _grains(n, graine):
    """Le grain du papier : n grains dans l'épaisseur du trait, aussi longs que larges"""
    return bruit(LONG, HAUT, n * LONG / HAUT, n, graine)


def _mine(gros, fin, dur, plein, bord, franc, graine, bosse=.12):
    """gros et fin : combien de grains dans l'épaisseur ; dur : la part du grain gros ; plein : l'encre au milieu du trait ; bord : la part de l'épaisseur où elle s'en va ; franc : du fondu au tout ou rien ; bosse : le contour ondule"""
    _u, v = grille(LONG, HAUT)
    lent = bruit(LONG, 1, LONG / HAUT * 1.2, 1, graine + 2)     # la main appuie un peu plus ici, un peu moins là
    x = np.abs(2 * v - 1) + bosse * (lent - .5)
    g = dur * _grains(gros, graine) + (1 - dur) * _grains(fin, graine + 1)
    creux = np.clip((x - (1 - bord)) / bord, 0, 1.5) ** 1.5
    return np.clip((g - (1 - plein) - creux + .12 * (lent - .5)) * franc + .5, 0, 1) * (np.abs(2 * v - 1) < .985)


def _graphite():
    return _mine(3.2, 7, .6, .80, .75, 2.6, 21)


def _tendre():
    return _mine(4.5, 11, .55, .70, .6, 3.6, 31, .2)


def _dure():
    return _mine(3, 8, .5, .92, .85, 2.0, 41, .06)


def _couchee():
    """La mine à plat : le papier se voit partout, un bord appuie plus que l'autre"""
    _u, v = grille(LONG, HAUT)
    g = .55 * _grains(15, 51) + .45 * _grains(27, 52)
    x = np.abs(2 * v - 1)
    return np.clip((g - .45 - .3 * (1 - v) - np.clip((x - .72) / .28, 0, 1) ** 2 * .7) * 3.2 + .4, 0, 1) * (x < .985)


def _cire():
    """Crayon de cire ou de couleur : la matière saute des creux larges, le reste est couvert"""
    return _mine(5, 16, .72, .66, .34, 5.5, 61, .16)


def _fusain():
    """Le bâton : des grains de toutes les tailles, étirés dans le sens du geste"""
    _u, v = grille(LONG, HAUT)
    r = LONG / HAUT
    g = .5 * bruit(LONG, HAUT, 10 * r, 14, 71) + .25 * bruit(LONG, HAUT, 1.2 * r, 9, 72) + .25 * bruit(LONG, HAUT, 26 * r, 26, 73)
    x = np.abs(2 * v - 1) + .2 * (bruit(LONG, 1, 2 * r, 1, 74) - .5)
    return np.clip((g - .42 - np.clip((x - .55) / .45, 0, 1.4) ** 2 * .5) * 4.2 + .3, 0, 1) * (np.abs(2 * v - 1) < .985)


def _accroche():
    """Une plume sur du papier à grain : l'encre est pleine, ses deux bords mordent chacun à leur façon"""
    _u, v = grille(LONG, HAUT)
    r, y = LONG / HAUT, 2 * v - 1
    b = [.03 + .34 * bruit(LONG, 1, 5 * r, 1, 81 + i) ** 3 + .10 * bruit(LONG, 1, 1.1 * r, 1, 83 + i) for i in (0, 1)]
    return np.clip(np.minimum(1 - b[0] - y, 1 - b[1] + y) * HAUT / 5, 0, 1)


def _seche():
    """Un pinceau-feutre qui manque d'encre : des filets vides dans le sens du geste, par moments"""
    _u, v = grille(LONG, HAUT)
    r = LONG / HAUT
    f, ou = bruit(LONG, HAUT, .55 * r, 13, 91), bruit(LONG, 1, .22 * r, 1, 92)
    return np.clip((f - .62 * np.clip(ou * 2.6 - 1.5, 0, 1) - .02) * 9, 0, 1) * np.clip(_accroche() * 1.2, 0, 1)


# nom de code (celui que garde une brosse, le même dans toutes les langues) : (nom affiché, calcul)
MINES = {"mine": ("Mine", _graphite), "mine_tendre": ("Mine tendre", _tendre), "mine_dure": ("Mine dure", _dure), "mine_couchee": ("Mine couchée", _couchee), "cire": ("Cire", _cire), "baton": ("Bâton de fusain", _fusain),
         "accroche": ("Encre accrochée", _accroche), "encre_seche": ("Encre sèche", _seche)}


def grenue(b):
    """Cette brosse porte-t-elle une mine d'un bord à l'autre ? Dans des points, ce n'est qu'une matière"""
    return b["image"] in MINES and b["sorte"] != "DOTS"


def reprises(Q, R, A, r):
    """Un trait de mine, coupé là où la main repart en arrière : un ruban large s'y replierait sur lui-même. L'encre s'éteint sur les derniers pixels de chaque bout → [(points, rayons, opacités)]"""
    n = len(Q)
    if n < 2:
        return [(Q, R, A)]
    t = np.diff(Q, axis=0)
    t = t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    e = 2                                               # l'angle se lit sur quelques points : un virage serré n'en occupe pas un seul
    d = (t[:-e] * t[e:]).sum(1) if n > e + 1 else np.ones(0)
    coupes, avant = [], -9
    for i in np.flatnonzero(d < -.2):
        if i - avant > 2 * e:
            j = i + int(np.argmin(d[i:i + e + 1]))
            coupes.append(min(j + 1 + e // 2, n - 1))
        avant = i
    out = []
    for a, z in zip((0, *coupes), (*(c - 1 for c in coupes), n - 1)):      # le petit pas en travers du virage ne va à personne
        if z <= a:
            continue
        q = Q[a:z + 1]
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        bout = np.minimum(s, s[-1] - s) / max(r * .7, 1e-6)
        out.append((q, R[a:z + 1], A[a:z + 1] * np.clip(.15 + bout, 0, 1)))
    return out
