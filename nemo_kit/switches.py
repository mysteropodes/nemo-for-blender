"""Trois options de calque d'After : timide (caché de la liste, pas de l'image), guide (dans la vue, jamais au rendu) et orientation automatique le long de la trajectoire."""
import math
import bpy
from bpy.props import BoolProperty, EnumProperty
from . import dossier, traj, traj_cles
from .reperes import T, in_comp


# ---------------------------------------------------------------- orientation le long de la trajectoire
def heading(o, f):
    """Angle du mouvement à l'image f ; à l'arrêt, celui du mouvement le plus proche. None sans déplacement animé"""
    C = {fc.array_index: fc for fc in T().curves_for(o, "location", None) if fc.array_index < 2}
    keys = sorted({round(k.co.x, 3) for fc in C.values() for k in fc.keyframe_points})
    if len(keys) < 2:
        return None
    bow = {d.array_index: d for d in o.animation_data.drivers if d.data_path == traj.OFF} if traj_cles.on(o) else {}
    at = lambda i, t: (C[i].evaluate(t) if i in C else 0.0) + (bow[i].evaluate(t) if i in bow else 0.0)

    def way(a, b):
        d = [at(i, b) - at(i, a) for i in (0, 1)]
        return math.atan2(d[1], d[0]) if math.hypot(*d) > 1e-5 else None
    f = max(keys[0], min(keys[-1], f))
    r = way(max(keys[0], f - .05), min(keys[-1], f + .05))
    if r is not None:
        return r
    before = [k for k in reversed(keys) if k < f] or [keys[0]]
    for q in [x for a, b in zip([f] + before, before) for x in (a - .05 * (a > b), (a + b) / 2)] + [x for a, b in zip(keys, keys[1:]) if b > f for x in (a + .05, (a + b) / 2)]:
        r = way(max(keys[0], q - .05), min(keys[-1], q + .05))
        if r is not None:
            return r
    return None


def turn(o, f):
    a = heading(o, f) or 0.0
    if abs(o.delta_rotation_euler.z - a) > 1e-5:
        o.delta_rotation_euler.z = a


@bpy.app.handlers.persistent
def _frame(scene, *_a):
    if T() and scene.get("ak_compo"):
        from .temps_lecture import clock
        from .blur import hour
        for o in scene.objects:
            if o and o.ak_orient:
                turn(o, clock(scene, hour(scene, o))(o))


def _oriented(self, context):
    if self.ak_orient:
        turn(self, context.scene.frame_current)
    else:
        self.delta_rotation_euler.z = 0


# ---------------------------------------------------------------- timide
def _shy(self, context):
    if T():
        context.scene.ak_defile = 0
        T().redraw()


def _guided(self, context):
    if T() and context.scene:
        T().refresh_visibility(context.scene)
        T().redraw()


class AK_OT_switch(bpy.types.Operator):
    "Option des calques sélectionnés"
    bl_idname = "nemo_kit.switch"
    bl_label = "Option de calque"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("SHY", "Timide", "Caché de la timeline quand l'interrupteur « Masquer les calques timides » est allumé, mais toujours à l'image"),
                            ("GUIDE", "Calque guide", "Visible dans la compo pour s'aider, jamais dans le rendu ni les exports. Dans un dossier, il ne se voit que quand ce dossier est ouvert seul"),
                            ("BLUR", "Flou de mouvement", "Ce calque est flouté par son mouvement au rendu, si l'interrupteur de la compo est allumé"), ("ORIENT", "Orienter le long de la trajectoire", "Le calque tourne tout seul dans le sens de son déplacement"), ("HIDE_SHY", "Masquer les calques timides", "")])

    @classmethod
    def description(cls, context, p):
        i = p.bl_rna.properties["do"].enum_items[p.do]
        return i.description or i.name

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene)

    def execute(self, context):
        sc = context.scene
        if self.do == "HIDE_SHY":
            sc.ak_shy_on = not sc.ak_shy_on
            return {"FINISHED"}
        L = [o for o in T().picked_layers(context) if not o.hide_select]
        if not L:
            self.report({"INFO"}, "Sélectionner d'abord un calque")
            return {"CANCELLED"}
        if self.do == "SHY":
            Q = dossier.items(L, sc)
            on = not Q[0].ak_shy
            for x in Q:
                x.ak_shy = on
            if on and not sc.ak_shy_on:
                self.report({"INFO"}, "Timide : allumer le petit fantôme en haut de la timeline pour cacher ces calques de la liste")
        elif self.do == "GUIDE":
            Q = [x for x in dossier.items(L, sc) if isinstance(x, bpy.types.Collection) or x.type not in {"CAMERA", "LIGHT"}]
            if not Q:
                self.report({"INFO"}, "Une caméra ou une lumière ne se voit pas : rien à changer")
                return {"CANCELLED"}
            on = not Q[0].ak_guide
            for x in Q:
                x.ak_guide = on
            H, now = dossier.homes(sc), dossier.inside(sc)
            up = next((H[x][0] for x in Q if H.get(x) and H[x][0] != now), None) if on else None
            if up:                                      # dans une précomp : comme dans After, elle ne l'emporte pas
                self.report({"INFO"}, f"Guide du dossier « {up.name} » : on ne le voit qu'en ouvrant ce dossier, par un double-clic")
        elif self.do == "BLUR":
            on = not L[0].ak_flou
            for o in L:
                o.ak_flou = on
        else:
            on = not L[0].ak_orient
            for o in L:
                o.ak_orient = on
                if on and heading(o, sc.frame_current) is None:
                    self.report({"INFO"}, f"« {o.name} » s'orientera dès que sa position sera animée")
        T().redraw()
        return {"FINISHED"}


def in_menu(l, context):
    from .dossier import folder, is_ctl
    o = context.object
    if o is None:
        return
    x = folder(o, context.scene) if is_ctl(o) else o
    l.operator("nemo_kit.switch", text="Timide", icon="CHECKMARK" if x and x.ak_shy else "BLANK1").do = "SHY"
    l.operator("nemo_kit.switch", text="Calque guide", icon="CHECKMARK" if x and x.ak_guide else "BLANK1").do = "GUIDE"
    l.operator("nemo_kit.switch", text="Flou de mouvement", icon="CHECKMARK" if o.ak_flou else "BLANK1").do = "BLUR"
    l.operator("nemo_kit.switch", text="Orienter le long de la trajectoire", icon="CHECKMARK" if o.ak_orient else "BLANK1").do = "ORIENT"


def register():
    for k in (bpy.types.Object, bpy.types.Collection):
        k.ak_shy = BoolProperty(name="Timide")
        k.ak_guide = BoolProperty(name="Calque guide", description="Visible dans la compo, jamais au rendu", update=_guided)
    bpy.types.Object.ak_orient = BoolProperty(name="Orienter le long de la trajectoire", update=_oriented)
    bpy.types.Scene.ak_shy_on = BoolProperty(name="Masquer les calques timides", update=_shy)
    bpy.utils.register_class(AK_OT_switch)
    bpy.app.handlers.frame_change_pre.append(_frame)
    bpy.app.handlers.depsgraph_update_pre.append(_frame)


def unregister():
    for h in (bpy.app.handlers.frame_change_pre, bpy.app.handlers.depsgraph_update_pre):
        if _frame in h:
            h.remove(_frame)
    bpy.utils.unregister_class(AK_OT_switch)
    del bpy.types.Object.ak_guide, bpy.types.Collection.ak_guide, bpy.types.Object.ak_shy, bpy.types.Collection.ak_shy, bpy.types.Object.ak_orient, bpy.types.Scene.ak_shy_on
