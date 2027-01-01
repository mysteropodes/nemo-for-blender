"""Dans le volet Texte, sous la police : ses lettres sont faites de morceaux qui se recouvrent, et de quoi les refaire d'un seul tenant."""
import bpy
from bpy.props import StringProperty
from . import police_entiere as E, polices_projet as P
from .reperes import T

FIND = [("Réparer les lettres trouées", "Fix holes in letters, overlapping contours, police, font, trous dans les lettres, lettres coupées", "nemo_kit.font_whole", {}, 0)]
_attend = []                                            # les textes à regarder, hors du dessin du volet


class AK_OT_font_whole(bpy.types.Operator):
    "Refaire cette police, chaque lettre d'un seul tenant, et la donner à tous les textes du projet qui s'en servent"
    bl_idname = "nemo_kit.font_whole"
    bl_label = "Réparer les lettres trouées"
    bl_options = {"REGISTER", "UNDO"}
    name: StringProperty(options={"SKIP_SAVE", "HIDDEN"})

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def execute(self, context):
        o = context.object
        f = bpy.data.fonts.get(self.name) if self.name else o.data.font if o is not None and o.type == "FONT" else None
        if f is None:
            self.report({"INFO"}, "Sélectionner un calque texte")
            return {"CANCELLED"}
        neuve = E.refais(f)
        if neuve is None:
            self.report({"INFO"}, "Les lettres de cette police sont déjà d'un seul tenant")
            return {"CANCELLED"}
        n = P.remplace(f, neuve)
        self.report({"INFO"}, f"« {neuve.name} » : {n} calque{'s' if n > 1 else ''}")
        if T():
            T().redraw()
        return {"FINISHED"}


def _regarde():
    """Minuteur : lire la police ici, pas pendant le dessin du volet"""
    while _attend:
        n, mots = _attend.pop()
        f = bpy.data.fonts.get(n)
        if f is not None and E.coupee(f, mots):
            for w in bpy.context.window_manager.windows:
                for a in w.screen.areas:
                    a.tag_redraw()


def alerte(l, d):
    """d : le texte montré"""
    if d.font is None:
        return
    q = E.coupee(d.font, d.body, voir=False)
    if q is None and (d.font.name, d.body) not in _attend:
        _attend.append((d.font.name, d.body))
        if not bpy.app.timers.is_registered(_regarde):
            bpy.app.timers.register(_regarde, first_interval=.1)
    if q:
        r = l.row(align=True)
        r.alert = True
        r.label(text="Lettres trouées", icon="ERROR")
        r.operator("nemo_kit.font_whole", text="Réparer").name = d.font.name


@bpy.app.handlers.persistent
def _ferme(*_a):
    _attend.clear()
    E.oublie()


classes = (AK_OT_font_whole,)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.app.handlers.load_pre.append(_ferme)


def unregister():
    if bpy.app.timers.is_registered(_regarde):
        bpy.app.timers.unregister(_regarde)
    if _ferme in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(_ferme)
    _ferme()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
