"""Point d'ancrage : la grille de neuf points du panneau Propriétés, et « Réinitialiser » le groupe Transformer, comme dans After."""
import json
import bpy
from bpy.props import EnumProperty, FloatProperty
from mathutils import Matrix, Vector
from . import anchor, exprs, multiparent, precomp, rig, trace, units
from .comp import PX
from .units import OPA, ROT, T

SPOTS = ("TL", "TC", "TR", "ML", "MC", "MR", "BL", "BC", "BR")
NAMES = ("En haut à gauche", "En haut au centre", "En haut à droite", "Au milieu à gauche", "Au centre", "Au milieu à droite", "En bas à gauche", "En bas au centre", "En bas à droite")


def able(o):
    return o is not None and (o.type in {"MESH", "CURVE", "FONT", "GREASEPENCIL"} or precomp.is_ctl(o))


def spot(o, k):
    """Un des neuf points du cadre, dans le repère du calque"""
    x, y = _bare(o)
    f = {"L": 0, "C": .5, "R": 1, "T": 1, "M": .5, "B": 0}
    return Vector((min(x) + (max(x) - min(x)) * f[k[1]], min(y) + (max(y) - min(y)) * f[k[0]], 0))


def _bare(o):
    """Le cadre du dessin seul : un contour ou une ombre l'agrandit, l'ancrage n'en tient pas compte"""
    if o.type in {"MESH", "CURVE", "FONT"} and o.modifiers and "ak_ctl" not in o:
        me = o.data if o.type == "MESH" else o.to_mesh()
        n = len(me.vertices) if me else 0
        if n:
            import numpy as np
            v = np.empty(n * 3, np.float32)
            me.vertices.foreach_get("co", v)
            v = v.reshape(-1, 3)
            x, y = [(float(v[:, i].min()), float(v[:, i].max())) for i in (0, 1)]
        if o.type != "MESH":
            o.to_mesh_clear()
        if n:
            return x, y
    B = units.box(o)
    return [b.x for b in B], [b.y for b in B]


def nearest(o):
    """Le point de la grille où se trouve l'ancrage, s'il y en a un"""
    tl, br, a = spot(o, "TL"), spot(o, "BR"), anchor.point(o)
    e = max(.004, .004 * max(br.x - tl.x, tl.y - br.y))
    return next((k for k in SPOTS if (p := spot(o, k) - a) is not None and abs(p.x) < e and abs(p.y) < e), None) if br.x - tl.x > 1e-4 or tl.y - br.y > 1e-4 else None


def _drawing(o, p):
    import numpy as np
    for lay in o.data.layers:
        for f in lay.frames:
            for n in ("position", "handle_left", "handle_right"):
                a = f.drawing.attributes.get(n)
                if a is not None and len(a.data):
                    v = np.empty(len(a.data) * 3, np.float32)
                    a.data.foreach_get("vector", v)
                    v = v.reshape(-1, 3) - np.array((p.x, p.y, 0), np.float32)
                    a.data.foreach_set("vector", v.ravel())
            f.drawing.tag_positions_changed()


def shift(o, p):
    """Met l'ancrage au point p du calque : le dessin recule d'autant, ce qui est attaché ne bouge pas"""
    d = Matrix.Translation((-p.x, -p.y, 0))
    if not precomp.is_ctl(o):
        note = "ak_ancre" in o or o.type != "MESH"
        if o.data.users > 1:
            o.data = o.data.copy()
        if o.type == "FONT":
            o.data.offset_x -= p.x
            o.data.offset_y -= p.y
        elif o.type == "GREASEPENCIL":
            _drawing(o, p)
        else:
            o.data.transform(d)
        if note:
            a = o.get("ak_ancre", (0, 0, 0))
            o["ak_ancre"] = [a[0] + p.x * PX, a[1] - p.y * PX, 0.0]
        ps = trace.poses(o)
        if ps:                                          # les clés de tracé gardent chaque forme en nombres
            for sh in ps.values():
                for _c, *P in sh:
                    for q in P:
                        q[1:] = [round(v - (p.x, p.y)[i % 2], 5) for i, v in enumerate(q[1:])]
            o["ak_poses"] = json.dumps(ps)
        o.data.update_tag()
    L = rig.pins(o)
    for c in o.children:
        if not multiparent.push(c, d):
            c.matrix_parent_inverse = d @ c.matrix_parent_inverse
    if L:                                               # Shapper : la pose de départ des pins se compte depuis l'ancrage
        for c in L:
            m = c.matrix_parent_inverse.to_translation()
            c.matrix_parent_inverse = Matrix()
            _offset(c, m)
            r = c["ak_rest"]
            c["ak_rest"] = (r[0] - p.x, r[1] - p.y, 0.0)
        rig.build(o)
    o.update_tag()


def _offset(o, d):
    """Décale la position et toutes ses clés"""
    for fc in T().curves_for(o, "location", None):
        if fc.array_index < 2 + units.is_3d(o):
            for q in fc.keyframe_points:
                for h in ("co", "handle_left", "handle_right"):
                    getattr(q, h).y += d[fc.array_index]
            fc.update()
    if exprs.on(o, "location"):                         # l'expression écrit la position : l'écart va à côté
        o.delta_location.x += d[0]
        o.delta_location.y += d[1]
    else:
        o.location.x += d[0]
        o.location.y += d[1]
        if units.is_3d(o):
            o.location.z += d[2]


