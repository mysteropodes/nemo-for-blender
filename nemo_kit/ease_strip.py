"""Animation 2D : sous la rangée de cases d'un calque, la courbe de lissage de chaque intervalle, alignée sur ses cases, à régler sur place comme dans Nemo.
Tirer un point ou une poignée, cliquer la courbe pour ajouter un point, double-clic ou Suppr pour le retirer, tirer le bas de la bande pour l'agrandir.
Le calcul est dans tween.py, les points dans ease_curve.py. Ici : la place dans la timeline, le dessin, la souris et le menu."""
import time
from functools import lru_cache
import bpy
from bpy.props import BoolProperty, IntProperty, StringProperty
from . import anim2d, cases, cells, ease_curve as C, flow, inbetween, kease_appel, tl_appui, tl_rows, tween, tween_lu
from .gfx import fit, text, width
from .reperes import T, a_blender, in_comp
from .style import ACCENT, ACCENT_HI, BG, DIM, PANEL, PANEL3, TEXT, rgb

CV = "\x00CV"                                          # la ligne de la timeline
BLUE, FLOOR = "4D8CFF", "19181C"
TALL, LEAST, MOST = 92, 52, 360                        # hauteur de la bande, en pixels d'interface
SAYS = {"FLOW": "Enchaîné", "WAIT": "Non calculé", "HELD": "Tenu", "EMPTY": "Image vide"}
act = None                                             # intervalle qu'on règle : (calque, image clé)
picks = set()                                          # ses points choisis
hot = None                                             # sous la souris : (zone, calque, image clé, rang, côté, x)
now = {}                                               # pendant un geste : {(calque, image clé): points}
kept = None                                            # courbe copiée
pace, _ask, _last = {}, {}, [None, 0.0]                # allure des intervalles enchaînés ; celles à chercher ; dernier point cliqué, et quand


# ---------------------------------------------------------------- place dans la timeline
def height(context, o):
    """Hauteur de la bande sous ce calque : 0 si elle est cachée, ou s'il n'a pas d'intermédiaire"""
    if not context.scene.ak_courbes2d or not any(f.keyframe_type == "BREAKDOWN" for lay in o.data.layers for f in lay.frames):
        return 0
    return int(T().px(o.ak_courbe_h))


def below(context, o, p):
    """La ligne que la timeline ajoute sous les cases d'un dessin"""
    h = height(context, o) if p is None and context.scene.ak_2d and getattr(o, "type", "") == "GREASEPENCIL" else 0
    return [(CV, h)] if h else ()


class Span:
    """Un intervalle et sa courbe. kind : OK, FLOW (enchaîné), WAIT (non calculé), HELD (tenu), SHORT (dessins qui se suivent), EMPTY (vers une image vide)"""

    def __init__(self, o, k, e, mid, ks):
        self.o, self.k, self.e, self.mid, self.key = o, k, e, mid, (o.name, k)
        self.q = q = tween_lu.read(o, k)
        self.kind = "EMPTY" if ks[e] == "EMPTY" else "SHORT" if e - k < 2 else "FLOW" if mid and flow.is_flow(q) else "OK" if mid and q["step"] else "WAIT" if mid or q["step"] else "HELD"
        self.open = self.kind in {"OK", "FLOW", "WAIT"}
        if self.key in now:
            self.kind, self.P = "OK", now[self.key]
        elif self.kind == "FLOW":
            self.P = C.from_pace(*pace_of(o, k, e, q))
        else:
            self.P = C.points(tween_lu.SOFT if flow.is_flow({**q, "step": 1}) else q["curve"], q["pts"])
        self.shape = shape(*key_of(self.P)) if self.open else None


def key_of(P):
    n = C.pack(P)
    return n.get("curve", ()), n["pts"]


@lru_cache(256)
def shape(curve, pts):
    """(suite de (temps, valeur), plus bas, plus haut) : les valeurs mêmes dont le calcul se sert"""
    f, P = tween.ease_of({"curve": curve, "pts": pts}), C.points(curve, pts)
    X = sorted({i / 160 for i in range(161)} | {min(1, max(0, p[0] + d)) for p in P for d in (-2e-6, 0, 2e-6)})
    L = [(x, f(x)) for x in X]
    Y = [y for _x, y in L] + [p[k] for n, p in enumerate(P) for k in (1, *((3,) if n else ()), *((5,) if n < len(P) - 1 else ()))]
    return L, min(Y), max(Y)


class Lane:
    """La bande d'un calque : de la valeur au pixel, et retour"""

    def __init__(self, o, y0, y1):
        u = T().px
        L, ks = tween_lu.spans(o)
        self.o, self.y0, self.y1 = o, y0, y1
        self.spans = [Span(o, k, e, mid, ks) for k, e, mid in L if e is not None and ks[k] != "EMPTY"]
        self.keys = [k for k, _e, _m in L if ks[k] != "EMPTY"]
        S = [s.shape for s in self.spans if s.shape]
        lo, hi = min([-.3, *(s[1] - .06 for s in S)]), max([1.3, *(s[2] + .06 for s in S)])
        self.lo, self.base, self.unit = lo, y0 + u(6), max(1.0, (y1 - y0 - u(11)) / (hi - lo))

    def Y(self, v):
        return self.base + (v - self.lo) * self.unit


