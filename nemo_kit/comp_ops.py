"""Compo : la créer, la régler"""
import bpy
from bpy.props import EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, StringProperty
from . import tc
from .comp import GREY, comp_camera, get_background, setup

PRESETS = {"16_9": (1920, 1080), "9_16": (1080, 1920), "1_1": (1080, 1080), "4_5": (1080, 1350), "4K": (3840, 2160)}


def _rate(self, _c):
    if self.rate != "CUSTOM":
        self.fps = float(self.rate)


class _CompProps:
    preset: EnumProperty(name="Format", items=[
        ("16_9", "16:9 – 1920×1080", ""), ("9_16", "9:16 – 1080×1920", ""), ("1_1", "1:1 – 1080×1080", ""),
        ("4_5", "4:5 – 1080×1350", ""), ("4K", "4K – 3840×2160", ""), ("CUSTOM", "Personnalisé", "")])
    width: IntProperty(name="Largeur", default=1920, min=16, max=16384)
    height: IntProperty(name="Hauteur", default=1080, min=16, max=16384)
    rate: EnumProperty(name="Images/s", items=tc.RATES, default="25", update=_rate)
    fps: FloatProperty(name="Cadence au choix", default=25, min=1, max=120, precision=3)
    seconds: FloatProperty(name="Durée (s)", default=10, min=0.04, max=3600)
    start: StringProperty(name="Timecode de départ", description="Le temps affiché à la première image, par exemple 1:00:00:00. Ne déplace rien")
    drop: EnumProperty(name="Timecode", default="DROP", items=[("DROP", "Drop frame", "Saute des numéros pour rester à l'heure de l'horloge ; aucune image n'est perdue"), ("NON", "Non-drop frame", "Compte toutes les images")])
    color: FloatVectorProperty(name="Couleur de fond", subtype="COLOR", size=3, min=0, max=1, default=GREY)
    mode: EnumProperty(name="Caméra", items=[("2D", "2D", "Sans perspective"),
                                              ("3D", "3D", "Avec perspective : la profondeur Z se voit")])

    def draw(self, context):
        col = self.layout.column()
        col.use_property_split = True
        if hasattr(self, "comp_name"):
            col.prop(self, "comp_name")
        col.prop(self, "preset")
        if self.preset == "CUSTOM":
            col.prop(self, "width")
            col.prop(self, "height")
        col.prop(self, "rate")
        if self.rate == "CUSTOM":
            col.prop(self, "fps")
        if tc.droppable(self.fps):
            col.row().prop(self, "drop", expand=True)
        col.prop(self, "seconds")
        col.prop(self, "start", placeholder="0:00:00:00")
        col.prop(self, "color")
        col.row().prop(self, "mode", expand=True)

    def clock(self, s):
        """Le timecode : drop frame et départ. Vide = on n'y touche pas"""
        s.ak_tc_drop = self.drop == "DROP" and tc.droppable(self.fps)
        if self.start.strip():
            try:
                s.ak_tc_start = tc.parse(s, self.start)
            except ValueError:
                self.report({"WARNING"}, "Timecode de départ non lu : l'écrire comme 1:00:00:00")

    def size(self):
        return PRESETS.get(self.preset, (self.width, self.height))


class AK_OT_comp_settings(_CompProps, bpy.types.Operator):
    "Réglages de la compo : taille, cadence, durée, fond, caméra 2D ou 3D"
    bl_idname = "nemo_kit.comp_settings"
    bl_label = "Réglages de composition"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        s, r = context.scene, context.scene.render
        self.width, self.height = r.resolution_x, r.resolution_y
        self.preset = next((k for k, v in PRESETS.items() if v == (self.width, self.height)), "CUSTOM")
        self.fps = r.fps / r.fps_base
        self.rate = tc.preset(self.fps)
        self.drop = "DROP" if s.ak_tc_drop or not tc.droppable(self.fps) else "NON"
        self.start = tc.text(s, s.ak_tc_start)
        self.seconds = (s.frame_end - s.frame_start + 1) / (r.fps / r.fps_base)
        self.color = get_background(s)
        cam = comp_camera(s)
        self.mode = "3D" if cam and cam.data.type == "PERSP" else "2D"
        return context.window_manager.invoke_props_dialog(self, width=340)

    def execute(self, context):
        s, start = context.scene, 0
        if s.get("ak_compo") and not self.properties.is_property_set("color"):
            self.color = get_background(s)
        if s.get("ak_compo"):                           # les clés gardent leur place en secondes, comme dans After
            from .cadence import set_fps
            set_fps(s, self.fps)
            start = s.frame_start
        deep = self.mode == "2D" and s.camera and s.camera.data.type == "PERSP"
        setup(s, *self.size(), self.fps, self.seconds, self.color, self.mode, start)
        self.clock(s)
        if deep:
            self.report({"INFO"}, "Vue à plat. La caméra et les calques 3D gardent leurs réglages : ils reviennent avec Caméra 3D")
        return {"FINISHED"}


class AK_OT_comp_new(_CompProps, bpy.types.Operator):
    "Nouvelle compo : une scène Blender réglée comme une composition After"
    bl_idname = "nemo_kit.comp_new"
    bl_label = "Nouvelle composition"
    bl_options = {"REGISTER", "UNDO"}
    comp_name: StringProperty(name="Nom", default="Compo")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=340)

    def execute(self, context):
        s = bpy.data.scenes.new(self.comp_name)
        setup(s, *self.size(), self.fps, self.seconds, self.color, self.mode)
        self.clock(s)
        if hasattr(s, "ak_timeline"):
            s.ak_timeline = True
        if context.window:
            context.window.scene = s
        return {"FINISHED"}


classes = (AK_OT_comp_settings, AK_OT_comp_new)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
