"""Ce que les fractales partagent : des tours de calcul dans une matière, des nombres complexes, la fenêtre sur le dessin, les palettes, le relief et la sortie.
Une fractale répète le même petit calcul des dizaines de fois par pixel. Blender déroule ces tours : une valeur gardée d'un tour à l'autre doit servir au suivant, sinon Cycles manque de place (« out of SVM stack space »)."""
from . import fx_plus
from .fx_plus import N, TAU, dist, seen, times, turned
from .fx_tons import clock
from .fract_table import FINESSES

# palettes qui bouclent, dans l'ordre de fract_table.PALETTES (None : les couleurs choisies) : (place de 0 à 1, couleur telle qu'on la voit)
ARRETS = (None,
    ((0, "000764"), (.16, "206bcb"), (.42, "edffff"), (.64, "ffaa00"), (.86, "000200")),      # Bleu et or
    ((0, "0a0205"), (.25, "6b0d14"), (.5, "e0381c"), (.7, "ffa53d"), (.84, "fff3c4")),      # Braise
    ((0, "02102b"), (.25, "0a4f7d"), (.5, "1fb3b5"), (.72, "dcfff3"), (.86, "1a6fa0")),      # Océan
    ((0, "0b0221"), (.22, "5b1a8f"), (.45, "e0408f"), (.64, "ffb07a"), (.82, "3bd6c6")),      # Aurore
    ((0, "ff3b3b"), (.2, "ffb52e"), (.4, "4fd65c"), (.6, "2fb4ff"), (.8, "8a4dff")),      # Arc-en-ciel
    ((0, "120a02"), (.25, "5a3208"), (.5, "c98a1e"), (.68, "ffeeb5"), (.84, "7a4a10")),      # Or
    ((0, "f7c6d9"), (.2, "fbe7c0"), (.4, "c9efd6"), (.6, "bfdcf7"), (.8, "d9c9f5")),      # Pastel
    ((0, "050b18"), (.3, "24507a"), (.5, "8fd0ee"), (.68, "ffffff"), (.85, "5a8fc0")),      # Glace
    ((0, "000000"), (.5, "ffffff")),      # Noir et blanc
)


def tours(net, fois, depart, step):
    """Une boucle dans une matière. depart : {nom : (genre, valeur)} ; step(rang, {nom : valeur}) → {nom : valeur suivante}. Les nombres arrivent en N, les vecteurs en prises"""
    a, b = net("GeometryNodeRepeatInput", {"Iterations": int(fois)}), net("GeometryNodeRepeatOutput")
    a.pair_with_output(b)
    for nom, (genre, v) in depart.items():
        b.repeat_items.new(genre, nom)
        net.put(a.inputs[nom], getattr(v, "v", v))
    lu = lambda n: {k: n.outputs[k] if g == "VECTOR" else N(net, n.outputs[k]) for k, (g, _v) in depart.items()}
    for k, v in step(N(net, a.outputs["Iteration"]), lu(a)).items():
        net.put(b.inputs[k], getattr(v, "v", v))
    return lu(b)


# ---------------------------------------------------------------- nombres complexes, rangés dans un vecteur : (x, y, ce qu'on veut)
def pose(net, x, y, z=0.0):
    f = lambda q: q.v if isinstance(q, N) else float(q)
    return net.xyz(f(x), f(y), f(z))


def lit(net, v):
    return fx_plus.rgb(net, v)


def fois(a, b):
    """Le produit de deux nombres complexes, chacun (x, y)"""
    return a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]


def carre(a):
    return a[0] * a[0] - a[1] * a[1], a[0] * a[1] * 2


def divise(a, b):
    r = (b[0] * b[0] + b[1] * b[1]).least(1e-12)
    return (a[0] * b[0] + a[1] * b[1]) / r, (a[1] * b[0] - a[0] * b[1]) / r


def puissance(z, n):
    """n entier : des produits, exacts ; un N : par l'angle, et la puissance peut s'animer"""
    if isinstance(n, int):
        out, base = None, z
        while n:
            if n & 1:
                out = base if out is None else fois(out, base)
            n >>= 1
            base = carre(base) if n else base
        return out
    r, t = dist(*z).least(1e-9) ** n, angle(z) * n
    return r * t.cos(), r * t.sin()


def angle(z):
    return z[1].op("ARCTAN2", z[0])


def exp(x):
    return x.op("EXPONENT")


def log(x):
    return x.least(1e-30).op("LOGARITHM", 2.718281828459045)


