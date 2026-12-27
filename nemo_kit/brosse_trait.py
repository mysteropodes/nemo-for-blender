"""Ce qu'une brosse fait d'un trait : pointes, pression, vitesse, plume plate, irrégularités, poils, points. Des nombres seulement, rien de Blender.
Tout se compte par rapport à l'épaisseur du trait : la même brosse se ressemble en petit et en gros. Le tirage est fixé au début du trait, il ne tremble donc pas pendant qu'on dessine."""
import numpy as np
from . import brosse_mines as mines, brosses_animation as animation

SORTES = ("LINE", "HAIRS", "DOTS", "FILL")
# réglage : (valeur, mini, maxi), tout en pour cent sauf l'angle et les nombres
REGLAGES = {"sorte": "LINE", "pression": (100, 0, 100), "reponse": (0, -100, 100), "voile": (0, 0, 100), "vitesse": (0, 0, 100), "debut": (0, 0, 100), "fin": (0, 0, 100),
            "plat": (0, 0, 95), "angle": (40, -90, 90), "taille_var": (0, 0, 100), "opacite_var": (0, 0, 100), "ecart": (0, 0, 100), "grain": (40, 5, 100),
            "poils": (9, 2, 24), "seche": (30, 0, 100), "espace": (60, 10, 400), "disperse": (0, 0, 400), "teinte": (0, 0, 100), "valeur": (0, 0, 100),
            "image": "", "image_long": (100, 20, 1000), "image_force": (100, 0, 100), "image_tourne": (0, 0, 100), "image_etire": (0, 0, 1), "image_inverse": (0, 0, 1), "image_couleur": (0, 0, 1)}      # image : une texture du kit, ou @ et le nom d'une image à soi (brosse_texture.py)
DE_BASE = {k: v if isinstance(v, str) else v[0] for k, v in REGLAGES.items()}
MODELES = {  # nom : ce qui change par rapport à la base
    "Encre": {"debut": 18, "fin": 34, "vitesse": 35, "pression": 90},
    "Calligraphie": {"plat": 82, "angle": 40, "pression": 40, "debut": 3, "fin": 5},
    "Crayon": {"sorte": "HAIRS", "poils": 11, "seche": 30, "opacite_var": 55, "taille_var": 55, "ecart": 5, "grain": 8, "pression": 55, "voile": 60, "debut": 5, "fin": 8},
    "Feutre biseauté": {"plat": 62, "angle": -35, "pression": 0},
    "Pinceau sec": {"sorte": "HAIRS", "poils": 12, "seche": 48, "opacite_var": 20, "taille_var": 35, "pression": 70, "debut": 4, "fin": 14, "grain": 55, "valeur": 12},
    "Pointillé": {"sorte": "DOTS", "espace": 190, "pression": 60},
    "Éclaboussures": {"sorte": "DOTS", "espace": 34, "disperse": 210, "taille_var": 92, "opacite_var": 15, "pression": 40},
    "Aplat": {"sorte": "FILL", "pression": 0},
    "Plume fine": {"debut": 30, "fin": 46, "vitesse": 55, "pression": 100, "reponse": -20},
    "Encre tremblée": {"debut": 8, "fin": 16, "pression": 60, "taille_var": 30, "ecart": 12, "grain": 60},
    "Marqueur usé": {"pression": 10, "taille_var": 22, "opacite_var": 38, "ecart": 4, "grain": 12},
    "Mine grasse": {"sorte": "HAIRS", "poils": 16, "seche": 20, "opacite_var": 40, "taille_var": 45, "ecart": 7, "grain": 10, "pression": 80, "voile": 35, "debut": 6, "fin": 12},
    "Fusain": {"sorte": "HAIRS", "poils": 22, "seche": 52, "opacite_var": 70, "taille_var": 80, "ecart": 18, "grain": 6, "pression": 45, "voile": 70, "debut": 3, "fin": 6},
    "Craie": {"sorte": "DOTS", "espace": 20, "disperse": 85, "taille_var": 82, "opacite_var": 55, "pression": 50, "voile": 40},
    "Pinceau rond": {"debut": 12, "fin": 26, "pression": 100, "reponse": 20, "taille_var": 10, "grain": 80},
    "Pinceau plat": {"sorte": "HAIRS", "poils": 18, "seche": 14, "plat": 60, "angle": 20, "taille_var": 25, "pression": 30, "grain": 70, "valeur": 8},
    "Gouache": {"sorte": "HAIRS", "poils": 24, "seche": 8, "taille_var": 30, "opacite_var": 10, "ecart": 5, "grain": 45, "pression": 50, "debut": 2, "fin": 5, "valeur": 14},
    "Aérographe": {"sorte": "DOTS", "espace": 22, "disperse": 190, "taille_var": 90, "opacite_var": 45, "pression": 30, "voile": 60},
    "Confettis": {"sorte": "DOTS", "espace": 110, "disperse": 180, "taille_var": 55, "teinte": 70, "valeur": 35, "pression": 20},
    "Cheveux": {"sorte": "HAIRS", "poils": 8, "seche": 0, "ecart": 45, "grain": 95, "taille_var": 40, "debut": 6, "fin": 62, "pression": 60},
    "Crayon sur papier": {"image": "papier", "pression": 60, "voile": 55, "debut": 5, "fin": 9, "taille_var": 12, "grain": 12},
    "Craie grasse": {"image": "craie", "pression": 35, "taille_var": 14, "ecart": 3, "grain": 14},
    "Brosse à soies": {"image": "soies", "image_long": 160, "pression": 45, "debut": 3, "fin": 10, "grain": 60, "taille_var": 10},
    "Éponge": {"sorte": "DOTS", "image": "eponge", "image_tourne": 100, "espace": 45, "disperse": 30, "taille_var": 25, "opacite_var": 25, "pression": 30},
    "Chevrons": {"image": "chevrons", "pression": 0}, "Perles": {"image": "perles", "pression": 0}, "Couture": {"image": "couture", "pression": 0}, "Chaîne": {"image": "chaine", "pression": 0},
    "Corde": {"image": "corde", "pression": 0}, "Zigzag": {"image": "zigzag", "pression": 0}, "Vague": {"image": "vague", "pression": 0}, "Hachures": {"image": "hachures", "pression": 0}, **animation.MODELES}
