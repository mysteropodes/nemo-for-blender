"""Le tempo à l'écran : ses lignes dans la timeline, son petit volet, et taper au rythme"""
import time
import bpy
from bpy.props import EnumProperty
from . import tempo, tempo_calcul as calc
from .reperes import T, in_comp
from .style import ACCENT_HI, TEXT, rgb


# ---------------------------------------------------------------- les lignes
def draw(p, scene, region, top, u):
    """Un trait par temps, plus marqué au début de chaque mesure. Trop serrés, les temps s'effacent, puis une mesure sur deux, sur quatre…"""
    t = T()
    v, n = region.view2d, scene.ak_tempo_bar
    a, b = v.region_to_view(0, 0)[0], v.region_to_view(region.width, 0)[0]
    gap = 60 / scene.ak_tempo * tempo.rate(scene)[1] / max(t.frames_per_pixel(region), 1e-6)
    every = 1
    if gap < u(7):
        every = n
        while gap * every < u(9):
            every *= 2
    beat, bar = rgb(TEXT, .07), rgb(ACCENT_HI, .3)
    m0, m1 = t.marker_band(region)
    for k, f in tempo.bars(scene, a, b, every):
        x, strong = round(t.x_of(region, f)), k % n == 0
        p.rect(x, 0, x + 1, top, bar if strong else beat)
        if strong:
            p.rect(x, m0, x + 1, m0 + u(4), rgb(ACCENT_HI, .8))


# ---------------------------------------------------------------- les commandes
class _Un:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)


class AK_OT_tempo(_Un, bpy.types.Operator):
    "Régler le tempo de la composition"
    bl_idname, bl_label = "nemo_kit.tempo", "Tempo"
    do: EnumProperty(items=[
        ("DOUBLE", "Deux fois plus vite", "Doubler le tempo : la même musique, comptée deux fois plus vite"),
        ("HALF", "Deux fois moins vite", "Diviser le tempo par deux"),
        ("HERE", "Premier temps ici", "La première mesure commence à la tête de lecture"),
        ("FIND", "Trouver d'après le son", "Écoute le calque son choisi, ou le plus long, et règle le tempo et le premier temps")])

    @classmethod
    def description(cls, context, q):
        return bpy.app.translations.pgettext_tip(q.bl_rna.properties["do"].enum_items[q.do].description)

    def execute(self, context):
        s = context.scene
        if self.do == "FIND":
            return self.find(context)
        if self.do == "HERE":
            s.ak_tempo_shift = (s.frame_current - s.frame_start) / tempo.rate(s)[1]
        else:
            s.ak_tempo = s.ak_tempo * (2 if self.do == "DOUBLE" else .5)
        s.ak_tempo_on = True
        return {"FINISHED"}

    def find(self, context):
        s, o = context.scene, tempo.source(context)
        if o is None:
            self.report({"WARNING"}, "Aucun calque son dans la composition")
            return {"CANCELLED"}
        try:
            q = tempo.listen(context, o)
        except Exception:                               # aud : fichier absent ou illisible
            self.report({"WARNING"}, "Ce son ne se lit pas")
            return {"CANCELLED"}
        if q is None or q[2] < tempo.MAYBE:
            self.report({"WARNING"}, "Pas de battement assez net dans ce son : taper le rythme, ou écrire le tempo")
            return {"CANCELLED"}
        s.ak_tempo, s.ak_tempo_shift, s.ak_tempo_on = q[0], q[1], True
        if q[2] >= tempo.SURE:
            self.report({"INFO"}, f"Tempo trouvé : {q[0]:g}")
        else:
            self.report({"WARNING"}, f"Tempo probable : {q[0]:g}, à vérifier à l'oreille")
        return {"FINISHED"}


class AK_OT_tempo_marks(_Un, bpy.types.Operator):
    "Poser un marqueur à chaque mesure, dans la zone de travail. Relancé, il refait les siens et ne touche pas aux autres"
    bl_idname, bl_label = "nemo_kit.tempo_marks", "Poser un marqueur à chaque mesure"
    every: EnumProperty(name="Un marqueur", items=[("BAR", "Par mesure", ""), ("BEAT", "Par temps", ""), ("BAR2", "Toutes les 2 mesures", ""), ("BAR4", "Toutes les 4 mesures", "")])

    def execute(self, context):
        s = context.scene
        n = {"BEAT": 1, "BAR": 1, "BAR2": 2, "BAR4": 4}[self.every] * (1 if self.every == "BEAT" else s.ak_tempo_bar)
        n = tempo.lay(s, n, *T().work_span(s))
        s.ak_tempo_on = True
        T().redraw()
        self.report({"INFO"}, f"{n} marqueurs posés")
        return {"FINISHED"}


