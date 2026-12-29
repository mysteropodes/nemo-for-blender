"""La liste des masques d'un calque : dans ses Propriétés, et sous sa ligne dans la timeline. Et leurs contours dans la vue, pendant qu'on tient la plume"""
import bpy
from bpy.props import EnumProperty, IntProperty, StringProperty
from mathutils.geometry import interpolate_bezier
from . import caches, comp_lu, masque_suit, fx_clip, fx_unites, masque_vif, masques, mattes, panes, pen, pen_choix, pen_points, plume_masque, tl_data, tl_places, trace
from .gfx import Pen, fit, icon
from .mattes_image import OP
from .outil_actif import current
from .reperes import T, comp_view, in_comp
from .style import ACCENT, ACCENT_HI, BG, TEXT, rgb

MODES = {q[0]: q[1] for q in OP}
NOMS = {"trace": "Tracé", "doux": "Bord doux", "opacite": "Opacité", "ext": "Extension"}
PLUMES = {"PEN", "ROTO", "FEATHER"}                     # les outils qui travaillent sur le masque choisi
_handle = None


# ---------------------------------------------------------------- choisir
def take(context, o, i):
    """Choisit ce masque ; la plume vient avec, prête à le retoucher"""
    if not o.select_get() or len(context.selected_objects) > 1 or context.view_layer.objects.active != o:
        T().pick(context, [o])
    masques.choose(o, i)
    fx_clip.clear()
    masque_vif.note(o, i)
    now = current(context)
    if context.mode == "OBJECT" and (now not in PLUMES or now == "PEN" and pen_choix.fait(context) == pen_choix.FORME):
        bpy.ops.nemo_kit.tool(tool="ROTO")
    pen.cur.update(o="", s=-1)
    pen.sel.update(o="", s=-1, i=-1)


def open_(x, on=None):
    """Déplie ou replie les réglages d'un masque dans la timeline"""
    if "ak_trace" not in x:
        x["ak_trace"] = 0.0
    T().show(x, masques.lines(x) if (not T().shown(x) if on is None else on) else ())


class AK_OT_masque(bpy.types.Operator):
    "Les masques du calque"
    bl_idname, bl_label, bl_options = "nemo_kit.masque", "Masque", {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("PICK", "Choisir ce masque et le retoucher à la plume", ""), ("EYE", "Montrer ou éteindre ce masque", ""), ("INVERT", "Inverser ce masque : il garde ce qu'il enlevait", ""),
                            ("OP", "Comment ce masque se combine avec ceux du dessus", ""), ("UP", "Monter ce masque : il se calcule plus tôt", ""), ("DOWN", "Descendre ce masque : il se calcule plus tard", ""),
                            ("DELETE", "Supprimer ce masque et son tracé", ""), ("COPY", "Dupliquer ce masque", ""), ("FOLD", "Montrer ou replier ses réglages", ""), ("NEW", "Dessiner un masque de plus à la plume : fermer le tracé pour le poser", "")])
    layer: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    i: IntProperty(default=-1, options={"HIDDEN", "SKIP_SAVE"})
    op: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].name

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene)

    def execute(self, context):
        o = caches.owner(bpy.data.objects.get(self.layer) or context.object)
        if o is None or o.hide_select:
            return {"CANCELLED"}
        if self.do == "NEW":
            if not masques.able(o):
                self.report({"WARNING"}, "Choisir d'abord le calque ou le dossier à découper")
                return {"CANCELLED"}
            take(context, o, -1)
            self.report({"INFO"}, "Dessiner le masque dans la vue, point par point, et fermer sur le premier point")
            return {"FINISHED"}
        i = self.i if self.i >= 0 else masques.chosen(o)[0]
        if i not in dict(caches.drawn(o)):
            self.report({"INFO"}, "Choisir d'abord un masque")
            return {"CANCELLED"}
        q = o.ak_mattes[i]
        if self.do == "PICK":
            take(context, o, i)
        elif self.do == "EYE":
            q.vu = not q.vu
        elif self.do == "INVERT":
            q.invert = not q.invert
        elif self.do == "OP":
            q.op = self.op
        elif self.do in {"UP", "DOWN"}:
            masques.move(o, i, -1 if self.do == "UP" else 1)
        elif self.do == "COPY":
            masques.copy(o, i)
        elif self.do == "DELETE":
            masques.drop(o, i)
        elif self.do == "FOLD":
            open_(q.obj)
        mattes.settle(context.scene)
        T().refresh_visibility(context.scene)
        T().redraw()
        return {"FINISHED"}