FAMILLES = {"Encres": ("Encre", "Plume fine", "Calligraphie", "Feutre biseauté", "Marqueur usé", "Encre tremblée"), "Crayons": ("Crayon", "Mine grasse", "Fusain", "Craie", "Crayon sur papier", "Craie grasse"), **animation.FAMILLES,
            "Peinture": ("Pinceau rond", "Pinceau plat", "Pinceau sec", "Brosse à soies", "Éponge", "Gouache", "Aplat"), "Matières": ("Pointillé", "Éclaboussures", "Aérographe", "Confettis", "Cheveux"),
            "Motifs": ("Chevrons", "Perles", "Couture", "Chaîne", "Corde", "Zigzag", "Vague", "Hachures")}
MAXI, POINTS = 1400, 700                                # points d'un trait avant que le pas double, taches d'un trait
POINTE = 22                                             # une pointe à 100 % mesure tant de rayons du pinceau


def modele(nom):
    return {**DE_BASE, **MODELES.get(nom, {})}


def bruit(s, graine, pas):
    """Une valeur entre -1 et 1 qui change doucement le long du trait ; la même au même endroit tant que le trait grandit"""
    t = np.random.default_rng(graine).uniform(-1, 1, 4096)
    q = np.asarray(s, float) / max(pas, 1e-6)
    i = np.floor(q).astype(int)
    f = q - i
    f = f * f * (3 - 2 * f)
    return t[i % 4096] * (1 - f) + t[(i + 1) % 4096] * f


def longueurs(P):
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))] if len(P) > 1 else np.zeros(1)


