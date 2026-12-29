"""Le mouvement dans un .fla : ce que devient chaque symbole, image ou texte d'une image clé à l'autre. Rien de Blender ici.
Le logiciel ne suit pas ses éléments par un numéro : il montre, à chaque image clé, une nouvelle liste. On retrouve qui est qui à son nom de bibliothèque, dans l'ordre.
Les matrices sont en pixels, Y vers le bas. Une pose est prête pour un calque : place, angle, échelles et penché, autour de son point de transformation."""
import math
from dataclasses import dataclass, field
from .fla_formes import lines, outline, pieces
from .fla_lu import inside, matrix, num, whole
from .shapes2d import at, det, flatten

MOVING = {"DOMSymbolInstance", "DOMBitmapInstance", "DOMStaticText", "DOMDynamicText", "DOMInputText"}
EVEN = 1e-3
CLOSE = 12.0                                            # pixels : au-delà, un élément n'est pas accroché à la ligne de son guide


# ---------------------------------------------------------------- une pose
@dataclass
class Pose:
    x: float
    y: float
    turn: float                                         # radians, dans le sens des aiguilles
    sx: float
    sy: float
    lean: float                                         # penché : combien X avance quand Y avance d'un, avant échelle et angle
    alpha: float

    def matrix(self, p):
        """La matrice de l'élément, pour ce point de transformation"""
        c, s = math.cos(self.turn), math.sin(self.turn)
        a, b = c * self.sx, s * self.sx
        u, v = self.lean * self.sx, self.sy
        e, f = c * u - s * v, s * u + c * v
        return a, b, e, f, self.x - a * p[0] - e * p[1], self.y - b * p[0] - f * p[1]


def split(m, p, alpha=1.0):
    a, b, c, d, _e, _f = m
    side = -1 if det(m) < 0 else 1                      # retourné : c'est la largeur qui devient négative, comme dans le logiciel
    sx = side * max(math.hypot(a, b), 1e-6)
    turn = math.atan2(side * b, side * a)
    if math.hypot(a, b) < 1e-6:
        turn = math.atan2(-c, d)
    sy = det(m) / sx if abs(sx) > 1e-5 else math.hypot(c, d)
    k = (math.cos(turn) * c + math.sin(turn) * d) / sx if abs(sx) > 1e-5 else 0.0
    return Pose(*at(m, *p), turn, sx, sy if abs(sy) > 1e-6 else 1e-6, k if abs(k) > EVEN else 0.0, alpha)


def pivot(e):
    q = e.find("transformationPoint/Point")
    return (num(q, "x"), num(q, "y")) if q is not None else (0.0, 0.0)


def alpha(e):
    q = next((c for c in inside(e, "color") if c.tag == "Color"), None)
    return max(0.0, min(1.0, num(q, "alphaMultiplier", 1.0))) if q is not None else 1.0


def pose(e, p):
    return split(matrix(e), p, alpha(e))


# ---------------------------------------------------------------- l'accélération d'une interpolation
def bezier(k):
    """Le réglage simple, de −100 à 100 : exactement une courbe à deux poignées"""
    k = max(-1.0, min(1.0, k))
    return [(0.0, 0.0), (1 / 3, (1 + k) / 3), (2 / 3, 1 - (1 - k) / 3), (1.0, 1.0)]


def eases(node):
    """→ {"all" ou "position", "rotation", "scale", "color" : points d'une suite de courbes de (0, 0) à (1, 1)}"""
    out = {}
    for q in inside(node, "tweens"):
        name = q.get("target", "all")
        if q.tag == "CustomEase":
            P = [(num(p, "x"), num(p, "y")) for p in q.iter("Point")]
            if len(P) > 3 and len(P) % 3 == 1:
                out[name] = [(0.0, 0.0), *P[1:-1], (1.0, 1.0)] if abs(P[0][0]) < .01 and abs(P[-1][0] - 1) < .01 else P
        elif q.tag == "Ease":
            out[name] = bezier(num(q, "intensity") / 100)
    if node.get("hasCustomEase") == "false":
        out.clear()
    out.setdefault("all", bezier(0 if out else num(node, "acceleration") / 100))
    return out


def follow(P, t):
    """La valeur de cette suite de courbes à l'instant t"""
    if t <= 0 or t >= 1:
        return P[0][1] if t <= 0 else P[-1][1]
    i = next((i for i in range(0, len(P) - 1, 3) if t <= P[i + 3][0]), len(P) - 4)
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = P[i:i + 4]
    lo, hi = 0.0, 1.0
    for _ in range(40):
        u = (lo + hi) / 2
        v = 1 - u
        if v * v * v * x0 + 3 * v * v * u * x1 + 3 * v * u * u * x2 + u * u * u * x3 < t:
            lo = u
        else:
            hi = u
    v = 1 - u
    return v * v * v * y0 + 3 * v * v * u * y1 + 3 * v * u * u * y2 + u * u * u * y3


