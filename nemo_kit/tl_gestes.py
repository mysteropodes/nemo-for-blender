"""Ce que les gestes de la timeline partagent : l'aimant, le rectangle de sélection, les deux bandes du haut, et la valeur qu'on tire."""
import bpy
from bpy.props import IntProperty, StringProperty
from . import tl_appui, tl_bords, tl_data, tl_keys, traj
from .units import T

PULL = 8                                                # l'aimant attrape à cette distance
AXES = tl_data.AXES


# ---------------------------------------------------------------- l'aimant
def magnet(context, points, d, still=()):
    """(écart corrigé, image qui attire ou None). points : les images tirées, au temps de la timeline ; still : les calques que le geste emporte, qui n'attirent pas"""
    t, sc = T(), context.scene
    goals = {sc.frame_current, sc.frame_start, sc.frame_end + 1, *(m.frame for m in sc.timeline_markers)}
    layers = t.layers(context)
    for o in layers:
        if o not in still:
            a, b = t.span_of(o, sc)
            goals |= {a + t.late(o, t.BAR), b + 1 + t.late(o, t.BAR)}
        goals |= {k.co.x + t.late(o) for fc in t.all_curves([o]) for k in fc.keyframe_points if not k.select_control_point}
    reach, best = t.px(PULL) * t.frames_per_pixel(context.region), None
    for p in points:
        near = min(goals, key=lambda g: abs(g - p - d))
        gap = near - p - d
        if abs(gap) <= reach and (best is None or abs(gap) < abs(best[0])):
            best = gap, near
    return (d + round(best[0]), best[1]) if best else (d, None)


# ---------------------------------------------------------------- le rectangle
def pick_in_box(context, rect, extend=False):
    """Prend ce que le rectangle touche : clés, points d'entrée et de sortie, calques et dossiers par leur barre"""
    t, region = T(), context.region
    x0, y0, x1, y1 = rect
    y1 = min(y1, t.marker_band(region)[0])              # rien de ce qui est caché sous les bandes du haut
    if not extend:
        t.drop_keys(context)
    rows, subs, *_ = t.rows(context, region)
    hit, edges = [], tl_bords.in_box(context, rows, subs, (x0, y0, x1, y1))
    for o, a, b, low, high in tl_bords.bars(context, rows, subs):
        if low <= y1 and high >= y0 and t.x_of(region, a) <= x1 and t.x_of(region, b + 1) >= x0:
            hit.append(o)
    for o, p, low, high, ci in subs:
        if p.startswith("\x00") or o.hide_select or not y0 <= (low + high) / 2 <= y1:
            continue
        for fc in t.curves_for(o, p, ci):
            for k in fc.keyframe_points:
                if x0 <= t.x_of(region, k.co.x, t.late(o, p)) <= x1:
                    tl_keys.pick_key(k)
                    hit.append(o)
    for o, side in edges:
        tl_bords.put(o, side)
    t.pick(context, list(dict.fromkeys(hit)), extend=extend)


# ---------------------------------------------------------------- les bandes du haut
def on_band(context, mx, my):
    """("WORK", bord ou milieu), ("MARK", marqueur ou None), ou None hors des bandes"""
    t, region, sc = T(), context.region, context.scene
    w0, w1 = t.work_band(region)
    m0, m1 = t.marker_band(region)
    if w0 <= my < w1:
        a, b = t.work_span(sc)
        x0, x1, e = t.x_of(region, a), t.x_of(region, b + 1), t.px(t.EDGE_GRAB)
        if min(abs(mx - x0), abs(mx - x1)) <= e:
            return "WORK", "IN" if abs(mx - x0) < abs(mx - x1) else "OUT"
        return "WORK", "MOVE" if x0 < mx < x1 else None
    if m0 <= my < m1:
        near = min(sc.timeline_markers, key=lambda m: abs(t.x_of(region, m.frame) - mx), default=None)
        return "MARK", near if near is not None and abs(t.x_of(region, near.frame) - mx) <= t.px(7) else None
    return None


