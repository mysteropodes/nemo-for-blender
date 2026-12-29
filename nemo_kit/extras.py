"""Petites commandes d'After : calque voisin, réglages de solide, caméra, image arrêtée."""
import os
import bpy
from bpy.props import BoolProperty, FloatVectorProperty, IntProperty, StringProperty
from . import machine
from .comp import PX, comp_camera, place_camera
from .fx_noeuds import image_node
from .reperes import T


class AK_OT_next_layer(bpy.types.Operator):
    "Sélectionner le calque au-dessus ou en dessous (Cmd+flèches, Maj pour en ajouter)"
    bl_idname = "nemo_kit.next_layer"
    bl_label = "Calque voisin"
    bl_options = {"REGISTER", "UNDO"}
    d: IntProperty(default=1)
    add: BoolProperty()

    @classmethod
    def poll(cls, context):
        return bool(T()) and context.mode == "OBJECT"

    def execute(self, context):
        t = T()
        L = [r[1] for r in t.tree_rows(context) if r[0] == "OBJ" and r[3] and not r[1].hide_select]
        if not L:
            return {"CANCELLED"}
        a = context.view_layer.objects.active
        i = L.index(a) + self.d if a in L else 0 if self.d > 0 else len(L) - 1
        if 0 <= i < len(L):
            t.pick(context, [L[i]], extend=self.add)
            t.redraw()
        return {"FINISHED"}


def solid(o):
    """Un aplat à quatre coins, sans image"""
    return o is not None and o.type == "MESH" and o.get("ak_calque") and len(o.data.vertices) == 4 and not image_node(o)


def _color(o):
    n = o.active_material.node_tree.nodes.get("Couleur") if o.active_material else None
    return n.outputs[0] if n else None


class AK_OT_solid(bpy.types.Operator):
    "Nom, taille et couleur du solide"
    bl_idname = "nemo_kit.solid"
    bl_label = "Réglages de solide"
    bl_options = {"REGISTER", "UNDO"}
    name: StringProperty(name="Nom")
    width: IntProperty(name="Largeur", min=1, max=16384)
    height: IntProperty(name="Hauteur", min=1, max=16384)
    color: FloatVectorProperty(name="Couleur", subtype="COLOR", size=3, min=0, max=1)
    full: BoolProperty(name="Taille de la composition", options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return solid(context.object)

    def invoke(self, context, event):
        o = context.object
        v = [q.co for q in o.data.vertices]
        self.name = o.name
        self.width, self.height = (round((max(q[i] for q in v) - min(q[i] for q in v)) * PX) for i in (0, 1))
        if _color(o):
            self.color = _color(o).default_value[:3]
        return context.window_manager.invoke_props_dialog(self, width=300, confirm_text="OK")

    def draw(self, context):
        c = self.layout.column()
        c.use_property_split = True
        for k in ("name", "width", "height") + (("color",) if _color(context.object) else ()):
            c.prop(self, k)
        c.prop(self, "full")

    def execute(self, context):
        o = context.object
        if self.full:
            self.width, self.height = context.scene.render.resolution_x, context.scene.render.resolution_y
        if o.data.users > 1:                            # sinon le solide dupliqué changerait aussi
            o.data = o.data.copy()
        v = o.data.vertices
        lo, hi = ([f(q.co[i] for q in v) for i in (0, 1)] for f in (min, max))
        for q in v:
            for i, size in enumerate((self.width, self.height)):
                q.co[i] = (lo[i] + hi[i]) / 2 + (size if q.co[i] > (lo[i] + hi[i]) / 2 else -size) / PX / 2
        o.data.update()
        if self.name:
            o.name = self.name
        if _color(o):
            if o.active_material.users > 1:
                o.active_material = o.active_material.copy()
            _color(o).default_value = (*self.color, 1)
        return {"FINISHED"}


class AK_OT_camera(bpy.types.Operator):
    "Donner de la perspective à la compo et sélectionner sa caméra. Les calques 2D ne bougent pas ; un calque 3D prend sa profondeur"
    bl_idname = "nemo_kit.camera"
    bl_label = "Caméra"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(context.scene.get("ak_compo")) and context.mode == "OBJECT"

    def execute(self, context):
        cam = comp_camera(context.scene)
        if cam is None or cam.data.type != "PERSP":
            cam = place_camera(context.scene, "3D")
            self.report({"INFO"}, "Caméra ajoutée. Passer un calque en 3D (cube dans la timeline) pour jouer avec la profondeur")
        if T():
            T().pick(context, [cam])
            T().redraw()
        return {"FINISHED"}


def photo(scene, path, alpha):
    """L'image affichée, rendue à la taille de la compo dans ce fichier PNG. Les réglages de rendu ne bougent pas"""
    r, im = scene.render, scene.render.image_settings
    old = r.filepath, im.media_type, im.file_format, im.color_mode, r.film_transparent, r.resolution_percentage, r.use_border, r.use_file_extension, im.color_depth
    try:
        im.media_type = "IMAGE"
        im.file_format, im.color_mode = "PNG", "RGBA" if alpha else "RGB"
        r.filepath, r.film_transparent, r.resolution_percentage, r.use_border, r.use_file_extension = path, alpha, 100, False, True
        bpy.ops.render.render(write_still=True, scene=scene.name)
    finally:
        im.media_type = old[1]
        im.file_format, im.color_mode, im.color_depth = old[2], old[3], old[8]
        r.filepath, r.film_transparent, r.resolution_percentage, r.use_border, r.use_file_extension = old[0], *old[4:8]


class AK_OT_still(bpy.types.Operator):
    "Enregistrer l'image affichée dans un fichier PNG, à la taille de la compo"
    bl_idname = "nemo_kit.still"
    bl_label = "Enregistrer l'image"
    filepath: StringProperty(subtype="FILE_PATH")
    filter_glob: StringProperty(default="*.png", options={"HIDDEN"})
    alpha: BoolProperty(name="Fond transparent")

    @classmethod
    def poll(cls, context):
        return bool(context.scene.get("ak_compo"))

    def invoke(self, context, event):
        base = os.path.dirname(bpy.data.filepath) or machine.desktop()
        self.filepath = os.path.join(base, f"{bpy.path.clean_name(context.scene.name)}_{context.scene.frame_current:05d}.png")
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        path = os.path.splitext(self.filepath)[0] + ".png"
        photo(context.scene, path, self.alpha)
        self.report({"INFO"}, f"Image enregistrée : {os.path.basename(path)}")
        return {"FINISHED"}


classes = (AK_OT_next_layer, AK_OT_solid, AK_OT_camera, AK_OT_still)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
