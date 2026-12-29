"""L'outil Lasso de l'Animation 2D : entourer un bout de dessin, à main levée ou point par point. Les traits et les aplats se coupent au bord du lasso, et ce qui est pris se tire, se tourne, s'agrandit, se copie et s'efface.
Tant qu'on n'agit pas, le dessin reste entier : entourer puis abandonner ne laisse aucune trace."""
import math
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, StringProperty
from . import bucket, lasso_coupe, lasso_main, lasso_traits, lasso_vue, reperes
from .comp import PX
from .lasso_main import DO, cible, fais, ici, tenue
from .lasso_vue import ecran, vue
from .lignes_prises import unit
from .machine import CMD
from .reperes import comp_view
from .tirer import FAR, Pull

PASSE = {"WHEELUPMOUSE", "WHEELDOWNMOUSE", "MIDDLEMOUSE", "TRACKPADPAN", "TRACKPADZOOM", "MOUSEROTATE", "MOUSESMARTZOOM"}


def repeint(context):
    for a in reperes.partout(context):
        if a.type == "VIEW_3D":
            a.tag_redraw()


def prise_sous(context, event):
    """La poignée sous la souris, ou « DEDANS » → rien s'il faut entourer. Maj dans le cadre ajoute au lieu de tirer"""
    p, o = tenue(context), cible(context)
    part = lasso_vue.touche(context, o, p, event.mouse_region_x, event.mouse_region_y) if p else None
    return None if part == "DEDANS" and event.shift else part


# ---------------------------------------------------------------- entourer
class AK_OT_lasso(bpy.types.Operator):
    "Entourer un bout de dessin. Glisser : à main levée. Clics : point par point, double-clic pour fermer. Maj : ajouter à ce qui est déjà pris"
    bl_idname = "nemo_kit.lasso"
    bl_label = "Lasso"

    def invoke(self, context, event):
        if not comp_view(context) or context.mode != "OBJECT" or prise_sous(context, event):       # selon le jeu de touches, Blender demande à l'un ou à l'autre d'abord
            return {"PASS_THROUGH"}
        o = cible(context)
        if o is None:
            self.report({"INFO"}, "Choisir d'abord un calque de dessin")
            return {"CANCELLED"}
        self.o, self.plus, self.x, self.y = o, event.shift, event.mouse_region_x, event.mouse_region_y
        self.tenait = tenue(context) is not None and not self.plus
        self.bouton, self.main, self.points, self.bouge = True, False, [0], (self.x, self.y)      # points : où commence chaque morceau du tour, pour revenir en arrière
        vue.update(trace=[bucket.ground(context, o, self.x, self.y)], o=o.name, souris=(self.x, self.y))
        ici["geste"] = True
        context.window_manager.modal_handler_add(self)
        repeint(context)
        return {"RUNNING_MODAL"}

    def pose(self, context, x, y):
        vue["trace"].append(bucket.ground(context, self.o, x, y))

    def modal(self, context, event):
        kind, down, x, y = event.type, event.value in {"PRESS", "DOUBLE_CLICK"}, event.mouse_region_x, event.mouse_region_y
        if kind in PASSE:
            return {"PASS_THROUGH"}
        if kind == "MOUSEMOVE":
            vue["souris"] = x, y
            if self.bouton:
                self.main |= math.hypot(x - self.x, y - self.y) >= FAR
                if self.main and math.hypot(x - self.bouge[0], y - self.bouge[1]) >= 2:
                    self.pose(context, x, y)
                    self.bouge = x, y
        elif kind in {"ESC", "RIGHTMOUSE"} and down:
            return self.fini(context, False)
        elif kind in {"RET", "NUMPAD_ENTER"} and down:
            return self.fini(context, True)
        elif kind in {"BACK_SPACE", "DEL"} and down:
            if len(self.points) < 2:
                return self.fini(context, False)
            del vue["trace"][self.points.pop():]
        elif kind == "LEFTMOUSE" and down:
            if event.value == "DOUBLE_CLICK" or len(vue["trace"]) > 2 and np.linalg.norm(ecran(context, self.o, vue["trace"][:1])[0] - (x, y)) < unit(9):
                return self.fini(context, True)
            self.points.append(len(vue["trace"]))
            self.pose(context, x, y)
            self.bouton, self.main, self.x, self.y, self.bouge = True, False, x, y, (x, y)
        elif kind == "LEFTMOUSE":
            self.bouton = False
            if len(self.points) == 1 and (self.main or self.tenait):       # un seul geste à main levée se ferme au lâcher ; un simple clic à côté lâche ce qui était pris
                return self.fini(context, True)
        else:
            return {"RUNNING_MODAL"}
        repeint(context)
        return {"RUNNING_MODAL"}

    def fini(self, context, bon):
        T, o = np.array(vue["trace"], float), self.o
        vue.update(trace=[], souris=None, mot="")
        ici["geste"] = False
        repeint(context)
        if not bon:
            return {"CANCELLED"}
        k = 1 / PX / lasso_traits.taille(o)             # un pixel de la compo
        Z = lasso_coupe.allege(T, k / 2) if len(T) > 2 else T
        if len(Z) < 3 or abs(lasso_coupe.aire(Z)) < 4 * k * k:
            if not self.plus:
                lasso_main.garde(None)
        elif lasso_main.entoure(context, [Z], self.plus) is None:
            self.report({"INFO"}, "Rien à prendre dans ce lasso")
        return {"FINISHED"}