def middle(region):
    """Du bord d'une case au centre de son dessin : la courbe passe juste sous les points des cases"""
    t = T()
    return min(1 / max(t.frames_per_pixel(region), 1e-6), t.px(24)) / 2


def pace_of(o, k, e, q):
    """Vitesses au départ et à l'arrivée d'un intervalle enchaîné. Elles se calculent d'après les dessins : en attendant, une estimation"""
    got = pace.get((o.name, k))
    if got and got[0] == q["sig"]:
        return got[1]
    _ask[o.name, k] = e
    if not bpy.app.background and not bpy.app.timers.is_registered(learn):
        bpy.app.timers.register(learn, first_interval=.2)
    near = tween.around(o, k, e)
    return tuple(1.0 if n else 0.0 for n in near)


def learn():
    """Cherche l'allure des intervalles enchaînés affichés"""
    if _ask and tween._busy():
        return .4
    for (name, k), e in list(_ask.items()):
        o = bpy.data.objects.get(name)
        if anim2d.drawn(o):
            q = tween_lu.read(o, k)
            s = (0.0, 0.0)
            for lay in o.data.layers if flow.is_flow(q) else ():
                fr = {f.frame_number: f for f in lay.frames}
                if k in fr and e in fr:
                    A, B = inbetween.strokes(fr[k].drawing), inbetween.strokes(fr[e].drawing)
                    f = inbetween.chained(fr, k, e, A, B, q["arc"], tween.around(o, k, e), tween.crc)[1] if A or B else None
                    if f:
                        s = tuple(f.s)
                        break
            pace[name, k] = q["sig"], s
    _ask.clear()
    redraw()
    return None


def redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "DOPESHEET_EDITOR":
                a.tag_redraw()


# ---------------------------------------------------------------- dessin
def tone(a, b, k):
    """Mélange opaque de deux couleurs : un trait pâle ne montre pas ses raccords"""
    return tuple(x + (y - x) * k for x, y in zip(rgb(a)[:3], rgb(b)[:3])) + (1.0,)


def draw(ctx, p, X, subs, y_top, words):
    t, region, sc = T(), ctx.region, ctx.scene
    low = t.foot(region)[1]
    rows = [q for q in subs if q[1] == CV and q[3] > low and q[2] < y_top]
    if not rows:
        return
    mine = {(o.name, k) for o, k, _e in tween.chosen(ctx)}
    for o, _p, y0, y1, _c in rows:
        paint(Lane(o, y0, y1), ctx, p, X, words, mine, low)


