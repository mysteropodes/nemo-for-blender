"""Cadre de sélection des calques de dessin. Blender mesure le sien sur la première image du dessin, et il resterait en arrière :
pour ces calques, on le remplace par celui-ci, qui suit l'image affichée. Pour les autres, on garde le dessin du cadre de Blender.
Partout, les gestes sont les nôtres (snap.py) : déplacer et redimensionner accrochent aux autres calques quand « Aligner » est allumé."""
import bpy
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
from . import anchor_vue, fx_cadre, fx_points, motion_path, rulers
from .cadres import box
from .gfx import Pen
from .reperes import T, in_comp
from .style import rgb

PARTS = [(-1, -1), (1, -1), (1, 1), (-1, 1), (0, -1), (1, 0), (0, 1), (-1, 0)]      # coins, puis milieux des côtés
_handle = None
_last = []                          # les calques choisis et leur place, au dernier cadre mesuré


def special(o):
    """Blender mesure mal ce calque : dessin, dossier, texte posé sur un tracé ou à plusieurs styles"""
    return o.type == "GREASEPENCIL" or "ak_ctl" in o or "AK Tracé" in o.modifiers or "AK Styles" in o.modifiers


def ours(context):
    """Les calques à encadrer, s'il y a un dessin ou un dossier parmi eux"""
    try:
        if context.mode != "OBJECT" or not in_comp(context.scene):
            return []
        L = [o for o in context.selected_objects if not o.hide_select]
        if not any(special(o) for o in L):
            return []
        from .outil_actif import current
        return L if current(context) == "SELECT" else []
    except (AttributeError, ReferenceError):
        return []


def others(context):
    """Les calques qui gardent le cadre de Blender"""
    try:
        if context.mode != "OBJECT" or not in_comp(context.scene):
            return []
        L = [o for o in context.selected_objects if not o.hide_select and o.type != "EMPTY"]
        if not L or any(special(o) for o in L):
            return []
        from .outil_actif import current
        return L if current(context) == "SELECT" else []
    except (AttributeError, ReferenceError):
        return []


def nulls(context):
    """Un ou plusieurs nuls seuls : ils se tirent par leur centre"""
    try:
        if context.mode != "OBJECT" or not in_comp(context.scene):
            return []
        L = [o for o in context.selected_objects if not o.hide_select]
        from .outil_actif import current
        return L if L and all(o.type == "EMPTY" and "ak_ctl" not in o for o in L) and current(context) == "SELECT" else []
    except (AttributeError, ReferenceError):
        return []


def follow(context):
    """Changer une clé déplace le calque sans que Blender rafraîchisse son cadre : réécrire une valeur à l'identique le lui demande"""
    for o in context.selected_objects:
        if not o.hide_select:
            o.delta_location = o.delta_location


def plain(o):
    """Le cadre que Blender dessine : celui du calque avant ses effets, comme dans After"""
    if o.type not in {"MESH", "CURVE", "FONT"}:
        return box(o)
    a, b, c, d = fx_cadre.frame(o)
    return [Vector((x, y, 0)) for x in (a, c) for y in (b, d)]


def rect(L, box=box):
    """Fonction (u, v de -1 à 1) → point de la compo. Un seul calque : le cadre tourne avec lui"""
    m = L[0].matrix_world if len(L) == 1 else None
    P = box(L[0]) if m else [o.matrix_world @ c for o in L if o.type != "EMPTY" for c in box(o)] or [L[0].matrix_world.translation]
    lo, hi = (Vector([f(p[i] for p in P) for i in range(3)]) for f in (min, max))
    mid, half = (lo + hi) / 2, (hi - lo) / 2

    def at(u, v):
        p = Vector((mid.x + u * half.x, mid.y + v * half.y, mid.z))
        return m @ p if m else p
    return at


