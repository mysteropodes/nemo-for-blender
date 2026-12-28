"""Gestes dans l'éditeur de graphes : clés, poignées, courbes, boîte de transformation, sélection, déplacement de la vue."""
import math
import bpy
from bpy.props import BoolProperty
from . import cage, graph, traj
from .reperes import T, fr

ATTR = ("co", "handle_left", "handle_right")
REST = ("handle_left_type", "handle_right_type", "interpolation", "easing", "back", "amplitude", "period", "select_control_point", "select_left_handle", "select_right_handle", "type")
EDGES = {"L": "SCROLL_X", "R": "SCROLL_X", "T": "SCROLL_Y", "B": "SCROLL_Y", "LT": "CROSSHAIR", "RT": "CROSSHAIR", "LB": "CROSSHAIR", "RB": "CROSSHAIR"}


# ---------------------------------------------------------------- lire et écrire une courbe entière
def read(fc):
    """Toutes les clés d'une courbe : [[image, valeur, poignée gauche x y, droite x y, {autres réglages}, rang de départ]]"""
    return [[*k.co, *k.handle_left, *k.handle_right, {a: getattr(k, a) for a in REST}, i] for i, k in enumerate(fc.keyframe_points)]


def write(fc, rows, order):
    """Écrit les clés dans l'ordre du temps ; le nombre de clés ne change pas. Rend le nouvel ordre"""
    rows = sorted(rows, key=lambda r: r[0])
    K, now = fc.keyframe_points, [r[7] for r in rows]
    if now != order:                                    # une clé en a doublé une autre : ses réglages la suivent
        for k, r in zip(K, rows):
            for a, v in r[6].items():
                setattr(k, a, v)
    else:
        for k, r in zip(K, rows):
            for a in ("interpolation", "handle_left_type", "handle_right_type"):
                if getattr(k, a) != r[6][a]:
                    setattr(k, a, r[6][a])
    for n, a in enumerate(ATTR):
        K.foreach_set(a, [v for r in rows for v in r[2 * n:2 * n + 2]])
    fc.update()
    return now


def tidy(fc, moved):
    """Une clé posée sur une autre la remplace"""
    K, seen = fc.keyframe_points, {}
    for i, k in enumerate(K):
        seen.setdefault(round(k.co.x, 1), []).append(i)
    gone = []
    for x, L in seen.items():
        if len(L) > 1:
            keep = next((i for i in L if round(K[i].co.x, 1) in moved and K[i].select_control_point), L[-1])
            gone += [i for i in L if i != keep]
    for i in sorted(gone, reverse=True):
        K.remove(K[i], fast=True)
    if gone:
        fc.update()


def soften(rows, i, j):
    """Rend courbe le tronçon entre deux clés voisines, sans changer sa forme tant qu'on n'y touche pas"""
    a, b = rows[min(i, j)], rows[max(i, j)]
    if a[6]["interpolation"] == "BEZIER":
        return
    hold = a[6]["interpolation"] == "CONSTANT"
    a[6]["interpolation"] = "BEZIER"
    a[6]["handle_right_type"] = b[6]["handle_left_type"] = "FREE"
    dx, dy = (b[0] - a[0]) / 3, 0 if hold else (b[1] - a[1]) / 3
    a[4:6] = a[0] + dx, a[1] + dy
    b[2:4] = b[0] - dx, b[1] - dy


def free(row, side=0):
    """Poignées libres : on les pose où l'on veut"""
    for s, a in ((-1, "handle_left_type"), (1, "handle_right_type")):
        if not side or s == side or row[6][a] in {"AUTO", "AUTO_CLAMPED", "ALIGNED"}:
            row[6][a] = "FREE"


# ---------------------------------------------------------------- ce qu'il y a sous la souris
def inside(context, my):
    t = T()
    return t.foot(context.region)[1] < my < t.marker_band(context.region)[0]


