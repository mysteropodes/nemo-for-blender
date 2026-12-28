"""Les outils qui agissent à la souris dans la compo : tracer une forme ou un objet, poser un texte ou un coin, zoomer, bouger la caméra"""
import math
import bpy
from bpy.props import EnumProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Matrix, Vector
from . import canvas, loupe_zone, pen_choix, puppet
from .comp import comp_camera, place_camera
from .outil_actif import focus
from .outils_familles import CAMERA, SHAPES, SOLIDS
from .tools import TOOLS, cut, new_shape, new_solid, under, write_shape, write_solid
from .units import T
from .vue_prise import on_plane, zoom_at


class AK_OT_canvas(bpy.types.Operator):
    "Agir dans la compo avec l'outil choisi"
    bl_idname = "nemo_kit.canvas"
    bl_label = "Outil dans la compo"
    bl_options = {"REGISTER", "UNDO"}
    tool: EnumProperty(items=[(k, v[0], "") for k, v in TOOLS.items()], options={"HIDDEN"})

    def invoke(self, context, event):
        from .units import comp_view
        if not comp_view(context):
            return {"PASS_THROUGH"}
        self.x, self.y, self.moved, self.o = event.mouse_region_x, event.mouse_region_y, False, None
        k, r3 = self.tool, context.region_data
        if k == "TURN" or k == "HAND" and event.alt:
            return bpy.ops.nemo_kit.canvas_turn("INVOKE_DEFAULT") and {"FINISHED"}
        if k == "HAND":
            bpy.ops.view3d.move("INVOKE_DEFAULT")
            return {"FINISHED"}
        self.p = self.at = on_plane(context, self.x, self.y)
        self.carry = self.flat = self.fresh = False
        if k == "ZOOM":
            self.z, self.off, self.alone = r3.view_camera_zoom, tuple(r3.view_camera_offset), not event.alt
        elif k in CAMERA:
            cam = comp_camera(context.scene)
            if cam is None or context.scene.camera != cam:
                return {"CANCELLED"}
            self.cam, self.m = cam, cam.matrix_world.copy()
            a = context.object
            self.target = a.matrix_world.translation.copy() if a and a.select_get() and a != cam else Vector()
        elif k == "PUPPET":
            return self.pin(context)
        else:
            self.src = pen_choix.decoupe(context) if k in SHAPES else None
            self.o = new_shape(context, k) if k in SHAPES else new_solid(context, k)
            self.o.location.xy = self.p.xy
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def pin(self, context):
        near = None
        for o in context.scene.objects:
            if o.get("ak_pin") and o.visible_get():
                q = location_3d_to_region_2d(context.region, context.region_data, o.matrix_world.translation)
                d = (q - Vector((self.x, self.y))).length if q else 99
                if d < 14 and (near is None or d < near[0]):
                    near = d, o
        if near:
            self.o = near[1]
        else:
            lay = under(context, self.p)
            if lay is None or lay.type not in {"MESH", "CURVE", "FONT"} or lay.get("ak_volume"):
                self.report({"INFO"}, "Cliquer sur une image, une forme ou un texte")
                return {"CANCELLED"}
            q = lay.matrix_world.inverted() @ self.p
            self.o, self.fresh = puppet.add_pin(context, lay, q.x, q.y), True
        focus(context, self.o)
        self.start = self.o.location.copy()
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        k = self.tool
        if event.type == "MOUSEMOVE":
            dx, dy = event.mouse_region_x - self.x, event.mouse_region_y - self.y
            if not self.moved and max(abs(dx), abs(dy)) < 4:
                return {"RUNNING_MODAL"}
            self.moved = True
            self.drag(context, event, dx, dy)
            context.area.tag_redraw()
            return {"RUNNING_MODAL"}
        if event.type == "SPACE" and k in SHAPES + SOLIDS:      # tenue : la forme se déplace, comme dans After
            self.carry = event.value != "RELEASE"
        if event.type in {"ESC", "RIGHTMOUSE"}:
            return self.cancel_all(context)
        if event.type != "LEFTMOUSE" or event.value != "RELEASE":
            return {"RUNNING_MODAL"}
        box = loupe_zone.drop()
        if k == "ZOOM" and box:
            loupe_zone.go(context, box)
        elif k == "ZOOM" and not self.moved:
            zoom_at(context, self.x, self.y, self.z + (-12 if event.alt else 12))
        elif k in CAMERA and self.moved and T():
            for p in ("location", "rotation_euler"):
                T().key_if_animated(context, self.cam, p, None)
        elif k == "PUPPET" and self.moved and T():
            T().key_if_animated(context, self.o, "location", None)
        elif self.o and k != "PUPPET":
            if not self.moved:
                self.size(4.0, 4.0)
            if getattr(self, "src", None):
                self.mask(context)
            elif k in SHAPES:
                pen_choix.neuve()
        return {"FINISHED"}

    def size(self, w, h):
        write_shape(self.o.data, self.tool, w, h) if self.tool in SHAPES else write_solid(self.o.data, self.tool, w, h)

    def drag(self, context, event, dx, dy):
        k = self.tool
        if k == "ZOOM":
            context.region_data.view_camera_offset = self.off
            if self.alone:
                loupe_zone.show(context, self.x, self.y, self.x + dx, self.y + dy)
            else:
                zoom_at(context, self.x, self.y, self.z + (dx + dy) * .25)
        elif k in CAMERA:
            if self.cam.data.type == "ORTHO":           # le cadre reste exactement le même au moment du passage
                self.flat, self.cam = True, place_camera(context.scene, "3D")       # peut-être une autre : celle d'un passage en 3D précédent
                context.view_layer.update()
                self.m = self.cam.matrix_world.copy()
                self.report({"INFO"}, "La compo passe en 3D pour que la caméra puisse bouger")
            t = canvas.of(context)                      # vue tournée : la caméra suit la main, pas l'axe de la compo
            (ax, ay), (bx, by) = t.flat(0, 0), t.flat(dx, dy)
            dx, dy = bx - ax, by - ay
            axes = self.m.to_3x3()
            dist = max(1.0, (self.m.translation - self.target).length)
            if k == "ORBIT":
                r = Matrix.Rotation(math.radians(-dx * .3), 4, "Y") @ Matrix.Rotation(math.radians(dy * .3), 4, axes.col[0])
                m = Matrix.Translation(self.target) @ r @ Matrix.Translation(-self.target) @ self.m
            else:
                per = dist * self.cam.data.sensor_width / self.cam.data.lens / max(200, context.region.width)
                v = axes.col[0] * -dx * per + axes.col[1] * -dy * per if k == "PAN" else -axes.col[2] * dy * dist * .004
                m = Matrix.Translation(v) @ self.m
            self.cam.matrix_world = m
        elif k == "PUPPET":
            p = on_plane(context, event.mouse_region_x, event.mouse_region_y)
            par = self.o.parent.matrix_world.inverted()
            d = par @ p - par @ self.p
            self.o.location = (self.start.x + d.x, self.start.y + d.y, self.start.z)
        else:
            p = on_plane(context, event.mouse_region_x, event.mouse_region_y)
            if self.carry:
                self.p += p - self.at
            self.at = p
            w, h = p.x - self.p.x, p.y - self.p.y
            if event.shift:
                n = max(abs(w), abs(h))
                w, h = math.copysign(n, w), math.copysign(n, h)
            if event.alt or event.oskey:
                self.o.location.xy = self.p.xy
                w, h = w * 2, h * 2
            else:
                self.o.location.xy = (self.p.x + w / 2, self.p.y + h / 2)
            self.size(abs(w), abs(h))

    def mask(self, context):
        cut(self, context, self.src, self.o)

    def cancel_all(self, context):
        if self.tool == "ZOOM":
            loupe_zone.drop()
            context.region_data.view_camera_zoom, context.region_data.view_camera_offset = self.z, self.off
        elif self.tool in CAMERA:
            self.cam.matrix_world = self.m
            if self.flat:                               # la compo était en 2D
                place_camera(context.scene, "2D")
        elif self.tool == "PUPPET":
            self.o.location = self.start
            if self.fresh:                              # le coin vient d'être posé : il repart
                lay = self.o.parent
                bpy.data.objects.remove(self.o)
                puppet.build(lay)
                focus(context, lay)
        elif self.o:
            bpy.data.objects.remove(self.o)
        return {"CANCELLED"}


def register():
    bpy.utils.register_class(AK_OT_canvas)


def unregister():
    bpy.utils.unregister_class(AK_OT_canvas)
