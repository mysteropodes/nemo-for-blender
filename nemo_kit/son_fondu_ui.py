"""Les fondus du son à l'écran : les deux points de la barre à tirer, une ligne dans les Propriétés, et les commandes, dont le passage d'un son à l'autre"""
import bpy
from bpy.props import EnumProperty, IntProperty
from . import footage, gestes_dessin, panes, son_fondu, sound, tc, tempo, tl_gestes
from .reperes import T, in_comp
from .son_fondu_barre import SIDES, hit


def choisis(context):
    """Les calques choisis qui ont du son"""
    return [o for o in T().picked_layers(context) if o.get("ak_son") and not o.hide_select]


def regle(o, k, n):
    """Donne cette longueur, en images, au fondu k du calque. Le son et les effets qui l'écoutent suivent"""
    s = bpy.context.scene
    q, had = sound.bords(o, s), k in o
    son_fondu.met(o, k, min(n, q[1] - q[0]) if q else n)
    sound.settle(s)
    o.update_tag()
    if had != (k in o):
        footage.refresh(o)
    T().redraw()


class AK_OT_sound_fade_drag(bpy.types.Operator):
    "Tirer le bout du fondu. Maj : aimanter"
    bl_idname, bl_label, bl_options = "nemo_kit.sound_fade_drag", "Régler le fondu du son", {"REGISTER", "UNDO", "INTERNAL"}

    def invoke(self, context, event):
        rows = T().rows(context, context.region)[0]
        z = hit(context, event.mouse_region_x, event.mouse_region_y, rows)
        if z is None:
            return {"CANCELLED"}
        self.o, self.side = z
        self.k, self.titre = SIDES[self.side]
        L = choisis(context)
        if self.o not in L:
            T().pick(context, [self.o])
            L = [self.o]
        self.old = {o: o.get(self.k, 0) for o in L}     # les autres sons choisis prennent la même longueur
        self.x, self.moved = event.mouse_region_x, False
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def tire(self, context, event):
        t, s = T(), context.scene
        q = sound.bords(self.o, s)
        if q is None:
            return
        way, edge = (1, q[0]) if self.side == "in" else (-1, q[1])
        lag = t.late(self.o, t.BAR)
        d = round((event.mouse_region_x - self.x) * t.frames_per_pixel(context.region))
        gestes_dessin.guide = None
        if event.shift or tempo.holds(s):
            d, gestes_dessin.guide = tl_gestes.magnet(context, [edge + way * self.old[self.o] + lag], d, (self.o,), event.shift)
        n = max(0, min(q[1] - q[0], self.old[self.o] + way * d))
        for o in self.old:
            regle(o, self.k, n)
        context.area.header_text_set(f"{self.titre} : {n} image{'s' * (n > 1)}   {tc.show(s, s.frame_start + n)}   (Maj : aimanter)" if n else f"{self.titre} : aucun")

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            if self.moved or abs(event.mouse_region_x - self.x) >= T().px(3):
                self.moved = True
                self.tire(context, event)
            return {"RUNNING_MODAL"}
        done = event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if not done and event.type not in {"RIGHTMOUSE", "ESC"}:
            return {"RUNNING_MODAL"}
        gestes_dessin.guide = None
        context.area.header_text_set(None)
        if not done:
            for o, n in self.old.items():
                regle(o, self.k, n)
        T().redraw()
        return {"FINISHED"} if done and self.moved else {"CANCELLED"}