def near_curve(v, l, sc, mx, my):
    """Distance à la courbe, en pixels, mesurée sur quelques points autour de la souris"""
    f, d = v.F(mx), max(T().frames_per_pixel(bpy.context.region), 1e-6)
    pts = [(v.X(q), v.Y(y)) for _z, part in graph.samples(l, sc, f - 6 * d, f + 6 * d, d * 2) for q, y in part]
    best = 1e9
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        n = (bx - ax) ** 2 + (by - ay) ** 2
        k = max(0, min(1, ((mx - ax) * (bx - ax) + (my - ay) * (by - ay)) / n)) if n else 0
        best = min(best, math.hypot(ax + k * (bx - ax) - mx, ay + k * (by - ay) - my))
    return best


def hit(context, mx, my, L=None):
    """(nom, courbe, rang du point, côté) ou None hors du graphe"""
    if not inside(context, my):
        return None
    u, sc, v = T().px, context.scene, graph.View(context)
    L = graph.lines(context) if L is None else L
    keys, grips = [], []
    for l in L:
        P = graph.points(l, sc)
        for n, side, hx, hy in graph.handles(l, sc, P):
            grips.append((math.hypot(v.X(hx) - mx, v.Y(hy) - my), l, n, side))
        for n, q in enumerate(P):
            keys += [(math.hypot(v.X(q[0]) - mx, v.Y(y) - my) - .5 * q[4], l, n, s) for y, s in ((q[1], -1), (q[2], 1))]
    k, g = min(keys, key=lambda q: q[0], default=None), min(grips, key=lambda q: q[0], default=None)
    if g and g[0] <= u(7) and not (k and k[0] < g[0] and k[0] <= u(5)):
        return ("HANDLE", *g[1:])
    if k and k[0] <= u(8):
        return ("KEY", *k[1:])
    b = graph.box(context, v, L)
    if b:
        x0, y0, x1, y1 = b
        e = u(5)
        if x0 - e <= mx <= x1 + e and y0 - e <= my <= y1 + e:
            side = ("L" if abs(mx - x0) <= e else "R" if abs(mx - x1) <= e else "") + (("B" if abs(my - y0) <= e else "T" if abs(my - y1) <= e else "") if sc.ak_graph_kind == "VALUE" else "")
            if side:
                return "BOX", side, b, 0
    c = min(((near_curve(v, l, sc, mx, my), i) for i, l in enumerate(L)), default=None)
    if c and c[0] <= u(5):
        l, f = L[c[1]], v.F(mx)
        P = graph.points(l, sc)
        n = next((i for i in range(len(P) - 1) if P[i][0] <= f <= P[i + 1][0]), -1)
        return "LINE", l, n, 0
    if b and b[0] < mx < b[2] and b[1] < my < b[3]:
        return "FILL", None, 0, 0
    return "VOID", None, 0, 0


def select(point, on=True):
    for fc, i in point[3]:
        k = fc.keyframe_points[i]
        k.select_control_point = on
        k.select_left_handle = k.select_right_handle = on


def widen(context):
    """Composantes liées : la clé choisie en X l'est aussi en Y et en Z, avant de supprimer ou de copier"""
    if graph.on(context):
        for l in graph.lines(context):
            at = {round(k.co.x, 2) for fc, _a, _b in l.parts for k in fc.keyframe_points if k.select_control_point}
            for fc in l.all if at else ():
                for k in fc.keyframe_points:
                    if round(k.co.x, 2) in at:
                        k.select_control_point = True


def add_key(context, l, f):
    """Ajoute une clé sur la courbe, sans changer sa forme"""
    f, out = round(f), None
    for fc in l.all:
        if graph.Keys(fc).at(f) is None:
            fc.keyframe_points.insert(f, fc.evaluate(f), options=set())
            fc.update()
        i = graph.Keys(fc).at(f)
        if i is not None:
            k = fc.keyframe_points[i]
            k.select_control_point = any(fc.as_pointer() == p[0].as_pointer() for p in l.parts)
            out = k
    return out


