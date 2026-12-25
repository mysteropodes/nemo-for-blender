"""Règles et repères de la compo (Cmd+R) : tirer un repère depuis une règle, le glisser, le rapporter sur la règle pour l'enlever."""
import json
import math
import bpy
from . import canvas
from .comp import frame
from .gfx import Pen, text
from .reperes import T, in_comp
from .style import rgb as _rgb
from .viewer import window

W = 16                                                  # largeur des règles
rgb = lambda h, a=1: tuple(((v + .055) / 1.055) ** 2.4 if v > .04045 else v / 12.92 for v in _rgb(h)[:3]) + (a,)      # la vue réencode les couleurs
drag = None                                             # (axe, valeur) du repère qu'on tient
_handle = None


def guides(s):
    """[["x" ou "y", pixels], …]"""
    try:
        return [q for q in json.loads(s.get("ak_guides", "[]")) if q[0] in "xy"]
    except (TypeError, ValueError):
        return []


def save(s, L):
    s["ak_guides"] = json.dumps(L)


def inner(context):
    """La partie de la vue que les barres d'outils ne couvrent pas"""
    g, r = context.region, context.region
    x0, y0, x1, y1 = 0, 0, g.width, g.height
    for q in context.area.regions:
        if q == r or q.width <= 1 or q.height <= 1 or q.type == "WINDOW":
            continue
        a, b = q.x - g.x, q.y - g.y
        if q.alignment == "LEFT" and q.height > 60 and a < g.width / 2:
            x0 = max(x0, a + q.width)
        elif q.alignment == "RIGHT" and a > g.width / 2:
            x1 = min(x1, a)
        elif q.alignment == "TOP" and b > g.height / 2:
            y1 = min(y1, b)
        elif q.alignment == "BOTTOM" and b < g.height / 2:
            y0 = max(y0, b + q.height)
    return x0, y0, x1, y1


def field(context, f, t):
    """inner() à plat, règles comprises. Vue tournée : les règles longent le cadre de la compo et tournent avec lui"""
    w = T().px(W) if T() else W
    return (f[0] - w, f[1], f[2], f[3] + w) if t.on else inner(context)


def ready(context):
    return in_comp(context.scene) and context.region_data is not None and not context.window_manager.ak_native


def to_screen(context, f, axis, v):
    r = context.scene.render
    return f[0] + v * (f[2] - f[0]) / r.resolution_x if axis == "x" else f[3] - v * (f[3] - f[1]) / r.resolution_y


def to_comp(context, f, axis, m):
    r = context.scene.render
    return (m - f[0]) / (f[2] - f[0]) * r.resolution_x if axis == "x" else (f[3] - m) / (f[3] - f[1]) * r.resolution_y


def zone(context, mx, my):
    """La règle sous la souris : « y » pour celle du haut (elle donne des repères horizontaux), « x » pour celle de gauche"""
    if not context.scene.ak_rulers:
        return None
    f = frame(context)
    if not f:
        return None
    t = canvas.of(context, f=f)
    x0, y0, x1, y1 = field(context, f, t)
    mx, my = t.flat(mx, my)
    w = T().px(W) if T() else W
    if y1 - w <= my <= y1 and x0 + w < mx < x1:
        return "y"
    return "x" if x0 <= mx <= x0 + w and (not t.on or my > y0) and my < y1 - w else None


def hit(context, mx, my):
    """("RULE", axe) ou ("GUIDE", rang)"""
    s = context.scene
    if not ready(context) or context.mode != "OBJECT":
        return None
    k = zone(context, mx, my)
    if k:
        return "RULE", k
    f = frame(context)
    if not s.ak_show_guides or s.ak_lock_guides or not f:
        return None
    mx, my = canvas.of(context, f=f).flat(mx, my)
    for i, (a, v) in enumerate(guides(s)):
        if abs(to_screen(context, f, a, v) - (mx if a == "x" else my)) < 4 * (T().px(1) if T() else 1):
            return "GUIDE", i
    return None


