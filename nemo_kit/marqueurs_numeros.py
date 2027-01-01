"""Marqueurs numérotés, comme dans After : Maj + un chiffre en pose un à la tête de lecture, le chiffre seul y retourne.
Dans la vue, 1, 2 et 3 restent les outils de caméra ; la souris sur la timeline, ils vont au marqueur s'il existe.
Sur un clavier français, la touche du 4 écrit « ' » : tant qu'il n'y a pas de marqueur 4, elle garde son raccourci (zones de sécurité)."""
import bpy
from bpy.props import EnumProperty, IntProperty
from . import tete_butee, marques, petites_touches, touches_base
from .units import T, comp_view, in_timeline

KEYS = "ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE"
CAMERA = "ONE", "TWO", "THREE"


def put(scene, n):
    """Pose le marqueur n à la tête de lecture. S'il existe déjà, il s'y déplace"""
    M = scene.timeline_markers
    marques.sweep(scene)
    m = M.get(str(n)) or M.new(str(n), frame=scene.frame_current)
    m.frame = scene.frame_current
    for q in M:
        q.select = q == m
    return m


class AK_OT_marker_n(bpy.types.Operator):
    "Marqueur numéroté : Maj + un chiffre le pose à la tête de lecture, le chiffre seul y retourne"
    bl_idname, bl_label, bl_options = "nemo_kit.marker_n", "Marqueur numéroté", {"REGISTER", "UNDO"}
    n: IntProperty(min=0, max=9)
    do: EnumProperty(items=[("GO", "Y aller", ""), ("SET", "Poser", "")])

    def invoke(self, context, event):
        if not (comp_view(context) or in_timeline(context)):
            return {"PASS_THROUGH"}
        prise = KEYS[self.n] in CAMERA or event.unicode in petites_touches.SIGNS
        if self.do == "GO" and prise and str(self.n) not in context.scene.timeline_markers:
            return {"PASS_THROUGH"}                     # pas de marqueur 1 : la touche reste celle de la caméra, ou du signe qu'elle écrit
        return self.execute(context)

    def execute(self, context):
        sc = context.scene
        if self.do == "SET":
            put(sc, self.n)
        else:
            m = sc.timeline_markers.get(str(self.n))
            if m is None:
                self.report({"INFO"}, f"Pas de marqueur {self.n} : Maj + {self.n} le pose")
                return {"CANCELLED"}
            sc.frame_set(tete_butee.tient(sc, m.frame))
        T().redraw()
        return {"FINISHED"}


def keys(items, views, lines):
    """Inscrit les touches : views, les jeux de la vue ; lines, ceux de la timeline"""
    for L, view in ((views, True), (lines, False)):
        for km in L:
            for n, k in enumerate(KEYS):
                touches_base.add(items, km, "nemo_kit.marker_n", k, ("shift",), {"n": n, "do": "SET"})
                if not (view and k in CAMERA):
                    touches_base.add(items, km, "nemo_kit.marker_n", k, (), {"n": n, "do": "GO"})


def register():
    bpy.utils.register_class(AK_OT_marker_n)


def unregister():
    bpy.utils.unregister_class(AK_OT_marker_n)
