"""Le dégradé à étapes dans les volets : la bande de couleurs de Blender, reliée aux réglages du calque, et une ligne par étape pour ses clés.
La bande est un outil partagé, une par numéro d'effet ; elle se recale quand on change de calque ou d'image."""
import bpy
from bpy.props import EnumProperty, IntProperty, StringProperty
from . import fx, fx_degrade as D, fx_pile, panes
from .fx_table import FX
from .reperes import T, in_comp

NAME = ".Dégradé {}"
_was, _due = {}, set()                                  # {numéro : (calque, étapes)} au dernier accord ; bandes à revoir
KINDS = (("FLAT", "Uni", "La couleur du calque"), ("LINE", "Dégradé droit", "Plusieurs couleurs en ligne"), ("RING", "Dégradé rond", "Plusieurs couleurs en cercles"))


def ramp(i):
    g = bpy.data.node_groups.get(NAME.format(i))
    return g.nodes[0].color_ramp if g and g.nodes else None


def drawn(i):
    return [(e.position * 100, tuple(e.color)) for e in ramp(i).elements]


def near(a, b):
    return len(a) == len(b) and all(abs(p - q) < .02 and all(abs(x - y) < 2e-3 for x, y in zip(c[:3], d[:3])) for (p, c), (q, d) in zip(a, b))


def agree(name, i):
    """Bande ou calque : celui qui a bougé depuis le dernier accord l'emporte"""
    o = bpy.data.objects.get(name)
    if o is None or not any(n == i and k == "degrade" for n, k, _on in fx_pile.stack(o)):
        return
    if ramp(i) is None:
        g = bpy.data.node_groups.new(NAME.format(i), "ShaderNodeTree")
        g.nodes.new("ShaderNodeValToRGB")
        _was.pop(i, None)
    L, R, old = D.read(o, i), drawn(i), _was.get(i)
    if old and old[0] == name and near(old[1], L) and not near(R, L):
        changed = D.write(o, i, R)
        for k in changed:
            if k != "n" and T():
                T().key_if_animated(bpy.context, o, fx_pile.path(i, k), None)
        L = D.read(o, i)
    r, p = ramp(i), fx_pile.prop(i, "fondu")
    if old and old[0] == name and r.interpolation != old[2]:                # « Constant » dans la bande : des aplats sans fondu
        o[p] = 0.0 if r.interpolation == "CONSTANT" else 100.0
        o.update_tag()
    r.color_mode, r.interpolation = "RGB", "CONSTANT" if o.get(p, 100) < .5 else "LINEAR"
    if not near(drawn(i), L):
        E = r.elements
        while len(E) > len(L):
            E.remove(E[-1])
        while len(E) < len(L):
            E.new(1)
        for e, (p, c) in zip(E, L):
            e.position, e.color = p / 100, c
    _was[i] = name, L, r.interpolation


def later():
    while _due:
        agree(*_due.pop())
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type in {"NLA_EDITOR", "PROPERTIES", "VIEW_3D"}:
                a.tag_redraw()


def strip(l, o, i):
    """La bande. Un volet ne peut rien écrire pendant qu'il se dessine : l'accord se fait juste après"""
    L, r, old = D.read(o, i), ramp(i), _was.get(i)
    if r is None or old is None or old[0] != o.name or not near(old[1], L) or not near(drawn(i), L) or r.interpolation != old[2] or (old[2] == "CONSTANT") != (o.get(fx_pile.prop(i, "fondu"), 100) < .5):
        _due.add((o.name, i))
        if not bpy.app.timers.is_registered(later):
            bpy.app.timers.register(later, first_interval=0)
    if r is not None and old and old[0] == o.name:
        l.template_color_ramp(bpy.data.node_groups[NAME.format(i)].nodes[0], "color_ramp", expand=True)
    else:
        l.label(text="")


def draw(l, o, i, lines):
    """Dans Options d'effet"""
    P = {q[0]: q for q in FX["degrade"][3]}
    strip(l, o, i)
    r = l.row(align=True)
    for k, name in ((0, "Droit"), (1, "Rond")):
        b = r.operator("nemo_kit.degrade_kind", text=name, depress=(o.get(fx_pile.prop(i, "genre"), 0) > .5) == bool(k))
        b.to, b.i = ("LINE", "RING")[k], i
    b = r.operator("nemo_kit.degrade_edit", text="", icon="ARROW_LEFTRIGHT")
    b.do, b.i = "FLIP", i
    n = len(D.read(o, i))
    lines([P[k] for n in range(n) for k in (D.COLORS[n], D.PLACES[n])] + [P[k] for k in ("fondu", "opacite", "gforce")] + [P[k] for k in ("gpoint", "gtirage") if o.get(fx_pile.prop(i, "gforce"), 0) > 0 or T().curves_for(o, fx_pile.path(i, "gforce"))] + [P[k] for k in ("dx", "dy", "fx", "fy")])


def of(o, part):
    """Le dégradé du fond (1) ou du contour (2) d'un calque : [numéro, sorte, actif], ou None"""
    L = [s for s in fx_pile.stack(o) if s[1] == "degrade" and fx_pile.aim(o, s[0], "degrade") in (0, part)]
    return next((s for s in L if s[2]), L[0] if L else None)


