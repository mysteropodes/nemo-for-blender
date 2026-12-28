"""Séparer les dimensions : X, Y et Z ont chacun leur ligne, leur chronomètre et leur courbe. Clic droit sur une propriété, dans la timeline ou dans Propriétés"""
import bpy
import numpy as np
from bpy.props import EnumProperty, IntProperty, StringProperty
from . import anchor, ancre, decor_marques, decor_objets, expr_notes, reperes, traj, traj_cles, units, valeurs
from .dims_lues import PARTS, can, divided, stopwatch
from .reperes import OPA, T, in_comp

_at = ["", "", -1]                                      # calque, propriété et axe du dernier clic droit


def divide(o, p, on):
    """Sépare ou réunit ; réunir rend à chaque axe les clés des autres, le mouvement ne change pas"""
    if not can(o, p) or divided(o, p) == on:
        return False
    if on and p == "location" and traj_cles.on(o):           # comme dans After, les poignées de trajectoire disparaissent
        _straight(o)
    T().flip_split(o, p)
    if on:
        if p == "scale":
            o.ak_scale_free = True
        return True
    C = {fc.array_index: fc for fc in T().curves_for(o, p)}
    if C:
        now, F = bpy.context.scene.frame_current, sorted({round(k.co.x, 3) for fc in C.values() for k in fc.keyframe_points})
        for i in reperes.comps(o, p):
            if i not in C:
                o.keyframe_insert(p, index=i, frame=now)
                C[i] = next(fc for fc in T().curves_for(o, p) if fc.array_index == i)
                if now not in F:
                    C[i].keyframe_points[0].co.x = F[0]
        for fc in C.values():
            has = {round(k.co.x, 3) for k in fc.keyframe_points}
            for f, v in [(f, fc.evaluate(f)) for f in F if f not in has]:
                fc.keyframe_points.insert(f, v)
            fc.update()
    return True


def _straight(o):
    """Le chemin courbe devient une clé par image sur X et sur Y : la forme du mouvement est gardée"""
    s = bpy.context.scene
    C, now = traj_cles.curves(o), s.frame_current
    if not C:
        return traj.forget(o)
    K = sorted({round(k.co.x) for fc in C.values() for k in fc.keyframe_points})
    P = {}
    F, Y = traj.rows(o, C)
    Y = [*zip(*Y), None] if F else [None] * 3
    for f in range(K[0], K[-1] + 1):                    # lu sur les courbes : dans une compo posée, la tête de lecture n'est pas à l'heure du calque
        P[f] = [(C[i].evaluate(f) if i in C else o.location[i]) + (float(np.interp(f, F, Y[i])) if Y[i] else 0) for i in range(3)]
    traj.forget(o)
    for i, fc in C.items():
        while len(fc.keyframe_points):
            fc.keyframe_points.remove(fc.keyframe_points[-1])
        for f, v in P.items():
            fc.keyframe_points.insert(f, v[i])
        fc.update()
    s.frame_set(now)


def reset(o, p, i=None):
    """Une propriété, ou un de ses axes, revient à sa valeur de départ"""
    if p == OPA:
        o.ak_opacity = 100
        return
    if p == ancre.PATH:
        anchor.reset(o)
        return
    free, o.ak_scale_free = o.ak_scale_free, True
    for n, (path, k, _l) in units.FIELDS.items():
        if path == p and k in reperes.comps(o, p) and i in (None, k):
            setattr(o, n, valeurs.to_ae(o, p, k, 1.0 if p == "scale" else 0.0))
    o.ak_scale_free = free


def objs(context, o, p):
    """Le calque cliqué, et les autres calques choisis si lui aussi l'est"""
    return [x for x in context.selected_objects if reperes.ae(x, p) or p == OPA or p == ancre.PATH and anchor.able(x)] if o.select_get() else [o]