def work_at(kind, a, b, d):
    """Les bornes ne se croisent jamais, et ne descendent pas sous 0"""
    if kind == "MOVE":
        d = max(d, -a)
        return a + d, b + d
    return (max(0, min(a + d, b)), b) if kind == "IN" else (a, max(b + d, a))


def double(context, event):
    """Double-clic dans la zone des barres. Rend vrai s'il a servi"""
    from . import precomp
    t, sc, mx, my = T(), context.scene, event.mouse_region_x, event.mouse_region_y
    z = on_band(context, mx, my)
    if z:
        if z[0] == "WORK":
            bpy.ops.nemo_kit.work_area("EXEC_DEFAULT", True, side="FULL")
        elif z[1] is not None:
            bpy.ops.nemo_kit.marker_name("INVOKE_DEFAULT", marker=z[1].name)
        else:
            bpy.ops.nemo_kit.marker("EXEC_DEFAULT", True, frame=round(context.region.view2d.region_to_view(mx, 0)[0]))
        return True
    rows, subs, top, _h = t.rows(context, context.region)
    if my >= t.marker_band(context.region)[0] or sc.ak_2d:
        return False
    for o, a, b, low, high in tl_bords.bars(context, rows, subs):
        if low <= my <= high and t.x_of(context.region, a) <= mx <= t.x_of(context.region, b + 1):
            c = precomp.folder(o, sc)
            if c:                                       # comme After : une précomp s'ouvre
                precomp.enter(context, c)
                return True
            if o.type == "FONT":
                return edit(context, o)
            return False
    return False


def edit(context, o):
    """Double-clic sur un texte : son contenu se modifie dans la compo"""
    area = next((a for a in context.window.screen.areas if a.type == "VIEW_3D"), None)
    if area is None or context.mode != "OBJECT":
        return False
    T().pick(context, [o])
    with context.temp_override(area=area, region=next(r for r in area.regions if r.type == "WINDOW")):
        bpy.ops.nemo_kit.edit_text("INVOKE_DEFAULT", True)
    return True


# ---------------------------------------------------------------- une clé à la tête de lecture
def flip_key(context, o, p, ci=None):
    """Losange : retire la clé posée à la tête de lecture, ou en pose une"""
    from .temps_lecture import case, clock
    t, f = T(), context.scene.frame_current
    f = case(clock(context.scene, f)(o))                # à l'heure du dossier, quand il est remappé
    if p == "ak_dessins":                               # un dessin : le losange passe par les commandes d'Animation 2D
        C = t.curves_for(o, p)
        here = [k for fc in C for k in fc.keyframe_points if abs(k.co.x - f) < tl_keys.BY_FRAME]
        for k in here:
            C[0].keyframe_points.remove(k)
        if here:
            C[0].update()
        elif C:
            C[0].keyframe_points.insert(f)
        return
    C = t.curves_for(o, p, ci)
    if any(abs(k.co.x - f) < tl_keys.BY_FRAME for fc in C for k in fc.keyframe_points):
        for fc in C:
            for i in reversed([i for i, k in enumerate(fc.keyframe_points) if abs(k.co.x - f) < tl_keys.BY_FRAME]):
                fc.keyframe_points.remove(fc.keyframe_points[i])
            fc.update()
        tl_keys.drop_empty(o)
        o.update_tag()
    else:
        if p == tl_data.OPACITY:
            t.prepare_opacity(o)
        tl_data.add_key(o, p, ci, f)
    if p == "location" and traj.on(o):
        traj.settle(o)


