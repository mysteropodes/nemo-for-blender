"""Les guides du dessin image par image, comme dans la fenêtre flottante de Nemo : perspective, symétrie, règle courbe, trait prédictif.
Tout se compte en pixels de la compo, (0, 0) en haut à gauche. Rien de ceci ne se voit au rendu."""
import math
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatVectorProperty, IntProperty, PointerProperty
from . import cadrage_ui, guides_decor, guides_vue

PERSP, RING, SYM, CURVE = "FFC850", "FF9664", "E65AC8", "3FD0B4"      # les couleurs de Nemo
CONE = 30                                               # au-delà de cet angle, le trait ignore l'axe
SNAP = 6                                                # l'outil Ligne s'accroche en deçà
ALL = ("persp", "sym", "curve")
PLACES = ("v1", "v2", "v3", "s0", "s1", "c0", "c1", "c2", "c3")
P2 = lambda: FloatVectorProperty(size=2)


class Flot(bpy.types.PropertyGroup):
    done: BoolProperty()                                # les poignées ont une place
    persp: BoolProperty(name="Perspective")
    cadre: BoolProperty(name="Cadres de caméra", update=lambda f, _c: cadrage_ui.prepare(f.id_data))
    pmode: EnumProperty(name="Points de fuite", items=[("1", "1 point", ""), ("2", "2 points", ""), ("3", "3 points", "")], update=lambda f, c: reset(f, c.scene, "persp"))
    force: IntProperty(name="Force", default=55, min=5, max=100)
    lock: BoolProperty(name="Verrou")
    rays: BoolProperty(name="Rayons")
    v1: P2()
    v2: P2()
    v3: P2()
    sym: BoolProperty(name="Symétrie")
    smode: EnumProperty(name="Axe", items=[("V", "Vertical", ""), ("H", "Horizontal", ""), ("FREE", "Libre", ""), ("RADIAL", "Mandala", "")])
    sectors: IntProperty(name="Secteurs", default=6, min=2, max=24)
    extend: BoolProperty(name="Prolonger", default=True)
    s0: P2()
    s1: P2()
    curve: BoolProperty(name="Règle courbe")
    ckind: EnumProperty(name="Forme", items=[("LINE", "Ligne droite", ""), ("ELLIPSE", "Ellipse", ""), ("CURVE", "Pistolet", "")], update=lambda f, c: reset(f, c.scene, "curve"))
    c0: P2()
    c1: P2()
    c2: P2()
    c3: P2()
    predict: BoolProperty(name="Trait prédictif")
    multi: BoolProperty(name="Plusieurs images")
    scope: EnumProperty(name="Images", items=[("CELLS", "Cases choisies", ""), ("ALL", "Tout le calque", "")])
    shadow: BoolProperty(name="Pinceau d'ombre")
    rempli: BoolProperty(name="Remplir en dessinant", description="Le geste se remplit de la couleur de Fond, sous son contour", update=lambda f, _c: None if f.rempli or f.contour else setattr(f, "contour", True))
    contour: BoolProperty(name="Dessiner le contour", description="Éteint, seule la forme remplie est posée", default=True, update=lambda f, _c: None if f.rempli or f.contour else setattr(f, "rempli", True))
    tint: IntProperty(default=0, min=0, max=5)
    marks: BoolProperty(name="Montrer", default=True)
    step: IntProperty(name="Pas", default=100, min=4, max=500)
    look: EnumProperty(name="Filtre de vue", items=[("NONE", "Couleurs", ""), ("GRAY", "Valeurs", ""), ("HARD", "Contraste", ""), ("DARK", "Sombre", "")], options={"SKIP_SAVE"})


def size(s):
    return s.render.resolution_x, s.render.resolution_y


