"""Parent dans le temps, repris de Nemo : le début, la fin ou tout un calque suit un autre calque.
Alt montre trois points sur chaque barre ; on tire un point jusqu'au calque à suivre. L'écart du moment est gardé."""
import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, PointerProperty, StringProperty
from . import dossiers_lus, tl_appui
from .reperes import T, gesture
from .style import ACCENT, ACCENT_HI, rgb

DOTS = ("in", "whole", "out")
SAY = {"in": "le début", "out": "la fin", "whole": "tout le calque"}
alt = False                                            # Alt tenue : tous les points se montrent
drag = None                                            # lien en cours de tracé : (x0, y0, x1, y1, bande visée ou None)


class AK_TimeLink(bpy.types.PropertyGroup):
    obj: PointerProperty(type=bpy.types.Object)
    coll: PointerProperty(type=bpy.types.Collection)
    edge: StringProperty()                             # bord suivi, « in » ou « out » ; vide = le même
    whole: BoolProperty()
    off: IntProperty()
    last: IntProperty()                                # position du bord suivi à la dernière mise à jour
    held: BoolProperty()                               # le bord suivi dépasse l'autre bout du calque : on attend qu'il revienne


# ---------------------------------------------------------------- lecture
def slots(o, scene):
    """[(côté, lien)] encore valables : le calque suivi existe toujours dans la compo"""
    out = []
    for side in ("in", "out"):
        l = getattr(o, "ak_tl_" + side)
        if l.obj and scene.objects.get(l.obj.name) == l.obj or l.coll and l.coll in scene.collection.children_recursive:
            out.append((side, l))
    return out


def dot(side, l):
    return "whole" if l.whole else side


def edge_at(l, side, scene):
    r = T().span_of(l.obj, scene) if l.obj else dossiers_lus.span(l.coll, scene)
    return None if r is None else r[(l.edge or side) == "out"]


def sources(o, scene):
    """Calques dont dépend ce calque, directement"""
    for _s, l in slots(o, scene):
        yield from [l.obj] if l.obj else [q for q in l.coll.all_objects if scene.objects.get(q.name) == q]


def reaches(o, goal, scene, seen=None):
    seen = set() if seen is None else seen
    if o == goal:
        return True
    if o in seen:
        return False
    seen.add(o)
    return any(reaches(q, goal, scene, seen) for q in sources(o, scene))


# ---------------------------------------------------------------- écriture
def _clear(l):
    l.obj = l.coll = None
    l.edge, l.whole, l.held = "", False, False


def unlink(o, which=None):
    for side in ("in", "out"):
        l = getattr(o, "ak_tl_" + side)
        if (l.obj or l.coll) and which in (None, dot(side, l)):
            _clear(l)


def link(scene, child, src, mode, edge=""):
    """Relie ; rend False si le lien créait une boucle"""
    group = src.all_objects if isinstance(src, bpy.types.Collection) else [src]
    if any(reaches(q, child, scene) for q in group):
        return False
    if mode == "whole" or child.ak_tl_in.whole:
        unlink(child)
    side = "in" if mode == "whole" else mode
    l = getattr(child, "ak_tl_" + side)
    _clear(l)
    l.coll, l.obj = (src, None) if isinstance(src, bpy.types.Collection) else (None, src)
    l.edge, l.whole = edge, mode == "whole"
    v = edge_at(l, side, scene)
    if v is None:
        _clear(l)
        return False
    l.last, l.off = v, T().span_of(child, scene)[side == "out"] - v
    return True


def rings(scene, todo):
    """{calque: numéro} : deux calques du même numéro dépendent l'un de l'autre"""
    num, low, out, pile = {}, {}, {}, []

    def visit(o):
        num[o] = low[o] = len(num)
        pile.append(o)
        for q in set(sources(o, scene)):
            if q not in num:
                visit(q)
                low[o] = min(low[o], low[q])
            elif q not in out:
                low[o] = min(low[o], num[q])
        if low[o] == num[o]:
            while o not in out:
                out[pile.pop()] = num[o]
    for o in todo:
        if o not in num:
            visit(o)
    return out


