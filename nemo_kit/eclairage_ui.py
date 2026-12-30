"""Le volet « Lumière et profondeur » : éclairer des calques, régler une lampe, flouter ce qui est loin du point"""
import bpy
from bpy.props import EnumProperty, FloatProperty
from . import decor_marques, eclairage, lampes as E, panes, profondeur as P
from .reperes import T, in_comp
from .ui import _both, _P

UNDO = {"REGISTER", "UNDO"}
ICONES = {"SPOT": "LIGHT_SPOT", "POINT": "LIGHT_POINT", "SUN": "LIGHT_SUN"}


def _choisis(context):
    return [o for o in context.selected_objects if E.possible(o)]


class AK_OT_lumiere(bpy.types.Operator):
    "Ajouter une lumière. Elle éclaire les calques choisis, sinon tous les calques 3D ; les autres gardent leur couleur"
    bl_idname = "nemo_kit.lumiere"
    bl_label = "Nouvelle lumière"
    bl_options = UNDO
    genre: EnumProperty(name="Sorte", items=E.GENRES)

    @classmethod
    def poll(cls, context):
        return P.possible(context.scene) and context.mode == "OBJECT"

    def execute(self, context):
        L = _choisis(context)
        o, neuve = E.ajoute(context.scene, self.genre, L)
        T().pick(context, [o])
        T().redraw()
        if not any(eclairage.est(x) or decor_marques.modele(x) for x in context.scene.objects):
            self.report({"INFO"}, "Aucun calque 3D : choisir un calque, puis « Éclairé par les lumières »")
        elif neuve:
            self.report({"INFO"}, "La compo passe en 3D, avec une caméra")
        return {"FINISHED"}


class AK_OT_eclaire(bpy.types.Operator):
    "Réglages de lumière des calques choisis"
    bl_idname = "nemo_kit.eclaire"
    bl_label = "Éclairé par les lumières"
    bl_options = UNDO
    do: EnumProperty(items=[("LIT", "Éclairé par les lumières", "Le calque reçoit la lumière et les ombres. Sinon il garde sa couleur unie"), ("SHADOW", "Porte une ombre", "Le calque arrête la lumière : son ombre tombe sur les calques éclairés derrière lui"),
                            ("AIM", "Viser le calque choisi", "Tourne la lumière vers l'autre calque choisi, sinon vers le milieu de la compo")])

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and context.object is not None and context.mode == "OBJECT"

    def execute(self, context):
        o = context.object
        if self.do == "LIT":
            E.eclaire(_choisis(context), not eclairage.est(o))
        elif self.do == "SHADOW":
            on = not o.visible_shadow
            for x in _choisis(context):
                x.visible_shadow = on
        elif o.type == "LIGHT":
            E.vise(o, next((x for x in context.selected_objects if x.type != "LIGHT"), None))
            T().key_if_animated(context, o, "rotation_euler", None)
        T().redraw()
        return {"FINISHED"}


class AK_OT_profondeur(bpy.types.Operator):
    "Flou de profondeur : net à la distance du point, de plus en plus flou devant et derrière. Pour les calques 3D"
    bl_idname = "nemo_kit.profondeur"
    bl_label = "Flou de profondeur"
    bl_options = UNDO
    do: EnumProperty(items=[("ON", "Flou de profondeur", ""), ("OFF", "Retirer", ""), ("HERE", "Faire le point sur ce calque", "Ce calque reste net, même quand il ou la caméra bouge"), ("FREE", "Distance libre", "Le point ne suit plus de calque : sa distance se règle et s'anime")])

    @classmethod
    def poll(cls, context):
        return P.possible(context.scene) and context.mode == "OBJECT"

    def execute(self, context):
        s, c = context.scene, P.camera(context.scene)
        if self.do == "FREE":
            P.libre(c)
            return {"FINISHED"}
        o = context.object if self.do == "HERE" else None
        if self.do == "HERE" and (o is None or o.type in {"CAMERA", "LIGHT"}):
            self.report({"WARNING"}, "Choisir d'abord le calque à garder net")
            return {"CANCELLED"}
        if P.allume(s, self.do != "OFF", o):
            self.report({"INFO"}, "La compo passe en 3D, avec une caméra")
        T().redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- le volet
def _case(l, do, on, texte):
    l.operator("nemo_kit.eclaire", text=texte, icon="CHECKBOX_HLT" if on else "CHECKBOX_DEHLT", emboss=False).do = do


def _anime(c, o, nom, champ=None, **k):
    """Une ligne avec son chronomètre"""
    p = f'["{nom}"]'
    on = bool(T().curves_for(o, p))

    def montre(r):
        r.operator("nemo_kit.stopwatch", text="", icon="PREVIEW_RANGE", emboss=on, depress=on).path = p
    panes.line(c, eclairage.NOMS[p], montre).prop(o, champ or p, text="", **k)


def _lampe(l, o):
    d, c = o.data, l.column(align=True)
    if eclairage.FORCE in o:
        panes.line(c, "Sorte").prop(o, "ak_genre", text="")
        _anime(c, o, eclairage.FORCE)
    else:                                               # une lampe posée avec les outils de Blender
        panes.line(c, "Sorte").prop(d, "type", text="")
        panes.line(c, "Intensité").prop(d, "energy", text="")
    panes.line(c, "Couleur").prop(d, "color", text="")
    if d.type == "SPOT":
        panes.line(c, "Ouverture").prop(d, "spot_size", text="")
        panes.line(c, "Bord doux").prop(d, "spot_blend", text="", slider=True)
    panes.line(c, "Ombres").prop(d, "use_shadow", text="")
    if d.use_shadow:
        panes.line(c, "Ombres floues").prop(d, "angle" if d.type == "SUN" else "shadow_soft_size", text="")
    if d.type != "POINT":
        l.operator("nemo_kit.eclaire", text="Viser le calque choisi", icon="LIGHT_SPOT").do = "AIM"


