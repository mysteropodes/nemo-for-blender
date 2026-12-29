"""Maillage d'une image dans le volet Shapper : le contour, les points à l'intérieur, l'élargissement, les poids"""
import bpy
from bpy.props import FloatProperty, IntProperty, PointerProperty, StringProperty
from . import maille_butee_ui, maille_calque as mc, maille_outil


def _tranquille(o, f):
    """Refait le maillage hors du mode Édition, qui garde ses points pour lui, puis y revient"""
    if mc.PLAN not in o:
        return
    inside = o.mode == "EDIT" and bpy.context.object == o
    if inside:
        bpy.ops.object.mode_set(mode="OBJECT")
    f(o)
    if inside:
        bpy.ops.object.mode_set(mode="EDIT")


def _again(self, _context):
    _tranquille(self.id_data, mc.rebuild)


def _wide(self, _context):
    _tranquille(self.id_data, lambda o: mc.widen(o, self.large))


def _weights(self, _context):
    _tranquille(self.id_data, lambda o: mc.weigh(o, self.souple))


_part = lambda name, tip, d=.5, f=_again, **k: FloatProperty(name=name, description=tip, default=d, min=0, max=k.pop("max", 1), subtype="FACTOR", update=f)


class Maille(bpy.types.PropertyGroup):
    detail: _part("Détail", "Combien de points sur le contour. Changer un réglage du contour refait le maillage : les retouches à la main sont perdues")
    creux: _part("Creux", "Suivre les creux de la silhouette, ou l'envelopper simplement")
    regulier: _part("Régularité", "Points espacés pareil, ou serrés dans les courbes")
    seuil: _part("Seuil de transparence", "À partir de quelle opacité l'image compte comme pleine")
    marge: _part("Marge", "Écarter le contour du bord de l'image", 0.0)
    dedans: IntProperty(name="Points à l'intérieur", description="Combien de fois remplir : plus il y a de points, plus l'image plie en douceur", default=2, min=0, max=4, update=_again)
    large: _part("Élargir", "Agrandir le maillage autour du dessin, sans toucher à l'image", 0.0, _wide)
    souple: _part("Souplesse aux articulations", "Un pli net, ou étalé autour de l'articulation", .55, _weights)


class AK_OT_maille(bpy.types.Operator):
    "Maillage de l'image"
    bl_idname = "nemo_kit.maille"
    bl_label = "Maillage"
    bl_options = {"REGISTER", "UNDO"}
    do: StringProperty()
    TIPS = {"TRACE": "Découper l'image en triangles qui suivent son contour, pour la plier avec des os", "UNDO": "Rendre l'image d'origine : le maillage et les os sont enlevés",
            "WIRE": "Montrer ou cacher les triangles", "EDIT": "Déplacer, ajouter ou retirer des points à la main. Tab pour revenir"}

    @classmethod
    def description(cls, context, p):
        return cls.TIPS.get(p.do, "")

    def execute(self, context):
        o = maille_outil.layer(context)
        if o is None:
            self.report({"WARNING"}, "Choisir une image avec de la transparence")
            return {"CANCELLED"}
        if self.do == "TRACE":
            said = mc.rebuild(o)
            if said:
                self.report({"WARNING"}, said)
                return {"CANCELLED"}
        elif self.do == "UNDO":
            o.show_wire = False
            mc.undo(o)
            maille_outil.state.update(start=None, next=False)
        elif self.do == "WIRE":
            o.show_wire = not o.show_wire
        elif self.do == "EDIT":
            for x in context.selected_objects:
                x.select_set(x == o)
            context.view_layer.objects.active = o
            o.select_set(True)
            bpy.ops.object.mode_set(mode="EDIT")
        return {"FINISHED"}


def draw(lay, context):
    """La partie du volet Shapper qui parle d'os"""
    o = maille_outil.layer(context)
    if o is None:
        c = lay.column()
        c.enabled = False
        c.label(text="Choisir une image avec de la")
        c.label(text="transparence : un PNG, un calque PSD")
        return
    q, do = o.ak_maille, lambda l, k, t, i="NONE", **m: setattr(l.operator("nemo_kit.maille", text=t, icon=i, **m), "do", k)
    rig = lambda l, k, t, i="NONE": setattr(l.operator("nemo_kit.rig_do", text=t, icon=i), "do", k)
    x, done = mc.armature(o), mc.PLAN in o
    c = lay.column(align=True)
    c.label(text=o.name, translate=False)
    if not done:
        do(c, "TRACE", "Découper l'image", "MOD_TRIANGULATE")
        c.label(text="Ou cliquer sur l'image pour poser un os")
        return
    r = c.row(align=True)
    rig(r, "CHAIN", "Nouvelle chaîne", "ADD")
    if x:
        rig(r, "DROP", "Supprimer l'os")
        r = c.row(align=True)
        rig(r, "REST", "Pose de repos")
        rig(r, "KEYS", "Clé partout")
        c = lay.column(align=True)
        c.prop(q, "souple", slider=True)
        maille_butee_ui.volet(lay, context)
    lay.separator()
    c = lay.column(align=True)
    c.label(text=f"Maillage, {len(o.data.vertices)} points")
    for n in ("detail", "creux", "regulier", "seuil", "marge"):
        c.prop(q, n, slider=True)
    c.prop(q, "dedans")
    c.prop(q, "large", slider=True)
    r = lay.row(align=True)
    do(r, "WIRE", "Voir", "MOD_WIREFRAME", depress=o.show_wire)
    do(r, "EDIT", "Retoucher")
    do(r, "UNDO", "Enlever")


def register():
    for c in (Maille, AK_OT_maille):
        bpy.utils.register_class(c)
    bpy.types.Object.ak_maille = PointerProperty(type=Maille)


def unregister():
    del bpy.types.Object.ak_maille
    for c in (AK_OT_maille, Maille):
        bpy.utils.unregister_class(c)
