"""Les raccourcis d'After : une option du kit, et les petites commandes qui n'existaient qu'au clavier."""
import json
import time
import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from . import ancre, apercu_lecture, caches, fx_pile, masques, panes, pivot_place, trace
from .machine import APPLE, CMD
from .reperes import T, comp_view, in_comp, in_timeline, voisine

ALL = (CMD, "alt", "shift")
CAM = [("nemo_kit.tool", k, (), {"tool": t}) for k, t in (("ONE", "ORBIT"), ("TWO", "PAN"), ("THREE", "DOLLY"))]
# partout : compo et timeline
# sur Mac, Cmd+M réduit la fenêtre : la file de rendu y garde Ctrl+Cmd+M, comme dans After
KEYS = [*[("nemo_kit.queue", "M", m, {"do": "ADD"}) for m in (("ctrl",), ("ctrl", "alt")) if CMD == "ctrl"], ("nemo_kit.queue", "ZERO", (CMD, "alt"), {"do": "SHOW"}),
        ("nemo_kit.replace", "SLASH", (CMD, "alt"), {}), ("nemo_kit.arrange", "H", ALL, {"action": "FITW"}), ("nemo_kit.arrange", "G", ALL, {"action": "FITH"}),
        ("nemo_kit.fx_last", "E", ALL, {}), ("nemo_kit.find", "RET", (CMD,), {}), ("object.select_all", "F2", (), {"action": "DESELECT"}),
        ("nemo_kit.viewer", "QUOTE", (), {"do": "guide", "value": "safe"}), ("nemo_kit.viewer", "QUOTE", (CMD,), {"do": "guide", "value": "grid"}), ("nemo_kit.viewer", "QUOTE", ("alt",), {"do": "guide", "value": "thirds"}),
        ("nemo_kit.viewer", "H", (CMD, "shift"), {"do": "paths"}), ("nemo_kit.rulers", "SEMI_COLON", ALL, {"do": "LOCK"}), ("nemo_kit.go_time", "J", ("alt", "shift"), {}),
        ("nemo_kit.mode_step", "EQUAL", ("shift",), {"d": 1}), ("nemo_kit.mode_step", "MINUS", ("shift",), {"d": -1}), ("nemo_kit.quick_expr", "EQUAL", ("alt", "shift"), {}), ("nemo_kit.layers_do", "L", (CMD,), {"do": "LOCK"}), ("nemo_kit.layers_do", "L", (CMD, "shift"), {"do": "UNLOCK"}), ("nemo_kit.layers_do", "V", ALL, {"do": "EYE"}),
        *[("nemo_kit.pane_key", k, (CMD,), {"name": n}) for k, n in (("ZERO", "Projet"), ("FIVE", "Effets"), ("SIX", "Texte"))],
        *[("nemo_kit.turn", k, m, {"d": d, "grow": g, "big": b}) for w, d in (("PLUS", 1), ("MINUS", -1)) for k in ("NUMPAD_" + w,)
          for m, g, b in (((), False, False), (("shift",), False, True), ((CMD,), True, False), ((CMD, "shift"), True, True), (("alt",), True, False), (("alt", "shift"), True, True))],
        *[("nemo_kit.number", f"NUMPAD_{i}", (), {"n": i}) for i in range(10)]]
# à lancer dans la timeline
TL = [*[("nemo_kit.reveal_more", k, (), {"k": k}) for k in "UEMAF"], ("nemo_kit.reveal_more", "A", ("shift",), {"k": "A", "add": True}), ("nemo_kit.scroll_to", "X", (), {"time": False}), ("nemo_kit.scroll_to", "D", (), {"time": True}),
      *[("nemo_kit.layer_order", k + "_ARROW", (CMD, "alt") + m, {"direction": d}) for k, m, d in (("UP", (), "UP"), ("DOWN", (), "DOWN"), ("UP", ("shift",), "TOP"), ("DOWN", ("shift",), "BOTTOM"))],
      # sur un clavier AZERTY, Blender ne reçoit pas les touches des crochets : I et O les remplacent
      *[("nemo_kit.layer_edge", k, (m,), {"mode": ("MOVE_" if m == "shift" else "TRIM_") + d}) for k, d in (("I", "IN"), ("O", "OUT")) for m in ("shift", "alt")]]