def _calque(l, context, o):
    c = l.column(align=True)
    on = eclairage.est(o)
    _case(c, "LIT", on, "Éclairé par les lumières")
    if on:
        _anime(c, o, eclairage.AMB, "ak_ambiante", slider=True)
    if E.lampes(context.scene):
        _case(c, "SHADOW", o.visible_shadow, "Porte une ombre")


def _camera(l, context):
    s, c = context.scene, P.camera(context.scene)
    on = P.actif(s)
    l.operator("nemo_kit.profondeur", text="Flou de profondeur", icon="CHECKBOX_HLT" if on else "CHECKBOX_DEHLT", emboss=False).do = "OFF" if on else "ON"
    if not on:
        return
    d, k = c.data, l.column(align=True)
    panes.line(k, "Force").prop(d, "ak_flou", text="")
    o = d.dof.focus_object
    if o:
        r = panes.line(k, "Net sur")
        r.label(text=o.name, translate=False)
        r.operator("nemo_kit.profondeur", text="", icon="X").do = "FREE"
    else:
        _anime(k, c, eclairage.NETTE)


class AK_PT_lumiere(_P):
    bl_label = "Lumière et profondeur"
    bl_order = 1

    @classmethod
    def shown(cls, context):
        s, o = context.scene, context.object
        if o is None or not o.select_get() or not in_comp(s) or decor_marques.MARQUE in s or decor_marques.modele(o):
            return False
        return o.type == "LIGHT" or o == P.camera(s) and o.data.type == "PERSP" or E.possible(o) and (eclairage.est(o) or bool(o.get("ak_3d")) or bool(E.lampes(s)))

    def draw(self, context):
        l, o = self.layout, context.object
        if o.type == "LIGHT":
            _lampe(l, o)
        elif o.type == "CAMERA":
            _camera(l, context)
        else:
            _calque(l, context, o)
            if P.actif(context.scene):
                net = P.camera(context.scene).data.dof.focus_object == o
                l.operator("nemo_kit.profondeur", text="Faire le point sur ce calque", icon="RADIOBUT_ON" if net else "RADIOBUT_OFF").do = "HERE"


class AK_MT_lumiere(bpy.types.Menu):
    bl_label = "Lumière"

    def draw(self, context):
        for k, n, _d in E.GENRES:
            self.layout.operator("nemo_kit.lumiere", text=n, icon=ICONES[k]).genre = k


def _pose_ambiance(o, v):
    for x in {o, *_choisis(bpy.context)}:
        if eclairage.est(x):
            x[eclairage.AMB] = float(v)
            decor_marques.rafraichit(x)
            T().key_if_animated(bpy.context, x, f'["{eclairage.AMB}"]', None)


FIND = [*[(f"Nouvelle lumière : {n.lower()}", "New Light, lampe, spot, éclairage, ombre portée, shadow", "nemo_kit.lumiere", {"genre": k}, 0) for k, n, _d in E.GENRES],
        ("Éclairé par les lumières", "Accepts Lights, lumière, ombre, éclairer un calque", "nemo_kit.eclaire", {"do": "LIT"}, 0), ("Porte une ombre", "Casts Shadows, ombre portée 3D", "nemo_kit.eclaire", {"do": "SHADOW"}, 0),
        ("Flou de profondeur", "Depth of Field, profondeur de champ, bokeh, mise au point, focus", "nemo_kit.profondeur", {"do": "ON"}, 0), ("Faire le point sur ce calque", "Link Focus Distance to Layer, mise au point, rack focus", "nemo_kit.profondeur", {"do": "HERE"}, 0)]
classes = (AK_OT_lumiere, AK_OT_eclaire, AK_OT_profondeur, AK_MT_lumiere, *_both(AK_PT_lumiere))


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Object.ak_ambiante = FloatProperty(name="Ambiance", description="Ce qui reste visible sans lumière, et au fond des ombres", get=lambda o: o.get(eclairage.AMB, E.AMBIANCE), set=_pose_ambiance, min=0, max=100, precision=0, subtype="PERCENTAGE", options={"SKIP_SAVE"})
    bpy.types.Object.ak_genre = EnumProperty(name="Sorte", items=E.GENRES, get=lambda o: list(E.NOMS).index(o.data.type) if o.type == "LIGHT" and o.data.type in E.NOMS else 0, set=lambda o, v: E.change(o, list(E.NOMS)[v]), options={"SKIP_SAVE"})
    bpy.types.Camera.ak_flou = FloatProperty(name="Force du flou", description="Largeur du flou le plus fort, en pour cent de celle de la compo", get=P.dose, set=P.ouvre, min=.01, soft_max=20, max=100, precision=1, subtype="PERCENTAGE", options={"SKIP_SAVE"})


def unregister():
    del bpy.types.Object.ak_ambiante, bpy.types.Object.ak_genre, bpy.types.Camera.ak_flou
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
