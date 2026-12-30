"""Le champ d'expression d'After, dans la timeline : la ligne « Expression : Opacité » sous la propriété, et son code en face, dans la zone des barres.
text_field.py tient le texte et le curseur, expr_complete.py les propositions, exprs.py le calcul. Ici : la mise en page, le dessin, la souris et les touches."""
import json
import time
import traceback
import bpy
from bpy.props import EnumProperty, IntProperty, StringProperty
from . import comp_layer, decor_marques, decor_objets, dossier, expr, expr_3d, expr_commandes, expr_notes, expr_saisie, expr_valeurs, fx_pile, liens_lus, reperes, tl_appui, tl_defile, tl_rows
from .expr_dessin import ICONS, active
from .expr_saisie import EX, Edit, Zone, _scroll, clip_set, close, fold, folds, has, height, is_open, line_h, path_in, source
from .machine import CMD
from .reperes import T

PASS = ("TIMER", "WHEEL", "TRACKPAD", "MOUSE", "NDOF", "WINDOW", "BUTTON", "PEN", "ERASER", "EVT", "ACTION", "INBETWEEN", "NONE", "MIDDLE")
aim = ["", ""]                                         # calque et propriété visés par un menu


def below(_context, o, p):
    """La ligne que la timeline ajoute sous une propriété"""
    h = height(o, p) if p and not p.startswith("\x00") else 0
    return [(EX + p, h)] if h else ()


def switch(o, p):
    if expr_notes.rec(o, p):
        expr_commandes.switch(o, p)
        return
    on = active(o, p)
    for d in liens_lus.drivers(o, p):
        d.mute = on
    for fc in T().curves_for(o, p):
        for m in fc.modifiers:
            if m.type in expr_notes.MINE:
                m.mute = on
        fc.update()
    o.update_tag()


# ---------------------------------------------------------------- ouvrir
def timeline(context):
    """(fenêtre, zone, région des barres) de la timeline : celle d'ici, sinon la première affichée"""
    t = T()
    L = [(context.window, context.area)] if context.area and context.area.type == "DOPESHEET_EDITOR" else []
    L += [(w, a) for w in context.window_manager.windows for a in w.screen.areas if a.type == "DOPESHEET_EDITOR"]
    for w, a in L:
        r = next((r for r in a.regions if r.type == "WINDOW"), None)
        if r and w:
            with context.temp_override(window=w, screen=w.screen, area=a, region=r):
                if t.is_open(bpy.context):
                    return w, a, r
    return None


def row_of(context, region, o, p):
    return next((q for q in T().rows(context, region)[1] if q[0] == o and q[1] == EX + p), None)


def can(o, p):
    from . import trace
    return o is not None and p != trace.PATH and (p != expr_notes.TEXT or o.type == "FONT")


def edit(context, o, p, text=None):
    """Ouvre le champ dans la timeline ; faux si la propriété ne peut pas s'y montrer"""
    q = timeline(context) if can(o, p) and T() else None
    if not q:
        return False
    close()
    t, fresh = T(), None
    if p == reperes.OPA and "ak_opacite" not in o:
        t.prepare_opacity(o)
    if p == expr_notes.TEXT and "ak_texte" not in o:
        o["ak_texte"] = 0.0
    if p not in t.shown(o):
        fresh = set(t.shown(o))
        t.show(o, fresh | {p})
    with context.temp_override(window=q[0], screen=q[0].screen, area=q[1], region=q[2]):
        r = bpy.ops.nemo_kit.expr_field("INVOKE_DEFAULT", name=o.name, path=p, text=text or "", fill=int(text is not None))
        if "RUNNING_MODAL" in r:
            return True
    if fresh is not None:
        t.show(o, fresh)
    return False


def pick(context, o):
    if not o.select_get():
        T().pick(context, [o])
    if not decor_marques.ailleurs(o):
        context.view_layer.objects.active = o


def insert(context, s, whole=None, all=False):
    """Écrit au curseur ; si on n'écrivait pas, l'expression visée devient ce texte, comme dans After"""
    if expr_saisie.live:
        expr_saisie.live.f.set(s) if all else expr_saisie.live.f.insert(whole if whole and expr_saisie.live.f.sel == (0, len(expr_saisie.live.f.text)) else s)
        expr_saisie.live.touch, expr_saisie.live.chase, expr_saisie.live.pop = time.monotonic(), True, None
        T().redraw()
        return True
    o = bpy.data.objects.get(aim[0])
    return bool(o) and edit(context, o, aim[1], whole or s)


