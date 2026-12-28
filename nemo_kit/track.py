"""Suivi du mouvement et stabilisation, comme le panneau Suivi d'After. Le suivi lui-même est celui de Blender (libmv) ;
ici : les points dans la vue, l'analyse, et l'écriture des clés sur la cible ou sur la vidéo."""
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty, StringProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from mathutils import Vector
from .gfx import Pen, text
from .reperes import T, in_comp
from .style import rgb
from .track_points import WAS, add, chosen, corners, drop, ensure, frame, here, local, marks, nearest, points, run, shape, table, tune, video
from .track_poses import attach, automatic, pin, restore, steady

TINT = ("FFC14D", "5AD1FF", "8CF07A", "FF7AC8", "B79CFF", "FF8A66")
_handle, _grab = None, [None]


def _drawable(self, o):
    s = bpy.context.scene
    return in_comp(s) and o != bpy.context.object and o.name in s.objects and ("ak_calque" in o or o.type == "EMPTY")


class Suivi(bpy.types.PropertyGroup):
    kind: EnumProperty(name="Type", items=[("LOC", "Point", "Suit la position d'un détail contrasté"), ("FULL", "Point qui tourne et grandit", "Suit aussi la rotation et l'échelle du détail"),
                                          ("PLANE", "Surface plane", "Suit les quatre coins d'une surface : écran, affiche, écran de téléphone. Placer les coins à la main")])
    adapt: BoolProperty(name="S'adapter à chaque image", description="Compare avec l'image d'avant plutôt qu'avec la première : à cocher si le détail change d'aspect", default=False)
    target: PointerProperty(name="Cible", description="Le calque qui recevra le mouvement", type=bpy.types.Object, poll=_drawable)
    loc: BoolProperty(name="Position", default=True)
    rot: BoolProperty(name="Rotation", description="D'après deux points, ou un point qui tourne", default=False)
    size: BoolProperty(name="Échelle", description="D'après deux points, ou un point qui grandit", default=False)
    keep: BoolProperty(name="Garder l'écart", description="Le calque garde sa place par rapport au point, au lieu de venir dessus", default=False)
    result: EnumProperty(name="Résultat", items=[("SMOOTH", "Mouvement fluide", "Garde le mouvement de caméra, sans les secousses"), ("STILL", "Aucun mouvement", "Fige le cadre, comme sur un trépied")])
    soft: FloatProperty(name="Fluidité", description="Plus la valeur est haute, plus le mouvement est lisse", default=50, min=1, max=300, soft_max=100, precision=0, step=100, subtype="PERCENTAGE")
    crop: BoolProperty(name="Agrandir pour cacher les bords", default=True)
    voir_3d: BoolProperty(name="Voir les points 3D", description="Montre sur la vidéo les points du décor retrouvés par le suivi de caméra", default=True)


