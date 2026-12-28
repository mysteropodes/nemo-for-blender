"""Éditeur de graphes dans la timeline : la liste de calques et de propriétés reste à gauche, les barres laissent la place aux courbes.
Valeur ou vitesse comme dans After, une couleur par axe et des courbes libres comme dans Blender. Ici : ce qu'on montre et comment. Les gestes sont dans graph_edit."""
import math
from bisect import bisect_left
import bpy
import gpu
from bpy.props import BoolProperty, EnumProperty
from gpu_extras.batch import batch_for_shader
from . import ancre, decor_marques, decor_objets, encres, fx_pile, index, keylabels, reperes, sound, source_text, temps_video, trace, traj, traj_cles, valeurs
from .caches import family, owner
from .gfx import clip, width
from .reperes import T
from .style import ACCENT, ACCENT_HI, BG, DIM, PANEL2, PANEL3, TEXT, rgb

AXES = ("F2696B", "7CD069", "5C9DFF", "C89BFF")        # X, Y, Z et W, ou rouge, vert, bleu et alpha
ALONE = ("B99AFF", "F2B84B", "45CFC3", "FF8CC3", "A5D750", "6FA8FF", "FF9566")
UNITS = {"location": " px", "scale": " %", reperes.ROT: "°", reperes.OPA: " %", temps_video.PATH: " s", sound.PATH: " dB", ancre.PATH: " px"}
MOST = 24                                              # courbes affichées à la fois
picks = []                                             # propriétés choisies dans la liste : (calque, propriété, composante) ; vide = toutes celles des calques choisis
span = {}                                              # {compo: (bas, haut)} hauteur affichée quand le zoom n'est pas automatique
hold = [False]                                         # pendant un geste, la hauteur ne bouge pas
hover = None                                           # zone sous la souris : (nom, x, y, texte)
_shader = None


def on(context):
    s = context.scene
    return bool(T()) and s.ak_graph and not s.ak_2d and T().is_open(context)


# ---------------------------------------------------------------- quoi montrer
def affine(o, p, i):
    """Valeur affichée = a × valeur de Blender + b"""
    if i is not None and reperes.ae(o, p):
        b = valeurs.to_ae(o, p, i, 0.0)
        return valeurs.to_ae(o, p, i, 1.0) - b, b
    return (180 / math.pi if T().in_degrees(p) else 1.0), 0.0


class Keys:
    """Les clés d'une courbe, lues d'un coup : une courbe calculée peut en avoir des milliers"""

    def __init__(self, fc):
        K = fc.keyframe_points
        n = len(K)

        def get(a, k=1):
            v = [0.0] * (n * k)
            K.foreach_get(a, v)
            return v
        c, l, r = (get(a, 2) for a in ("co", "handle_left", "handle_right"))
        self.n, self.x, self.y = n, c[::2], c[1::2]
        self.hx, self.hy = {-1: l[::2], 1: r[::2]}, {-1: l[1::2], 1: r[1::2]}
        self.sel, self.back = [bool(v) for v in get("select_control_point")], get("back")
        self.kind = [int(v) for v in get("interpolation")]                  # 0 maintien, 1 droite, 2 Bézier, au-delà : courbes toutes faites

    def at(self, f):
        i = bisect_left(self.x, f - .01)
        return i if i < self.n and abs(self.x[i] - f) < .01 else None


class Line:
    """Une courbe : une seule composante en valeur ; en vitesse, la position compte pour une seule, comme dans After"""

    def __init__(self, o, p, parts, color, name, all_):
        self.o, self.p, self.parts, self.color, self.name = o, p, parts, color, name        # parts : [(courbe, a, b)]
        self.key = o.name, p, parts[0][0].array_index
        self.all = all_                                 # toutes les composantes que le temps lie
        self.vraie = self.unit = "" if p == "location" and decor_marques.ailleurs(o) else UNITS.get(p, "")      # l'unité dite, même quand le graphe normalise. Un objet 3D se place en unités de sa scène
        self.off, self.mul = 0.0, 1.0
        self.path = p == "location" and traj_cles.on(o)      # chemin courbe : la vitesse se compte le long de la trajectoire
        self.fresh()

    def fresh(self):
        self.K, self.P = [Keys(fc) for fc, _a, _b in self.parts], None
        self.M = traj.model(self.o) if self.path else None
        self.bow = next((d for d in self.o.animation_data.drivers if d.data_path == traj.OFF and d.array_index == self.key[2]), None) if self.path else None

    def value(self, v, k=0):
        _f, a, b = self.parts[k]
        return (a * v + b - self.off) * self.mul

    def raw(self, y, k=0):
        _f, a, b = self.parts[k]
        return (y / self.mul + self.off - b) / a


