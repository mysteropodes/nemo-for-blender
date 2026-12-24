"""La commande Nouveau calque : solide, texte, forme, nul, dégradé, calque d'effets, manette"""
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatVectorProperty
from . import fond_contour, noms_texte, teintes
from .comp import size_units
from .layers import add_layer, flat_material, make_gradient, plane_mesh, shape_curve


class AK_OT_add_layer(bpy.types.Operator):
    "Ajouter un calque au-dessus des autres"
    bl_idname = "nemo_kit.add_layer"
    bl_label = "Nouveau calque"
    bl_options = {"REGISTER", "UNDO"}
    kind: EnumProperty(name="Type", items=[
        ("SOLID", "Solide", "Aplat de la taille de la compo"), ("TEXT", "Texte", "Tab pour modifier le texte"),
        ("RECT", "Rectangle", "Tracé modifiable"), ("ELLIPSE", "Ellipse", "Tracé modifiable"),
        ("NULL", "Objet nul", "Contrôleur invisible au rendu"), ("GRADIENT", "Dégradé", "Fond en dégradé vertical"),
        ("ADJUST", "Calque d'effets", "Ses effets touchent tout ce qui est dessous"),
        ("JOY", "Manette", "Un manche à tirer dans la compo. À associer ensuite à cinq clés choisies : centre, droite, gauche, haut, bas"),
        ("SLIDER", "Curseur", "Un curseur à tirer dans la compo. À associer ensuite à des clés choisies, une par cran")])
    color: FloatVectorProperty(name="Couleur", subtype="COLOR", size=3, min=0, max=1, default=(0.8, 0.8, 0.8), options={"SKIP_SAVE"})
    dressed: BoolProperty(description="Prendre les couleurs des pastilles Fond et Contour", options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def draw(self, context):
        if self.kind not in {"NULL", "JOY", "SLIDER"}:
            self.layout.prop(self, "color")

    def execute(self, context):
        w, h = size_units(context.scene)
        if self.kind == "ADJUST":
            from .fx import adjust_layer
            adjust_layer(context)
            return {"FINISHED"}
        if self.kind in {"JOY", "SLIDER"}:
            from .poses_faites import make
            make(context, self.kind, True)
            return {"FINISHED"}
        name = {"SOLID": "Solide", "TEXT": "Texte", "RECT": "Rectangle", "ELLIPSE": "Ellipse", "NULL": "Nul", "GRADIENT": "Dégradé"}[self.kind]
        if self.kind == "NULL":
            o = bpy.data.objects.new(name, None)
            o.empty_display_type, o.empty_display_size = "CUBE", 0.5
            add_layer(context, o)
            return {"FINISHED"}
        if self.kind in {"SOLID", "GRADIENT"}:
            data = plane_mesh(name, w, h)
        elif self.kind == "TEXT":
            data = bpy.data.curves.new(name, "FONT")
            data.body, data.size = "Texte", 2.0
            data.align_x, data.align_y = "CENTER", "CENTER"
        else:
            data = shape_curve(name, self.kind, 4.0)
        if self.kind != "GRADIENT" and not self.properties.is_property_set("color"):
            self.color, self.dressed = context.window_manager.ak_new_color, True
        m = flat_material(name, self.color)
        if self.kind == "GRADIENT":
            make_gradient(m, self.color, tuple(c * 0.15 for c in self.color))
        o = add_layer(context, bpy.data.objects.new(name, data), m)
        if self.dressed and self.kind != "SOLID":
            fond_contour.dress(o)
            teintes.put(o, "fond", self.color)          # la couleur a pu changer dans « Ajuster la dernière opération »
        if self.kind == "TEXT":
            noms_texte.start(o)
        return {"FINISHED"}


def text(context):
    """Le calque de l'outil Texte : calé à gauche sur sa ligne, aux couleurs des pastilles"""
    cu = bpy.data.curves.new("Texte", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = "Texte", 1.0, "LEFT", "TOP_BASELINE"
    o = add_layer(context, bpy.data.objects.new("Texte", cu), flat_material("Texte", (.9, .9, .9)))
    fond_contour.dress(o)
    noms_texte.start(o)
    return o


def register():
    bpy.utils.register_class(AK_OT_add_layer)


def unregister():
    bpy.utils.unregister_class(AK_OT_add_layer)