def paint(z, ctx, p, X, words, mine, low):
    t, region, sc = T(), ctx.region, ctx.scene
    u, w, o, y0, y1, c = t.px, region.width, z.o, z.y0, z.y1, middle(region)
    fade = .7 if o.hide_select else 0 if o.ak_visible else .6
    a, b = t.span_of(o, sc)
    b = cells.ends.get(o.name, b)
    p.rect(0, y0 + 1, w, y1, rgb(FLOOR))
    for k in z.keys:                                    # la colonne de chaque dessin clé descend dans la bande
        x0, x1 = max(0, X(k)), min(w, X(k + 1))
        if x1 > x0:
            p.rect(x0, y0 + 1, x1, y1, t.tint_of(o) + (.1,))
    p.rect(max(0, X(sc.frame_current)), y0 + 1, min(w, X(sc.frame_current + 1)), y1, rgb(TEXT, .06))
    for s in z.spans:
        x0, x1 = X(s.k) + c, X(s.e) + c
        if x1 < 0 or x0 > w or s.kind == "SHORT" and x1 - x0 < u(5):
            continue
        wide = x1 - x0
        if s.key in mine:
            p.rect(max(0, x0), y0 + 1, min(w, x1), y1, rgb(ACCENT, .15))
        for v in (0, 1):
            y, d = round(z.Y(v)), u(3.5)
            x = x0 + max(0, -x0 // (2 * d)) * 2 * d
            while x < min(x1, w):
                p.rect(x, y, min(x + d, x1), y + 1, rgb(DIM, .45))
                x += 2 * d
        soft = tone(BLUE, FLOOR, .62 if s.kind != "OK" else fade)
        if not s.open:                                  # le dessin de départ reste affiché, puis saute à l'autre
            y = z.Y(0)
            p.line([(max(-9, x0), y), (min(w + 9, x1), y)] + ([(x1, z.Y(1))] if s.kind != "EMPTY" and x1 < w + 9 else []), soft, u(1.3))
        else:
            p.line(C.thin([(x0 + q * wide, z.Y(v)) for q, v in s.shape[0]], .12), soft, u(1.8))
            step = wide / (s.e - s.k)
            if step >= u(9) and s.kind == "OK":         # un grain par dessin calculé : leur écartement est l'allure même
                f = tween.ease_of(dict(zip(("curve", "pts"), key_of(s.P))))
                for n in s.mid:
                    if -9 < X(n) + c < w + 9:
                        p.dot(X(n) + c, z.Y(f((n - s.k) / (s.e - s.k))), u(1.9), tone(ACCENT_HI, FLOOR, fade * .6))
        say = SAYS.get(s.kind)
        if say and wide > width(say, u(10)) + u(14) and z.Y(1) + u(12) < y1 and low < z.Y(1):
            x = (x0 + x1) / 2 - (0 if len(say) < 12 else width(say, u(10)) / 2)        # la timeline centre elle-même les textes courts
            words.append((x, z.Y(1) + u(4), say, u(10), rgb(DIM)))
        if s.open and wide >= u(26):
            knobs(s, z, p, x0, wide, soft, fade)
    for x0, x1 in ((0, X(a)), (X(b + 1), w)):           # hors du calque, puis hors de la zone de travail : comme les cases
        p.rect(max(0, x0), y0 + 1, min(w, x1), y1, rgb(BG, .7))
    wa, wb = t.work_span(sc)
    for x0, x1 in ((0, X(wa)), (X(wb + 1), w)):
        p.rect(max(0, x0), y0 + 1, min(w, x1), y1, rgb(BG, .45))
    lit = hot and hot[0] == "SIZE" and hot[1] == o.name
    p.rect(w / 2 - u(9), y0 + u(1.4), w / 2 + u(9), y0 + u(2.8), rgb(TEXT, .95) if lit else rgb(DIM, .6), u(1))      # ce bord se tire


def knobs(s, z, p, x0, wide, soft, fade):
    """Les points blancs ; les poignées seulement dans l'intervalle survolé ou réglé"""
    u = T().px
    at = lambda x, y: (x0 + x * wide, z.Y(y))
    over = hot and hot[1:3] == s.key
    if not fade and (over or act == s.key):
        for i, p_ in enumerate(s.P):
            for side, k in ((-1, 2), (1, 4)):
                if handle(s.P, i, side) and (p_[k] != p_[0] or p_[k + 1] != p_[1]):
                    lit = over and hot[0] == "HANDLE" and hot[3:5] == (i, side)
                    p.line([at(*p_[:2]), at(p_[k], p_[k + 1])], rgb(ACCENT_HI, .8), u(1))
                    p.dot(*at(p_[k], p_[k + 1]), u(3.6 if lit else 2.8), rgb("FFFFFF") if lit else rgb(ACCENT_HI))
    if over and hot[0] == "CURVE" and not fade:         # ici, un clic ajoute un point
        f = tween.ease_of(dict(zip(("curve", "pts"), key_of(s.P))))
        x = min(1, max(0, (hot[5] - x0) / wide))
        p.dot(*at(x, f(x)), u(4), rgb(FLOOR), rgb("FFFFFF", .9), u(1.3))
    r = min(u(4.6), max(u(2.6), wide * .07))
    for i, p_ in enumerate(s.P):
        x, y = at(*p_[:2])
        chosen = act == s.key and i in picks
        lit = over and hot[0] == "POINT" and hot[3] == i
        if chosen:
            p.dot(x, y, r + u(3.6), rgb(ACCENT, .55))
        p.dot(x, y, r + (u(.8) if lit else 0), tone("FFFFFF", FLOOR, fade or (.55 if s.kind != "OK" and not over else 0)), soft if s.kind != "OK" else tone(BLUE, FLOOR, fade), u(1.6))


def handle(P, i, side):
    """Ce point a-t-il une poignée de ce côté ?"""
    return 0 <= i + side < len(P) and P[i if side > 0 else i - 1][6] not in ("LINEAR", "CONSTANT")


def draw_row(p, say, o, y0, y1, w):
    """À gauche, la ligne du calque s'étire d'autant ; les deux pointillés y ont leur valeur"""
    u, c, z = T().px, bpy.context, Lane(o, y0, y1)
    on = o.select_get()
    p.rect(u(3), y0 + 1, w + u(9), y1 + u(5), rgb(PANEL3 if on else PANEL), u(5))
    if on:
        p.rect(u(3), y0 + 1, w + u(9), y1 + u(5), rgb(ACCENT, .34 if o == c.view_layer.objects.active else .2), u(5))
    from . import tl_places
    for v, s in ((0, "0 %"), (1, "100 %")):
        say(w - u(6), z.Y(v) - u(3), s, u(9), rgb(DIM), right=True)
    h = tween.here(c) if o == c.view_layer.objects.active else None
    s = next((s for s in z.spans if h and s.k == h[1]), None)
    if s:                                               # le rythme de l'intervalle où l'on est
        n = "" if s.kind in ("HELD", "SHORT") else tween.cut_curve({**s.q, **C.pack(s.P)} if s.key in now else s.q)
        name = "Tenu" if s.kind in ("HELD", "SHORT") else "Courbe à plusieurs points" if n == "PTS" else next((q[1] for q in tween.EASES if q[0] == n), "Sur mesure")
        say(u(tl_places.PROP), (z.Y(0) + z.Y(1)) / 2 - u(4), fit(name, u(11), w - u(tl_places.PROP + 50)), u(11), rgb(TEXT, .75))


# ---------------------------------------------------------------- souris
def hit(context, mx, my):
    """(zone, bande, intervalle, rang, côté) ou None. Zones : SIZE, POINT, HANDLE, CURVE, BOX, et OUT hors de tout intervalle"""
    t, region = T(), context.region
    u = t.px
    if not context.scene.ak_2d or not context.scene.ak_courbes2d or region.type != "WINDOW" or not t.foot(region)[1] < my < t.marker_band(region)[0]:
        return None
    q = next((q for q in t.rows(context, region)[1] if q[1] == CV and q[2] <= my < q[3]), None)
    if q is None:
        return None
    z = Lane(q[0], q[2], q[3])
    if my < z.y0 + u(5):
        return "SIZE", z, None, 0, 0
    c, best, inside = middle(region), None, None
    for s in z.spans:
        x0, x1 = t.x_of(region, s.k) + c, t.x_of(region, s.e) + c
        if x0 <= mx < x1:
            inside = s
        if not s.open or z.o.hide_select or x1 - x0 < u(26) or not x0 - u(9) <= mx <= x1 + u(9):
            continue
        for i, p in enumerate(s.P):
            for kind, side, x, y, r in (("POINT", 0, p[0], p[1], 8), ("HANDLE", -1, p[2], p[3], 7), ("HANDLE", 1, p[4], p[5], 7)):
                if side and (not handle(s.P, i, side) or (x, y) == (p[0], p[1])):
                    continue
                d = ((x0 + x * (x1 - x0) - mx) ** 2 + (z.Y(y) - my) ** 2) ** .5
                rank = d - (u(2) if kind == "POINT" else 0) - (u(1) if s.key == act else 0)
                if d <= u(r) and (best is None or rank < best[0]):
                    best = rank, (kind, z, s, i, side)
    if best:
        return best[1]
    s = inside
    if s is None:
        return "OUT", z, None, 0, 0
    if s.open and not z.o.hide_select:
        x0, x1 = t.x_of(region, s.k) + c, t.x_of(region, s.e) + c
        L = [(x0 + q * (x1 - x0), z.Y(v)) for q, v in s.shape[0]]
        if x1 - x0 >= u(26) and min(tween.seg(mx, my, a, b) for a, b in zip(L, L[1:]) if a[0] - u(6) <= mx <= b[0] + u(6)) <= u(5):
            return "CURVE", z, s, 0, 0
    return "BOX", z, s, 0, 0


def hover(context, event):
    """Allume ce qui est sous la souris"""
    global hot
    q = hit(context, event.mouse_region_x, event.mouse_region_y)
    new = (q[0], q[1].o.name, q[2].k if q[2] else None, q[3], q[4], event.mouse_region_x if q[0] == "CURVE" else 0) if q else None
    if new != hot:
        hot = new
        context.area.tag_redraw()
    if q:
        context.window.cursor_set({"SIZE": "MOVE_Y", "POINT": "SCROLL_XY", "HANDLE": "SCROLL_XY", "CURVE": "CROSSHAIR"}.get(q[0], "DEFAULT"))
    return q is not None


def click(context, event, o):
    """Clic dans la colonne de gauche, sous le nom du calque : le choisir"""
    forget()
    if not o.hide_select:
        anim2d.pick(context, o, event.shift or event.oskey or event.ctrl)
    return True


def forget():
    global act
    act = None
    picks.clear()


def focus(context, s, f):
    """Règle cet intervalle seul : son calque devient actif et la tête de lecture y vient, donc le volet « Intervalles » et Kease le montrent"""
    global act
    anim2d.pick(context, s.o)
    cases.span = None
    if not s.k <= context.scene.frame_current < s.e:
        cells.AK_OT_cells.show(context, min(max(f, s.k), s.e - 1))
    if act != s.key:
        picks.clear()
    act = s.key


def add(context, s):
    """Maj+clic : cet intervalle s'ajoute à ceux déjà choisis"""
    global act
    L = [*tween.chosen(context), (s.o, s.k, s.e)]
    anim2d.pick(context, s.o, True)
    a, b = min(q[1] for q in L), max(q[2] for q in L) - 1
    cases.span = tuple(dict.fromkeys(q[0].name for q in L)), a, b
    if not a <= context.scene.frame_current <= b:
        cells.AK_OT_cells.show(context, s.k)
    act = s.key
    picks.clear()


def press(context, event):
    """Clic dans la timeline : est-ce pour nous ?"""
    if hit(context, event.mouse_region_x, event.mouse_region_y) is None:
        forget()
        return False
    bpy.ops.nemo_kit.ease_strip("INVOKE_DEFAULT", True, more=event.shift or event.oskey or event.ctrl)     # True : une étape d'annulation à lui
    return True


class Live:
    """Pendant un glissé, les intermédiaires déjà là sont redessinés sur place, celui qu'on voit d'abord : aucune image n'est ajoutée ni retirée"""

    def __init__(self, L, f):
        self.ready, self.old, self.todo = {}, {}, []
        self.all = sorted(((o, k, e, n) for o, k, e in L for a, _e, mid in tween_lu.spans(o)[0] if a == k for n in mid), key=lambda q: (not q[1] <= f < q[2], abs(q[3] - f)))
        self.arc = {(o.name, k): tween_lu.read(o, k)["arc"] for o, k, _e in L}

    def set(self, new):
        self.ease, self.todo = tween.ease_of(new), list(self.all)

    def run(self, room):
        """Avance pendant ce temps au plus, en secondes, d'un dessin au moins"""
        t0, seen = time.perf_counter(), set()
        while self.todo and (not seen or time.perf_counter() - t0 < room):
            o, k, e, f = self.todo.pop(0)
            self.one(o, k, e, f)
            seen.add(o)
        for o in seen:
            anim2d.touch(o)

    def one(self, o, k, e, f):
        plans = self.ready.setdefault((o.name, k), {})
        for no, lay in enumerate(o.data.layers):
            fr = {q.frame_number: q.drawing for q in lay.frames if q.frame_number in (k, e, f)}
            if len(fr) < 3:
                continue
            if no not in plans:
                A, B = inbetween.strokes(fr[k]), inbetween.strokes(fr[e])
                plans[no] = inbetween.plan(A, B) if A or B else None
            if plans[no]:
                if (o.name, no, f) not in self.old:
                    self.old[o.name, no, f] = anim2d.pack(fr[f])
                fr[f].remove_strokes()
                inbetween.write(fr[f], inbetween.between(plans[no], self.ease((f - k) / (e - k)), self.arc[o.name, k]))

    def back(self):
        """Échap : les dessins d'avant, au trait près"""
        for (name, no, f), src in self.old.items():
            o = bpy.data.objects[name]
            dr = next(q.drawing for q in o.data.layers[no].frames if q.frame_number == f)
            dr.remove_strokes()
            anim2d.unpack(dr, src)
            anim2d.touch(o)


class AK_OT_ease_strip(bpy.types.Operator):
    "Courbe de l'intervalle : tirer un point ou une poignée, cliquer la courbe pour ajouter un point, double-clic pour le retirer"
    bl_idname = "nemo_kit.ease_strip"
    bl_label = "Courbe de l'intervalle"
    bl_options = {"REGISTER", "UNDO"}
    more: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})     # Maj ou Cmd au moment du clic

    @tl_appui.follows
    def invoke(self, context, event):
        q = hit(context, event.mouse_region_x, event.mouse_region_y)
        if q is None:
            return {"PASS_THROUGH"}
        self.zone, z, s, self.i, self.side = q
        o, t, region = z.o, T(), context.region
        self.o, self.x, self.y, self.timer = o.name, event.mouse_region_x, event.mouse_region_y, None
        self.moved = self.dirty = False
        f = cells.AK_OT_cells.at(context, event)
        what, clock = (self.zone, o.name, s.k if s else None, self.i), time.monotonic()
        twice = _last[0] == what and clock - _last[1] < max(.35, context.preferences.inputs.mouse_double_click_time / 1000)
        _last[:] = None if twice else what, clock
        if self.zone == "SIZE":
            self.tall = o.ak_courbe_h
            if twice:
                o.ak_courbe_h = TALL
                return {"FINISHED"}
            return self.start(context)
        if o.hide_select:
            return {"CANCELLED"}
        more = self.more
        L = tween.chosen(context)
        inside = s is not None and s.key in {(q[0].name, q[1]) for q in L}
        if s is None:                                   # sous un dessin tenu jusqu'au bout, ou avant le premier
            forget()
            anim2d.pick(context, o)
            cases.span = None
            cells.AK_OT_cells.show(context, f)
            return {"CANCELLED"}
        if self.zone == "BOX" and more and not inside:
            add(context, s)
            redraw()
            return {"CANCELLED"}
        alone = act == s.key and inside and len(L) == 1
        if not inside or not s.open:
            focus(context, s, f)
        elif act != s.key:
            globals()["act"] = s.key
            picks.clear()
        redraw()
        if not s.open:
            if s.kind == "HELD" and twice:
                tween.apply([(o, s.k, s.e)], {})
                return {"FINISHED"}
            say = {"HELD": "Dessin tenu : double-clic ou T pour calculer les intermédiaires", "SHORT": "Les deux dessins se suivent : insérer des images avec F5 d'abord", "EMPTY": "L'image clé suivante est vide : rien à calculer"}[s.kind]
            self.report({"INFO"}, say)
            return {"CANCELLED"}
        self.span, self.many = s, len(L) > 1
        self.L = [q for q in tween.chosen(context) if q[2] - q[1] > 1]
        self.P0 = self.P = [list(p) for p in s.P]
        x0, x1 = t.x_of(region, s.k) + middle(region), t.x_of(region, s.e) + middle(region)
        self.wide, self.high = x1 - x0, z.unit
        x, y = (self.x - x0) / self.wide, (self.y - z.base) / z.unit + z.lo
        if self.zone == "POINT":
            if twice and 0 < self.i < len(self.P0) - 1:
                self.P = C.remove(self.P0, {self.i})
                picks.clear()
                return self.keep(context)
            if more:
                picks.symmetric_difference_update({self.i})
            elif self.i not in picks:
                picks.clear()
                picks.add(self.i)
        elif self.zone == "CURVE" or self.zone == "BOX" and alone and self.wide >= t.px(26):
            self.P0, self.i = C.split(self.P0, x)
            picks.clear()
            picks.add(self.i)
            _last[0] = None
            if self.zone == "BOX":
                self.P0 = C.move(self.P0, {self.i}, 0, y - self.P0[self.i][1])
            self.zone, self.dirty = "POINT", True
            self.show(context, self.P0)
        return self.start(context)

    def start(self, context):
        self.timer = context.window_manager.event_timer_add(.03, window=context.window)
        self.live = None
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def show(self, context, P):
        self.P = P
        for o, k, _e in self.L:
            now[o.name, k] = P
        context.area.tag_redraw()

    # -------------------------------------------------- pendant le geste
    def pull(self, context, event):
        dx, dy = event.mouse_region_x - self.x, event.mouse_region_y - self.y
        u = T().px
        if not self.moved:
            if max(abs(dx), abs(dy)) < u(3):
                return
            self.moved = True
            if self.i not in picks and self.zone == "POINT":
                picks.add(self.i)
        P, i, side = self.P0, self.i, self.side
        near = u(3.5) / self.high if not (event.oskey or event.ctrl) else 0     # petit aimant sur 0 et 100 % ; Cmd l'éteint
        snap = lambda y, *more: next((v for v in (0.0, 1.0, *more) if abs(y - v) <= near), y)
        p, last = P[i], len(P) - 1
        if self.zone == "POINT" and 0 < i < last and not event.alt:
            if event.shift:                             # un seul sens à la fois
                dx, dy = (dx, 0) if abs(dx) >= abs(dy) else (0, dy)
            y = p[1] + dy / self.high
            P = C.move(P, picks, dx / self.wide, (snap(y) if dy else y) - p[1])
            at = P[i][:2]
        elif self.zone == "POINT" and 0 < i < last:     # Alt : le point sort ses deux poignées
            x, y = p[0] + dx / self.wide, p[1] + dy / self.high
            P = C.pull(C.pull(P, i, 1, max(x, 2 * p[0] - x), y if x >= p[0] else 2 * p[1] - y, False), i, -1, min(x, 2 * p[0] - x), 2 * p[1] - y if x >= p[0] else y, False)
            at = P[i][4:6]
        else:                                           # une poignée, ou un bout de courbe, qui tire la sienne
            side = side if self.zone == "HANDLE" else 1 if i == 0 else -1
            k = 4 if side > 0 else 2
            x, y = p[k] + dx / self.wide, p[k + 1] + dy / self.high
            y = snap(y, p[1])
            if event.shift:
                x, y = (x, p[1]) if abs(x - p[0]) * self.wide >= abs(y - p[1]) * self.high else (p[0], y)
            P = C.pull(P, i, side, x, y, not event.alt, self.wide, self.high)
            at = P[i][k:k + 2]
        s = self.span
        n = s.k + at[0] * (s.e - s.k) - context.scene.frame_start
        context.area.header_text_set(f"Image {n:.1f} : {at[1] * 100:.0f} %   (Maj : un seul sens, Alt : poignées à part, Cmd : sans aimant, Échap : annuler)")
        if P == self.P:
            return
        self.dirty = True
        self.show(context, P)
        if self.live is None:
            self.live = Live(self.L, context.scene.frame_current)
        self.live.set({"curve": (), **C.pack(P)})
        self.live.run(.012)

    def modal(self, context, event):
        if event.type == "TIMER":
            if self.live and self.live.todo:            # le reste des dessins, par petits bouts
                self.live.run(.012)
        elif event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            return self.drop(context)
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            return self.end(context, event)
        elif self.zone == "SIZE":
            if event.type == "MOUSEMOVE":
                bpy.data.objects[self.o].ak_courbe_h = round(self.tall + (self.y - event.mouse_region_y) / T().px(1))
                redraw()
        elif self.zone != "BOX" and (event.type == "MOUSEMOVE" or "SHIFT" in event.type or "ALT" in event.type or event.type in {"OSKEY", "LEFT_CTRL", "RIGHT_CTRL"}):
            self.pull(context, event)
        return {"RUNNING_MODAL"}

    def end(self, context, event):
        if self.zone == "SIZE":
            self.clean(context)
            return {"FINISHED"} if bpy.data.objects[self.o].ak_courbe_h != self.tall else {"CANCELLED"}
        if self.dirty and self.P != self.span.P:
            return self.keep(context)
        if not self.dirty and self.many and not (event.shift or event.oskey or event.ctrl):     # simple clic parmi plusieurs : celui-ci seul
            focus(context, self.span, cells.AK_OT_cells.at(context, event))
            if self.zone == "POINT":
                picks.add(self.i)
        return self.drop(context)

    def keep(self, context):
        live = getattr(self, "live", None)
        self.clean(context)
        tween.apply(self.L, C.pack(self.P), live and live.ready)
        return {"FINISHED"}

    def drop(self, context):
        if self.zone == "SIZE":
            bpy.data.objects[self.o].ak_courbe_h = self.tall
        elif self.dirty:
            picks.intersection_update(range(len(self.span.P)))
            if self.live:
                self.live.back()
        self.clean(context)
        return {"CANCELLED"}

    def clean(self, context):
        now.clear()
        if self.timer:
            context.window_manager.event_timer_remove(self.timer)
            self.timer = None
        context.area.header_text_set(None)
        redraw()

    def cancel(self, context):
        self.drop(context)


