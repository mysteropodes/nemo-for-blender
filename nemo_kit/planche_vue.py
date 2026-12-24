"""Le volet « Planche » : une vignette par dessin clé du calque choisi, ou de la compo posée. Un clic pose ce dessin à l'image courante.
Les vignettes se font pendant un temps mort, quelques-unes à la fois, et seulement si le volet est sous les yeux : ni le pinceau ni la lecture n'attendent."""
import time
import bpy
import bpy.utils.previews
import numpy as np
from bpy.props import BoolProperty, EnumProperty, PointerProperty, StringProperty
from . import anim2d, comp, docking, peek, planche, planche_traits
from .reperes import T, in_comp

SIZE, KEEP, WIDE = 112, 600, 84                         # côté d'une vignette en pixels ; combien on en garde ; largeur visée à l'écran, en points
ROOM, PAUSE = .012, .2                                  # secondes de calcul par passage ; attente après un changement
_pics = None
_state = {"of": "", "cards": [], "box": (0, 0, 1), "stale": True, "rows": [], "over": "", "cost": 0.0, "ground": planche_traits.DARK}


# ---------------------------------------------------------------- tenir la liste à jour
def redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "NLA_EDITOR":
                a.tag_redraw()


def busy():
    from .units import gesture
    return gesture() or any(w.screen.is_animation_playing for w in bpy.context.window_manager.windows)


def read(context):
    """Relit les dessins, sans les peindre"""
    o = planche.source(context)
    t0, L = time.perf_counter(), planche.all_of(o) if o else []
    for c in L:                                         # lu tout de suite : un dessin peut disparaître avant qu'on le peigne
        c.shapes = c.shapes()
    _state.update(of=where(context, o), cards=L, stale=False, box=planche_traits.frame([_bounds(c.shapes) for c in L if c.shapes]),
                  ground=planche_traits.ground(planche.as_seen((*comp.get_background(context.scene), 1)), [c.shapes for c in L]))
    _state["cost"] = time.perf_counter() - t0


def where(context, o):
    return f"{context.scene.name}/{o.name}" if o else ""


def _bounds(S):
    P = np.concatenate([np.concatenate(s[1]) if s[0] == "FILL" else s[1] for s in S])
    return np.array([P.min(0)[:2], P.max(0)[:2]])


def key(c):
    return f"{c.look}:{_state['box']}:{_state['ground']}"


def paint(c):
    """Peint une vignette, sur le fond de la compo"""
    img = planche_traits.picture(c.shapes, _state["box"], SIZE, _state["ground"])
    if len(_pics) > KEEP:
        used = {key(q) for q in _state["cards"]}
        for k in [k for k in _pics if k not in used]:
            del _pics[k]
    p = _pics.new(key(c))
    p.image_size = SIZE, SIZE
    p.image_pixels_float.foreach_set(img.astype(np.float32).ravel())


def _tick():
    if _pics is None:
        return None
    if busy():
        return .4
    t0, n = time.perf_counter(), 0
    if _state["stale"]:
        read(bpy.context)
        n = 1
    for c in _state["cards"]:
        if key(c) not in _pics:
            if n and time.perf_counter() - t0 > ROOM:
                redraw()
                return .02
            paint(c)
            n += 1
    if n:
        redraw()
    return None


def ask():
    if not bpy.app.timers.is_registered(_tick):         # des dessins lourds à relire : on attend une vraie pause
        bpy.app.timers.register(_tick, first_interval=max(PAUSE, min(2.0, 8 * _state["cost"])))


@bpy.app.handlers.persistent
def _changed(scene, dg=None):
    if _state["stale"]:
        return
    if dg is None or any(isinstance(u.id, (bpy.types.GreasePencil, bpy.types.Material, bpy.types.World)) for u in dg.updates):
        _state["stale"] = True
        redraw()


# ---------------------------------------------------------------- le volet
def label(c):
    if not c.frames:
        return c.name or "Sans nom"
    n = f"{c.frames[0]}" + (f" ×{len(c.frames)}" if len(c.frames) > 1 else "")
    return f"{n} · {c.name}" if c.name else n


