"""« Vectoriser une image » : l'image du calque choisi, ou un fichier, devient des calques de forme à retoucher à la plume"""
import os
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from mathutils import Matrix, Vector
from . import build2d, convert, documents, dossier, hors_saisie, vecto
from .fx_noeuds import image_node
from .reperes import T, in_comp
from .comp import PX

FIND = [("Vectoriser une image…", "Image Trace, Auto-trace, vectorisation dynamique, tracer, transformer une image en formes, logo, dessin scanné, potrace, PNG vers SVG",
         "nemo_kit.vectorize", {}, 0)]


def still(o):
    """L'image fixe que montre un calque, ou None"""
    n = image_node(o) if o is not None and o.get("ak_calque") else None
    return n.image if n and n.image.source in {"FILE", "GENERATED"} and n.image.size[0] else None


def over(k, o, w):
    """Le dossier k prend la place du calque o, où l'image faisait w pixels de large"""
    box = [Vector(v.co) for v in o.data.vertices]
    x0, x1 = min(v.x for v in box), max(v.x for v in box)
    y0, y1 = min(v.y for v in box), max(v.y for v in box)
    m = o.matrix_world @ Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, 0)) @ Matrix.Scale((x1 - x0) * PX / w, 4)
    z = k.location.z
    k.matrix_basis = m @ k.matrix_basis
    k.location.z = z


@hors_saisie.finit()
class AK_OT_vectorize(bpy.types.Operator):
    "Transformer une image en calques de forme, un par couleur : l'image du calque choisi, sinon un fichier. Pour un logo, un dessin scanné, une illustration en aplats"
    bl_idname = "nemo_kit.vectorize"
    bl_label = "Vectoriser une image"
    bl_options = {"REGISTER", "UNDO"}
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default="*.png;*.jpg;*.jpeg;*.webp;*.tif;*.tiff;*.bmp;*.tga;*.exr", options={"HIDDEN"})
    how: EnumProperty(name="Style", default="COLOR", items=[
        ("COLOR", "En couleurs", "Des aplats : un calque par couleur"), ("INK", "Au trait", "Ce qui est sombre devient une seule forme : encre, crayon, tampon, signature")])
    many: IntProperty(name="Couleurs", description="Nombre de couleurs gardées, au plus", default=8, min=2, max=32)
    limit: FloatProperty(name="Seuil", description="Ce qui est plus sombre que ce seuil est dessiné", default=50, min=1, max=99, subtype="PERCENTAGE")
    least: IntProperty(name="Taches ignorées", description="Surface, en pixels, sous laquelle une tache se fond dans sa voisine", default=20, min=0, max=5000)
    split: BoolProperty(name="Un calque par forme", description="Chaque morceau d'une couleur a son propre calque, à animer à part", default=False)
    bare: BoolProperty(name="Sans la couleur du fond", description="La couleur qui touche le plus les bords de l'image n'est pas dessinée", default=False)

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and hors_saisie.libre(context)

    def invoke(self, context, event):
        if not self.filepath and still(context.object) and context.object.select_get():
            return context.window_manager.invoke_props_dialog(self, width=300, confirm_text="Vectoriser")
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def draw(self, context):
        l = self.layout
        l.use_property_split, l.use_property_decorate = True, False
        l.prop(self, "how", expand=True)
        if self.how == "INK":
            l.prop(self, "limit")
        else:
            l.prop(self, "many")
            l.prop(self, "bare")
        l.prop(self, "least")
        l.prop(self, "split")

    def execute(self, context):
        o, mine = context.object, None
        try:
            if self.filepath:
                path = convert.convert(self.filepath) if convert.needed(self.filepath) else self.filepath
                img = mine = bpy.data.images.load(path, check_existing=False)
                name, o = os.path.splitext(os.path.basename(self.filepath))[0], None
            else:
                img = still(o)
                if img is None:
                    self.report({"INFO"}, "Choisir d'abord un calque d'image, ou un fichier")
                    return {"CANCELLED"}
                name = o.name
            w = img.size[0]
            d = vecto.document(img, name, self.how, self.many, self.limit / 100, self.least, self.split, self.bare)
            n = len(d.root.kids)
            c = build2d.build(context, d)
        except (ValueError, RuntimeError, OSError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        finally:
            if mine is not None:
                bpy.data.images.remove(mine)
        if o is not None:
            k = dossier.ctl(c)
            if k is not None and o.type == "MESH":
                over(k, o, w)
            o.ak_visible = False                        # l'image reste là, masquée : de quoi comparer, ou recommencer
            T().refresh_visibility(context.scene)
        said = documents.notes(d.notes)
        self.report({"INFO"}, (f"{n} calques de forme" if n > 1 else "Un calque de forme") + (". " + said if said else ""))
        return {"FINISHED"}


def in_menu(l, icon="IMAGE_REFERENCE"):
    l.operator("nemo_kit.vectorize", text="Vectoriser une image…", icon=icon)


def register():
    bpy.utils.register_class(AK_OT_vectorize)


def unregister():
    bpy.utils.unregister_class(AK_OT_vectorize)