# ---------------------------------------------------------------- commandes et menu
def current(context):
    """L'intervalle réglé, s'il est encore là"""
    o = bpy.data.objects.get(act[0]) if act else None
    if not anim2d.drawn(o) or o != context.view_layer.objects.active:
        return None
    L, ks = tween_lu.spans(o)
    q = next((q for q in L if q[0] == act[1] and q[1] is not None and ks[q[0]] != "EMPTY"), None)
    return Span(o, *q, ks) if q else None


def key(context, do):
    """Suppr, Cmd+C et Cmd+V de la timeline : pour les points choisis, ou pour la courbe sous la souris. Sinon les cases les prennent"""
    if context.region is None or context.region.type != "WINDOW" or not context.scene.ak_courbes2d:
        return False
    if do == "ERASE":
        s = current(context) if picks else None
        if s:
            bpy.ops.nemo_kit.ease_do(do="DROP")
        return bool(s)                                  # un bout de courbe choisi ne se retire pas, mais Suppr ne doit pas atteindre le calque
    return bool(hot and hot[0] not in ("SIZE", "OUT")) and tween.here(context) is not None and bpy.ops.nemo_kit.ease_do(do=do) != {"PASS_THROUGH"}


class AK_OT_ease_do(bpy.types.Operator):
    "Courbes des intervalles"
    bl_idname = "nemo_kit.ease_do"
    bl_label = "Courbes des intervalles"
    bl_options = {"REGISTER", "UNDO"}
    do: StringProperty(options={"HIDDEN"})
    TIPS = {"SHOW": "Montrer la courbe de lissage de chaque intervalle sous les cases, pour la régler sur place (Maj+F3). Tirer un point ou une poignée ; cliquer la courbe pour ajouter un point, double-clic pour le retirer ; tirer le bas de la bande pour l'agrandir",
            "COPY": "Copier la courbe de l'intervalle (Cmd+C, la souris sur la courbe)", "PASTE": "Donner la courbe copiée aux intervalles choisis (Cmd+V, la souris sur la courbe)", "RESET": "Revenir à la courbe de départ : Doux"}

    @classmethod
    def description(cls, context, p):
        return cls.TIPS.get(p.do, cls.__doc__)

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene)

    def execute(self, context):
        global kept
        sc, do = context.scene, self.do
        if do == "SHOW":
            sc.ak_courbes2d = not sc.ak_courbes2d
            if sc.ak_courbes2d and not sc.ak_2d:
                self.report({"INFO"}, "Les courbes des intervalles se voient en Animation 2D")
            elif sc.ak_courbes2d and not any(height(context, o) for o in anim2d.drawings(context)):
                self.report({"INFO"}, "Pas encore d'intervalle : se placer entre deux dessins et appuyer sur T")
            return {"FINISHED"}
        L = tween.chosen(context)
        if not L:
            self.report({"INFO"}, "Se placer entre deux dessins")
            return {"CANCELLED"}
        if do == "COPY":
            h = tween.here(context) or L[0]
            q = tween_lu.read(*h[:2])
            kept = {"curve": q["curve"], "pts": q["pts"]}
            self.report({"INFO"}, "Courbe de l'intervalle copiée")
            return {"CANCELLED"}
        if do == "PASTE":
            if kept is None:
                self.report({"INFO"}, "Copier d'abord la courbe d'un intervalle")
                return {"CANCELLED"}
            new = kept
        elif do == "RESET":
            new = {"curve": tween_lu.SOFT, "pts": None}
        else:
            s = current(context)
            mine = {i for i in picks if s and 0 < i < len(s.P) - 1}
            if not mine:
                return {"CANCELLED"}
            P = C.remove(s.P, mine) if do == "DROP" else s.P
            for i in mine if do in ("SMOOTH", "CORNER") else ():
                P = (C.soften if do == "SMOOTH" else C.corner)(P, i)
            new = C.pack(P)
        if do != "DROP" and do not in ("SMOOTH", "CORNER") or len(new.get("pts") or ()) < 3:
            picks.clear()
        tween.apply(L, new)
        redraw()
        return {"FINISHED"}


