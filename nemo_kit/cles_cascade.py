"""Étaler les clés choisies à la souris : chaque calque part un peu après le précédent, dans l'ordre qu'on veut, avec une courbe.
Le bouton lance le geste ; la souris règle l'écart, la molette la courbe, la touche O l'ordre. Un clic garde, Échap remet tout en place."""
import random
import bpy
from bpy.props import EnumProperty, FloatProperty, IntProperty
from . import cles_vers, tl_keys
from .cles_instant import lots
from .gestes_cles import finish, put, store
from .reperes import T
from .tl_ops_base import UNDO, _Keyed

ORDRES = (("TOP", "De haut en bas", "Le calque du haut part en premier"), ("BOTTOM", "De bas en haut", "Le calque du bas part en premier"),
          ("CENTER", "Depuis le centre", "Le calque du milieu part en premier, les autres suivent des deux côtés"),
          ("EDGES", "Depuis les bords", "Les deux calques du bout partent en premier, celui du milieu en dernier"), ("RANDOM", "Au hasard", "Un ordre tiré au sort"))
NOMS = {q[0]: q[1] for q in ORDRES}
MOLETTE = {"WHEELUPMOUSE": 10, "UP_ARROW": 10, "WHEELDOWNMOUSE": -10, "DOWN_ARROW": -10}
_dernier = {"ordre": "TOP", "courbe": 0}


def rangs(n, ordre, hasard=0):
    """Le tour de chacun des n lots, de 0 (part en premier) au plus grand"""
    if ordre in ("CENTER", "EDGES"):
        R = [abs(i - (n - 1) / 2) for i in range(n)]
        return [r - min(R) for r in R] if ordre == "CENTER" else [max(R) - r for r in R]
    R = list(range(n))
    if ordre == "RANDOM":
        random.Random(hasard).shuffle(R)
    return R[::-1] if ordre == "BOTTOM" else R


def decalages(n, total, ordre, courbe=0, hasard=0):
    """De combien d'images chaque lot bouge ; le dernier bouge de « total ». courbe de -100 à 100 : les départs se resserrent au début ou à la fin"""
    R = rangs(n, ordre, hasard)
    m = max(R) or 1
    return [round(total * (r / m) ** 2 ** (courbe / 50)) for r in R]


def groupes(context):
    """Les clés choisies, par calque de haut en bas ; d'un seul calque, par propriété"""
    L = tl_keys.picked_keys_by_layer(context)
    Q = [(cles_vers.owner(o), fc, k) for o, fc, k in L]
    if len({q[0] for q in Q}) > 1:
        place = {o: i for i, o in enumerate(cles_vers.ranges(context, [q[0] for q in Q]))}
        return sorted(lots(Q, "LAYER"), key=lambda g: place[g[0][0]])
    vues = T().shown(Q[0][0]) if Q else []
    return sorted(lots(Q, "PROP"), key=lambda g: vues.index(g[0][1].data_path) if g[0][1].data_path in vues else len(vues))


