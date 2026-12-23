"""Gravité sur un trait : la forme devient une ficelle qui tombe, pend et se balance.
La chute est calculée ici, image par image, puis rangée dans un maillage caché : un point par nœud de la ficelle et par image. Les nœuds de géométrie ne font que
la relire à l'image demandée. Aller directement à une image, lire ou rendre sans Nemo Kit donne donc toujours le même dessin, quelle que soit la version de Blender."""
import hashlib
import json
import math
import re
import time
import bpy
import numpy as np
from mathutils.geometry import interpolate_bezier
from . import exprs, fx, fx_time, trace
from .comp import PX
from .units import T, in_comp

KEY, TAG = "ak_ficelle", "AK Ficelle · "
RATE = 150                                              # pas de calcul par seconde
SMOOTH, REST, LOOSE, EASE, SNAP = (.24, .06, .01), .15, 8, 3, .5       # lissage pendant que le mou se déroule, puis au repos ; vitesses
SLOW = .03                                              # au-delà, le calcul attend la fin du geste
SETS = ("gravite", "mou", "raideur", "amorti", "vent", "rafales", "reaction", "lache")
_sig, _cost, _busy, _wait = {}, {}, [False], [False]


def spec(o):
    """Numéro de l'effet qui compte : le premier allumé"""
    return next((i for i, k, on in fx.stack(o) if k == "rope" and on), None) if o.type == "CURVE" else None


# ---------------------------------------------------------------- le tracé de départ
def driven(o):
    """Les points de cette forme suivent des calques : trait entre deux calques, ou nuls sur les points"""
    return "ak_relie" in o or any(m.type == "HOOK" and m.object for m in o.modifiers)


def drawn(o, f):
    """[[fermé, [lisse, x, y, x, y, x, y], …], …] : le tracé à l'image f, dans le repère du calque"""
    sh = trace.at(o, f) if trace.animated(o) else None
    sh = [[s[0], *(list(p) for p in s[1:])] for s in (sh or trace.flat(o))]
    ad = o.data.animation_data
    if "ak_relie" in o and ad:
        back, memo = exprs.matrix(o, f).inverted_safe(), {}
        for d in ad.drivers:
            part = d.data_path.split(".")
            if len(part) != 3 or not part[0].startswith("splines["):
                continue
            V = {"__builtins__": {}}
            for v in d.driver.variables:
                q = v.targets[0]
                if v.type == "TRANSFORMS":
                    if q.id is None:
                        break
                    if q.id.name not in memo:
                        memo[q.id.name] = back @ exprs.matrix(q.id, f).translation
                    V[v.name] = memo[q.id.name]["XYZ".index(q.transform_type[-1])]
                else:
                    V[v.name] = exprs.post(q.id, q.data_path, f)
            else:
                s, n, at = int(part[0][8:-1]), int(part[1][14:-1]), {"co": 1, "handle_left": 3, "handle_right": 5}.get(part[2])
                if at and s < len(sh) and n < len(sh[s]) - 1:
                    sh[s][n + 1][at + d.array_index] = float(eval(d.driver.expression, V))      # écrit par connect.py : quatre opérations
    H, k = {m.name: m for m in o.modifiers if m.type == "HOOK" and m.object}, 0
    if H:
        back = exprs.matrix(o, f).inverted_safe()
        for s in sh:
            for p in s[1:]:
                k += 1
                m = H.get(f"Point {k}")
                if m:
                    M = back @ exprs.matrix(m.object, f) @ m.matrix_inverse
                    for c in (1, 3, 5):
                        v = M @ _v(p[c], p[c + 1])
                        p[c], p[c + 1] = v.x, v.y
    return sh


def _v(x, y):
    from mathutils import Vector
    return Vector((x, y, 0.0))


def pieces(s):
    """Le contour, segment par segment, en points serrés"""
    P = [[_v(*p[1:3]), _v(*p[3:5]), _v(*p[5:7])] for p in s[1:]]
    out = []
    for a, b in zip(P, P[1:] + P[:1] if s[0] else P[1:]):
        straight = (a[2] - a[0]).length + (b[1] - b[0]).length < 1e-6
        out.append(np.array([v[:2] for v in ([a[0], b[0]] if straight else interpolate_bezier(a[0], a[2], b[1], b[0], 33))]))
    return out


def length(P):
    return float(np.hypot(*np.diff(P, axis=0).T).sum())