class AK_OT_graph(bpy.types.Operator):
    """Clés et courbes : glisser pour déplacer. Maj : garder l'axe. Cmd+clic sur une courbe : ajouter une clé. Alt sur une poignée : la séparer de l'autre. Alt+clic sur une clé : droite ou adoucie"""
    bl_idname = "nemo_kit.graph"
    bl_label = "Geste dans le graphe"
    bl_options = {"REGISTER", "UNDO", "BLOCKING"}

    def invoke(self, context, event):
        t, sc = T(), context.scene
        if not graph.on(context) or context.region.type != "WINDOW" or not inside(context, event.mouse_region_y):
            return {"PASS_THROUGH"}
        self.x, self.y, self.moved, self.cur = event.mouse_region_x, event.mouse_region_y, False, {}
        self.v = graph.View(context)
        if event.type == "MIDDLEMOUSE":
            self.kind, self.v0 = "PAN", (self.v.lo, self.v.hi)
            self.px = self.x
            return self.start(context)
        z = hit(context, self.x, self.y)
        self.kind, l, n, self.side = z
        cmd = event.ctrl or event.oskey
        double = event.value == "DOUBLE_CLICK"
        if self.kind in ("LINE", "VOID", "FILL") and (cmd or double) and l:
            t.drop_keys(context)
            add_key(context, l, self.v.F(self.x))
            return self.done(context)
        if self.kind == "KEY":
            P = graph.points(l, sc)
            if event.alt or cmd:
                if not P[n][4]:
                    t.drop_keys(context)
                    select(P[n])
                t.flip_shape([(fc, fc.keyframe_points[i]) for fc, i in P[n][3]] if not P[n][4] else t.picked_keys(context))
                return self.done(context)
            self.was = P[n][4]
            if event.shift:
                select(P[n], not self.was)
                if self.was:
                    return self.done(context)
            elif not self.was:
                t.drop_keys(context)
                select(P[n])
            self.main = l, P[n][0], self.side
        elif self.kind == "LINE":
            P = graph.points(l, sc)
            pick = P if event.alt or n < 0 else P[n:n + 2]
            if not event.shift and not all(q[4] for q in pick):
                t.drop_keys(context)
            for q in pick:
                select(q)
            self.main = l, pick[0][0], 1
        elif self.kind == "HANDLE":
            self.main = l, graph.points(l, sc)[n][0], self.side
        elif self.kind == "BOX":
            self.edge, self.box = l, n
        if self.kind == "VOID":
            self.add = event.shift
            t.frame_box = None
        else:
            self.take(context)
        return self.start(context)

    def start(self, context):
        graph.hold[0] = True
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def done(self, context):
        graph.hold[0] = False
        context.area.header_text_set(None)
        T().refresh_visibility(context.scene)
        cage.follow(context)
        T().redraw()
        return {"FINISHED"}

    def take(self, context):
        """Photographie toutes les courbes concernées avant de bouger"""
        if context.scene.ak_graph_kind == "SPEED":
            traj.guard({l.o for l in graph.lines(context)})
        self.L = graph.lines(context)
        if self.kind in ("KEY", "LINE", "HANDLE"):
            l, f, side = self.main
            self.main = next(m for m in self.L if m.key == l.key), f, side
        self.snap, self.order = {}, {}
        for l in self.L:
            for fc in [*l.all, *(q[0] for q in l.parts)]:
                p = fc.as_pointer()
                if p not in self.snap:
                    self.snap[p] = fc, read(fc)
                    self.order[p] = list(range(len(fc.keyframe_points)))
        self.sel = []                                   # (courbe affichée, composante, courbe, rang)
        for l in self.L:
            for c, (fc, _a, _b) in enumerate(l.parts):
                self.sel += [(l, c, fc.as_pointer(), i) for i, r in enumerate(self.snap[fc.as_pointer()][1]) if r[6]["select_control_point"]]
        self.when = {}                                  # dans le temps, les composantes liées bougent ensemble
        for l in self.L:
            at = {round(self.snap[p][1][i][0], 2) for m, _c, p, i in self.sel if m is l}
            for fc in l.all if at else ():
                p = fc.as_pointer()
                self.when.setdefault(p, set()).update(i for i, r in enumerate(self.snap[p][1]) if round(r[0], 2) in at)

    def rows(self):
        return {p: [[*r[:6], dict(r[6]), r[7]] for r in R] for p, (_fc, R) in self.snap.items()}

    def commit(self, context, D):
        for p, R in D.items():
            self.order[p] = write(self.snap[p][0], R, self.order[p])
        for o in {l.o for l in self.L if l.path}:
            traj.settle(o)
        context.scene.frame_set(context.scene.frame_current)
        cage.follow(context)

    def apply(self, context, event):
        """Repart toujours de la photographie : le geste est exact, et revenir en arrière ne laisse rien"""
        sc, v = context.scene, self.v
        mx, my = event.mouse_region_x, event.mouse_region_y
        D, dx, dy = self.rows(), mx - self.x, my - self.y
        if self.kind == "HANDLE":
            say = self.handle(context, event, D, mx, my)
        elif self.kind == "BOX":
            say = self.stretch(D, mx, my, event)
        else:
            if event.shift:
                dx, dy = (dx, 0) if abs(dx) >= abs(dy) else (0, dy)
            n, d = round(v.F(self.x + dx) - v.F(self.x)), dy / v.k
            if abs(dy) < T().px(3) and not event.shift:            # un petit écart de main ne change pas la valeur
                d = 0
            for p, I in self.when.items():
                for i in I:
                    r = D[p][i]
                    r[0], r[2], r[4] = r[0] + n, r[2] + n, r[4] + n
            say = self.lift(sc, D, d) if sc.ak_graph_kind == "VALUE" else self.faster(sc, D, d)
            say = f"{n:+d} image{'s' * (abs(n) > 1)}   " + say
        self.commit(context, D)
        return say

    def lift(self, sc, D, d):
        for l, c, p, i in self.sel:
            r, q = D[p][i], d / l.mul / l.parts[c][1]
            r[1], r[3], r[5] = r[1] + q, r[3] + q, r[5] + q
        l, f, _s = self.main if self.kind in ("KEY", "LINE") else (self.sel[0][0], 0, 0)
        if self.kind == "KEY":
            p = l.parts[0][0].as_pointer()
            r = next((D[p][i] for m, _c, q, i in self.sel if m is l and abs(self.snap[p][1][i][0] - f) < .01), None)
            if r:
                return f"{l.name} : {graph.number(l.value(r[1]) / l.mul + l.off, graph.UNITS.get(l.p, ''))}"
        return "" if l.mul != 1 else f"{graph.number(d, l.unit)}"

    def pace(self, D, l, f, side, y, reach=None):
        """Donne la vitesse y (par seconde) à la clé de l'image f, d'un côté ; reach = influence de 0 à 1"""
        sc = bpy.context.scene
        if l.M and len(l.parts) > 1:
            return self.along(D, l, f, side, max(0, y), reach)
        todo = []
        for c, (fc, a, _b) in enumerate(l.parts):
            p = fc.as_pointer()
            S = self.snap[p][1]
            i = next((i for i, r in enumerate(S) if abs(r[0] - f) < .01), None)
            j = None if i is None else i + side
            if i is None or not 0 <= j < len(S):
                continue
            soften(D[p], i, j)
            r, o = D[p][i], D[p][j]
            h = 2 if side < 0 else 4
            run = r[h] - r[0]
            if abs(run) < 1e-3:
                run = (o[0] - r[0]) / 3
            if reach is not None:
                run = (o[0] - r[0]) * reach
            old = (r[h + 1] - r[1]) / (r[h] - r[0]) if abs(r[h] - r[0]) > 1e-3 else 0
            todo.append((r, h, run, a * old, a * (o[1] - r[1]) / (o[0] - r[0]), a))
        if not todo:
            return
        per = y / graph.fps(sc)
        if len(l.parts) > 1:                            # position : la direction reste, seule l'allure change
            now, way = math.hypot(*(q[3] for q in todo)), math.hypot(*(q[4] for q in todo))
            dirs = [q[3] / now for q in todo] if now > 1e-5 else [q[4] / way for q in todo] if way > 1e-5 else [0] * len(todo)
            per = max(0, per)
        else:
            dirs = [1]
        for (r, h, run, _o, _w, a), d in zip(todo, dirs):
            free(r)
            r[h], r[h + 1] = r[0] + run, r[1] + run * per * d / a

    def along(self, D, l, f, side, y, reach):
        """Même chose sur un chemin : la vitesse se compte en longueur parcourue"""
        g = l.M.seg(f, side)
        if g is None or g.L < 1e-6 or abs(f - (g.f0 if side > 0 else g.f1)) > .02:
            return
        per = y / graph.fps(bpy.context.scene) / abs(l.parts[0][1]) / g.L          # part du chemin par image
        h, n = (4 if side > 0 else 2), 6 - (4 if side > 0 else 2)
        for i in g.rows:
            fc = next((q for q in l.all if q.array_index == i), None)
            p = fc.as_pointer() if fc else None
            if p not in self.snap:
                continue
            S = self.snap[p][1]
            i0 = next((n for n, r in enumerate(S) if abs(r[0] - f) < .01), None)
            j = None if i0 is None else i0 + side
            if i0 is None or not 0 <= j < len(S):
                continue
            r, o = D[p][i0], D[p][j]
            was = D[p][min(i0, j)][6]["interpolation"]
            soften(D[p], i0, j)
            if g.loop and was == "LINEAR":              # départ et arrivée au même endroit : l'autre bout garde aussi son allure droite
                o[n + 1] = o[1] - side * g.vec[i] / 3
            run = r[h] - r[0] if abs(r[h] - r[0]) > 1e-3 else (o[0] - r[0]) / 3
            if reach is not None:
                run = (o[0] - r[0]) * reach
            free(r)
            r[h], r[h + 1] = r[0] + run, r[1] + run * per * g.vec[i]

    def points(self, l):
        """Vitesses de départ de chaque clé, lues une seule fois"""
        k = l.key
        if k not in self.cur:
            self.commit(bpy.context, self.rows())
            l.fresh()
            self.cur[k] = graph.points(l, bpy.context.scene)
        return self.cur[k]

    def faster(self, sc, D, d):
        say = ""
        for l in self.L:
            for f, ya, yb, ks, sel, _t in self.points(l) if d else ():
                if sel:
                    self.pace(D, l, f, -1, ya + d)
                    self.pace(D, l, f, 1, yb + d)
                    if self.kind in ("KEY", "LINE") and l is self.main[0] and abs(f - self.main[1]) < .01:
                        say = f"{l.name} : {graph.number((ya if self.main[2] < 0 else yb) + d, l.unit + '/s')}"
        return say

    def handle(self, context, event, D, mx, my):
        l, f, side = self.main
        sc, v = context.scene, self.v
        q = next(q for q in self.points(l) if abs(q[0] - f) < .01)
        fc = l.parts[0][0]
        S = [r for r in self.snap[fc.as_pointer()][1]]
        i = next((i for i, r in enumerate(S) if abs(r[0] - f) < .01), None)
        if i is None or not 0 <= i + side < len(S):
            return ""
        o, r0 = S[i + side], S[i]
        x = v.F(mx)
        x = max(o[0], min(r0[0] - .05, x)) if side < 0 else min(o[0], max(r0[0] + .05, x))
        reach = (x - r0[0]) / (o[0] - r0[0])
        lone = event.alt or sc.ak_graph_kind == "SPEED" and abs(q[1] - q[2]) > .02 * max(1, abs(q[1]) + abs(q[2]))
        if sc.ak_graph_kind == "SPEED":
            y = (q[1] if side < 0 else q[2]) if event.shift else v.V(my)
            y = 0 if abs(v.Y(y) - v.Y(0)) < T().px(4) else y       # accroche à l'arrêt complet
            self.pace(D, l, f, side, y, reach)
            if not lone:
                self.pace(D, l, f, -side, y)
            return f"{l.name} : vitesse {graph.number(max(0, y) if len(l.parts) > 1 else y, l.unit + '/s')}   influence {reach * 100:.0f} %"
        p = fc.as_pointer()
        r, h, g = D[p][i], 2 if side < 0 else 4, 4 if side < 0 else 2
        soften(D[p], i, i + side)
        slope = lambda h: (r0[h + 1] - r0[1]) / (r0[h] - r0[0]) if abs(r0[h] - r0[0]) > 1e-3 else 0
        other = S[i - side] if 0 <= i - side < len(S) else None
        bent = other is not None and (r0 if side < 0 else other)[6]["interpolation"] == "BEZIER"
        px = l.parts[0][1] * l.mul * v.k / max((v.X(1) - v.X(0)), 1e-6)       # pente à l'écran
        lone = lone or not bent or abs(math.atan(slope(2) * px) - math.atan(slope(4) * px)) > .03
        y = r0[1] + slope(h) * (x - r0[0]) if event.shift else l.raw(v.V(my))
        if abs(v.Y(l.value(y)) - v.Y(l.value(r0[1]))) < T().px(4) and not event.shift:       # accroche à l'horizontale
            y = r0[1]
        free(r)
        r[h], r[h + 1] = x, y
        if not lone:
            r[g + 1] = r[1] + (y - r[1]) / (x - r[0]) * (r[g] - r[0])
        rate = l.parts[0][1] * (y - r[1]) / (x - r[0]) * graph.fps(sc)
        return f"{l.name} : vitesse {graph.number(rate, graph.UNITS.get(l.p, '') + '/s')}   influence {reach * 100:.0f} %" + ("   (Maj : garder la pente, Alt : séparer)" if not lone else "   (Maj : garder la pente)")

    def stretch(self, D, mx, my, event):
        v, e, out = self.v, self.edge, []
        pad = T().px(9)
        x0, y0, x1, y1 = (q + s for q, s in zip(self.box, (pad, pad, -pad, -pad)))
        if "L" in e or "R" in e:
            a, b = v.F(x1 if "L" in e else x0), v.F(x0 if "L" in e else x1)
            if event.alt:                               # Alt : depuis le milieu
                a = (a + b) / 2
            k = (b + (v.F(mx) - v.F(self.x)) - a) / (b - a)
            k = max(0, k)
            for p, I in self.when.items():
                for i in I:
                    r = D[p][i]
                    n = round(a + (r[0] - a) * k)
                    r[2], r[4], r[0] = n + (r[2] - r[0]) * k, n + (r[4] - r[0]) * k, n
            out.append(f"Temps : {k * 100:.0f} %")
        if ("T" in e or "B" in e) and y1 - y0 > 1:
            a, b = v.V(y1 if "B" in e else y0), v.V(y0 if "B" in e else y1)
            if event.alt:
                a = (a + b) / 2
            k = (b + (my - self.y) / v.k - a) / (b - a)
            for l, c, p, i in self.sel:
                r = D[p][i]
                for h in (1, 3, 5):
                    r[h] = l.raw(a + (l.value(r[h], c) - a) * k, c)
            out.append(f"Valeur : {k * 100:.0f} %")
        return "   ".join(out) + "   (Alt : depuis le milieu)"

    def modal(self, context, event):
        t, sc = T(), context.scene
        if event.type in {"MOUSEMOVE", "LEFT_SHIFT", "RIGHT_SHIFT", "LEFT_ALT", "RIGHT_ALT"}:
            mx, my = event.mouse_region_x, event.mouse_region_y
            if not self.moved and math.hypot(mx - self.x, my - self.y) < t.px(3):
                return {"RUNNING_MODAL"}
            self.moved = True
            if self.kind == "PAN":
                bpy.ops.view2d.pan("EXEC_REGION_WIN", deltax=int(self.px - mx), deltay=0)
                self.px = mx
                sc.ak_graph_auto = False
                d = (my - self.y) / self.v.k
                graph.span[sc.name] = self.v0[0] - d, self.v0[1] - d
            elif self.kind == "VOID":
                t.frame_box = min(self.x, mx), min(self.y, my), max(self.x, mx), max(self.y, my)
            else:
                say = self.apply(context, event)
                graph.hover = self.kind, mx, my, say.split("   (")[0]
                context.area.header_text_set(say)
            context.area.tag_redraw()
            return {"RUNNING_MODAL"}
        over = event.type in {"LEFTMOUSE", "MIDDLEMOUSE"} and event.value == "RELEASE"
        if not over and event.type not in {"RIGHTMOUSE", "ESC"}:
            return {"RUNNING_MODAL"}
        rect, t.frame_box, graph.hover = t.frame_box, None, None
        if self.kind == "PAN":
            self.done(context)
            return {"CANCELLED"}                        # déplacer la vue ne compte pas dans les annulations
        if not over:
            if self.kind != "VOID":
                self.commit(context, self.rows())
            self.done(context)
            return {"CANCELLED"}
        if self.kind == "VOID":
            if not self.add:
                t.drop_keys(context)
            for l in graph.lines(context) if rect else ():
                for q in graph.points(l, sc):
                    x, Y = self.v.X(q[0]), (self.v.Y(q[1]), self.v.Y(q[2]))
                    if rect[0] <= x <= rect[2] and any(rect[1] <= y <= rect[3] for y in Y):
                        select(q)
        elif self.moved:
            for p, (fc, R) in self.snap.items():
                I = self.when.get(p)
                if I:
                    new = {n: i for i, n in enumerate(self.order[p])}
                    tidy(fc, {round(fc.keyframe_points[new[i]].co.x, 1) for i in I})
        elif self.kind == "KEY" and self.was and not event.shift:       # simple clic sur une clé déjà prise : ne garder qu'elle
            t.drop_keys(context)
            l = next(l for l in graph.lines(context) if l.key == self.main[0].key)
            for q in graph.points(l, sc):
                if abs(q[0] - self.main[1]) < .01:
                    select(q)
        elif self.kind == "FILL":
            t.drop_keys(context)
        return self.done(context)


