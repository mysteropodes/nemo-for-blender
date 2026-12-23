"""Tout ce qui se tire dans la zone des barres : clés, points d'entrée et de sortie, calques, rectangle de sélection, bandes du haut.
Et les gestes repris de Nemo : boîte de clés, boîte de calques, influence, TimeOffset."""
import math
import bpy
from . import cage, drawings, expr_field, folders, links, precomp, remap, skin, tl_appui, tl_bords, tl_data, tl_defile, tl_gestes, tl_keys, tlinks
from .gfx import width
from .style import ACCENT, ACCENT_HI, BG, PANEL3, TEXT, rgb
from .mouse import in_timeline
from .units import T

EDGE = 6                                               # largeur saisissable d'un bord, en pixels d'interface
CARRY = {"KEY", "SPAN", "K_FILL", "EDGE"}              # ces gestes emportent ensemble les clés et les points choisis
hover = None                                           # zone sous la souris, pour l'allumer au dessin
guide = None                                           # image aimantée pendant un geste
written = []                                           # expressions affichées : (x0, x1, y0, y1, calque, propriété, composante)
offset = None                                          # TimeOffset en cours : (image, écart)


# ---------------------------------------------------------------- lecture
def chosen(fcs):
    return [(fc, k) for fc in fcs for k in fc.keyframe_points if k.select_control_point]


def key_rows(subs):
    """[(rang, y0, y1, [(courbe, clé)])] des lignes de propriété qui ont des clés sélectionnées"""
    t, out = T(), []
    for n, (o, p, y0, y1, ci) in enumerate(subs):
        if p.startswith("\x00") or o.hide_select:
            continue
        ks = chosen(t.curves_for(o, p, ci))
        if ks:
            out.append((n, y0, y1, ks))
    return out


def key_box(region, subs):
    """Boîte autour des clés sélectionnées, à partir de deux lignes"""
    t, r = T(), key_rows(subs)
    if len(r) < 2:
        return None
    fr = [k.co.x for q in r for _f, k in q[3]]
    return t.x_of(region, min(fr)) - t.px(8), r[-1][1], t.x_of(region, max(fr)) + t.px(8), r[0][2], r


def layer_box(region, rows, ends=True):
    """Boîte des calques sélectionnés, à partir de deux ; les clés donnent les bords d'espacement"""
    t, r = T(), [q for q in rows if q[1].select_get() and not q[1].hide_select]
    if len(r) < 2:
        return None
    fr = [k.co.x for fc in t.all_curves([q[1] for q in r]) for k in fc.keyframe_points]
    ends = (t.x_of(region, min(fr)), t.x_of(region, max(fr))) if ends and fr and max(fr) > min(fr) else None
    return 0, r[-1][2], region.width, r[0][3], r, ends


def influence(fc, k, side):
    """Influence d'une clé en %, comme la vitesse d'image clé d'After"""
    prev, nxt = T().around(fc, k)
    o = prev if side == "IN" else nxt
    if o is None:
        return None
    if (prev if side == "IN" else k).interpolation != "BEZIER":
        return 0
    h = k.handle_left if side == "IN" else k.handle_right
    return max(0, min(100, abs(h.x - k.co.x) / max(abs(o.co.x - k.co.x), 1e-6) * 100))


def set_influence(pairs, side, v, update=True):
    """Change la longueur de la poignée ; sa pente, donc la vitesse, reste celle de la clé"""
    t, v = T(), max(.1, min(100, v))
    for fc, k in pairs:
        prev, nxt = t.around(fc, k)
        o = prev if side == "IN" else nxt
        if o is None:
            continue
        left = side == "IN"
        seg = prev if left else k
        if seg.interpolation == "CONSTANT":
            continue
        h, x, y = (k.handle_left if left else k.handle_right).copy(), k.co.x, k.co.y
        slope = (h.y - y) / (h.x - x) if seg.interpolation == "BEZIER" and abs(h.x - x) > 1e-4 else 0
        if seg.interpolation != "BEZIER":              # la clé d'en face reste droite : seul ce côté s'adoucit
            far = k if o is prev else o
            seg.interpolation = "BEZIER"
            a, b = (prev, k) if left else (k, nxt)
            a.handle_right_type = b.handle_left_type = "FREE"
            third = (b.co - a.co) / 3
            a.handle_right, b.handle_left = a.co + third, b.co - third
        k.handle_left_type = k.handle_right_type = "FREE"
        nx = x + (o.co.x - x) * v / 100
        if left:
            k.handle_left = (nx, y + slope * (nx - x))
        else:
            k.handle_right = (nx, y + slope * (nx - x))
    if update:                                         # invalide les clés gardées en mémoire : jamais pendant un glissé
        for fc in {fc.as_pointer(): fc for fc, _k in pairs}.values():
            fc.update()


def ease_tabs(region, subs, mx, my):
    """Cases d'influence de la clé sélectionnée la plus proche de la souris : [(côté, x0, x1, y, valeur)]"""
    t, u = T(), T().px
    for o, p, y0, y1, ci in subs:
        if not (y0 <= my < y1) or p.startswith("\x00") or o.hide_select:
            continue
        best = None
        for fc, k in chosen(t.curves_for(o, p, ci)):
            d = abs(t.x_of(region, k.co.x) - mx)
            if d <= u(52) and (best is None or d < best[0]):
                best = d, fc, k
        if not best or best[2].interpolation == "CONSTANT":
            return []
        _d, fc, k = best
        x, out = t.x_of(region, k.co.x), []
        for side, o2 in zip(("IN", "OUT"), t.around(fc, k)):
            if o2 is not None and abs(t.x_of(region, o2.co.x) - x) >= u(46):
                a = x - u(45) if side == "IN" else x + u(9)
                out.append((side, a, a + u(36), (y0 + y1) / 2, influence(fc, k, side)))
        return out
    return []


