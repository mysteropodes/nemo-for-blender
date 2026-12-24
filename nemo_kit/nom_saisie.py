"""Renommer sur place, dans la liste de la timeline : le champ prend la place du nom du calque, du dossier ou de la compo posée.
text_field.py tient le texte et le curseur, nommer.py donne le nom. Ici : le clavier, la souris et le dessin."""
import time
import bpy
from bpy.props import BoolProperty, StringProperty
from . import expr_field, expr_saisie, nommer, tl_appui, tl_dessin, tl_places, tl_rows
from .comp_lien import title
from .gfx import Pen, clip, text, width
from .machine import CMD
from .skin import INDENT, cols
from .style import ACCENT, BG, TEXT, rgb
from .text_field import Field
from .tl_data import ROW_FOLDER
from .units import T

SIDE = 5                                                # entre le bord du champ et le texte
live = None                                             # le nom en train d'être écrit


def get(name, folder):
    return (bpy.data.collections if folder else bpy.data.objects).get(name)


def row_of(context, region, x):
    """(bas, haut, retrait) de la ligne d'un calque ou d'un dossier, ou None si elle n'est pas affichée"""
    rows, subs, *_ = T().rows(context, region)
    if isinstance(x, bpy.types.Collection):
        return next(((s[2], s[3], INDENT * min(s[4] or 0, 6)) for s in subs if s[1] == ROW_FOLDER and s[0] == x), None)
    return next(((y0, y1, INDENT * min(tl_rows.depth.get(x.name, 0), 6)) for _i, o, y0, y1 in rows if o == x), None)


class Name:
    """Le nom en cours d'écriture, et la place qu'il occupe"""

    def __init__(self, x, region):
        self.name, self.folder, self.region = x.name, isinstance(x, bpy.types.Collection), region
        self.f, self.first, self.touch = Field(title(x), whole=True), 0, time.monotonic()

    @property
    def size(self):
        return T().px(12 if self.folder else 11)

    def box(self, context):
        """Le cadre du champ, ou None : la colonne des noms, et plus large si le texte n'y tient pas"""
        x, u = get(self.name, self.folder), T().px
        q = x and row_of(context, self.region, x)
        if not q:
            return None
        x0 = u(tl_places.NAME + q[2] - SIDE)
        long = x0 + width(self.f.text, self.size) + u(2 * SIDE + 3)
        return x0, q[0] + 1, max(x0 + u(40), cols(self.region)["name"] - u(2), min(long, self.region.width - u(6))), q[1] - 1

    def room(self, box):
        """Fait défiler le texte pour que le curseur reste visible"""
        f, w = self.f, box[2] - box[0] - T().px(2 * SIDE + 2)
        self.first = min(self.first, f.b)
        while self.first and width(f.text[self.first - 1:], self.size) <= w:
            self.first -= 1                             # la fin a raccourci : le début revient
        while self.first < f.b and width(f.text[self.first:f.b], self.size) > w:
            self.first += 1

    def at(self, box, mx):
        """Le rang du caractère sous la souris"""
        s, x = self.f.text[self.first:], mx - box[0] - T().px(SIDE)
        W = [width(s[:i], self.size) for i in range(len(s) + 1)]
        return self.first + min(range(len(W)), key=lambda i: abs(W[i] - x))

    def key(self, kind, char, shift, alt, cmd, ctrl):
        """Une touche. Rend « OK » pour valider, « NO » pour annuler, sinon rien"""
        f, mac = self.f, CMD == "oskey"
        self.touch = time.monotonic()
        far = "line" if mac and cmd else "word" if (alt if mac else cmd) else "char"
        if kind in ("RET", "NUMPAD_ENTER", "ESC"):
            return "NO" if kind == "ESC" else "OK"
        if kind in ("LEFT_ARROW", "RIGHT_ARROW"):
            f.move(1 if kind[0] == "R" else -1, far, shift)
        elif kind in ("HOME", "END", "UP_ARROW", "DOWN_ARROW"):
            f.move(1 if kind in ("END", "DOWN_ARROW") else -1, "all", shift)
        elif kind in ("BACK_SPACE", "DEL"):
            f.erase(1 if kind == "DEL" else -1, far)
        elif cmd and not alt and kind in ("A", "C", "X", "V", "Z", "Y"):
            self.command(kind, shift)
        elif char and char.isprintable() and not cmd and (not ctrl or alt):       # Option + touche : les caractères du clavier français
            f.put(*f.sel, char, "space" if char == " " else "type")
        return None

    def command(self, kind, shift):
        f = self.f
        if kind == "A":
            f.every()
        elif kind == "V":
            f.insert(" ".join(expr_saisie.clip_get().split()))
        elif kind in "CX" and f.picked:
            expr_saisie.clip_set(f.picked)
            if kind == "X":
                f.insert("")
        elif kind == "Y" or kind == "Z" and shift:
            f.redo()
        elif kind == "Z":
            f.undo()