def button(r, o, part):
    """Le choix uni ou dégradé, au bout de la ligne Fond ou Contour des Propriétés"""
    r.operator("nemo_kit.degrade_menu", text="", icon="DOWNARROW_HLT", emboss=False).part = part


def on(o, part):
    s = of(o, part)
    return s if s and s[2] else None


def name(r, o, part):
    """À la place de la pastille de couleur : la sorte de dégradé"""
    s = on(o, part)
    r.operator("nemo_kit.degrade_menu", text="Rond" if o.get(fx_pile.prop(s[0], "genre"), 0) > .5 else "Droit").part = part


def row(l, o, part):
    s = of(o, part)
    if s and s[2]:
        strip(l.column(), o, s[0])


def turn(o, i, kind):
    """Droit ou rond. En passant au rond, le premier point va au milieu si on n'y avait pas touché"""
    q = {p[0]: p for p in FX["degrade"][3]}
    g = lambda k: o.get(fx_pile.prop(i, k), 0)
    x0, y0, x1, y1 = D.box(o, bpy.context.scene)
    x0, x1 = x0 + (x1 - x0) * D.EDGE, x1 - (x1 - x0) * D.EDGE
    if not any(T() and T().curves_for(o, fx_pile.path(i, k)) for k in ("dx", "dy")):
        mid, edge = (x0 + x1) / 2, (g("dx") - x0, g("dy") - (y0 + y1) / 2)
        if kind == "RING" and max(map(abs, edge)) < .2:
            fx.set_param(o, i, q["dx"], mid)
        elif kind == "LINE" and abs(g("dx") - mid) < .2 and abs(edge[1]) < .2:
            fx.set_param(o, i, q["dx"], x0)
    fx.set_param(o, i, q["genre"], float(kind == "RING"))


class _Un:
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty(options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and context.object is not None


class AK_OT_degrade_kind(_Un, bpy.types.Operator):
    "Remplir d'une couleur ou d'un dégradé"
    bl_idname, bl_label = "nemo_kit.degrade_kind", "Uni ou dégradé"
    to: EnumProperty(items=KINDS)
    part: IntProperty(min=0, max=2, default=0, options={"SKIP_SAVE"})

    def execute(self, context):
        o = context.object
        s = [self.i, "degrade", True] if self.i else of(o, self.part)
        if self.to == "FLAT":
            if s:
                fx.save(o, [[n, k, on and n != s[0]] for n, k, on in fx_pile.stack(o)])
            return {"FINISHED"}
        i = s[0] if s else fx.add(context, o, "degrade")
        if i is None:
            self.report({"WARNING"}, "Pas de dégradé possible sur ce calque")
            return {"CANCELLED"}
        if s is None and self.part:
            if self.part == 2:
                from . import fond_contour
                fond_contour.lay(o, True)
            o[f"fx{i}_vise"] = self.part
        if not self.i:
            fx.save(o, [[n, k, on or n == i] for n, k, on in fx_pile.stack(o)])
        turn(o, i, self.to)
        return {"FINISHED"}


class AK_OT_degrade_menu(bpy.types.Operator):
    "Une couleur unie, ou un dégradé à plusieurs couleurs"
    bl_idname, bl_label = "nemo_kit.degrade_menu", "Uni ou dégradé"
    part: IntProperty(default=1)

    def invoke(self, context, event):
        part = self.part

        def draw(m, _c):
            for k, name, _tip in KINDS:
                b = m.layout.operator("nemo_kit.degrade_kind", text=name, icon={"FLAT": "COLORSET_13_VEC", "LINE": "NODE_TEXTURE", "RING": "SHADING_RENDERED"}[k])
                b.to, b.part = k, part
        context.window_manager.popup_menu(draw, title="Contour" if part == 2 else "Fond")
        return {"INTERFACE"}


class AK_OT_degrade_edit(_Un, bpy.types.Operator):
    "Retourner le dégradé : la dernière couleur devient la première"
    bl_idname, bl_label = "nemo_kit.degrade_edit", "Retourner le dégradé"
    do: StringProperty(default="FLIP")

    def execute(self, context):
        o = context.object
        s = next((s for s in fx_pile.stack(o) if s[1] == "degrade" and self.i in (0, s[0])), None)
        if s is None:
            return {"CANCELLED"}
        for k in D.write(o, s[0], [(100 - p, c) for p, c in reversed(D.read(o, s[0]))]):
            if T():
                T().key_if_animated(context, o, fx_pile.path(s[0], k), None)
        return {"FINISHED"}


@bpy.app.handlers.persistent
def forget(*_):
    """Après un retour en arrière ou un nouveau projet, le calque fait foi"""
    _was.clear()


classes = (AK_OT_degrade_kind, AK_OT_degrade_menu, AK_OT_degrade_edit)
HOOKS = ("undo_post", "redo_post", "load_post")


def register():
    for c in classes:
        bpy.utils.register_class(c)
    for h in HOOKS:
        getattr(bpy.app.handlers, h).append(forget)


def unregister():
    for h in HOOKS:
        L = getattr(bpy.app.handlers, h)
        if forget in L:
            L.remove(forget)
    if bpy.app.timers.is_registered(later):
        bpy.app.timers.unregister(later)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