def on_label(region, sc, mx, my):
    """Sur la case de la tête de lecture, dans la règle ?"""
    t = T()
    return my > region.height - t.px(23) and abs(mx - t.x_of(region, sc.frame_current)) <= t.px(28)


def hit(context, mx, my, event=None):
    """Zone de geste sous la souris : (nom, données) ou None"""
    t, region, sc = T(), context.region, context.scene
    u, e = t.px, t.px(EDGE)
    rows, subs, y_top, _rh = t.rows(context, region)
    if my >= t.marker_band(region)[0] or my <= t.foot(region)[1]:
        return None
    for side, a, b, y, v in ease_tabs(region, subs, mx, my):
        if a <= mx <= b and abs(my - y) <= u(9):
            return "EASE", (side, v)
    for x0, x1, y0, y1, o, p, ci in written:
        if x0 <= mx <= x1 and y0 <= my < y1:
            return "EXPR", (o, p, ci)
    z = expr_field.hit(region, subs, mx, my)
    if z:
        return z
    row, sub = t.row_at(rows, y_top, my), t.row_at(subs, y_top, my)
    if sub and not sub[1].startswith("\x00") and not sub[0].hide_select:
        o, p, _y0, _y1, ci = sub
        near = [f for f, _s in t.key_marks(o, p, ci) if abs(mx - t.x_of(region, f)) <= u(t.KEY_GRAB)]
        if near:
            return "KEY", (o, p, ci, min(near, key=lambda f: abs(mx - t.x_of(region, f))))
    if sub and sub[1] == t.ROW_FOLDER:                   # la barre d'un dossier emporte tout ce qu'il contient
        r = folders.span(sub[0], sc)
        if r and not sub[0].ak_lock:
            x0, x1 = t.x_of(region, r[0]), t.x_of(region, r[1] + 1)
            side = tl_bords.side_at(mx, x0, x1)
            if side:
                return "EDGE", (sub[0], side)
            if x0 <= mx <= x1:
                return "F_MOVE", sub[0]
    b = keys = key_box(region, subs)
    if b and b[0] - e <= mx <= b[2] + e and b[1] - e / 2 <= my <= b[3] + e / 2:
        return ("K_LEFT" if mx < b[0] + e else "K_RIGHT" if mx > b[2] - e else "K_TOP" if my > b[3] - e else "K_BOTTOM" if my < b[1] + e else "K_FILL"), b
    if sub and not sub[1].startswith("\x00") and not sub[0].hide_select:         # le trait entre deux clés prend les deux
        o, p, y0, y1, ci = sub
        fr = sorted({f for f, _s in t.key_marks(o, p, ci)})
        if abs(my - (y0 + y1) / 2) <= u(4):
            for a, c in zip(fr, fr[1:]):
                if t.x_of(region, a) < mx < t.x_of(region, c):
                    return "SPAN", (o, p, ci, a, c)
    b = layer_box(region, rows, not keys)              # des clés choisies : c'est leur boîte qui espace
    if b and b[1] <= my <= b[3]:
        if my > b[3] - e * .7 or my < b[1] + e * .7:
            return ("L_TOP" if my > b[3] - e else "L_BOTTOM"), b
    if row and not row[1].hide_select:
        o = row[1]
        a, z = t.span_of(o, sc)
        x0, x1 = t.x_of(region, a), t.x_of(region, z + 1)
        side = tl_bords.side_at(mx, x0, x1)
        if side:
            return "EDGE", (o, side)
    if b and b[5] and b[1] <= my <= b[3]:
        for name, x in zip(("L_LEFT", "L_RIGHT"), b[5]):
            if abs(mx - x) <= u(4):
                return name, b
    if row and not row[1].hide_select and x0 <= mx <= x1:
        return "B_MOVE", o
    if b and b[1] <= my <= b[3] and not sub:
        return "L_FILL", b
    return None


# ---------------------------------------------------------------- écriture
def store(keys):
    return [(k.co.x, k.handle_left.x, k.handle_right.x) for _f, k in keys]


def put(k, orig, x, fac=1.0):
    k.co.x = x
    k.handle_left.x, k.handle_right.x = x + (orig[1] - orig[0]) * fac, x + (orig[2] - orig[0]) * fac


def finish(keys):
    """Trie, puis retire les clés écrasées par une clé déplacée au même endroit"""
    for fc in {fc.as_pointer(): fc for fc, _k in keys}.values():
        fc.update()
        moved = {round(k.co.x, 2) for k in fc.keyframe_points if k.select_control_point}
        for x in moved:
            same = [i for i, k in enumerate(fc.keyframe_points) if abs(k.co.x - x) < .1]
            keep = next((i for i in same if fc.keyframe_points[i].select_control_point), None)
            for i in reversed(same):
                if i != keep:
                    fc.keyframe_points.remove(fc.keyframe_points[i], fast=True)
        fc.update()


