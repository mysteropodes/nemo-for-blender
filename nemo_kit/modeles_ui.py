"""Le volet « Mes modèles » : l'étagère des compos gardées d'un projet à l'autre. Un clic en pose une copie, à la tête de lecture ; ses réglages exposés viennent avec elle."""
import os
import bpy
import bpy.utils.previews
import gpu
import numpy as np
from bpy.props import EnumProperty, StringProperty
from . import docking, modeles, panes
from .comp_lu import comp_of
from .dossiers_lus import chosen
from .dossier import ctl
from .expose_ops import UNDO
from .projet_vignettes import pris
from .reperes import T, in_comp, voisine

LARGE = 480                                             # l'image d'un modèle, en pixels
_vues, _su = [None], {}                                 # les images ouvertes ; numéro du modèle : la date de celle qu'on montre


def sujet(context):
    """La compo à garder : celle de la copie choisie, sinon celle qui est ouverte"""
    c = chosen(context)
    return comp_of(ctl(c)) if c and comp_of(ctl(c)) else context.scene


def _photo(context, s, i):
    """L'image du modèle, prise là où est la tête de lecture, ou au milieu si elle est encore au début. Sans vue ouverte, le modèle n'en a pas"""
    vue = None if bpy.app.background else voisine(context, "VIEW_3D")
    if vue is None:
        return
    now = s.frame_current
    s.frame_set(now if s.frame_start < now <= s.frame_end else (s.frame_start + s.frame_end) // 2)
    try:
        s.view_layers[0].update()
        off = pris(s, vue["area"].spaces.active, vue["region"], LARGE)
        if off is None:
            return
        w, h = off.width, off.height
        with off.bind():
            b = gpu.state.active_framebuffer_get().read_color(0, 0, w, h, 4, 0, "FLOAT")
        b.dimensions = w * h * 4
        im = bpy.data.images.new("AK modèle", w, h, alpha=True)
        im.pixels.foreach_set(np.array(b, np.float32))
        im.filepath_raw, im.file_format = modeles.fichier(i, ".png"), "PNG"
        im.save()
        bpy.data.images.remove(im)
    finally:
        s.frame_set(now)


def image(d):
    """Le numéro de l'image à dessiner, 0 s'il n'y en a pas"""
    p, V = modeles.fichier(d["id"], ".png"), _vues[0]
    if V is None or not os.path.isfile(p):
        return 0
    if _su.get(d["id"]) != d["fait"]:
        V.pop(d["id"], None)
        V.load(d["id"], p, "IMAGE")
        _su[d["id"]] = d["fait"]
    return V[d["id"]].icon_id


class _Op:
    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"


class AK_OT_modele_garde(_Op, bpy.types.Operator):
    "Garder cette compo parmi mes modèles, avec ses réglages exposés, pour la poser dans n'importe quel projet"
    bl_idname = "nemo_kit.modele_garde"
    bl_label = "Garder comme modèle"
    bl_options = {"INTERNAL"}
    name: StringProperty(name="Nom", options={"SKIP_SAVE"})

    def invoke(self, context, event):
        self.name = sujet(context).name
        return context.window_manager.invoke_props_dialog(self, width=320, confirm_text="Garder")

    def draw(self, context):
        l = self.layout
        l.activate_init = True
        l.prop(self, "name")
        if modeles.meme(self.name):
            l.label(text="Un modèle porte déjà ce nom : il sera remplacé", icon="INFO")
        elif not len(sujet(context).ak_expose):
            l.label(text="Rien d'exposé : toutes les copies seront pareilles", icon="INFO")

    def execute(self, context):
        s = sujet(context)
        try:
            i = modeles.garde(s, self.name.strip() or s.name)
            _photo(context, s, i)
        except (OSError, RuntimeError) as e:
            self.report({"ERROR"}, str(e).strip())
            return {"CANCELLED"}
        panes.show(context, "Modèles", "R")
        self.report({"INFO"}, f"« {self.name.strip() or s.name} » est dans mes modèles")
        return {"FINISHED"}


class AK_OT_modele_pose(_Op, bpy.types.Operator):
    "Poser une copie de ce modèle dans la compo ouverte, à la tête de lecture"
    bl_idname = "nemo_kit.modele_pose"
    bl_label = "Poser ce modèle"
    bl_options = UNDO
    i: StringProperty(options={"HIDDEN"})

    def execute(self, context):
        if modeles.fiche(self.i) is None:
            return {"CANCELLED"}
        try:
            k = modeles.pose(context, self.i)
        except (OSError, RuntimeError, ValueError) as e:
            self.report({"ERROR"}, str(e).strip())
            return {"CANCELLED"}
        if k is None:
            self.report({"WARNING"}, "Cette compo est déjà le modèle : en ouvrir une autre pour l'y poser")
            return {"CANCELLED"}
        T().refresh_visibility(context.scene)
        T().redraw()
        return {"FINISHED"}


class AK_OT_modele(bpy.types.Operator):
    "Modèle"
    bl_idname = "nemo_kit.modele"
    bl_label = "Modèle"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[("RENAME", "Renommer…", "Un autre nom, dans mes modèles seulement"), ("DELETE", "Supprimer…", "Retire le modèle de l'étagère. Les projets qui s'en servent gardent leur compo"), ("FOLDER", "Ouvrir le dossier", "Là où les modèles sont rangés")])
    i: StringProperty(options={"HIDDEN"})
    name: StringProperty(name="Nom", options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    def invoke(self, context, event):
        d = modeles.fiche(self.i)
        if self.do == "RENAME" and d:
            self.name = d["nom"]
            return context.window_manager.invoke_props_dialog(self, width=300, title="Renommer le modèle")
        if self.do == "DELETE" and d:
            return context.window_manager.invoke_confirm(self, event, title=f"{bpy.app.translations.pgettext_iface('Supprimer')} « {d['nom']} » ?", message="Le fichier du modèle est effacé. Les projets qui s'en servent gardent leur compo.", confirm_text="Supprimer")
        return self.execute(context)

    def draw(self, context):
        self.layout.activate_init = True
        self.layout.prop(self, "name")

    def execute(self, context):
        if self.do == "FOLDER":
            bpy.ops.wm.path_open(filepath=modeles.dossier())
        elif modeles.fiche(self.i) is None:
            return {"CANCELLED"}
        elif self.do == "RENAME":
            modeles.nommer(self.i, self.name)
        else:
            modeles.ote(self.i)
        T().redraw()
        return {"FINISHED"}


class AK_MT_modele(bpy.types.Menu):
    bl_idname = "AK_MT_modele"
    bl_label = "Modèle"

    def draw(self, context):
        l, i = self.layout, context.ak_modele_ici
        l.operator_context = "INVOKE_DEFAULT"
        for do, text, icon in (("RENAME", "Renommer…", "GREASEPENCIL"), ("FOLDER", "Ouvrir le dossier", "FILE_FOLDER"), ("DELETE", "Supprimer…", "TRASH")):
            b = l.operator("nemo_kit.modele", text=text, icon=icon)
            b.do, b.i = do, i


class AK_PT_modeles(bpy.types.Panel):
    bl_label = "Mes modèles"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Modèles"

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context) and in_comp(context.scene)

    def draw(self, context):
        l, L = self.layout, modeles.tous()
        l.operator("nemo_kit.modele_garde", text=bpy.app.translations.pgettext_iface("Garder « {0} »…").format(sujet(context).name), icon="ADD", translate=False)
        if not L:
            c = l.column(align=True)
            c.active = False
            for t in ("Une compo gardée ici se pose d'un clic", "dans tous les projets, avec ses réglages exposés."):
                c.label(text=t)
            return
        n = max(1, int(context.region.width / context.preferences.system.ui_scale / 140))
        g = l.grid_flow(row_major=True, columns=n, even_columns=True, even_rows=False)
        for d in L:
            _carte(g.box().column(align=True), d)