def reset(f, s, what=""):
    """Remet les poignées d'un guide à leur place de départ"""
    w, h = size(s)
    x, y = w / 2, h / 2
    if what in ("", "persp") and not guides_decor.remis(s):
        f.v1, f.v2, f.v3 = {"1": ((x, y),) * 3, "2": ((x - .65 * w, y), (x + .65 * w, y), (x, y)), "3": ((x - .6 * w, y - .15 * h), (x + .6 * w, y - .15 * h), (x, y + 1.3 * h))}[f.pmode]
    if what in ("", "sym"):
        f.s0, f.s1 = (x, y), (x + .2 * h, y - .3 * h)
    if what in ("", "curve"):
        r = .35 * h
        L = {"LINE": ((x - r, y), (x + r, y)), "ELLIPSE": ((x, y), (x + .35 * w, y), (x, y - r)), "CURVE": ((x - r, y + r / 2), (x - r / 3, y - r), (x + r / 3, y + r), (x + r, y - r / 2))}[f.ckind]
        f.c0, f.c1, f.c2, f.c3 = (*L, *L[:1] * (4 - len(L)))
    f.done = True


# ---------------------------------------------------------------- poignées
def vanish(f):
    """Les points de fuite en service"""
    return [np.array(p) for p in (f.v1, f.v2, f.v3)[:int(f.pmode)]]