def time_offset(context, c, n):
    """Ajoute n images à l'image c, ou en retire si n < 0 : clés, points d'entrée et de sortie et marqueurs suivent.
    Même règle que l'extension TimeOffset ; les calques verrouillés ou masqués ne bougent pas."""
    t, sc = T(), context.scene

    def move(x):
        return (x + n if x >= c else x) if n > 0 else (x + n if x >= c else c + n if x > c + n else x)
    hid = folders.marked(sc, "ak_hide")
    layers = [o for o in t.layers(context) if not o.hide_select and o.ak_visible and o not in hid]
    gone = 0
    for fc in list(t.all_curves(layers)):
        if n < 0:
            cut = [i for i, k in enumerate(fc.keyframe_points) if c + n - .01 <= k.co.x < c - .01]
            if cut and drawings.mine(fc) and not any(abs(k.co.x - c) < .01 for k in fc.keyframe_points):
                cut.pop()                              # ce dessin se voit encore après la coupe : il vient au bord
            for i in reversed(cut):
                if len(fc.keyframe_points) > 1:        # la dernière clé garde sa valeur : elle vient au bord
                    fc.keyframe_points.remove(fc.keyframe_points[i], fast=True)
                    gone += 1
        for k in fc.keyframe_points:
            put(k, (k.co.x, k.handle_left.x, k.handle_right.x), move(k.co.x))
        fc.update()
    for o in layers:
        a, b = t.span_of(o, sc)
        if o.ak_duree or a >= c and n > 0 and not precomp.is_ctl(o):
            i2, o2 = move(a), move(b)
            if n < 0 and b >= sc.frame_end:            # un calque qui va jusqu'au bout de la compo y reste
                o2 = b
            t.give_span(o, sc)
            t.set_span(o, i2, max(i2, o2))
        film = remap.film(o)
        if film and "ak_start" in film and film["ak_start"] >= c:
            remap.place(film, move(film["ak_start"]))
    for m in sc.timeline_markers:
        m.frame = round(move(m.frame))
    if n < 0:
        sc.frame_set(max(sc.frame_start, c + n))
    tlinks.sync(sc)
    t.refresh_visibility(sc)
    return gone, len(t.layers(context)) - len(layers)


