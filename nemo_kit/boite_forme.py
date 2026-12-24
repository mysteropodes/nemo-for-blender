"""Le dessin d'une boîte, en nœuds : son contour point par point, d'après son rectangle. Le même contour sert au fond, au trait et à la découpe du texte.
Le point k d'une boîte sait où il est sans regarder les autres : cent boîtes de tailles différentes se dessinent d'un coup."""
import math
from . import boite_table as t
from .fx_plus import N, dist

ROUND, CUT, SCOOP = range(3)                            # un angle : arrondi, coupé, creusé
ARC = 12                                                # facettes d'un angle
SPIKES, PUFFS, EDGE, END = 15, 11, 44, 13               # pointes d'un éclat, bosses d'un nuage, points d'un bord et d'un bout de pinceau
CORNERS = ((1, 1, 1, 1), (1, 1, 0, 0), (0, 0, 1, 1), (1, 0, 0, 1), (0, 1, 1, 0), (1, 0, 1, 0))      # haut gauche, haut droite, bas droite, bas gauche


def pick(net, i, vals):
    """La valeur numéro i"""
    n = net("GeometryNodeIndexSwitch", data_type="FLOAT")
    while len(n.index_switch_items) < len(vals):
        n.index_switch_items.new()
    for s, v in zip([n.inputs[0], *[q for q in n.inputs if q.name.isdigit()]], [i, *vals]):
        net.put(s, v.v if isinstance(v, N) else float(v) if s.type == "VALUE" else v)
    return N(net, n.outputs[0])


def luck(net, who, seed, lo=0.0, hi=1.0):
    """Un nombre au hasard, toujours le même pour le même numéro"""
    v = lambda q: q.v if isinstance(q, N) else q
    return N(net, net("FunctionNodeRandomValue", {"Min": lo, "Max": hi, "ID": v(who), "Seed": v(seed)}, data_type="FLOAT").outputs["Value"])


class Box:
    """Ce qu'il faut savoir d'une boîte pour la dessiner : son rectangle, ses angles, sa pointe"""

    def __init__(self, net, C, x0, y0, x1, y1, r, tip, at, who, seed):
        self.net, self.C, self.x0, self.y0, self.x1, self.y1, self.r, self.tip, self.at, self.who, self.seed = net, C, x0, y0, x1, y1, r, tip, at, who, seed

    def corners(self):
        return [(self.x0, self.y1), (self.x1, self.y1), (self.x1, self.y0), (self.x0, self.y0)]

    def mid(self):
        return (self.x0 + self.x1) * .5, (self.y0 + self.y1) * .5


# ---------------------------------------------------------------- polygones aux angles travaillés
def polygon(b, k, points, weights, how):
    """Le point k d'un polygone dont chaque angle est arrondi, coupé ou creusé ; weights : la part de l'arrondi que prend chaque angle"""
    net, n = b.net, len(points)
    c = (k / (ARC + 1) + 1e-4).floor()
    s = (k - c * (ARC + 1)) / ARC
    c = c.round().v
    turn = lambda L, d: L[d:] + L[:d]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    (px, py), (qx, qy), (sx, sy) = ((pick(net, c, turn(xs, d)), pick(net, c, turn(ys, d))) for d in (0, -1, 1))
    ux, uy, vx, vy = qx - px, qy - py, sx - px, sy - py
    lu, lv = dist(ux, uy).least(1e-6), dist(vx, vy).least(1e-6)
    ux, uy, vx, vy = ux / lu, uy / lu, vx / lv, vy / lv
    cos = (ux * vx + uy * vy).least(-.9999).most(.9999)
    r = b.r * pick(net, c, [float(w) for w in weights]) if len(set(weights)) > 1 else b.r * float(weights[0])
    d = (r * ((1 + cos) / (1 - cos)).root()).most(lu * .5).most(lv * .5)
    ax, ay, bx, by = px + ux * d, py + uy * d, px + vx * d, py + vy * d
    if how == CUT:
        return ax + (bx - ax) * s, ay + (by - ay) * s
    s = 1 - s if how == SCOOP else s
    w = ((1 - cos) * .5).root()                         # une courbe rationnelle : l'arc de cercle exact, quel que soit l'angle
    i, m, j = (1 - s) * (1 - s), 2 * w * s * (1 - s), s * s
    q = i + m + j
    x, y = (ax * i + px * m + bx * j) / q, (ay * i + py * m + by * j) / q
    return (ax + bx - x, ay + by - y) if how == SCOOP else (x, y)