class AK_OT_guide(bpy.types.Operator):
    "Repère : le glisser le déplace, le rapporter sur la règle l'enlève. Maj : valeurs rondes"
    bl_idname = "nemo_kit.guide"
    bl_label = "Repère"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        h = hit(context, event.mouse_region_x, event.mouse_region_y)
        if not h:
            return {"PASS_THROUGH"}
        L = guides(context.scene)
        self.axis = h[1] if h[0] == "RULE" else L[h[1]][0]
        self.old = None if h[0] == "RULE" else L.pop(h[1])
        self.rest = L
        context.scene.ak_show_guides = True
        context.window.cursor_modal_set("MOVE_X" if (self.axis == "x") == (abs(canvas.of(context).c) > .7) else "MOVE_Y")
        context.window_manager.modal_handler_add(self)
        self.move(context, event)
        return {"RUNNING_MODAL"}

    def move(self, context, event):
        global drag
        f = frame(context)
        x, y = canvas.of(context, f=f).flat(event.mouse_region_x, event.mouse_region_y)
        v = to_comp(context, f, self.axis, x if self.axis == "x" else y) if f else 0
        drag = self.axis, round(v / 10) * 10 if event.shift else round(v)
        save(context.scene, self.rest + [list(drag)])
        context.area.tag_redraw()

    def modal(self, context, event):
        global drag
        if event.type == "MOUSEMOVE":
            self.move(context, event)
            return {"RUNNING_MODAL"}
        stop = event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS"
        if not stop and not (event.type == "LEFTMOUSE" and event.value == "RELEASE"):
            return {"RUNNING_MODAL"}
        f = frame(context)
        t = canvas.of(context, f=f)
        x0, y0, x1, y1 = field(context, f, t) if f else inner(context)
        x, y = t.flat(event.mouse_region_x, event.mouse_region_y)
        w = T().px(W) if T() else W
        out = x < x0 + w if self.axis == "x" else y > y1 - w
        keep = [self.old] if stop and self.old else [] if stop or out else [list(drag)]
        save(context.scene, self.rest + keep)
        drag = None
        context.window.cursor_modal_restore()
        context.area.tag_redraw()
        return {"CANCELLED"} if stop else {"FINISHED"}


class AK_OT_rulers(bpy.types.Operator):
    "Règles et repères"
    bl_idname = "nemo_kit.rulers"
    bl_label = "Règles et repères"
    bl_options = {"REGISTER", "UNDO"}
    do: bpy.props.EnumProperty(items=[("RULERS", "Afficher les règles", ""), ("GUIDES", "Afficher les repères", ""), ("LOCK", "Verrouiller les repères", ""), ("CLEAR", "Effacer les repères", "")])

    def execute(self, context):
        s = context.scene
        if self.do == "RULERS":
            s.ak_rulers = not s.ak_rulers
        elif self.do == "GUIDES":
            s.ak_show_guides = not s.ak_show_guides
        elif self.do == "LOCK":
            s.ak_lock_guides = not s.ak_lock_guides
        else:
            save(s, [])
        a = window(context)[0]
        if a:
            a.tag_redraw()
        return {"FINISHED"}


class AK_GT_guide(bpy.types.Gizmo):
    """Zone sensible, sans dessin"""
    bl_idname = "AK_GT_guide"

    def draw(self, context):
        pass

    def test_select(self, context, location):
        return 0 if hit(context, *location) else -1


class AK_GGT_guide(bpy.types.GizmoGroup):
    bl_idname = "AK_GGT_guide"
    bl_label = "Repères"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_options = {"PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return ready(context) and context.mode == "OBJECT" and (context.scene.ak_rulers or context.scene.ak_show_guides and bool(guides(context.scene)))

    @classmethod
    def setup_keymap(cls, keyconfig):
        km = keyconfig.keymaps.new(name="Nemo Kit : repères", space_type="VIEW_3D", region_type="WINDOW")
        km.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "PRESS", any=True)
        return km

    def setup(self, context):
        g = self.gizmos.new("AK_GT_guide")
        g.use_tooltip = False
        g.target_set_operator("nemo_kit.guide")


def step(scale):
    """Un chiffre tous les 60 pixels d'écran environ : 1, 2 ou 5 fois une puissance de dix"""
    raw = 60 / scale
    p = 10 ** math.floor(math.log10(raw))
    return max(1, next(k * p for k in (1, 2, 5, 10) if k * p >= raw))


def _draw():
    c = bpy.context
    if not ready(c) or not hasattr(c.scene, "ak_rulers"):
        return
    s, f = c.scene, frame(c)
    if not f or f[2] - f[0] < 2:
        return
    t = canvas.of(c, f=f)
    with t.draw():
        _lines(c, s, f, t)
    if s.ak_rulers:
        _numbers(c, s, f, t)
    if drag:
        _value(c, f, t)