def handles(f, able=ALL):
    """[(nom, place, couleur)] des poignées visibles. able : les guides que l'outil en cours connaît"""
    out = cadrage_ui.poignees(f.id_data) if f.cadre else []
    if f.persp and "persp" in able and guides_decor.allume(f.id_data):
        out += guides_decor.poignees(f.id_data) + guides_vue.poignees(f.id_data)
    elif f.persp and "persp" in able:
        V = vanish(f)
        out += [(f"v{i + 1}", tuple(v), RING) for i, v in enumerate(V)]
        if len(V) > 1:
            out.append(("horizon", tuple((V[0] + V[1]) / 2), PERSP))
    if f.sym and "sym" in able:
        out.append(("s0", tuple(f.s0), SYM))
        if f.smode == "FREE":
            out.append(("s1", tuple(f.s1), SYM))
    if f.curve and "curve" in able:
        n = {"LINE": 2, "ELLIPSE": 3, "CURVE": 4}[f.ckind]
        out += [(f"c{i}", tuple(getattr(f, f"c{i}")), CURVE) for i in range(n)]
        if f.ckind != "ELLIPSE":
            out.append(("curve", tuple(ruler(f)[0][len(ruler(f)[0]) // 2]), CURVE))
    return out


def prise(f):
    """La main prend une poignée : de quoi tout remettre comme avant"""
    return [(k, tuple(getattr(f, k))) for k in PLACES], guides_decor.prise(f.id_data), cadrage_ui.prise(f.id_data)


def rend(f, old):
    for k, v in old[0]:
        setattr(f, k, v)
    guides_decor.rend(f.id_data, old[1])
    cadrage_ui.rend(f.id_data, old[2])


def lache(f, old, stop):
    """La main lâche la poignée. stop : le geste est abandonné"""
    guides_decor.lache(f.id_data, old[1], stop)
    if stop:
        rend(f, old)
        cadrage_ui.suit(f.id_data)


def move(f, name, dx, dy, libre=False):
    """Déplace une poignée, et ce qui tient à elle"""
    if name[0] == "k":
        cadrage_ui.bouge(f.id_data, name, dx, dy)
        return
    if name == "oeil":
        guides_vue.bouge(f.id_data, dx, dy)
        return
    if guides_decor.allume(f.id_data) and (name[0] in "vdgf" or name == "horizon"):
        guides_decor.bouge(f.id_data, name, dx, dy, libre)
        return
    old = {k: np.array(getattr(f, k)) for k in PLACES}
    d = np.array((dx, dy))
    group = {"horizon": ("v1", "v2", "v3"), "s0": ("s0", "s1"), "curve": ("c0", "c1", "c2", "c3")}.get(name, (name,))
    if name == "c0" and f.ckind == "ELLIPSE":
        group = ("c0", "c1", "c2", "c3")
    for k in group:
        setattr(f, k, old[k] + d)
    if name in ("c1", "c2") and f.ckind == "ELLIPSE":   # les deux rayons restent d'équerre
        a, b = old["c1"] - old["c0"], old["c2"] - old["c0"]
        if name == "c1":
            a, r = a + d, np.linalg.norm(b)
            f.c2 = old["c0"] + np.array((a[1], -a[0])) / max(np.linalg.norm(a), 1e-6) * r
        else:
            u = np.array((a[1], -a[0])) / max(np.linalg.norm(a), 1e-6)
            f.c2 = old["c0"] + u * max(4, abs(float((b + d) @ u)))


# ---------------------------------------------------------------- perspective
def axes(f, a):
    """Les directions possibles depuis un point : vers chaque point de fuite, et les parallèles au tableau"""
    if guides_decor.allume(f.id_data):
        return [q for q, _c in guides_decor.branches(f.id_data, a)]
    out = [v - a for v in vanish(f)]
    out += {"1": [np.array((0., 1.)), np.array((1., 0.))], "2": [np.array((0., 1.))]}.get(f.pmode, [])
    return [q / np.linalg.norm(q) for q in out if np.linalg.norm(q) > 1e-6]


def branches(f, a):
    """Les mêmes, chacune avec sa couleur"""
    return guides_decor.branches(f.id_data, a) if guides_decor.allume(f.id_data) else [(d, RING if i < int(f.pmode) else PERSP) for i, d in enumerate(axes(f, a))]


def nearest(A, d):
    """(axe, écart en degrés) de la direction d"""
    n = np.linalg.norm(d)
    L = [(math.degrees(math.acos(min(1, abs(float(q @ d)) / n))), i) for i, q in enumerate(A)] if n > 1e-9 else []
    return (A[min(L)[1]], min(L)[0]) if L else (None, 90)


def lean(A, a, p, force):
    """Le trait commencé en a penche vers la fuite la plus proche. 1 : droit à la règle"""
    d = p - a
    if np.linalg.norm(d) < 4:
        return p
    q, gap = nearest(A, d)
    if q is None or gap >= CONE and force < 1:
        return p
    k = 1 if force >= 1 else (1 - gap / CONE) * force
    return p + (a + q * float(d @ q) - p) * k


def straight(A, a, b, force):
    """L'outil Ligne : accroché à l'axe quand il en est proche"""
    q, gap = nearest(A, b - a)
    return a + q * float((b - a) @ q) if q is not None and (gap < SNAP or force >= 1) else b


# ---------------------------------------------------------------- symétrie
def axis(f):
    d = {"V": (0., 1.), "H": (1., 0.)}.get(f.smode)
    d = np.array(d) if d else np.array(f.s1) - np.array(f.s0)
    return np.array(f.s0), d / max(np.linalg.norm(d), 1e-9)


def copies(f):
    """[(matrice, décalage)] : une par copie du trait"""
    o, d = axis(f)
    if f.smode == "RADIAL":
        L = [np.array(((math.cos(t), -math.sin(t)), (math.sin(t), math.cos(t)))) for t in (2 * math.pi * k / f.sectors for k in range(1, f.sectors))]
    else:
        L = [2 * np.outer(d, d) - np.eye(2)]
    return [(m, o - m @ o) for m in L]


def cut(f, P):
    """(points gardés, dernier point) quand un miroir sans « Prolonger » arrête le trait à son axe ; rien s'il ne le croise pas"""
    if f.extend or f.smode == "RADIAL" or len(P) < 2:
        return None
    o, d = axis(f)
    h = (P - o) @ np.array((-d[1], d[0]))
    first = next((v for v in h if abs(v) > .5), 0)
    i = next((i for i in range(1, len(h)) if h[i] * first < 0), None)
    if i is None:
        return None
    t = h[i - 1] / (h[i - 1] - h[i]) if h[i - 1] != h[i] else 0
    return i + 1, P[i - 1] + (P[i] - P[i - 1]) * t


# ---------------------------------------------------------------- règle courbe
def ruler(f):
    """(points, fermée) de la règle"""
    a, b, c, d = (np.array(q) for q in (f.c0, f.c1, f.c2, f.c3))
    if f.ckind == "LINE":
        return a + (b - a) * np.linspace(0, 1, 65)[:, None], False
    if f.ckind == "ELLIPSE":
        t = np.linspace(0, 2 * math.pi, 161)[:-1, None]
        return a + (b - a) * np.cos(t) + (c - a) * np.sin(t), True
    t = np.linspace(0, 1, 129)[:, None]
    # la courbe passe par ses quatre points : plus facile à poser que des poignées
    q1, q2 = (-5 * a + 18 * b - 9 * c + 2 * d) / 6, (2 * a - 9 * b + 18 * c - 5 * d) / 6
    return a * (1 - t) ** 3 + 3 * q1 * t * (1 - t) ** 2 + 3 * q2 * t * t * (1 - t) + d * t ** 3, False


def touch(R, closed, p):
    """(distance, rang, point) : l'endroit de la règle le plus proche"""
    A, B = (R, np.roll(R, -1, 0)) if closed else (R[:-1], R[1:])
    d = B - A
    t = np.clip(((p - A) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
    Q = A + d * t[:, None]
    i = int(np.argmin(np.linalg.norm(Q - p, axis=1)))
    return float(np.linalg.norm(Q[i] - p)), i + float(t[i]), Q[i]


def follow(R, closed, i, j):
    """Les points de la règle entre deux rangs, par le plus court"""
    n = len(R)
    if closed and abs(j - i) > n / 2:
        j += n if j < i else -n
    L = range(math.floor(i) + 1, math.ceil(j)) if j > i else range(math.ceil(i) - 1, math.floor(j), -1)
    return [R[k % n] for k in L]


# ---------------------------------------------------------------- trait prédictif
def even(P, n):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    t = np.linspace(0, d[-1], n)
    return np.c_[np.interp(t, d, P[:, 0]), np.interp(t, d, P[:, 1])]


def guess(P):
    """(points, fermé) de la forme nette que le trait voulait être ; rien si ce n'en est pas une"""
    keep = np.r_[True, np.linalg.norm(np.diff(P, axis=0), axis=1) > 1e-6] if len(P) else np.zeros(0, bool)
    P = P[keep]
    if len(P) < 2:
        return None
    L = float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())
    if L < 40:
        return None
    Q = even(P, 64)
    d = Q[-1] - Q[0]
    n = float(np.linalg.norm(d))
    if n > .5 * L and np.abs(d[0] * (Q[:, 1] - Q[0, 1]) - d[1] * (Q[:, 0] - Q[0, 0])).max() / n < .04 * n:
        return Q[0] + d * np.linspace(0, 1, 16)[:, None], False
    if n > .18 * L:
        return None
    lo, hi = Q.min(0), Q.max(0)
    c, r = (lo + hi) / 2, np.maximum((hi - lo) / 2, 1e-6)
    t = np.linspace(0, 2 * math.pi, 65)[:-1, None]
    oval, (box, off) = c + r * np.c_[np.cos(t), np.sin(t)], rectangle(Q)
    if np.linalg.norm((Q - c) / r, axis=1).std() < .09 and sum(touch(oval, True, q)[0] for q in Q) / len(Q) < off:
        return oval, True
    sharp = .2 * min(np.linalg.norm(box[1] - box[0]), np.linalg.norm(box[2] - box[1]))
    met = all(np.linalg.norm(Q - q, axis=1).min() < sharp for q in box)     # un trait arrondi passe loin des coins
    return (box, True) if met and off < .012 * L else None


def framed(Q, turn):
    """Le rectangle tourné de cet angle qui longe le trait, et leur écart moyen"""
    a = np.array((math.cos(turn), math.sin(turn)))
    M = np.array((a, (-a[1], a[0])))
    X = Q @ M.T
    lo, hi = X.min(0), X.max(0)
    near = .12 * (hi - lo).min()
    lo, hi = (np.array([X[abs(X[:, k] - e[k]) <= near, k].mean() for k in (0, 1)]) for e in (lo, hi))     # le bord, sans le tremblement
    d = np.abs(X - (lo + hi) / 2) - (hi - lo) / 2
    off = np.where((d > 0).any(1), np.linalg.norm(np.maximum(d, 0), axis=1), -d.max(1))
    return np.array([(x, y) for x, y in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]) @ M, float(off.mean())


def rectangle(Q):
    """(les quatre coins du rectangle le plus proche de la boucle, leur écart moyen) ; presque droit, il devient droit"""
    turn = min((math.radians(k) for k in range(-45, 45, 2)), key=lambda q: framed(Q, q)[1])
    turn = min((turn + math.radians(k / 4) for k in range(-6, 7)), key=lambda q: framed(Q, q)[1])
    return framed(Q, 0. if abs(turn) < math.radians(8) else turn)


# ---------------------------------------------------------------- dessin
def dash(p, a, b, col, w, on=6, off=5):
    n = math.dist(a, b)
    if n < 1:
        return
    k, d = 0, ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
    while k < n:
        e = min(n, k + on)
        p.line([(a[0] + d[0] * k, a[1] + d[1] * k), (a[0] + d[0] * e, a[1] + d[1] * e)], col, w)
        k = e + off


def within(a, b, box):
    """La partie du segment qui tombe dans la vue : une fuite peut être très loin"""
    t0, t1, d = 0.0, 1.0, (b[0] - a[0], b[1] - a[1])
    for i in (0, 1):
        for edge, side in ((box[i], 1), (box[i + 2], -1)):
            q, r = (a[i] - edge) * side, d[i] * side
            if abs(r) < 1e-9:
                if q < 0:
                    return None
            elif r > 0:
                t0 = max(t0, -q / r)
            else:
                t1 = min(t1, -q / r)
    return ((a[0] + d[0] * t0, a[1] + d[1] * t0), (a[0] + d[0] * t1, a[1] + d[1] * t1)) if t0 < t1 else None


def draw(p, f, at, box, u, rgb, able=ALL):
    """Les lignes des guides. at : pixels de la compo → écran ; box : la vue"""
    def seg(a, b, col, w, dots=False):
        q = within(at(a), at(b), box)
        if q:
            dash(p, *q, col, w, u(6), u(5)) if dots else p.line(q, col, w)

    def through(o, d, col, w, dots=False):
        seg(o - d * 2e4, o + d * 2e4, col, w, dots)
    if f.persp and "persp" in able and guides_decor.allume(f.id_data):
        guides_decor.dessine(p, f.id_data, at, box, u, rgb, within, dash)
    elif f.persp and "persp" in able:
        V, amber = vanish(f), rgb(PERSP)[:3]
        hz = V[1] - V[0] if len(V) > 1 else np.array((1., 0.))
        through(V[0], hz / max(np.linalg.norm(hz), 1e-6), amber + (.55,), u(1))
        if len(V) == 3:
            for v in V[:2]:
                seg(v, V[2], amber + (.35,), u(1))
        else:
            for v in V:
                through(v, np.array((0., 1.)), amber + (.35,), u(1), True)
        if f.rays:
            for v in V:
                for k in range(24):
                    t = math.pi * k / 12
                    seg(v, v + np.array((math.cos(t), math.sin(t))) * 2e4, amber + (.16,), u(1))
    if f.sym and "sym" in able:
        o, d = axis(f)
        pink = rgb(SYM)[:3] + (.7,)
        if f.smode == "RADIAL":
            for k in range(f.sectors):
                t = 2 * math.pi * k / f.sectors - math.pi / 2
                seg(o, o + np.array((math.cos(t), math.sin(t))) * 2e4, pink[:3] + (.45,), u(1), True)
        else:
            through(o, d, pink, u(1), True)
    if f.curve and "curve" in able:
        R, closed = ruler(f)
        p.line([at(q) for q in R], rgb(CURVE)[:3] + (.85,), u(1.5), closed)
    if f.cadre:
        cadrage_ui.dessine(p, f.id_data, at, u, rgb, dash)


def register():
    guides_decor.remet[:] = [reset]
    bpy.utils.register_class(Flot)
    bpy.types.Scene.ak_flot = PointerProperty(type=Flot)


def unregister():
    del bpy.types.Scene.ak_flot
    bpy.utils.unregister_class(Flot)