def chemin(P, pas):
    """(points à pas égal, place de chacun dans le trait d'origine, distance parcourue)"""
    s = longueurs(P)
    keep = np.r_[True, np.diff(s) > 1e-9]
    if keep.sum() < 2:
        return P[:1], np.zeros(1), np.zeros(1)
    k = np.flatnonzero(keep)
    # les points déjà posés ne bougent plus : le pas double après MAXI points, et encore ; seul le dernier point suit la main
    pas, d, a = max(pas, 1e-6), [], 0.0
    while a < s[-1]:
        n = min(MAXI, int(np.ceil((s[-1] - a) / pas - 1e-9)))
        d.append(a + np.arange(n) * pas)
        a, pas = a + n * pas, pas * 2
    d = np.r_[np.concatenate(d), s[-1]]
    return np.stack([np.interp(d, s[k], P[k, c]) for c in range(P.shape[1])], 1), np.interp(d, s[k], k.astype(float)), d


def doux(v, n=2):
    v = np.array(v, float)
    for _ in range(n if len(v) > 2 else 0):
        v[1:-1] = (v[:-2] + 2 * v[1:-1] + v[2:]) / 4
    return v


def pointes(d, debut, fin, rayon):
    """L'épaisseur le long du trait, fine aux deux bouts. Une pointe se mesure en rayons du pinceau et non en part du trait : ce que la main a quitté ne change plus.
    Celle de la fin suit la main, et se raccourcit sur un trait court pour lui laisser son poids"""
    L = max(d[-1], 1e-9)
    a, b = (max(rayon, 1e-9) * POINTE * v / 100 for v in (debut, fin))
    b = min(b, L / 2)
    f = lambda x: np.sin(np.clip(x, 0, 1) * np.pi / 2)
    return np.maximum((f(d / a) if a > 0 else 1.0) * (f((L - d) / b) if b > 0 else 1.0), .09 if a > 0 or b > 0 else 1.0)


def grosseur(b, r):
    """La plus grande épaisseur que ce pinceau peut donner à un trait, connue avant la fin du geste"""
    v = b["taille_var"] / 100
    return 2 * r * (1.25 / b["poils"] * (1 + .8 * v) if b["sorte"] == "HAIRS" else 1 + .75 * v)


def calme(P):
    """La main tremble un peu : chaque point se cale sur ses voisins. Les trois derniers seulement attendent la suite"""
    P = np.array(P, float)
    for _ in range(3 if len(P) > 2 else 0):
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    return P


def reponse(p, k):
    """La main légère marque plus (k > 0) ou moins (k < 0)"""
    return np.clip(p, 0, 1) ** (2.0 ** (-k / 50))


def plume(P, plat, angle):
    """La part d'épaisseur d'une plume plate, selon la direction du trait"""
    if plat <= 0 or len(P) < 2:
        return np.ones(len(P))
    t = doux(np.gradient(P[:, 0])), doux(np.gradient(P[:, 1]))
    a = np.arctan2(-t[1], t[0]) - np.radians(angle)     # y vers le bas
    return np.sqrt(np.sin(a) ** 2 + ((1 - plat / 100) * np.cos(a)) ** 2)


