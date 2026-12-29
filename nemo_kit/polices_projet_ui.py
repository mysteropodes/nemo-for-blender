"""« Polices du projet… » : la liste des polices employées, celles qui manquent en tête, et de quoi en changer une partout d'un coup."""
import bpy
from bpy.props import StringProperty
from . import polices_projet as P
from .reperes import T

FIND = [("Polices du projet…", "Replace Font, Missing Fonts, remplacer une police, police introuvable, police manquante, typo, font", "nemo_kit.project_fonts", {}, 0)]
MONTREES = 24                                           # une fenêtre plus haute que l'écran ne se ferme plus


def _dit(n):
    return f"{n} calque{'s' if n > 1 else ''}"


class AK_OT_font_swap(bpy.types.Operator):
    "Écrire avec une autre police tous les textes qui se servent de celle-ci"
    bl_idname = "nemo_kit.font_swap"
    bl_label = "Remplacer la police"
    bl_options = {"REGISTER", "UNDO"}
    old: StringProperty(options={"SKIP_SAVE", "HIDDEN"})
    name: StringProperty(options={"SKIP_SAVE", "HIDDEN"})
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default="*.ttf;*.otf;*.ttc;*.woff;*.woff2;*.pfb", options={"HIDDEN"})

    def invoke(self, context, _event):
        if self.name or self.filepath:
            return self.execute(context)
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        old = bpy.data.fonts.get(self.old)
        try:
            new = bpy.data.fonts.get(self.name) if self.name else bpy.data.fonts.load(self.filepath, check_existing=True)
        except RuntimeError as e:
            self.report({"WARNING"}, str(e).strip())
            return {"CANCELLED"}
        if old is None or new is None:
            return {"CANCELLED"}
        n = P.remplace(old, new)
        self.report({"INFO"}, f"« {new.name} » : {_dit(n)}")
        return {"FINISHED"}


class AK_OT_font_layers(bpy.types.Operator):
    "Sélectionner les calques de cette compo qui se servent de cette police"
    bl_idname = "nemo_kit.font_layers"
    bl_label = "Sélectionner ces calques"
    bl_options = {"REGISTER", "UNDO"}
    name: StringProperty(options={"SKIP_SAVE", "HIDDEN"})

    @classmethod
    def poll(cls, context):
        return bool(T()) and context.mode == "OBJECT"

    def execute(self, context):
        ici = set(T().scene_layers(context))
        L = next((L for f, L, _a in P.toutes() if f.name == self.name), [])
        q = [o for o in L if o in ici]
        if not q:
            self.report({"INFO"}, "Ces calques sont dans une autre compo")
            return {"CANCELLED"}
        T().pick(context, q)
        T().redraw()
        return {"FINISHED"}


class AK_OT_fonts_found(bpy.types.Operator):
    "Chercher les polices introuvables parmi celles qui sont installées sur cette machine"
    bl_idname = "nemo_kit.fonts_found"
    bl_label = "Chercher sur cette machine"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        n, reste = P.retrouve()
        self.report({"WARNING" if reste else "INFO"}, f"{n} police{'s' if n > 1 else ''} retrouvée{'s' if n > 1 else ''}" + (f", {reste} toujours introuvable{'s' if reste > 1 else ''}" if reste else ""))
        return {"FINISHED"} if n else {"CANCELLED"}


class AK_MT_font_swap(bpy.types.Menu):
    bl_label = "Remplacer par"

    def draw(self, context):
        l, old = self.layout, getattr(context, "ak_police", None)
        if old is None:
            return
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.font_swap", text="Choisir un fichier…", icon="FILE_FOLDER").old = old.name
        l.separator()
        for f in sorted(bpy.data.fonts, key=lambda f: f.name.casefold()):
            if f != old and not P.absente(f):
                q = l.operator("nemo_kit.font_swap", text=f.name, icon="FONT_DATA", translate=False)
                q.old, q.name = old.name, f.name
        l.separator()
        l.operator("nemo_kit.font_layers", icon="RESTRICT_SELECT_OFF").name = old.name


class AK_OT_project_fonts(bpy.types.Operator):
    "Voir les polices du projet, retrouver celles qui manquent, en remplacer une partout"
    bl_idname = "nemo_kit.project_fonts"
    bl_label = "Polices du projet"

    def invoke(self, context, _event):
        return context.window_manager.invoke_popup(self, width=420)

    def draw(self, _context):
        l, L = self.layout, P.toutes()
        l.label(text="Polices du projet", icon="FONT_DATA")
        if not L:
            l.label(text="Aucun texte dans ce projet")
        c = l.column(align=True)
        for f, calques, manque in L[:MONTREES]:
            r = c.row(align=True)
            r.alert = manque
            s = r.split(factor=.52)
            s.label(text=f.name, icon="ERROR" if manque else "FONT_DATA", translate=False)
            s = s.split(factor=.5)
            s.label(text="Introuvable" if manque else _dit(len(calques)))
            s.context_pointer_set("ak_police", f)
            q = s.row()
            q.enabled = f.library is None
            q.menu("AK_MT_font_swap", text="Remplacer par")
        if len(L) > MONTREES:
            l.label(text=f"et {len(L) - MONTREES} autres")
        if any(q[2] for q in L):
            l.operator("nemo_kit.fonts_found", icon="VIEWZOOM")

    def execute(self, _context):
        return {"FINISHED"}


def alerte(l, f):
    """Dans le volet Texte, sous la police : elle manque, et de quoi y remédier"""
    if not P.absente(f):
        return
    r = l.row(align=True)
    r.alert = True
    r.label(text="Police introuvable", icon="ERROR")
    r.operator_context = "INVOKE_DEFAULT"
    r.operator("nemo_kit.project_fonts", text="Remplacer…")


classes = AK_OT_font_swap, AK_OT_font_layers, AK_OT_fonts_found, AK_MT_font_swap, AK_OT_project_fonts


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