class AK_OT_tl_gesture(bpy.types.Operator):
    "Clés et calques : déplacer, décaler en escalier, espacer"
    bl_idname = "nemo_kit.tl_gesture"
    bl_label = "Geste dans la timeline"
    bl_options = {"REGISTER", "UNDO"}

    @tl_appui.starts
    def invoke(self, context, event):
        t = T()
        if not in_timeline(context) or context.region.type != "WINDOW":
            return {"PASS_THROUGH"}
        region, sc = context.region, context.scene
        mx, my = event.mouse_region_x, event.mouse_region_y
        if sc.ak_2d and region.type == "WINDOW":
            from . import cells, ease_strip
            if ease_strip.press(context, event):
                return {"CANCELLED"}                    # l'annulation est celle du geste de la bande
            if cells.hit(context, mx, my):
                bpy.ops.nemo_kit.cells("INVOKE_DEFAULT", alt=event.alt, shift=event.shift, cmd=event.oskey or event.ctrl)
                return {"FINISHED"}
        if event.value == "DOUBLE_CLICK" and tl_gestes.double(context, event):
            return {"FINISHED"}
        self.x, self.y, self.moved, self.keys, self.layers, self.edges, self.last, self.folder = mx, my, False, [], [], {}, 0, None
        self.free = self.off = False                   # clic sur une chose déjà choisie : la garder seule, ou l'enlever, au relâchement
        self.add = event.shift
        self.cmd = event.ctrl or event.oskey
        if event.alt and on_label(region, sc, mx, my):
            self.kind, self.c = "OFFSET", sc.frame_current
            return self.start(context)
        if event.alt:                                  # Alt sur un point de la barre : lien dans le temps
            z = tlinks.at(context, mx, my)
            if z and not isinstance(z[0], bpy.types.Collection) and not z[0].hide_select:
                bpy.ops.nemo_kit.time_drag("INVOKE_DEFAULT")
                return {"FINISHED"}
        band = tl_gestes.on_band(context, mx, my)
        if band:
            return self.band(context, event, *band)
        z = hit(context, mx, my)
        if z is None or z[0] in ("K_FILL", "L_FILL") and event.shift:
            if my >= t.marker_band(region)[0] or my <= t.foot(region)[1]:
                return {"PASS_THROUGH"}                # la règle et la réglette restent à Blender
            self.kind = "VOID"
            return self.start(context)
        self.kind, d = z
        if self.kind == "EXPR":
            t.pick(context, [d[0]])
            bpy.ops.nemo_kit.expr_open(path=d[1], ci=-1 if d[2] is None else d[2])
            return {"FINISHED"}
        if self.kind in {"FIELD", "FIELD_H"}:
            return expr_field.press(context, self.kind, d)
        if self.kind == "KEY":
            o, p, ci, self.grab = d
            mine = [(fc, k) for fc in t.curves_for(o, p, ci) for k in fc.keyframe_points if abs(k.co.x - self.grab) < tl_keys.BY_FRAME]
            on = any(k.select_control_point for _f, k in mine)
            if self.cmd:                               # Cmd : linéaire ou auto, sans toucher à la sélection
                tl_keys.flip_shape(mine)
                t.redraw()
                return {"FINISHED"}
            self.mine, self.obj = mine, o
            if on:
                self.free, self.off = not event.shift, event.shift
            else:
                if not event.shift:
                    t.drop_keys(context)
                t.pick(context, [o], extend=event.shift)
            for _f, k in mine:
                tl_keys.pick_key(k)
            self.keys = chosen(t.all_curves(t.layers(context)))
            fr = [k.co.x for _f, k in self.keys]
            if event.alt and max(fr) - min(fr) >= 1:
                self.kind = "STRETCH"
                self.pivot = min(fr) if self.grab - min(fr) >= max(fr) - self.grab else max(fr)
        elif self.kind == "SPAN":
            o, p, ci, a, b = d
            mine = [(fc, k) for fc in t.curves_for(o, p, ci) for k in fc.keyframe_points if a - .5 < k.co.x < b + .5]
            if not event.shift and not all(k.select_control_point for _f, k in mine):
                t.drop_keys(context)
            for _f, k in mine:
                tl_keys.pick_key(k)
            t.pick(context, [o], extend=event.shift)
            self.grab, self.keys = a, chosen(t.all_curves(t.layers(context)))
        elif self.kind == "EASE":
            self.side, self.v = d
            self.keys = chosen(t.all_curves(t.layers(context)))
            self.all = [(fc, k, k.handle_left.copy(), k.handle_right.copy(), k.handle_left_type, k.handle_right_type, k.interpolation)
                        for fc in {f.as_pointer(): f for f, _k in self.keys}.values() for k in fc.keyframe_points]
        elif self.kind.startswith("K_"):
            rows = d[4]
            self.keys = [q for r in rows for q in r[3]]
            self.rank = [n for n, r in enumerate(rows) for _q in r[3]]
            self.ranks = len(rows) - 1
        elif self.kind in ("L_LEFT", "L_RIGHT"):
            self.keys = [(fc, k) for fc in t.all_curves([r[1] for r in d[4]]) for k in fc.keyframe_points]
        elif self.kind.startswith("L_"):
            self.layers = [r[1] for r in d[4]]
        elif self.kind == "EDGE":                      # un point d'entrée ou de sortie, seul ou avec d'autres
            o, self.side = d
            if isinstance(o, bpy.types.Collection):
                o = precomp.make(sc, o)
            self.obj, on, more = o, tl_bords.is_on(o, self.side), event.shift or self.cmd
            if on:
                self.free, self.off = not more, more
            else:
                if not more:
                    t.drop_keys(context)
                t.pick(context, [o], extend=more)
                tl_bords.put(o, self.side)
            self.keys = chosen(t.all_curves(t.layers(context)))
            t.redraw()
        elif self.kind.startswith("F_"):               # la barre d'un dossier emporte son contenu
            more, k = event.shift or self.cmd, precomp.make(sc, d)
            if more or not k.select_get():
                t.drop_keys(context)
                folders.focus(context, d, more)
            if more:
                t.redraw()
                return {"FINISHED"}
            self.folder, self.obj, self.kind = d, k, "B_MOVE"
            self.layers = precomp.spread([o for o in t.layers(context) if o.select_get() and not o.hide_select], sc)
        else:                                          # une barre : tous les calques sélectionnés suivent, comme dans After
            if event.shift or self.cmd:
                if d.select_get():
                    d.select_set(False)
                else:
                    t.pick(context, [d], extend=True)
                t.redraw()
                return {"FINISHED"}
            elif not d.select_get():
                t.drop_keys(context)
                t.pick(context, [d])
            context.view_layer.objects.active = self.obj = d
            self.layers = precomp.spread([o for o in t.layers(context) if o.select_get() and not o.hide_select], sc)
        self.orig = store(self.keys)
        if self.kind in CARRY and not (self.kind == "K_FILL" and self.cmd):
            self.edges = tl_bords.chosen(context)
            self.was = {o: (t.span_of(o, sc), o.ak_duree, tuple(o.ak_teinte)) for o in self.edges}
        self.alt = event.alt
        self.hold(sc)
        return self.start(context)

    def hold(self, sc):
        """Retient les calques du geste, leurs clés et leur vidéo : tout se calcule depuis là, et Échap y revient"""
        t = T()
        if self.layers:
            self.used = [o.ak_duree for o in self.layers]
            self.span = [t.span_of(o, sc) for o in self.layers]
            self.lkeys = [[(fc, k) for fc in t.all_curves([o]) for k in fc.keyframe_points] for o in self.layers]
            self.lorig = [store(q) for q in self.lkeys]
            self.films = [(s, s.get("ak_start", 0)) if s and "ak_start" in s else None for s in map(remap.film, self.layers)]

    def band(self, context, event, where, what):
        """Zone de travail et marqueurs. Un clic à côté ne fait rien : la tête de lecture ne doit pas bouger"""
        t, sc = T(), context.scene
        if where == "WORK":
            if what is None:
                return {"CANCELLED"}
            self.kind, self.obj, self.keep = "WORK", what, (*t.work_span(sc), sc.use_preview_range)
            return self.start(context)
        M = sc.timeline_markers
        if what is None:
            had = [m for m in M if m.select]
            for m in had if not event.shift else ():
                m.select = False
            t.redraw()
            return {"FINISHED"} if had else {"CANCELLED"}
        if self.cmd:
            M.remove(what)
            t.redraw()
            return {"FINISHED"}
        if not what.select:
            for m in M if not event.shift else ():
                m.select = False
            what.select = True
        self.kind, self.grab, self.marks = "MARK", what.frame, [(m, m.frame) for m in M if m.select]
        t.redraw()
        return self.start(context)

    def start(self, context):
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    # -------------------------------------------------- pendant le geste
    def snap(self, context, points, d):
        """Aimante l'écart sur la tête de lecture, les marqueurs, les clés et les bords des autres calques"""
        global guide
        d, guide = tl_gestes.magnet(context, points, d, {*self.layers, *self.edges})
        return d

    def carry(self, context, d):
        """Les points d'entrée et de sortie choisis suivent, chacun arrêté par l'autre bout de son calque ; puis les calques liés dans le temps"""
        if not self.edges:
            return
        t, sc = T(), context.scene
        with tl_data.quiet():
            for o, S in self.edges.items():
                if d or self.was[o][1]:
                    t.give_span(o, sc)
                    t.set_span(o, *tl_bords.pull(o, S, self.was[o][0], d))
            tlinks.sync(sc, self.slide, self.held)
        t.refresh_visibility(sc)

    def apply(self, context, event):
        global guide, offset
        t, sc = T(), context.scene
        raw = (event.mouse_region_x - self.x) * t.frames_per_pixel(context.region)
        d, k = round(raw), self.kind
        guide = None
        if k == "OFFSET":
            n = max(sc.frame_start - self.c, d)
            offset = self.c, n
            return "Alt + glisser : ajouter ou retirer des images" if not n else f"TimeOffset : {n:+d} image{'s' * (abs(n) > 1)} à {skin.timecode(sc, self.c)}"
        if k == "EASE":
            step = .1 if event.shift else 10 if event.alt else 1
            v = max(.1, min(100, self.v + (event.mouse_region_x - self.x) * step * (-1 if self.side == "IN" else 1)))
            self.restore_ease()
            set_influence(self.keys, self.side, v, update=False)
            return f"Influence entrante : {v:.0f} %   (Maj : précis, Alt : rapide)" if self.side == "IN" else f"Influence sortante : {v:.0f} %   (Maj : précis, Alt : rapide)"
        if k == "VOID":
            mx, my = event.mouse_region_x, event.mouse_region_y
            t.frame_box = min(self.x, mx), min(self.y, my), max(self.x, mx), max(self.y, my)
            return "Choisir ce que le rectangle touche   (Maj : ajouter)"
        if k == "WORK":
            a, b, _on = self.keep
            if event.shift:
                d = self.snap(context, {"IN": [a], "OUT": [b + 1]}.get(self.obj, [a, b + 1]), d)
            a, b = tl_gestes.work_at(self.obj, a, b, d)
            tl_data.set_work(sc, a, b)
            return f"Zone de travail : {skin.timecode(sc, a)} à {skin.timecode(sc, b)}   (Maj : aimanter)"
        if k == "MARK":
            if event.shift:
                d = self.snap(context, [self.grab], d)
            for m, f in self.marks:
                m.frame = f + d
            return f"Marqueur : {skin.timecode(sc, self.grab + d)}   ({d:+d})"
        if k == "STRETCH":
            x = self.grab + (self.snap(context, [self.grab], d) if event.shift else d)
            x = max(x, self.pivot + 1) if self.grab > self.pivot else min(x, self.pivot - 1)
            fac = (x - self.pivot) / (self.grab - self.pivot)
            for (_f, q), o in zip(self.keys, self.orig):
                put(q, o, round(self.pivot + (o[0] - self.pivot) * fac), fac)
            return f"Étirer les clés : {fac * 100:.0f} %"
        if k in CARRY and not (k == "K_FILL" and self.cmd):
            if event.shift:
                ends = tl_bords.grabs({self.obj: {self.side}}, {self.obj: self.was[self.obj][0]}) if k == "EDGE" else [self.grab] if k != "K_FILL" else [min(q[0] for q in self.orig), max(q[0] for q in self.orig)]
                d = self.snap(context, ends, d)
            self.carry(context, d)
            for (_f, q), o in zip(self.keys, self.orig):
                put(q, o, o[0] + d)
            if k == "EDGE":
                f = t.span_of(self.obj, sc)[self.side == "out"]
                n = sum(map(len, self.edges.values()))
                at = f"Entrée {skin.timecode(sc, f)}" if self.side == "in" else f"Sortie {skin.timecode(sc, f)}"
                return "   ".join([f"{d:+d} image{'s' * (abs(d) > 1)}", at, *([f"{n} points"] if n > 1 else []), "(Maj : aimanter)"])
            return f"{d:+d} image{'s' * (abs(d) > 1)}   (Maj : aimanter)"
        if k == "K_FILL":                              # Cmd : les clés proches de la souris suivent plus que les autres
            f0 = context.region.view2d.region_to_view(self.x, 0)[0]
            for (_f, q), o in zip(self.keys, self.orig):
                put(q, o, round(o[0] + raw * math.exp(-abs(o[0] - f0) / 12)))
            return f"Fluidifier : {d:+d} images"
        if k in ("K_LEFT", "K_RIGHT", "L_LEFT", "L_RIGHT"):
            fr = [o[0] for o in self.orig]
            a, b = min(fr), max(fr)
            grab, piv = (a, b) if k.endswith("LEFT") else (b, a)
            fac = max(0, (grab + raw - piv) / (grab - piv)) if grab != piv else 1
            for (_f, q), o in zip(self.keys, self.orig):
                put(q, o, round(piv + (o[0] - piv) * fac), fac)
            return f"Espacer les clés : {fac * 100:.0f} %"
        if k in ("K_TOP", "K_BOTTOM"):
            for (_f, q), o, r in zip(self.keys, self.orig, self.rank):
                put(q, o, round(o[0] + raw * (self.ranks - r if k == "K_TOP" else r) / max(1, self.ranks)))
            return f"Décaler les clés en escalier : {d:+d} images"
        return self.apply_layers(context, event, raw, d)

    def held(self, o, side):
        """Ce geste place-t-il lui-même ce bord du calque ?"""
        return side in self.edges.get(o, ()) or any(o == q for q in self.layers)

    def slide(self, o, n):
        """Un calque lié que ce geste tient aussi : ses clés suivent sans être triées, sinon celles qu'on tient n'existeraient plus"""
        i = next((i for i, q in enumerate(self.layers) if q == o), None)
        if i is None:
            return False
        a, b = T().span_of(o, bpy.context.scene)
        T().set_span(o, a + n, b + n)
        d = a + n - self.span[i][0]
        for (_f, k), old in zip(self.lkeys[i], self.lorig[i]):
            put(k, old, old[0] + d)
        if self.films[i]:
            remap.place(self.films[i][0], self.films[i][1] + d)
        return True

    def apply_layers(self, context, event, raw, d):
        with tl_data.quiet():
            say = self.place(context, event, raw, d)
        T().refresh_visibility(context.scene)
        return say

    def place(self, context, event, raw, d):
        t, sc, k, n = T(), context.scene, self.kind, max(1, len(self.layers) - 1)
        if event.shift and k.startswith("B_"):
            a, b = self.span[self.layers.index(self.obj)]
            d = self.snap(context, [a, b + 1], d)
        for i, o in enumerate(self.layers):
            a, b = self.span[i]
            if precomp.is_ctl(o) and k == "B_MOVE" and not self.used[i]:      # sans durée à lui, un dossier suit celle de ses calques
                for (_f, x), old in zip(self.lkeys[i], self.lorig[i]):
                    put(x, old, old[0] + d)
                continue
            q = d if k in ("L_FILL", "B_MOVE") else round(raw * ((n - i) / n if k == "L_TOP" else i / n))
            if q or self.used[i]:
                t.give_span(o, sc)
            if o.ak_duree:
                t.set_span(o, a + q, b + q)
            if not self.alt:
                for (_f, x), old in zip(self.lkeys[i], self.lorig[i]):
                    put(x, old, old[0] + q)
                if self.films[i]:
                    remap.place(self.films[i][0], self.films[i][1] + q)
        tlinks.sync(sc, self.slide, self.held)
        if k in ("L_TOP", "L_BOTTOM"):
            return f"Décaler les calques en escalier : {raw / n:+.1f} images entre deux calques"
        a, b = t.span_of(self.obj if k.startswith("B_") else self.layers[0], sc)
        return f"{d:+d} image{'s' * (abs(d) > 1)}   Entrée {skin.timecode(sc, a)}   Sortie {skin.timecode(sc, b)}   (Maj : aimanter)"

    def restore_ease(self):
        for fc, k, l, r, lt, rt, it in self.all:
            k.interpolation, k.handle_left_type, k.handle_right_type = it, lt, rt
            k.handle_left, k.handle_right = l, r

    def tidy(self, context):
        """Rien n'est trié tant que le geste tient des clés : tout l'est à la fin, calques liés compris"""
        sc = context.scene
        linked = [o for o in sc.objects if o and tlinks.slots(o, sc)] if self.edges else []
        tl_keys.update(T().all_curves(linked))

    def cancel(self, context):
        t, sc = T(), context.scene
        if self.kind == "VOID":
            return
        if self.kind == "WORK":
            tl_data.set_work(sc, *self.keep[:2])
            sc.use_preview_range = self.keep[2]
            return
        if self.kind == "MARK":
            for m, f in self.marks:
                m.frame = f
            return
        with tl_data.quiet():
            for o, (span, own, tint) in self.was.items() if self.edges else ():
                if o.ak_duree:
                    t.set_span(o, *span)
            tlinks.sync(sc, self.slide, self.held)
            for o, (span, own, tint) in self.was.items() if self.edges else ():
                o.ak_duree, o.ak_teinte = own, tint
        if self.kind == "EASE":
            self.restore_ease()
        for (_f, k), o in zip(self.keys, self.orig if self.kind != "OFFSET" else ()):
            if self.kind != "EASE":
                put(k, o, o[0])
        for i, o in enumerate(self.layers):
            if o.ak_duree:
                t.set_span(o, *self.span[i])
            o.ak_duree = self.used[i]
            if self.films[i]:
                remap.place(*self.films[i])
            for (_f, k), old in zip(self.lkeys[i], self.lorig[i]):
                put(k, old, old[0])
        if self.layers:
            tlinks.sync(sc, self.slide, self.held)
        tl_keys.update(fc for fc, _k in self.keys + [q for r in (self.lkeys if self.layers else ()) for q in r])
        self.tidy(context)

    def rolled(self, d):
        """Le rectangle de sélection garde son coin de départ sur la même ligne"""
        self.y += d

    @tl_defile.rolling(lambda self, event: self.moved and self.kind == "VOID")
    def modal(self, context, event):
        global guide, offset
        swap = self.moved and event.type in {"LEFT_SHIFT", "RIGHT_SHIFT"}      # Maj pressée ou relâchée en route
        if event.type == "MOUSEMOVE" or swap:
            far = max(abs(event.mouse_region_x - self.x), abs(event.mouse_region_y - self.y) if self.kind == "VOID" else 0)
            if not self.moved and far < T().px(3):
                return {"RUNNING_MODAL"}
            self.moved = True
            context.area.header_text_set(self.apply(context, event))
            cage.follow(context)
            context.area.tag_redraw()
            return {"RUNNING_MODAL"}
        done = event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if not done and event.type not in {"RIGHTMOUSE", "ESC"}:
            return {"RUNNING_MODAL"}
        turn, offset, guide = offset, None, None
        rect, T().frame_box = T().frame_box, None
        context.area.header_text_set(None)
        context.area.tag_redraw()
        if not done:
            if self.moved:
                self.cancel(context)
            T().refresh_visibility(context.scene)
            return {"CANCELLED"}
        if not self.moved:
            return self.click(context)
        if self.kind == "VOID":
            tl_gestes.pick_in_box(context, rect, self.add)
        elif self.kind in ("WORK", "MARK"):
            pass
        elif self.kind == "OFFSET":
            if turn and turn[1]:
                gone, still = time_offset(context, *turn)
                self.report({"INFO"}, f"{turn[1]:+d} images" + (f", {gone} clés supprimées" if gone else "") + (f", {still} calques verrouillés ou masqués laissés en place" if still else ""))
        elif self.kind == "EASE":
            for fc in {fc.as_pointer(): fc for fc, _k in self.keys}.values():
                fc.update()
        else:
            finish(self.keys + [q for r in (self.lkeys if self.layers else ()) for q in r])
            self.tidy(context)
        T().refresh_visibility(context.scene)
        cage.follow(context)
        return {"FINISHED"}

    def click(self, context):
        """Simple clic : la case d'influence se tape, une barre ne garde que son calque, le vide désélectionne"""
        t = T()
        if self.kind == "EASE":
            bpy.ops.nemo_kit.influence("INVOKE_DEFAULT", side=self.side, value=max(.1, self.v))
        elif self.kind in ("WORK", "MARK"):
            return {"CANCELLED"} if self.kind == "WORK" else {"FINISHED"}
        elif self.kind == "VOID":
            return self.void(context)
        elif self.kind in ("KEY", "STRETCH"):
            if self.off:                               # Maj sur une clé déjà choisie : elle s'enlève
                for _f, k in self.mine:
                    tl_keys.pick_key(k, False)
            elif self.free and len(self.keys) + len(self.edges) > len(self.mine):
                t.drop_keys(context)
                t.pick(context, [self.obj])
                for _f, k in self.mine:
                    tl_keys.pick_key(k)
        elif self.kind == "EDGE":
            if self.off:
                tl_bords.put(self.obj, self.side, False)
            elif self.free:
                t.drop_keys(context)
                t.pick(context, [self.obj])
                tl_bords.put(self.obj, self.side)
            t.redraw()
        elif self.folder:
            tl_bords.drop()
            folders.focus(context, self.folder)
        elif self.kind.startswith("B_"):
            tl_bords.drop()
            if sum(o.select_get() for o in self.layers) > 1:
                t.pick(context, [self.obj])
        elif self.kind in ("L_FILL", "K_FILL"):
            t.drop_keys(context)
            t.pick(context, [])
        return {"FINISHED"}

    def void(self, context):
        """Clic dans le vide : plus rien n'est choisi. Sur la ligne d'une propriété : son calque. Avec Maj, tout reste"""
        t = T()
        if self.add:
            return {"CANCELLED"}
        sub = t.row_at(t.rows(context, context.region)[1], t.marker_band(context.region)[0], self.y)
        o = sub[0] if sub and not isinstance(sub[0], bpy.types.Collection) and not sub[0].hide_select else None
        had = t.picked_layers(context) or t.picked_keys(context) or tl_bords.picked
        t.drop_keys(context)
        t.pick(context, [o] if o else [])
        t.redraw()
        return {"FINISHED"} if had or o else {"CANCELLED"}