class AK_OT_masque_nom(bpy.types.Operator):
    "Renommer le masque choisi"
    bl_idname, bl_label, bl_options = "nemo_kit.masque_nom", "Renommer le masque", {"REGISTER", "UNDO"}
    nom: StringProperty(name="Nom")

    @classmethod
    def poll(cls, context):
        return masques.chosen(context.object)[1] is not None

    def invoke(self, context, event):
        self.nom = masques.chosen(context.object)[1].nom
        return context.window_manager.invoke_props_dialog(self, width=280)

    def draw(self, context):
        self.layout.activate_init = True
        self.layout.prop(self, "nom", text="")

    def execute(self, context):
        masques.chosen(context.object)[1].nom = self.nom
        return {"FINISHED"}


class AK_MT_masque_mode(bpy.types.Menu):
    bl_label = "Mode du masque"

    def draw(self, context):
        wm = context.window_manager
        o = bpy.data.objects.get(wm.ak_matte_on)
        q = dict(caches.drawn(o)).get(wm.ak_matte_i) if o else None
        for k, nom, *_ in OP if q else ():
            b = self.layout.operator("nemo_kit.masque", text=nom, icon="CHECKMARK" if q.op == k else "BLANK1")
            b.do, b.layer, b.i, b.op = "OP", o.name, wm.ak_matte_i, k