def spread(P, n):
    """n + 1 points à distance égale sur P"""
    D = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))))
    t = np.linspace(0, D[-1], n + 1)
    return np.stack([np.interp(t, D, P[:, k]) for k in (0, 1)], 1)


def cut(s, room):
    """Combien de pas sur chaque segment du contour ; None s'il est trop petit pour pendre"""
    Q = pieces(s)
    L = [length(q) for q in Q]
    if not Q or sum(L) < .02:
        return None
    n = max(8, min(room, max(24, round(sum(L) / .2))))
    return [max(1, round(n * l / sum(L))) for l in L]


def sample(s, C):
    """Les nœuds de la ficelle : chaque point du tracé en est un"""
    Q = pieces(s)
    if len(Q) != len(C):                                # le tracé animé a changé de nombre de points
        P, n = np.concatenate(Q), sum(C)
        return spread(P, n)[:None if not s[0] else -1]
    P = np.concatenate([spread(q, c)[:-1] for q, c in zip(Q, C)])
    return P if s[0] else np.concatenate([P, Q[-1][-1:]])


def corners(s, C):
    """Les nœuds où le tracé fait un angle : ils restent vifs"""
    P, at, out = s[1:], 0, []
    for i, p in enumerate(P):
        a, b = P[i - 1], P[(i + 1) % len(P)]
        u = [p[1] - p[3], p[2] - p[4]] if math.hypot(p[1] - p[3], p[2] - p[4]) > 1e-5 else [p[1] - a[1], p[2] - a[2]]
        v = [p[5] - p[1], p[6] - p[2]] if math.hypot(p[5] - p[1], p[6] - p[2]) > 1e-5 else [b[1] - p[1], b[2] - p[2]]
        bent = abs(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])) > .26
        if bent and (s[0] or 0 < i < len(P) - 1):
            out.append(at)
        at += C[i] if i < len(C) else 0
    return out


