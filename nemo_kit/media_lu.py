"""Comment se lit un média : son espace de couleur, et ce que vaut sa transparence. Pour un fichier que rien ne dit, ou qui se trompe.
Le réglage tient au fichier : tous les calques qui le montrent changent ensemble. La transparence se corrige par deux ou trois nœuds juste après l'image, avant les effets, et le projet se rend sans Nemo Kit."""
import bpy
from bpy.props import EnumProperty
from . import fx
from .fx_noeuds import image_node
from .media_noeuds import CLE, freres, pose
from .ralenti import vraie
from .reperes import T, in_comp
from .temps_video import source

ALPHA = [("DIRECTE", "Directe", "Les couleurs ne tiennent pas compte de la transparence. Le cas le plus courant"),
         ("NOIR", "Mélangée à du noir", "Les bords et les ombres sont trop sombres : la couleur a déjà été fondue dans du noir"),
         ("INVERSE", "Inversée", "Ce qui devrait se voir est transparent, et le contraire"),
         ("SANS", "Aucune", "Tout est plein, quoi que dise le fichier")]
_espaces = []


def media(o):
    """L'image que montre ce calque ; derrière un ralenti, sa vidéo d'origine"""
    x = source(o) or o
    if x is None or not hasattr(x, "material_slots") or image_node(x) is None:
        return None
    return vraie(x)[0] if "ak_vrai" in x else image_node(x).image


def _noeuds(img):
    """[(arbre, nœud de l'image)] de toutes les matières qui montrent ce média"""
    F = freres(img)
    suites = F | {image_node(o).image for o in bpy.data.objects if o.get("ak_vrai") in F and image_node(o)}
    return [(m.node_tree, n) for m in bpy.data.materials if m.node_tree and m.library is None for n in m.node_tree.nodes
            if n.type == "TEX_IMAGE" and n.image and n.image in suites and not n.name.startswith(("AK_cache", "AK_fx"))]


def regle(img, espace, alpha):
    """Change la lecture d'un média, partout où il se montre"""
    F = freres(img)
    for i in F | {n.image for _nt, n in _noeuds(img)}:
        if i.library is None and i.colorspace_settings.name != espace:
            i.colorspace_settings.name = espace
    for i in F:
        if alpha == "DIRECTE":
            i.pop(CLE, None)
        else:
            i[CLE] = alpha
    for nt, node in _noeuds(img):
        pose(nt, node, img)
    for o in bpy.data.objects:
        if o.library is None and (o.get("ak_fx") or o.get("ak_fxs")) and media(o) in F:
            fx.rebuild(o)


def espaces(_self, _context):
    if not _espaces:
        noms = bpy.types.ColorManagedInputColorspaceSettings.bl_rna.properties["name"].enum_items
        _espaces.extend((i.identifier, i.name, i.description) for i in noms)
    return _espaces


class AK_OT_media_lu(bpy.types.Operator):
    "Corriger un média dont les couleurs sont trop claires, trop ternes, ou dont les bords transparents sont sombres. Tous les calques qui montrent ce fichier changent"
    bl_idname = "nemo_kit.media_lu"
    bl_label = "Couleurs et transparence du média"
    bl_options = {"REGISTER", "UNDO"}

    espace: EnumProperty(name="Couleurs", description="L'espace de couleur dans lequel le fichier a été enregistré", items=espaces)
    alpha: EnumProperty(name="Transparence", items=ALPHA)

    @classmethod
    def poll(cls, context):
        return bool(T()) and context.mode == "OBJECT" and in_comp(context.scene) and context.object is not None and media(context.object) is not None

    def invoke(self, context, event):
        img = media(context.object)
        self.espace, self.alpha = img.colorspace_settings.name, img.get(CLE, "DIRECTE")
        return context.window_manager.invoke_props_dialog(self, width=320)

    def draw(self, context):
        l = self.layout
        l.use_property_split, l.use_property_decorate = True, False
        l.prop(self, "espace")
        l.prop(self, "alpha")

    def execute(self, context):
        regle(media(context.object), self.espace, self.alpha)
        context.scene.frame_set(context.scene.frame_current)
        T().redraw()
        return {"FINISHED"}


FIND = [("Couleurs et transparence du média…", "Interpret Footage, interpréter le métrage, alpha, prémultiplié, premultiplied, straight, espace de couleur, color space, log, bords noirs", "nemo_kit.media_lu", {}, 0)]


def register():
    bpy.utils.register_class(AK_OT_media_lu)


def unregister():
    bpy.utils.unregister_class(AK_OT_media_lu)