def shown(context, o):
    """Propriétés d'un calque à dessiner : celles qu'on a choisies, sinon celles qui sont ouvertes, sinon toutes les animées"""
    t = T()
    moving = [p for p in t.animated(o) if p not in (trace.PATH, source_text.PATH, index.PATH, encres.PATH) and any(len(fc.keyframe_points) for fc in t.curves_for(o, p))]
    mine = [(p, ci) for n, p, ci in picks if n == o.name and p in moving]
    if mine:
        return mine
    if any(context.scene.objects.get(n) and owner(context.scene.objects[n]).select_get() for n, _p, _c in picks):
        return []
    opened = [p for p in t.shown(o) if p in moving]
    return [(p, None) for p in opened or moving]


def lines(context):
    t, sc, out, n = T(), context.scene, [], 0
    objs = [o for o in family(decor_objets.choisis(context)) if not o.hide_select]
    speed = sc.ak_graph_kind == "SPEED"
    for o in objs:
        for p, ci in shown(context, o):
            fcs = [fc for fc in sorted(t.curves_for(o, p, ci), key=lambda f: f.array_index) if len(fc.keyframe_points)]
            vec = len(t.curves_for(o, p)) > 1 or t.splits(o, p)
            if reperes.ae(o, p) or p == ancre.PATH:
                keep = reperes.comps(o, p)
                fcs = [fc for fc in fcs if fc.array_index in keep]
                vec = len(keep) > 1
            joint = [] if p in t.split_of(o) else fcs
            label = (o.name + " · " if len(objs) > 1 else "") + fx_pile.label(o, p)
            parts = [(fc, *affine(o, p, fc.array_index if vec or reperes.ae(o, p) else None)) for fc in fcs]
            if speed and p == "location" and len(parts) > 1:
                out.append(Line(o, p, parts, ALONE[n % len(ALONE)], label, joint))
                n += 1
                continue
            for q in parts:
                if vec:
                    out.append(Line(o, p, [q], AXES[q[0].array_index % 4], label + " " + ("RVBA" if p.startswith('["fx') else "XYZW")[q[0].array_index % 4], joint or [q[0]]))
                else:
                    out.append(Line(o, p, [q], ALONE[n % len(ALONE)], label, [q[0]]))
                    n += 1
    out = out[:MOST]
    if sc.ak_graph_norm and not speed:                 # chaque courbe occupe toute la hauteur
        for l in out:
            v = [l.value(y) for y in l.K[0].y]
            lo, hi = min(v), max(v)
            l.off, l.mul, l.unit = (lo, 1 / (hi - lo), "") if hi - lo > 1e-6 else (lo - .5, 1.0, "")
    return out


def tints(L):
    """{(calque, propriété, composante): couleur}, pour repérer les courbes dans la liste"""
    out = {}
    for l in L:
        for fc, *_q in l.parts:
            out[l.o.name, l.p, fc.array_index] = l.color
    return out


# ---------------------------------------------------------------- vitesse et poignées
def fps(sc):
    return sc.render.fps / (sc.render.fps_base or 1)


def slope(fc, K, i, side):
    """Pente de la courbe juste avant (-1) ou juste après (1) sa clé i, par image"""
    j = i + side
    if not 0 <= j < K.n:
        return 0.0
    x, y, kind = K.x[i], K.y[i], K.kind[min(i, j)]
    if kind == 0:
        return 0.0
    if kind == 1:
        return (K.y[j] - y) / max(abs(K.x[j] - x), 1e-6) * side
    if kind == 2 and abs(K.hx[side][i] - x) > 1e-3:
        return (K.hy[side][i] - y) / (K.hx[side][i] - x)
    e = .02 * side
    return (fc.evaluate(x + e) - fc.evaluate(x)) / e


