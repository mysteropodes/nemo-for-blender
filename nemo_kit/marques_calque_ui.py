"""Les marqueurs d'un calque à la souris et au clavier : poser, tirer, allonger, nommer, colorer, supprimer"""
import bpy
from bpy.props import EnumProperty, FloatVectorProperty, IntProperty, StringProperty
from . import gestes_dessin, graph, marques_calque as Q, tc, tempo, tl_gestes
from .menus import LABELS
from .reperes import T, in_comp
from .temps_lecture import case, clock


def now(context, o):
    """La tête de lecture, au temps du calque"""
    return case(clock(context.scene, context.scene.frame_current)(o))


class _Un:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def done(self, n=True):
        T().redraw()
        return {"FINISHED"} if n else {"CANCELLED"}


class AK_OT_layer_marker(_Un, bpy.types.Operator):
    "Poser un marqueur sur les calques choisis, à la tête de lecture. S'il y en a déjà un, il s'ouvre"
    bl_idname, bl_label = "nemo_kit.layer_marker", "Ajouter un marqueur au calque"

    def execute(self, context):
        L = [o for o in T().picked_layers(context) if not o.hide_select]
        if not L:
            self.report({"INFO"}, "Choisir d'abord un calque")
            return {"CANCELLED"}
        F = [(o, now(context, o)) for o in L]
        old = [q for q in F if Q.at(*q)]
        if len(old) == len(F) and not bpy.app.background:
            o, f = old[0]
            return bpy.ops.nemo_kit.layer_marker_edit("INVOKE_DEFAULT", layer=o.name, frame=f)
        T().drop_keys(context)
        for o, f in F:
            Q.add(o, f)
            Q.choose(o, f, more=True)
        return self.done()


class AK_OT_layer_marker_edit(_Un, bpy.types.Operator):
    "Commentaire, place et durée de ce marqueur"
    bl_idname, bl_label = "nemo_kit.layer_marker_edit", "Marqueur du calque"
    layer: StringProperty(options={"HIDDEN"})
    frame: IntProperty(options={"HIDDEN"})
    said: StringProperty(name="Commentaire")
    place: IntProperty(name="Image")
    long: IntProperty(name="Durée", description="En images. 0 : un simple repère", min=0)

    def invoke(self, context, event):
        m = Q.at(Q.layer(self.layer), self.frame)
        if m is None:
            return {"CANCELLED"}
        self.said, self.place, self.long = m["t"], m["f"], m["d"]
        return context.window_manager.invoke_props_dialog(self, width=300)

    def draw(self, context):
        l = self.layout
        l.use_property_split, l.use_property_decorate = True, False
        l.activate_init = True
        l.prop(self, "said")
        l.prop(self, "place")
        l.prop(self, "long")

    def execute(self, context):
        o = Q.layer(self.layer)
        if Q.at(o, self.frame) is None:
            return {"CANCELLED"}
        P = self.properties
        k = {n: getattr(self, q) for n, q in (("t", "said"), ("d", "long"), ("f", "place")) if P.is_property_set(q)}
        rest = [m for m in Q.of(o) if m["f"] != self.frame]
        Q.put(o, rest + [{**Q.at(o, self.frame), **k}])
        Q.choose(o, k.get("f", self.frame))
        return self.done()


class AK_OT_layer_marker_tint(_Un, bpy.types.Operator):
    "Donner cette couleur aux marqueurs choisis"
    bl_idname, bl_label = "nemo_kit.layer_marker_tint", "Couleur du marqueur"
    index: IntProperty(min=-1, max=15, default=-1)

    def execute(self, context):
        L = Q.chosen(context)
        for o, m in L:
            Q.change(o, m["f"], c=self.index if self.index >= 0 else None)
        return self.done(L)


class AK_OT_layer_marker_color(_Un, bpy.types.Operator):
    "Choisir librement la couleur des marqueurs choisis"
    bl_idname, bl_label = "nemo_kit.layer_marker_color", "Couleur du marqueur"
    color: FloatVectorProperty(name="Couleur", subtype="COLOR_GAMMA", size=3, min=0, max=1, default=(.9, .7, .3))

    def invoke(self, context, event):
        L = Q.chosen(context)
        if not L:
            return {"CANCELLED"}
        self.color = Q.tint(L[0][1])
        return context.window_manager.invoke_props_dialog(self, width=240)

    def draw(self, context):
        self.layout.template_color_picker(self, "color", value_slider=True)
        self.layout.prop(self, "color", text="")

    def execute(self, context):
        L = Q.chosen(context)
        for o, m in L:
            Q.change(o, m["f"], c=[round(v, 4) for v in self.color])
        return self.done(L)


class AK_OT_layer_marker_drop(_Un, bpy.types.Operator):
    "Supprimer ces marqueurs"
    bl_idname, bl_label = "nemo_kit.layer_marker_drop", "Supprimer les marqueurs"
    what: EnumProperty(items=[("PICKED", "Choisis", "Ceux qui sont choisis"), ("ALL", "Tous", "Tous ceux des calques qui portent un marqueur choisi")])

    def execute(self, context):
        if self.what == "ALL":
            for o in {o for o, _m in Q.chosen(context)} or T().picked_layers(context):
                Q.put(o, [])
            Q.picked.clear()
            return self.done()
        return self.done(Q.erase(context))


