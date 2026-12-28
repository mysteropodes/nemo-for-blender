"""Les deux boutons Forme et Masque, en haut de la compo, tant que la plume ou un outil de forme est en main et qu'un calque est choisi"""
import bpy
from bpy.props import EnumProperty
from . import pen, pen_choix
from .outil_actif import current

NOMS = ((pen_choix.FORME, "Forme", "Dessiner une forme : elle a son propre calque", "CURVE_BEZCURVE"),
        (pen_choix.MASQUE, "Masque", "Dessiner un masque : il découpe le calque choisi", "MOD_MASK"))


class AK_OT_plume_fait(bpy.types.Operator):
    "Forme ou masque : ce que dessinent la plume et les outils de forme"
    bl_idname, bl_label, bl_options = "nemo_kit.plume_fait", "Forme ou masque", {"REGISTER", "UNDO"}
    quoi: EnumProperty(items=[q[:3] for q in NOMS])

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["quoi"].enum_items[p.quoi].description

    @classmethod
    def poll(cls, context):
        return pen_choix.montre(context)

    def execute(self, context):
        if pen_choix.fait(context) == self.quoi:
            return {"CANCELLED"}
        if pen.cur["o"]:                                # un tracé en cours se termine, comme en changeant d'outil
            pen.finish(self, context, bpy.data.objects.get(pen.cur["o"]))
        pen.sel.update(o="", s=-1, i=-1)
        pen_choix.pose(context, self.quoi)
        if current(context) == "ROTO":                  # cet outil-là ne fait que des masques
            bpy.ops.nemo_kit.tool(tool="PEN")
        for a in context.screen.areas:
            if a.type == "VIEW_3D":
                a.tag_redraw()
        return {"FINISHED"}


def boutons(lay, context):
    """Les deux boutons → la largeur qu'ils prennent, en points"""
    if not pen_choix.montre(context):
        return 0
    now, r = pen_choix.fait(context), lay.row(align=True)
    for k, nom, _d, image in NOMS:
        r.operator("nemo_kit.plume_fait", text=nom, icon=image, depress=k == now).quoi = k
    return 150


def register():
    bpy.utils.register_class(AK_OT_plume_fait)


def unregister():
    bpy.utils.unregister_class(AK_OT_plume_fait)