def normales(P):
    if len(P) < 2:
        return np.zeros_like(P)
    t = np.gradient(P, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    return np.c_[-t[:, 1], t[:, 0]]


def habille(P, F, V, r, a, b, graine):
    """P : points en pixels, F : pression 0 à 1, V : vitesse 0 à 1, r et a : épaisseur et opacité de la brosse, b : ses réglages
    → [(points, rayons, opacités)], un par trait à poser. Pour un aplat : le contour"""
    P, F, V = np.asarray(P, float), np.asarray(F, float), np.asarray(V, float)
    if b["sorte"] == "FILL":
        q, _i, _d = chemin(P, max(1.5, r * .3))
        return [(q, np.full(len(q), min(r, 1.0)), np.full(len(q), a))]
    fin = b["taille_var"] or b["ecart"] or b["sorte"] == "HAIRS"
    Q, i, d = chemin(P, max(1.0, r * (.3 if fin else .45)))
    k = np.arange(len(P))
    f, v = np.interp(i, k, doux(F)), np.interp(i, k, V)
    fr = reponse(f, b["reponse"])
    R = r * (1 - b["pression"] / 100 * (1 - fr)) * (1 - .8 * b["vitesse"] / 100 * v) * pointes(d, b["debut"], b["fin"], r) * plume(Q, b["plat"], b["angle"])
    A = a * (1 - b["voile"] / 100 * (1 - fr))
    pas = max(1.0, r * (.4 + b["grain"] / 100 * 6))
    if b["sorte"] == "DOTS":
        return taches(Q, d, R, A, r, b, graine)
    if b["sorte"] == "HAIRS":
        return poils(Q, d, R, A, r, b, graine, pas)
    if b["ecart"]:
        Q = Q + normales(Q) * (bruit(d, graine + 1, pas) * r * b["ecart"] / 100 * 1.5)[:, None]
    R = R * (1 + b["taille_var"] / 100 * .75 * bruit(d, graine + 2, pas))
    A = A * (1 - b["opacite_var"] / 100 * (.5 + .5 * bruit(d, graine + 3, pas * .7)))
    R, A = np.maximum(R, r * .02), np.clip(A, 0, 1)
    return mines.reprises(Q, R, A, r) if mines.grenue(b) else [(Q, R, A)]


def poils(Q, d, R, A, r, b, graine, pas):
    """Un pinceau sec : des poils côte à côte, qui se vident par endroits et de plus en plus vers la fin"""
    n, g, N = int(b["poils"]), np.random.default_rng(graine), normales(Q)
    out, bout = [], np.clip(d / (40 * r), 0, 1) ** 2
    for j in range(n):
        x = (2 * (j + .5) / n - 1) * .92 + g.uniform(-1, 1) / n * .7
        w = 1.25 / n * (1 + b["taille_var"] / 100 * g.uniform(-.6, .8))
        z = .5 + .5 * bruit(d, graine + 11 + j, pas * 1.6)
        plein = np.clip((z - (b["seche"] / 100) * (.55 + .6 * bout + .25 * abs(x))) * 5, 0, 1)
        o = A * (1 - b["opacite_var"] / 100 * g.uniform(0, 1))
        out.append((Q + N * (x * R + bruit(d, graine + 40 + j, pas) * r * b["ecart"] / 100)[:, None], R * w * plein, o * (plein > 0)))
    return out


def taches(Q, d, R, A, r, b, graine):
    """Des points posés le long du trait, serrés ou dispersés"""
    pas = max(.8, 2 * r * b["espace"] / 100)
    n = int(min(POINTS, d[-1] // pas + 1))
    g = np.random.default_rng(graine).uniform(-1, 1, (n, 5))     # tiré d'avance, une ligne par tache : les premières ne bougent plus
    at = np.arange(n) * pas
    C = np.stack([np.interp(at, d, Q[:, c]) for c in (0, 1)], 1)
    ang, loin = g[:, 0] * np.pi, np.abs(g[:, 1]) ** 1.5 * r * b["disperse"] / 100 * 1.4
    C = C + np.c_[np.cos(ang), np.sin(ang)] * loin[:, None]
    t = np.interp(at, d, R) * (1 - b["taille_var"] / 100 * (np.abs(g[:, 2]) ** .6))
    o = np.interp(at, d, A) * (1 - b["opacite_var"] / 100 * np.abs(g[:, 3]))
    return [(C[i][None], np.array([max(t[i], r * .04)]), np.array([o[i]])) for i in range(n)]


def nuance(rgb, b, graine):
    """La couleur de ce trait, un peu à côté de celle de la brosse"""
    if not (b["teinte"] or b["valeur"]):
        return tuple(rgb)
    import colorsys
    g = np.random.default_rng(graine + 7).uniform(-1, 1, 2)
    h, s, v = colorsys.rgb_to_hsv(*(max(0.0, c) for c in rgb))
    return colorsys.hsv_to_rgb((h + g[0] * b["teinte"] / 100 * .5) % 1, s, max(0.0, v * (1 + g[1] * b["valeur"] / 100 * .8)))


def vitesses(P, T, r):
    """La vitesse de la main entre 0 et 1, d'après l'heure de chaque point. Elle ne regarde qu'en arrière : la suite du geste ne change pas ce qui est tracé"""
    if len(P) < 3:
        return np.zeros(len(P))
    v = np.linalg.norm(np.diff(np.asarray(P, float), axis=0), axis=1) / np.maximum(np.diff(np.asarray(T, float)), 1e-3)
    v = np.clip(v / 2600, 0, 1)
    k = np.hanning(18)[1:-1]
    return np.convolve(np.r_[np.full(len(k), v[0]), v], k / k.sum())[len(k) - 1:len(k) + len(v)]


def exemple(w, h, aplat=False):
    """Le geste des aperçus dans un cadre de w par h : un S appuyé au milieu, ou une tache pour un aplat → (points, pression)"""
    if aplat:
        a = np.linspace(0, 2 * np.pi, 80)
        d = 1 + .18 * np.sin(3 * a) + .1 * np.cos(2 * a)
        return np.c_[w / 2 + min(w * .3, h * .5) * d * np.cos(a), h * (.5 + .33 * d * np.sin(a))], a * 0 + 1
    t = np.linspace(0, 1, 90)
    return np.c_[w * (.1 + .8 * t), h * (.5 - .26 * np.sin(t * 2 * np.pi))], .55 + .45 * np.sin(t * np.pi)


def _lue(E, u, v, force):
    """Ce que laisse passer la texture à ces endroits"""
    h, w = E.shape
    return 1 - force + force * E[(np.clip(v, 0, .999) * h).astype(int), (u % 1 * w).astype(int) % w]


def apercu(b, w=192, h=72, graine=5, image=None):
    """Un petit trait en S dans une image (h, w), 0 à 1. image : (encre de la texture, ligne du bas d'abord ; force ; [(points, épaisseurs)] → où elle se pose ; hauteur sur largeur), ou rien"""
    P, f = exemple(w, h)
    r = h * .11
    im, (y, x) = np.zeros((h, w), np.float32), np.mgrid[0:h, 0:w]
    if b["sorte"] == "FILL":
        a = np.linspace(0, 2 * np.pi, 80)
        rr = 1 + .18 * np.sin(3 * a) + .1 * np.cos(2 * a)
        im[((x - w / 2) / (w * .3)) ** 2 + ((y - h / 2) / (h * .33)) ** 2 < np.interp(np.arctan2(y - h / 2, x - w / 2) % (2 * np.pi), a, rr) ** 2] = 1
        return im
    L = habille(P, f, f * 0 + .3, r, 1, b, graine)
    ou = image[2]([q[:2] for q in L]) if image else ()
    for n, (Q, R, A) in enumerate(L):
        s, g = longueurs(Q), normales(Q)
        m = max(1, int(s[-1] / .8))
        for u in np.linspace(0, len(Q) - 1, m) if len(Q) > 1 else (0,):
            c0, c1 = np.interp(u, range(len(Q)), Q[:, 0]), np.interp(u, range(len(Q)), Q[:, 1])
            q, o = np.interp(u, range(len(R)), R), np.interp(u, range(len(A)), A)
            x0, x1, y0, y1 = int(max(0, c0 - q - 2)), int(min(w, c0 + q + 3)), int(max(0, c1 - q - 2)), int(min(h, c1 + q + 3))
            if x1 > x0 and y1 > y0 and q > .05:
                dx, dy = x[y0:y1, x0:x1] - c0, y[y0:y1, x0:x1] - c1
                e = np.clip(q + .5 - np.hypot(dx, dy), 0, 1) * o
                if image:
                    k = int(u)
                    (pas_, depart, angle), part = ou[n]
                    a = angle if len(Q) < 2 else np.arctan2(g[k, 0], g[k, 1])       # la direction du trait, y vers le haut
                    l, v = dx * np.cos(a) - dy * np.sin(a), -dx * np.sin(a) - dy * np.cos(a)
                    if len(Q) > 1:                      # chaque rond ne peint que sa tranche : sinon les creux de la texture se bouchent
                        e = e * ((np.abs(l) <= 1) | (l < 0) * (u == 0) | (l > 0) * (u == len(Q) - 1))
                    w_ = (part or 1 / q) / 2
                    e = e * _lue(image[0], (np.interp(u, range(len(s)), s) + depart + l) / pas_ if len(Q) > 1 else depart + .5 + l * w_ * (image[3] if part else 1), .5 + v * w_, image[1])
                im[y0:y1, x0:x1] = np.maximum(im[y0:y1, x0:x1], e)
    return im
