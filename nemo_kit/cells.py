"""La timeline de cases du mode Animation 2D, dessinée et manipulée comme celle de Nemo.
Carré plein : un dessin. Carré vide : image clé vide. Bande teintée : dessin tenu. Petit trait en fin de bande : à glisser pour tenir plus ou moins longtemps."""
import bpy
from bpy.props import BoolProperty
from . import anim2d, keybar, tl_appui, tween
from .style import ACCENT, ACCENT_HI, BG, DIM, PANEL, PANEL2, PANEL3, TEXT, rgb
from .units import T

RED, BLUE = "FF4D4D", "4D8CFF"
span = None                                            # cases choisies : (noms des calques, première image, dernière image)
ghost = None                                           # pendant un glissé : {nom: {ancienne clé: nouvelle}}
ends = {}                                              # fin provisoire du dernier dessin d'un calque
hot = None                                             # fin de tenue sous la souris : (nom, image clé)


def range_of(context):
    """Les images visées par une commande : les cases choisies, sinon l'image courante"""
    f = context.scene.frame_current
    if span and span[1] <= f <= span[2] and any(o.name in span[0] for o in anim2d.targets(context)):
        return span[1], span[2]
    return f, f


def holds(o, sc, ks=None):
    """[(image clé, dernière image tenue, sorte)] d'un calque"""
    ks = anim2d.keys(o) if ks is None else ks
    end = ends.get(o.name, T().span_of(o, sc)[1])
    fr = list(ks)
    return [(k, (n - 1) if n is not None else max(k, end), ks[k]) for k, n in zip(fr, fr[1:] + [None])]


def onion_ks(context):
    """Les images clés comptées par la pelure d'oignon : celles du calque choisi"""
    o = context.view_layer.objects.active
    return list(anim2d.keys(o)) if anim2d.drawn(o) else []


def onion_ends(context):
    """Première et dernière images montrées. En dessins : là où commencent le premier et le dernier dessin montrés"""
    sc = context.scene
    f = sc.frame_current
    if sc.ak_onion_by == "FRAME":
        return f - sc.ak_onion_in, f + sc.ak_onion_out
    ks = onion_ks(context)
    now = anim2d.holder(ks, f)
    old, new = [k for k in ks if now is not None and k < now], [k for k in ks if k > f]
    return old[-sc.ak_onion_in:][0] if old and sc.ak_onion_in else f, new[:sc.ak_onion_out][-1] if new and sc.ak_onion_out else f


def onion_set(context, side, x):
    """Le repère rouge (IN) ou bleu (OUT) est tiré jusqu'à x, en images"""
    sc = context.scene
    f, g = sc.frame_current, round(x) - (side == "OUT")
    if sc.ak_onion_by == "FRAME":
        n = f - g if side == "IN" else g - f
    else:
        ks = onion_ks(context)
        now = anim2d.holder(ks, f)
        n = sum(g <= k and now is not None and k < now for k in ks) if side == "IN" else sum(f < k <= g for k in ks)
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
        for k, e, _mid in tween.spans(o)[0]:            # intervalle direct : un trait relie ses deux dessins
            if _mid and e is not None and k <= f1 and e >= f0 and tween.read(o, k)["live"]:
                p.rect(max(0, X(k) + ppf / 2), cy - u(.75), min(w, X(e) + ppf / 2), cy + u(.75), c + (.8 * k_on,))
        r = min(u(4.5), ppf * .38)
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
            if ppf >= 7 and kind != "TWEEN":            # fin de tenue, à glisser
                lit = hot == (o.name, k)
                x = X(e + 1) - u(3)
                p.rect(x - u(1.5), cy - u(9), x + u(1.5), cy + u(9), rgb("FFFFFF", 1) if lit else c + (.75 * k_on,), u(1))
        for x0, x1 in ((0, X(a)), (X(z + 1), w)):       # hors du calque
            p.rect(max(0, x0), y0 + 1, min(w, x1), y1 - 1, rgb(BG, .7))
        if span and o.name in span[0]:
            x0, x1 = max(-9, X(span[1])), min(w + 9, X(span[2] + 1))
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
    p.rect(X(a), y0, x, y1, rgb(RED, .22), u(2))
    p.rect(x1, y0, X(b + 1), y1, rgb(BLUE, .25), u(2))
    p.rect(X(a) - u(2), y0, X(a) + u(2), y1, rgb(RED), u(1.5))
    p.rect(X(b + 1) - u(2), y0, X(b + 1) + u(2), y1, rgb(BLUE), u(1.5))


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


