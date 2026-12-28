"""Trajectoire : lisser, tourner, suivre un tracé"""
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty
from .reperes import T, in_comp
from .traj import adopt, forget, model, set_roving, settle, smooth
from .traj_cles import KEY, curves, key_at, on, put, read, set_tangents, tangent
from .traj_modele import Model


def chosen(o, C):
    return [k.co.x for k in (C.get(0) or C.get(1) or next(iter(C.values()))).keyframe_points if any((q := key_at(fc, k.co.x)) and q.select_control_point for fc in C.values())]


def outline(c):
    """Premier tracé d'une forme : ([(point, entrante, sortante)], fermé), dans la compo"""
    m = c.matrix_world
    for s in c.data.splines:
        if s.type == "BEZIER" and len(s.bezier_points) > 1:
            return [tuple(m @ v for v in (b.co, b.handle_left, b.handle_right)) for b in s.bezier_points], s.use_cyclic_u
        if s.type == "POLY" and len(s.points) > 1:
            return [(m @ b.co.xyz,) * 3 for b in s.points], s.use_cyclic_u
    return None


def follow(o, path, f0, f1, constant=True):
    """Le calque suit un tracé : une clé par point, celles du milieu flottantes. Le tracé reste libre ensuite"""
    pts, closed = path
    if closed:
        pts = pts + [pts[0]]
    base = o.parent.matrix_world @ o.matrix_parent_inverse if o.parent else None
    back = (lambda v: base.inverted_safe() @ v) if base else (lambda v: v)
    if on(o):
        forget(o)
    if curves(o):
        from .courbes import _drop
        _drop(o, "location")
    z = o.location.z
    n = len(pts) - 1
    for i, (p, _a, _b) in enumerate(pts):
        q = back(p)
        o.location = q.x, q.y, z
        o.keyframe_insert("location", frame=f0 + (f1 - f0) * i / n)
    C = curves(o)
    for i, (p, a, b) in enumerate(pts):
        q, a, b = back(p), back(a), back(b)
        for c in (0, 1):
            k = C[c].keyframe_points[i]
            put(k, 0 if i == 0 else a[c] - q[c], 0 if i == n else b[c] - q[c])
        for fc in C.values():
            k = fc.keyframe_points[i]
            k.interpolation = "LINEAR"
            set_roving(k, constant and 0 < i < n)
    o[KEY] = [0.0]
    settle(o, True)


class AK_OT_traj(bpy.types.Operator):
    "Trajectoire de la position"
    bl_idname = "nemo_kit.trajectory"
    bl_label = "Trajectoire"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[
        ("ROVE", "Clés flottantes dans le temps", "Les clés choisies glissent dans le temps pour que la vitesse reste fluide entre leurs voisines fixes. Sans clé choisie : toutes celles du milieu"),
        ("FIX", "Refixer les clés flottantes", "Les clés gardent l'instant où elles se trouvent"),
        ("SMOOTH", "Trajectoire courbe automatique", "Arrondit le chemin aux clés choisies, sinon à toutes, sans toucher à la vitesse"),
        ("STRAIGHT", "Trajectoire en ligne droite", "Remet un angle aux clés choisies, sinon à toutes"),
        ("REVERSE", "Parcourir à l'envers", "Le calque part de la fin du chemin")], options={"HIDDEN"})

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"

    def execute(self, context):
        n = 0
        for o in [o for o in T().picked_layers(context) if not o.hide_select]:
            C = curves(o)
            if max((len(fc.keyframe_points) for fc in C.values()), default=0) < 2:
                continue
            adopt(o)
            C, n = curves(o), n + 1
            S = chosen(o, C)
            for fc in C.values() if self.do in ("ROVE", "FIX") else ():
                for k in fc.keyframe_points:
                    if not S or any(abs(k.co.x - f) < .02 for f in S):
                        set_roving(k, self.do == "ROVE")
                        if self.do == "FIX":
                            x = round(k.co.x) - k.co.x
                            k.handle_left.x, k.handle_right.x, k.co.x = k.handle_left.x + x, k.handle_right.x + x, k.co.x + x
            if self.do == "SMOOTH":
                smooth(o, S or None, C)
            elif self.do == "STRAIGHT":
                for f in S or model(o).F:
                    set_tangents(o, f, (0, 0), (0, 0), C)
            elif self.do == "REVERSE":
                turn(o, C)
            settle(o, True)
        if not n:
            self.report({"INFO"}, "Il faut un calque dont la position a au moins deux clés")
            return {"CANCELLED"}
        context.scene.frame_set(context.scene.frame_current)
        T().redraw()
        return {"FINISHED"}