# ---------------------------------------------------------------- les commandes
def croise(o, p, s, n):
    """Le son o passe au son p, qui commence après lui. n : longueur voulue s'ils ne font que se toucher. Vrai si c'est possible"""
    t = T()
    A, B = sound.bords(o, s), sound.bords(p, s)
    if not A or not B or B[0] <= A[0] or B[1] <= A[1] or B[0] > A[1]:
        return False
    if B[0] == A[1]:                                    # bout à bout : chacun rend un peu de ce que sa coupe cachait
        reste = [0 if not sound.pure(q) or sound.steady(q, s, *t.span_of(q, s)) is None else k for q, k in
                 ((o, round(o["ak_start"]) + longueur(o, s) - A[1]), (p, B[0] - round(p["ak_start"])))]
        x = min(reste[0], max(n // 2, n - reste[1]))
        y = min(reste[1], n - x)
        if x + y < 1:
            return False
        for q, da, db in ((o, 0, x), (p, -y, 0)):
            t.give_span(q, s)
            a, b = t.span_of(q, s)
            t.set_span(q, a + da, b + db)
        A, B = (A[0], A[1] + x), (B[0] - y, B[1])
    sound.settle(s)
    regle(o, son_fondu.FIN, A[1] - B[0])
    regle(p, son_fondu.DEBUT, A[1] - B[0])
    return True


def longueur(o, s):
    x = s.sequence_editor.strips_all.get(o.get("ak_sid") or "")
    return max(1, round(x.content_duration)) if x else 0


class AK_OT_sound_fade(bpy.types.Operator):
    "Faire monter ou descendre le son des calques choisis, ou passer d'un son à l'autre"
    bl_idname, bl_label, bl_options = "nemo_kit.sound_fade", "Fondu du son", {"REGISTER", "UNDO"}
    do: EnumProperty(name="Fondu", items=[("IN", "Fondu au début", "Le son monte"), ("OUT", "Fondu à la fin", "Le son descend"), ("CROSS", "Fondu enchaîné", "Chaque son choisi passe au suivant, sur l'endroit où ils se recouvrent. S'ils se touchent, ils sont prolongés"),
                                          ("NONE", "Retirer les fondus", "")])
    frames: IntProperty(name="Images", description="Longueur du fondu. 0 : une seconde", min=0, soft_max=100, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    @classmethod
    def description(cls, context, p):
        return next(d or n for k, n, d in cls.__annotations__["do"].keywords["items"] if k == p.do)

    def execute(self, context):
        s, L = context.scene, choisis(context)
        sound.settle(s)
        if not L:
            self.report({"INFO"}, "Choisir d'abord un calque qui a du son")
            return {"CANCELLED"}
        n = self.frames or max(1, round(s.render.fps / s.render.fps_base))
        if self.do == "CROSS":
            L = sorted((o for o in L if sound.bords(o, s)), key=lambda o: sound.bords(o, s)[0])
            if len(L) < 2:
                self.report({"INFO"}, "Choisir au moins deux calques qui ont du son")
                return {"CANCELLED"}
            if not sum([croise(o, p, s, n) for o, p in zip(L, L[1:])]):
                self.report({"INFO"}, "Ces sons ne se recouvrent pas : en rapprocher un de l'autre")
                return {"CANCELLED"}
        else:
            for o in L:
                q = sound.bords(o, s)
                for k in ((son_fondu.DEBUT, son_fondu.FIN) if self.do == "NONE" else (son_fondu.DEBUT if self.do == "IN" else son_fondu.FIN,)):
                    regle(o, k, 0 if self.do == "NONE" else min(n, max(1, (q[1] - q[0]) // 2)) if q and not self.frames else n)
        T().redraw()
        return {"FINISHED"}


class AK_MT_sound_fade(bpy.types.Menu):
    bl_label = "Fondu du son"

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def draw(self, context):
        l = self.layout
        for do, n in (("IN", "Fondu au début"), ("OUT", "Fondu à la fin"), ("CROSS", "Fondu enchaîné"), ("NONE", "Retirer les fondus")):
            l.operator("nemo_kit.sound_fade", text=n).do = do


def in_menu(l, context):
    if any(o.get("ak_son") for o in T().picked_layers(context)):
        l.menu("AK_MT_sound_fade")


def line(c, o):
    """Dans les Propriétés, sous le niveau"""
    v = panes.line(c, "Fondus")
    v.prop(o, "ak_fondu_debut", text="")
    v.prop(o, "ak_fondu_fin", text="")


FIND = [("Fondu du son au début", "Audio Fade In, volume, monter le son", "nemo_kit.sound_fade", {"do": "IN"}, 0), ("Fondu du son à la fin", "Audio Fade Out, volume, baisser le son", "nemo_kit.sound_fade", {"do": "OUT"}, 0),
        ("Fondu enchaîné entre deux sons", "Crossfade, Constant Power, transition audio", "nemo_kit.sound_fade", {"do": "CROSS"}, 0), ("Retirer les fondus du son", "Audio Fade", "nemo_kit.sound_fade", {"do": "NONE"}, 0)]
classes = (AK_OT_sound_fade_drag, AK_OT_sound_fade, AK_MT_sound_fade)


def _champ(k, name, what):
    return bpy.props.IntProperty(name=name, description=what, get=lambda o: o.get(k, 0), set=lambda o, v: regle(o, k, v), min=0, soft_max=100)


def register():
    for n, k, name, what in (("ak_fondu_debut", son_fondu.DEBUT, "Fondu au début", "Combien d'images le son met à monter"), ("ak_fondu_fin", son_fondu.FIN, "Fondu à la fin", "Combien d'images le son met à descendre")):
        setattr(bpy.types.Object, n, _champ(k, name, what))
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.Object.ak_fondu_debut, bpy.types.Object.ak_fondu_fin