# ---------------------------------------------------------------- la ligne d'un guide
class Rail:
    """Le tracé dessiné sur un calque guide, que suit une interpolation"""

    def __init__(self, items):
        self.L = []
        for e in items:
            if e.tag != "DOMShape":
                continue
            P, m = [], matrix(e)
            for q in inside(e, "edges"):
                if q.get("edges") and q.get("strokeStyle"):
                    try:
                        P += pieces(q.get("edges"))
                    except ValueError:
                        pass
            for sub in outline(lines(P)):
                Q = [at(m, *p) for p in flatten(sub, .05)]
                if sub[0]:
                    Q.append(Q[0])
                run = [0.0]
                for a, b in zip(Q, Q[1:]):
                    run.append(run[-1] + math.dist(a, b))
                if run[-1] > 0:
                    self.L.append((Q, run, sub[0]))

    def near(self, line, p):
        """→ (écart, distance depuis le début)"""
        Q, run, _z = line
        best = 1e18, 0.0
        for i, (a, b) in enumerate(zip(Q, Q[1:])):
            u, v = b[0] - a[0], b[1] - a[1]
            k = u * u + v * v
            t = max(0.0, min(1.0, ((p[0] - a[0]) * u + (p[1] - a[1]) * v) / k)) if k else 0.0
            d = math.hypot(p[0] - a[0] - t * u, p[1] - a[1] - t * v)
            if d < best[0]:
                best = d, run[i] + t * math.sqrt(k)
        return best

    def path(self, a, b):
        """Le chemin de a à b le long d'une ligne → fonction de 0 à 1 qui rend (x, y, direction), ou None"""
        best = None
        for line in self.L:
            (d0, s0), (d1, s1) = self.near(line, a), self.near(line, b)
            if max(d0, d1) <= CLOSE and (best is None or d0 + d1 < best[0]):
                best = d0 + d1, line, s0, s1
        if best is None:
            return None
        _d, (Q, run, loop), s0, s1 = best
        if loop and abs(s1 - s0) > run[-1] / 2:         # ligne fermée : par le plus court
            s1 += run[-1] if s1 < s0 else -run[-1]

        def go(t):
            s = s0 + (s1 - s0) * t
            s = s % run[-1] if loop else max(0.0, min(run[-1], s))
            i = min(max(next((i for i, r in enumerate(run) if r >= s), len(run) - 1), 1), len(run) - 1)
            p, q = Q[i - 1], Q[i]
            k = (s - run[i - 1]) / max(run[i] - run[i - 1], 1e-9)
            way = 1 if s1 >= s0 else -1
            return p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k, math.atan2((q[1] - p[1]) * way, (q[0] - p[0]) * way)
        return go


# ---------------------------------------------------------------- d'une clé à l'autre
@dataclass
class Stop:
    """Une image clé du calque. dense : une pose par image, là où deux poignées ne suffisent pas"""
    at: int
    n: int
    pose: Pose
    node: object
    ease: dict = None                                   # vers le Stop suivant ; None : tenue
    dense: list = None


@dataclass
class Track:
    """Un symbole, une image ou un texte, suivi d'une image clé à l'autre"""
    tag: str
    name: str
    pivot: tuple
    stops: list = field(default_factory=list)
    guided: bool = False

    @property
    def end(self):
        return self.stops[-1].at + self.stops[-1].n

    def poses(self):
        """Toutes les places qu'il occupe, assez finement pour en connaître le cadre"""
        for a, b in zip(self.stops, self.stops[1:] + [None]):
            yield a.pose
            if a.dense:
                yield from a.dense
            elif a.ease and b:
                for i in range(1, 8):
                    yield between(a.pose, b.pose, a.ease, i / 8)


def between(a, b, E, t):
    k = lambda n: follow(E.get(n) or E["all"], t)
    p, r, s, c = k("position"), k("rotation"), k("scale"), k("color")
    mix = lambda x, y, u: x + (y - x) * u
    return Pose(mix(a.x, b.x, p), mix(a.y, b.y, p), mix(a.turn, b.turn, r), mix(a.sx, b.sx, s), mix(a.sy, b.sy, s), a.lean, max(0.0, min(1.0, mix(a.alpha, b.alpha, c))))


def called(e):
    if e.tag in ("DOMSymbolInstance", "DOMBitmapInstance"):
        return e.get("libraryItemName") or ""
    return "".join((c.text or "") for c in e.iter("characters"))


def unwrap(turn, near):
    """Le même angle, au plus près d'un autre"""
    return turn + 2 * math.pi * round((near - turn) / (2 * math.pi))