class AK_OT_expr_field(bpy.types.Operator):
    "Écrire l'expression dans la timeline. Entrée du pavé numérique, Cmd + Entrée ou clic dehors : valider. Échap : annuler"
    bl_idname = "nemo_kit.expr_field"
    bl_label = "Écrire l'expression"
    bl_options = {"INTERNAL"}
    name: StringProperty()
    path: StringProperty()
    text: StringProperty()
    fill: IntProperty()

    def invoke(self, context, event):
        o, t, sc = bpy.data.objects.get(self.name), T(), context.scene
        if o is None or expr_saisie.live:
            return {"CANCELLED"}
        expr_saisie.live = self.e = Edit(o, self.path, self.text if self.fill else None)
        q = row_of(context, context.region, o, self.path)
        if q is None:
            expr_saisie.live = None
            return {"CANCELLED"}
        self.region, self.area, self.drag, self.last, self.lit, self.blink, self.shape = context.region, context.area, None, (0, 0, 0, 0), 0, None, None
        self.reach(context)
        self.timer = context.window_manager.event_timer_add(.1, window=context.window)
        context.window_manager.modal_handler_add(self)
        t.redraw()
        return {"RUNNING_MODAL"}

    def reach(self, context):
        """Fait défiler la timeline jusqu'au champ"""
        t, sc, o = T(), context.scene, self.e.o
        q = row_of(context, self.region, o, self.e.path)
        if q:
            low, high = t.foot(self.region)[1] + t.px(2), t.marker_band(self.region)[0]
            if q[2] < low:
                sc.ak_defile = int(sc.ak_defile + min(low - q[2], high - q[3]))
            elif q[3] > high:
                sc.ak_defile = int(max(0, sc.ak_defile - (q[3] - high)))

    def zone(self, context):
        q = row_of(context, self.region, self.e.o, self.e.path)
        return q and Zone(self.region, self.e.o, self.e.path, q[2], q[3])

    @tl_appui.starts
    def modal(self, context, event):
        if expr_saisie.live is not self.e:                          # fini : on attend un battement, pour ne voler aucun clic
            return self.end(context) if event.type.startswith("TIMER") else {"PASS_THROUGH"}
        try:
            if self.e.o is None or self.region.width < 8:
                raise ReferenceError
            return self.event(context, event)
        except ReferenceError:                          # calque supprimé ou volet fermé
            self.clear()
            return self.end(context)
        except Exception:
            traceback.print_exc()
            return {"RUNNING_MODAL"}

    def clear(self):
        if expr_saisie.live is self.e:
            expr_saisie.live = None

    def end(self, context):
        context.window_manager.event_timer_remove(self.timer)
        if context.window:
            context.window.cursor_modal_restore()
        T().redraw()
        return {"FINISHED"}

    def cancel(self, context):
        self.clear()

    def event(self, context, event):
        k, e, down = event.type, self.e, event.value in {"PRESS", "DOUBLE_CLICK"}
        if k.startswith("TIMER"):
            n = e.f.count, bool(e.err)
            if e.tick():
                self.region.tag_redraw()
            if self.blink != e.dark():
                self.blink = e.dark()
                self.region.tag_redraw()
            if n != (e.f.count, bool(e.err)):
                self.resize(context)
            return {"PASS_THROUGH"}
        if k in {"LEFTMOUSE", "RIGHTMOUSE", "MIDDLEMOUSE"} or k.startswith(PASS):
            return self.mouse(context, event, k, down)
        if down:
            n = e.f.count
            r = e.key(k, event.unicode, event.shift, event.alt, getattr(event, CMD), event.ctrl)
            if r:
                close(r == "OK")
                T().redraw()
            elif n != e.f.count:
                self.resize(context)
            self.region.tag_redraw()
        return {"RUNNING_MODAL"}                        # aucune touche ne part ailleurs

    def resize(self, context):
        self.reach(context)
        T().redraw()

    def mouse(self, context, event, k, down):
        e, u = self.e, T().px
        mx, my = event.mouse_x - self.region.x, event.mouse_y - self.region.y
        here = 0 <= mx < self.region.width and 0 <= my < self.region.height
        b = e.box if e.pop else None
        on_list = bool(b) and here and b[0] <= mx <= b[2] and b[1] <= my <= b[3]
        if k in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"} and self.drag is None and not on_list and not here:
            return {"PASS_THROUGH"}
        z = self.zone(context)
        if z is None:
            close()
            return {"PASS_THROUGH"}
        band_ = T().foot(self.region)[1] < my < T().marker_band(self.region)[0]
        on = here and band_ and z.bottom <= my <= z.y1 + u(3)
        if k in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"}:
            if self.drag == "BAR":
                a, c = z.y0, z.y1
                z.s[0] = max(0, min(z.f.count - z.rows, round((c - my) / max(1, c - a) * z.f.count - z.rows / 2)))
            elif self.drag:
                p, (a, c) = z.pos(mx, my), self.drag
                q = e.f.word(p) if self.lit == 2 else e.f.row(p) if self.lit == 3 else (p, p)
                e.f.a, e.f.b = (a, max(c, q[1])) if p >= a else (c, min(a, q[0]))
                e.touch, e.chase = time.monotonic(), True
            else:
                s = "DEFAULT" if on_list or not on else "MOVE_Y" if my < z.bottom + u(5) else "TEXT" if z.gx < mx < z.x1 - u(12) else "DEFAULT"
                if s != self.shape:
                    context.window.cursor_modal_set(s) if on or on_list else context.window.cursor_modal_restore()
                    self.shape = s
                return {"RUNNING_MODAL"} if on or on_list else {"PASS_THROUGH"}
            self.region.tag_redraw()
            return {"RUNNING_MODAL"}
        if k in {"WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN"} and (on or on_list):
            d = {"WHEELUPMOUSE": -1, "WHEELDOWNMOUSE": 1}.get(k) or (event.mouse_y - event.mouse_prev_y) / z.lh
            if on_list:
                e.pop = *e.pop[:2], max(0, min(len(e.pop[1]) - 1, e.pop[2] + (1 if d > 0 else -1)))
            elif z.thumb():
                self.roll = getattr(self, "roll", 0) + d
                z.s[0] = max(0, min(z.f.count - z.rows, z.s[0] + int(self.roll)))
                self.roll -= int(self.roll)
            else:
                return {"PASS_THROUGH"}
            self.region.tag_redraw()
            return {"RUNNING_MODAL"}
        if k == "LEFTMOUSE" and event.value == "RELEASE" and self.drag:
            self.drag = None
            return {"RUNNING_MODAL"}
        if not down or k not in {"LEFTMOUSE", "RIGHTMOUSE"}:
            return {"PASS_THROUGH"}
        if on_list:
            i = b[4] + int((b[3] - u(3) - my) // b[5])
            if k == "LEFTMOUSE" and 0 <= i < len(e.pop[1]):
                e.take(i)
                e.touch, e.chase = time.monotonic(), True
            self.region.tag_redraw()
            return {"RUNNING_MODAL"}
        e.pop = None
        if k == "RIGHTMOUSE" and on:
            menu(context, e.o, e.path)
            return {"RUNNING_MODAL"}
        if on:
            if my < z.bottom + u(5):
                bpy.ops.nemo_kit.expr_size("INVOKE_DEFAULT", name=e.name, path=e.path)
                return {"RUNNING_MODAL"}
            if mx > z.x1 - u(12) and z.thumb():
                self.drag = "BAR"
                return {"RUNNING_MODAL"}
            now, (t0, x, y, n) = time.monotonic(), self.last
            n = n % 3 + 1 if now - t0 < .4 and abs(mx - x) + abs(my - y) < u(5) else 2 if event.value == "DOUBLE_CLICK" and n < 2 else 1
            self.last, p = (now, mx, my, n), z.pos(mx, my)
            self.lit = 3 if mx < z.gx else n            # sur le numéro : toute la ligne
            a, c = e.f.row(p) if self.lit == 3 else e.f.word(p) if n == 2 else (e.f.a, p) if event.shift else (p, p)
            e.f.go(a)
            e.f.go(c, True)
            self.drag, e.touch, e.chase = (a, c), now, True
            self.region.tag_redraw()
            return {"RUNNING_MODAL"}
        if k == "LEFTMOUSE" and self.own_icon(context, event):
            return {"PASS_THROUGH"}                     # fouet ou menu du langage : ils écrivent au curseur
        close()
        return {"PASS_THROUGH"}

    def own_icon(self, context, event):
        from . import tl_places
        r = next((r for r in self.area.regions if r.type == "CHANNELS"), None)
        if r is None or not (r.x <= event.mouse_x < r.x + r.width and r.y <= event.mouse_y < r.y + r.height):
            return False
        q, x, y, u = row_of(context, r, self.e.o, self.e.path), event.mouse_x - r.x, event.mouse_y - r.y, T().px
        return bool(q) and q[2] <= y < q[3] and any(abs(x - u(tl_places.VALUE + ICONS[n])) <= u(9) for n in ("WHIP", "WORDS"))


class AK_OT_expr_size(bpy.types.Operator):
    "Tirer le bord du champ d'expression : plus ou moins de lignes"
    bl_idname = "nemo_kit.expr_size"
    bl_label = "Hauteur du champ d'expression"
    bl_options = {"INTERNAL"}
    name: StringProperty()
    path: StringProperty()

    @tl_appui.follows
    def invoke(self, context, event):
        o = bpy.data.objects.get(self.name)
        if o is None:
            return {"CANCELLED"}
        self.y, self.old = event.mouse_y, folds(o).get(self.path)
        q = row_of(context, context.region, o, self.path)
        if q is None:
            return {"CANCELLED"}
        self.n = Zone(context.region, o, self.path, q[2], q[3]).rows
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        o = bpy.data.objects.get(self.name)
        if o is None:
            return {"CANCELLED"}
        if event.type == "MOUSEMOVE":
            n = max(1, min(40, round(self.n + (self.y - event.mouse_y) / line_h())))
            if n != self.n or folds(o).get(self.path, [0])[0]:
                fold(o, self.path, lines=n)
                T().redraw()
        elif event.type in {"ESC", "RIGHTMOUSE"}:
            fold(o, self.path, bool(self.old), *(self.old or ()))
            T().redraw()
            return {"CANCELLED"}
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            return {"FINISHED"}
        return {"RUNNING_MODAL"}


# ---------------------------------------------------------------- fouet
def reach(context, region, o, p, mx, my):
    """Ce que vise le fouet : (texte à écrire au curseur, texte si toute l'expression est remplacée), ou None"""
    from . import skin
    t = T()
    rows, subs, y_top, _h = t.rows(context, region)
    if not t.foot(region)[1] < my < t.marker_band(region)[0]:
        return None
    row, sub = t.row_at(rows, y_top, my), t.row_at(subs, y_top, my)
    q = row[1] if row else dossier.ctl(sub[0]) if sub and sub[1] == t.ROW_FOLDER else sub[0] if sub else None
    if q is None:
        return None
    lead = "" if q == o else f"thisComp.layer({json.dumps(q.name, ensure_ascii=False)})."
    if row or sub[1] == t.ROW_FOLDER:
        s = lead[:-1] or "thisLayer"
        return s, s
    path, ci = sub[1], sub[4]
    if path.startswith(skin.FX_ROW):
        s = next((f"{lead}effect({json.dumps(fx_pile.title(q, i, k), ensure_ascii=False)})" for i, k, _on in fx_pile.stack(q) if skin.FX_ROW + str(i) == path), None)
        return s and (s, s)
    path = path[len(EX):] if path.startswith(EX) else path
    if path.startswith("\x00") or (q, path) == (o, p):
        return None
    s = path_in(q, path)
    if not s:
        return None
    S, D = expr_valeurs.shape(q, path) or [], expr_valeurs.shape(o, p) or []
    if len(S) > 1 and ci is None and not sub[1].startswith(EX):          # lâché sur le X d'une position : sa première valeur
        ci = next((i for i, _v, xa, xb in t.value_boxes(q, path, ci) if xa - t.px(3) <= mx <= xb + t.px(3)), None)
    s = lead + s
    if len(S) > 1 and ci in S:
        s, S = f"{s}[{S.index(ci)}]", []
    if len(D) > 1 and not S:
        return s, f"temp = {s};\n[{', '.join(['temp'] * len(D))}]"
    return s, s + "[0]" * (len(S) > 0 and not D and p != expr_notes.TEXT)


class AK_OT_expr_whip(bpy.types.Operator):
    "Tirer jusqu'à une propriété, un calque ou un effet : sa référence s'écrit dans l'expression"
    bl_idname = "nemo_kit.expr_whip"
    bl_label = "Fouet d'expression"
    bl_options = {"INTERNAL"}
    name: StringProperty()
    path: StringProperty()

    @tl_appui.follows
    def invoke(self, context, event):
        self.at = event.mouse_region_x, event.mouse_region_y
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def rolled(self, d):
        self.at = self.at[0], self.at[1] + d

    @tl_defile.rolling(lambda self, event: True)
    def modal(self, context, event):
        t, o = T(), bpy.data.objects.get(self.name)
        if event.type == "MOUSEMOVE":
            t.whip = (*self.at, event.mouse_region_x, event.mouse_region_y)
            t.redraw()
        elif event.type in {"ESC", "RIGHTMOUSE"} or event.type == "LEFTMOUSE" and event.value == "RELEASE":
            t.whip = None
            t.redraw()
            q = reach(context, context.region, o, self.path, event.mouse_region_x, event.mouse_region_y) if o and event.type == "LEFTMOUSE" and tl_defile.seen(context, event.mouse_region_y) else None
            if q:
                aim[:] = self.name, self.path
                insert(context, *q)
            return {"FINISHED"}
        return {"RUNNING_MODAL"}


# ---------------------------------------------------------------- clics dans la colonne des calques
def click(op, context, event, sub, mx):
    """Clic sur la ligne « Expression ». op : l'opérateur des clics de la timeline, qui ouvre les menus au relâchement"""
    from . import tl_places
    o, p, u = sub[0], sub[1][len(EX):], T().px
    if o.hide_select:
        return True
    pick(context, o)
    k = next((k for k, x in ICONS.items() if abs(mx - u(tl_places.VALUE + x)) <= u(9.5)), None)
    if k == "ON":
        switch(o, p)
    elif k == "GRAPH":
        on = not folds(o).get(p, [0, 0])[1]
        fold(o, p, post=on)
        if on and not context.scene.ak_graph:
            op.report({"INFO"}, "Le résultat de l'expression se verra dans l'éditeur de graphes (Maj+F3)")
    elif k == "WHIP":
        bpy.ops.nemo_kit.expr_whip("INVOKE_DEFAULT", name=o.name, path=p)
    elif k == "WORDS":
        aim[:] = o.name, p
        op.menu = "AK_MT_words"
    elif k == "BIG":
        bpy.ops.nemo_kit.expr_editor("INVOKE_DEFAULT", path=p)
    elif event.value == "DOUBLE_CLICK":
        edit(context, o, p)
    return True


def press(context, kind, d):
    """Clic dans un champ, ou sur son bord du bas"""
    pick(context, d[0])
    if kind == "FIELD_H":
        bpy.ops.nemo_kit.expr_size("INVOKE_DEFAULT", name=d[0].name, path=d[1])
    else:
        edit(context, *d)
    return {"FINISHED"}


def unfold(o, P):
    """EE : toutes les expressions du calque, dépliées"""
    P = P + [p for p in T().base_props(o) if p not in P and expr.has(o, p)]
    for p in P:
        fold(o, p)
    return P


def twirl(o, p):
    """Le triangle de la propriété"""
    fold(o, p, not is_open(o, p))


def stopwatch(op, context, o, p):
    """Alt + clic sur le chronomètre : crée l'expression et ouvre le champ ; s'il y en a une, l'enlève, comme dans After"""
    pick(context, o)
    context.window_manager.ak_expr_path = p
    if expr_3d.refuse(op, o, p):
        return
    if has(o, p):
        liens_lus.remove(o, p)
        fold(o, p, False)
        op.report({"INFO"}, "Expression supprimée")
    elif not edit(context, o, p):
        op.menu = "AK_MT_expr_prop"


# ---------------------------------------------------------------- menus et commandes
class AK_OT_expr_open(bpy.types.Operator):
    "Écrire l'expression de cette propriété, dans la timeline"
    bl_idname = "nemo_kit.expr_open"
    bl_label = "Expression"
    path: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    ci: IntProperty(default=-1, options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return bool(T()) and decor_objets.vise(context) is not None

    def execute(self, context):
        o, p = decor_objets.vise(context), self.path or context.window_manager.ak_expr_path or "location"
        if expr_3d.refuse(self, o, p):
            return {"CANCELLED"}
        if not edit(context, o, p):        # pas de timeline à l'écran, ou calque caché : la petite fenêtre
            bpy.ops.nemo_kit.expr_text("INVOKE_DEFAULT", path=p, ci=self.ci)
        return {"FINISHED"}


class AK_OT_expr_do(bpy.types.Operator):
    "Agir sur l'expression"
    bl_idname = "nemo_kit.expr_do"
    bl_label = "Expression"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[(k, k, "") for k in ("CUT", "COPY", "PASTE", "ALL", "BIG", "SWITCH", "FREEZE", "REMOVE")])

    def execute(self, context):
        o, p, d = bpy.data.objects.get(aim[0]), aim[1], self.do
        if o is None:
            return {"CANCELLED"}
        if d in {"CUT", "COPY", "PASTE", "ALL"}:
            if not expr_saisie.live:
                if d == "COPY":
                    clip_set(source(o, p))
                    return {"FINISHED"}
                edit(context, o, p)
            if expr_saisie.live:
                expr_saisie.live.key({"CUT": "X", "COPY": "C", "PASTE": "V", "ALL": "A"}[d], cmd=True)
        else:
            close()
            pick(context, o)
            if d == "BIG":
                bpy.ops.nemo_kit.expr_editor("INVOKE_DEFAULT", path=p)
            elif d == "FREEZE" and expr_notes.rec(o, p):
                bpy.ops.nemo_kit.expr("EXEC_DEFAULT", do="FREEZE", path=p)
            elif d != "FREEZE":
                switch(o, p) if d == "SWITCH" else liens_lus.remove(o, p)
                comp_layer.fold()
                bpy.ops.ed.undo_push(message="Expression")
        T().redraw()
        return {"FINISHED"}


class AK_MT_expr_field(bpy.types.Menu):
    bl_label = "Expression"

    def draw(self, context):
        l, o = self.layout, bpy.data.objects.get(aim[0])
        if o is None:
            return
        r = expr_notes.rec(o, aim[1])
        for d, name, i in (("CUT", "Couper", "NONE"), ("COPY", "Copier", "COPYDOWN"), ("PASTE", "Coller", "PASTEDOWN"), ("ALL", "Tout sélectionner", "NONE"), ("BIG", "Grand éditeur d'expression…", "WORDWRAP_ON"),
                           ("SWITCH", "Désactiver l'expression" if active(o, aim[1]) else "Activer l'expression", "NONE"), ("FREEZE", "Convertir l'expression en images clés", "NONE"), ("REMOVE", "Supprimer l'expression", "X")):
            c = l.column()
            c.enabled = d != "FREEZE" or bool(r)
            c.operator("nemo_kit.expr_do", text=name, icon=i).do = d
            if d == "ALL":
                l.separator()
                l.menu("AK_MT_words", text="Insérer une expression")
            elif d == "BIG":
                l.separator()


def menu(context, o, p):
    aim[:] = o.name, p
    bpy.ops.wm.call_menu(name="AK_MT_expr_field")


@bpy.app.handlers.persistent
def _loaded(*_a):
    expr_saisie.live = None
    _scroll.clear()


classes = (AK_OT_expr_field, AK_OT_expr_size, AK_OT_expr_whip, AK_OT_expr_open, AK_OT_expr_do, AK_MT_expr_field)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.app.handlers.load_pre.append(_loaded)
    tl_rows.below.append(below)


def unregister():
    expr_saisie.live = None
    if below in tl_rows.below:
        tl_rows.below.remove(below)
    if _loaded in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(_loaded)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