if APPLE:
    TL.append(("nemo_kit.marker", "EIGHT", ("ctrl",), {}))      # clavier sans pavé numérique


def prefs():
    a = bpy.context.preferences.addons.get(__package__)
    return a.preferences if a else None


def wanted():
    p = prefs()
    return p is None or p.after_keys


# ---------------------------------------------------------------- afficher des propriétés
def value(o, p):
    try:
        v = o.path_resolve(p)
    except ValueError:
        return None
    return tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v


def start(o, p):
    """Valeur de départ d'une propriété, None si elle n'en a pas"""
    if p == "scale":
        return (1.0, 1.0, 1.0)
    if p == ancre.PATH:
        return tuple(o[ancre.HOME]) if ancre.on(o) else None
    if p in ("location", T().rotation_of(o)):
        return (1.0, 0.0, 0.0, 0.0) if "quaternion" in p else (0.0, 0.0, 0.0)
    if p == T().OPACITY:
        return 100.0
    for i, kind, _on in fx_pile.stack(o):
        for q in fx_pile.params(kind, o, i):
            if fx_pile.path(i, q[0]) == p:
                return tuple(q[3]) if hasattr(q[3], "__len__") and not isinstance(q[3], str) else q[3]
    return None


def same(a, b):
    if a is None or b is None:
        return True
    if hasattr(a, "__len__") and hasattr(b, "__len__"):
        return all(abs(x - y) < 1e-4 for x, y in zip(a, b))
    return isinstance(a, str) or isinstance(b, str) or abs(a - b) < 1e-4


def changed(o):
    """Ce qui a des clés, une expression, ou une valeur modifiée"""
    from . import expr_notes
    P = set(T().animated(o)) | set(expr_notes.recs(o))
    for p in T().base_props(o) + fx_pile.paths(o):
        v = value(o, p)
        if p == "location" and v:
            v = (*v[:2], 0.0 if not o.get("ak_3d") else v[2])       # la profondeur des calques 2D n'est que leur ordre
        if not same(v, start(o, p)):
            P.add(p)
    return P


def masks(o, names):
    if caches.DRAWN in o:
        return [p for k, p in masques.paths(o) if k in names]
    return [fx_pile.path(i, q[0]) for i, kind, _on in fx_pile.stack(o) if kind == "mask" for q in fx_pile.params(kind, o, i) if q[0] in names]


class AK_OT_reveal_more(bpy.types.Operator):
    "U : propriétés animées, deux fois : modifiées. E : effets, deux fois : expressions. M : tracé, deux fois : masque. F : contour progressif. A : point d'ancrage, Maj+A l'ajoute"
    bl_idname, bl_label = "nemo_kit.reveal_more", "Afficher des propriétés"
    k: StringProperty()
    twice: BoolProperty(options={"SKIP_SAVE"})
    add: BoolProperty(options={"SKIP_SAVE"})
    last = ["", 0.0]

    def execute(self, context):
        t, now, last = T(), time.monotonic(), AK_OT_reveal_more.last
        if not t or not (in_timeline(context) and in_comp(context.scene)):
            return {"PASS_THROUGH"}
        twice = self.twice or last[0] == self.k and now - last[1] < .4
        last[:] = ["" if twice else self.k, now]
        if self.k == "A" and not self.add:
            twice = False
        if not twice and self.k == "U":
            return bpy.ops.nemo_kit.reveal(prop="U")
        if not twice and self.k in "EM":
            return bpy.ops.nemo_kit.reveal_fx() if self.k == "E" else bpy.ops.nemo_kit.trace()
        if self.k == "E":
            return bpy.ops.nemo_kit.expr(do="REVEAL")
        find = {"U": changed, "A": lambda o: [ancre.PATH] if pivot_place.able(o) else [], "F": lambda o: masks(o, ("doux",)), "M": lambda o: masks(o, ("doux", "ext", "opacite", "inverse")) + ([trace.PATH] if "ak_trace" in o else [])}[self.k]
        L = [(o, set(find(o)) & set(masques.lines(o)) if caches.DRAWN in o else set(find(o))) for o in caches.family(t.picked_layers(context) or t.layers(context))]
        if not any(P for _o, P in L):
            self.report({"INFO"}, "Rien de modifié" if self.k == "U" else "Pas de point d'ancrage sur ce calque" if self.k == "A" else "Pas de masque sur ce calque")
            return {"CANCELLED"}
        shut = not twice and all(set(t.shown(o)) == P for o, P in L)
        for o, P in L:
            was = set(t.shown(o))
            t.show(o, (was - P if P <= was else was | P) if self.add else () if shut else P)
        t.redraw()
        return {"FINISHED"}


