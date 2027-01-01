"""Copier le style d'un texte et le donner à d'autres : police, taille, espacements, couleur, contour. Les mots, l'alignement et l'animation de chacun restent"""
import bpy
from bpy.props import EnumProperty
from . import axes, fx, hors_saisie, lettres, teintes
from .police_variable import Refus
from .reperes import T, in_comp

MESURES = ("size", "space_character", "space_word", "space_line", "shear")
_garde = {}                                             # le style copié ; il sert d'une compo à l'autre


def contour(o):
    return next((i for i, k, on in fx.stack(o) if k == "stroke" and on), None)


def lit(o):
    d, i = o.data, contour(o)
    trait = {q[0]: (tuple(v) if hasattr(v, "__len__") else v) for q in fx.FX["stroke"][3] if (v := o.get(fx.prop(i, q[0]))) is not None} if i else None
    return {"police": (d.font.name, d.font.filepath) if d.font else None, "mesures": {k: getattr(d, k) for k in MESURES},
            "axes": {t: o.get(axes.TETE + t) for t in axes.choix(o)}, "couleur": teintes.get(o, "fond"), "trait": trait}


def _police(q):
    f = bpy.data.fonts.get(q[0]) if q else None
    if f is None and q and q[1] != "<builtin>":
        try:
            f = bpy.data.fonts.load(q[1], check_existing=True)
        except RuntimeError:                            # copié dans un autre projet, et le fichier n'est pas là
            return None
    return f


def donne(context, o, S):
    """Le style S au texte o → faux si sa police est introuvable"""
    f = _police(S["police"])
    if o.data.users > 1:
        o.data = o.data.copy()
    d = o.data
    if lettres.on(o):                                   # des lettres habillées une à une prennent toutes le nouveau style
        lettres.replace(o, [], [0] * len(d.body))
    if f:
        d.font = f
    for k, v in S["mesures"].items():
        setattr(d, k, v)
    try:
        axes.regle(o, list(S["axes"]) if f else [])
        for t, v in S["axes"].items():
            if f and v is not None:
                o[axes.TETE + t] = v
    except Refus:
        axes.regle(o, [])
    if S["couleur"]:
        teintes.put(o, "fond", S["couleur"])
    i = contour(o)
    if S["trait"] is None:
        fx.save(o, [q for q in fx.stack(o) if q[0] != i])
    else:
        i = i or fx.add(context, o, "stroke")
        for q in fx.FX["stroke"][3] if i else ():
            if q[0] in S["trait"]:
                fx.set_param(o, i, q, S["trait"][q[0]])
    fx.rebuild(o)
    return f is not None


@hors_saisie.finit()
class AK_OT_texte_style(bpy.types.Operator):
    "Copier le style d'un texte, ou le donner aux textes choisis : police, taille, espacements, couleur et contour. Leurs mots et leur animation restent"
    bl_idname = "nemo_kit.texte_style"
    bl_label = "Style de texte"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("COPY", "Copier le style du texte", ""), ("PASTE", "Coller le style du texte", "")], options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return bool(T()) and hors_saisie.libre(context) and in_comp(context.scene) and any(o.type == "FONT" for o in context.selected_objects)

    def execute(self, context):
        L = [o for o in context.selected_objects if o.type == "FONT" and o.library is None and not o.hide_select]
        if not L:
            self.report({"WARNING"}, "Ce calque est verrouillé")
            return {"CANCELLED"}
        if self.do == "COPY":
            _garde.clear()
            _garde.update(lit(context.object if context.object in L else L[0]))
            self.report({"INFO"}, "Style copié")
            return {"FINISHED"}
        if not _garde:
            self.report({"WARNING"}, "Copier d'abord le style d'un texte")
            return {"CANCELLED"}
        if not all([donne(context, o, _garde) for o in L]):
            self.report({"WARNING"}, "La police copiée n'est pas dans ce projet : le reste du style est posé")
        T().redraw()
        return {"FINISHED"}


def in_menu(l):
    l.operator("nemo_kit.texte_style", text="Copier le style du texte").do = "COPY"
    l.operator("nemo_kit.texte_style", text="Coller le style du texte").do = "PASTE"


FIND = [("Copier le style du texte", "Copy text formatting, copier la mise en forme, police, format", "nemo_kit.texte_style", {"do": "COPY"}, 0),
        ("Coller le style du texte", "Paste text formatting only, coller la mise en forme seule", "nemo_kit.texte_style", {"do": "PASTE"}, 0)]


def register():
    bpy.utils.register_class(AK_OT_texte_style)


def unregister():
    _garde.clear()
    bpy.utils.unregister_class(AK_OT_texte_style)