def rate(l, S, sc):
    """Pentes des composantes → vitesse affichée, par seconde"""
    v = [a * s * fps(sc) for (_f, a, _b), s in zip(l.parts, S)]
    return math.hypot(*v) if len(v) > 1 else v[0]


def speed_at(l, f, side, sc):
    if l.M and len(l.parts) > 1:
        return traj.pace(l.o, f, side, l.M) * abs(l.parts[0][1]) * fps(sc)
    S = []
    for (fc, _a, _b), K in zip(l.parts, l.K):
        i = K.at(f)
        S.append(slope(fc, K, i, side) if i is not None else (fc.evaluate(f + .05) - fc.evaluate(f - .05)) / .1)
    return rate(l, S, sc)


def points(l, sc):
    """[(image, hauteur à gauche, hauteur à droite, [(courbe, rang)], choisie, couleur d'étiquette)]"""
    if l.P is not None:
        return l.P
    tag = lambda K, i: keylabels.rank(K.back[i])
    if sc.ak_graph_kind == "VALUE":
        fc, K = l.parts[0][0], l.K[0]
        Y = [l.value(y) for y in K.y]
        l.P = [(K.x[i], Y[i], Y[i], [(fc, i)], K.sel[i], tag(K, i)) for i in range(K.n)]
        return l.P
    at = {}
    for c, K in enumerate(l.K):
        for i, x in enumerate(K.x):
            at.setdefault(round(x, 2), []).append((c, i))
    l.P, first, last = [], min(at), max(at)
    for f, ks in sorted(at.items()):
        a, b = speed_at(l, f, -1, sc), speed_at(l, f, 1, sc)
        l.P.append((f, b if f == first else a, a if f == last else b, [(l.parts[c][0], i) for c, i in ks], any(l.K[c].sel[i] for c, i in ks), max(tag(l.K[c], i) for c, i in ks)))
    return l.P


def handles(l, sc, P):
    """Poignées des clés choisies : [(point, côté, image, hauteur)]"""
    out, of = [], {fc.as_pointer(): K for (fc, _a, _b), K in zip(l.parts, l.K)}
    if l.path and sc.ak_graph_kind == "VALUE":          # comme dans After : la forme se règle sur la compo, l'allure dans le graphe de vitesse
        return out
    for n, (f, ya, yb, ks, sel, _c) in enumerate(P):
        if not sel:
            continue
        for side in (-1, 1):
            best = None
            for fc, i in ks:
                K, j = of[fc.as_pointer()], i + side
                if 0 <= j < K.n and K.kind[min(i, j)] == 2:
                    x = max(K.x[j], K.hx[side][i]) if side < 0 else min(K.x[j], K.hx[side][i])
                    if best is None or abs(x - f) > abs(best[0] - f):
                        best = x, l.value(K.hy[side][i]) if sc.ak_graph_kind == "VALUE" else ya if side < 0 else yb
            if best:
                out.append((n, side, *best))
    return out


def samples(l, sc, f0, f1, step):
    """La courbe entre deux images : [(avant, pendant ou après les clés, [(image, hauteur)])]. Elle passe exactement par chaque clé"""
    val = sc.ak_graph_kind == "VALUE"
    at = sorted({round(x, 3) for K in l.K for x in K.x})
    a, z = at[0], at[-1]
    cuts = [f0, *(f for f in at if f0 < f < f1), f1]
    out = []
    for p, q in zip(cuts, cuts[1:]):
        n = max(1, int((q - p) / step))
        F = [p + (q - p) * i / n for i in range(n + 1)]
        if val:
            fc, K = l.parts[0][0], l.K[0]
            i = K.at(p)
            pts = [(f, l.value(fc.evaluate(f) + (l.bow.evaluate(f) if l.bow else 0))) for f in F]
            if i is not None and K.kind[i] == 0:        # maintien : palier, puis marche
                pts = [(p, pts[0][1]), (q, pts[0][1]), (q, pts[-1][1])]
        else:
            pts = [(f, speed_at(l, f, 1 if f == p else -1, sc) if f in (p, q) or l.M and len(l.parts) > 1 else rate(l, [(fc.evaluate(f + .05) - fc.evaluate(f - .05)) / .1 for fc, _a, _b in l.parts], sc)) for f in F]
        zone = -1 if q <= a + .01 else 1 if p >= z - .01 else 0
        if out and out[-1][0] == zone:
            out[-1][1].extend(pts)
        else:
            out.append((zone, pts))
    return out