class AK_OT_cells(bpy.types.Operator):
    "Cases : cliquer pour aller à l'image, glisser pour en choisir plusieurs, glisser les cases choisies pour les déplacer (Alt : copier)"
    bl_idname = "nemo_kit.cells"
    bl_label = "Cases de dessin"
    bl_options = {"REGISTER", "UNDO"}
    alt: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})
    shift: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})
    cmd: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})

    @tl_appui.follows
    def invoke(self, context, event):
        global span
        h = hit(context, event.mouse_region_x, event.mouse_region_y)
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
            inside = span and self.o.name in span[0] and span[1] <= h[2] <= span[2]
            if self.kind == "HOLD":
                anim2d.pick(context, self.o)
                self.k, self.e = h[2], h[3]
                ks = anim2d.keys(self.o)
                self.next = anim2d.after(ks, self.k)
                self.ks = list(ks)
                span = None
            elif inside and not self.shift and not self.cmd:
                self.kind = "MOVE"
                self.objs = [o for o in anim2d.drawings(context) if o.name in span[0] and not o.hide_select]
                self.mine = {o.name: [k for k in anim2d.keys(o) if span[1] <= k <= span[2]] for o in self.objs}
            else:
                old = span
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
    def at(context, event):
        return int(context.region.view2d.region_to_view(event.mouse_region_x, 0)[0] // 1)

    @staticmethod
    def show(context, f):
        sc = context.scene
        sc.frame_set(max(sc.frame_start, min(sc.frame_end, f)))

    def choose(self, context, event):
        """Rectangle de cases, sur une ou plusieurs lignes"""
        global span
        t = T()
        rows = [r for r in t.rows(context, context.region)[0] if anim2d.drawn(r[1])]
        names = [r[1].name for r in rows]
        y = event.mouse_region_y
        here = next((r[1].name for r in rows if r[2] <= y < r[3]), None) or (names[0] if rows and y >= rows[0][3] else names[-1])
        q = [names.index(n) for n in (*self.first, here) if n in names]
        f = self.at(context, event)
        lo = context.scene.frame_start
        span = tuple(names[min(q):max(q) + 1]), max(lo, min(self.f0, f)), max(lo, self.f0, f)

    def modal(self, context, event):
        global span, ghost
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
                self.d = max(d, sc.frame_start - span[1]) if not self.moved else max(d, sc.frame_start - self.span0[1])
                if self.d and not self.moved:
                    self.moved, self.span0 = True, span
                if self.moved:
                    span = self.span0[0], self.span0[1] + self.d, self.span0[2] + self.d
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
        global span, ghost
        ghost = None
        ends.clear()
        context.area.header_text_set(None)
        context.area.tag_redraw()
        sc, t = context.scene, T()
        if not keep:
            if self.kind == "MOVE" and self.moved:
                span = self.span0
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
                span = (self.o.name,), f, f
                anim2d.pick(context, self.o)
                self.show(context, f)
        elif self.kind == "CELL" and self.moved:
            for o in anim2d.drawings(context):          # les lignes traversées sont choisies aussi
                if o.name in span[0] and context.mode == "OBJECT" and not o.hide_select:
                    o.select_set(True)
            if not span[1] <= sc.frame_current <= span[2]:
                self.show(context, span[1])
        sc.frame_set(sc.frame_current)
        for a in context.screen.areas:
            a.tag_redraw()
        return {"FINISHED"}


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


# ---------------------------------------------------------------- menus et barre
def _f(l, text, do, n=0, icon="NONE"):
    o = l.operator("nemo_kit.frames", text=text, icon=icon)
    o.do, o.n = do, n


class AK_MT_step(bpy.types.Menu):
    bl_label = "Tenir chaque dessin"

    def draw(self, context):
        for n, s in ((1, "1 image"), (2, "2 images"), (3, "3 images"), (4, "4 images"), (6, "6 images")):
            _f(self.layout, s, "STEP", n)


class AK_MT_repeat(bpy.types.Menu):
    bl_label = "Répéter la sélection"

    def draw(self, context):
        for n in (1, 2, 3, 5, 10):
            _f(self.layout, f"{n} fois", "REPEAT", n)


class AK_MT_tween(bpy.types.Menu):
    bl_label = "Intervalles"

    def draw(self, context):
        for n, s in ((1, "Un dessin par image (T)"), (2, "Un dessin toutes les 2 images"), (3, "Un dessin toutes les 3 images")):
            _f(self.layout, s, "TWEEN", n)
        self.layout.separator()
        self.layout.operator("nemo_kit.pairs")
        self.layout.operator("nemo_kit.ease_do", text="Courbes des intervalles    Maj+F3", icon="CHECKMARK" if context.scene.ak_courbes2d else "BLANK1").do = "SHOW"
        _f(self.layout, "Effacer les intervalles", "UNTWEEN")


class AK_MT_cells(bpy.types.Menu):
    bl_label = "Images"

    def draw(self, context):
        l = self.layout
        for t, d in (("Insérer une image    F5", "INSERT"), ("Insérer une image clé    F6", "KEY"), ("Insérer une image clé vide    F7", "BLANK"), ("Dupliquer le dessin    D", "DUP")):
            _f(l, t, d)
        l.separator()
        for t, d in (("Supprimer les images    Maj+F5", "REMOVE"), ("Effacer l'image clé    Maj+F6", "CLEAR")):
            _f(l, t, d)
        l.separator()
        for t, d in (("Couper", "CUT"), ("Copier", "COPY"), ("Coller", "PASTE")):
            _f(l, t, d)
        l.separator()
        l.menu("AK_MT_step")
        l.menu("AK_MT_repeat")
        l.menu("AK_MT_tween")
        _f(l, "Convertir en images clés", "CONVERT")
        _f(l, "Inverser l'ordre des dessins", "REVERSE")
        l.separator()
        _f(l, "Nouveau calque de dessin", "LAYER")
        l.menu("AK_MT_layer", text="Calque")


class AK_PT_onion(bpy.types.Panel):
    bl_label = "Pelure d'oignon"
    bl_space_type = "DOPESHEET_EDITOR"
    bl_region_type = "HEADER"
    bl_options = {"INSTANCED"}
    bl_ui_units_x = 11

    def draw(self, context):
        s, l = context.scene, self.layout
        l.active = s.ak_onion
        l.row().prop(s, "ak_onion_by", expand=True)
        r = l.row(align=True)
        r.prop(s, "ak_onion_in")
        r.prop(s, "ak_onion_out")
        l.prop(s, "ak_onion_opacity", slider=True)
        for a in context.screen.areas:
            if a.type == "VIEW_3D":
                l.prop(a.spaces.active.overlay, "use_gpencil_onion_skin_active_object", text="Seulement le calque choisi")
                break


def head(self, context):
    """La barre au-dessus des cases"""
    from . import ease_strip
    s, l, ts = context.scene, self.layout, context.scene.tool_settings
    r = l.row(align=True)
    q = r.row()
    q.ui_units_x = 3
    q.prop(s, "ak_timecode", text="")
    r.label(text=f"/ {s.frame_end - s.frame_start}")
    keybar.play(l, context)
    l.separator(factor=.5)
    _f(l, "Nouveau dessin", "LAYER", icon="ADD")
    r = l.row(align=True)
    for t, d in (("Image", "INSERT"), ("Clé", "KEY"), ("Clé vide", "BLANK")):
        _f(r, t, d)
    r = l.row(align=True)
    _f(r, "", "REMOVE", icon="REMOVE")
    _f(r, "", "DUP", icon="DUPLICATE")
    r = l.row(align=True)
    r.menu("AK_MT_step", text="Tenir")
    r.popover("AK_PT_tween_pop", text="Intervalles")
    ease_strip.button(r, context)
    l.separator_spacer()
    r = l.row(align=True)
    r.prop(s, "ak_onion", text="Pelure d'oignon", icon="ONIONSKIN_ON" if s.ak_onion else "ONIONSKIN_OFF", toggle=True)
    r.popover("AK_PT_onion", text="")
    l.prop(ts, "use_keyframe_insert_auto", text="", icon="RECORD_ON" if ts.use_keyframe_insert_auto else "RECORD_OFF")
    r = l.row()
    r.ui_units_x = 4
    r.prop(s.render, "fps", text="i/s")
    r = l.row(align=True)
    r.operator("nemo_kit.find", text="", icon="VIEWZOOM")


classes = (AK_OT_cells, AK_MT_step, AK_MT_repeat, AK_MT_tween, AK_MT_cells, AK_PT_onion)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