# ---------------------------------------------------------------- tirer ce qui est pris
class AK_OT_lasso_tire(Pull, bpy.types.Operator):
    "Tirer ce qui est pris. Alt : une copie. Maj : tout droit. Poignées : agrandir (Maj : mêmes proportions, Alt : depuis le milieu) et tourner (Maj : par 15°)"
    bl_idname = "nemo_kit.lasso_tire"
    bl_label = "Tirer le bout de dessin"
    bl_options = {"UNDO"}

    def invoke(self, context, event):
        p, o = tenue(context), cible(context)
        if p is None or not comp_view(context):
            return {"PASS_THROUGH"}
        self.x, self.y = event.mouse_region_x, event.mouse_region_y
        self.part = prise_sous(context, event)
        if self.part is None:
            return {"PASS_THROUGH"}
        self.o, self.f, self.avant, self.copie, self.moved, self.tire, self.M = o, context.scene.frame_current, p, self.part == "DEDANS" and event.alt, False, None, np.eye(3)
        self.at, self.main = np.array(bucket.ground(context, o, self.x, self.y)), None
        self.cadre = p.cadre
        ici["geste"] = True
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        r = super().modal(context, event)
        if r != {"RUNNING_MODAL"}:
            ici["geste"] = False
            vue.update(mot="", M=None)
            if self.tire is None or r == {"CANCELLED"} and not self.promu:
                r = {"CANCELLED"}
            else:
                r = {"FINISHED"}
            repeint(context)
        return r

    def seen(self, here):
        vue["survol"] = self.part

    def commence(self, context):
        """Le premier mouvement coupe le dessin, ou pose la copie"""
        O = lasso_main.objets(self.o)
        self.promu = lasso_traits.cle_faite(self.o, self.avant.cle)
        self.sauve = [(q, lasso_traits.anim2d.pack(q.dessin(O, self.f))) for q in self.avant.feuilles]
        p = self.avant.copie()
        if self.promu:                                  # changer l'image clé de sorte a pu toucher à ses réglages
            for q in p.feuilles:
                q.crc = lasso_traits.empreinte(q.dessin(O, self.f))
        if self.copie:
            p = lasso_traits.colle(context.scene, self.o, self.f, lasso_traits.copie(context.scene, p, O, self.f))
        elif not lasso_traits.pose(p, O, self.f):
            return
        self.p, self.tire = p, lasso_traits.Tire(p, O, self.f, context.window_manager.ak_lasso_epais)
        ici["prise"] = p

    def pull(self, context, event, x, y):
        if self.tire is None:
            self.commence(context)
            if self.tire is None:
                return
        at, C = np.array(bucket.ground(context, self.o, x, y)), self.cadre
        if self.part == "DEDANS":
            B = lasso_main.vers_compo(self.o, context.scene)
            d = B[:2, :2] @ (at - self.at)
            if event.shift:
                d[np.abs(d) < np.abs(d).max()] = 0
            self.M = lasso_coupe.affine(np.eye(2), np.linalg.inv(B[:2, :2]) @ d)
            mot = f"{d[0]:+.0f} , {d[1]:+.0f} px"
        elif self.part == "TOURNE":
            c = C.mean(0)
            a, b = at - c, C[2:].mean(0) - c
            t = math.atan2(a[1], a[0]) - math.atan2(b[1], b[0])
            t = math.radians(round(math.degrees(t) / 15) * 15) if event.shift else t
            t = (t + math.pi) % (2 * math.pi) - math.pi
            self.M, mot = lasso_coupe.tourner(t, c), f"{-math.degrees(t):.0f}°"
        else:
            u, v = (C[1] - C[0]) / 2, (C[3] - C[0]) / 2
            coin = C.mean(0) + u * self.part[0] + v * self.part[1]
            self.M = lasso_coupe.etirer(C, self.part, coin + at - self.at, event.shift, event.alt)
            D = lasso_coupe.va(self.M, C)
            mot = " × ".join(f"{100 * np.linalg.norm(D[i] - D[0]) / max(np.linalg.norm(C[i] - C[0]), 1e-9):.0f} %" for i in (1, 3))
        vue.update(M=self.M, mot=mot)
        self.tire.va(self.M)

    def drop(self, context):
        if self.tire:
            self.tire.fini(context, self.M)
            lasso_main.garde(self.p)

    def undo(self, context):
        if self.tire:
            O = lasso_main.objets(self.o)
            for q, src in self.sauve:
                dr = q.dessin(O, self.f)
                dr.remove_strokes(indices=list(range(len(dr.strokes))))
                lasso_traits.anim2d.unpack(dr, src)
                q.crc = lasso_traits.empreinte(dr)
            lasso_traits.touche(self.avant, O)
        lasso_main.garde(self.avant)