def label(b):
    """Un côté se termine en pointe"""
    (xm, ym), p, (tl, tr, br, bl) = b.mid(), b.tip, b.corners()
    tip = ((xm, b.y1 + p), (b.x1 + p, ym), (xm, b.y0 - p), (b.x0 - p, ym))[b.C["cote"]]
    L = [tl, tr, br, bl]
    L.insert(b.C["cote"] + 1, tip)
    return L


def arrow(b):
    """Une pointe devant, une encoche derrière ; le texte garde sa place entre les deux"""
    (_xm, ym), p = b.mid(), b.tip
    return [(b.x0 - p, b.y1), (b.x1, b.y1), (b.x1 + p, ym), (b.x1, b.y0), (b.x0 - p, b.y0), (b.x0, ym)]


def ribbon(b):
    (_xm, ym), p = b.mid(), b.tip
    return [(b.x0 - p, b.y1), (b.x1 + p, b.y1), (b.x1, ym), (b.x1 + p, b.y0), (b.x0 - p, b.y0), (b.x0, ym)]


def bubble(b):
    """→ (points, part d'arrondi de chacun) : la queue est posée sur un côté, penchée vers le bord le plus proche"""
    p, side, w = b.tip, b.C["cote"], CORNERS[b.C["coins"]]
    flat = side in (0, 2)
    lo, hi = (b.x0, b.x1) if flat else (b.y0, b.y1)
    half = (p * .42).most((hi - lo) * .3)
    c = lo + (hi - lo) * (b.at if flat else 1 - b.at)
    c = c.least(lo + half).most(hi - half)
    lean = c + ((b.at - .5) if flat else (.5 - b.at)) * p * 1.6
    far = (b.y1 + p, b.x1 + p, b.y0 - p, b.x0 - p)[side]
    edge = (b.y1, b.x1, b.y0, b.x0)[side]
    order = (c - half, c + half) if side in (0, 3) else (c + half, c - half)
    three = [(order[0], edge), (lean, far), (order[1], edge)]
    L = b.corners()
    L[side + 1:side + 1] = three if flat else [(y, x) for x, y in three]
    return L, w[:side + 1] + (0, .12, 0) + w[side + 1:]


# ---------------------------------------------------------------- courbes
def oval(b, a, grow=0.0):
    (xm, ym), hx, hy = b.mid(), (b.x1 - b.x0) * .5, (b.y1 - b.y0) * .5
    return xm + (hx + grow) * a.sin(), ym + (hy + grow) * a.cos()


def burst(b, k):
    odd = k % 2
    push = b.tip * (1 - odd) * luck(b.net, k + 1, b.seed, .55, 1.25)
    return oval(b, k * (math.pi / SPIKES), push)


def cloud(b, k, many):
    a = k * (2 * math.pi / many)
    return oval(b, a, b.tip * abs((a * (PUFFS / 2)).sin()) ** .7)