# ---------------------------------------------------------------- la ficelle
class Rope:
    """Une suite de points reliés par des segments de longueur bornée. Les longueurs se corrigent toutes ensemble, par un système linéaire : la ficelle ne s'étire pas"""

    def __init__(self, P, ring, normal):
        n = len(P)
        self.x, self.v, self.ring, self.n, self.w = P.copy(), np.zeros((n, 3)), ring, n, np.ones(n)
        self.a = np.arange(n if ring else n - 1)
        self.b = (self.a + 1) % n
        m = len(self.a)
        self.i, self.j = np.arange(m if ring else m - 1), (np.arange(m if ring else m - 1) + 1) % m
        self.s, self.k, self.soft, self.pull = np.linspace(0, 1, n), 1.0, 1.0, 0.0
        self.shape(P, normal)

    def shape(self, P, normal):
        """La forme au repos : longueurs, et courbure à plusieurs échelles"""
        self.L = np.linalg.norm(P[self.b] - P[self.a], axis=1)
        self.bends, s = [], 1
        while 2 * s < self.n:
            I = np.arange(self.n) if self.ring else np.arange(s, self.n - s)
            A, B = (I - s) % self.n, (I + s) % self.n
            if self.ring and 4 * s > self.n:
                break
            c, r = P[B] - P[A], P[I] - (P[A] + P[B]) / 2
            q = np.maximum((c * c).sum(1), 1e-9)
            self.bends.append((I, A, B, (r * c).sum(1) / q, (r * np.cross(normal, c)).sum(1) / q))
            s *= 2

    def step(self, dt, force, drag, stiff, slack, target, normal, rub):
        w = self.w
        W = w[:, None]
        old = self.x
        self.v = (self.v + force * dt) * math.exp(-drag * dt) * W
        for s, k in ((1, .3), (2, .25), (4, .05 + rub * .3), (8, rub * .1)):      # les frottements dans la ficelle : éteignent les frissons, pas le balancement
            if self.n > 2 * s + 1:
                u = self.v
                self.v = u.copy()
                self.v[s:-s] += k * ((u[:-2 * s] + u[2 * s:]) / 2 - u[s:-s])
                self.v *= W
        x = old + self.v * dt
        pin = w == 0
        x[pin] = target[pin]
        for n, (I, A, B, along, off) in enumerate(self.bends):
            k = max(.25 * stiff ** (2 + 1.5 * n), SMOOTH[n] * (1 if n == 0 else self.soft) if n < 3 else 0.0)       # plus c'est long, moins ça résiste ; à 100, toutes les échelles tiennent
            c = x[B] - x[A]
            d = ((x[A] + x[B]) / 2 + along[:, None] * c + off[:, None] * np.cross(normal, c) - x[I]) * k
            x[I] += d * W[I]
            x[A] -= .5 * d * W[A]
            x[B] -= .5 * d * W[B]
        # le mou se déroule d'un seul tenant : la même part sur chaque segment, sans jamais revenir. Sinon la ficelle se plisserait
        seen = float(np.sqrt(((x[self.b] - x[self.a]) ** 2).sum(1)).sum()) / max(float(self.L.sum()), 1e-9)
        rush = min(1.0, float(np.abs(force).max()) / 9.81) * dt
        self.k = max(self.k, min(slack, seen, self.k + 4 * dt))
        self.k += max(0.0, slack - self.k) * LOOSE * self.pull * rush             # le reste vient quand toute la ficelle est tendue
        # détendue ou bousculée, la ficelle est tenue lisse à petite échelle, sinon elle se casserait en petits plis ; tendue, elle pend librement
        want = max(REST, SNAP * (1 - self.pull))
        self.soft += (want - self.soft) * min(1.0, (EASE if want < self.soft else 20) * dt)
        L = self.L * self.k
        m, wa, wb = len(self.a), w[self.a], w[self.b]
        for _k in range(2):
            d = x[self.b] - x[self.a]
            l = np.maximum(np.sqrt((d * d).sum(1)), 1e-9)
            u = d / l[:, None]
            C = l - L
            K = np.zeros((m, m))
            K[np.arange(m), np.arange(m)] = wa + wb + 1e-3
            if len(self.i):
                e = -w[self.b[self.i]] * (u[self.i] * u[self.j]).sum(1)
                K[self.i, self.j] += e
                K[self.j, self.i] += e
            k = np.linalg.solve(K, C)
            if not _k:
                q = max(0.0, 2 * float(np.partition(k, m // 4)[m // 4])) / max(float(np.abs(k).mean()), 1e-12)
                self.pull += (min(1.0, q) - self.pull) * min(1.0, 10 * dt)
            k = k[:, None] * u
            move = np.zeros_like(x)
            move[self.a] += k
            move[self.b] -= k
            x = x + move * W
        self.v = (x - old) / dt
        self.x = x


def breeze(t, s, k):
    """Le vent le long de la ficelle : poussée de côté, et un peu de haut en bas. k : force des rafales, de 0 à 1"""
    a = np.sin(6.2832 * (.55 * t - .55 * s)) * .5 + np.sin(6.2832 * (1.27 * t - 1.1 * s) + 1.3) * .32 + math.sin(6.2832 * .21 * t + .7) * .4
    b = np.sin(6.2832 * (1.05 * t - 1.35 * s) + 2.1) * .6 + np.sin(6.2832 * (2.1 * t - 2.0 * s) + .4) * .25
    return 1.5 * (1 + k * a), 2 * k * b


def pins(how, C, ring, n, loose):
    """Quels nœuds restent accrochés"""
    A = [0, *np.cumsum(C)] if not ring else [0, *np.cumsum(C)[:-1]]
    end = n // 2 if ring else n - 1
    out = {0: [0], 1: [end], 2: [0, end], 3: A, 4: []}[how]
    return [p for p in out if not (loose and (p == end or how == 3 and p == A[-1]))]


def compute(o, s, i):
    """→ (positions [image, nœud, xyz] dans le repère du calque, contour de chaque nœud, fermé ?, angle vif ?, première image)"""
    g = lambda k: o.get(fx.prop(i, k), next(q[3] for q in fx.FX["rope"][3] if q[0] == k))
    a = max(s.frame_start, o.ak_entree) if getattr(o, "ak_duree", False) else s.frame_start
    b = s.frame_end + 1
    if getattr(o, "ak_duree", False):
        b = min(b, max(a, o.ak_sortie) + 1)
    F = list(range(a, b + 1))
    fps = s.render.fps / s.render.fps_base
    moves = trace.animated(o)
    D = [drawn(o, f) for f in F] if moves or driven(o) else [drawn(o, a)]
    room = max(8, min(64, 480 // max(1, len(D[0]))))
    parts = [(n, c) for n, q in enumerate(D[0]) if (c := cut(q, room))]
    if not parts:
        return None
    mats = [np.array(exprs.matrix(o, f)) for f in F]
    if any(abs(np.linalg.det(m[:3, :3])) < 1e-12 for m in mats):        # calque réduit à rien : il garde une épaisseur pour le calcul
        mats = [m + np.diag((1e-4, 1e-4, 1e-4, 0)) if abs(np.linalg.det(m[:3, :3])) < 1e-12 else m for m in mats]
    back = [np.linalg.inv(m) for m in mats]
    V = {k: ([float(exprs.post(o, fx.path(i, k), f)) for f in F] if exprs.on(o, fx.path(i, k)) or T().curves_for(o, fx.path(i, k)) or o.animation_data and any(d.data_path == fx.path(i, k) for d in o.animation_data.drivers) else [float(g(k))] * len(F)) for k in SETS}
    # à partir de quelle image plus rien ne change : une ficelle au repos n'a alors plus besoin de calcul
    same = lambda n: all(v[n] == v[-1] for v in V.values()) and np.abs(mats[n] - mats[-1]).max() < 1e-7 and (len(D) == 1 or D[n] == D[-1])
    calm = len(F) - 1
    while calm > 0 and same(calm - 1):
        calm -= 1
    how, early = int(g("fixe")), int(g("depart"))
    sub = max(1, round(RATE / fps))
    dt = 1 / fps / sub
    out, which, ringed, sharp = [], [], [], []
    for num, (n, C) in enumerate(parts):
        ring = bool(D[0][n][0])
        flat = lambda k: np.pad(sample(D[min(k, len(D) - 1)][n], C), ((0, 0), (0, 1)))
        world = lambda k: flat(k) @ mats[k][:3, :3].T + mats[k][:3, 3]
        face = lambda k: mats[k][:3, 2] / max(np.linalg.norm(mats[k][:3, 2]), 1e-9)
        P = world(0)
        r = Rope(P, ring, face(0))
        N, now = len(P), P
        track = np.empty((len(F), N, 3))

        def go(k0, k, clock, wait=0.0):
            """De l'image k0 à l'image k"""
            nonlocal now
            goal = world(k) if k != k0 or len(D) > 1 else now
            if moves and k != k0:
                r.shape(goal, face(k))
            hold, start = 1 - V["reaction"][k] / 100, now
            if hold and k != k0:                        # la ficelle suit en partie le calque, au lieu de rester en arrière
                M = mats[k] @ back[k0]
                r.x = r.x + hold * (r.x @ M[:3, :3].T + M[:3, 3] - r.x)
                start = now + hold * (now @ M[:3, :3].T + M[:3, 3] - now)
            r.w[:] = 1
            r.w[pins(how, C, ring, N, V["lache"][k] >= 50)] = 0
            G = 9.81
            t0, stiff = clock, min(100, max(0, V["raideur"][k])) / 100
            drag = 6 * (max(0, V["amorti"][k]) / 100) ** 1.5 + wait
            hi = max(.01, V["mou"][k] / 100)
            if r.k > hi:
                r.k = max(hi, r.k - .5 / fps)           # une longueur qui baisse remonte la ficelle, sans à-coup
            for q in range(sub):
                side, up = breeze(t0 + q * dt, r.s + num * .37, V["rafales"][k] / 100)
                force = np.zeros((N, 3))
                force[:, 0] = G * V["vent"][k] / 100 * side
                force[:, 1] = -G * V["gravite"][k] / 100 + G * abs(V["vent"][k]) / 100 * up
                r.step(dt, force, drag, stiff, hi, start + (goal - start) * ((q + 1) / sub), face(k), min(1.0, max(0.0, V["amorti"][k] / 100)))
            now = goal

        if early and any(r.w[p] == 1 for p in pins(how, C, ring, N, False)):
            quiet = np.zeros(1)
            for k in range(round(8 * fps)):             # elle pend déjà : huit secondes de calcul en avance, vite calmées
                was = r.x
                go(0, 0, k / fps - 8, wait=max(0.0, 2.5 * (1 - k / fps / 6)))
                if not V["vent"][0] and k > fps and np.abs(r.x - was).max() < 1e-5:
                    break
            r.v *= V["vent"][0] != 0
        track[0] = r.x
        for k in range(1, len(F)):
            go(k - 1, k, (k - 1) / fps)
            track[k] = r.x
            if k > calm and not V["vent"][k] and np.abs(track[k] - track[k - 1]).max() < 2e-6 and np.abs(r.v).max() < 5e-4:
                track[k + 1:] = r.x
                break
        for k in range(len(F)):
            track[k] = track[k] @ back[k][:3, :3].T + back[k][:3, 3]
        out.append(track)
        which += [num] * N
        ringed += [float(ring)] * N
        edge = corners(D[0][n], C)
        sharp += [float(q in edge) for q in range(N)]
    return np.concatenate(out, 1), which, ringed, sharp, a


# ---------------------------------------------------------------- ranger, et recalculer quand il faut
def sign(o, s, i):
    """Tout ce dont la chute dépend"""
    P = [fx.path(i, k) for k in SETS]
    out = [s.render.fps_base, o.ak_duree, o.ak_entree, o.ak_sortie, i, o.get(fx.prop(i, "fixe")), o.get(fx.prop(i, "depart")), *(repr(exprs._prop_sig(o, p)) for p in P), *fx_time.sign(o, s)]
    if trace.animated(o):
        out += [o.get("ak_poses"), repr(exprs._prop_sig(o, trace.PATH))]
    elif not driven(o):
        out.append(repr(trace.flat(o)))
    else:
        L = {m.object for m in o.modifiers if m.type == "HOOK" and m.object}
        for d in o.data.animation_data.drivers if o.data.animation_data else ():
            L |= {v.targets[0].id for v in d.driver.variables if v.type == "TRANSFORMS" and v.targets[0].id}
        out += [d.driver.expression for d in o.data.animation_data.drivers] if o.data.animation_data else []
        out += [repr(fx_time.sign(x, s)) for x in sorted(L, key=lambda x: x.name)] + [repr(exprs._prop_sig(o, '["ak_courbure"]'))] * ("ak_courbure" in o)
    return repr(out)


def lasting(o, k):
    """La même empreinte, valable d'une séance à l'autre : les expressions y sont en texte, pas en numéro de résultat"""
    R = exprs.recs(o) if "('E'," in k else {}
    return hashlib.md5((re.sub(r"\('E', \d+\)", "E", k) + (json.dumps(R, sort_keys=True, default=str) if R else "")).encode()).hexdigest()


def holder(o):
    return fx_time.holder(o, KEY, TAG)


def fill(o, s, i, k):
    h = holder(o)
    t = time.perf_counter()
    q = compute(o, s, i)
    me = h.data
    me.clear_geometry()
    if q:
        X, which, ringed, sharp, first = q
        f, n = X.shape[:2]
        me.vertices.add(f * n)
        me.vertices.foreach_set("co", X.astype(np.float32).ravel())
        for name, row in (("ak_c", which), ("ak_f", ringed), ("ak_v", sharp), ("ak_image", [float(first)] * n), ("ak_n", [float(n)] * n)):       # lus sur la première image seulement
            v = np.zeros(f * n, np.float32)
            v[:n] = row
            me.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", v)
    me.update()
    h["ak_sig"] = lasting(o, k)
    h.update_tag()
    _sig[o.name], _cost[o.name] = k, time.perf_counter() - t


def settle(s=None, now=False):
    """Recalcule les ficelles dont un réglage, le tracé ou le mouvement a changé"""
    s = s or bpy.context.scene
    if _busy[0] or not T() or not in_comp(s):
        return
    _busy[0] = True
    try:
        for o in s.objects:
            if '"rope"' not in o.get("ak_fx", ""):
                continue
            i = spec(o)
            if i is None:
                continue
            old = o.get(KEY)
            h = holder(o)
            if h != old:                                # calque tout juste dupliqué : il lit encore la ficelle de l'autre
                from . import fx_geo
                fx_geo.build(o)
            k = sign(o, s, i)
            if _sig.get(o.name) == k and len(h.data.vertices):
                continue
            if o.name not in _sig and h.get("ak_sig") == lasting(o, k) and len(h.data.vertices):
                _sig[o.name] = k                        # le fichier vient de s'ouvrir : sa ficelle est à jour
                continue
            if not now and not bpy.app.background and _cost.get(o.name, 0) > SLOW:
                later()
                continue
            fill(o, s, i, k)
    finally:
        _busy[0] = False


def _late():
    _wait[0] = False
    try:
        if bpy.app.is_job_running("RENDER"):
            return None
        settle(now=True)
    except (ReferenceError, AttributeError):
        pass
    return None


def later():
    """Pendant qu'un réglage glisse, un seul calcul, juste après"""
    if not _wait[0]:
        _wait[0] = True
        bpy.app.timers.register(_late, first_interval=.12)


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    try:
        if hasattr(scene, "objects") and scene == bpy.context.scene:
            settle(scene)
    except ReferenceError:
        pass


@bpy.app.handlers.persistent
def _full(scene=None, *_a):
    """Avant un rendu ou un enregistrement : rien en attente"""
    try:
        settle(scene if hasattr(scene, "objects") else None, True)
    except (ReferenceError, AttributeError):
        pass


@bpy.app.handlers.persistent
def _loaded(*_a):
    _sig.clear()
    _wait[0] = False


HOOKS = (("depsgraph_update_post", _watch), ("render_init", _full), ("save_pre", _full), ("load_post", _loaded), ("undo_post", _loaded), ("redo_post", _loaded))


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)


# ---------------------------------------------------------------- relire la ficelle
def body(net, geo, I):
    """Les tracés de l'image demandée, relus dans le maillage caché"""
    from .fx_path import either, greater, load
    m, add, sub = (lambda x, y: net.math("MULTIPLY", x, y)), (lambda x, y: net.math("ADD", x, y)), (lambda x, y: net.math("SUBTRACT", x, y))
    tr = net("GeometryNodeObjectInfo", {0: I["Dossier"]}, transform_space="ORIGINAL").outputs["Geometry"]
    pick = lambda v, at, kind="FLOAT": net("GeometryNodeSampleIndex", {0: tr, 1: v, 2: at}, data_type=kind, domain="POINT").outputs[0]
    whole = net("GeometryNodeAttributeDomainSize", {0: tr}, component="MESH").outputs["Point Count"]
    n = net.math("MAXIMUM", pick(load(net, "ak_n"), 0), 1.0)
    last = sub(net.math("ROUND", net.math("DIVIDE", whole, n)), 1.0)
    now = net.math("MAXIMUM", net.math("MINIMUM", sub(net("GeometryNodeInputSceneTime").outputs["Frame"], pick(load(net, "ak_image"), 0)), last), 0.0)
    f = net.math("FLOOR", add(now, 1e-3))
    part = net.math("MAXIMUM", sub(now, f), 0.0)
    i = net("GeometryNodeInputIndex").outputs[0]
    where = lambda k: pick(net("GeometryNodeInputPosition").outputs[0], net.math("ROUND", add(m(k, n), i)), "FLOAT_VECTOR")
    at = net("ShaderNodeMix", {0: part, 4: where(f), 5: where(net.math("MINIMUM", add(f, 1.0), last))}, data_type="VECTOR").outputs[1]
    P = net("GeometryNodePoints", {0: net.math("ROUND", n), 1: at}).outputs[0]
    for name in ("ak_c", "ak_f", "ak_v"):
        P = net("GeometryNodeStoreNamedAttribute", {0: P, "Name": name, "Value": pick(load(net, name), i)}, data_type="FLOAT", domain="POINT").outputs[0]
    c = net("GeometryNodePointsToCurves", {0: P, 1: net.math("ROUND", load(net, "ak_c")), 2: i}).outputs[0]
    c = net("GeometryNodeSetSplineCyclic", {0: c, 1: greater(net, load(net, "ak_f"), .5), 2: True}).outputs[0]
    c = net("GeometryNodeCurveSplineType", {0: c}, spline_type="BEZIER").outputs[0]
    c = net("GeometryNodeCurveSetHandles", {0: c}, handle_type="AUTO", mode={"LEFT", "RIGHT"}).outputs[0]
    c = net("GeometryNodeCurveSetHandles", {0: c, 1: greater(net, load(net, "ak_v"), .5)}, handle_type="VECTOR", mode={"LEFT", "RIGHT"}).outputs[0]
    c = net("GeometryNodeSetSplineResolution", {0: c, 2: 6}).outputs[0]
    for name in ("ak_c", "ak_f", "ak_v"):
        c = net("GeometryNodeRemoveAttribute", {0: c, "Name": name}).outputs[0]
    return either(net, net("FunctionNodeCompare", {0: whole, 1: 0}, data_type="INT", operation="GREATER_THAN").outputs[0], geo, c)
