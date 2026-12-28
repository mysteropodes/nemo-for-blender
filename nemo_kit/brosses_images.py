"""La page « Texture » de l'atelier : choisir une image pour le trait, du kit ou à soi, et la régler. Le calcul est dans brosse_texture.py"""
import os
import bpy
from bpy.props import EnumProperty, StringProperty
from . import brosse_motifs as motifs, brosse_texture as tx, brosse_trait as bt, brosses, vitrine

DO = [("PICK", "Prendre", "Mettre cette texture sur le trait"), ("ADD", "Ajouter une image…", "Une image à soi : ses parties sombres, ou opaques, portent l'encre. Elle est gardée avec les réglages du kit et rangée dans chaque projet qui s'en sert"),
      ("DROP", "Supprimer cette image", "L'enlever de la liste. Les traits déjà dessinés gardent la leur")]


def titre(n):
    return n[1:] if n[:1] == tx.MIENNE else motifs.titre(n) if n else "Aucune"


class AK_OT_brosse_image(bpy.types.Operator):
    "Choisir la texture du trait"
    bl_idname = "nemo_kit.brosse_image"
    bl_label = "Texture de la brosse"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=DO)
    name: StringProperty(options={"SKIP_SAVE"})
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_image: bpy.props.BoolProperty(default=True, options={"HIDDEN"})
    filter_folder: bpy.props.BoolProperty(default=True, options={"HIDDEN"})

    @classmethod
    def description(cls, _context, p):
        return next(q[2] for q in DO if q[0] == p.do)

    def invoke(self, context, event):
        if self.do == "ADD":
            context.window_manager.fileselect_add(self)
            return {"RUNNING_MODAL"}
        if self.do == "DROP":
            return context.window_manager.invoke_confirm(self, event, title="Supprimer cette image", message=f"« {titre(self.name)} » quittera la liste. Les traits déjà dessinés gardent la leur.", confirm_text="Supprimer")
        return self.execute(context)

    def execute(self, _context):
        b = brosses.held()
        if self.do == "PICK":
            b.image = self.name
        elif self.do == "DROP":
            tx.oublie(self.name)
            if b.image == self.name:
                b.image = ""
        else:
            try:
                b.image = tx.garde(self.filepath)
            except (OSError, RuntimeError):
                self.report({"ERROR"}, f"Image illisible : {os.path.basename(self.filepath)}")
                return {"CANCELLED"}
        vitrine.redraw()
        return {"CANCELLED"}                            # rien n'a changé dans le projet : pas d'étape à annuler


class AK_PT_brosse_images(bpy.types.Panel):
    "Les textures du trait"
    bl_idname = "AK_PT_brosse_images"
    bl_label = "Textures"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_ui_units_x = 17

    def draw(self, _context):
        from .brosses_ui import icon
        l, b = self.layout, brosses.held()
        l.operator("nemo_kit.brosse_image", text="Aucune", depress=not b.image).name = ""
        for t, L in (("Crayons et encres", motifs.MINES), ("Matières", motifs.MATIERES), ("Motifs", motifs.MOTIFS), ("Mes images", [tx.MIENNE + n for n in tx.miennes()])):
            if not L:
                continue
            l.label(text=t)
            g = l.grid_flow(row_major=True, columns=4, even_columns=True, even_rows=True, align=True)
            for n in L:
                c = g.column(align=True)
                c.template_icon(icon("tx " + n, look(n)), scale=3)
                c.operator("nemo_kit.brosse_image", text=titre(n), depress=b.image == n, translate=n[:1] != tx.MIENNE).name = n
        q = l.operator("nemo_kit.brosse_image", text="Ajouter une image…", icon="ADD")
        q.do = "ADD"


def _avance():
    """Une texture à la fois, pendant qu'on regarde les réglages : la liste s'ouvre ensuite d'un coup"""
    from .brosses_ui import icon, vu
    n = next((n for L in (motifs.MINES, motifs.MATIERES, motifs.MOTIFS) for n in L if not vu("tx " + n)), None)
    if n is None:
        return None
    icon("tx " + n, look(n))
    return .05


def look(n):
    return {**bt.DE_BASE, "pression": 0, "image": n, "image_couleur": 0}


def reglages(c, b):
    """En tête de la page « Texture » : l'image, et ce qui se règle avec elle"""
    mine = b.image[:1] == tx.MIENNE
    if not bpy.app.timers.is_registered(_avance):
        bpy.app.timers.register(_avance, first_interval=.3)
    r = c.row(align=True)
    r.label(text="Image")
    r.operator("wm.call_panel", text=titre(b.image), icon="TEXTURE", translate=not mine).name = "AK_PT_brosse_images"
    if mine:
        q = r.operator("nemo_kit.brosse_image", text="", icon="TRASH")
        q.do, q.name = "DROP", b.image
    if not b.image:
        c.separator()
        return
    if tx.pixels(brosses.values()) is None:
        c.label(text="Cette image n'est plus là", icon="ERROR")
    c.prop(b, "image_force", slider=True)
    if b.sorte == "DOTS":
        c.prop(b, "image_tourne", slider=True)
    else:
        q = c.row(align=True)
        q.active = not b.image_etire
        q.prop(b, "image_long")
        c.prop(b, "image_etire")
    if mine:
        c.prop(b, "image_couleur")
    if not tx.coloree(brosses.values()):
        c.prop(b, "image_inverse")
    c.separator()


def register():
    bpy.utils.register_class(AK_OT_brosse_image)
    bpy.utils.register_class(AK_PT_brosse_images)


def unregister():
    bpy.utils.unregister_class(AK_PT_brosse_images)
    bpy.utils.unregister_class(AK_OT_brosse_image)