class AK_OT_scroll_to(bpy.types.Operator):
    "X : amener le calque choisi en haut de la timeline. D : amener la tête de lecture au milieu"
    bl_idname, bl_label = "nemo_kit.scroll_to", "Faire défiler jusqu'ici"
    time: BoolProperty()

    @classmethod
    def poll(cls, context):
        return bool(T())

    def execute(self, context):
        t, s = T(), context.scene
        if not in_timeline(context):
            return {"PASS_THROUGH"}
        win = next((r for r in context.area.regions if r.type == "WINDOW"), None)
        if self.time:
            x = win.view2d.view_to_region(s.frame_current, 0, clip=False)[0]
            with context.temp_override(region=win):
                bpy.ops.view2d.pan("EXEC_REGION_WIN", deltax=int(x - win.width / 2), deltay=0)
            return {"FINISHED"}
        side = next((r for r in context.area.regions if r.type == "CHANNELS"), win)
        rows = t.rows(context, side)[0]
        row = next((r for r in rows if r[1] == context.object), None)
        if row is None or not rows:
            return {"CANCELLED"}
        t.scroll(context, side, s.ak_defile + max(r[3] for r in rows) - row[3])
        t.redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- calques
class AK_OT_number(bpy.types.Operator):
    "Taper le numéro d'un calque au pavé numérique pour le choisir. 0 seul : aperçu"
    bl_idname, bl_label = "nemo_kit.number", "Choisir un calque par son numéro"
    n: IntProperty()
    typed = ["", 0.0]

    def execute(self, context):
        t, now, typed = T(), time.monotonic(), AK_OT_number.typed
        if not (comp_view(context) or in_timeline(context)):
            return {"PASS_THROUGH"}
        so_far = typed[0] if now - typed[1] < .8 else ""
        if not so_far and self.n == 0:
            return apercu_lecture.joue(context) and {"FINISHED"}
        L = t.layers(context)
        num = so_far + str(self.n)
        if not 0 < int(num) <= len(L):
            num = str(self.n)
        typed[:] = [num, now]
        if 0 < int(num) <= len(L):
            t.pick(context, [L[int(num) - 1]])
            t.redraw()
        return {"FINISHED"}


class AK_OT_turn(bpy.types.Operator):
    "Pavé numérique + et - : tourner d'un degré. Avec Cmd ou Alt : agrandir d'un pour cent. Maj : par dix"
    bl_idname, bl_label = "nemo_kit.turn", "Tourner ou agrandir au clavier"
    bl_options = {"REGISTER", "UNDO"}
    d: IntProperty(default=1)
    grow: BoolProperty()
    big: BoolProperty()

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and bool(context.selected_objects)

    def execute(self, context):
        if not (comp_view(context) or in_timeline(context)):
            return {"PASS_THROUGH"}
        n = self.d * (10 if self.big else 1)
        for o in context.selected_objects:
            if self.grow:
                o.scale = [v + (n / 100 if v >= 0 else -n / 100) for v in o.scale]
            else:
                o.rotation_euler.z -= n * 3.141592653589793 / 180
            T().key_if_animated(context, o, "scale" if self.grow else "rotation_euler", None)
        return {"FINISHED"}