class AK_OT_track(bpy.types.Operator):
    "Analyser la vidéo à partir de l'image courante. Échap pour arrêter"
    bl_idname = "nemo_kit.track"
    bl_label = "Analyser"
    bl_options = {"REGISTER", "UNDO"}
    back: BoolProperty(options={"SKIP_SAVE"})
    one: BoolProperty(options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return ("Revenir d'une image" if p.back else "Avancer d'une image") if p.one else ("Analyser vers le début" if p.back else "Analyser vers la fin") + ". Échap pour arrêter"

    @classmethod
    def poll(cls, context):
        return bool(points(video(context.object)))

    def begin(self, context):
        s, src = context.scene, video(context.object)
        self.src, self.t = src.name, table(src, s)
        self.pts = chosen(src)
        if not self.one:                                # comme After : un point posé ici mais jamais analysé part avec les autres
            f = here(src, s)
            self.pts += [t for t in points(src) if t not in self.pts and len(t.markers) < 2 and f in marks(t)]
        for t in src.ak_clip.tracking.tracks:
            t.select = t in self.pts
        self.f = here(src, s)
        for t in self.pts:
            ensure(t, self.f)
            tune(t, s)
        self.names = [t.name for t in self.pts]
        self.last = 1 if self.back else max(self.t.values(), default=1)
        if self.back:
            self.last = min(self.t.values(), default=1)
        if self.one:
            self.last = self.f + (-1 if self.back else 1)

    def step(self, context, n):
        """Un morceau d'analyse → encore à faire ?"""
        c = bpy.data.objects[self.src].ak_clip
        n = min(n, abs(self.last - self.f))
        if n <= 0:
            return False
        try:
            f = run(context, c, self.f, n, self.back)
        except ValueError as e:
            self.report({"ERROR"}, str(e))
            return False
        self.f = f
        alive = [t for t in (c.tracking.tracks[k] for k in self.names) if f in marks(t)]
        for t in c.tracking.tracks:
            t.select = t in alive
        return bool(alive) and f != self.last

    def show(self, context):
        F = [f for f, v in self.t.items() if v == self.f]
        if F:
            context.scene.frame_current = F[-1] if self.back else F[0]

    def end(self, context):
        c = bpy.data.objects[self.src].ak_clip
        T_ = [c.tracking.tracks[k] for k in self.names]
        for t in c.tracking.tracks:
            t.select = t.name in self.names
        lost = [t.name for t in T_ if self.f not in marks(t)]
        self.show(context)
        if lost:
            k = [max(marks(t)) if not self.back else min(marks(t)) for t in T_ if t.name in lost]
            F = [f for f, v in self.t.items() if v == k[0]]
            if F:
                context.scene.frame_current = F[0]
            self.report({"WARNING"}, f"{', '.join(lost)} : perdu à l'image {F[0] if F else k[0]}. Replacer le point ici, puis relancer")
        T().redraw()

    def execute(self, context):
        self.begin(context)
        while self.step(context, 200):
            pass
        self.end(context)
        return {"FINISHED"}

    def invoke(self, context, event):
        if self.one or bpy.app.background:
            return self.execute(context)
        self.begin(context)
        self.timer = context.window_manager.event_timer_add(.01, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        stop = event.type in {"ESC", "RIGHTMOUSE"}
        if event.type == "TIMER" or stop:
            if stop or not self.step(context, 8):
                context.window_manager.event_timer_remove(self.timer)
                self.end(context)
                return {"FINISHED"}
            self.show(context)
        return {"RUNNING_MODAL"}


class AK_OT_track_do(bpy.types.Operator):
    bl_idname = "nemo_kit.track_do"
    bl_label = "Suivi"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("ADD", "Ajouter un point", "Pose un point au milieu de la vidéo ; le tirer sur un détail contrasté"), ("DROP", "Supprimer le point", "Enlève le point"),
                            ("APPLY", "Appliquer", "Donne le mouvement des points à la cible"), ("PIN", "Incruster (Quatre coins)", "La cible épouse la surface suivie, ou les quatre points"),
                            ("STEADY", "Stabiliser d'après les points", "La vidéo bouge à l'envers pour que les points restent en place"),
                            ("AUTO", "Stabilisation automatique", "Analyse toute la vidéo et enlève les secousses, sans rien poser"),
                            ("BACK", "Retirer la stabilisation", "Remet les clés d'avant"), ("NULL", "Nouvel objet nul comme cible", "Crée un objet nul et le choisit comme cible"), ("SELECT", "Choisir le point", "")])
    name: StringProperty(options={"SKIP_SAVE"})
    more: BoolProperty(options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return next(i.description for i in p.bl_rna.properties["do"].enum_items if i.identifier == p.do)

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and in_comp(context.scene) and video(context.object) is not None

    def invoke(self, context, event):
        self.more = event.shift
        return self.execute(context)

    def execute(self, context):
        s, o = context.scene, context.object
        src, u, bad = video(o), s.ak_suivi, ""
        P = chosen(src)
        if self.do == "ADD":
            n = len(points(src))
            try:
                t = add(src, s, (.5 + .06 * (n % 4) * (-1 if n % 2 else 1), .5))
            except ValueError as e:
                bad, t = str(e), None
            for q in points(src):
                q.select = q == t
        elif self.do == "SELECT":
            for q in points(src):
                q.select = q.name == self.name or (self.more and q.select)
        elif self.do == "DROP":
            bad = drop(src, [t.name for t in P if not self.name or t.name == self.name] or [self.name])
        elif self.do == "NULL":
            bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="NULL")
            u.target = context.object
            u.target.name = "Suivi " + src.name
            T().pick(context, [o])
        elif self.do in {"APPLY", "PIN"}:
            if u.target is None or u.target.name not in s.objects:
                bad = "Choisir d'abord un calque cible"
            elif u.target in {o, src}:
                bad = "La cible doit être un autre calque"
            else:
                bad = (attach if self.do == "APPLY" else pin)(context, src, u.target, P)
        elif self.do == "STEADY":
            bad = steady(context, o, src, P)
        elif self.do == "AUTO":
            wm = context.window_manager
            wm.progress_begin(0, 100)
            try:
                bad, z = automatic(context, o, src, lambda k: wm.progress_update(int(k * 100)))
            finally:
                wm.progress_end()
            if not bad:
                self.report({"WARNING"} if z > 1.35 else {"INFO"}, f"Vidéo stabilisée, agrandie à {z * 100:.0f} %" + (" : baisser la fluidité pour moins agrandir" if z > 1.35 else "") if u.crop else "Vidéo stabilisée")
        elif self.do == "BACK" and not restore(o):
            bad = "Ce calque n'est pas stabilisé"
        if bad:
            self.report({"WARNING"}, bad)
            return {"CANCELLED"}
        T().redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- dans la vue