class AK_OT_prop(bpy.types.Operator):
    "Agir sur cette propriété, pour tous les calques choisis"
    bl_idname = "nemo_kit.prop"
    bl_label = "Propriété"
    bl_options = {"UNDO"}
    do: EnumProperty(items=[("SPLIT", "Séparer les dimensions : X, Y et Z ont chacun leur ligne et leurs clés", ""), ("JOIN", "Réunir les dimensions sur une seule ligne", ""), ("RESET", "Remettre cette propriété à sa valeur de départ", ""),
                            ("KEYS", "Choisir toutes les clés de cette propriété", ""), ("WATCH", "Animer la propriété à partir d'ici, ou retirer toutes ses clés", ""),
                            ("COPY", "Copier cette propriété : ses clés et son expression, ou sa valeur", ""), ("LINK", "Ce qu'on collera suivra cette propriété, par une expression", ""), ("PASTE", "Coller sur les calques choisis, à partir de la tête de lecture", "")])
    name: StringProperty()
    path: StringProperty()
    ci: IntProperty(default=-1)

    @classmethod
    def description(cls, context, q):
        return q.bl_rna.properties["do"].enum_items[q.do].name

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene)

    def execute(self, context):
        o = decor_objets.trouve(context.scene, self.name) or context.object
        if o is None:
            return {"CANCELLED"}
        t, p, i = T(), self.path, None if self.ci < 0 else self.ci
        L = objs(context, o, p)
        if self.do in {"COPY", "LINK", "PASTE"}:
            from . import fx_clip
            q = "PROP", o.name, p, i
            if q not in fx_clip.chosen(context):
                fx_clip.pick(q)
            if self.do != "PASTE":
                t.drop_keys(context)
            return bpy.ops.nemo_kit.press(do=self.do)
        if self.do in {"SPLIT", "JOIN"}:
            if not sum(divide(x, p, self.do == "SPLIT") for x in L):
                return {"CANCELLED"}
            for x in L:
                if self.do == "SPLIT":
                    t.show(x, set(t.shown(x)) | {p})
        elif self.do == "RESET":
            for x in L:
                if not expr_notes.on(x, p):
                    reset(x, p, i)
        elif self.do == "KEYS":
            t.drop_keys(context)
            for x in L:
                for fc in t.curves_for(x, p, i):
                    for k in fc.keyframe_points:
                        k.select_control_point = True
        else:
            from .chrono import stopwatch as whole
            off = bool(t.curves_for(o, p, i))
            for x in L:
                if bool(t.curves_for(x, p, i)) == off:
                    stopwatch(x, p, i) if i is not None and divided(x, p) else whole(context, x, p)
        t.redraw()
        for a in reperes.partout(context):
            a.tag_redraw()
        return {"FINISHED"}


plus = []                                               # d'autres modules y ajoutent leurs lignes : f(layout, calque, propriété, axe)


def items(l, o, p, ci=None):
    """Les lignes du menu d'une propriété"""
    def b(do, text, icon="NONE"):
        q = l.operator("nemo_kit.prop", text=text, icon=icon)
        q.do, q.name, q.path, q.ci = do, o.name, p, -1 if ci is None else ci
    if can(o, p):
        on = divided(o, p)
        b("JOIN" if on else "SPLIT", "Séparer les dimensions", "CHECKBOX_HLT" if on else "CHECKBOX_DEHLT")
        l.separator()
    if p in PARTS or p in (OPA, ancre.PATH):
        b("RESET", "Réinitialiser cette propriété", "LOOP_BACK")
    from . import fx_clip
    loin = decor_marques.ailleurs(o)                    # un objet 3D vit dans sa scène : ni expression, ni copie d'une propriété entière
    if fx_clip.able(o, p) and not loin:
        for do, text in (("COPY", "Copier"), ("LINK", "Copier avec les liens de propriété"), ("PASTE", "Coller")):
            b(do, text)
        l.separator()
    keyed = bool(T().curves_for(o, p, ci))
    b("WATCH", "Retirer toutes les clés" if keyed else "Animer à partir d'ici", "PREVIEW_RANGE")
    if keyed:
        b("KEYS", "Choisir toutes les clés", "KEYFRAME_HLT")
    if loin:
        return
    l.separator()
    q = l.operator("nemo_kit.expr_open", text="Expression…", icon="DRIVER")
    q.path = p
    if ci is not None:
        q.ci = ci
    for f in plus:
        f(l, o, p, ci)


class AK_MT_prop(bpy.types.Menu):
    bl_label = "Propriété"

    def draw(self, context):
        o = decor_objets.trouve(context.scene, _at[0])
        if o:
            self.layout.operator_context = "INVOKE_DEFAULT"
            items(self.layout, o, _at[1], None if _at[2] < 0 else _at[2])


def menu(o, p, ci):
    """Clic droit sur la ligne d'une propriété de la timeline"""
    _at[:] = o.name, p, -1 if ci is None else ci
    bpy.ops.wm.call_menu(name="AK_MT_prop")


def _button(self, context):
    """Clic droit sur un champ du panneau Propriétés"""
    q, x = getattr(context, "button_prop", None), getattr(context, "button_pointer", None)
    o = context.object
    if q is None or not isinstance(x, bpy.types.Object) or x != o or not in_comp(context.scene):
        return
    n = q.identifier.removeprefix("ak_ens_")            # le double qui règle tous les calques choisis
    f = units.FIELDS.get(n)
    p = f[0] if f else {"ak_opacity": OPA, "ak_ax": ancre.PATH, "ak_ay": ancre.PATH, "ak_az": ancre.PATH}.get(n)
    if p:
        self.layout.separator()
        self.layout.operator_context = "INVOKE_DEFAULT"
        items(self.layout, o, p, f[1] if f and divided(o, p) else None)


def _host():
    """Blender ne crée ce menu qu'une fois ouvert : le préparer"""
    m = getattr(bpy.types, "UI_MT_button_context_menu", None)
    if m is None:
        class UI_MT_button_context_menu(bpy.types.Menu):
            bl_label = ""

            def draw(self, context):
                pass
        bpy.utils.register_class(UI_MT_button_context_menu)
        m = UI_MT_button_context_menu
    return m


classes = (AK_OT_prop, AK_MT_prop)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    _host().append(_button)


def unregister():
    m = getattr(bpy.types, "UI_MT_button_context_menu", None)
    if m:
        m.remove(_button)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
