"""Ranger des calques ou des clés dans le temps : les menus de clic droit de Nemo."""
import bpy
from bpy.props import EnumProperty
from . import drawings, tlinks
from .gestes_cles import chosen, finish, put
from .reperes import T

LAYERS = [("LEFT", "Aligner les débuts", ""), ("CENTER", "Aligner les milieux", ""), ("RIGHT", "Aligner les fins", ""), ("SPREAD", "Distribuer", "Débuts à intervalles réguliers entre le premier et le dernier"),
          ("REVERSE", "Inverser l'ordre", ""), ("FULL", "Pleine durée", ""), ("HALF", "Sélectionner un sur deux", ""), ("INVERT", "Inverser la sélection", "")]
KEYS = [("SPREAD", "Distribuer régulièrement", ""), ("REVERSE", "Inverser l'ordre dans le temps", ""), ("SPLIT", "Ajouter une clé au milieu", ""),
        ("HALF", "Sélectionner une sur deux", ""), ("INVERT", "Inverser la sélection", "")]


class AK_OT_layers_time(bpy.types.Operator):
    "Range les calques sélectionnés dans le temps ; leurs clés suivent"
    bl_idname = "nemo_kit.layers_time"
    bl_label = "Disposer dans le temps"
    bl_options = {"REGISTER", "UNDO"}
    mode: EnumProperty(items=LAYERS)

    @classmethod
    def poll(cls, context):
        return bool(T()) and bool(context.selected_objects)

    def execute(self, context):
        t, sc, m = T(), context.scene, self.mode
        every = [o for o in t.layers(context) if not o.hide_select]
        L = [o for o in every if o.select_get()]
        if m in ("HALF", "INVERT"):
            t.pick(context, L[::2] if m == "HALF" else [o for o in every if o not in L])
            t.redraw()
            return {"FINISHED"}
        if not L:
            return {"CANCELLED"}
        r = [t.span_of(o, sc) for o in L]
        a = [q[0] for q in r]
        want = {"LEFT": [min(a)] * len(L), "RIGHT": [max(q[1] for q in r) - (q[1] - q[0]) for q in r], "REVERSE": a[::-1], "FULL": a,
                "CENTER": [round(sum(q[0] + q[1] for q in r) / len(r) / 2 - (q[1] - q[0]) / 2) for q in r],
                "SPREAD": [round(a[0] + (a[-1] - a[0]) * i / max(1, len(a) - 1)) for i in range(len(a))]}[m]
        for o, q, w in zip(L, r, want):
            t.give_span(o, sc)
            if m == "FULL":
                t.set_span(o, sc.frame_start, sc.frame_end)
            elif w != q[0]:
                t.move_span(o, w - q[0], True)
        tlinks.sync(sc)
        t.refresh_visibility(sc)
        t.redraw()
        return {"FINISHED"}


class AK_OT_keys_time(bpy.types.Operator):
    "Range les clés sélectionnées dans le temps, propriété par propriété"
    bl_idname = "nemo_kit.keys_time"
    bl_label = "Ranger les clés"
    bl_options = {"REGISTER", "UNDO"}
    mode: EnumProperty(items=KEYS)

    @classmethod
    def poll(cls, context):
        return bool(T())

    def execute(self, context):
        t, m = T(), self.mode
        done = []
        for fc in t.all_curves(t.layers(context)):
            ks = sorted((k for _f, k in chosen([fc])), key=lambda k: k.co.x)
            if not ks:
                continue
            x = [k.co.x for k in ks]
            if m == "REVERSE" and drawings.mine(fc):
                fc.flat(x[0], x[-1])
            if m == "INVERT":
                for k in fc.keyframe_points:
                    k.select_control_point = not k.select_control_point
            elif m == "HALF":
                for k in ks[1::2]:
                    k.select_control_point = False
            elif m == "SPLIT":
                for f in [round((a + b) / 2) for a, b in zip(x, x[1:])]:
                    if not any(abs(k.co.x - f) < .5 for k in fc.keyframe_points):
                        fc.keyframe_points.insert(f, fc.evaluate(f)).select_control_point = True
                fc.update()
            else:
                how = [(k.interpolation, k.easing) for k in ks]
                for i, k in enumerate(ks):
                    old = k.co.x, k.handle_left.x, k.handle_right.x
                    if m == "SPREAD":
                        put(k, old, round(x[0] + (x[-1] - x[0]) * i / max(1, len(x) - 1)))
                    else:                              # retournée : chaque côté prend le lissage de l'autre
                        n, hl, hr = x[0] + x[-1] - x[i], k.handle_left.copy(), k.handle_right.copy()
                        k.handle_left_type = k.handle_right_type = "FREE"
                        k.co.x = n
                        k.handle_left, k.handle_right = (n - (hr.x - old[0]), hr.y), (n + (old[0] - hl.x), hl.y)
                        if len(set(how)) > 1 or how[0][0] not in {"BEZIER", "LINEAR", "CONSTANT"}:      # le palier d'un tronçon est écrit sur sa clé de gauche : à l'envers, c'est l'autre
                            k.interpolation = how[i - 1][0]
                            k.easing = {"EASE_IN": "EASE_OUT", "EASE_OUT": "EASE_IN"}.get(how[i - 1][1], how[i - 1][1])
                        if k.amplitude > 512:           # tangentes du chemin (voir traj.py)
                            k.amplitude, k.period = k.period, k.amplitude
                done += [(fc, k) for k in ks]
        if done:
            finish(done)
        t.redraw()
        return {"FINISHED"}


def _menu(op, items, label, idname):
    def draw(self, context):
        for k, name, _d in items:
            if k in ("HALF", "FULL", "REVERSE") and items is LAYERS and k != "REVERSE" or k == "HALF":
                self.layout.separator()
            self.layout.operator(op, text=name).mode = k
            if k == "HALF" and items is KEYS:
                for d, n in (("NTH", "Sélectionner une sur…"), ("RANDOM", "En garder une partie au hasard…")):
                    self.layout.operator("nemo_kit.key_pick", text=n).do = d
    return type(idname, (bpy.types.Menu,), {"bl_idname": idname, "bl_label": label, "draw": draw})


AK_MT_layers_time = _menu("nemo_kit.layers_time", LAYERS, "Disposer dans le temps", "AK_MT_layers_time")
AK_MT_keys_time = _menu("nemo_kit.keys_time", KEYS, "Ranger les clés", "AK_MT_keys_time")


def _in_keys(self, context):
    self.layout.separator()
    self.layout.menu("AK_MT_keys_time")


classes = (AK_OT_layers_time, AK_OT_keys_time, AK_MT_layers_time, AK_MT_keys_time)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    m = getattr(bpy.types, "AK_MT_keys_kind", None)
    if m:
        m.append(_in_keys)


def unregister():
    m = getattr(bpy.types, "AK_MT_keys_kind", None)
    if m:
        m.remove(_in_keys)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