class AK_PT_planche(bpy.types.Panel):
    bl_label = "Planche"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Planche"

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context) and in_comp(context.scene)

    def draw(self, context):
        l, s, o = self.layout, context.scene, planche.source(context)
        if where(context, o) != _state["of"]:
            _state["stale"] = True
        if _state["stale"] or any(key(c) not in _pics for c in _state["cards"]):
            ask()
        _state["rows"] = []
        if o is None:
            c = l.column(align=True)
            c.label(text="Choisis un calque de dessin,")
            c.label(text="ou une compo posée.")
            return
        r = l.row(align=True)
        r.label(text=o.name, translate=False, icon="GREASEPENCIL" if anim2d.drawn(o) else "SEQUENCE")
        r.operator("nemo_kit.planche", text="", icon="PINNED" if s.ak_planche_de else "UNPINNED", depress=bool(s.ak_planche_de)).do = "PIN"
        if anim2d.drawn(o):
            l.prop(s, "ak_lies")
        if _state["of"] != where(context, o):
            return
        L, unit = _state["cards"], 20 * context.preferences.system.ui_scale
        if not L:
            l.label(text="Pas encore de dessin ici")
            return
        n = max(2, round((context.region.width / unit * 20 - 30) / WIDE))
        tall = (context.region.width / unit - 2.2) / n
        g, here = l.column(align=True), planche.now(o, L, s)
        self.lay(g, [c for c in L if c.frames], n, tall, here)
        side = [c for c in L if not c.frames]
        if side:
            g.label(text="Mis de côté")
            _state["rows"].append((1.0, []))
            self.lay(g, side, n, tall, here)

    def lay(self, g, L, n, tall, here):
        for i in range(0, len(L), n):
            row = g.row(align=True)
            for c in L[i:i + n]:
                q = row.column(align=True)
                q.template_icon(_pics[key(c)].icon_id if key(c) in _pics else 0, scale=tall)
                p = q.operator("nemo_kit.planche", text=label(c), translate=not c.name, depress=c is here)
                p.do, p.id = "PUT", c.id
            for _k in range(n - len(L[i:i + n])):
                row.column(align=True).label(text="")
            _state["rows"].append((tall + 1, [c.id for c in L[i:i + n]] + [""] * (n - len(L[i:i + n]))))


def under(context, event):
    """La carte sous la souris : Blender ne dit pas où sont ses vignettes, mais il dit où est le volet, et la planche en est la fin"""
    r, unit = context.region, 20 * context.preferences.system.ui_scale
    P = peek.panel(r, "AK_PT_planche") if r and r.type == "UI" else None
    if P is None or P[6] or not _state["rows"]:
        return ""
    pad = .5 * unit
    x, y = event.mouse_region_x - P[1] - pad, event.mouse_region_y - P[2] - pad
    wide = P[3] - P[1] - 2 * pad
    for h, ids in reversed(_state["rows"]):
        if 0 <= y < h * unit:
            return ids[int(x / wide * len(ids))] if ids and 0 <= x < wide else ""
        y -= h * unit
    return ""