def shown(context):
    """(calque vidéo, image de la vidéo, points) quand on peut les toucher"""
    try:
        o = context.object
        if context.mode != "OBJECT" or o is None or not o.select_get() or not in_comp(context.scene) or context.scene.ak_2d or not T() or context.screen.is_animation_playing:
            return None, 0, []
        src = video(o)
        P = points(src) if src else []
        return (src, here(src, context.scene), P) if P else (None, 0, [])
    except (AttributeError, ReferenceError):
        return None, 0, []


def screen(context, src, uv):
    return location_3d_to_region_2d(context.region, context.region_data, src.matrix_world @ Vector((*local(src, uv), 0)))


def under(context, mx, my):
    """(point, partie) sous la souris : C centre, 0-3 coin du motif, S0-S3 coin de la recherche"""
    src, f, P = shown(context)
    m, u, best = Vector((mx, my)), T().px(1) if T() else 1, None
    for t in P:
        k = nearest(t, f)
        if k is None:
            continue
        L = [(q, str(i), 7) for i, q in enumerate(corners(k))]
        a, b, c = np.array(k.search_min), np.array(k.search_max), np.array(k.co)
        L += [(c + (a[0] if x else b[0], a[1] if y else b[1]), f"S{i}", 7) for i, (x, y) in enumerate(((1, 1), (0, 1), (0, 0), (1, 0)))]
        for q, part, r in L:
            p = screen(context, src, q)
            d = (p - m).length if p else 99
            if d < r * u and (best is None or d < best[0]):
                best = d, t, part
        if best is None or best[1] != t:                # l'intérieur du motif le déplace
            Q = [screen(context, src, q) for q in corners(k)]
            if all(Q) and _in(Q, m):
                d = 8 * u
                if best is None or d < best[0]:
                    best = d, t, "C"
    return (src, f, *best[1:]) if best else None


def _in(Q, m):
    n = 0
    for a, b in zip(Q, Q[1:] + Q[:1]):
        if (a.y > m.y) != (b.y > m.y) and m.x < (b.x - a.x) * (m.y - a.y) / (b.y - a.y) + a.x:
            n += 1
    return n % 2 == 1


