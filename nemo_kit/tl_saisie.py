"""Changer une valeur dans la timeline : la tirer à la souris, ou cliquer et la taper"""
import bpy
from bpy.props import FloatProperty, IntProperty, StringProperty
from . import decor_objets, tl_appui, tl_data
from .tl_ops_base import UNDO
from .units import T
from .valeurs_choisies import Lot

AXES = tl_data.AXES


class AK_OT_tl_value(bpy.types.Operator):
    "Tirer une valeur pour la changer ; un simple clic permet de la taper. Plusieurs calques choisis : ils changent ensemble"
    bl_idname = "nemo_kit.tl_value"
    bl_label = "Régler une valeur"
    bl_options = {"UNDO"}
    name: StringProperty()
    path: StringProperty()
    index: IntProperty(default=-1)

    @tl_appui.follows
    def invoke(self, context, event):
        o = decor_objets.trouve(context.scene, self.name)
        if o is None:
            return {"CANCELLED"}
        self.o, self.i = o, None if self.index < 0 else self.index
        self.x = self.last = event.mouse_region_x
        self.was = self.v = T().read_value(o, self.path, self.i)
        self.keep, self.live, self.lot = self.memory(), False, None
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def memory(self):
        """La valeur entière : une échelle liée entraîne les autres axes"""
        v = tl_data.value(self.o, self.path)
        return tuple(v) if tl_data.many(v) else v

    def rewind(self):
        v = tl_data.value(self.o, self.path)
        if tl_data.many(v) and tl_data.many(self.keep) and not self.expr():
            for n, q in enumerate(self.keep):
                v[n] = q
            self.o.update_tag()
        else:
            T().write_value(self.o, self.path, self.i, self.was)

    def expr(self):
        from . import exprs
        return exprs.on(self.o, self.path)

    def pull(self, context, event):
        """La valeur suit la souris jusqu'ici"""
        t, o, p, i, x = T(), self.o, self.path, self.i, event.mouse_region_x
        if not self.live:
            if abs(x - self.x) < 2:
                return
            self.live = True
            if not o.select_get():
                t.pick(context, [o])
            self.lot = Lot(context, o, p, i)
            context.window.cursor_modal_set("SCROLL_X")
        fast = 10 if event.shift else .1 if event.ctrl or event.oskey else 1
        self.v += (x - self.last) * t.drag_step(p, o) * fast          # pas à pas : changer de touche en route ne fait rien sauter
        self.last = x
        t.write_value(o, p, i, self.v)
        self.lot.shift(self.v - self.was)
        axis = "" if i is None else " " + AXES[i]
        context.area.header_text_set(f"{o.name}  {t.name_of(p)}{axis} : {t.value_text(p, t.read_value(o, p, i))}   {self.lot.words()}(Maj : 10 fois plus, Cmd : précis, Échap : annuler)")
        t.redraw()

    def modal(self, context, event):
        t, o, p, i = T(), self.o, self.path, self.i
        if event.type == "MOUSEMOVE":
            self.pull(context, event)
            return {"RUNNING_MODAL"}
        stop = event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS"
        if not stop and not (event.type == "LEFTMOUSE" and event.value == "RELEASE"):
            return {"RUNNING_MODAL"}
        if not stop:
            self.pull(context, event)                   # geste éclair : le relâchement peut arriver avant le dernier mouvement
        if self.live:
            context.window.cursor_modal_restore()
            context.area.header_text_set(None)
            if stop:
                self.rewind()
                self.lot.back()
            else:
                t.write_value(o, p, i, self.v)          # Blender a pu rejouer l'animation entre-temps, et reprendre l'ancienne valeur
                self.lot.shift(self.v - self.was)
                t.key_if_animated(context, o, p, i)
                self.lot.key(context)
            t.redraw()
            return {"CANCELLED"} if stop else {"FINISHED"}
        if not stop:
            bpy.ops.nemo_kit.value_type("INVOKE_DEFAULT", name=self.name, path=p, index=self.index)
        return {"CANCELLED"}


class AK_OT_value_type(bpy.types.Operator):
    "Taper la valeur"
    bl_idname, bl_label, bl_options = "nemo_kit.value_type", "Valeur", UNDO
    name: StringProperty(options={"HIDDEN"})
    path: StringProperty(options={"HIDDEN"})
    index: IntProperty(default=-1, options={"HIDDEN"})
    value: FloatProperty(name="Valeur", precision=3)

    def invoke(self, context, event):
        o = decor_objets.trouve(context.scene, self.name)
        if o is None:
            return {"CANCELLED"}
        self.value = T().read_value(o, self.path, None if self.index < 0 else self.index)
        return context.window_manager.invoke_props_dialog(self, width=220)

    def draw(self, context):
        self.layout.label(text=T().name_of(self.path, None if self.index < 0 else self.index))
        c = self.layout.column()
        c.activate_init = True
        c.prop(self, "value", text="")

    def execute(self, context):
        t, o, i = T(), decor_objets.trouve(context.scene, self.name), None if self.index < 0 else self.index
        if o is None:
            return {"CANCELLED"}
        lot = Lot(context, o, self.path, i)
        t.write_value(o, self.path, i, self.value)
        lot.put(self.value)
        t.key_if_animated(context, o, self.path, i)
        lot.key(context)
        t.redraw()
        return {"FINISHED"}


classes = AK_OT_tl_value, AK_OT_value_type


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
