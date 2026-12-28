"""Plusieurs styles dans un texte : la partie du volet Texte qui apparaît pendant qu'on écrit"""
import bpy
from bpy.props import EnumProperty, FloatProperty, FloatVectorProperty, StringProperty
from . import lettres, lettres_choisies as choisies, panes, peinture
from .reperes import T, in_comp


class AK_OT_letters(bpy.types.Operator):
    "Donner aux lettres choisies leur propre style"
    bl_idname = "nemo_kit.letters"
    bl_label = "Style des lettres"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[
        ("BARE", "Comme le reste du texte", "Les lettres choisies reprennent la couleur, la taille et la police du calque"),
        ("FACE", "Police des lettres", "Donner cette police aux lettres choisies"),
        ("OPEN", "Ouvrir une police…", "Choisir un fichier de police pour les lettres choisies"),
        ("WIPE", "Un seul style", "Tout le texte reprend la couleur, la taille et la police du calque")], options={"HIDDEN"})
    name: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default="*.ttf;*.otf;*.ttc;*.woff;*.woff2;*.pfb", options={"HIDDEN"})

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and context.object is not None and context.object.type == "FONT"

    def invoke(self, context, _event):
        if self.do == "OPEN":
            context.window_manager.fileselect_add(self)
            return {"RUNNING_MODAL"}
        return self.execute(context)

    def execute(self, context):
        o = context.object
        if self.do == "WIPE":
            from . import fx
            back = o.mode == "EDIT"
            if back:
                bpy.ops.object.mode_set(mode="OBJECT")
            lettres.dress(o, range(len(o.data.body)))
            fx.rebuild(o)
            if back:
                bpy.ops.object.mode_set(mode="EDIT")
        elif choisies.editing(context) is None:
            self.report({"INFO"}, "Double-cliquer sur le texte, puis choisir des lettres")
            return {"CANCELLED"}
        elif self.do == "BARE":
            choisies.change(context, o)
        else:
            try:
                f = bpy.data.fonts.load(self.filepath, check_existing=True) if self.do == "OPEN" else bpy.data.fonts.get(self.name)
            except RuntimeError as e:
                self.report({"WARNING"}, str(e).strip())
                return {"CANCELLED"}
            choisies.change(context, o, face=None if f == o.data.font else f)
        T().redraw()
        return {"FINISHED"}


class AK_MT_letters_font(bpy.types.Menu):
    bl_label = "Police des lettres"

    def draw(self, context):
        l, o = self.layout, context.object
        now = choisies.reading(o)[2] or o.data.font
        for f in bpy.data.fonts:
            p = l.operator("nemo_kit.letters", text=f.name, icon="CHECKMARK" if f == now else "BLANK1", translate=False)
            p.do, p.name = "FACE", f.name
        l.separator()
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.letters", text="Ouvrir une police…", icon="FILE_FOLDER").do = "OPEN"
        l.operator("nemo_kit.google_font", text="Google Fonts…", icon="WORLD")


def draw(l, context):
    """Dans le volet Texte"""
    o = context.object
    if choisies.editing(context) is None:
        if lettres.on(o):
            r = l.row(align=True)
            n = len(lettres.styles(o))
            r.label(text=f"{n + 1} styles dans ce texte")
            r.operator("nemo_kit.letters", text="", icon="X").do = "WIPE"
        return
    c = l.box().column(align=True)
    if not o.data.has_selection:
        c.label(text="Choisir des lettres pour leur style", icon="INFO")
        return
    c.label(text="Lettres choisies")
    w = context.window_manager
    panes.line(c, "Couleur").prop(w, "ak_lettres_c", text="")
    panes.line(c, "Taille").prop(w, "ak_lettres_z", text="")
    face = choisies.reading(o)[2] or o.data.font
    panes.line(c, "Police").menu("AK_MT_letters_font", text=face.name if face else "")
    c.operator("nemo_kit.letters", text="Comme le reste du texte").do = "BARE"


def _get_c(_w):
    o = bpy.context.object
    return choisies.reading(o)[0] or peinture.base(o)


def _set_c(_w, v):
    peinture.write(bpy.context, peinture.FILL, tuple(v))


def _get_z(_w):
    return choisies.reading(bpy.context.object)[1]


def _set_z(_w, v):
    if choisies.editing(bpy.context):
        choisies.change(bpy.context, bpy.context.object, size=v)


classes = (AK_OT_letters, AK_MT_letters_font)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    W, skip = bpy.types.WindowManager, {"options": {"SKIP_SAVE"}}
    W.ak_lettres_c = FloatVectorProperty(name="Couleur des lettres", subtype="COLOR", size=3, min=0, max=1, get=_get_c, set=_set_c, **skip)
    W.ak_lettres_z = FloatProperty(name="Taille des lettres", description="Par rapport au reste du texte. Elle se voit en sortant de l'écriture", subtype="PERCENTAGE", min=5, max=1000, soft_max=400, precision=0, get=_get_z, set=_set_z, **skip)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.ak_lettres_c, bpy.types.WindowManager.ak_lettres_z
