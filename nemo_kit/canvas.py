"""Tourner et retourner la vue de la compo, comme la rotation du canvas de Nemo : Alt+glisser, l'outil « Tourner la vue », ou l'angle affiché sous la compo.
Blender 5.3 sait rouler une vue de caméra ; avant, rien de ceci ne se montre. Seul l'affichage change : ni la caméra, ni le rendu.
Ce que le kit dessine droit (règles, repères, grille, aimant) garde ses coordonnées « à plat » : celles de la vue avant rotation, autour du centre du cadre."""
import math
import time
from contextlib import contextmanager
import blf
import bpy
import gpu
from bpy.props import EnumProperty, FloatProperty
from mathutils import Matrix
from . import units
from .units import T, in_comp

READY = "view_camera_roll" in bpy.types.RegionView3D.bl_rna.properties
STEP = math.radians(15)
_hold = None                                            # geste en cours : place de la souris
_handle = None


class Turn:
    """Le passage entre les coordonnées à plat et l'écran"""
    __slots__ = ("on", "c", "s", "x", "y", "f")

    def __init__(self, r3, f=None):
        a, flip = (r3.view_camera_roll, r3.use_view_flip_x) if READY and r3 and f and r3.view_perspective == "CAMERA" else (0.0, False)
        self.on, self.c, self.s, self.f = bool(abs(a) > 1e-6 or flip), math.cos(a), math.sin(a), -1 if flip else 1
        self.x, self.y = ((f[0] + f[2]) / 2, (f[1] + f[3]) / 2) if f else (0.0, 0.0)

    def screen(self, x, y):
        """À plat → écran"""
        if not self.on:
            return x, y
        x, y = x - self.x, y - self.y
        return self.x + self.f * (x * self.c - y * self.s), self.y + x * self.s + y * self.c

    def flat(self, x, y):
        """Écran → à plat"""
        if not self.on:
            return x, y
        x, y = (x - self.x) * self.f, y - self.y
        return self.x + x * self.c + y * self.s, self.y - x * self.s + y * self.c

    @contextmanager
    def draw(self):
        """Ce qui est dessiné dedans en coordonnées à plat tombe à sa place à l'écran"""
        if not self.on:
            yield
            return
        with gpu.matrix.push_pop():
            m = Matrix(((self.f * self.c, -self.f * self.s, 0, 0), (self.s, self.c, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
            gpu.matrix.multiply_matrix(Matrix.Translation((self.x, self.y, 0)) @ m @ Matrix.Translation((-self.x, -self.y, 0)))
            yield

    def bar(self, p, x0, y0, x1, y1, col):
        """Un trait droit : net à plat, à bords lissés une fois tourné"""
        if self.on:
            p.box((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, col, ang=1e-9)
        else:
            p.rect(x0, y0, x1, y1, col)

    def text(self, x, y, s, size, color):
        """Un mot posé à plat : il tourne avec la vue, et reste lisible en miroir"""
        from .gfx import text, width
        if not self.on:
            text(x, y, s, size, color)
            return
        x, y = self.screen(x + (width(s, size) if self.f < 0 else 0), y)
        blf.enable(0, blf.ROTATION)
        blf.rotation(0, math.atan2(self.f * self.s, self.c))
        blf.size(0, size)
        blf.color(0, *color)
        blf.position(0, x, y, 0)
        blf.draw(0, s)
        blf.disable(0, blf.ROTATION)


def of(context, region=None, r3=None, f=None):
    """Le passage de cette vue"""
    from .viewer import frame
    r3 = r3 or context.region_data
    return Turn(r3, f or frame(context, region, r3)) if READY and r3 and (r3.view_camera_roll or r3.use_view_flip_x) else Turn(None)


# ---------------------------------------------------------------- lire et changer
def view(context):
    from .viewer import window
    a, _g, r3 = window(context) if context.screen else (None, None, None)
    return a, r3


def angle(r3):
    """Angle vu à l'écran, en radians, dans le sens d'une montre comme la Rotation d'After"""
    return (r3.view_camera_roll if r3.use_view_flip_x else -r3.view_camera_roll) if READY and r3 else 0.0


def set_angle(r3, v):
    v = math.remainder(v, 2 * math.pi)
    r3.view_camera_roll = (v if r3.use_view_flip_x else -v) if abs(v) > 1e-5 else 0.0


def turned(r3):
    return bool(READY and r3 and (abs(r3.view_camera_roll) > 1e-6 or r3.use_view_flip_x))


def straight(context, r3=None):
    """La vue droite, sans miroir ; rend vrai si elle ne l'était pas"""
    a, q = view(context)
    r3 = r3 or q
    was = turned(r3)
    if was:
        r3.view_camera_roll, r3.use_view_flip_x = 0.0, False
        show(a)
    return was


def fit(context):
    """Réinitialiser la vue : droite, et adaptée à la fenêtre"""
    straight(context, context.region_data)
    bpy.ops.view3d.view_center_camera()


# le compositeur de la vue travaille à plat sur l'écran : dans une vue tournée, ces effets-là partiraient dans une mauvaise direction
FLAT_FX = {"dblur", "rblur", "mosaic", "vignette", "aberration", "transfo", "mirror", "polar", "kaleido", "rramp", "sweep", "flare", "bolt", "rays"}
HIDDEN = "ak_effets_vue"                                # sur l'écran : le réglage de Blender à remettre une fois la vue droite


def settle(a, scene=None):
    """Masque les calques d'effets d'une vue tournée quand l'un d'eux a une direction ou un centre. Le rendu ne change pas"""
    if not READY or a is None or a.type != "VIEW_3D":
        return
    from .fx import stack
    from .fx_comp import adjusts, ours
    scene, sh, scr = scene or bpy.context.scene, a.spaces.active.shading, a.id_data
    hide = turned(a.spaces.active.region_3d) and ours(scene) and any(q[2] and q[1] in FLAT_FX for o in adjusts(scene) for q in stack(o))
    if hide and HIDDEN not in scr:
        scr[HIDDEN], sh.use_compositor = sh.use_compositor, "DISABLED"
    elif not hide and HIDDEN in scr:
        sh.use_compositor = scr[HIDDEN]
        del scr[HIDDEN]


def show(a):
    settle(a)
    for r in a.regions if a else ():
        if r.type in {"WINDOW", "TOOL_HEADER"}:
            r.tag_redraw()


def _get(_wm):
    return angle(view(bpy.context)[1])


def _set(_wm, v):
    a, r3 = view(bpy.context)
    if READY and r3 and r3.view_perspective == "CAMERA":
        set_angle(r3, v)
        show(a)


class AK_OT_canvas_view(bpy.types.Operator):
    "Tourner ou retourner la vue de la compo. Le rendu ne change pas"
    bl_idname = "nemo_kit.canvas_view"
    bl_label = "Tourner la vue"
    do: EnumProperty(items=[("RESET", "Remettre la vue droite", ""), ("FLIP", "Retourner la vue en miroir", ""), ("LEFT", "Tourner la vue de 15° à gauche", ""), ("RIGHT", "Tourner la vue de 15° à droite", ""),
                            ("SET", "Angle", "")])
    value: FloatProperty(subtype="ANGLE")

    @classmethod
    def description(cls, context, p):
        return {"RESET": "Remettre la vue droite et à l'endroit", "FLIP": "Voir la compo en miroir, pour contrôler un dessin. Le rendu ne change pas"}.get(p.do, cls.__doc__)

    @classmethod
    def poll(cls, context):
        return READY and in_comp(context.scene)

    def execute(self, context):
        a, r3 = view(context)
        if r3 is None or r3.view_perspective != "CAMERA":
            return {"CANCELLED"}
        v = angle(r3)
        if self.do == "RESET":
            straight(context, r3)
        elif self.do == "FLIP":
            r3.use_view_flip_x = not r3.use_view_flip_x
            set_angle(r3, -v)                           # ce qu'on voit se retourne tel quel : l'angle s'inverse avec
        else:
            set_angle(r3, self.value if self.do == "SET" else (math.floor(v / STEP + 1.001) if self.do == "RIGHT" else math.ceil(v / STEP - 1.001)) * STEP)
        show(a)
        return {"FINISHED"}


# ---------------------------------------------------------------- à la souris
_click = [0.0]


class AK_OT_canvas_turn(bpy.types.Operator):
    "Glisser autour du centre pour tourner la vue. Maj : par pas de 15°. Double-clic : remettre droit"
    bl_idname = "nemo_kit.canvas_turn"
    bl_label = "Tourner la vue"

    @classmethod
    def poll(cls, context):
        if not READY or not in_comp(context.scene) or context.region_data is None or context.region_data.view_perspective != "CAMERA":
            return False
        from .tools import current
        m = context.mode                                # le pot, les formes dessinées et le tampon ont déjà leur Alt
        return m not in {"PAINT_GREASE_PENCIL", "PAINT_TEXTURE"} or current(context) in {"BRUSH", "ERASER"}

    def invoke(self, context, event):
        global _hold
        g, r3 = context.region, context.region_data
        if event.type == "MOUSEROTATE":                 # deux doigts qui tournent sur le trackpad
            set_angle(r3, angle(r3) + math.radians((event.mouse_x - event.mouse_prev_x) / 5))
            show(context.area)
            return {"FINISHED"}
        if event.value == "DOUBLE_CLICK" or time.time() - _click[0] < .35:
            _click[0] = 0
            straight(context, r3)
            return {"FINISHED"}
        self.mid = g.width / 2, g.height / 2            # Blender tourne la vue autour du milieu de la zone
        self.was, self.a = angle(r3), self.at(event)
        self.sum, self.moved, _hold = 0.0, False, (event.mouse_region_x, event.mouse_region_y)
        context.window.cursor_modal_set("SCROLL_XY")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def at(self, event):
        return math.atan2(event.mouse_region_y - self.mid[1], event.mouse_region_x - self.mid[0])

    def modal(self, context, event):
        global _hold
        r3 = context.region_data
        if event.type == "MOUSEMOVE" or "SHIFT" in event.type:
            a = self.at(event)
            self.sum -= math.remainder(a - self.a, 2 * math.pi)
            self.a = a
            self.moved = self.moved or math.dist(_hold, (event.mouse_region_x, event.mouse_region_y)) > 3
            _hold = (event.mouse_region_x, event.mouse_region_y) if self.moved else _hold
            if self.moved:
                v = self.was + self.sum
                set_angle(r3, round(v / STEP) * STEP if event.shift else v)
                show(context.area)
            return {"RUNNING_MODAL"}
        stop = event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS"
        if not stop and not (event.type == "LEFTMOUSE" and event.value == "RELEASE"):
            return {"RUNNING_MODAL"}
        if stop:
            set_angle(r3, self.was)
        _click[0] = 0 if self.moved or stop else time.time()
        _hold = None
        context.window.cursor_modal_restore()
        show(context.area)
        return {"CANCELLED"} if stop else {"FINISHED"}


def _note(g, t):
    from .gfx import Pen, text, width
    from .rulers import rgb
    u, p = T().px if T() else (lambda v: v), Pen()
    w = width(t, u(11)) + u(16)
    x = (g.width - w) / 2
    p.rect(x, u(10), x + w, u(30), rgb("26262C"), u(5))
    p.flush()
    text(x + u(8), u(16), t, u(11), rgb("D8D8DC"))


def _draw():
    """L'angle à côté de la souris pendant le geste"""
    c = bpy.context
    if c.region_data is None or not in_comp(c.scene):
        return
    if HIDDEN in c.screen and turned(c.region_data):
        _note(c.region, "Vue tournée : calques d'effets masqués. Le rendu ne change pas")
    if not _hold:
        return
    from .gfx import Pen, text, width
    from .rulers import rgb
    u, p, t = T().px if T() else (lambda v: v), Pen(), units.point(f"{math.degrees(angle(c.region_data)):.1f}°")
    x, y = _hold[0] + u(16), _hold[1] + u(14)
    p.rect(x - u(5), y - u(5), x + width(t, u(11)) + u(5), y + u(13), rgb("17171B"), u(4))
    p.flush()
    text(x, y, t, u(11), rgb("FFFFFF"))


# ---------------------------------------------------------------- barre sous la compo, menu, recherche
def bar(l, context, r3):
    if not READY:
        return
    from .tools import icon
    r, on = l.row(align=True), turned(r3)
    if context.region.width / context.preferences.system.ui_scale < 700:    # à l'étroit : le menu suffit tant que la vue est droite, le miroir y est aussi
        if not on:
            r.menu("AK_MT_turn", text="", icon_value=icon("turn"))
            return
    q = r.row(align=True)
    q.ui_units_x = 2.9
    q.prop(context.window_manager, "ak_turn", text="")
    r.operator("nemo_kit.canvas_view", text="", icon_value=icon("v_flip"), depress=bool(r3 and r3.use_view_flip_x)).do = "FLIP"
    if on:
        r.operator("nemo_kit.canvas_view", text="", icon="LOOP_BACK").do = "RESET"


class AK_MT_turn(bpy.types.Menu):
    bl_label = "Tourner la vue"

    def draw(self, context):
        l, r3 = self.layout, view(context)[1]
        for do, n in (("LEFT", "15° à gauche"), ("RIGHT", "15° à droite")):
            l.operator("nemo_kit.canvas_view", text=n, icon="BLANK1").do = do
        for a in (90, 180):
            o = l.operator("nemo_kit.canvas_view", text=f"{a}°", icon="BLANK1", translate=False)
            o.do, o.value = "SET", math.radians(a)
        l.separator()
        l.operator("nemo_kit.canvas_view", text="Miroir horizontal", icon="CHECKMARK" if r3 and r3.use_view_flip_x else "BLANK1").do = "FLIP"
        l.operator("nemo_kit.canvas_view", text="Remettre la vue droite", icon="LOOP_BACK").do = "RESET"


def menu(l):
    if READY:
        l.menu("AK_MT_turn", icon="BLANK1")


FIND = [(n, "Rotate canvas, rotation du canvas, Rotate View, tourner la feuille, angle, " + e, "nemo_kit.canvas_view", {"do": do}, 0) for do, n, e in (
    ("RESET", "Remettre la vue droite", "reset view, réinitialiser la vue, 0°"), ("FLIP", "Retourner la vue en miroir", "Flip canvas, miroir, symétrie, contrôler un dessin"),
    ("LEFT", "Tourner la vue de 15° à gauche", ""), ("RIGHT", "Tourner la vue de 15° à droite", ""))] if READY else []


@bpy.app.handlers.persistent
def _loaded(*_a):
    """Comme dans Nemo, un projet s'ouvre toujours droit"""
    for s in bpy.data.screens:
        if s.get("ak_volet") or any(s in w.screens[:] and units.at_space(w) for w in bpy.data.workspaces):
            for a in s.areas:
                r3 = a.spaces.active.region_3d if a.type == "VIEW_3D" else None
                if turned(r3):
                    r3.view_camera_roll, r3.use_view_flip_x = 0.0, False
                    settle(a)


classes = (AK_OT_canvas_view, AK_OT_canvas_turn, AK_MT_turn)


def register():
    global _handle
    bpy.types.WindowManager.ak_turn = FloatProperty(name="Angle de la vue", description="Tourner la vue de la compo : taper un angle, ou glisser. Alt+glisser dans la compo fait de même. Le rendu ne change pas",
                                                    subtype="ANGLE", soft_min=-math.pi, soft_max=math.pi, step=100, precision=0, get=_get, set=_set, options={"SKIP_SAVE"})
    for c in classes:
        bpy.utils.register_class(c)
    if READY and not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")
        bpy.app.handlers.load_post.append(_loaded)


def unregister():
    global _handle
    if _loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_loaded)
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.ak_turn