def spin(a, b, node):
    """L'angle d'arrivée d'une interpolation, avec les tours demandés"""
    way, n = node.get("motionTweenRotate", "none"), whole(node, "motionTweenRotateTimes")
    if way in ("cw", "clockwise") and n >= 0:
        return a + (b - a) % (2 * math.pi) + 2 * math.pi * n if (b - a) % (2 * math.pi) > 1e-6 or n else a
    if way in ("ccw", "counter-clockwise") and n >= 0:
        return a - (a - b) % (2 * math.pi) - 2 * math.pi * n if (a - b) % (2 * math.pi) > 1e-6 or n else a
    return unwrap(b, a)


def tracks(layer, notes, rail=None):
    """Tout ce qui bouge sur ce calque, dans l'ordre où l'image clé le dessine"""
    out, live, end = [], [], -1
    for k in layer.keys:
        if k.at != end:
            live = []                                   # une image vide coupe tout
        end = k.at + k.n
        free, now = list(live), []
        for e in k.items:
            if e.tag not in MOVING:
                continue
            name = called(e)
            t = next((t for t in free if t.tag == e.tag and t.name == name), None)
            if t is not None:
                free.remove(t)
                last = t.stops[-1]
                p = pose(e, t.pivot)
                bad = abs(p.lean - last.pose.lean) > .01
                if bad and not last.ease:
                    t = None                            # penché autrement : un autre calque prend la suite
                elif bad:
                    notes["inclinaisons animées, gardées comme au départ"] += 1
            if t is None:
                t = Track(e.tag, name, pivot(e))
                p = pose(e, t.pivot)
                out.append(t)
                last = None
            if last is not None:
                p.turn = spin(last.pose.turn, p.turn, last.node) if last.ease else unwrap(p.turn, last.pose.turn)
                if last.ease:
                    go = rail.path((last.pose.x, last.pose.y), (p.x, p.y)) if rail else None
                    more = any(len(P) != 4 for P in last.ease.values())
                    if go or more:
                        last.dense = []
                        k0 = go and go(0)[2]
                        for i in range(1, last.n):
                            q = between(last.pose, p, last.ease, i / last.n)
                            if go:
                                x, y, d = go(follow(last.ease.get("position") or last.ease["all"], i / last.n))
                                q.x, q.y = x, y
                                if last.node.get("motionTweenOrientToPath") == "true":
                                    q.turn = last.pose.turn + unwrap(d - k0, q.turn - last.pose.turn)
                            last.dense.append(q)
                        t.guided = t.guided or bool(go)
            t.stops.append(Stop(k.at, k.n, p, Joint(e, k.node), eases(k.node) if k.tween == "MOVE" else None))
            now.append(t)
        live = now
        if k.tween == "OBJECT":
            notes["interpolations à trajectoire, gardées sur leur première pose"] += 1
    for t in out:                                       # rien à rejoindre : la pose est tenue
        t.stops[-1].ease = None
        for a, b in zip(t.stops, t.stops[1:]):
            if a.ease and a.n < 2:
                a.ease = None
    return out


class Joint:
    """L'élément et son image clé, lus d'un même endroit"""

    def __init__(self, item, key):
        self.item, self.key = item, key

    def get(self, name, default=None):
        return self.key.get(name, default)


# ---------------------------------------------------------------- l'heure d'un symbole
def clock(track, long, kind):
    """Quelle image du symbole on voit → [(image, image du symbole, tenue ?)], ou None s'il se lit simplement depuis son début"""
    if long < 2:
        return None
    runs = []                                           # [début, première image, combien, mode]
    for s in track.stops:
        e = s.node.item
        how = e.get("loop", "loop") if kind == "graphic" else "single frame"
        first = max(0, whole(e, "firstFrame")) if kind == "graphic" else 0
        first = min(first, long - 1) if how != "loop" else first % long
        if runs and runs[-1][3] == how:
            a, x, n, _h = runs[-1]
            now = x if how == "single frame" else min(x + n, long - 1) if how == "play once" else (x + n) % long
            if now == first and a + n == s.at:
                runs[-1][2] += s.n
                continue
        runs.append([s.at, first, s.n, how])
    out = []
    for a, x, n, how in runs:
        if how == "single frame":
            out.append((a, x, True))
            continue
        while n > 0:
            k = min(n, long - x)
            out.append((a, x, k == 1))
            if k > 1:
                out.append((a + k - 1, x + k - 1, True))
            a, n, x = a + k, n - k, 0
            if how == "play once":
                break
    return out


def boxed(M, box):
    """Le cadre d'un rectangle après une matrice"""
    P = [at(M, x, y) for x in box[::2] for y in box[1::2]]
    return min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)
