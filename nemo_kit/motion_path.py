"""La trajectoire de la Position sur la compo, comme dans After : un point par image, un carré par clé, à attraper à la souris.
Glisser un carré déplace la clé. Alt+glisser en sort des poignées qui courbent la trajectoire. Alt+clic remet un angle.
La forme du chemin et la vitesse sont séparées : voir traj.py."""
import math
import bpy
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from . import courbes, graph_edit, traj, traj_cles
from .gfx import Pen
from .reperes import T, in_comp
from .style import rgb

sel = {"o": "", "f": 0}                                 # clé choisie, dont les poignées se voient
_handle = None
MAX = 600                                               # au-delà, on espace les points


def curves(o):
    out = {fc.array_index: fc for fc in T().curves_for(o, "location")} if T() else {}
    return out if any(len(fc.keyframe_points) > 1 for fc in out.values()) else {}


def frames(C):
    return sorted({round(k.co.x, 2) for fc in C.values() for k in fc.keyframe_points})


def key_at(fc, f):
    return next((k for k in fc.keyframe_points if abs(k.co.x - f) < .05), None)


def at(o, C, f):
    return Vector([C[i].evaluate(f) if i in C else o.location[i] for i in range(3)]) + traj.offset(o, f)


def arms(o, C, f):
    """Les deux poignées d'une clé, en positions"""
    base = at(o, C, f)
    if traj_cles.on(o):
        return [base + v for v in traj_cles.tangents(o, f, C)]
    out = []
    for side in ("handle_left", "handle_right"):
        v = base.copy()
        for i, fc in C.items():
            k = key_at(fc, f)
            if k:
                v[i] = getattr(k, side).y
        out.append(v)
    return out


def basis(o):
    return o.parent.matrix_world @ o.matrix_parent_inverse if o.parent else None


def world(o, v):
    m = basis(o)
    return m @ v if m else v


def shown(context):
    """Les calques dont on voit la trajectoire"""
    if context.mode != "OBJECT" or not in_comp(context.scene) or context.scene.ak_2d or not T() or not context.space_data.overlay.show_overlays or not context.scene.ak_paths:
        return []
    from .outil_actif import current
    if current(context) not in ("SELECT", "ROTATE", "ANCHOR") or context.screen.is_animation_playing:
        return []
    return [(o, C) for o in context.selected_objects[:8] if o.type != "CAMERA" for C in (curves(o),) if C]


def hit(context, mx, my):
    """(calque, courbes, image, "KEY", "HL" ou "HR") sous la souris"""
    m, u = Vector((mx, my)), T().px(1)
    scr = lambda o, v: location_3d_to_region_2d(context.region, context.region_data, world(o, v))
    best = None
    for o, C in shown(context):
        if o.hide_select:
            continue
        K = frames(C)
        if sel["o"] == o.name and any(abs(f - sel["f"]) < .05 for f in K):
            c = scr(o, at(o, C, sel["f"]))
            for kind, v in zip(("HL", "HR"), arms(o, C, sel["f"])):
                p = scr(o, v)
                if p and c and (p - c).length > 6 * u and (p - m).length < 8 * u:
                    return o, C, sel["f"], kind
        for f in K:
            p = scr(o, at(o, C, f))
            d = (p - m).length if p else 99
            # à égalité, la clé de l'image affichée passe devant : c'est elle qu'on voit bouger
            if d < 8 * u and (best is None or (d, abs(f - context.scene.frame_current)) < best[0]):
                best = (round(d), abs(f - context.scene.frame_current)), (o, C, f, "KEY")
    return best[1] if best else None


