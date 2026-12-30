"""La timeline de cases du mode Animation 2D, dessinée et manipulée comme celle de Nemo.
Carré plein : un dessin. Carré vide : image clé vide. Carré cerclé : dessin lié. Bande teintée : dessin tenu. Petit trait en fin de bande : à glisser pour tenir plus ou moins longtemps."""
import colorsys
import bpy
from bpy.props import BoolProperty
from . import anim2d, cases, liens, pelure, reperes, tl_appui, tween_lu
from .reperes import T
from .style import ACCENT, ACCENT_HI, BG, DIM, PANEL, PANEL2, TEXT, rgb

RED, BLUE = "FF4D4D", "4D8CFF"
ghost = None                                           # pendant un glissé : {nom: {ancienne clé: nouvelle}}
ends = {}                                              # fin provisoire du dernier dessin d'un calque
hot = None                                             # fin de tenue sous la souris : (nom, image clé)


def holds(o, sc, ks=None):
    """[(image clé, dernière image tenue, sorte)] d'un calque"""
    ks = anim2d.keys(o) if ks is None else ks
    end = ends.get(o.name, T().span_of(o, sc)[1])
    fr = list(ks)
    return [(k, (n - 1) if n is not None else max(k, end), ks[k]) for k, n in zip(fr, fr[1:] + [None])]


def ink(s, side):
    """La couleur des fantômes de ce côté, dans la compo"""
    return tuple(s.ak_onion_color_in if side == "IN" else s.ak_onion_color_out)


def tint(s, side):
    """La même en sourdine, pour l'interface : une barre ou un repère ne doit pas prendre l'œil à la place du dessin"""
    h, t, v = colorsys.rgb_to_hsv(*ink(s, side))
    return colorsys.hsv_to_rgb(h, t * .5, v * .72)


def onion_ks(context):
    """Les dessins du calque choisi, que compte la pelure d'oignon"""
    o = context.view_layer.objects.active
    return anim2d.keys(o) if anim2d.drawn(o) else {}


def onion_ends(context):
    """Première et dernière images montrées. En dessins : là où commencent le premier et le dernier dessin montrés"""
    sc = context.scene
    f = sc.frame_current
    if sc.ak_onion_by == "FRAME":
        return f - sc.ak_onion_in, f + sc.ak_onion_out
    old, new = pelure.shown(onion_ks(context), f, sc.ak_onion_in, sc.ak_onion_out, sc.ak_onion_keys)
    return old[0] if old else f, new[-1] if new else f


def onion_set(context, side, x):
    """Le repère rouge (IN) ou bleu (OUT) est tiré jusqu'à x, en images"""
    sc = context.scene
    f, g = sc.frame_current, round(x) - (side == "OUT")
    if sc.ak_onion_by == "FRAME":
        n = f - g if side == "IN" else g - f
    else:
        old, new = pelure.shown(onion_ks(context), f, 10 ** 6, 10 ** 6, sc.ak_onion_keys)
        n = sum(g <= k for k in old) if side == "IN" else sum(k <= g for k in new)
    setattr(sc, "ak_onion_in" if side == "IN" else "ak_onion_out", max(0, n))


