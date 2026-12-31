"""Panneau Aligner : six alignements, six distributions, sur la sélection ou sur la composition, comme dans After."""
import bpy
from bpy.props import EnumProperty
from mathutils import Vector
from . import cadres, dossier
from .comp import size_units
from .reperes import T

SIDES = (("L", "À gauche"), ("CX", "Au centre horizontal"), ("R", "À droite"), ("T", "En haut"), ("CY", "Au centre vertical"), ("B", "En bas"))
SPREAD = (("T", "Distribuer les bords supérieurs"), ("CY", "Distribuer les centres verticaux"), ("B", "Distribuer les bords inférieurs"),
          ("L", "Distribuer les bords gauches"), ("CX", "Distribuer les centres horizontaux"), ("R", "Distribuer les bords droits"))


def bounds(o):
    """Cadre du calque dans la compo, rotation et échelle comprises : x mini, x maxi, y mini, y maxi"""
    pts = [o.matrix_world @ c for c in cadres.box(o)] if o.type != "EMPTY" or dossier.is_ctl(o) else [o.matrix_world.translation]
    return min(p.x for p in pts), max(p.x for p in pts), min(p.y for p in pts), max(p.y for p in pts)


def edge(side, b):
    return {"L": b[0], "R": b[1], "CX": (b[0] + b[1]) / 2, "B": b[2], "T": b[3], "CY": (b[2] + b[3]) / 2}[side]


def layers(context):
    """Calques à bouger, les parents d'abord. Ce qui est dans un dossier choisi suit son dossier"""
    from .dossiers_lus import flat, tree
    S = [o for o in context.selected_objects if o.type != "CAMERA" and (dossier.is_ctl(o) or not dossier.inner(o))]
    if any(dossier.is_ctl(o) for o in S):
        home, dirs = dossier.homes(context.scene), {dossier.folder(o) for o in S if dossier.is_ctl(o)}
        S = [o for o in S if not any(c in dirs and dossier.ctl(c) != o for c in home.get(o, ()))]

    def depth(o):
        n = 0
        while o.parent:
            o, n = o.parent, n + 1
        return n
    return sorted(S, key=depth)


def slide(context, o, d):
    """Déplace le calque de d, mesuré dans la compo. Une clé seulement si la position en a déjà"""
    if abs(d.x) + abs(d.y) < 1e-7:
        return
    if o.parent:
        d = (o.parent.matrix_world @ o.matrix_parent_inverse).to_3x3().inverted_safe() @ d
    o.location += d
    if T():
        T().key_if_animated(context, o, "location", None)
    context.view_layer.update()


def move(context, side, want):
    """want : calque → place voulue pour ce bord"""
    for o, v in want.items():                           # le cadre se relit à chaque fois : un parent vient peut-être d'emmener ce calque
        d = v - edge(side, bounds(o))
        slide(context, o, Vector((d, 0, 0)) if side in {"L", "CX", "R"} else Vector((0, d, 0)))


class _Op:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and bool(context.selected_objects)


class AK_OT_align(_Op, bpy.types.Operator):
    "Aligner les calques choisis"
    bl_idname = "nemo_kit.align"
    bl_label = "Aligner"
    side: EnumProperty(items=[(k, n, "") for k, n in SIDES])

    @classmethod
    def description(cls, context, p):
        n = p.bl_rna.properties["side"].enum_items[p.side].name
        return n + (" de la sélection" if context.window_manager.ak_align == "SEL" else " de la compo")

    def execute(self, context):
        S = layers(context)
        if not S:
            return {"CANCELLED"}
        if context.window_manager.ak_align == "SEL" and len(S) > 1:
            B = [bounds(o) for o in S]
            whole = min(b[0] for b in B), max(b[1] for b in B), min(b[2] for b in B), max(b[3] for b in B)
        else:                                           # un seul calque : sur la compo, comme After
            w, h = size_units(context.scene)
            whole = -w / 2, w / 2, -h / 2, h / 2
        move(context, self.side, dict.fromkeys(S, edge(self.side, whole)))
        return {"FINISHED"}


class AK_OT_distribute(_Op, bpy.types.Operator):
    "Espacer régulièrement les calques choisis, entre les deux plus éloignés. Il en faut au moins trois"
    bl_idname = "nemo_kit.distribute"
    bl_label = "Distribuer"
    side: EnumProperty(items=[(k, n, "") for k, n in SPREAD])

    @classmethod
    def description(cls, _context, p):
        return p.bl_rna.properties["side"].enum_items[p.side].name + ". Les deux calques les plus éloignés ne bougent pas"

    def execute(self, context):
        S = layers(context)
        if len(S) < 3:
            self.report({"WARNING"}, "Choisir au moins trois calques à distribuer")
            return {"CANCELLED"}
        at = {o: edge(self.side, bounds(o)) for o in S}
        L = sorted(S, key=at.get)
        a, step = at[L[0]], (at[L[-1]] - at[L[0]]) / (len(L) - 1)
        rank = {o: i for i, o in enumerate(L)}
        move(context, self.side, {o: a + step * rank[o] for o in S})
        return {"FINISHED"}


def draw(l, context):
    from .tools import icon
    r = l.split(factor=.58)
    r.label(text="Aligner les calques sur")
    r.prop(context.window_manager, "ak_align", text="")
    r = l.row(align=True)
    r.scale_y = 1.2
    for k, _n in SIDES:
        r.operator("nemo_kit.align", text="", icon_value=icon("al_" + k.lower())).side = k
    l.label(text="Distribuer les calques")
    r = l.row(align=True)
    r.scale_y = 1.2
    r.enabled = len(context.selected_objects) > 2
    for k, _n in SPREAD:
        r.operator("nemo_kit.distribute", text="", icon_value=icon("di_" + k.lower())).side = k


classes = (AK_OT_align, AK_OT_distribute)


def register():
    bpy.types.WindowManager.ak_align = EnumProperty(name="Aligner les calques sur", default="COMP", items=[
        ("SEL", "Sélection", "Sur le cadre qui entoure les calques choisis"), ("COMP", "Composition", "Sur les bords et le centre de la compo")])
    for c in classes:
        bpy.utils.register_class(c)
    from . import tools
    for f in ["al_" + k.lower() for k, _n in SIDES] + ["di_" + k.lower() for k, _n in SPREAD]:      # chargées tout de suite : volet déjà ouvert au démarrage, elles peuvent rester vides (ticket 16)
        tools.load(f)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.ak_align