class AK_OT_keys_cascade(_Keyed, bpy.types.Operator):
    "Étaler les clés choisies : chaque calque part un peu après le précédent"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_cascade", "Décaler les clés en cascade", UNDO
    step: FloatProperty(name="Écart, en images", description="Entre un calque et le suivant", default=3)
    order: EnumProperty(name="Ordre", items=ORDRES)
    curve: IntProperty(name="Courbe", description="Négative : les départs se pressent à la fin. Positive : au début", default=0, min=-100, max=100)
    seed: IntProperty(name="Hasard", default=0, min=0)

    @classmethod
    def description(cls, context, p):
        return next(q[2] for q in ORDRES if q[0] == p.order) if p.is_property_set("order") else cls.__doc__

    def prend(self, context):
        self.G = groupes(context)
        if len(self.G) < 2:
            self.report({"WARNING"}, "Choisir des clés sur au moins deux calques, ou deux propriétés")
            return False
        self.K = [q[1:3] for g in self.G for q in g]
        self.avant = store(self.K)
        return True

    def tours(self):
        return max(rangs(len(self.G), self.order, self.seed)) or 1

    def etale(self):
        D = decalages(len(self.G), self.step * self.tours(), self.order, self.curve, self.seed)
        for (_fc, k), a, d in zip(self.K, self.avant, [d for g, d in zip(self.G, D) for _q in g]):
            put(k, a, a[0] + d)
        return any(D)

    def execute(self, context):
        if not self.prend(context):
            return {"CANCELLED"}
        self.etale()
        finish(self.K)
        T().redraw()
        return {"FINISHED"}

    # ------------------------------------------------ à la souris
    def ask(self, context, event):
        if not self.prend(context):
            return {"CANCELLED"}
        if not self.properties.is_property_set("order"):
            self.order = _dernier["ordre"]
        self.curve, self.step, self.x, self.appui = _dernier["courbe"], 0, event.mouse_x, False
        a = context.area
        r = next((r for r in a.regions if r.type == "WINDOW"), None) if a and a.type == "DOPESHEET_EDITOR" else None
        self.pas = T().frames_per_pixel(r) if r else .25
        self.zone = a
        context.window.cursor_modal_set("SCROLL_X")
        context.window_manager.modal_handler_add(self)
        self.montre()
        return {"RUNNING_MODAL"}

    def montre(self):
        self.etale()
        if self.zone:
            self.zone.header_text_set(f"Cascade : {self.step:+.1f} images entre deux départs   {bpy.app.translations.pgettext_iface(NOMS[self.order])}   Courbe {self.curve:+d}   (Glisser : écart, O : ordre, molette : courbe, clic : garder, Échap : annuler)")
        T().redraw()

    def lache(self, context):
        context.window.cursor_modal_restore()
        if self.zone:
            self.zone.header_text_set(None)

    def modal(self, context, event):
        e, p = event.type, event.value
        if e == "MOUSEMOVE":
            self.step = (event.mouse_x - self.x) * self.pas / self.tours()
        elif e == "O" and p == "PRESS":
            total, n = self.step * self.tours(), [q[0] for q in ORDRES]
            self.order = n[(n.index(self.order) + 1) % len(n)]
            self.seed = random.randrange(1000)
            self.step = total / self.tours()
        elif e in MOLETTE and p == "PRESS":
            self.curve += MOLETTE[e]
        elif e == "TRACKPADPAN":
            self.curve += round((event.mouse_y - event.mouse_prev_y) / 4)
        elif e in {"ESC", "RIGHTMOUSE"} and p == "PRESS":
            for (_fc, k), a in zip(self.K, self.avant):
                put(k, a, a[0])
            self.lache(context)
            T().redraw()
            return {"CANCELLED"}
        elif e in {"RET", "NUMPAD_ENTER"} and p == "PRESS" or e == "LEFTMOUSE" and p == "RELEASE" and self.appui:
            return self.garde(context)
        else:
            self.appui |= e == "LEFTMOUSE" and p == "PRESS"
            return {"RUNNING_MODAL"}
        self.montre()
        return {"RUNNING_MODAL"}

    def garde(self, context):
        self.lache(context)
        bouge = self.etale()
        finish(self.K)
        T().refresh_visibility(context.scene)
        T().redraw()
        if not bouge:
            return {"CANCELLED"}
        _dernier.update(ordre=self.order, courbe=self.curve)
        return {"FINISHED"}


FIND = [("Décaler les clés en cascade", "Stagger keyframes, sequence, échelonner, escalier, cascade, décalage", "nemo_kit.keys_cascade", {}, 1)]


class AK_MT_keys_cascade(bpy.types.Menu):
    bl_idname, bl_label = "AK_MT_keys_cascade", "Décaler les clés en cascade"

    def draw(self, context):
        self.layout.operator_context = "INVOKE_DEFAULT"
        for k, n, _d in ORDRES:
            self.layout.operator("nemo_kit.keys_cascade", text=n).order = k


def depuis_la_barre(context, kind, event):
    """Le bouton de la barre des clés : la souris prend la main"""
    if kind == "WAVE":
        bpy.ops.nemo_kit.keys_cascade("EXEC_DEFAULT" if event is None else "INVOKE_DEFAULT")
    return kind == "WAVE"


def register():
    bpy.utils.register_class(AK_OT_keys_cascade)
    bpy.utils.register_class(AK_MT_keys_cascade)


def unregister():
    bpy.utils.unregister_class(AK_MT_keys_cascade)
    bpy.utils.unregister_class(AK_OT_keys_cascade)