def sync(scene, slide=None, held=None):
    """Fait suivre les calques liés. Un calque suivi qui a bougé entraîne l'autre ; un calque lié bougé à la main garde son nouvel écart.
    Pendant un geste : slide(calque, images) déplace un calque dont il tient les clés, ou rend False s'il ne le tient pas ;
    held(calque, bord) dit si le geste place ce bord lui-même, et c'est alors l'écart qui change"""
    t = T()
    if not t:
        return False
    todo = {o: s for o in scene.objects for s in [slots(o, scene)] if s}
    if not todo:
        return False
    done, order, moved = set(), [], False

    def visit(o):                                      # les calques suivis d'abord
        if o in done:
            return
        done.add(o)
        for q in sources(o, scene):
            visit(q)
        if o in todo:
            order.append(o)
    for o in todo:
        visit(o)
    ring = rings(scene, todo)
    for o in order:
        for side, l in todo[o]:
            v = None if any(ring.get(q) == ring[o] for q in ([l.obj] if l.obj else l.coll.all_objects)) else edge_at(l, side, scene)       # rangé dans le dossier qu'il suivait, ou suivi par ce qu'il suit : il se pousserait lui-même
            if v is None:
                continue
            a, b = t.span_of(o, scene)
            mine, want = b if side == "out" else a, v + l.off
            if held and held(o, side):
                l.last, l.off, l.held = v, mine - v, False
                continue
            if v == l.last and not l.held:
                if mine != want:
                    l.off = mine - v
                continue
            if v != l.last:
                l.last = v
            if mine == want:
                if l.held:
                    l.held = False
                continue
            if not l.whole and (want > b if side == "in" else want < a):
                l.held = True
                continue
            if l.held:
                l.held = False
            t.give_span(o, scene)
            if l.whole:
                if not (slide and slide(o, want - a)):
                    t.move_span(o, want - a, True)
            else:
                t.set_span(o, *((want, b) if side == "in" else (a, want)))
            moved = True
    if moved:
        t.refresh_visibility(scene)
    return moved


def _tick():
    try:
        if not bpy.app.is_job_running("RENDER") and not gesture():
            for w in bpy.context.window_manager.windows:
                if sync(w.scene):
                    T().redraw()
    except Exception:
        pass                                           # pendant un chargement de fichier, on réessaie au prochain passage
    return .3


# ---------------------------------------------------------------- les points sur les barres
def places(region, a, b):
    x0, x1 = T().x_of(region, a), T().x_of(region, b + 1)
    return dict(zip(DOTS, (x0, (x0 + x1) / 2, x1)))


def bars(context, rows, subs):
    """[(calque ou dossier, y0, y1, {point: x})]"""
    t, out = T(), []
    for o, y0, y1 in [(r[1], r[2], r[3]) for r in rows] + [(s[0], s[2], s[3]) for s in subs if s[1] == t.ROW_FOLDER]:
        r = dossiers_lus.span(o, context.scene) if isinstance(o, bpy.types.Collection) else t.span_of(o, context.scene)
        if r:
            out.append((o, y0, y1, places(context.region, *(f + t.late(o) for f in r))))
    return out


def at(context, mx, my):
    """(calque ou dossier, point) sous la souris, ou None"""
    t = T()
    if my >= t.marker_band(context.region)[0] or my <= t.foot(context.region)[1]:
        return None
    for o, y0, y1, xs in bars(context, *t.rows(context, context.region)[:2]):
        if y0 <= my < y1:
            k = min(DOTS, key=lambda k: abs(xs[k] - mx))
            return (o, k) if abs(xs[k] - mx) <= t.px(8) else None
    return None


