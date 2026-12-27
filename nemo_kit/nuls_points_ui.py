"""Clic droit sur un point d'un tracé : des nuls sur ce point, sur les points choisis ou sur tout le tracé, et un nul qui voyage le long du tracé"""
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty
from . import bench, follow_ops, lignes_prises, nuls_points, panes, pen, pen_points, points_trace, rig
from .comp import PX
from .empile import add_layer
from .outil_actif import current
from .reperes import T, in_comp
from .rig_prise import state as shapper
from .traits_points import project

HOW = [("DRIVE", "Un nul contrôle chaque point", "Bouger, animer ou parenter le nul bouge le point"),
       ("FOLLOW", "Un nul suit chaque point", "Le nul reste sur le point quand le tracé bouge ou s'anime. On y attache un autre calque"),
       ("TURN", "Un nul suit chaque point, rotation comprise", "Pour une forme pliée par Shapper : le nul tourne avec elle")]


def shape(context):
    """La forme choisie, si on peut poser des nuls sur ses points"""
    o = context.object
    ok = o is not None and o.type == "CURVE" and o.get("ak_calque") and "ak_roto" not in o and o.select_get() and not o.hide_select
    return o if ok and nuls_points.spots(o) else None


def chosen(context, o):
    """Numéros des points choisis avec l'outil en main : la souris, Modifier les lignes, la plume ou Shapper"""
    L, k = nuls_points.spots(o), current(context)
    if k == "POINTS":
        now = lignes_prises.chosen(context)
        pts = {(now[1]["id"], i) for i in lignes_prises.sel["pts"]} if now and now[0] == o else set()
        return [n for n, p in enumerate(L) if p in pts]
    if k == "PEN" and pen.sel["o"] == o.name:
        return [n for n, p in enumerate(L) if p == (pen.sel["s"], pen.sel["i"])]
    if k == "TRACE" and points_trace.sel["o"] == o.name:
        return [n for n, p in enumerate(L) if p in points_trace.sel["pts"]]
    v = shapper["vert"]
    return [v[1]] if k == "SHAPPER" and v and v[0] == o.name and v[1] < len(L) else []


def take(context, x, y):
    """Clic droit à cet endroit : y a-t-il un point du tracé ? S'il n'était pas choisi, il le devient, seul"""
    o, k = shape(context), current(context)
    if o is None or k not in {"POINTS", "PEN", "SHAPPER", "TRACE"}:
        return False
    L = nuls_points.spots(o)
    P = np.array([o.data.splines[s].bezier_points[i].co[:2] for s, i in L]) * PX
    d = np.linalg.norm(project(context, o, lignes_prises.look(o, P)) - (x, y), axis=1)
    n = int(np.argmin(d))
    if d[n] > lignes_prises.unit(9):
        return False
    if n in chosen(context, o):
        return True
    s, i = L[n]
    if k == "PEN":
        pen.sel.update(o=o.name, s=s, i=i)
    elif k == "TRACE":
        points_trace.sel.update(o=o.name, pts={(s, i)})
    elif k == "SHAPPER":
        shapper["vert"] = o.name, n
    else:
        q = next(q for q in lignes_prises.lines(o, context.scene.frame_current) if q["id"] == s)
        lignes_prises.choose(context, o, q)
        lignes_prises.sel["pts"] = {i}
    context.area.tag_redraw()
    return True


class AK_OT_nuls(bench.Op, bpy.types.Operator):
    "Des nuls sur les points d'un tracé"
    bl_idname = "nemo_kit.nuls"
    bl_label = "Nuls sur les points du tracé"
    how: EnumProperty(name="Les nuls", items=HOW)
    all: BoolProperty(name="Tout le tracé", description="Tous les points, même si quelques-uns sont choisis")

    @classmethod
    def description(cls, _context, p):
        return next(d for k, _n, d in HOW if k == p.how)

    def execute(self, context):
        o = shape(context)
        if o is None:
            return self.no("Sélectionner d'abord une forme")
        pts = not self.all and chosen(context, o) or range(len(nuls_points.spots(o)))
        busy = nuls_points.held(o)                      # déjà tirés par un nul : c'est lui qu'il faut prendre
        pts = [k for k in pts if k not in busy]
        no = nuls_points.why_not(o, self.how, pts)
        if no:
            return self.no(no)
        L = nuls_points.drive(context, o, pts) if self.how == "DRIVE" else nuls_points.follow(context, o, pts, self.how == "TURN")
        T().pick(context, L)
        bench.redraw()
        return {"FINISHED"}


class AK_OT_nul_trace(bench.Op, bpy.types.Operator):
    "Un nul posé sur le tracé, qui le parcourt : sa Position de 0 à 100, son écart et son orientation sont dans Options d'effet"
    bl_idname = "nemo_kit.nul_trace"
    bl_label = "Un nul le long du tracé"

    def execute(self, context):
        o = shape(context)
        if o is None:
            return self.no("Sélectionner d'abord une forme")
        n = add_layer(context, bpy.data.objects.new(f"Sur le tracé – {o.name}", None))
        n.empty_display_type, n.empty_display_size = "PLAIN_AXES", .3
        if not follow_ops.attach(context, n, o, 2):
            bpy.data.objects.remove(n)
            return self.no("Ce tracé ne peut pas être suivi")
        T().pick(context, [n])
        panes.show_controls(context)
        bench.redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- les menus
class AK_MT_nuls(bpy.types.Menu):
    bl_label = "Nuls sur le tracé"

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def draw(self, context):
        l, o = self.layout, shape(context)
        if o is None:
            l.label(text="Sélectionner d'abord une forme")
            return
        pts, n = chosen(context, o), len(nuls_points.spots(o))
        hows = [h for h in HOW if h[0] != "DRIVE" and rig.pins(o) or h[0] != "TURN" and not rig.pins(o)]
        for some, title in ((True, "Point choisi" if len(pts) == 1 else f"{len(pts)} points choisis"), (False, f"Tout le tracé : {n} points")):
            if some and not pts:
                continue
            l.label(text=title)
            for k, text, _d in hows:
                b = l.operator("nemo_kit.nuls", text=text)
                b.how, b.all = k, not some
            l.separator()
        l.operator("nemo_kit.nul_trace", icon="EMPTY_AXIS")
        if pen_points.hooked(o):
            l.operator("nemo_kit.unhook")


class AK_MT_nuls_point(bpy.types.Menu):
    bl_label = "Point du tracé"
    poll = AK_MT_nuls.poll

    def draw(self, context):
        AK_MT_nuls.draw(self, context)
        self.layout.separator()
        self.layout.menu("AK_MT_layer")


def in_menu(l, context):
    """La ligne du menu d'un calque de forme"""
    if shape(context):
        l.menu("AK_MT_nuls")


FIND = [("Nuls qui contrôlent les points du tracé", "Points follow nulls, Create Nulls From Paths, attacher le tracé", "nemo_kit.nuls", {"how": "DRIVE"}, 0),
        ("Nuls qui suivent les points du tracé", "Nulls follow points, Create Nulls From Paths, attacher à un point", "nemo_kit.nuls", {"how": "FOLLOW"}, 0),
        ("Un nul le long du tracé", "Trace Path, nul sur le tracé, suivre le tracé, progression", "nemo_kit.nul_trace", {}, 0)]
classes = (AK_OT_nuls, AK_OT_nul_trace, AK_MT_nuls, AK_MT_nuls_point)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