def hit(context, mx, my):
    """Rang de la poignée, 8 pour l'intérieur, ou None"""
    L = ours(context)
    mine = bool(L)
    L = L or others(context) or nulls(context)
    if not L or motion_path.hit(context, mx, my) or fx_points.hit(context, mx, my) or rulers.hit(context, mx, my):
        return None
    if not mine and (L[0].type == "EMPTY" or middle(context, mx, my)):
        p = location_3d_to_region_2d(context.region, context.region_data, L[0].matrix_world.translation)
        return 8 if L[0].type != "EMPTY" or p and (p - Vector((mx, my))).length < 16 * (T().px(1) if T() else 1) else None
    at, m = rect(L, box if mine else plain), Vector((mx, my))
    P = [location_3d_to_region_2d(context.region, context.region_data, at(*q)) for q in PARTS]
    if any(p is None for p in P):
        return None
    r = (8 if mine else 11) * (T().px(1) if T() else 1)
    near = min(range(8), key=lambda i: (P[i] - m).length)
    if (P[near] - m).length < r:
        return near
    c = [(b.x - a.x) * (m.y - a.y) - (b.y - a.y) * (m.x - a.x) for a, b in zip(P[:4], P[1:4] + P[:1])]
    return 8 if all(v >= 0 for v in c) or all(v <= 0 for v in c) else None


def middle(context, mx, my):
    """Là où la poignée centrale de Blender prendrait le geste : autour du centre, et tout l'intérieur d'un petit calque"""
    L = others(context)
    if not L or motion_path.hit(context, mx, my) or fx_points.hit(context, mx, my) or rulers.hit(context, mx, my):
        return False
    at, m, u = rect(L, plain), Vector((mx, my)), T().px(1) if T() else 1
    P = [location_3d_to_region_2d(context.region, context.region_data, at(*q)) for q in PARTS[:4] + [(0, 0)]]
    if any(p is None for p in P):
        return False
    X, Y = P[1] - P[0], P[3] - P[0]
    w, h = X.length, Y.length
    if min(w, h) < 1:
        return False
    d = m - P[4]
    x, y = abs(d.dot(X) / w), abs(d.dot(Y) / h)         # distances au centre, dans l'axe du calque
    near = lambda v, side: v <= max(side / 2 - min(8 * u, side / 10), 3) and (v <= 26 * u or side < 90 * u)
    return near(x, w) and near(y, h)


class AK_OT_drag_layer(bpy.types.Operator):
    """Déplacer le calque sous le curseur"""
    bl_idname = "nemo_kit.drag_layer"
    bl_label = "Déplacer le calque"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        """Comme dans After, le calque du dessus passe devant celui déjà choisi ; un calque de derrière, jamais"""
        was, act = list(context.selected_objects), context.view_layer.objects.active
        if others(context):                             # un dessin choisi se tire aussi par ses vides
            depth, g = context.region_data.view_matrix, context.region
            front = lambda L: max((depth @ o.matrix_world.translation).z for o in L)
            at = (event.mouse_prev_press_x - g.x, event.mouse_prev_press_y - g.y)
            bpy.ops.view3d.select(select_passthrough=True, deselect_all=True, location=at)
            now = list(context.selected_objects)
            if set(now) != set(was) and (not now or front(now) <= front(was)):
                for o in now:
                    o.select_set(False)
                for o in was:
                    o.select_set(True)
                context.view_layer.objects.active = act
        return bpy.ops.nemo_kit.move("INVOKE_DEFAULT", True) and {"FINISHED"}


class AK_GT_cage(bpy.types.Gizmo):
    """Une poignée, ou l'intérieur : zone sensible, sans dessin"""
    bl_idname = "AK_GT_cage"
    __slots__ = ("part", "op")

    def draw(self, context):
        pass

    def test_select(self, context, location):
        try:
            return 0 if hit(context, *location) == self.part else -1
        except (AttributeError, ReferenceError):
            return -1


class AK_GGT_cage(bpy.types.GizmoGroup):
    bl_idname = "AK_GGT_cage"
    bl_label = "Cadre du dessin"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_options = {"PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and context.space_data.overlay.show_overlays and bool(ours(context) or others(context) or nulls(context))

    @classmethod
    def setup_keymap(cls, keyconfig):                   # un simple clic doit encore choisir un calque
        km = keyconfig.keymaps.new(name="Nemo Kit : cadre", space_type="VIEW_3D", region_type="WINDOW")
        km.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "CLICK_DRAG", shift=-1, ctrl=-1, oskey=-1)       # Alt+glisser tourne la vue
        return km

    def setup(self, context):
        for i in range(9):
            g = self.gizmos.new("AK_GT_cage")
            g.part, g.use_tooltip = i, False          # pas de bulle sur l'image quand la souris s'y repose
            g.op = g.target_set_operator("nemo_kit.grow" if i < 8 else "nemo_kit.drag_layer")
            if i < 8:
                g.op.part = i