def hover(context, event):
    """Curseur et valeur sous la souris"""
    if not graph.on(context):
        return False
    z = hit(context, event.mouse_region_x, event.mouse_region_y)
    if z is None:
        if graph.hover:
            graph.hover = None
            context.area.tag_redraw()
        return False
    sc, say, name = context.scene, "", z[0]
    if name == "KEY":
        l, n = z[1], z[2]
        q, sp = graph.points(l, sc)[n], sc.ak_graph_kind == "SPEED"
        y = q[1] if z[3] < 0 else q[2]
        say = f"{l.name} : {graph.number(y / l.mul + l.off, graph.UNITS.get(l.p, '') + ('/s' if sp else ''))}   image {fr(q[0], 0)}"
    elif name == "LINE":
        say = z[1].name
    context.window.cursor_set({"HANDLE": "SCROLL_XY", "KEY": "DEFAULT", "BOX": EDGES.get(z[1], "DEFAULT") if name == "BOX" else "DEFAULT"}.get(name, "DEFAULT"))
    now = (name, event.mouse_region_x, event.mouse_region_y, say)
    if (graph.hover or (None,) * 4)[::3] != now[::3]:
        graph.hover = now
        context.area.tag_redraw()
    return True


def scroll(context, event, wheel, dx, dy):
    """Deux doigts ou molette : glisser dans le graphe. Cmd : zoomer sur les valeurs. Le temps se zoome comme dans la timeline"""
    sc, v = context.scene, graph.View(context)
    if event.oskey or event.ctrl:
        k = math.exp((dy if not wheel else (1 if dy > 0 else -1) * 12) * .01)
        y = v.V(event.mouse_region_y)
        graph.span[sc.name] = y + (v.lo - y) * k, y + (v.hi - y) * k
    else:
        d = dy / v.k
        graph.span[sc.name] = v.lo - d, v.hi - d
    sc.ak_graph_auto = False
    graph.redraw()