def draw(context, p, X, rows, subs):
    t, u, scene = T(), T().px, context.scene
    B = bars(context, rows, subs)
    where, kids, lead, lines = {o: (y0, y1, xs) for o, y0, y1, xs in B}, set(), set(), []
    for o in scene.objects:
        for side, l in slots(o, scene):
            src = l.obj or l.coll
            k = l.edge or dot(side, l)
            kids.add((o, dot(side, l)))
            lead.add((src, k))
            if o in where and src in where:
                a, b = where[o], where[src]
                lines.append(((a[2][dot(side, l)], (a[0] + a[1]) / 2), (b[2][k], (b[0] + b[1]) / 2)))
    show = alt or drag
    if show:
        for q in lines:
            p.line(q, rgb(ACCENT_HI, .55), u(1.2))
    if drag and drag[4]:
        p.rect(0, drag[4][0] + 1, context.region.width, drag[4][1] - 1, rgb(ACCENT, .16), u(3), rgb(ACCENT_HI), 1)
    dark, white = rgb("2A2930"), rgb("FFFFFF")
    for o, y0, y1, xs in B:
        own = not isinstance(o, bpy.types.Collection) and not o.hide_select
        for k, x in xs.items():
            kid, top = (o, k) in kids, (o, k) in lead
            if kid or top or show and (own or drag):
                p.dot(x, (y0 + y1) / 2, u(4), dark if kid else white if top else rgb(ACCENT), white, u(1.4))
    if drag:
        x0, y0, x1, y1, _z = drag
        p.line([(x0, y0), (x1, y1)], rgb(ACCENT_HI), u(2))
        p.dot(x1, y1, u(4), rgb(ACCENT_HI))


# ---------------------------------------------------------------- commandes
class AK_OT_time_drag(bpy.types.Operator):
    "Tirer un point d'une barre jusqu'au calque à suivre"
    bl_idname = "nemo_kit.time_drag"
    bl_label = "Lier dans le temps"
    bl_options = {"UNDO"}

    @tl_appui.follows
    def invoke(self, context, event):
        global drag
        z = at(context, event.mouse_region_x, event.mouse_region_y)
        if not z or isinstance(z[0], bpy.types.Collection) or z[0].hide_select:
            return {"CANCELLED"}
        self.child, self.mode = z
        y0, y1, xs = next(b[1:] for b in bars(context, *T().rows(context, context.region)[:2]) if b[0] == z[0])
        self.start = xs[z[1]], (y0 + y1) / 2
        drag = (*self.start, *self.start, None)
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def goal(self, context, event):
        my = event.mouse_region_y
        for o, y0, y1, _xs in bars(context, *T().rows(context, context.region)[:2]):
            if y0 <= my < y1:
                z = at(context, event.mouse_region_x, my)
                return None if o == self.child else (o, z[1] if z and z[1] != "whole" else "", (y0, y1))
        return None

    def modal(self, context, event):
        global drag
        if event.type == "MOUSEMOVE":
            g = self.goal(context, event)
            drag = (*self.start, event.mouse_region_x, event.mouse_region_y, g[2] if g else None)
            say = SAY[self.mode].capitalize()
            context.area.header_text_set(f"{say} de « {self.child.name} » suivra « {g[0].name} »" + (f", {SAY[g[1]]}" if g[1] else "") if g else f"{say} suit… : lâcher sur un calque")
            context.area.tag_redraw()
            return {"RUNNING_MODAL"}
        done = event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if not done and event.type not in {"RIGHTMOUSE", "ESC"}:
            return {"RUNNING_MODAL"}
        drag = None
        context.area.header_text_set(None)
        context.area.tag_redraw()
        g = self.goal(context, event) if done else None
        if not g:
            return {"CANCELLED"}
        kids = [o for o in T().layers(context) if o.select_get() and not o.hide_select] if self.child.select_get() else [self.child]
        return tie(self, context, [o for o in kids if o != g[0]], g[0], self.mode, g[1])