def brush(b, k):
    """Un passage de pinceau : des bords à peine ondulés, des bouts qui s'effilochent. Le dessin tient à la feuille : l'ouvrir ne l'étire pas"""
    net, many = b.net, EDGE + END
    under = k.over(many - .5)
    q = k - under * many
    along, s = q.under(EDGE - .5), (q / (EDGE - 1)).most(1)
    e = ((q - EDGE + 1) / (END + 1)).least(0)
    flip = 1 - under * 2                                # dessus de gauche à droite, puis dessous de droite à gauche
    w, h = b.x1 - b.x0, b.y1 - b.y0
    xl = b.x0 + w * s
    x = xl * (1 - under) + (b.x0 + b.x1 - xl) * under
    n = net("ShaderNodeTexNoise", {"Vector": net.xyz((x * 1.1).v, (b.who * 3.7 + under * 9.3).v, (b.seed * 1.7).v), "Scale": 1.0, "Detail": 3.0}, noise_dimensions="3D").outputs[0]
    top = (b.y1 * (1 - under) + b.y0 * under) + (N(net, n) - .5) * h * .26 - (s * math.pi).cos().op("POWER", 8.0) * flip * h * .10
    hair = luck(net, k + 1, b.seed + 3, -.2, 1.0) * b.tip * (1 - (abs(e * 2 - 1)) * .55)
    end = (b.x1 + hair) * (1 - under) + (b.x0 - hair) * under
    side = b.mid()[1] + (.5 - e) * h * flip * .86
    return x * along + end * (1 - along), top * along + side * (1 - along)


def count(form, C):
    """Combien de points pour le contour de cette forme"""
    if form in (t.ELLIPSE, t.ROND):
        return 96
    if form == t.ECLAT:
        return SPIKES * 2
    if form == t.NUAGE:
        return PUFFS * 14
    if form == t.PINCEAU:
        return 2 * (EDGE + END)
    corners = {t.ETIQUETTE: 5, t.FLECHE: 6, t.RUBAN: 6, t.BULLE: 7}.get(form, 4)
    return corners * (ARC + 1)


def outline(b, k):
    """La place du point k"""
    form, w = b.C["forme"], CORNERS[b.C["coins"]]
    if form in (t.ELLIPSE, t.ROND):
        return oval(b, k * (2 * math.pi / count(form, b.C)))
    if form == t.ECLAT:
        return burst(b, k)
    if form == t.NUAGE:
        return cloud(b, k, count(form, b.C))
    if form == t.PINCEAU:
        return brush(b, k)
    if form == t.BULLE:
        L, w = bubble(b)
        return polygon(b, k, L, w, ROUND)
    if form in (t.ETIQUETTE, t.FLECHE, t.RUBAN):
        L = {t.ETIQUETTE: label, t.FLECHE: arrow, t.RUBAN: ribbon}[form](b)
        return polygon(b, k, L, [1] * len(L), ROUND)
    return polygon(b, k, b.corners(), (1, 1, 1, 1) if form == t.PILULE else w, {t.COUPE: CUT, t.CREUX: SCOOP}.get(form, ROUND))


# ---------------------------------------------------------------- traits qui ne font pas le tour
def strokes(b, way, long):
    """→ les lignes d'un trait partiel, chacune une suite de points"""
    tl, tr, br, bl = b.corners()
    if way == 1:
        return [[bl, br]]
    if way == 2:
        return [[tl, tr]]
    if way == 3:
        return [[tl, tr], [bl, br]]
    if way == 4:
        return [[bl, tl]]
    if way == 5:
        return [[bl, tl], [br, tr]]
    lx, ly = long.most((b.x1 - b.x0) * .5), long.most((b.y1 - b.y0) * .5)
    if way == 6:
        return [[(b.x0, b.y1 - ly), tl, (b.x0 + lx, b.y1)], [(b.x1 - lx, b.y1), tr, (b.x1, b.y1 - ly)], [(b.x1, b.y0 + ly), br, (b.x1 - lx, b.y0)], [(b.x0 + lx, b.y0), bl, (b.x0, b.y0 + ly)]]
    return [[(b.x0 + lx, b.y1), tl, bl, (b.x0 + lx, b.y0)], [(b.x1 - lx, b.y0), br, tr, (b.x1 - lx, b.y1)]]


def along(b, k, line, fine):
    """Le point k d'une ligne brisée, coupée en fine pas par segment"""
    net = b.net
    last = len(line) - 1
    c = (k / fine + 1e-4).floor().most(last - 1 if last > 1 else 0)
    s = k / fine - c
    c = c.round().v
    ax, ay, bx, by = (pick(net, c, [p[d] for p in L]) if last > 1 else L[0][d] for L in (line[:-1], line[1:]) for d in (0, 1))
    return ax + (bx - ax) * s, ay + (by - ay) * s