class AK_OT_track_point(bpy.types.Operator):
    "Déplacer le point de suivi, agrandir son motif ou sa zone de recherche"
    bl_idname = "nemo_kit.track_point"
    bl_label = "Déplacer un point de suivi"
    bl_options = {"REGISTER", "UNDO"}

    def uv(self, context, event, src):
        c, a = (event.mouse_region_x, event.mouse_region_y), (context.region, context.region_data)
        m = src.matrix_world.inverted_safe()
        p, d = m @ region_2d_to_origin_3d(*a, c), m.to_3x3() @ region_2d_to_vector_3d(*a, c)
        p = p + d * (-p.z / d.z) if abs(d.z) > 1e-6 else p
        lo, hi = frame(src)
        return (np.array(p[:2]) - lo) / (hi - lo)

    def invoke(self, context, event):
        h = under(context, event.mouse_region_x, event.mouse_region_y) if context.region_data and context.region.type == "WINDOW" else None
        if not h:
            return {"PASS_THROUGH"}
        src, self.f, t, self.part = h
        self.src, self.point = src.name, t.name
        for q in points(src):
            q.select = q == t or (event.shift and q.select)
        m = ensure(t, self.f)
        self.co, self.pat, self.room = np.array(m.co), np.array([tuple(c) for c in m.pattern_corners]), (np.array(m.search_min), np.array(m.search_max))
        self.at = self.uv(context, event, src)
        _grab[0] = t.name, self.part
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def put(self, d):
        src = bpy.data.objects[self.src]
        m = ensure(src.ak_clip.tracking.tracks[self.point], self.f)
        a, b = self.room
        gap = ((self.pat.min(0) - a) + (b - self.pat.max(0))) / 2
        if self.part == "C":
            m.co = self.co + d
        elif self.part[0] == "S":
            i = int(self.part[1])
            k = d * ((-1, 1, 1, -1)[i], (-1, -1, 1, 1)[i])
            shape(m, self.pat, np.maximum(gap + k, 0))
        elif bpy.context.scene.ak_suivi.kind == "PLANE":                # chaque coin est libre
            pat = self.pat.copy()
            pat[int(self.part)] += d
            c = pat.mean(0)
            m.co = self.co + c
            shape(m, pat - c, gap)
        else:
            i = int(self.part)
            r = np.maximum(abs(self.pat).max(0) + d * ((-1, 1, 1, -1)[i], (-1, -1, 1, 1)[i]), .004)
            shape(m, np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * r, gap)

    def modal(self, context, event):
        src = bpy.data.objects.get(self.src)
        if src is None:
            return {"CANCELLED"}
        if event.type == "MOUSEMOVE":
            self.put(self.uv(context, event, src) - self.at)
            context.area.tag_redraw()
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            _grab[0] = None
            T().redraw()
            return {"FINISHED"}
        elif event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            self.part = "C"
            self.put(np.zeros(2))
            m = ensure(src.ak_clip.tracking.tracks[self.point], self.f)
            shape(m, self.pat, ((self.pat.min(0) - self.room[0]) + (self.room[1] - self.pat.max(0))) / 2)
            _grab[0] = None
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}


class AK_GT_track(bpy.types.Gizmo):
    """Zone sensible, sans dessin"""
    bl_idname = "AK_GT_track"

    def draw(self, context):
        pass

    def test_select(self, context, location):
        try:
            return 0 if under(context, *location) else -1
        except (ReferenceError, AttributeError):
            return -1


class AK_GGT_track(bpy.types.GizmoGroup):
    bl_idname = "AK_GGT_track"
    bl_label = "Points de suivi"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_options = {"PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and bool(shown(context)[2])

    @classmethod
    def setup_keymap(cls, keyconfig):
        km = keyconfig.keymaps.new(name="Nemo Kit : points de suivi", space_type="VIEW_3D", region_type="WINDOW")
        km.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "PRESS", any=True)
        return km

    def setup(self, context):
        g = self.gizmos.new("AK_GT_track")
        g.use_tooltip = False
        g.target_set_operator("nemo_kit.track_point")