class AK_OT_influence(bpy.types.Operator):
    "Influence des clés sélectionnées"
    bl_idname = "nemo_kit.influence"
    bl_label = "Influence de l'image clé"
    bl_options = {"REGISTER", "UNDO"}
    side: bpy.props.EnumProperty(items=[("IN", "Entrante", ""), ("OUT", "Sortante", "")], options={"HIDDEN"})
    value: bpy.props.FloatProperty(name="Influence (%)", default=33.33, min=.1, max=100)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, title="Influence entrante" if self.side == "IN" else "Influence sortante")

    def execute(self, context):
        set_influence(chosen(T().all_curves(T().layers(context))), self.side, self.value)
        T().redraw()
        return {"FINISHED"}


class AK_OT_tl_hover(bpy.types.Operator):
    "Allume la zone sous la souris et change le curseur"
    bl_idname = "nemo_kit.tl_hover"
    bl_label = "Survol de la timeline"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        global hover
        if not in_timeline(context) or context.region.type != "WINDOW":
            return {"PASS_THROUGH"}
        mx, my = event.mouse_region_x, event.mouse_region_y
        held = event.value != "RELEASE" if event.type in {"LEFT_ALT", "RIGHT_ALT"} else event.alt
        if held != tlinks.alt:
            tlinks.alt = held
            context.area.tag_redraw()
        from . import graph_edit
        if graph_edit.hover(context, event):
            hover = None
            return {"PASS_THROUGH"}
        if context.scene.ak_2d:
            from . import cells, ease_strip
            if cells.hover(context, event) or ease_strip.hover(context, event):
                hover = None
                return {"PASS_THROUGH"}
        band = tl_gestes.on_band(context, mx, my)
        z = None if band else hit(context, mx, my)
        name = z[0] if z else "BAND" if band and band[1] is not None and band[1] != "MOVE" else None
        edge = None
        if name == "EDGE":
            o = precomp.ctl(z[1][0]) if isinstance(z[1][0], bpy.types.Collection) else z[1][0]
            edge = (o.session_uid, z[1][1]) if o else None
        if edge != tl_bords.over:
            tl_bords.over = edge
            context.area.tag_redraw()
        if name in (None, "KEY", "SPAN", "EASE", "K_FILL"):        # les cases d'influence suivent la souris
            tabs = ease_tabs(context.region, T().rows(context, context.region)[1], mx, my)
            now = name, tuple((round(a), round(y)) for _s, a, _b, y, _v in tabs), (mx, my) if tabs else None
        else:
            tabs, now = [], (name, (), None)
        if hover is None or now[:2] != hover[:2]:
            shape = {"K_LEFT": "SCROLL_X", "K_RIGHT": "SCROLL_X", "L_LEFT": "SCROLL_X", "L_RIGHT": "SCROLL_X", "EASE": "SCROLL_X", "EDGE": "MOVE_X", "BAND": "MOVE_X",
                     "K_TOP": "MOVE_X", "K_BOTTOM": "MOVE_X", "L_TOP": "MOVE_X", "L_BOTTOM": "MOVE_X", "EXPR": "TEXT", "FIELD": "TEXT", "FIELD_H": "MOVE_Y"}.get(name, "DEFAULT")
            context.window.cursor_set(shape)
            context.area.tag_redraw()
        hover = now
        return {"PASS_THROUGH"}