def draw(ctx, p, X, rows, y_top, words):
    t, region, sc = T(), ctx.region, ctx.scene
    u, w, cf = t.px, region.width, sc.frame_current
    ppf = 1 / max(t.frames_per_pixel(region), 1e-6)
    f0 = int(region.view2d.region_to_view(0, 0)[0]) - 1
    f1 = int(region.view2d.region_to_view(w, 0)[0]) + 1
    wa, wb = t.work_span(sc)
    mine = [r for r in rows if anim2d.drawn(r[1]) and r[3] > 0 and r[2] < y_top]
    for _i, o, y0, y1 in mine:
        c, on, cy = t.tint_of(o), o.ak_visible, (y0 + y1) / 2
        k_on, (a, z) = (1 if on else .35), t.span_of(o, sc)
        z = ends.get(o.name, z)
        ks = anim2d.keys(o)
        if ghost and o.name in ghost:
            mv = ghost[o.name]
            ks = dict(sorted({**{k: v for k, v in ks.items() if k not in mv and k not in mv.values()}, **{mv[k]: ks[k] for k in mv if k in ks}}.items()))
        p.rect(0, y0 + 1, w, y1 - 1, rgb(PANEL2 if o.select_get() else PANEL))
        for k, e, kind in holds(o, sc, ks):
            if e < f0 or k > f1:
                continue
            x0, x1 = max(-9, X(k)), min(w + 9, X(e + 1))
            if kind == "EMPTY":
                p.rect(x0, y0 + 1, x1, y1 - 1, rgb(TEXT, .035))
            else:
                p.rect(x0, y0 + 1, x1, y1 - 1, c + ((.12 if kind == "TWEEN" else .24) * k_on,))
                if kind == "FULL":
                    p.rect(x0, y0 + 1, min(x1, X(k + 1)), y1 - 1, c + (.16 * k_on,))
        if ppf >= 5:
            for f in range(max(f0, sc.frame_start), min(f1, sc.frame_end + 1) + 1):
                x = round(X(f))
                p.rect(x, y0 + 1, x + 1, y1 - 1, rgb(BG, .95 if (f - sc.frame_start) % 5 == 0 else .5))
        for k, e, _mid in tween_lu.spans(o)[0]:            # intervalle direct : un trait relie ses deux dessins
            if _mid and e is not None and k <= f1 and e >= f0 and tween_lu.read(o, k)["live"]:
                p.rect(max(0, X(k) + ppf / 2), cy - u(.75), min(w, X(e) + ppf / 2), cy + u(.75), c + (.8 * k_on,))
        r = min(u(4.5), ppf * .38)
        tied = liens.groups(o)
        here = tied.get(anim2d.holder(ks, cf), ())
        for k, e, kind in holds(o, sc, ks):
            if e < f0 or k > f1:
                continue
            cx = X(k) + min(ppf, u(24)) / 2
            if kind == "TWEEN":
                p.dot(cx, cy, r * .5, c + (.95 * k_on,))
            elif kind == "EMPTY":
                p.box(cx, cy, r, r, (0, 0, 0, 0), u(1.5), rgb(DIM, k_on), u(1.2))
            else:
                p.box(cx, cy, r, r, c + (k_on,), u(1.5))
            if k in tied and kind != "TWEEN" and not (ghost and o.name in ghost):      # dessin lié : cerclé, et plus vif s'il est le même que celui affiché
                p.dot(cx, cy, r * 1.75, (0, 0, 0, 0), rgb("FFFFFF", k_on) if k in here else c + (.75 * k_on,), u(1.6 if k in here else 1.3))
            if ppf >= 7 and kind != "TWEEN":            # fin de tenue, à glisser
                lit = hot == (o.name, k)
                x = X(e + 1) - u(3)
                p.rect(x - u(1.5), cy - u(9), x + u(1.5), cy + u(9), rgb("FFFFFF", 1) if lit else c + (.75 * k_on,), u(1))
        for x0, x1 in ((0, X(a)), (X(z + 1), w)):       # hors du calque
            p.rect(max(0, x0), y0 + 1, min(w, x1), y1 - 1, rgb(BG, .7))
        if cases.span and o.name in cases.span[0]:
            x0, x1 = max(-9, X(cases.span[1])), min(w + 9, X(cases.span[2] + 1))
            p.rect(x0, y0 + 1, x1, y1 - 1, rgb(ACCENT, .3), 0, rgb(ACCENT_HI, .95), u(1.2))
        p.rect(max(0, X(cf)), y0 + 1, min(w, X(cf + 1)), y1 - 1, rgb(TEXT, .1))
    for x0, x1 in ((0, X(wa)), (X(wb + 1), w)):
        for _i, o, y0, y1 in mine:
            p.rect(max(0, x0), y0 + 1, min(w, x1), y1 - 1, rgb(BG, .45))
    if not mine and rows:
        words.append((u(16), t.foot(region)[1] + u(14), "Pas encore de dessin : bouton Nouveau dessin, ou prendre le pinceau (Cmd+B)", u(11), rgb(DIM)))


def draw_onion(ctx, p, X):
    """Repères rouge et bleu, dans la bande des marqueurs : jusqu'où va la pelure d'oignon"""
    sc, t = ctx.scene, T()
    if not sc.ak_onion:
        return
    u, (m0, m1) = t.px, t.marker_band(ctx.region)
    a, b = onion_ends(ctx)
    x, x1 = X(sc.frame_current), X(sc.frame_current + 1)
    y0, y1 = m0 + u(3), m1 - u(3)
    red, blue = tint(sc, "IN"), tint(sc, "OUT")
    p.rect(X(a), y0, x, y1, (*red, .22), u(2))
    p.rect(x1, y0, X(b + 1), y1, (*blue, .25), u(2))
    p.rect(X(a) - u(2), y0, X(a) + u(2), y1, (*red, 1), u(1.5))
    p.rect(X(b + 1) - u(2), y0, X(b + 1) + u(2), y1, (*blue, 1), u(1.5))