def _lines(c, s, f, t):
    """Repères et règles, à plat"""
    p, u = Pen(), T().px if T() else (lambda v: v)
    x0, y0, x1, y1 = field(c, f, t)
    if s.ak_show_guides:
        far = c.region.width + c.region.height if t.on else 0      # un repère traverse toute la vue
        for a, v in guides(s):
            q, on = round(to_screen(c, f, a, v)), drag == (a, v)
            col = rgb("19B5FE")[:3] + (1 if on else .8,)
            t.bar(p, *((q, y0 - far, q + 1, y1 + far) if a == "x" else (x0 - far, q, x1 + far, q + 1)), col)
    if s.ak_rulers:
        w, bg, line = u(W), rgb("17171B"), rgb("FFFFFF")[:3] + (.12,)
        for a in "xy":
            size, res = (f[2] - f[0], s.render.resolution_x) if a == "x" else (f[3] - f[1], s.render.resolution_y)
            k = size / res
            st = step(k / u(1))
            lo, hi = ((x0 + w, x1) if a == "x" else (y0, y1 - w))
            p.rect(*((x0, y1 - w, x1, y1) if a == "x" else (x0, y0, x0 + w, y1 - w)), bg)
            A, B = sorted(to_comp(c, f, a, m) for m in (lo, hi))
            for n in range(math.ceil(A / st * 5), math.floor(B / st * 5) + 1):
                v = n * st / 5
                q, big = round(to_screen(c, f, a, v)), n % 5 == 0
                h = w if big else u(4)
                t.bar(p, *((q, y1 - w, q + 1, y1 - w + h) if a == "x" else (x0 + w - h, q, x0 + w, q + 1)), line)
        p.rect(x0, y1 - w, x0 + w, y1, bg)
        if drag:
            q = round(to_screen(c, f, *drag))
            p.rect(*((q - u(1), y1 - w, q + u(1), y1) if drag[0] == "x" else (x0, q - u(1), x0 + w, q + u(1))), rgb("19B5FE"))
    p.flush()


def _numbers(c, s, f, t):
    u = T().px if T() else (lambda v: v)
    x0, y0, x1, y1 = field(c, f, t)
    w = u(W)
    for a in "xy":
        st = step((f[2] - f[0]) / s.render.resolution_x / u(1) if a == "x" else (f[3] - f[1]) / s.render.resolution_y / u(1))
        A, B = sorted(to_comp(c, f, a, m) for m in ((x0 + w, x1) if a == "x" else (y0, y1 - w)))
        for n in range(math.ceil(A / st), math.floor(B / st) + 1):
            q, word = round(to_screen(c, f, a, n * st)), f"{n * st:g}"
            if a == "x":
                t.text(q + u(3), y1 - u(10), word, u(8), rgb("B9BAC2"))
            else:                                       # à gauche, les chiffres s'empilent, comme dans After
                for i, ch in enumerate(word):
                    t.text(x0 + u(3), q - u(9 + 8 * i), ch, u(8), rgb("B9BAC2"))


def _value(c, f, t):
    p, u = Pen(), T().px if T() else (lambda v: v)
    x0, _y0, _x1, y1 = field(c, f, t)
    q = to_screen(c, f, *drag)
    word = f"{'X' if drag[0] == 'x' else 'Y'} : {drag[1]} px"
    x, y = t.screen(*((q + u(8), y1 - u(W + 18)) if drag[0] == "x" else (x0 + u(W + 8), q + u(6))))
    p.rect(x - u(4), y - u(4), x + u(66), y + u(11), rgb("17171B"), u(3))
    p.flush()
    text(x, y, word, u(9), rgb("FFFFFF"))


def menu(l, s):
    for k, n, on in (("RULERS", "Règles", s.ak_rulers), ("GUIDES", "Repères", s.ak_show_guides), ("LOCK", "Verrouiller les repères", s.ak_lock_guides)):
        l.operator("nemo_kit.rulers", text=n, icon="CHECKBOX_HLT" if on else "CHECKBOX_DEHLT").do = k
    l.operator("nemo_kit.rulers", text="Effacer les repères", icon="BLANK1").do = "CLEAR"


classes = (AK_OT_guide, AK_OT_rulers, AK_GT_guide, AK_GGT_guide)


def register():
    global _handle
    Sc, B = bpy.types.Scene, bpy.props.BoolProperty
    Sc.ak_rulers, Sc.ak_show_guides, Sc.ak_lock_guides = B(name="Règles"), B(name="Repères", default=True), B(name="Verrouiller les repères")
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for n in ("ak_rulers", "ak_show_guides", "ak_lock_guides"):
        delattr(bpy.types.Scene, n)
