"""Les touches de DaVinci Resolve (page Montage), au choix dans les préférences. Elles passent devant celles d'After, qui restent pour tout ce que Resolve n'utilise pas.
La touche qui sert s'arrête là : elle ne peut pas répondre deux fois. Hors d'une compo, en dessin 2D ou pendant la saisie d'un texte, elles laissent passer."""
import json
import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from . import apercu_lecture, touches_base, vue_main
from .machine import CMD
from .reperes import T, in_comp, in_timeline, voisine

N = "nemo_kit."
# (touche, modificateurs, commande, réglages, à lancer dans la timeline)
TOUCHES = [
    ("J", (), N + "navette", {"do": "BACK"}, 0), ("K", (), N + "navette", {"do": "STOP"}, 0), ("L", (), N + "navette", {"do": "PLAY"}, 0),
    ("LEFT_ARROW", (), N + "navette", {"do": "PREV"}, 0), ("RIGHT_ARROW", (), N + "navette", {"do": "NEXT"}, 0),
    ("LEFT_ARROW", ("shift",), N + "navette", {"do": "PREV_S"}, 0), ("RIGHT_ARROW", ("shift",), N + "navette", {"do": "NEXT_S"}, 0),
    ("UP_ARROW", (), N + "navette", {"do": "PREV_CUT"}, 0), ("DOWN_ARROW", (), N + "navette", {"do": "NEXT_CUT"}, 0),
    ("I", (), N + "work_area", {"side": "START"}, 1), ("O", (), N + "work_area", {"side": "END"}, 1), ("X", ("alt",), N + "work_area", {"side": "FULL"}, 1), ("X", (), N + "work_fit", {}, 1),
    ("B", (), N + "layer_split", {}, 1), ("B", (CMD,), N + "layer_split", {}, 1), ("BACK_SLASH", (CMD,), N + "layer_split", {}, 1),
    ("LEFT_BRACKET", ("shift",), N + "layer_edge", {"mode": "TRIM_IN"}, 1), ("RIGHT_BRACKET", ("shift",), N + "layer_edge", {"mode": "TRIM_OUT"}, 1),
    ("LEFT_BRACKET", (), N + "keys_jump", {"next": False}, 1), ("RIGHT_BRACKET", (), N + "keys_jump", {"next": True}, 1),
    ("A", (), N + "tool", {"tool": "SELECT"}, 0), ("M", (), N + "marker", {}, 1), ("N", (), N + "snap", {}, 0), ("D", (), N + "layers_do", {"do": "EYE"}, 0),
    ("Z", ("shift",), N + "navette", {"do": "FIT"}, 0), ("EQUAL", (CMD,), N + "tl_scroll", {"zoom": 1}, 1), ("MINUS", (CMD,), N + "tl_scroll", {"zoom": -1}, 1),
    ("R", (CMD,), N + "stretch", {}, 0)]
_sens = [0]


def coupes(context):
    """Les images où un calque commence, et celles qui suivent sa fin"""
    s, t, out = context.scene, T(), set()
    for o in t.layers(context):
        a, b = t.span_of(o, s)
        out |= {a, b + 1}
    return sorted(f for f in out | {s.frame_start, s.frame_end} if s.frame_start <= f <= s.frame_end)


def _joue_t_on(context):
    return apercu_lecture.en_lecture() or any(w.screen.is_animation_playing for w in context.window_manager.windows)