class AK_OT_tempo_tap(_Un, bpy.types.Operator):
    "Lance la lecture : taper une touche à chaque temps. Entrée pour valider, Échap pour annuler"
    bl_idname, bl_label = "nemo_kit.tempo_tap", "Taper au rythme"
    KEYS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ") | {"SPACE", "LEFTMOUSE"}

    def invoke(self, context, event):
        s = context.scene
        self.hits, self.at, self.was = [], [], (s.ak_tempo, s.ak_tempo_shift, s.ak_tempo_on, s.frame_current)
        self.mine = not context.screen.is_animation_playing
        if self.mine:
            s.frame_set(T().work_span(s)[0])
            bpy.ops.screen.animation_play()
        self.say(context)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def say(self, context):
        s, n = context.scene, len(self.hits)
        text = "Taper une touche à chaque temps   (Entrée : valider, Échap : annuler)" if n < 2 else f"Tempo {s.ak_tempo:g}, {n} frappes   (Entrée : valider, Échap : annuler)"
        context.workspace.status_text_set(text)
        for a in context.screen.areas:
            if a.type == "DOPESHEET_EDITOR":
                a.header_text_set(text)

    def hit(self, context, now):
        s = context.scene
        if self.hits and now - self.hits[-1] > calc.PAUSE:
            self.hits, self.at = [], []
        self.hits.append(now)
        self.at.append((s.frame_current - s.frame_start) / tempo.rate(s)[1])
        bpm = calc.tapped(self.hits)
        if bpm:
            s.ak_tempo_on, s.ak_tempo = True, round(bpm, 1)
            beat, (a, b) = 60 / bpm, T().work_span(s)
            first = self.at[-1] - (len(self.hits) - 1) * beat      # la première frappe est le premier temps
            while first < -beat / 2:                    # la lecture est repartie du début entre-temps
                first += (b - a + 1) / tempo.rate(s)[1]
            s.ak_tempo_shift = first

    def modal(self, context, event):
        if event.value == "PRESS" and event.type in {"RET", "NUMPAD_ENTER"}:
            return self.end(context, len(self.hits) > 1)
        if event.value == "PRESS" and event.type in {"ESC", "RIGHTMOUSE"}:
            return self.end(context, False)
        if event.value == "PRESS" and event.type in self.KEYS and not event.is_repeat:
            self.hit(context, time.perf_counter())
            self.say(context)
            return {"RUNNING_MODAL"}
        return {"PASS_THROUGH"} if event.type.startswith("TIMER") else {"RUNNING_MODAL"}

    def end(self, context, ok):
        s = context.scene
        if self.mine and context.screen.is_animation_playing:
            bpy.ops.screen.animation_cancel(restore_frame=False)
        if self.mine:
            s.frame_set(self.was[3])
        if not ok:
            s.ak_tempo, s.ak_tempo_shift, s.ak_tempo_on = self.was[:3]
        context.workspace.status_text_set(None)
        for a in context.screen.areas:
            if a.type == "DOPESHEET_EDITOR":
                a.header_text_set(None)
        T().redraw()
        return {"FINISHED"} if ok else {"CANCELLED"}


# ---------------------------------------------------------------- le volet
class AK_PT_tempo(bpy.types.Panel):
    bl_label = "Tempo de la musique"
    bl_space_type, bl_region_type = "DOPESHEET_EDITOR", "HEADER"
    bl_options = {"INSTANCED"}
    bl_ui_units_x = 13

    def draw(self, context):
        s, l = context.scene, self.layout
        l.label(text="Tempo de la musique")
        r = l.split(factor=.68, align=True)
        r.prop(s, "ak_tempo", text="Temps par minute")
        r.operator("nemo_kit.tempo", text="÷2").do = "HALF"
        r.operator("nemo_kit.tempo", text="×2").do = "DOUBLE"
        r = l.column(align=True)
        q = r.row(align=True)
        q.enabled = any(o and o.get("ak_son") for o in s.objects)
        q.operator("nemo_kit.tempo", text="Trouver d'après le son", icon="SOUND").do = "FIND"
        r.operator_context = "INVOKE_DEFAULT"
        r.operator("nemo_kit.tempo_tap", text="Taper au rythme")
        l.prop(s, "ak_tempo_bar")
        r = l.row(align=True)
        r.prop(s, "ak_tempo_shift", text="Premier temps (s)")
        r.operator("nemo_kit.tempo", text="", icon="TIME").do = "HERE"
        l.separator()
        l.prop(s, "ak_tempo_on")
        r = l.row()
        r.enabled = s.ak_tempo_on
        r.prop(s, "ak_tempo_snap")
        l.separator()
        l.label(text="Poser des marqueurs")
        g = l.grid_flow(row_major=True, columns=2, align=True)
        for k, n in (("BAR", "Par mesure"), ("BEAT", "Par temps"), ("BAR2", "Toutes les 2 mesures"), ("BAR4", "Toutes les 4 mesures")):
            g.operator("nemo_kit.tempo_marks", text=n).every = k


class AK_OT_tempo_show(_Un, bpy.types.Operator):
    "Tempo de la musique : lignes des temps et des mesures dans la timeline, accroche, marqueurs"
    bl_idname, bl_label = "nemo_kit.tempo_show", "Tempo de la musique…"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        bpy.ops.wm.call_panel("INVOKE_DEFAULT", name="AK_PT_tempo", keep_open=True)
        return {"FINISHED"}


classes = (AK_OT_tempo, AK_OT_tempo_marks, AK_OT_tempo_tap, AK_PT_tempo, AK_OT_tempo_show)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