def pick(context, o, p, ci, add):
    """Clic sur le nom d'une propriété : ne montrer qu'elle, Maj pour en montrer plusieurs, un second clic pour tout revoir"""
    q = o.name, p, ci
    if add:
        graph.picks.remove(q) if q in graph.picks else graph.picks.append(q)
        return True
    again = graph.picks == [q]
    graph.picks[:] = [] if again else [q]
    return not again


class AK_OT_graph_fit(bpy.types.Operator):
    "Adapter la vue aux clés choisies, ou à toutes les courbes"
    bl_idname = "nemo_kit.graph_fit"
    bl_label = "Adapter le graphe"
    every: BoolProperty(default=True, options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return "Adapter la vue à toutes les courbes affichées" if p.every else "Adapter la vue aux clés choisies"

    def execute(self, context):
        sc, a = context.scene, context.area
        if not graph.on(context):
            return {"CANCELLED"}
        L = graph.lines(context)
        P = [(l, q) for l in L for q in graph.points(l, sc) if self.every or q[4]]
        if not P:
            self.report({"INFO"}, "Aucune clé choisie" if L else "Aucune courbe affichée")
            return {"CANCELLED"}
        f0, f1 = min(q[0] for _l, q in P), max(q[0] for _l, q in P)
        if f1 - f0 < 1:
            f0, f1 = f0 - 12, f1 + 12
        S = [graph.samples(l, sc, f0, f1, max(.25, (f1 - f0) / 300)) for l in {id(l): l for l, _q in P}.values()]
        lo, hi = graph.fit([], S, sc)
        if not self.every:
            sc.ak_graph_auto = False
        graph.span[sc.name] = lo, hi
        region = next(r for r in a.regions if r.type == "WINDOW")
        with context.temp_override(region=region):
            X = lambda f, d=graph.late(context): T().x_of(region, f, d)
            m = T().px(40)
            for _n in range(2):                         # deux passes : le zoom de Blender arrondit
                k = (X(f1) - X(f0)) / max(region.width - 2 * m, 1)
                if k < 1:                               # part de la vue retirée de chaque côté
                    bpy.ops.view2d.zoom_in("EXEC_REGION_WIN", zoomfacx=min(.49, (1 - k) / 2), zoomfacy=0)
                elif k > 1:
                    bpy.ops.view2d.zoom_out("EXEC_REGION_WIN", zoomfacx=max(-.49, (1 / k - 1) / 2), zoomfacy=0)
                bpy.ops.view2d.pan("EXEC_REGION_WIN", deltax=int((X(f0) + X(f1)) / 2 - region.width / 2), deltay=0)
        graph.redraw()
        return {"FINISHED"}


class AK_OT_graph_native(bpy.types.Operator):
    "Ouvrir l'éditeur de courbes complet de Blender à la place de la timeline (Maj+F3 pour revenir)"
    bl_idname = "nemo_kit.graph_native"
    bl_label = "Éditeur de graphes de Blender"

    def execute(self, context):
        context.scene.ak_graph = False
        return T().native_graph(self, context)


def toggle(self, context):
    """Maj+F3 et bouton de la timeline : nos courbes dans une compo, l'éditeur de Blender ailleurs"""
    from .reperes import in_comp
    sc, a = context.scene, context.area
    if a is None or a.type == "GRAPH_EDITOR" or not in_comp(sc) or not T().is_open(context):
        return T().native_graph(self, context)
    if sc.ak_2d:
        return bpy.ops.nemo_kit.ease_do("EXEC_DEFAULT", True, do="SHOW")      # en Animation 2D : les courbes des intervalles
    sc.ak_graph = not sc.ak_graph
    return {"FINISHED"}


def menu(context, event):
    """Clic droit dans le graphe"""
    z = hit(context, event.mouse_region_x, event.mouse_region_y)
    if z is None:
        return False
    if z[0] in ("KEY", "HANDLE"):
        q = graph.points(z[1], context.scene)[z[2]]
        if not q[4]:
            T().drop_keys(context)
            select(q)
            T().redraw()
        bpy.ops.wm.call_menu(name="AK_MT_keys_kind")
    else:
        bpy.ops.wm.call_menu(name="AK_MT_graph")
    return True


class AK_MT_graph(bpy.types.Menu):
    bl_label = "Éditeur de graphes"

    def draw(self, context):
        l, s = self.layout, context.scene
        l.prop_enum(s, "ak_graph_kind", "VALUE", text="Graphe de valeur")
        l.prop_enum(s, "ak_graph_kind", "SPEED", text="Graphe de vitesse")
        l.separator()
        l.operator("nemo_kit.graph_fit", text="Adapter aux clés choisies").every = False
        l.operator("nemo_kit.graph_fit", text="Adapter à toutes les courbes").every = True
        l.prop(s, "ak_graph_auto")
        l.separator()
        l.prop(s, "ak_graph_box")
        l.prop(s, "ak_graph_norm")
        l.separator()
        l.operator("nemo_kit.graph_switch", text="Revenir aux barres")
        l.operator("nemo_kit.graph_native")


classes = (AK_OT_graph, AK_OT_graph_fit, AK_OT_graph_native, AK_MT_graph)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
