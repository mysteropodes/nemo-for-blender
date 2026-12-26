"""Dessiner dans l'espace, à l'écran : la commande qui crée le calque, les boutons de la barre flottante, la grille du plan et ses poignées"""
import math
import bpy
import gpu
from bpy.props import EnumProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d
from gpu_extras.batch import batch_for_shader
from mathutils import Euler, Matrix, Vector
from . import espace
from .reperes import T, in_comp
from .style import ACCENT_HI, rgb
from .vue_prise import libre

NAMES = {"plan": "Plan de dessin", "pose": "Poser le plan", "forms": "Volumes guides", "orbit": "Tourner autour"}
_all = ("plan", "pose", "forms", "orbit")
SETS = {"BRUSH": ("brush", *_all), "G_LINE": ("brush", *_all), "G_BOX": ("brush", *_all), "G_CIRCLE": ("brush", *_all), "ERASER": ("brush", "orbit")}
ADD = {"E_" + k: k for k, _n in espace.FORMS}
SIZE = 5                                                # demi-largeur de la grille, en centaines de pixels
SPOTS = [(x * SIZE * k, y * SIZE * k) for k in (1, .7, .45) for x, y in ((-1, -1), (1, -1), (-1, 1), (1, 1))]
EDGE = 80                                               # place gardée autour des poignées, en pixels d'écran
_handle = None


# ---------------------------------------------------------------- la barre flottante
def tiles(k):
    return SETS.get(k, _all)


def lit(context, k):
    if k == "orbit":
        return context.region_data.view_perspective != "CAMERA"
    return k == "forms" and context.scene.ak_espace.forms and bool(espace.forms(context.scene))


def rows(k):
    if k == "plan":
        return [[("pick", "e.kind", [(i, n) for i, n, _d in espace.PLANS])], [("bool", "e.grid", "Grille du plan"), ("bool", "e.snap", "Partir d'un trait"), ("do", "E_HOME", "Remettre au centre")]]
    if k == "forms":
        return [[*(("do", "E_" + i, n) for i, n in espace.FORMS), ("bool", "e.forms", "Montrer")]]
    return [[("say", "", {"pose": "Cliquer sur un objet, un volume ou un trait : le plan s'y pose", "orbit": "Alt + glisser pour tourner ; un clic ici revient à la caméra"}[k])]]


def toggle(context, k, over):
    """Un clic sur un bouton de la barre → vrai si le document a changé"""
    if k == "orbit":
        espace.walk(context, context.region_data.view_perspective == "CAMERA")
    elif k == "pose":
        bpy.ops.nemo_kit.plan_pose("INVOKE_DEFAULT")
    else:
        over["pin"] = "" if over["pin"] == k else k
    return False


class AK_OT_espace(bpy.types.Operator):
    bl_idname = "nemo_kit.espace"
    bl_label = "Dessin dans l'espace"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("NEW", "Nouveau dessin dans l'espace", ""), ("E_HOME", "Remettre le plan au centre", ""), *((i, n, "") for i, n in (("E_" + k, n) for k, n in espace.FORMS))])

    @classmethod
    def description(cls, context, p):
        return {"NEW": "Un calque où les traits ont leur vraie place en profondeur : la caméra peut tourner autour", "E_HOME": "Le plan de dessin revient au centre de la compo"}.get(p.do, "Pose un volume pour se guider. Il n'apparaît jamais au rendu")

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def execute(self, context):
        e = context.scene.ak_espace
        if self.do == "E_HOME":
            e.loc, e.kind = (0, 0, 0), e.kind
        elif self.do in ADD:
            e.forms = True
            espace.add_form(context, ADD[self.do])
        else:
            if context.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")
            turned = espace.deepen(context)
            espace.new_layer(context)
            e.loc, e.kind = (0, 0, 0), "FACE"
            bpy.ops.nemo_kit.tool(tool="BRUSH")
            self.report({"INFO"}, "La compo passe en 3D. Alt + glisser tourne autour du dessin" if turned else "Alt + glisser tourne autour du dessin")
        return {"FINISHED"}


# ---------------------------------------------------------------- la grille du plan
def shown(context):
    try:
        e = context.scene.ak_espace
        return context.region_data is not None and in_comp(context.scene) and espace.active(context) and context.mode == "PAINT_GREASE_PENCIL" and e.kind in espace.TURN and not context.screen.is_animation_playing
    except (AttributeError, ReferenceError):
        return False