class AK_MT_ease_strip(bpy.types.Menu):
    bl_label = "Courbe de l'intervalle"

    def draw(self, context):
        l = self.layout
        do = lambda text, d, icon="NONE": setattr(l.operator("nemo_kit.ease_do", text=text, icon=icon), "do", d)
        s = current(context)
        if s and any(0 < i < len(s.P) - 1 for i in picks):
            do("Point lisse", "SMOOTH")
            do("Point d'angle", "CORNER")
            do("Supprimer le point    Suppr", "DROP")
            l.separator()
        h = tween.here(context)
        if h:
            q = tween_lu.read(*h[:2])
            is_ = tween.cut_curve(q) if q["step"] else ""
            for k, n, _c in tween.EASES:
                l.operator("nemo_kit.ease2d", text=n, icon="CHECKMARK" if k == is_ else "BLANK1").kind = k
            if kease_appel.there():
                l.operator("nemo_kit.ease2d", text="Appliquer la courbe de Kease", icon="BLANK1").kind = "KEASE"
            l.separator()
            do("Copier la courbe    Cmd+C", "COPY")
            r = l.column()
            r.enabled = kept is not None
            r.operator("nemo_kit.ease_do", text="Coller la courbe    Cmd+V").do = "PASTE"
            do("Réinitialiser", "RESET")
            l.separator()
            l.operator("nemo_kit.frames", text="Refaire" if q["step"] else "Calculer (T)").do = "TWEEN"
            l.operator("nemo_kit.frames", text="Effacer les intervalles").do = "UNTWEEN"
            l.operator("nemo_kit.pairs")
            l.separator()
        do("Masquer les courbes    Maj+F3", "SHOW")