# ---------------------------------------------------------------- les gestes
class AK_OT_planche(bpy.types.Operator):
    "Poser ce dessin à l'image courante. Alt : une copie, indépendante. Clic droit sur la vignette : le nommer, y aller, l'enlever"
    bl_idname = "nemo_kit.planche"
    bl_label = "Poser ce dessin"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[(k, k, "") for k in ("PUT", "COPY", "GO", "NAME", "DROP", "PIN")], options={"SKIP_SAVE"})
    id: StringProperty(options={"SKIP_SAVE"})
    name: StringProperty(name="Nom", options={"SKIP_SAVE"})
    TIPS = {"PIN": "Garder cette planche sous les yeux, même en choisissant un autre calque : un clic y pose alors le dessin"}

    @classmethod
    def description(cls, _c, p):
        return cls.TIPS.get(p.do, cls.__doc__)

    def invoke(self, context, event):
        if self.do == "PUT" and event.alt:
            self.do = "COPY"
        if self.do == "NAME":
            c = self.card(context)[1]
            self.name = c.name if c else ""
            return context.window_manager.invoke_props_dialog(self, width=260, title="Nommer ce dessin")
        return self.execute(context)

    def draw(self, _context):
        self.layout.prop(self, "name")

    def card(self, context):
        o = planche.source(context)
        return o, next((c for c in planche.all_of(o) if c.id == self.id), None) if o else None

    def execute(self, context):
        s = context.scene
        if self.do == "PIN":
            s.ak_planche_de = None if s.ak_planche_de else planche.source(context)
            redraw()
            return {"FINISHED"}
        o, c = self.card(context)
        if c is None:
            _state["stale"] = True
            redraw()
            return {"CANCELLED"}
        said = {"PUT": self.put, "COPY": self.copy, "GO": self.go, "NAME": self.title, "DROP": self.drop}[self.do](context, o, c)
        _state["stale"] = True
        redraw()
        if said:
            self.report({"INFO"}, said)
        return {"FINISHED"}

    def put(self, context, o, c, linked=None):
        s = context.scene
        to = planche.only(context.object) or o
        if not anim2d.drawn(o):                         # une compo posée : on choisit l'image qu'elle montre
            from .comp_lu import comp_of
            if anim2d.drawn(to) or comp_of(to) != comp_of(o):
                return "Choisis une compo posée qui montre les mêmes dessins"
            planche.hold(to, s, s.frame_current, c.frames[0])
        elif not anim2d.drawn(to):
            return "Choisis un calque de dessin pour y poser ce dessin"
        elif to.hide_select:
            return "Ce calque est verrouillé"
        elif not planche.put(to, s.frame_current, o, c, s.ak_lies if linked is None else linked):
            return "Ce dessin est déjà là"
        s.frame_set(s.frame_current)
        T().redraw()

    def copy(self, context, o, c):
        return self.put(context, o, c, False)

    def go(self, context, o, c):
        if c.frames and anim2d.drawn(o):
            context.scene.frame_set(c.frames[0])

    def title(self, _context, o, c):
        if anim2d.drawn(o):
            planche.rename(o, c, self.name.strip())

    def drop(self, context, o, c):
        planche.forget(o, c)


class AK_OT_planche_click(bpy.types.Operator):
    "Un clic sur une vignette"
    bl_idname = "nemo_kit.planche_click"
    bl_label = "Cliquer une vignette"
    bl_options = {"INTERNAL"}
    menu: BoolProperty()

    def invoke(self, context, event):
        k = under(context, event)
        if not k:
            return {"PASS_THROUGH"}
        if self.menu:
            _state["over"] = k
            bpy.ops.wm.call_menu(name="AK_MT_planche")
        else:
            bpy.ops.nemo_kit.planche("INVOKE_DEFAULT", True, do="COPY" if event.alt else "PUT", id=k)
        return {"FINISHED"}


class AK_MT_planche(bpy.types.Menu):
    bl_label = "Dessin"

    def draw(self, context):
        l, o = self.layout, planche.source(context)
        c = next((c for c in _state["cards"] if c.id == _state["over"]), None)
        if c is None or o is None:
            return
        l.operator_context = "INVOKE_DEFAULT"
        gp = anim2d.drawn(o)
        for do, text, on in (("PUT", "Poser ici", True), ("COPY", "Poser une copie", gp), ("GO", "Aller à ce dessin", gp and c.frames), ("NAME", "Nommer…", gp), ("DROP", "Enlever de la planche", c.aside is not None)):
            if on:
                p = l.operator("nemo_kit.planche", text=text)
                p.do, p.id = do, c.id


classes = (AK_PT_planche, AK_OT_planche, AK_OT_planche_click, AK_MT_planche)
HOOKS = ("depsgraph_update_post", "undo_post", "redo_post", "load_post")
_keys = []


def register():
    global _pics
    for c in classes:
        bpy.utils.register_class(c)
    _pics = bpy.utils.previews.new()
    bpy.types.Scene.ak_planche_de = PointerProperty(type=bpy.types.Object, name="Planche gardée")
    for h in HOOKS:
        getattr(bpy.app.handlers, h).append(_changed)
    kc = None if bpy.app.background else bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name="NLA Generic", space_type="NLA_EDITOR")
        for k, menu in (("LEFTMOUSE", False), ("RIGHTMOUSE", True)):
            i = km.keymap_items.new("nemo_kit.planche_click", k, "PRESS", any=not menu)
            i.properties.menu = menu
            _keys.append((km, i))


def unregister():
    global _pics
    for km, i in _keys:
        km.keymap_items.remove(i)
    _keys.clear()
    for h in HOOKS:
        L = getattr(bpy.app.handlers, h)
        if _changed in L:
            L.remove(_changed)
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    del bpy.types.Scene.ak_planche_de
    bpy.utils.previews.remove(_pics)
    _pics = None
    _state.update(of="", cards=[], stale=True, rows=[])
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
