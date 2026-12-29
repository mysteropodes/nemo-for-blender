"""Point d'ancrage : la grille de neuf points du panneau Propriétés, et « Réinitialiser » le groupe Transformer, comme dans After."""
import bpy
from bpy.props import EnumProperty, FloatProperty
from . import anchor, ancre, au_calme, dossier, expr_notes, reperes, tous_ensemble, units, valeurs
from .anchor import move
from .pivot_place import _home, able, bare, shift, spot
from .reperes import OPA, T

SPOTS = ("TL", "TC", "TR", "ML", "MC", "MR", "BL", "BC", "BR")
NAMES = ("En haut à gauche", "En haut au centre", "En haut à droite", "Au milieu à gauche", "Au centre", "Au milieu à droite", "En bas à gauche", "En bas au centre", "En bas à droite")


def nearest(o):
    """Le point de la grille où se trouve l'ancrage, s'il y en a un"""
    B = bare(o)                                         # pour un texte, le transformer en maillage : une fois suffit
    tl, br, a = spot(o, "TL", B), spot(o, "BR", B), ancre.point(o)
    e = max(.004, .004 * max(br.x - tl.x, tl.y - br.y))
    return next((k for k in SPOTS if (p := spot(o, k, B) - a) is not None and abs(p.x) < e and abs(p.y) < e), None) if br.x - tl.x > 1e-4 or tl.y - br.y > 1e-4 else None


class AK_OT_anchor(bpy.types.Operator):
    "Placer le point d'ancrage ici, sans bouger le calque"
    bl_idname = "nemo_kit.anchor"
    bl_label = "Point d'ancrage"
    bl_options = {"REGISTER", "UNDO"}
    spot: EnumProperty(items=[(k, n, "") for k, n in zip(SPOTS, NAMES)], default="MC")

    @classmethod
    def description(cls, context, q):
        return f"Point d'ancrage : {NAMES[SPOTS.index(q.spot)].lower()}. Le calque ne bouge pas"

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and any(able(o) for o in context.selected_objects)

    def execute(self, context):
        for o in [o for o in context.selected_objects if able(o)]:
            move(o, spot(o, self.spot))
        context.view_layer.update()
        return {"FINISHED"}


class AK_OT_reset_transform(bpy.types.Operator):
    "Remettre tout le groupe Transformer à zéro : ancrage, position, échelle, rotation et opacité. Une propriété animée reçoit une clé, une expression reste"
    bl_idname = "nemo_kit.reset_transform"
    bl_label = "Réinitialiser"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(context.selected_objects)

    def execute(self, context):
        s = context.scene
        for o in context.selected_objects:
            home = _home(o)
            if able(o) and context.mode == "OBJECT":
                p = home if home is not None else spot(o, "MC")
                if ancre.on(o):
                    anchor.reset(o)
                elif dossier.is_ctl(o):
                    move(o, p)
                else:
                    shift(o, p)
            free, o.ak_scale_free = o.ak_scale_free, True
            for n, (path, i, _l) in units.FIELDS.items():
                if i not in reperes.comps(o, path) or expr_notes.on(o, path) or path == "location" and dossier.is_ctl(o):
                    continue
                v = 1.0 if path == "scale" else 0.0
                if o.type == "CAMERA" and n == "ak_z":
                    continue
                setattr(o, n, valeurs.to_ae(o, path, i, v))
            o.ak_scale_free = free
            if not expr_notes.on(o, OPA) and "ak_opacite" in o.keys():
                o.ak_opacity = 100
            if not any(T().curves_for(o, "location", None)):
                o.delta_location.x = o.delta_location.y = 0
        s.frame_set(s.frame_current)
        return {"FINISHED"}


def grid(l, context, o):
    """Neuf points, celui de l'ancrage allumé"""
    from .tools import icon
    on = au_calme.montre(("grille", o.session_uid), lambda: nearest(o))
    c = l.column(align=True)
    c.scale_x = 1.05
    c.scale_y = 1.06
    for i in (0, 3, 6):
        r = c.row(align=True)
        for k in SPOTS[i:i + 3]:
            r.operator("nemo_kit.anchor", text="", icon_value=icon("a_on" if k == on else "a_mid" if k == "MC" else "a_dot"), emboss=False).spot = k


def draw(l, context, o):
    s = l.row(align=True).split(factor=.4, align=True)      # même grille que les lignes du dessous (panes.line)
    a = s.row()
    a.alignment = "LEFT"
    b = a.box()
    b.scale_x = b.scale_y = .8
    grid(b, context, o)
    r = s.row(align=True)
    c = r.column(align=True)
    c.label(text="Point d'ancrage")
    c.prop(o, tous_ensemble.twin(o, "ak_ax"), text="X")
    c.prop(o, tous_ensemble.twin(o, "ak_ay"), text="Y")
    if reperes.is_3d(o):
        c.prop(o, tous_ensemble.twin(o, "ak_az"), text="Z")
    r.separator(factor=.4)
    on = ancre.on(o) and bool(T().curves_for(o, ancre.PATH))
    r.operator("nemo_kit.stopwatch", text="", icon="PREVIEW_RANGE", emboss=on, depress=on).path = ancre.PATH


_classes = (AK_OT_anchor, AK_OT_reset_transform)


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    for n, i in (("ak_ax", 0), ("ak_ay", 1), ("ak_az", 2)):
        g, s = anchor.field(i)
        setattr(bpy.types.Object, n, FloatProperty(name="Ancrage " + "XYZ"[i], description="Compté depuis le coin haut gauche du calque, en pixels. Le changer ici déplace le calque ; la grille, elle, le laisse en place", get=g, set=s, precision=1, step=100, options={"SKIP_SAVE"}))


def unregister():
    del bpy.types.Object.ak_ax, bpy.types.Object.ak_ay, bpy.types.Object.ak_az
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