def menu(context, event, sub):
    """Clic droit sur la bande"""
    if not sub or sub[1] != CV:
        return False
    o = sub[0]
    if o.hide_select:
        return True
    q = hit(context, event.mouse_region_x, event.mouse_region_y)
    s = q[2] if q else None
    if s is None:
        anim2d.pick(context, o)
    elif s.key not in {(a.name, k) for a, k, _e in tween.chosen(context)} or act != s.key:
        if s.key not in {(a.name, k) for a, k, _e in tween.chosen(context)}:
            focus(context, s, cells.AK_OT_cells.at(context, event))
        globals()["act"] = s.key
        picks.clear()
    if s and q[0] == "POINT" and q[3] not in picks:
        picks.clear()
        picks.add(q[3])
    redraw()
    bpy.ops.wm.call_menu(name="AK_MT_ease_strip")
    return True


def button(l, context):
    l.operator("nemo_kit.ease_do", text="", icon="IPO_EASE_IN_OUT", depress=context.scene.ak_courbes2d).do = "SHOW"


FIND = [("Courbes des intervalles", "Graphe de lissage, easing, Graph Editor, courbe de vitesse, dessins intermédiaires, tween", "nemo_kit.ease_do", {"do": "SHOW"}, 0)]


def _shown(self, context):
    """Bande cachée : la liste est plus courte, on ne reste pas au-delà de sa fin"""
    t = T()
    forget()
    for w in context.window_manager.windows if t else ():
        for a in w.screen.areas:
            if a.type == "DOPESHEET_EDITOR" and not a_blender(a.spaces.active):
                r = next(r for r in a.regions if r.type == "WINDOW")
                with context.temp_override(window=w, area=a, region=r):
                    rows, subs, _y, rh = t.rows(bpy.context, r)
                    tall = sum(q[3] - q[2] for q in subs) + (len(rows) + 1) * rh
                    self.ak_defile = int(max(0, min(self.ak_defile, tall - t.marker_band(r)[0] + t.foot(r)[1])))
                a.tag_redraw()


@bpy.app.handlers.persistent
def _clear(*_a):
    """Projet ouvert, annulation : rien de ce qui était tenu n'est encore vrai"""
    global hot
    hot = None
    now.clear()
    picks.clear()


@bpy.app.handlers.persistent
def _loaded(*_a):
    _clear()
    forget()
    pace.clear()
    _ask.clear()


classes = (AK_OT_ease_strip, AK_OT_ease_do, AK_MT_ease_strip)
HOOKS = (("undo_post", _clear), ("redo_post", _clear), ("load_pre", _loaded))


def register():
    bpy.types.Scene.ak_courbes2d = BoolProperty(name="Courbes des intervalles", description="Montrer la courbe de lissage de chaque intervalle sous les cases", default=False, update=_shown)
    bpy.types.Object.ak_courbe_h = IntProperty(name="Hauteur des courbes", default=TALL, min=LEAST, max=MOST)
    for c in classes:
        bpy.utils.register_class(c)
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)
    tl_rows.below.append(below)


def unregister():
    if below in tl_rows.below:
        tl_rows.below.remove(below)
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    if bpy.app.timers.is_registered(learn):
        bpy.app.timers.unregister(learn)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.Scene.ak_courbes2d, bpy.types.Object.ak_courbe_h