# ---------------------------------------------------------------- repère
def late(context):
    """Les courbes d'une compo posée plus tard s'écrivent au temps de la timeline. Des calques décalés différemment restent au leur"""
    t = T()
    D = {t.late(o, p) for o in family(decor_objets.choisis(context)) if not o.hide_select for p, _ci in shown(context, o)}
    return D.pop() if len(D) == 1 else 0


class View:
    """Passage des images et des valeurs aux pixels"""

    def __init__(self, context, L=None, S=None):
        t, self.region, sc = T(), context.region, context.scene
        self.y0, self.y1 = t.foot(self.region)[1], t.marker_band(self.region)[0]
        self.late = d = late(context)
        self.X = lambda f: t.x_of(self.region, f, d)
        self.F = lambda x: self.region.view2d.region_to_view(x, 0)[0] - d
        if S is not None and sc.ak_graph_auto and not hold[0] or sc.name not in span:
            span[sc.name] = fit(L or [], S or [], sc)
        self.lo, self.hi = span[sc.name]
        self.k = (self.y1 - self.y0) / max(self.hi - self.lo, 1e-9)

    def Y(self, v):
        return self.y0 + (v - self.lo) * self.k

    def V(self, y):
        return self.lo + (y - self.y0) / self.k


def fit(L, S, sc):
    """Hauteur qui montre toutes les courbes et les poignées, avec de l'air autour"""
    v = [y for s in S for _z, part in s for _f, y in part]
    for l in L:
        P = points(l, sc)
        v += [y for q in P for y in q[1:3]] + [h[3] for h in handles(l, sc, P)]
    v = [y for y in v if math.isfinite(y)]
    if not v:
        return -1.0, 1.0
    lo, hi = min(v), max(v)
    d = hi - lo
    if d < 1e-4:
        d = max(1.0, abs(hi) * .2)
        lo, hi = lo - d / 2, hi + d / 2
    return lo - d * .13, hi + d * .13


def nice(d):
    """Pas rond juste au-dessus de d"""
    e = 10 ** math.floor(math.log10(max(d, 1e-9)))
    return next(e * m for m in (1, 2, 5, 10) if e * m >= d * .999)


def number(v, unit="", step=None):
    n = 0 if step and step >= 1 or not step and abs(v) >= 1000 else 1 if not step or step >= .1 else 2 if step >= .01 else 3
    return reperes.fr(v, n) + unit


# ---------------------------------------------------------------- dessin
def stroke(pts, color, w):
    """Ligne brisée lissée, en un seul envoi"""
    global _shader
    if len(pts) < 2:
        return
    if _shader is None:
        _shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    b = batch_for_shader(_shader, "LINE_STRIP", {"pos": [(x, y, 0) for x, y in pts]})
    gpu.state.blend_set("ALPHA")
    _shader.bind()
    _shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
    _shader.uniform_float("lineWidth", w)
    _shader.uniform_float("color", color)
    b.draw(_shader)


def box(context, v, L):
    """Boîte autour des clés choisies, à partir de deux instants : (x0, y0, x1, y1)"""
    sc, X, Y = context.scene, [], []
    if not sc.ak_graph_box:
        return None
    for l in L:
        for f, a, b, _k, sel, _c in points(l, sc):
            if sel:
                X.append(v.X(f))
                Y += [v.Y(a), v.Y(b)]
    if not X or max(X) - min(X) < 1:
        return None
    d = T().px(9)
    return min(X) - d, min(Y) - d, max(X) + d, max(Y) + d