def _draw():
    c = bpy.context
    try:
        L = ours(c) if c.region_data is not None and c.space_data.overlay.show_overlays and not c.screen.is_animation_playing else []
        if not L:
            return
        at, p, u = rect(L), Pen(), T().px if T() else (lambda v: v)
        P = [location_3d_to_region_2d(c.region, c.region_data, at(*q)) for q in PARTS]
        if any(q is None for q in P):
            return
        white, dark = rgb("FFFFFF"), rgb("10141C")
        p.line(P[:4], dark[:3] + (.5,), u(2.4), closed=True)
        p.line(P[:4], white, u(1), closed=True)
        for q in P:
            p.box(q.x, q.y, u(2.6), u(2.6), white, 0, dark, u(1))
        p.flush()
    except ReferenceError:
        pass


def _views():
    return [a.spaces.active for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == "VIEW_3D"]


@bpy.app.handlers.persistent
def _moved(*_a):
    """Un calque choisi bouge aussi par son parent, par plusieurs parents ou par une expression : Blender laisse alors son cadre à l'image d'avant.
    Réécrire un réglage de la vue à l'identique lui fait remesurer le cadre, sans toucher au projet. Pendant la lecture, rien : le cadre se recale à l'arrêt"""
    c = bpy.context
    try:
        if any(w.screen.is_animation_playing for w in c.window_manager.windows) or bpy.app.is_job_running("RENDER") or not in_comp(c.scene):
            return
        now = [(o.as_pointer(), *(v for r in o.matrix_world for v in r)) for o in c.view_layer.objects.selected]
        if now != _last:
            _last[:] = now
            for v in _views() if now else ():
                v.show_gizmo_tool = v.show_gizmo_tool
    except (AttributeError, ReferenceError):
        pass


@bpy.app.handlers.persistent
def _stopped(*_a):
    """La lecture n'est pas tout à fait finie quand Blender prévient"""
    if not bpy.app.timers.is_registered(_moved):
        bpy.app.timers.register(_moved, first_interval=.02)


def upright(context):
    """Un seul calque : son cadre tourne avec lui. Plusieurs : un cadre droit, celui que mesurent rect et ses poignées ; Blender l'aurait penché comme le calque actif"""
    L = others(context)
    if L:
        slot, w = context.scene.transform_orientation_slots[0], "LOCAL" if len(L) == 1 else "GLOBAL"
        if slot.type != w:
            slot.type = w


def sync():
    """Le cadre de Blender s'efface quand le nôtre est là"""
    _moved()
    try:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == "VIEW_3D":
                    g = next(r for r in a.regions if r.type == "WINDOW")
                    with bpy.context.temp_override(window=w, area=a, region=g):
                        on = not ours(bpy.context) and not anchor_vue.turning(bpy.context)
                        upright(bpy.context)
                    if a.spaces.active.show_gizmo_tool != on:
                        a.spaces.active.show_gizmo_tool = on
    except (AttributeError, StopIteration, ReferenceError, RuntimeError):
        pass


@bpy.app.handlers.persistent
def _watch(*_a):
    if not bpy.app.timers.is_registered(sync):
        bpy.app.timers.register(sync, first_interval=0)


classes = (AK_OT_drag_layer, AK_GT_cage, AK_GGT_cage)
HOOKS = tuple((h, _watch) for h in ("depsgraph_update_post", "undo_post", "redo_post", "load_post")) + (("frame_change_post", _moved), ("animation_playback_post", _stopped))


def register():
    global _handle
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")
        for h, f in HOOKS:
            getattr(bpy.app.handlers, h).append(f)


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == "VIEW_3D":
                    a.spaces.active.show_gizmo_tool = True
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