def tie(op, context, kids, src, mode, edge=""):
    good = [o for o in kids if link(context.scene, o, src, mode, edge)]
    if len(good) < len(kids):
        op.report({"WARNING"}, "Lien refusé : il créerait une boucle")
    elif good:
        op.report({"INFO"}, (f"« {good[0].name} » suit" if len(good) == 1 else f"{len(good)} calques suivent") + f" maintenant « {src.name} » ({SAY[mode]})")
    T().redraw()
    return {"FINISHED"} if good else {"CANCELLED"}


class AK_OT_time_link(bpy.types.Operator):
    "Le calque suivra ce calque dans le temps, avec l'écart qu'ils ont maintenant"
    bl_idname = "nemo_kit.time_link"
    bl_label = "Parent dans le temps"
    bl_options = {"REGISTER", "UNDO"}
    mode: EnumProperty(items=[("in", "Le début suit", ""), ("out", "La fin suit", ""), ("whole", "Tout le calque suit", ""), ("off", "Délier", "")])
    src: StringProperty()
    folder: BoolProperty(options={"SKIP_SAVE"})
    which: StringProperty(options={"SKIP_SAVE"})
    child: StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return bool(T())

    def execute(self, context):
        one = context.scene.objects.get(self.child)
        kids = [one] if one else [o for o in T().layers(context) if o.select_get() and not o.hide_select]
        if self.mode == "off":
            for o in kids:
                unlink(o, self.which or None)
            self.report({"INFO"}, "Lien de temps retiré")
            T().redraw()
            return {"FINISHED"}
        src = (bpy.data.collections if self.folder else context.scene.objects).get(self.src)
        if src is None:
            return {"CANCELLED"}
        return tie(self, context, [o for o in kids if o != src], src, self.mode)


def _list(mode, label):
    def draw(self, context):
        o = context.object
        for n in _names(context, dossiers_lus.tree(context.scene)):
            if n[1] != o:
                q = self.layout.operator("nemo_kit.time_link", text="    " * n[2] + n[1].name, icon="FILE_FOLDER" if n[0] == "COLL" else "NONE", translate=False)
                q.mode, q.src, q.folder = mode, n[1].name, n[0] == "COLL"
    return type("AK_MT_time_" + mode, (bpy.types.Menu,), {"bl_idname": "AK_MT_time_" + mode, "bl_label": label, "draw": draw})


def _names(context, nodes, depth=0):
    listed = set(T().layers(context))
    for n in nodes:
        if n[0] == "COLL" or n[1] in listed:
            yield n[0], n[1], depth
        if n[0] == "COLL":
            yield from _names(context, n[2], depth + 1)


class AK_MT_time(bpy.types.Menu):
    bl_idname = "AK_MT_time"
    bl_label = "Parent dans le temps"

    def draw(self, context):
        l, o = self.layout, context.object
        for m in ("in", "out", "whole"):
            l.menu("AK_MT_time_" + m)
        q = slots(o, context.scene) if o else []
        if q:
            l.separator()
            for side, k in q:
                l.label(text=f"{SAY[dot(side, k)].capitalize()} suit « {(k.obj or k.coll).name} »", icon="LINKED", translate=False)
            l.operator("nemo_kit.time_link", text="Délier").mode = "off"


classes = (AK_TimeLink, AK_OT_time_drag, AK_OT_time_link, *(_list(m, t) for m, t in (("in", "Le début suit…"), ("out", "La fin suit…"), ("whole", "Tout le calque suit…"))), AK_MT_time)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Object.ak_tl_in = PointerProperty(type=AK_TimeLink)
    bpy.types.Object.ak_tl_out = PointerProperty(type=AK_TimeLink)
    if not bpy.app.background:
        bpy.app.timers.register(_tick, first_interval=1, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    del bpy.types.Object.ak_tl_in, bpy.types.Object.ak_tl_out
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