# ---------------------------------------------------------------- une fractale et ses réglages
class Fractale:
    """Ce qu'une formule a sous la main. L : le lecteur de fx_lecture.py ; v, col : les réglages ; opt : les listes"""

    def __init__(self, L, kind):
        self.L, self.net, self.v, self.col, self.kind, self.opt = L, L.net, L.v, L.col, kind, L.opt
        self._heure = None

    def n(self, v):
        return v if isinstance(v, N) else N(self.net, float(v))

    @property
    def heure(self):
        """En secondes ; un seul nœud pour tout l'effet"""
        self._heure = self._heure or clock(self.net)
        return self._heure

    def tour(self, vite, rate=1.0):
        """Combien de tours : une vitesse en %, à rate tours par seconde"""
        return self.heure * self.v(vite) * (.01 * rate)

    @property
    def finesse(self):
        return FINESSES[self.kind][self.opt["finesse"]]

    def echelle(self, unite=300.0):
        """Ce que vaut un pixel, au zoom du moment"""
        return self.n(2) ** -self.v("zoom") / unite

    def place(self, dx=0.0, dy=0.0):
        """La place depuis le centre de la vue, tournée, en pixels"""
        t = -self.v("rot").rad()
        return turned(self.L.x + dx - self.v("x"), self.L.y + dy - self.v("y"), t)

    def palette(self, f):
        """La couleur à cette place de la palette, qui recommence à chaque tour"""
        net, v = self.net, self.v
        f = (f * v("densite") * .01 + v("evolution") / 360 + self.tour("vitesse", .1)).fract()
        arrets = ARRETS[self.opt["palette"]]
        if not arrets:                                  # les quatre couleurs du calque, l'une dans l'autre
            q, c = f * 4, [self.col(k) for k in "abcda"]
            out = c[0]
            for k in range(4):
                out = net.mix(q.span(k, k + 1, True).v, out, c[k + 1])
            return out
        return rampe(net, f, arrets)

    def palette_ouverte(self, f):
        """La même, d'un bout à l'autre : du plus sombre au plus clair, sans revenir au départ"""
        net, arrets = self.net, ARRETS[self.opt["palette"]]
        if arrets:
            L = sorted((sum(int(c[k:k + 2], 16) * p for k, p in ((0, .3), (2, .6), (4, .1))), c) for _p, c in arrets)
            return rampe(net, f, tuple((k / (len(L) - 1), c) for k, (_y, c) in enumerate(L)), False)
        q, out = f * 3, self.col("a")
        for k in range(3):
            out = net.mix(q.span(k, k + 1).v, out, self.col("bcd"[k]))
        return out

    def relief(self, h, hx, hy, c, bord):
        """Éclaire une couleur comme une pente. h, hx, hy : la hauteur ici, un pixel à droite, un pixel plus bas. bord(h, pente) : à combien de pixels est le bord"""
        net, v = self.net, self.v
        gx, gy, t = hx - h, hy - h, v("lumiere").rad()
        if self.opt["relief"] == 2:                     # un fil là où tout change trop vite : sa largeur reste en pixels
            d = bord(h, dist(gx, gy).least(1e-9))
            return net.mix((1 - d.span(v("epais") * .6, v("epais") * 1.2, True)).v, c, self.col("fil"))
        k = v("bosse") * .01
        fort = k * 1.3 / (dist(gx, gy) + .0015)         # la pente compte plus que sa raideur : les grandes plages douces ont du relief aussi
        gx, gy = gx * fort, gy * fort
        long = (gx * gx + gy * gy + 1).root()
        pente = (gx * t.sin() - gy * t.cos()) / long    # de -1 (à l'ombre) à 1 (face à la lumière)
        out = times(net, c, 1 + pente.most(0) * .85 + pente.least(0) * .55)
        return net.vec("ADD", out, fx_plus.grey(net, (pente.least(0) ** 6) * .35 * k.most(1)))

    def eclaire(self, hauteur, h, c, bord):
        """hauteur(x, y) refait la fractale à côté : seulement si l'aspect le demande"""
        if not self.opt.get("relief"):
            return c
        return self.relief(h, hauteur(*self.place(1, 0)), hauteur(*self.place(0, 1)), c, bord)

    def sortie(self, c, vu=None):
        """Pose la couleur sur le calque. vu : ce qui n'est pas transparent, de 0 à 1"""
        net, L, k = self.net, self.L, self.v("opacite") * .01
        out = net.mix(k.v, L.src, c)
        return (out, L.a) if vu is None else (out, L.a * (1 - (1 - vu) * k))


def rampe(net, f, arrets, boucle=True):
    n = net("ShaderNodeValToRGB", {0: f.v})
    e = n.color_ramp.elements
    arrets = (*arrets, (1, arrets[0][1])) if boucle else arrets
    while len(e) < len(arrets):
        e.new(.5)
    for q, (p, c) in zip(sorted(e, key=lambda q: q.position), arrets):
        q.position = p
    for q, (_p, c) in zip(e, arrets):
        q.color = (*(lineaire(int(c[k:k + 2], 16) / 255) for k in (0, 2, 4)), 1)
    return n.outputs[0]


def lineaire(x):
    return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4


def depart(o, i, kind):
    """À la pose : la fractale se place au milieu du calque, et le remplit"""
    from .comp import PX
    from .fx_cadre import frame
    from .fx_pile import prop
    x0, y0, x1, y1 = (v * PX for v in frame(o))
    w, h = max(1.0, x1 - x0), max(1.0, y1 - y0)
    put = lambda k, v: o.__setitem__(prop(i, k), round(float(v), 2))
    if kind != "bruit":                                 # chez lui, X et Y font défiler
        put("x", (x0 + x1) / 2), put("y", -(y0 + y1) / 2)
    if kind in ("fracgeo", "frac3d"):
        put("taille", max(4, min(w, h) * (.44 if kind == "fracgeo" else .46)))
    elif kind == "bruit":
        put("taille", max(4, min(w, h) * .45))
    else:
        from math import log2
        put("zoom", log2(max(w * .6, h) / {"fractale": 800, "newton": 900, "lyapunov": 260, "apollon": 900}[kind]))


def range_(kind, calcul):
    from .fx_lecture import range_ as pose_
    f = lambda L: calcul(Fractale(L, kind))
    pose_(kind, f, effets=False, forme=f)
    fx_plus.POSES[kind] = lambda o, i: depart(o, i, kind)