class AK_OT_path(bpy.types.Operator):
    "Trajectoire : glisser une clé la déplace. Alt+glisser courbe la trajectoire, Alt+clic remet un angle"
    bl_idname = "nemo_kit.path"
    bl_label = "Trajectoire"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        if context.region_data is None or context.region.type != "WINDOW":
            return {"PASS_THROUGH"}
        h = hit(context, event.mouse_region_x, event.mouse_region_y)
        if not h:
            if sel["o"]:
                sel["o"] = ""
                context.area.tag_redraw()
            return {"PASS_THROUGH"}
        o, C, self.f, self.kind = h
        self.o, self.x, self.y, self.moved, self.alt = o.name, event.mouse_region_x, event.mouse_region_y, False, event.alt
        sel.update(o=o.name, f=self.f)
        self.rows, self.old = {i: graph_edit.read(fc) for i, fc in C.items()}, list(o[traj_cles.KEY]) if traj_cles.on(o) else None
        if self.alt or self.kind != "KEY":              # la forme va changer, pas la vitesse
            traj.adopt(o)
            C = curves(o)
        self.at = self.local(context, o, C, event)
        self.keep = {i: (k.co.y, k.handle_left.y, k.handle_right.y) for i, fc in C.items() if (k := key_at(fc, self.f))}
        self.arms, self.base = arms(o, C, self.f), at(o, C, self.f)
        T().drop_keys(context)
        for fc in C.values():
            k = key_at(fc, self.f)
            if k:
                k.select_control_point = True
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def local(self, context, o, C, event):
        """Point de la compo sous la souris, dans le repère de la Position"""
        c, a = (event.mouse_region_x, event.mouse_region_y), (context.region, context.region_data)
        p, d = region_2d_to_origin_3d(*a, c), region_2d_to_vector_3d(*a, c)
        z = world(o, at(o, C, self.f)).z
        q = p + d * ((z - p.z) / d.z) if abs(d.z) > 1e-6 else p
        m = basis(o)
        return m.inverted_safe() @ q if m else q

    def modal(self, context, event):
        o = bpy.data.objects.get(self.o)
        C = curves(o) if o else None
        if not C:
            return {"CANCELLED"}
        if event.type == "MOUSEMOVE":
            if not self.moved and math.hypot(event.mouse_region_x - self.x, event.mouse_region_y - self.y) < 4:
                return {"RUNNING_MODAL"}
            self.moved = True
            d = self.local(context, o, C, event) - self.at
            if event.shift:                             # Maj : un seul axe, comme dans After
                d = Vector((d.x, 0, 0)) if abs(d.x) > abs(d.y) else Vector((0, d.y, 0))
            self.apply(o, C, d, event.alt)
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            if not self.moved and self.alt and self.kind == "KEY":
                traj_cles.set_tangents(o, self.f, (0, 0), (0, 0), C)
            self.done(context, C)
            return {"FINISHED"}
        elif event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            for i, fc in list(C.items()) if self.old is None else ():      # la courbure a pu ajouter des clés, ou tout un axe
                keep = {round(r[0], 3) for r in self.rows.get(i, ())}
                for k in reversed(range(len(fc.keyframe_points))):
                    if keep and round(fc.keyframe_points[k].co.x, 3) not in keep:
                        fc.keyframe_points.remove(fc.keyframe_points[k], fast=True)
                if not keep:
                    courbes._drop(o, "location", i)
            C = curves(o)
            for i, R in self.rows.items():
                graph_edit.write(C[i], R, list(range(len(R))))
                for k, r in zip(C[i].keyframe_points, R):
                    for a in ("amplitude", "period", "back"):
                        setattr(k, a, r[6][a])
            if self.old is None and traj_cles.on(o):
                for i in (0, 1):
                    o.driver_remove(traj.OFF, i)
                    o.delta_location[i] = 0
                del o[traj_cles.KEY]
            self.done(context, C)
            return {"CANCELLED"}
        else:
            return {"RUNNING_MODAL"}
        self.done(context, C)
        return {"RUNNING_MODAL"}

    def apply(self, o, C, d, alt):
        if self.kind == "KEY" and not self.alt:
            for i, q in self.keep.items():
                k = key_at(C[i], self.f)
                k.co.y, k.handle_left.y, k.handle_right.y = q[0] + d[i], q[1] + d[i], q[2] + d[i]
            return
        if self.kind == "KEY":                          # Alt : deux poignées symétriques sortent de la clé
            return traj_cles.set_tangents(o, self.f, -d, d, C)
        n = 0 if self.kind == "HL" else 1
        T2 = [a - self.base for a in self.arms]
        T2[n] = T2[n] + d
        other = T2[1 - n].length
        if not alt and other > 1e-5 and T2[n].length > 1e-5:                # l'autre poignée reste dans l'alignement
            T2[1 - n] = -T2[n].normalized() * other
        traj_cles.set_tangents(o, self.f, *T2, C)

    def done(self, context, C):
        for fc in C.values():
            fc.update()
        o = bpy.data.objects.get(self.o)
        if traj_cles.on(o):
            traj.settle(o)
        context.scene.frame_set(context.scene.frame_current)
        T().redraw()
        context.area.tag_redraw()