def _draw():
    c = bpy.context
    try:
        if c.region_data is None:
            return
        src, f, P = shown(c)
        if not P:
            return
        p, u, white, dark = Pen(), T().px, rgb("FFFFFF"), rgb("10141C")
        words = []
        for n, t in enumerate(P):
            tint = rgb(TINT[n % len(TINT)])
            M = marks(t)
            K = sorted(M)
            if len(K) > 1:                              # le chemin suivi
                way = [screen(c, src, M[k].co) for k in K[::max(1, len(K) // 400)]]
                if all(way):
                    p.line(way, tint[:3] + (.75,), u(1.2))
            k = nearest(t, f)
            if k is None:
                continue
            on, a = t.select, 1 if f in M else .35
            Q = [screen(c, src, q) for q in corners(k)]
            co, lo, hi = np.array(k.co), np.array(k.search_min), np.array(k.search_max)
            S = [screen(c, src, co + q) for q in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]
            m = screen(c, src, co)
            if not all(Q) or not all(S) or not m:
                continue
            for L, col, w in ((S, white[:3] + (.45 * a if on else .15,), 1), (Q, tint[:3] + (a,), 1.6 if on else 1)):
                p.line(L + L[:1], dark[:3] + (.35 * a,), u(w + 1.4))
                p.line(L + L[:1], col, u(w))
            if on:
                for q in Q:
                    p.rect(q.x - u(3), q.y - u(3), q.x + u(3), q.y + u(3), white[:3] + (a,))
            r = u(6)
            for d in ((r, 0), (0, r)):
                p.line([(m.x - d[0], m.y - d[1]), (m.x + d[0], m.y + d[1])], dark[:3] + (.5 * a,), u(2.6))
                p.line([(m.x - d[0], m.y - d[1]), (m.x + d[0], m.y + d[1])], white[:3] + (a,), u(1.2))
            words.append((max(q.x for q in S) + u(5), max(q.y for q in S) - u(9), t.name, tint[:3] + (a,)))
        p.flush()
        for x, y, w, col in words:
            text(x, y, w, u(11), col)
    except (ReferenceError, AttributeError, IndexError):
        pass


# ---------------------------------------------------------------- le volet
class AK_PT_track(bpy.types.Panel):
    bl_label = "Suivi et stabilisation"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Suivi"

    @classmethod
    def poll(cls, context):
        from . import docking
        return docking.here(cls, context) and in_comp(context.scene)

    def draw_header_preset(self, context):
        from . import floating
        floating.button(self.layout, context, "R")

    def draw(self, context):
        lay, s, o = self.layout, context.scene.ak_suivi, context.object
        src = video(o) if o and o.select_get() else None
        from . import camera_vue
        camera_vue.draw(lay, context)
        if src is None:
            c = lay.column()
            c.enabled = False
            c.label(text="Choisir un calque vidéo")
            return
        do = lambda l, k, t=None, i="NONE", **m: [setattr(q := l.operator("nemo_kit.track_do", text=t, icon=i), "do", k)] + [setattr(q, a, v) for a, v in m.items()]
        lay.separator()
        c = lay.column(align=True)
        c.label(text="Stabilisation automatique")
        c.prop(s, "result", text="")
        if s.result == "SMOOTH":
            c.prop(s, "soft", slider=True)
        c.prop(s, "crop")
        r = c.row(align=True)
        do(r, "AUTO", "Refaire" if WAS in o else "Stabiliser")
        if WAS in o:
            do(r, "BACK", "Retirer")
        lay.separator()
        c = lay.column(align=True)
        c.label(text="Suivi du mouvement")
        c.prop(s, "kind", text="")
        c.prop(s, "adapt")
        P = points(src)
        f = here(src, context.scene) if P else 0        # sans point, la vidéo n'a peut-être pas encore son temps, et un dessin ne peut pas le noter
        for t in P:
            r = c.row(align=True)
            q = r.operator("nemo_kit.track_do", text=f"{t.name}   {len(marks(t))} im." + ("" if f in marks(t) else "  ·  absent ici"), depress=t.select)
            q.do, q.name = "SELECT", t.name
            q = r.operator("nemo_kit.track_do", text="", icon="X")
            q.do, q.name = "DROP", t.name
        do(c, "ADD", "Ajouter un point", "ADD")
        if not P:
            return
        r = c.row(align=True)
        r.scale_x, r.alignment = 2.4, "CENTER"
        for back, one, i in ((True, False, "TRACKING_BACKWARDS"), (True, True, "TRACKING_BACKWARDS_SINGLE"), (False, True, "TRACKING_FORWARDS_SINGLE"), (False, False, "TRACKING_FORWARDS")):
            q = r.operator("nemo_kit.track", text="", icon=i)
            q.back, q.one = back, one
        lay.separator()
        c = lay.column(align=True)
        c.label(text="Donner le mouvement à")
        r = c.row(align=True)
        r.prop(s, "target", text="")
        do(r, "NULL", "", "EMPTY_AXIS")
        r = c.row(align=True)
        for n in ("loc", "rot", "size"):
            r.prop(s, n, toggle=True)
        c.prop(s, "keep")
        do(c, "APPLY", "Appliquer")
        if s.kind == "PLANE" or len(P) >= 4:
            do(c, "PIN", "Incruster (Quatre coins)")
        do(c, "STEADY", "Stabiliser d'après les points")


class AK_OT_show_track(bpy.types.Operator):
    "Ouvrir le volet Suivi"
    bl_idname = "nemo_kit.show_track"
    bl_label = "Suivi et stabilisation"

    def execute(self, context):
        from . import panes
        panes.show(context, "Suivi", "R")
        return {"FINISHED"}


classes = (Suivi, AK_OT_track, AK_OT_track_do, AK_OT_track_point, AK_GT_track, AK_GGT_track, AK_PT_track, AK_OT_show_track)


def register():
    global _handle
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_suivi = PointerProperty(type=Suivi)
    bpy.types.Object.ak_clip = PointerProperty(type=bpy.types.MovieClip)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    del bpy.types.Scene.ak_suivi, bpy.types.Object.ak_clip
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
