"""Le geste du dessin dans l'espace : la souris suit le plan de dessin ou la surface des objets, la brosse fait le reste"""
import math
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from . import anim2d, brosses, bucket, espace, espace_vue
from .reperes import in_comp
from .strokes2d import Geste, before, live, open_frame, tool

PX = brosses.traits_pose.PX


def ready(context):
    s = context.scene
    return in_comp(s) and context.region_data is not None and espace.active(context) and context.mode == "PAINT_GREASE_PENCIL"


class AK_OT_trait_espace(Geste, bpy.types.Operator):
    "Dessiner dans l'espace. Alt : tourner autour"
    bl_idname = "nemo_kit.trait_espace"
    bl_label = "Trait dans l'espace"
    bl_options = {"UNDO"}

    @classmethod
    def poll(cls, context):
        return ready(context) and context.object.data.layers.active is not None and tool(context) in {"BRUSH", "G_LINE", "G_BOX", "G_CIRCLE"}

    def invoke(self, context, event):
        if event.alt:
            espace.walk(context, True, False)
            return bpy.ops.view3d.move("INVOKE_DEFAULT") if event.shift else bpy.ops.nemo_kit.tour("INVOKE_DEFAULT")
        o, s = context.object, context.scene
        lay, e = o.data.layers.active, s.ak_espace
        if lay.lock or lay.hide:
            self.report({"WARNING"}, "Ce sous-calque est verrouillé ou masqué")
            return {"CANCELLED"}
        x, y = event.mouse_region_x, event.mouse_region_y
        self.m = espace.plane(context, espace.near_stroke(context, x, y) if e.snap and e.kind != "SHAPES" else None)
        self.back, self.deps, first = (o.matrix_world @ lay.matrix_local).inverted_safe(), None, None
        a, d = espace.ray(context, x, y)
        if e.kind == "SHAPES":
            self.deps = context.evaluated_depsgraph_get()
            hit = espace.on_forms(context, a, d, self.deps)
            if hit is None:
                self.report({"INFO"}, "Commencer sur un objet ou un volume guide")
                return {"CANCELLED"}
            first = hit[0]
            self.m = espace.plane(context, first)
        elif espace.edge_on(context, self.m):
            espace_vue.show(context)
            self.report({"INFO"}, "Ce plan se voyait par la tranche : la vue se tourne vers lui")
            return {"CANCELLED"}
        self.kind, self.fr, self.shade = tool(context), s.frame_current, False
        first = first or espace.meet(self.m, a, d)
        n = before(context)
        self.new = open_frame(o, lay, s, n)
        self.brush = b = s.tool_settings.gpencil_paint.brush
        self.look, unit = brosses.start(b, True), espace.size_at(context, first)
        scale = max(1e-6, abs(o.matrix_world.to_3x3().determinant()) ** (1 / 3))
        wide = b.unprojected_size if b.use_locked_size == "SCENE" else b.size * unit
        self.r = wide / 2 / scale
        # sur un plan, un pixel est celui de la compo ; sur une forme, celui de l'écran
        self.wide, self.k = (scale / unit, 1.0) if self.deps else (PX * scale, 1 / (PX * unit))
        self.begin(event, self.at(context, x, y))
        self.home, self.ctx = self.place, context
        live.update(o=o.name, n=n, on=True)
        self.n = len(bucket.shown(lay, self.fr).strokes)
        self.write(context)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def at(self, context, x, y):
        if self.deps:
            return np.array((x, -y), float)
        a, d = espace.ray(context, x, y)
        p = espace.meet(self.m, a, d)
        q = self.m.inverted_safe() @ p if p else Vector((0, 0, 0))
        return np.array((q.x, -q.y)) * PX

    def push(self, event):
        return self.r

    def place(self, Q):
        """Points de la brosse → leur place dans le dessin"""
        Q = np.asarray(Q, float)
        if not self.deps:
            m = np.array(self.back @ self.m)
            return np.c_[Q[:, 0] / PX, -Q[:, 1] / PX, np.zeros(len(Q)), np.ones(len(Q))] @ m.T[:, :3]
        out, last = np.empty((len(Q), 3)), None
        for i, (x, y) in enumerate(Q):
            a, d = espace.ray(self.ctx, x, -y)
            hit = espace.on_forms(self.ctx, a, d, self.deps)
            if hit:
                last = self.back @ hit[0]
            elif last is None:
                last = self.back @ self.m.translation
            out[i] = last                               # à côté de l'objet, le trait s'arrête au bord
        return out

    def write(self, context, last=False):
        if self.deps and not last and len(self.P) > 2 and self.look.b["sorte"] != "LINE":     # chaque point cherche sa surface : pendant le geste, une seule ligne
            b, self.look.b = self.look.b, {**self.look.b, "sorte": "LINE", "ecart": 0, "taille_var": 0}
            Geste.write(self, context, False)
            self.look.b = b
            return
        Geste.write(self, context, last)

    def finish(self, context, o, n):
        live["path"] = None
        anim2d.touch(o)