# ---------------------------------------------------------------- tirer une valeur
class AK_OT_tl_value(bpy.types.Operator):
    "Tirer une valeur pour la changer ; un simple clic permet de la taper"
    bl_idname = "nemo_kit.tl_value"
    bl_label = "Régler une valeur"
    bl_options = {"UNDO"}
    name: StringProperty()
    path: StringProperty()
    index: IntProperty(default=-1)

    @tl_appui.follows
    def invoke(self, context, event):
        o = context.scene.objects.get(self.name)
        if o is None:
            return {"CANCELLED"}
        self.o, self.i = o, None if self.index < 0 else self.index
        self.x = self.last = event.mouse_region_x
        self.was = self.v = T().read_value(o, self.path, self.i)
        self.keep, self.live = self.memory(), False
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def memory(self):
        """La valeur entière : une échelle liée entraîne les autres axes"""
        v = tl_data.value(self.o, self.path)
        return tuple(v) if tl_data.many(v) else v

    def rewind(self):
        v = tl_data.value(self.o, self.path)
        if tl_data.many(v) and tl_data.many(self.keep) and not self.expr():
            for n, q in enumerate(self.keep):
                v[n] = q
            self.o.update_tag()
        else:
            T().write_value(self.o, self.path, self.i, self.was)

    def expr(self):
        from . import exprs
        return exprs.on(self.o, self.path)

    def pull(self, context, event):
        """La valeur suit la souris jusqu'ici"""
        t, o, p, i, x = T(), self.o, self.path, self.i, event.mouse_region_x
        if not self.live:
            if abs(x - self.x) < 2:
                return
            self.live = True
            if not o.select_get():
                t.pick(context, [o], extend=True)
            context.window.cursor_modal_set("SCROLL_X")
        fast = 10 if event.shift else .1 if event.ctrl or event.oskey else 1
        self.v += (x - self.last) * t.drag_step(p) * fast          # pas à pas : changer de touche en route ne fait rien sauter
        self.last = x
        t.write_value(o, p, i, self.v)
        axis = "" if i is None else " " + AXES[i]
        context.area.header_text_set(f"{o.name}  {t.name_of(p)}{axis} : {t.value_text(p, t.read_value(o, p, i))}   (Maj : 10 fois plus, Cmd : précis, Échap : annuler)")
        t.redraw()

    def modal(self, context, event):
        t, o, p, i = T(), self.o, self.path, self.i
        if event.type == "MOUSEMOVE":
            self.pull(context, event)
            return {"RUNNING_MODAL"}
        stop = event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS"
        if not stop and not (event.type == "LEFTMOUSE" and event.value == "RELEASE"):
            return {"RUNNING_MODAL"}
        if not stop:
            self.pull(context, event)                   # geste éclair : le relâchement peut arriver avant le dernier mouvement
        if self.live:
            context.window.cursor_modal_restore()
            context.area.header_text_set(None)
            if stop:
                self.rewind()
            else:
                t.write_value(o, p, i, self.v)          # Blender a pu rejouer l'animation entre-temps, et reprendre l'ancienne valeur
                t.key_if_animated(context, o, p, i)
            t.redraw()
            return {"CANCELLED"} if stop else {"FINISHED"}
        if not stop:
            bpy.ops.nemo_kit.value_type("INVOKE_DEFAULT", name=self.name, path=p, index=self.index)
        return {"CANCELLED"}


class AK_OT_tl_escape(bpy.types.Operator):
    "Échap dans la timeline : ne plus rien choisir, ni clé, ni point d'entrée ou de sortie, ni calque"
    bl_idname = "nemo_kit.tl_escape"
    bl_label = "Tout désélectionner dans la timeline"
    bl_options = {"UNDO"}

    def invoke(self, context, event):
        t = T()
        if not t.is_open(context) or context.region.type not in {"WINDOW", "CHANNELS"} or context.screen.is_animation_playing or context.scene.ak_2d:
            return {"PASS_THROUGH"}
        if not (tl_bords.chosen(context) or t.picked_keys(context) or t.picked_layers(context)):
            return {"PASS_THROUGH"}
        t.drop_keys(context)
        t.pick(context, [])
        t.redraw()
        return {"FINISHED"}


classes = (AK_OT_tl_value, AK_OT_tl_escape)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