def draw(context, p, X, rows, subs, y_top, words):
    """Par-dessus la timeline : boîtes, cases d'influence, repère d'aimantation et TimeOffset"""
    t, region, u = T(), context.region, T().px
    name = hover[0] if hover else None
    line, lit = rgb(ACCENT_HI, .75), rgb("FFFFFF", .95)
    written.clear()
    for o, path, y0, y1, ci in subs:                   # l'expression s'écrit sur la ligne de sa propriété
        if path.startswith("\x00") or not (0 < y1 and y0 < y_top):
            continue
        s = "" if expr_field.is_open(o, path) else links.shown(o, path)
        if s:
            fr = [k.co.x for fc in t.curves_for(o, path, ci) for k in fc.keyframe_points]
            x = max(u(10), X(max(fr)) + u(16) if fr else X(context.scene.frame_start) + u(10))
            s = "= " + s
            w = width(s, u(10))
            p.rect(x, y0 + u(5), x + w + u(16), y1 - u(5), rgb(BG, .85), u(4), rgb("E5695E", .9 if name == "EXPR" else .45), 1)
            words.append((x + u(8), (y0 + y1) / 2 - u(4), s, u(10), rgb("F08A80")))
            written.append((x, x + w + u(16), y0, y1, o, path, ci))
    b = keys = key_box(region, subs)
    if b:
        x0, y0, x1, y1 = b[:4]
        p.rect(x0, y0, x1, y1, rgb(ACCENT, .10), u(3), line, 1)
        for k, r in (("K_LEFT", (x0 - u(1), y0, x0 + u(2), y1)), ("K_RIGHT", (x1 - u(2), y0, x1 + u(1), y1)), ("K_TOP", (x0, y1 - u(2), x1, y1 + u(1))), ("K_BOTTOM", (x0, y0 - u(1), x1, y0 + u(2)))):
            p.rect(*r, lit if name == k else rgb(ACCENT_HI, .55), u(1))
    b = layer_box(region, rows, not keys)
    if b:
        _x, y0, x1, y1, _r, ends = b
        for k, y in (("L_TOP", y1), ("L_BOTTOM", y0)):
            p.rect(0, y - u(1), x1, y + u(1), lit if name == k else rgb(ACCENT_HI, .6))
            for i in range(3):                         # trois crans au milieu : ce bord se tire
                p.rect(x1 / 2 + u(6) * (i - 1) - u(1), y - u(3), x1 / 2 + u(6) * (i - 1) + u(1), y + u(3), lit if name == k else rgb(ACCENT_HI, .8), u(1))
        for k, x in zip(("L_LEFT", "L_RIGHT"), ends or ()):
            p.rect(x - u(1), y0, x + u(1), y1, lit if name == k else rgb(ACCENT_HI, .35))
    tlinks.draw(context, p, X, rows, subs)
    if hover and hover[2]:
        for side, a, b, y, v in ease_tabs(region, subs, *hover[2]):
            on = name == "EASE" and a <= hover[2][0] <= b
            p.rect(a, y - u(8), b, y + u(8), rgb(PANEL3), u(4), rgb(ACCENT_HI, 1 if on else .6), 1)
            words.append(((a + b) / 2, y - u(4), f"{v:.0f} %", u(10), rgb("FFFFFF" if on else TEXT)))
    if guide is not None:
        x = round(X(guide))
        p.rect(x, 0, x + 1, y_top, rgb("FFB86C"))
    if offset:
        c, n = offset
        x0, x1 = X(c), X(c + n)
        col = "FF6B5E" if n < 0 else ACCENT_HI
        p.rect(min(x0, x1), 0, max(x0, x1) + 1, region.height - u(23), rgb(col, .22), 0, rgb(col, .9), 1)
        say = f"{n:+d} image{'s' * (abs(n) > 1)}"
        w = u(70)
        y = y_top - u(58)
        x = x1 + (u(6) if n >= 0 else -w - u(6))
        p.rect(x, y, x + w, y + u(18), rgb(col), u(4))
        words.append((x + w / 2, y + u(5), say, u(11), rgb(BG)))


classes = (AK_OT_tl_gesture, AK_OT_influence, AK_OT_tl_hover)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