def hit(context, mx, my):
    """("CELL", calque, image), ("HOLD", calque, image clé, fin), ("IN" ou "OUT") ou None"""
    t, region, sc = T(), context.region, context.scene
    u, m = t.px, t.marker_band(region)
    if m[0] <= my < m[1] and sc.ak_onion:
        a, b = onion_ends(context)
        for name, x in (("OUT", t.x_of(region, b + 1)), ("IN", t.x_of(region, a))):
            if abs(mx - x) <= u(5):
                return (name,)
    if my >= m[0] or my <= t.foot(region)[1]:
        return None
    rows, _s, y_top, _h = t.rows(context, region)
    row = t.row_at(rows, y_top, my)
    if not row or not anim2d.drawn(row[1]):
        return None
    o, y0, y1 = row[1], row[2], row[3]
    f = int(region.view2d.region_to_view(mx, 0)[0] // 1)
    if not o.hide_select and 1 / max(t.frames_per_pixel(region), 1e-6) >= 7 and abs(my - (y0 + y1) / 2) <= u(11):
        for k, e, kind in holds(o, sc):
            if kind != "TWEEN" and -u(8) <= mx - t.x_of(region, e + 1) <= u(2):
                return "HOLD", o, k, e
    return "CELL", o, f


# Ce que fait la souris sur des cases. La timeline les lit de gauche à droite, la feuille d'exposition de haut en bas : seule la façon de viser change (vise, at, choose)
class Geste:
    alt: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})
    shift: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})
    cmd: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})

    @tl_appui.follows
    def invoke(self, context, event):
        h = self.vise(context, event)
        if h is None:
            return {"PASS_THROUGH"}
        sc = context.scene
        self.kind, self.moved, self.d = h[0], False, 0
        self.f0 = self.at(context, event)
        if self.kind in ("IN", "OUT"):
            pass
        elif h[1].hide_select:
            return {"FINISHED"}
        else:
            self.o = h[1]
            inside = cases.span and self.o.name in cases.span[0] and cases.span[1] <= h[2] <= cases.span[2]
            if self.kind == "HOLD":
                anim2d.pick(context, self.o)
                self.k, self.e = h[2], h[3]
                ks = anim2d.keys(self.o)
                self.next = anim2d.after(ks, self.k)
                self.ks = list(ks)
                cases.span = None
            elif inside and not self.shift and not self.cmd:
                self.kind = "MOVE"
                self.objs = [o for o in anim2d.drawings(context) if o.name in cases.span[0] and not o.hide_select]
                self.mine = {o.name: [k for k in anim2d.keys(o) if cases.span[1] <= k <= cases.span[2]] for o in self.objs}
            else:
                old = cases.span
                anim2d.pick(context, self.o, self.shift or self.cmd)
                if self.shift and old:                # jusqu'ici, depuis la première case choisie
                    self.f0, self.first = old[1] if h[2] >= old[1] else old[2], old[0]
                else:
                    self.f0, self.first = h[2], (self.o.name,)
                self.choose(context, event)
                self.show(context, h[2])
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    @staticmethod
    def vise(context, event):
        return hit(context, event.mouse_region_x, event.mouse_region_y)

    @staticmethod
    def at(context, event):
        return int(context.region.view2d.region_to_view(event.mouse_region_x, 0)[0] // 1)

    @staticmethod
    def show(context, f):
        sc = context.scene
        sc.frame_set(max(sc.frame_start, min(sc.frame_end, f)))

    def choose(self, context, event):
        """Rectangle de cases, sur une ou plusieurs lignes"""
        t = T()
        rows = [r for r in t.rows(context, context.region)[0] if anim2d.drawn(r[1])]
        names = [r[1].name for r in rows]
        y = event.mouse_region_y
        here = next((r[1].name for r in rows if r[2] <= y < r[3]), None) or (names[0] if rows and y >= rows[0][3] else names[-1])
        q = [names.index(n) for n in (*self.first, here) if n in names]
        f = self.at(context, event)
        lo = context.scene.frame_start
        cases.span = tuple(names[min(q):max(q) + 1]), max(lo, min(self.f0, f)), max(lo, self.f0, f)

    def modal(self, context, event):
        global ghost
        sc, t = context.scene, T()
        if event.type == "MOUSEMOVE":
            f = self.at(context, event)
            d = f - self.f0
            if self.kind in ("IN", "OUT"):
                onion_set(context, self.kind, context.region.view2d.region_to_view(event.mouse_region_x, 0)[0])
            elif self.kind == "HOLD":
                self.d = max(self.k - self.e, d)
                if self.next is not None:
                    ghost = {self.o.name: {k: k + self.d for k in self.ks if k >= self.next}}
                else:
                    ends[self.o.name] = self.e + self.d
                context.area.header_text_set(f"Dessin tenu {self.e + self.d - self.k + 1} images")
            elif self.kind == "MOVE":
                self.d = max(d, sc.frame_start - cases.span[1]) if not self.moved else max(d, sc.frame_start - self.span0[1])
                if self.d and not self.moved:
                    self.moved, self.span0 = True, cases.span
                if self.moved:
                    cases.span = self.span0[0], self.span0[1] + self.d, self.span0[2] + self.d
                    ghost = None if self.alt else {n: {k: k + self.d for k in ks} for n, ks in self.mine.items()}
                    context.area.header_text_set(f"{'Copier' if self.alt else 'Déplacer'} de {self.d:+d} image{'s' * (abs(self.d) > 1)}")
            else:
                self.moved |= f != self.f0
                self.choose(context, event)
            context.area.tag_redraw()
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            return self.end(context, event, True)
        elif event.type in {"ESC", "RIGHTMOUSE"}:
            return self.end(context, event, False)
        return {"RUNNING_MODAL"}

    def end(self, context, event, keep):
        global ghost
        ghost = None
        ends.clear()
        context.area.header_text_set(None)
        context.area.tag_redraw()
        sc, t = context.scene, T()
        if not keep:
            if self.kind == "MOVE" and self.moved:
                cases.span = self.span0
            return {"CANCELLED"}
        if self.kind == "HOLD" and self.d:
            if self.next is not None:
                anim2d.shift(self.o, self.next, self.d)
            else:
                t.give_span(self.o, sc)
                t.set_span(self.o, t.span_of(self.o, sc)[0], self.e + self.d)
                t.refresh_visibility(sc)
        elif self.kind == "MOVE":
            if self.moved and self.d:
                for o in self.objs:
                    ks = self.mine[o.name]
                    if self.alt:
                        for k in sorted(ks, reverse=self.d > 0):
                            anim2d.copy_key(o, k, k + self.d)
                    else:
                        anim2d.remap(o, {k: k + self.d for k in ks})
                self.show(context, sc.frame_current + self.d if self.span0[1] <= sc.frame_current <= self.span0[2] else sc.frame_current)
            elif not self.moved:                       # simple clic dans la sélection : on repart de cette case
                f = self.at(context, event)
                cases.span = (self.o.name,), f, f
                anim2d.pick(context, self.o)
                self.show(context, f)
        elif self.kind == "CELL" and self.moved:
            for o in anim2d.drawings(context):          # les lignes traversées sont choisies aussi
                if o.name in cases.span[0] and context.mode == "OBJECT" and not o.hide_select:
                    o.select_set(True)
            if not cases.span[1] <= sc.frame_current <= cases.span[2]:
                self.show(context, cases.span[1])
        sc.frame_set(sc.frame_current)
        if self.d and self.kind in ("HOLD", "MOVE"):    # frame_set vient d'avaler l'annonce du changement
            from .tween import soon
            for o in [self.o] if self.kind == "HOLD" else self.objs:
                soon(o)
        for a in reperes.partout(context):
            a.tag_redraw()
        return {"FINISHED"}


class AK_OT_cells(Geste, bpy.types.Operator):
    "Cases : cliquer pour aller à l'image, glisser pour en choisir plusieurs, glisser les cases choisies pour les déplacer (Alt : copier)"
    bl_idname = "nemo_kit.cells"
    bl_label = "Cases de dessin"
    bl_options = {"REGISTER", "UNDO"}


def hover(context, event):
    """Allume la fin de tenue sous la souris"""
    global hot
    h = hit(context, event.mouse_region_x, event.mouse_region_y)
    now = (h[1].name, h[2]) if h and h[0] == "HOLD" else None
    context.window.cursor_set("MOVE_X" if h and h[0] in ("HOLD", "IN", "OUT") else "DEFAULT")
    if now != hot:
        hot = now
        context.area.tag_redraw()
    return h is not None


classes = (AK_OT_cells,)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