def draw(context, p, X, y_top, words):
    t, sc, region = T(), context.scene, context.region
    u, w, speed = t.px, region.width, sc.ak_graph_kind == "SPEED"
    L = lines(context)
    d = late(context)
    f0, f1 = region.view2d.region_to_view(0, 0)[0] - d, region.view2d.region_to_view(w, 0)[0] - d
    step = (f1 - f0) / max(w, 1) * (2 if len(L) < 9 else 4)
    S = [samples(l, sc, f0, f1, step) for l in L]
    from . import expr_dessin
    R = expr_dessin.results(context, f0, f1)             # après expression, pour celles dont l'icône est allumée
    v = View(context, L, S + [[(0, c)] for _c, c in R])
    p.rect(0, v.y0, w, v.y1, rgb(PANEL2, .55))
    if not L and not R:
        p.flush()
        some = decor_objets.choisis(context)
        say = "Cliquer sur une propriété animée, dans la liste de gauche" if some and any(t.animated(o) for o in some) else "Ce calque n'a pas d'images clés : cliquer sur un chronomètre pour en poser" if some else "Choisir un calque animé pour voir ses courbes"
        words.append((w / 2 - width(say, u(12)) / 2, (v.y0 + v.y1) / 2, say, u(12), rgb(DIM)))
        return
    # graduations
    gap = nice(u(34) / v.k)
    same = {l.unit for l in L}
    unit = (same.pop() if len(same) == 1 else "") + ("/s" if speed else "")
    n = math.ceil(v.V(v.y0 + u(6)) / gap)
    while v.Y(n * gap) < v.y1 - u(4):
        y = round(v.Y(n * gap))
        p.rect(0, y, w, y + 1, rgb(TEXT, .16 if n == 0 else .055))
        words.append((u(6), y + u(3), number(n * gap, unit, gap), u(9), rgb(DIM, .9)))
        n += 1
    b = box(context, v, L)
    if b:
        p.rect(*b, rgb(ACCENT, .07), u(2), rgb(ACCENT_HI, .55), 1)
    p.flush()
    now, tags = sc.frame_current - d, []
    with clip(0, v.y0, w, v.y1):
        for l, s in zip(L, S):
            col = rgb(l.color)
            for zone, part in s:                        # pâle avant la première clé et après la dernière
                stroke([(v.X(f), v.Y(y)) for f, y in part], col[:3] + (.35 if zone else 1,), u(1.2 if zone else 1.8))
        for c, q in R:
            stroke([(v.X(f), v.Y(y)) for f, y in q], rgb(c, .95), u(1.3))
        for l in L:
            col, P = rgb(l.color), points(l, sc)
            H = [h for h in handles(l, sc, P) if -w < v.X(h[2]) < 2 * w]
            near = [q for q in P if f0 - 1 < q[0] < f1 + 1]
            if len(near) > w / u(7):                    # courbe calculée, une clé tous les deux pixels : seules les clés choisies se voient
                near = [q for q in near if q[4]]
            tight = len(near) > w / u(7)
            for n, side, hx, hy in () if tight else H:
                q = P[n]
                stroke([(v.X(q[0]), v.Y(q[1] if side < 0 else q[2])), (v.X(hx), v.Y(hy))], rgb(TEXT, .8), u(1.1))
            if tight:
                H = []
            for f, ya, yb, _k, sel, tag in near[::1 + int(len(near) * u(4) / w)]:
                x, r = v.X(f), u(3.6)
                for y in {round(v.Y(ya), 1), round(v.Y(yb), 1)}:
                    p.rect(x - r, y - r, x + r, y + r, rgb("FFFFFF") if sel else rgb(keylabels.COLORS[tag - 1][1]) if tag else rgb(BG), u(1), rgb(keylabels.COLORS[tag - 1][1]) if tag and sel else col, u(1.5))
            for _n, _s, hx, hy in H:
                p.dot(v.X(hx), v.Y(hy), u(3.6), rgb(BG), rgb("FFFFFF"), u(1.4))
            y = speed_at(l, now, 1, sc) if speed else l.value(l.parts[0][0].evaluate(now))
            if v.lo < y < v.hi:
                p.dot(v.X(now), v.Y(y), u(3), col)
                real = y / l.mul + l.off
                tags.append([v.Y(y), number(real, l.vraie + ("/s" if speed else "")), col])
        p.flush()
    tags.sort(key=lambda q: q[0])
    for i, q in enumerate(tags):                        # valeurs à la tête de lecture, sans se chevaucher
        if i:
            q[0] = max(q[0], tags[i - 1][0] + u(13))
    x = v.X(now)
    for y, s, col in tags:
        if -u(5) < x < w:
            k = width(s, u(10))
            a = x + u(8) if x + k + u(20) < w else x - k - u(14)
            p.rect(a - u(4), y - u(7), a + k + u(4), y + u(7), rgb(BG, .82), u(3))
            words.append((a, y - u(4), s, u(10), col))
    if hover and hover[3]:
        k = width(hover[3], u(10))
        a, y = min(hover[1] + u(14), w - k - u(12)), hover[2] + u(14)
        p.rect(a - u(6), y - u(6), a + k + u(6), y + u(13), rgb(PANEL3), u(4), rgb(ACCENT_HI, .6), 1)
        words.append((a, y, hover[3], u(10), rgb(TEXT)))