class AK_GT_path(bpy.types.Gizmo):
    """Zone sensible, sans dessin : l'outil Sélection de Blender prendrait sinon le clic avant nous"""
    bl_idname = "AK_GT_path"

    def draw(self, context):
        pass

    def test_select(self, context, location):
        try:
            return 0 if hit(context, *location) else -1
        except (ReferenceError, AttributeError):
            return -1


class AK_GGT_path(bpy.types.GizmoGroup):
    bl_idname = "AK_GGT_path"
    bl_label = "Trajectoire"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_options = {"PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and bool(shown(context))

    @classmethod
    def setup_keymap(cls, keyconfig):                   # Alt et Maj comptent aussi
        km = keyconfig.keymaps.new(name="Nemo Kit : trajectoire", space_type="VIEW_3D", region_type="WINDOW")
        km.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "PRESS", any=True)
        return km

    def setup(self, context):
        g = self.gizmos.new("AK_GT_path")
        g.use_tooltip = False
        g.target_set_operator("nemo_kit.path")


def _draw():
    c = bpy.context
    try:
        if c.region_data is None or not hasattr(c.scene, "ak_paths"):
            return
        L = shown(c)
        if not L:
            return
        p, u, white, dark = Pen(), T().px, rgb("FFFFFF"), rgb("10141C")
        for o, C in L:
            col = (*T().tint_of(o)[:3], 1)
            col = tuple(min(1, v * .6 + .4) for v in col[:3]) + (1,)       # assez clair pour se lire sur un fond sombre
            K = frames(C)
            scr = lambda v: location_3d_to_region_2d(c.region, c.region_data, world(o, v))
            a, b = K[0], K[-1]
            step = max(1, math.ceil((b - a) / MAX))
            n = [a + i * step for i in range(int((b - a) / step) + 1)] + [b]
            P = [scr(at(o, C, f)) for f in n]
            if any(q is None for q in P):
                continue
            way = P
            if traj_cles.on(o):                              # le chemin lui-même, lisse même quand le calque va vite
                z = at(o, C, a).z
                way = [q for s in traj.model(o).segs for q in ([scr(Vector((*v, z))) for v in s.pts] if s.bent else [scr(at(o, C, f)) for f in (s.f0, s.f1)])]
                way = way if all(q is not None for q in way) else P
            p.line([(q.x + 0, q.y - 0) for q in way], dark[:3] + (.35,), u(2.6))
            p.line(way, col[:3] + (.55,), u(1))
            last = None
            for q in P:                                 # les points trop serrés se fondraient en un trait
                if last is None or (q - last).length > u(3.2):
                    p.dot(q.x, q.y, u(1.5), col)
                    last = q
            for f in K:
                q, on = scr(at(o, C, f)), sel["o"] == o.name and abs(sel["f"] - f) < .05
                if on:
                    for v in arms(o, C, f):
                        h = scr(v)
                        if h and (h - q).length > u(6):
                            p.line([q, h], white[:3] + (.8,), u(1))
                            p.dot(h.x, h.y, u(3.4), white, dark, u(1))
                k = key_at(C.get(0) or C.get(1) or next(iter(C.values())), f)
                if k and traj.roving(k):                # clé flottante : un rond, comme dans After
                    p.dot(q.x, q.y, u(3.4), white if on else col, dark, u(1))
                else:
                    p.box(q.x, q.y, u(3.6), u(3.6), white if on else col, 0, dark, u(1))
        p.flush()
    except ReferenceError:
        pass


classes = (AK_OT_path, AK_GT_path, AK_GGT_path)


def register():
    global _handle
    bpy.types.Scene.ak_paths = bpy.props.BoolProperty(name="Trajectoires", description="Afficher la trajectoire des calques sélectionnés", default=True)
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.Scene.ak_paths
