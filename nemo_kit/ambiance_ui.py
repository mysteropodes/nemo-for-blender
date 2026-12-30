"""L'ambiance d'une compo : en choisir une toute prête, ou une image à soi, et la régler"""
import bpy
import bpy.utils.previews
from bpy.props import BoolProperty, StringProperty
from . import ambiance as A, eclairage, footage, panes
from .decor_marques import MARQUE
from .eclairage_ui import _anime
from .reperes import T, in_comp
from .ui import _both, _P

PAR_LIGNE = 4
_pics = None                                            # les vignettes, faites au premier dessin du volet


class AK_OT_ambiance(bpy.types.Operator):
    "Éclairer les modèles 3D avec une image tout autour d'eux. Elle s'y reflète aussi. Les calques à plat gardent leur couleur"
    bl_idname = "nemo_kit.ambiance"
    bl_label = "Image d'ambiance"
    bl_options = {"REGISTER", "UNDO"}
    nom: StringProperty(options={"SKIP_SAVE"})
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_folder: BoolProperty(default=True, options={"HIDDEN"})
    filter_image: BoolProperty(default=True, options={"HIDDEN"})

    @classmethod
    def description(cls, _context, p):
        return next((d for k, _n, d in A.PRETES if k == p.nom), "Une image panoramique à soi : HDR ou EXR de préférence, deux fois plus large que haute")

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and context.mode == "OBJECT" and MARQUE not in context.scene

    def invoke(self, context, event):
        if self.nom or self.filepath:
            return self.execute(context)
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        try:
            if self.nom:
                o = A.prete(context, self.nom)
            elif self.filepath.lower().endswith(footage.IMG):
                o = A.pose(context, A.image(self.filepath), "")
            else:
                raise RuntimeError("Choisir une image")
        except RuntimeError as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        T().pick(context, [o])
        T().redraw()
        return {"FINISHED"}


def _vignette(nom):
    """Une petite image de cette ambiance : Blender la fait à la première demande, sans bloquer la fenêtre"""
    if nom not in _pics:
        _pics.load(nom, A.chemin(nom), "IMAGE")
    return _pics[nom].icon_id


class AK_MT_ambiance(bpy.types.Menu):
    "Une image tout autour de la compo : elle éclaire les modèles 3D et s'y reflète"
    bl_label = "Image d'ambiance"

    def draw(self, context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        for k, n, _d in A.PRETES:
            if A.chemin(k):
                l.operator("nemo_kit.ambiance", text=n).nom = k
        l.separator()
        l.operator("nemo_kit.ambiance", text="Choisir une image…", icon="FILE_FOLDER")


class AK_PT_ambiance(_P):
    bl_label = "Image d'ambiance"
    bl_order = 1

    @classmethod
    def shown(cls, context):
        o = context.object
        return A.est(o) and o.select_get() and in_comp(context.scene)

    def draw(self, context):
        l, o = self.layout, context.object
        c = l.column(align=True)
        _anime(c, o, eclairage.FORCE)
        _anime(c, o, eclairage.TOUR)
        panes.line(c, "Image visible").prop(o, "ak_ambiance_montre", text="")
        l.separator(factor=.5)
        large = context.region.width / (20 * context.preferences.system.ui_scale)
        haut, c, r = min(6.0, max(2.0, (large - 2.4) / PAR_LIGNE)), l.column(align=True), None
        for i, (k, n, _d) in enumerate(q for q in A.PRETES if A.chemin(q[0])):
            r = c.row(align=True) if not i % PAR_LIGNE else r
            q = r.column(align=True)
            q.template_icon(_vignette(k), scale=haut)
            q.operator("nemo_kit.ambiance", text=n, depress=o.get("ak_ambiance_nom") == k).nom = k
        r = l.row(align=True)
        r.operator_context = "INVOKE_DEFAULT"
        mienne = not o.get("ak_ambiance_nom") and o.get(A.IMAGE)
        r.operator("nemo_kit.ambiance", text=o[A.IMAGE].name if mienne else "Choisir une image…", icon="FILE_FOLDER", translate=not mienne)


def _montre(o, v):
    o[A.VUE] = int(v)
    for s in o.users_scene:
        A.accorde(s)


FIND = [(f"Image d'ambiance : {n.lower()}", "Environment Light, HDRI, HDR, image d'environnement, éclairer un modèle 3D, ciel, reflets", "nemo_kit.ambiance", {"nom": k}, 0) for k, n, _d in A.PRETES] + [
    ("Image d'ambiance : choisir une image…", "Environment Light, HDRI, HDR, EXR, panorama", "nemo_kit.ambiance", {}, 0)]
classes = AK_OT_ambiance, AK_MT_ambiance, *_both(AK_PT_ambiance)


def register():
    global _pics
    _pics = bpy.utils.previews.new()
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Object.ak_ambiance_montre = BoolProperty(name="Image visible", description="L'image se voit derrière les calques, à la place de la couleur de fond", get=lambda o: bool(o.get(A.VUE)), set=_montre, options={"SKIP_SAVE"})


def unregister():
    bpy.utils.previews.remove(_pics)
    del bpy.types.Object.ak_ambiance_montre
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