class AK_OT_tour(bpy.types.Operator):
    "Tourner autour du dessin, l'horizon toujours droit"
    bl_idname = "nemo_kit.tour"
    bl_label = "Tourner autour"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        self.r3, self.q, self.x, self.y = context.region_data, context.region_data.view_rotation.copy(), event.mouse_x, event.mouse_y
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        stop = event.type in {"ESC", "RIGHTMOUSE"}
        if event.type == "MOUSEMOVE" or stop:           # Blender tournerait autour de Z ; dans une compo, le haut est Y
            dx, dy = (0, 0) if stop else (event.mouse_x - self.x, event.mouse_y - self.y)
            self.r3.view_rotation = Quaternion((0, 1, 0), math.radians(-dx * .35)) @ self.q @ Quaternion((1, 0, 0), math.radians(dy * .35))
        return {"CANCELLED"} if stop else {"FINISHED"} if event.type == "LEFTMOUSE" and event.value == "RELEASE" else {"RUNNING_MODAL"}


class AK_OT_plan_pose(bpy.types.Operator):
    "Cliquer sur un objet, un volume guide ou un trait : le plan de dessin s'y pose et prend son inclinaison"
    bl_idname = "nemo_kit.plan_pose"
    bl_label = "Poser le plan"

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and espace.active(context)

    def invoke(self, context, event):
        context.window.cursor_modal_set("EYEDROPPER")
        context.workspace.status_text_set("Cliquer sur un objet, un volume guide ou un trait    Échap : annuler")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        done = event.type == "LEFTMOUSE" and event.value == "PRESS"
        if not done and event.type not in {"ESC", "RIGHTMOUSE"}:
            return {"PASS_THROUGH"} if event.type in {"MIDDLEMOUSE", "WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN", "TRACKPADZOOM"} else {"RUNNING_MODAL"}
        context.window.cursor_modal_restore()
        context.workspace.status_text_set(None)
        if not done:
            return {"CANCELLED"}
        from .viewer import window
        a, r = window(context)[:2]
        x, y = event.mouse_x - r.x, event.mouse_y - r.y
        with context.temp_override(area=a, region=r):
            ok = pose(bpy.context, x, y)
            a.tag_redraw()
        if not ok:
            self.report({"INFO"}, "Rien sous la souris")
        return {"FINISHED"} if ok else {"CANCELLED"}


def pose(context, x, y):
    """Pose le plan sur ce qui est sous la souris → vrai si quelque chose y était"""
    e = context.scene.ak_espace
    hit = espace.on_forms(context, *espace.ray(context, x, y))
    if hit:
        p, n = hit
        up = Vector((0, 1, 0)) if abs(n.y) < .95 else Vector((0, 0, -1))
        right = up.cross(n).normalized()
        if e.kind in ("VIEW", "SHAPES"):
            e.kind = "FACE"
        e.loc, e.rot = p, Matrix((right, n.cross(right), n)).transposed().to_euler()
        return True
    p = espace.near_stroke(context, x, y, 24)
    if p is None:
        return False
    e.loc = p
    return True


keys = []
classes = (AK_OT_trait_espace, AK_OT_tour, AK_OT_plan_pose)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    kc = bpy.context.window_manager.keyconfigs.addon
    if not kc:
        return
    from .strokes2d import LINES
    for name, space, region in (("Grease Pencil Draw Mode", "EMPTY", "WINDOW"), *((n, "VIEW_3D", "WINDOW") for n in LINES)):
        km = kc.keymaps.new(name=name, space_type=space, region_type=region)
        for m in ({}, {"shift": True}, {"alt": True}, {"alt": True, "shift": True}):
            if m.get("shift") and space == "EMPTY" and not m.get("alt"):
                continue
            keys.append((km, km.keymap_items.new("nemo_kit.trait_espace", "LEFTMOUSE", "PRESS", **m)))


def unregister():
    for km, k in keys:
        km.keymap_items.remove(k)
    keys.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