class AK_OT_lasso_survol(bpy.types.Operator):
    "Montre ce que prendrait la souris"
    bl_idname = "nemo_kit.lasso_survol"
    bl_label = "Lasso : survol"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        p = tenue(context) if context.region_data and context.region.type == "WINDOW" else None
        sur = p and lasso_vue.touche(context, cible(context), p, event.mouse_region_x, event.mouse_region_y)
        if sur != vue["survol"]:
            vue["survol"] = sur
            context.area.tag_redraw()
        return {"PASS_THROUGH"}


# ---------------------------------------------------------------- touches, menu, pilotage
class AK_OT_lasso_fait(bpy.types.Operator):
    "Agir sur ce que le lasso a pris"
    bl_idname = "nemo_kit.lasso_fait"
    bl_label = "Lasso : agir"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(name="Action", items=DO, options={"SKIP_SAVE"})
    x: FloatProperty(name="X", description="En pixels de la compo, vers la droite", options={"SKIP_SAVE"})
    y: FloatProperty(name="Y", description="En pixels de la compo, vers le bas", options={"SKIP_SAVE"})
    angle: FloatProperty(name="Rotation", description="Dans le sens des aiguilles d'une montre", subtype="ANGLE", options={"SKIP_SAVE"})
    scale: FloatProperty(name="Échelle", default=100, min=1, soft_max=400, subtype="PERCENTAGE", options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return next(n for k, n, _d in DO if k == p.do)

    def draw(self, context):
        if self.do == "BOUGER":
            for k in ("x", "y", "angle", "scale"):
                self.layout.prop(self, k)

    def execute(self, context):
        k = {"x": self.x, "y": self.y, "angle": self.angle, "scale": (self.scale / 100,) * 2} if self.do == "BOUGER" else {"x": self.x, "y": self.y} if self.do == "DUPLIQUER" else {}
        mot = fais(context, self.do, **k)
        repeint(context)
        if mot:
            self.report({"INFO"}, mot)
            return {"CANCELLED"}
        return {"FINISHED"}


class AK_OT_lasso_zone(bpy.types.Operator):
    "Entourer une zone donnée par ses points, en pixels de la compo : « 100,80 400,80 250,300 »"
    bl_idname = "nemo_kit.lasso_zone"
    bl_label = "Lasso : entourer une zone"
    bl_options = {"REGISTER"}
    points: StringProperty(name="Points", description="x,y de chaque point, séparés par des espaces")
    plus: BoolProperty(name="Ajouter", description="Garder ce qui est déjà pris")

    def execute(self, context):
        o = cible(context)
        try:
            P = np.array([[float(v) for v in q.split(",")] for q in self.points.split()]).reshape(-1, 2)
        except ValueError:
            P = ()
        if o is None or len(P) < 3:
            self.report({"WARNING"}, "Choisir d'abord un calque de dessin" if o is None else "Il faut au moins trois points, écrits « x,y »")
            return {"CANCELLED"}
        if lasso_main.entoure(context, [lasso_traits.plane(o, context.scene)[1](P)], self.plus) is None:
            self.report({"INFO"}, "Rien à prendre dans ce lasso")
            return {"CANCELLED"}
        repeint(context)
        return {"FINISHED"}


class AK_OT_lasso_touche(bpy.types.Operator):
    "Échap, clic droit et la touche L"
    bl_idname = "nemo_kit.lasso_touche"
    bl_label = "Lasso : touche"
    bl_options = {"INTERNAL"}
    do: StringProperty()

    @classmethod
    def poll(cls, context):
        return reperes.in_comp(context.scene) and context.scene.ak_2d

    def execute(self, context):
        if self.do == "PRENDRE":
            return bpy.ops.nemo_kit.tool("EXEC_DEFAULT", True, tool="LASSO")      # True : une étape d'annulation, sinon le premier Cmd+Z rendrait aussi le pinceau
        if self.do == "MENU":
            bpy.ops.wm.call_menu(name="AK_MT_lasso")
        elif tenue(context):
            lasso_main.garde(None)
        else:
            return bpy.ops.nemo_kit.tool("EXEC_DEFAULT", True, tool="SELECT")
        repeint(context)
        return {"FINISHED"}


class AK_MT_lasso(bpy.types.Menu):
    bl_idname, bl_label = "AK_MT_lasso", "Lasso"

    def draw(self, context):
        l, L = self.layout, {k: n for k, n, _d in DO}
        l.operator_context = "EXEC_DEFAULT"
        for part in (("COPIER", "COUPER", "COLLER", "DUPLIQUER", "EFFACER"), ("MIROIR_H", "MIROIR_V"), ("DEVANT", "DERRIERE", "CALQUE"), ("FOND", "CONTOUR"), ("LACHER",)):
            for k in part:
                r = l.row()
                r.enabled = bool(ici["colis"]) if k == "COLLER" else tenue(context) is not None
                r.operator("nemo_kit.lasso_fait", text=L[k]).do = k
            l.separator()


def options(lay, context):
    """En haut du volet Propriétés quand le lasso est en main"""
    wm = context.window_manager
    c = lay.column(align=True)
    c.row(align=True).prop(wm, "ak_lasso_quoi", expand=True)
    c.prop(wm, "ak_lasso_epais")
    if tenue(context) is None:
        c.label(text="Entourer un bout du dessin")
    else:
        r = lay.row(align=True)
        for k, i in (("COPIER", "COPYDOWN"), ("COLLER", "PASTEDOWN"), ("DUPLIQUER", "DUPLICATE"), ("EFFACER", "TRASH")):
            r.operator("nemo_kit.lasso_fait", text="", icon=i).do = k
        r.menu("AK_MT_lasso", text="", icon="DOWNARROW_HLT")
    lay.separator()


ev = lambda t, v="PRESS", **m: {"type": t, "value": v, **m}
_f = lambda t, do, x=0.0, y=0.0, **m: ("nemo_kit.lasso_fait", ev(t, repeat=bool(x or y), **m), {"properties": [("do", do), ("x", x), ("y", y)]})
_t = lambda t, do: ("nemo_kit.lasso_touche", ev(t), {"properties": [("do", do)]})
AK_T_lasso = type("AK_T_lasso", (bpy.types.WorkSpaceTool,), {
    "bl_space_type": "VIEW_3D", "bl_context_mode": "OBJECT", "bl_idname": "ak.lasso", "bl_label": "Lasso", "bl_description": "Entourer un bout de dessin", "bl_icon": "ops.generic.select_lasso", "bl_cursor": "CROSSHAIR", "bl_widget": None,
    "bl_keymap": (("nemo_kit.lasso_tire", ev("LEFTMOUSE", any=True), None), ("nemo_kit.lasso", ev("LEFTMOUSE", any=True), None), ("nemo_kit.lasso_survol", ev("MOUSEMOVE", "ANY", any=True), None),
                  _f("BACK_SPACE", "EFFACER"), _f("DEL", "EFFACER"), *(_f(t, do, **{CMD: True}) for t, do in (("C", "COPIER"), ("X", "COUPER"), ("V", "COLLER"), ("D", "DUPLIQUER"))), _t("ESC", "ESC"), _t("RIGHTMOUSE", "MENU"),
                  *(_f(t + "_ARROW", "BOUGER", x * n, y * n, **m) for t, x, y in (("LEFT", -1, 0), ("RIGHT", 1, 0), ("UP", 0, -1), ("DOWN", 0, 1)) for n, m in ((1.0, {}), (10.0, {"shift": True}))))})
classes = (AK_OT_lasso, AK_OT_lasso_tire, AK_OT_lasso_survol, AK_OT_lasso_fait, AK_OT_lasso_zone, AK_OT_lasso_touche, AK_MT_lasso)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    W = bpy.types.WindowManager
    W.ak_lasso_quoi = EnumProperty(name="Prendre", items=[(lasso_traits.TOUT, "Tout", "Les traits et les aplats"), (lasso_traits.TRAITS, "Traits", "Le contour seulement"), (lasso_traits.APLATS, "Aplats", "La couleur seulement")])
    W.ak_lasso_epais = BoolProperty(name="Agrandir aussi l'épaisseur", description="En agrandissant, le trait grossit d'autant", default=True)


def unregister():
    W = bpy.types.WindowManager
    del W.ak_lasso_quoi, W.ak_lasso_epais
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