def close(ok=True):
    """Finit la saisie : le nom est donné, ou rien n'a bougé"""
    global live
    e, live = live, None
    if e is None:
        return
    x = get(e.name, e.folder)
    if ok and x is not None and e.f.text != title(x) and nommer.name(x, e.f.text):
        bpy.ops.ed.undo_push(message="Renommer")
    T().redraw()


def place(context, x):
    """(fenêtre, zone, région) où la ligne de x se montre, ou None : timeline fermée, liste trop étroite, ligne masquée"""
    q = expr_field.timeline(context)
    r = q and next((r for r in q[1].regions if r.type == "CHANNELS"), None)
    if not r or r.width < T().px(tl_places.NAME + 40):
        return None
    with context.temp_override(window=q[0], screen=q[0].screen, area=q[1], region=r):
        return (q[0], q[1], r) if row_of(bpy.context, r, x) else None


class AK_OT_name_field(bpy.types.Operator):
    "Écrire le nom à sa place dans la timeline. Entrée ou clic ailleurs : valider. Échap : annuler"
    bl_idname = "nemo_kit.name_field"
    bl_label = "Écrire le nom"
    bl_options = {"INTERNAL"}
    name: StringProperty()
    folder: BoolProperty()

    def invoke(self, context, event):
        global live
        x = get(self.name, self.folder)
        q = x and not expr_saisie.live and place(context, x)
        if not q:
            return {"CANCELLED"}
        close()                                         # un autre nom était en cours : il est gardé
        live = self.e = Name(get(self.name, self.folder) or x, q[2])
        self.drag, self.last, self.shape = None, (0, 0, 0), False
        with context.temp_override(window=q[0], screen=q[0].screen, area=q[1], region=q[2]):
            self.reach(bpy.context)
            self.timer = context.window_manager.event_timer_add(.1, window=q[0])
            context.window_manager.modal_handler_add(self)
        T().redraw()
        return {"RUNNING_MODAL"}

    def reach(self, context):
        """Fait défiler la timeline jusqu'à la ligne"""
        b, r, sc = self.e.box(context), self.e.region, context.scene
        if b:
            low, high = T().foot(r)[1], T().marker_band(r)[0]
            if b[1] < low:
                sc.ak_defile = int(sc.ak_defile + low - b[1] + T().px(2))
            elif b[3] > high:
                sc.ak_defile = int(max(0, sc.ak_defile - (b[3] - high)))

    @tl_appui.starts
    def modal(self, context, event):
        k, e = event.type, self.e
        if live is not e:                               # fini : on attend un battement, pour ne voler aucun clic
            return self.end(context) if k.startswith("TIMER") else {"PASS_THROUGH"}
        try:
            b = e.box(context) if e.region.width > 8 else None
        except ReferenceError:                          # le volet a été fermé
            b = None
        if b is None:
            close(False)
            return {"PASS_THROUGH"}
        if k.startswith("TIMER"):
            e.region.tag_redraw()
            return {"PASS_THROUGH"}
        if k.startswith(expr_field.PASS) or k in {"LEFTMOUSE", "RIGHTMOUSE", "MIDDLEMOUSE"}:
            return self.mouse(context, event, b)
        if event.value == "PRESS" and not (event.is_repeat and k in {"RET", "NUMPAD_ENTER"}):       # l'Entrée qui a ouvert le champ peut être encore tenue
            r = e.key(k, event.unicode, event.shift, event.alt, getattr(event, CMD), event.ctrl)
            if r:
                close(r == "OK")
            e.region.tag_redraw()
        return {"RUNNING_MODAL"}                        # aucune touche ne part ailleurs

    def end(self, context):
        context.window_manager.event_timer_remove(self.timer)
        self.cursor(context, False)
        T().redraw()
        return {"FINISHED"}

    def cancel(self, context):
        if live is self.e:
            close(False)

    def cursor(self, context, on):
        if on != self.shape and context.window:
            self.shape = on
            context.window.cursor_modal_set("TEXT") if on else context.window.cursor_modal_restore()

    def mouse(self, context, event, b):
        k, e = event.type, self.e
        mx, my = event.mouse_x - e.region.x, event.mouse_y - e.region.y
        on = b[0] <= mx <= b[2] and b[1] <= my <= b[3]
        if k in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"}:
            self.cursor(context, on or self.drag is not None)
            if self.drag is None:
                return {"PASS_THROUGH"}
            e.f.go(self.drag)
            e.f.go(e.at(b, mx), True)
        elif k == "LEFTMOUSE" and event.value == "RELEASE" and self.drag is not None:
            self.drag = None
        elif event.value not in {"PRESS", "DOUBLE_CLICK"} or k not in {"LEFTMOUSE", "RIGHTMOUSE"}:
            return {"PASS_THROUGH"}
        elif not on:
            close()
            return {"PASS_THROUGH"}                     # le clic fait aussi son travail là où il tombe
        elif k == "LEFTMOUSE":
            self.press(event, e.at(b, mx), mx)
        e.touch = time.monotonic()
        e.region.tag_redraw()
        return {"RUNNING_MODAL"}

    def press(self, event, at, mx):
        """Un clic place le curseur, deux prennent le mot, trois tout le nom"""
        f, now, (t0, x, n) = self.e.f, time.monotonic(), self.last
        n = n % 3 + 1 if now - t0 < .4 and abs(mx - x) < T().px(5) else 2 if event.value == "DOUBLE_CLICK" else 1
        self.last = now, mx, n
        if n == 1:
            f.go(at, event.shift)
            self.drag = f.a
        else:
            a, c = f.word(at) if n == 2 else (0, len(f.text))
            f.go(a)
            f.go(c, True)