# ---------------------------------------------------------------- réglages
def redraw(self=None, context=None):
    T() and T().redraw()


def toggled(s, context):
    global hover
    hover = None
    span.pop(s.name, None)
    t = T()
    if s.ak_graph and t and context.window:             # les propriétés animées doivent se voir dans la liste
        for o in decor_objets.choisis(context):
            A = [p for p in t.animated(o) if p not in (trace.PATH, source_text.PATH, index.PATH, encres.PATH)]
            if A and not any(p in A for p in t.shown(o)):
                t.show(o, set(t.shown(o)) | set(A))
    redraw()


def refit(s, context):
    span.pop(s.name, None)
    redraw()


def head(l, s):
    """Réglages dans l'en-tête de la timeline"""
    r = l.row(align=True)
    r.prop(s, "ak_graph_kind", expand=True)
    r = l.row(align=True)
    r.prop(s, "ak_graph_auto", text="", icon="AUTO")
    r.operator("nemo_kit.graph_fit", text="", icon="ZOOM_SELECTED").every = False
    r.operator("nemo_kit.graph_fit", text="", icon="ZOOM_ALL").every = True
    r = l.row(align=True)
    r.prop(s, "ak_graph_box", text="", icon="SHADING_BBOX")
    q = r.row(align=True)
    q.enabled = s.ak_graph_kind == "VALUE"
    q.prop(s, "ak_graph_norm", text="", icon="NORMALIZE_FCURVES")


def register():
    S = bpy.types.Scene
    S.ak_graph = BoolProperty(name="Éditeur de graphes", description="Montrer les courbes à la place des barres (Maj+F3)", update=toggled)
    S.ak_graph_kind = EnumProperty(name="Graphe", items=[("VALUE", "Valeur", "Graphe de valeur : la courbe donne la valeur de la propriété"), ("SPEED", "Vitesse", "Graphe de vitesse : la courbe donne la vitesse")], update=refit)
    S.ak_graph_auto = BoolProperty(name="Zoom automatique", description="La hauteur s'ajuste toute seule aux courbes affichées", default=True, update=redraw)
    S.ak_graph_box = BoolProperty(name="Boîte de transformation", description="Encadrer les clés choisies, pour les étirer ensemble dans le temps ou en valeur", default=True, update=redraw)
    S.ak_graph_norm = BoolProperty(name="Même hauteur pour toutes", description="Chaque courbe occupe toute la hauteur : pratique pour comparer une opacité et une position", update=refit)


def unregister():
    global _shader, hover
    _shader = hover = None
    picks.clear()
    span.clear()
    for n in ("ak_graph", "ak_graph_kind", "ak_graph_auto", "ak_graph_box", "ak_graph_norm"):
        delattr(bpy.types.Scene, n)