class AK_OT_layers_do(bpy.types.Operator):
    "Verrouiller, déverrouiller ou masquer les calques"
    bl_idname, bl_label = "nemo_kit.layers_do", "Verrou et œil des calques"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("LOCK", "Verrouiller les calques", ""), ("UNLOCK", "Tout déverrouiller", ""), ("EYE", "Afficher ou masquer les calques", "")])

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene)

    def execute(self, context):
        for o in T().layers(context) if self.do == "UNLOCK" else list(context.selected_objects):
            if self.do == "EYE":
                o.ak_visible = not o.ak_visible
            elif "ak_verrou" not in o:
                o.hide_select = self.do == "LOCK"
                if self.do == "LOCK":
                    o.select_set(False)
        T().redraw()
        return {"FINISHED"}


class AK_OT_fx_last(bpy.types.Operator):
    "Appliquer encore le dernier effet utilisé"
    bl_idname, bl_label = "nemo_kit.fx_last", "Appliquer le dernier effet"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        k = context.window_manager.get("ak_fx_last")
        if not k:
            self.report({"INFO"}, "Aucun effet appliqué pour l'instant")
            return {"CANCELLED"}
        return bpy.ops.nemo_kit.fx_add(kind=k)


# ---------------------------------------------------------------- divers
class AK_OT_go_time(bpy.types.Operator):
    "Aller à un temps : 210 = 2 s 10 images, +15 pour avancer de 15 images"
    bl_idname, bl_label = "nemo_kit.go_time", "Aller au temps"

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=220, confirm_text="Aller")

    def draw(self, context):
        self.layout.activate_init = True
        self.layout.prop(context.scene, "ak_timecode", text="")

    def execute(self, context):
        return {"FINISHED"}


class AK_OT_quick_expr(bpy.types.Operator):
    "Écrire une expression sur la première propriété affichée du calque, ou sur sa position"
    bl_idname, bl_label = "nemo_kit.quick_expr", "Ajouter une expression"

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.object is not None

    def execute(self, context):
        P = [p for p in T().shown(context.object) if not p.startswith("\x00")]
        bpy.ops.nemo_kit.expr_open(path=P[0] if P else "location")
        return {"FINISHED"}


class AK_OT_pane_key(bpy.types.Operator):
    "Afficher un volet"
    bl_idname, bl_label = "nemo_kit.pane_key", "Afficher un volet"
    name: StringProperty()

    def execute(self, context):
        for where in "LR":
            panes.show(context, self.name, where)
        return {"FINISHED"}


class AK_OT_in_view(bpy.types.Operator):
    "Depuis la timeline : agir dans la compo"
    bl_idname, bl_label = "nemo_kit.in_view", "Agir dans la compo"
    bl_options = {"UNDO"}
    op: StringProperty()
    args: StringProperty(default="{}")

    def invoke(self, context, event):
        a = voisine(context, "VIEW_3D")
        if not in_timeline(context) or not a:
            return {"PASS_THROUGH"}
        mod, name = self.op.split(".")
        with context.temp_override(**a):
            try:
                getattr(getattr(bpy.ops, mod), name)("INVOKE_DEFAULT", **json.loads(self.args))
            except RuntimeError as e:
                self.report({"INFO"}, str(e).strip().splitlines()[-1])
                return {"CANCELLED"}
        return {"FINISHED"}


classes = (AK_OT_reveal_more, AK_OT_scroll_to, AK_OT_number, AK_OT_turn, AK_OT_layers_do, AK_OT_fx_last, AK_OT_go_time, AK_OT_quick_expr, AK_OT_pane_key, AK_OT_in_view)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