class AK_MT_masque(bpy.types.Menu):
    bl_label = "Masque"

    def draw(self, context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.masque_nom", text="Renommer…")
        l.menu("AK_MT_masque_mode", text="Mode")
        for text, do in (("Inverser", "INVERT"), ("Dupliquer", "COPY"), ("Monter", "UP"), ("Descendre", "DOWN"), ("Supprimer", "DELETE")):
            b = l.operator("nemo_kit.masque", text=text)
            b.do, b.layer, b.i = do, context.window_manager.ak_matte_on, context.window_manager.ak_matte_i


# ---------------------------------------------------------------- dans les Propriétés
def shown(context):
    """Seulement quand le calque a un masque : un volet vide pousserait la liste d'effets et la taille du texte sous le bord d'une petite fenêtre. Le premier se dessine depuis la barre d'outils ou le menu Calque"""
    o = context.object
    return bool(T()) and o is not None and o.select_get() and in_comp(context.scene) and bool(caches.drawn(caches.owner(o)))


def _button(l, o, do, icone, i=-1, **more):
    b = l.operator("nemo_kit.masque", icon=icone, **{"text": "", **more})
    b.do, b.layer, b.i = do, o.name, i
    return b


def draw(lay, context):
    o = caches.owner(context.object)
    D, (now, q) = caches.drawn(o), masques.chosen(o)
    r = lay.row()
    c, side = r.column(align=True), r.column(align=True)
    for n, (i, m) in enumerate(D):
        s = c.row(align=True)
        s.active = m.vu and m.op != "NONE"
        _button(s, o, "EYE", "HIDE_OFF" if m.vu else "HIDE_ON", i, emboss=False)
        f = s.split(factor=.52, align=True)
        a = f.row(align=True)
        if i == now:                                    # le masque choisi : son nom s'écrit sur place
            a.prop(m, "nom", text="")
        else:
            a.alignment = "LEFT"
            _button(a, o, "PICK", "NONE", i, text=m.nom, emboss=False, translate=False)
        b = f.row(align=True)
        b.prop(m, "op", text="")
        b.prop(m, "invert", text="", icon="SELECT_SUBTRACT")
    _button(side, o, "NEW", "ADD")
    s = side.column(align=True)
    s.enabled = q is not None
    _button(s, o, "DELETE", "REMOVE", now)
    if len(D) > 1:
        for do, icone, end in (("UP", "TRIA_UP", D[0][0]), ("DOWN", "TRIA_DOWN", D[-1][0])):
            k = s.row(align=True)
            k.enabled = now != end
            _button(k, o, do, icone, now)
    if q:
        settings(lay.column(align=True), q.obj)
    masque_suit.boutons(lay, context)
    if comp_lu.comp_of(o) and any(plume_masque.used(m.obj) for _i, m in D):      # ses calques se découpent un par un : là où deux se recouvrent, un bord doux montre celui de dessous
        lay.prop(o, "ak_par_camera", text="Découper la compo comme une image")


def settings(c, x):
    """Les réglages du masque choisi, chacun avec son chronomètre"""
    i, t = masques.effect(x), T()
    P = {"trace": trace.PATH, **dict(masques.paths(x))}
    for k in ("trace", "doux", "opacite", "ext"):
        if k not in P:
            continue
        on = bool(t.curves_for(x, P[k]))

        def watch(r, p=P[k], on=on):
            b = r.operator("nemo_kit.prop", text="", icon="PREVIEW_RANGE", emboss=on, depress=on)
            b.do, b.name, b.path = "WATCH", x.name, p
        v = panes.line(c, NOMS[k], watch)
        if k == "trace":
            _button(v, caches.owner(x), "PICK", "GREASEPENCIL", masques.chosen(caches.owner(x))[0], text="Retoucher")
        else:
            v.prop(x, "ak_opacity" if k == "opacite" else fx_unites.field("mask", i, 0 if k == "doux" else 1), text="")


# ---------------------------------------------------------------- dans la timeline
def spots(c, u):
    """Où tombent les cases d'une ligne de masque : (début du mode, fin, inverser, croix ou None)"""
    x, w = c["cache"], c.get("mw", u(110))
    return x, x + w - u(24), x + w - u(12), c["cross"] if "matte" in c else None


def row(L, o, n, y0, y1, cy, ty):
    """La ligne d'un masque : œil, triangle, nom, mode, inverser, croix"""
    p, u, q = L.p, L.u, o.ak_mattes[n]
    lit, on = masques.chosen(o)[0] == n and o.select_get(), q.vu and q.op != "NONE"
    if lit:
        p.rect(u(3), y0 + 1, L.w + u(9), y1 - 1, rgb(ACCENT, .22), u(5))
    if q.vu:
        icon(p, "EYE", u(tl_places.EYE), cy, u(6), L.white, u(1.2))
    else:
        p.dot(u(tl_places.EYE), cy, u(1.5), L.faint)
    a, b, flip, cross = spots(L.c, u)
    icon(p, "OPEN" if T().shown(q.obj) else "SHUT", u(tl_places.WATCH - 12), cy, u(5), L.dim, u(1.2))
    icon(p, "MASK", u(tl_places.WATCH + 1), cy, u(5), rgb(ACCENT_HI) if lit else L.dim, u(1.1))
    L.say(u(tl_places.PROP), ty, fit(q.nom, L.s, min(a, L.c["name"]) - u(tl_places.PROP + 6)), L.s, (L.white if lit else rgb(TEXT, .85)) if on else L.dim)
    p.rect(a, y0 + u(4), b, y1 - u(4), rgb(BG, .55), u(4))
    L.say(a + u(6), ty, fit(MODES[q.op], u(10), b - a - u(20)), u(10), L.white if on else L.dim)
    icon(p, "OPEN", b - u(8), cy, u(5), L.dim, u(1.2))
    icon(p, "INVERT", flip, cy, u(6), rgb(ACCENT_HI) if q.invert else L.dim, u(1.2))
    if cross:
        icon(p, "CROSS", cross, cy, u(5), L.dim, u(1.2))


def hover(c, u):
    """Les cases où un clic agit : [(nom, milieu, demi-largeur)]"""
    a, b, flip, cross = spots(c, u)
    return [("EYE", u(tl_places.EYE), u(8)), ("TWIRL", u(tl_places.WATCH - 12), u(8)), ("MODE", (a + b) / 2, (b - a) / 2), ("INVERT", flip, u(8)), ("CROSS", cross, u(8))]


def click(self, context, event, o, n, mx, c, u):
    """Clic sur la ligne d'un masque dans la timeline → faux si ce n'en est pas un. self : le geste de la timeline, qui ouvrira le menu demandé au relâcher"""
    if n not in dict(caches.drawn(o)):
        return False
    hit = next((k for k, x, w in hover(c, u) if x and abs(mx - x) <= w), "")
    wm = context.window_manager
    if hit == "TWIRL":
        open_(o.ak_mattes[n].obj)
    elif o.hide_select:
        pass
    elif hit == "MODE":
        wm.ak_matte_on, wm.ak_matte_i = o.name, n
        self.menu = "AK_MT_masque_mode"
    elif hit:
        bpy.ops.nemo_kit.masque(do={"EYE": "EYE", "INVERT": "INVERT", "CROSS": "DELETE"}[hit], layer=o.name, i=n)
    else:
        take(context, o, n)
        if event.value == "DOUBLE_CLICK":
            bpy.ops.nemo_kit.masque_nom("INVOKE_DEFAULT")
    T().redraw()
    return True


def menu(context, o, n):
    """Clic droit sur la ligne d'un masque → faux si ce n'en est pas un"""
    if n not in dict(caches.drawn(o)) or o.hide_select:
        return False
    take(context, o, n)
    context.window_manager.ak_matte_on, context.window_manager.ak_matte_i = o.name, n
    bpy.ops.wm.call_menu(name="AK_MT_masque")
    return True


# ---------------------------------------------------------------- dans la vue
def outlines():
    """Les contours des autres masques du calque, sous celui que la plume retouche"""
    c = bpy.context
    try:
        if c.region_data is None or c.mode != "OBJECT" or not in_comp(c.scene) or not comp_view(c):
            return
        o = caches.owner(c.object)
        D = caches.drawn(o) if o is not None and o.select_get() else []
        if not D or current(c) not in PLUMES:
            return
        p, held, u = Pen(), pen.shape(c), T().px(1)
        for _i, q in D:
            if q.obj == held:
                continue
            at = lambda co, x=q.obj: pen.screen(c.region, c.region_data, x, co)
            for s in pen_points.read(q.obj.data):
                for a, b in pen_points.segments(s):
                    A, B = s["pts"][a], s["pts"][b]
                    p.line([at(v) for v in interpolate_bezier(A[0], A[2], B[1], B[0], 25)], rgb(TEXT, .55 if q.vu else .25), u)
        p.flush()
    except ReferenceError:
        pass


FIND = [("Dessiner un masque", "mask, masque, détourer, roto, découper", "nemo_kit.masque", {"do": "NEW"}, 0), ("Dupliquer le masque choisi", "duplicate mask", "nemo_kit.masque", {"do": "COPY"}, 0),
        ("Inverser le masque choisi", "invert mask", "nemo_kit.masque", {"do": "INVERT"}, 0), ("Supprimer le masque choisi", "delete mask, retirer le masque", "nemo_kit.masque", {"do": "DELETE"}, 0),
        *((f"Mode du masque : {nom}", "mask mode, masque", "nemo_kit.masque", {"do": "OP", "op": k}, 0) for k, nom, *_ in OP)]
classes = (AK_OT_masque, AK_OT_masque_nom, AK_MT_masque_mode, AK_MT_masque)


def register():
    global _handle
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(outlines, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