class AK_OT_navette(bpy.types.Operator):
    "Lire en arrière, arrêter, lire, avancer image par image ou de coupe en coupe, comme dans Resolve"
    bl_idname = "nemo_kit.navette"
    bl_label = "Navette"
    do: EnumProperty(items=[("BACK", "Lire en arrière", ""), ("STOP", "Arrêter", ""), ("PLAY", "Lire", ""), ("PREV", "Image d'avant", ""), ("NEXT", "Image d'après", ""), ("PREV_S", "Une seconde avant", ""), ("NEXT_S", "Une seconde après", ""),
                            ("PREV_CUT", "Coupe d'avant", ""), ("NEXT_CUT", "Coupe d'après", ""), ("FIT", "Tout voir", "")])

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and bool(T())

    def execute(self, context):
        s, d = context.scene, self.do
        if d == "FIT":
            if in_timeline(context):
                return bpy.ops.nemo_kit.tl_whole()
            vue = voisine(context, "VIEW_3D")
            if vue:
                with context.temp_override(**vue):
                    return bpy.ops.nemo_kit.comp_nav("INVOKE_DEFAULT", action="FIT")
            return {"CANCELLED"}
        joue, meme = _joue_t_on(context), _sens[0] == {"BACK": -1, "PLAY": 1}.get(d)
        if joue and d in {"BACK", "PLAY"} and meme:
            return {"FINISHED"}
        if joue:
            if apercu_lecture.en_lecture():
                apercu_lecture.arrete()
            else:
                bpy.ops.screen.animation_cancel(restore_frame=False)
        _sens[0] = {"BACK": -1, "PLAY": 1}.get(d, 0)
        if d == "PLAY":
            return apercu_lecture.joue(context)
        if d == "BACK":
            return bpy.ops.screen.animation_play(reverse=True)
        f, une = s.frame_current, max(1, round(s.render.fps / s.render.fps_base))
        if d.endswith("CUT"):
            L = [q for q in coupes(context) if (q > f if d == "NEXT_CUT" else q < f)]
            if L:
                s.frame_set(min(L) if d == "NEXT_CUT" else max(L))
        elif d != "STOP":
            s.frame_set(f + {"PREV": -1, "NEXT": 1, "PREV_S": -une, "NEXT_S": une}[d])
        return {"FINISHED"}


class AK_OT_resolve(bpy.types.Operator):
    "Touche de Resolve"
    bl_idname = "nemo_kit.resolve"
    bl_label = "Touche de Resolve"
    bl_options = {"INTERNAL"}
    op: StringProperty()
    args: StringProperty(default="{}")
    tl: BoolProperty()

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.mode == "OBJECT" and in_comp(context.scene) and not context.scene.ak_2d and vue_main.ours(context)

    def invoke(self, context, event):
        if self.op == N + "navette":                    # la zone sous la souris compte (tout voir), et la lecture n'a pas à s'annuler
            return bpy.ops.nemo_kit.navette("INVOKE_DEFAULT", **json.loads(self.args))
        vue = voisine(context, "VIEW_3D")
        if vue is None:
            return {"PASS_THROUGH"}
        a = {"op": self.op, "args": self.args, "tl": self.tl}

        def later():                                    # une fenêtre ouverte pendant l'appui se refermerait aussitôt
            with bpy.context.temp_override(**vue):
                bpy.ops.nemo_kit.key("EXEC_DEFAULT", True, **a)
        if self.op == N + "stretch":
            bpy.app.timers.register(later, first_interval=.01)
        else:
            later()
        return {"FINISHED"}


class AK_OT_clavier(bpy.types.Operator):
    "Choisir les raccourcis : ceux d'After Effects, de Resolve ou de Blender"
    bl_idname = "nemo_kit.clavier"
    bl_label = "Raccourcis"
    which: EnumProperty(items=[("AFTER", "After Effects", ""), ("RESOLVE", "DaVinci Resolve", ""), ("BLENDER", "Blender", "")])

    def execute(self, context):
        context.preferences.addons[__package__].preferences.clavier = self.which
        self.report({"INFO"}, "Raccourcis : " + {"AFTER": "After Effects", "RESOLVE": "DaVinci Resolve", "BLENDER": "Blender"}[self.which])
        return {"FINISHED"}


FIND = [(f"Raccourcis : {n}", "Keyboard Shortcuts, clavier, touches, preset", "nemo_kit.clavier", {"which": k}, 0) for k, n in (("AFTER", "After Effects"), ("RESOLVE", "DaVinci Resolve"), ("BLENDER", "Blender"))]


def put(kc, items):
    for name in ("Object Mode", "Markers", "Animation", "Frames"):       # la compo lit d'abord le premier, la timeline les autres
        km = kc.keymaps.new(name=name, space_type="EMPTY")
        for key, mods, op, args, tl in TOUCHES:
            touches_base.add(items, km, "nemo_kit.resolve", key, mods, {"op": op, "args": json.dumps(args), "tl": bool(tl)}, repeat=key.endswith("_ARROW"))


classes = (AK_OT_navette, AK_OT_resolve, AK_OT_clavier)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