# ---------------------------------------------------------------- à la souris
class AK_OT_layer_marker_drag(bpy.types.Operator):
    "Déplacer les marqueurs choisis, ou tirer la fin de celui-ci pour le faire durer. Maj : aimanter. Cmd + clic : supprimer"
    bl_idname, bl_label = "nemo_kit.layer_marker_drag", "Déplacer le marqueur"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        z = Q.under(context, event.mouse_region_x, event.mouse_region_y)
        if z is None:
            return {"CANCELLED"}
        t = T()
        self.o, self.m, self.part = z
        f, was = self.m["f"], Q.is_on(self.o, self.m)
        if event.oskey or event.ctrl:
            Q.put(self.o, [m for m in Q.of(self.o) if m["f"] != f])
            t.redraw()
            return {"FINISHED"}
        if event.shift and was:
            Q.picked.discard((self.o.session_uid, f))
            t.redraw()
            return {"FINISHED"}
        if not was:
            keep = set(Q.picked) if event.shift else set()
            t.drop_keys(context)
            t.pick(context, [self.o], extend=event.shift)
            Q.picked.update(keep)
            Q.choose(self.o, f, more=True)
        self.x, self.moved, self.alone = event.mouse_region_x, False, was
        self.old = {}
        for o, m in Q.chosen(context):
            self.old.setdefault(o.name, (Q.of(o), set()))[1].add(m["f"])
        context.window_manager.modal_handler_add(self)
        t.redraw()
        return {"RUNNING_MODAL"}

    def place(self, context, d):
        Q.picked.clear()
        for name, (L, on) in self.old.items():
            o = Q.layer(name)
            Q.put(o, [m for m in L if m["f"] not in on] + [{**m, "f": m["f"] + d} for m in L if m["f"] in on])
            Q.picked.update((o.session_uid, f + d) for f in on)

    def pull(self, context, event):
        t = T()
        d = round((event.mouse_region_x - self.x) * t.frames_per_pixel(context.region))
        gestes_dessin.guide = None
        end = self.part == "END"
        if event.shift or tempo.holds(context.scene):
            f = self.m["f"] + (self.m["d"] if end else 0) + Q.lag(self.o)
            d, gestes_dessin.guide = tl_gestes.magnet(context, [f], d, (), event.shift)
        if end:
            long = max(0, self.m["d"] + d)
            Q.change(self.o, self.m["f"], d=long)
            return f"Durée du marqueur : {long} image{'s' * (long > 1)}"
        self.place(context, d)
        return f"{d:+d} image{'s' * (abs(d) > 1)}   {tc.show(context.scene, self.m['f'] + d + Q.lag(self.o))}   (Maj : aimanter)"

    def back(self):
        for name, (L, _on) in self.old.items():
            Q.put(Q.layer(name), L)
        Q.picked.clear()
        Q.picked.update((Q.layer(name).session_uid, f) for name, (_L, on) in self.old.items() for f in on)

    def modal(self, context, event):
        t = T()
        if event.type == "MOUSEMOVE":
            if self.moved or abs(event.mouse_region_x - self.x) >= t.px(3):
                self.moved = True
                context.area.header_text_set(self.pull(context, event))
                t.redraw()
            return {"RUNNING_MODAL"}
        done = event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if not done and event.type not in {"RIGHTMOUSE", "ESC"}:
            return {"RUNNING_MODAL"}
        gestes_dessin.guide = None
        context.area.header_text_set(None)
        if not done:
            self.back()
        elif not self.moved and self.alone:             # simple clic sur l'un des choisis : lui seul
            Q.choose(self.o, self.m["f"])
        t.redraw()
        return {"FINISHED"} if done and self.moved else {"CANCELLED"}


# ---------------------------------------------------------------- clic droit
class AK_MT_layer_marker_tint(bpy.types.Menu):
    bl_label = "Couleur"

    def draw(self, context):
        l = self.layout
        l.operator("nemo_kit.layer_marker_tint", text="Aucune", icon="BLANK1").index = -1
        for i, n in enumerate(LABELS):
            l.operator("nemo_kit.layer_marker_tint", text=n, icon_value=T().label_icon(i)).index = i
        l.separator()
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.layer_marker_color", text="Autre couleur…")


class AK_MT_layer_marker(bpy.types.Menu):
    "Clic droit sur le marqueur d'un calque"
    bl_label = "Marqueur du calque"

    def draw(self, context):
        l, L = self.layout, Q.chosen(context)
        l.operator_context = "INVOKE_DEFAULT"
        if len(L) == 1:
            b = l.operator("nemo_kit.layer_marker_edit", text="Commentaire et durée…")
            b.layer, b.frame = L[0][0].name, L[0][1]["f"]
        l.menu("AK_MT_layer_marker_tint", icon="COLOR")
        l.separator()
        l.operator("nemo_kit.layer_marker_drop", text="Supprimer").what = "PICKED"
        l.operator("nemo_kit.layer_marker_drop", text="Supprimer tous ceux du calque").what = "ALL"


def menu(context, event):
    """Clic droit : rend vrai s'il est tombé sur un marqueur"""
    z = None if graph.on(context) else Q.under(context, event.mouse_region_x, event.mouse_region_y)
    if z is None:
        return False
    if not Q.is_on(z[0], z[1]):
        T().drop_keys(context)
        T().pick(context, [z[0]])
        Q.choose(z[0], z[1]["f"])
        T().redraw()
    bpy.ops.wm.call_menu(name="AK_MT_layer_marker")
    return True


classes = (AK_OT_layer_marker, AK_OT_layer_marker_edit, AK_OT_layer_marker_tint, AK_OT_layer_marker_color, AK_OT_layer_marker_drop, AK_OT_layer_marker_drag,
           AK_MT_layer_marker_tint, AK_MT_layer_marker)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
