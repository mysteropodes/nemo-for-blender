"""La compo : vue de dessus, 100 px = 1 unité, X/Y comme dans After (Y vers le haut)."""
import bpy
from mathutils import Vector
from bpy.props import EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, StringProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d
from . import tc

PX = 100.0                 # pixels par unité Blender
ORTHO_Z = 50.0
PRESETS = {"16_9": (1920, 1080), "9_16": (1080, 1920), "1_1": (1080, 1080), "4_5": (1080, 1350), "4K": (3840, 2160)}


def size_units(scene):
    return scene.render.resolution_x / PX, scene.render.resolution_y / PX


def pixels(scene):
    """Taille de la compo en pixels, même pendant un export à une autre taille"""
    return tuple(scene["ak_taille"])[:2] if "ak_taille" in scene else (scene.render.resolution_x, scene.render.resolution_y)


def drop_scene(scene):
    """Supprime une scène, et ce qu'un rendu en garde. Sans cela Blender 5.3 relit la scène supprimée à la modification suivante : il tombe sous Windows (une scène lue par le compositeur d'une autre garde son moteur EEVEE ; seul ce réglage, réécrit, le libère)"""
    scene.render.use_persistent_data = False
    bpy.data.scenes.remove(scene)


GREY = (.0232, .0232, .0232)                            # le fond d'une nouvelle compo : gris foncé, 2A2A2A à l'écran


def comp_camera(scene):
    return next((o for o in scene.objects if o.type == "CAMERA" and o.get("ak_camera")), None)


def set_background(scene, color):
    if scene.world is None or not scene.world.get("ak_fond"):
        scene.world = bpy.data.worlds.new("Fond compo")
        scene.world["ak_fond"] = True
    nt = scene.world.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*color, 1.0)
    bg.inputs["Strength"].default_value = 1.0


def get_background(scene):
    w = scene.world
    if w and w.get("ak_fond"):
        bg = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None)
        if bg:
            return tuple(bg.inputs["Color"].default_value)[:3]
    return (0.0, 0.0, 0.0)


def place_camera(scene, mode):
    """2D = orthographique. 3D = perspective réglée pour que Z = 0 garde exactement le même cadre."""
    cam = comp_camera(scene)
    if cam is None:
        cam = bpy.data.objects.new("Caméra compo", bpy.data.cameras.new("Caméra compo"))
        cam["ak_camera"] = True
        scene.collection.objects.link(cam)
    big = max(size_units(scene))
    d = cam.data
    if scene.camera and mode == "3D" and d.type == "PERSP" and cam.users_scene:     # déjà en 3D : la caméra placée à la main reste où elle est, et celle qui filme aussi
        was = d.ortho_scale
        d.ortho_scale = big
        if abs(big - was) > 1e-5 and not cam.animation_data and tuple(cam.rotation_euler) == (0, 0, 0) and (cam.location - Vector((0, 0, was * d.lens / d.sensor_width))).length < 1e-4:
            cam.location.z = big * d.lens / d.sensor_width      # jamais touchée : elle suit la nouvelle taille
        return cam
    d.sensor_fit, d.sensor_width, d.lens = "AUTO", 36.0, 50.0
    d.clip_start, d.clip_end, d.passepartout_alpha = 0.5, 1000.0, 1.0
    d.ortho_scale = big
    d.type = "PERSP" if mode == "3D" else "ORTHO"
    cam.rotation_euler = (0, 0, 0)
    cam.location = (0, 0, big * d.lens / d.sensor_width if mode == "3D" else ORTHO_Z)
    scene.camera = cam
    cam.hide_select = mode != "3D"
    return cam


def setup(scene, w, h, fps, seconds, color, mode, start=0):
    r = scene.render
    r.engine = "BLENDER_EEVEE"
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    tc.apply(scene, fps)
    scene.frame_start, scene.frame_end = start, start + max(1, round(seconds * r.fps / r.fps_base)) - 1    # After compte à partir de 0
    scene.view_settings.view_transform = "Standard"     # couleurs exactes, comme dans After
    scene.view_settings.look = "None"
    scene["ak_compo"] = True
    scene["ak_flou_vu"] = 1
    set_background(scene, color)
    place_camera(scene, mode)


def like(scene, model):
    """Mêmes taille, cadence, durée, fond et caméra qu'une autre compo"""
    r, cam = model.render, comp_camera(model)
    fps = r.fps / r.fps_base
    setup(scene, r.resolution_x, r.resolution_y, fps, (model.frame_end + 1 - model.frame_start) / fps, get_background(model), "3D" if cam and cam.data.type == "PERSP" else "2D", model.frame_start)
    scene.frame_end = model.frame_end
    scene.ak_tc_start, scene.ak_tc_drop, scene.ak_timeline = model.ak_tc_start, model.ak_tc_drop, model.ak_timeline
    for n in ("film_transparent", "use_motion_blur", "motion_blur_shutter", "filter_size"):
        setattr(scene.render, n, getattr(r, n))
    for n in ("taa_samples", "taa_render_samples"):
        setattr(scene.eevee, n, getattr(model.eevee, n))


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
        setup(s, *self.size(), self.fps, self.seconds, self.color, self.mode, start)
        self.clock(s)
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


def frame(context, region=None, r3=None):
    """Cadre de la compo dans la vue, en pixels : x0, y0, x1, y1. Vue tournée : le cadre tel qu'il serait droit, autour du même centre (voir canvas.py)"""
    region, r3, s = region or context.region, r3 or context.space_data.region_3d, context.scene
    cam = s.camera
    if not cam or not r3 or r3.view_perspective != "CAMERA":
        return None
    seen = r3.view_matrix.inverted()                    # la caméra telle que la vue l'a dessinée : pendant la lecture, l'objet a déjà une image d'avance
    p = [location_3d_to_region_2d(region, r3, seen @ v) for v in cam.data.view_frame(scene=s)]
    if any(q is None for q in p):
        return None
    return min(q.x for q in p), min(q.y for q in p), max(q.x for q in p), max(q.y for q in p)


classes = (AK_OT_comp_settings, AK_OT_comp_new)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