def move(o, p):
    """Même chose, sans que le calque bouge à l'image : la position absorbe l'écart"""
    if anchor.on(o):
        return anchor.place(o, p)
    d = o.matrix_basis.to_3x3() @ Vector((p.x, p.y, 0))
    shift(o, p)
    _offset(o, d)


class AK_OT_anchor(bpy.types.Operator):
    "Placer le point d'ancrage ici, sans bouger le calque"
    bl_idname = "nemo_kit.anchor"
    bl_label = "Point d'ancrage"
    bl_options = {"REGISTER", "UNDO"}
    spot: EnumProperty(items=[(k, n, "") for k, n in zip(SPOTS, NAMES)], default="MC")

    @classmethod
    def description(cls, context, q):
        return f"Point d'ancrage : {NAMES[SPOTS.index(q.spot)].lower()}. Le calque ne bouge pas"

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and any(able(o) for o in context.selected_objects)

    def execute(self, context):
        for o in [o for o in context.selected_objects if able(o)]:
            move(o, spot(o, self.spot))
        context.view_layer.update()
        return {"FINISHED"}


class AK_OT_reset_transform(bpy.types.Operator):
    "Remettre tout le groupe Transformer à zéro : ancrage, position, échelle, rotation et opacité. Une propriété animée reçoit une clé, une expression reste"
    bl_idname = "nemo_kit.reset_transform"
    bl_label = "Réinitialiser"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(context.selected_objects)

    def execute(self, context):
        s = context.scene
        for o in context.selected_objects:
            home = _home(o)
            if able(o) and context.mode == "OBJECT":
                p = home if home is not None else spot(o, "MC")
                if anchor.on(o):
                    anchor.reset(o)
                elif precomp.is_ctl(o):
                    move(o, p)
                else:
                    shift(o, p)
            free, o.ak_scale_free = o.ak_scale_free, True
            for n, (path, i, _l) in units.FIELDS.items():
                if i not in units.comps(o, path) or exprs.on(o, path) or path == "location" and precomp.is_ctl(o):
                    continue
                v = 1.0 if path == "scale" else 0.0
                if o.type == "CAMERA" and n == "ak_z":
                    continue
                setattr(o, n, units.to_ae(o, path, i, v))
            o.ak_scale_free = free
            if not exprs.on(o, OPA) and "ak_opacite" in o.keys():
                o.ak_opacity = 100
            if not any(T().curves_for(o, "location", None)):
                o.delta_location.x = o.delta_location.y = 0
        s.frame_set(s.frame_current)
        return {"FINISHED"}


def _home(o):
    """L'ancrage de départ quand il n'est pas au milieu : la ligne de base d'un texte, le centre de la feuille d'un dessin"""
    if o.type == "FONT":
        return Vector((o.data.offset_x, o.data.offset_y, 0))
    if o.type == "GREASEPENCIL":
        a = o.get("ak_ancre", (0, 0, 0))
        return Vector((-a[0] / PX, a[1] / PX, 0))
    return None


def grid(l, context, o):
    """Neuf points, celui de l'ancrage allumé"""
    from .tools import icon
    on = nearest(o)
    c = l.column(align=True)
    c.scale_x = 1.05
    c.scale_y = 1.06
    for i in (0, 3, 6):
        r = c.row(align=True)
        for k in SPOTS[i:i + 3]:
            r.operator("nemo_kit.anchor", text="", icon_value=icon("a_on" if k == on else "a_mid" if k == "MC" else "a_dot"), emboss=False).spot = k


def draw(l, context, o):
    s = l.row(align=True).split(factor=.4, align=True)      # même grille que les lignes du dessous (panes.line)
    a = s.row()
    a.alignment = "LEFT"
    b = a.box()
    b.scale_x = b.scale_y = .8
    grid(b, context, o)
    r = s.row(align=True)
    c = r.column(align=True)
    c.label(text="Point d'ancrage")
    c.prop(o, "ak_ax", text="X")
    c.prop(o, "ak_ay", text="Y")
    if units.is_3d(o):
        c.prop(o, "ak_az", text="Z")
    r.separator(factor=.4)
    on = anchor.on(o) and bool(T().curves_for(o, anchor.PATH))
    r.operator("nemo_kit.stopwatch", text="", icon="PREVIEW_RANGE", emboss=on, depress=on).path = anchor.PATH


_classes = (AK_OT_anchor, AK_OT_reset_transform)


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    for n, i in (("ak_ax", 0), ("ak_ay", 1), ("ak_az", 2)):
        g, s = anchor.field(i)
        setattr(bpy.types.Object, n, FloatProperty(name="Ancrage " + "XYZ"[i], description="Compté depuis le coin haut gauche du calque, en pixels. Comme dans After, le changer ici déplace le calque ; la grille, elle, le laisse en place", get=g, set=s, precision=1, step=100, options={"SKIP_SAVE"}))


def unregister():
    del bpy.types.Object.ak_ax, bpy.types.Object.ak_ay, bpy.types.Object.ak_az
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