def turn(o, C):
    """Mêmes instants, même allure, chemin inverse : valeurs et tangentes s'échangent d'un bout à l'autre"""
    grips = [(s.kind(), s.grip(1), s.grip(-1)) for s in Model(read(o), tuple(o.location)).segs]
    for fc in C.values():
        K = fc.keyframe_points
        for k, (y, a, b) in zip(K, [(k.co.y, *tangent(k)) for k in reversed(K)]):
            k.co.y = y
            if fc.array_index < 2:
                put(k, b, a)
    for s, (kind, a, b) in zip(Model(read(o), tuple(o.location)).segs, grips):
        for i in s.rows if kind == 2 else ():
            for f, h, (u, p), side in ((s.f0, "handle_right", a, 1), (s.f1, "handle_left", b, -1)):
                k = key_at(C[i], f)
                k.handle_left_type = k.handle_right_type = "FREE"
                setattr(k, h, (f + side * u * (s.f1 - s.f0), k.co.y + side * p * s.vec[i]))
    for fc in C.values():
        fc.update()


class AK_OT_follow(bpy.types.Operator):
    """Fait parcourir un tracé aux calques sélectionnés : choisir la forme (dessinée à la plume) et les calques à déplacer. Des clés se posent sur la Position, à vitesse constante, et se retouchent ensuite comme les autres"""
    bl_idname = "nemo_kit.follow_path"
    bl_label = "Suivre un tracé"
    bl_options = {"REGISTER", "UNDO"}
    seconds: FloatProperty(name="Durée (s)", default=2, min=.05, soft_max=30)
    constant: BoolProperty(name="Vitesse constante", default=True, description="Les clés du milieu flottent dans le temps")
    ease: BoolProperty(name="Départ et arrivée adoucis", default=False)
    orient: BoolProperty(name="Orienter le long du tracé", default=False)

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"

    def execute(self, context):
        L = [o for o in T().picked_layers(context) if not o.hide_select]
        shapes = [o for o in L if o.type == "CURVE" and outline(o)]
        act = context.object if context.object in shapes else shapes[0] if shapes else None
        movers = [o for o in L if o is not act and o.type != "CAMERA"]
        if not act or not movers:
            self.report({"INFO"}, "Sélectionner une forme dessinée à la plume et le calque qui doit la suivre")
            return {"CANCELLED"}
        path, now = outline(act), context.scene.frame_current
        fps = context.scene.render.fps / context.scene.render.fps_base
        for o in movers:
            f0 = T().here(context, o, "location")       # au temps du calque
            follow(o, path, f0, f0 + max(1, round(self.seconds * fps)), self.constant)
            if self.ease:
                C = curves(o)
                for fc in C.values():
                    K = fc.keyframe_points
                    a, b, c, d = K[0], K[1], K[-2], K[-1]
                    a.interpolation = c.interpolation = "BEZIER"
                    for k in K:
                        k.handle_left_type = k.handle_right_type = "FREE"
                    a.handle_right, d.handle_left = (a.co.x + (b.co.x - a.co.x) * .3333, a.co.y), (d.co.x - (d.co.x - c.co.x) * .3333, d.co.y)
                    fc.update()
                settle(o, True)
            o.ak_orient = self.orient
        T().pick(context, movers)
        context.scene.frame_set(now)
        T().redraw()
        return {"FINISHED"}


class AK_MT_traj(bpy.types.Menu):
    bl_label = "Trajectoire"

    def draw(self, context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.traj_hand", text="Dessiner à la souris…")
        l.operator("nemo_kit.follow_path", text="Suivre un tracé")
        l.separator()
        for do in ("ROVE", "FIX"):
            l.operator("nemo_kit.trajectory", text=bpy.ops.nemo_kit.trajectory.get_rna_type().properties["do"].enum_items[do].name).do = do
        l.separator()
        for do in ("SMOOTH", "STRAIGHT", "REVERSE"):
            l.operator("nemo_kit.trajectory", text=bpy.ops.nemo_kit.trajectory.get_rna_type().properties["do"].enum_items[do].name).do = do


classes = (AK_OT_traj, AK_OT_follow, AK_MT_traj)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