def draw():
    e, context = live, bpy.context
    if e is None or context.region != e.region:
        return
    b, u, s = e.box(context), T().px, e.size
    if b is None:
        return
    e.room(b)
    f, p, x = e.f, Pen(), b[0] + u(SIDE)
    at = lambda i: x + (width(f.text[e.first:i], s) if i > e.first else 0)
    with clip(0, T().foot(e.region)[1], e.region.width, T().marker_band(e.region)[0]):
        p.rect(*b, rgb(BG), u(3), rgb(ACCENT), 1)
        i, j = f.sel
        if i != j:
            p.rect(at(i), b[1] + u(3), min(at(j), b[2] - u(2)), b[3] - u(3), rgb(ACCENT, .55), u(1))
        elif (time.monotonic() - e.touch) % 1.06 <= .6:
            p.rect(at(f.b), b[1] + u(4), at(f.b) + max(1, u(1.2)), b[3] - u(4), rgb(TEXT))
        p.flush()
    with clip(b[0], b[1], b[2] - u(2), b[3]):
        text(x, (b[1] + b[3]) / 2 - u(4), f.text[e.first:], s, rgb(TEXT))


_on = []


def register():
    bpy.utils.register_class(AK_OT_name_field)
    _on.append(bpy.types.SpaceDopeSheetEditor.draw_handler_add(tl_dessin.safe(draw), (), "CHANNELS", "POST_PIXEL"))


def unregister():
    close(False)
    bpy.types.SpaceDopeSheetEditor.draw_handler_remove(_on.pop(), "CHANNELS")
    bpy.utils.unregister_class(AK_OT_name_field)