def lines():
    """La grille à plat → (points, couleurs) : un trait par centaine de pixels, les deux axes plus francs, tout s'efface vers le bord"""
    P, C = [], []
    hot = rgb(ACCENT_HI)[:3]
    for flip in (False, True):
        for i in range(-SIZE, SIZE + 1):
            col, a = ((.95, .3, .35) if not flip else (.45, .8, .2), .9) if i == 0 else (hot, .5)
            for j in range(-SIZE, SIZE):
                for v in (j, j + 1):
                    far = max(abs(i), abs(v)) / SIZE
                    P.append((i, v, 0) if flip else (v, i, 0))
                    C.append((*col, a * (1 - .85 * far)))
    return P, C


def _draw():
    c = bpy.context
    if not shown(c) or not c.scene.ak_espace.grid:
        return
    sh = gpu.shader.from_builtin("POLYLINE_SMOOTH_COLOR")
    P, C = lines()
    sh.bind()
    sh.uniform_float("viewportSize", (c.region.width, c.region.height))
    sh.uniform_float("lineWidth", 1.3 * T().ui_scale())
    gpu.state.blend_set("ALPHA")
    gpu.state.depth_test_set("LESS_EQUAL")
    with gpu.matrix.push_pop():
        gpu.matrix.multiply_matrix(espace.plane(c))
        batch_for_shader(sh, "LINES", {"pos": P, "color": C}).draw(sh)
    gpu.state.depth_test_set("NONE")
    gpu.state.blend_set("NONE")


# ---------------------------------------------------------------- ses poignées
class AK_GGT_plan(bpy.types.GizmoGroup):
    """Une flèche pousse le plan, deux anneaux l'inclinent"""
    bl_idname = "AK_GGT_plan"
    bl_label = "Plan de dessin"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_options = {"3D", "PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return shown(context)

    def setup(self, context):
        self.turned, self.at = [0.0, 0.0], SPOTS[0]
        a = self.gizmos.new("GIZMO_GT_arrow_3d")
        a.target_set_handler("offset", get=self.depth, set=self.push)
        a.scale_basis = .8
        self.look(a, "2890FF")
        for i, h in enumerate(("FF3352", "8BDC00")):
            g = self.gizmos.new("GIZMO_GT_dial_3d")
            g.target_set_handler("offset", get=lambda i=i: self.turned[i], set=lambda v, i=i: self.tilt(i, v))
            g.draw_options, g.scale_basis = {"CLIP"}, .55
            self.look(g, h)

    @staticmethod
    def look(g, h):
        g.color, g.alpha, g.color_highlight, g.alpha_highlight, g.line_width = rgb(h)[:3], .9, (1, 1, 1), 1, 3
        g.use_draw_modal = True

    @staticmethod
    def depth():
        m = espace.plane(bpy.context)
        return m.translation @ m.col[2].xyz

    @staticmethod
    def push(v):
        c = bpy.context
        m = espace.plane(c)
        n = m.col[2].xyz
        c.scene.ak_espace.loc = m.translation + n * (v - m.translation @ n)

    def tilt(self, i, v):
        e = bpy.context.scene.ak_espace
        e.rot = (Euler(e.rot).to_matrix() @ Matrix.Rotation(v - self.turned[i], 3, "XY"[i])).to_euler()
        self.turned[i] = v

    def corner(self, context, m):
        """Où poser les poignées : un coin de la grille qui se voit, pour laisser la main libre au milieu. Le même tant qu'il reste dans la vue"""
        x0, y0, x1, y1 = libre(context.area)

        def seen(p):
            q = location_3d_to_region_2d(context.region, context.region_data, m @ Vector((*p, 0)))
            return q and x0 + EDGE < q.x < x1 - EDGE and y0 + EDGE < q.y < y1 - EDGE
        if not any(g.is_modal for g in self.gizmos) and not seen(self.at):
            self.at = next((p for p in SPOTS if seen(p)), self.at)
        return m @ Vector((*self.at, 0))

    def draw_prepare(self, context):
        m = espace.plane(context)
        n = m.col[2].xyz
        flat = m.to_3x3().to_4x4()
        k = self.corner(context, m)
        self.gizmos[0].matrix_basis = Matrix.Translation(k - n * (m.translation @ n)) @ flat
        for g, a in zip(self.gizmos[1:], (Matrix.Rotation(math.pi / 2, 4, "Y"), Matrix.Rotation(-math.pi / 2, 4, "X"))):
            g.matrix_basis = Matrix.Translation(k) @ flat @ a


FIND = [("Nouveau dessin dans l'espace", "3D drawing, dessiner en 3D, Grease Pencil 3D, Quill, volume", "nemo_kit.espace", {"do": "NEW"}, 0),
        *[(f"Volume guide : {n}", "3D guide, repère, perspective, primitive", "nemo_kit.espace", {"do": "E_" + k}, 0) for k, n in espace.FORMS]]
classes = (AK_OT_espace, AK_GGT_plan)


def register():
    global _handle
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_VIEW")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