def _carte(c, d):
    i = image(d)
    if i:
        c.template_icon(icon_value=i, scale=5)
    r = c.row(align=True)
    r.operator("nemo_kit.modele_pose", text=d["nom"], icon="NONE" if i else "RENDERLAYERS", translate=False).i = d["id"]
    r.context_string_set("ak_modele_ici", d["id"])
    r.menu("AK_MT_modele", text="", icon="THREE_DOTS")
    q = c.row()
    q.active = False
    s = f"{d['duree']:.1f} s".replace(".0 ", " ")
    q.label(text=bpy.app.translations.pgettext_iface("{0} réglages · {1}").format(d["reglages"], s), translate=False)


FIND = [("Mes modèles", "gabarits, templates, étagère, bibliothèque de compos, mogrt", "nemo_kit.pane_show", {"name": "Modèles"}, 0),
        ("Garder la compo comme modèle…", "enregistrer un gabarit, save template, mogrt, exporter", "nemo_kit.modele_garde", {}, 0)]
classes = (AK_OT_modele_garde, AK_OT_modele_pose, AK_OT_modele, AK_MT_modele, AK_PT_modeles)


def register():
    _vues[0] = bpy.utils.previews.new()
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    if _vues[0] is not None:
        bpy.utils.previews.remove(_vues[0])
    _vues[0] = None
    _su.clear()
