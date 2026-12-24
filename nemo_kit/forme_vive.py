"""Branches, rayon intérieur et arrondis d'une étoile ou d'un polygone, dans les Propriétés. Sans clé, le réglage redessine le tracé lui-même ;
le chronomètre, ou un tracé qui se recoupe, pose l'effet « Forme réglable », qui porte les clés"""
import bpy
from bpy.props import EnumProperty, FloatProperty, IntProperty
from . import fx, fx_forme, fx_pile, panes, pen_points
from .fx_table import FX
from .reperes import T, in_comp

ROWS = (("branches", "Branches", "ak_forme_n"), ("creux", "Rayon creux", "ak_forme_creux"), ("rond", "Bouts ronds", "ak_forme_rond"), ("rondi", "Creux ronds", "ak_forme_rondi"))
_seen = {}                                              # {tracé : (empreinte, réglages)} : le volet relit la forme à chaque dessin


def mark(o):
    S = o.data.splines
    return tuple(round(v, 5) for s in S for p in s.bezier_points for q in (p.co, p.handle_left, p.handle_right) for v in q[:2]) if len(S) == 1 else ()


def of(o):
    """Les réglages d'une étoile ou d'un polygone : ceux de l'effet, sinon ceux qu'on lit dans le tracé. None pour une autre forme"""
    if o is None or o.type != "CURVE":
        return None
    s = fx_forme.of(o)
    if s:
        v = fx_forme.values(o, s[0])
    else:
        k, m = o.data.name, mark(o)
        if _seen.get(k, (0,))[0] != m:
            if len(_seen) > 40:
                _seen.clear()
            _seen[k] = m, None if pen_points.poses(o) else fx_forme.read(o)
        v = _seen[k][1]
    return v if v and v["genre"] >= fx_forme.POLYGON else None


def redraw(o, v):
    """Refait le tracé d'après les réglages, au même endroit"""
    from .comp import PX
    sp = o.data.splines[0]
    old = [p.co.xy.copy() for p in sp.bezier_points]
    cx, cy = (sum(p[k] for p in old) / len(old) for k in (0, 1))
    P, mat = fx_forme.outline(v), sp.material_index
    if len(P) != len(old):
        o.data.splines.clear()
        sp = o.data.splines.new("BEZIER")
        sp.bezier_points.add(len(P) - 1)
        sp.use_cyclic_u, sp.material_index = True, mat
    for p, q in zip(sp.bezier_points, P):
        p.handle_left_type = p.handle_right_type = "FREE"
        p.co, p.handle_left, p.handle_right = ((x / PX + cx, y / PX + cy, 0) for x, y in q)
        p.radius = 0
    o.data.update_tag()


def getter(key):
    return lambda o: (of(o) or {}).get(key, 0)


def setter(key):
    def put(o, x):
        v, s = of(o), fx_forme.of(o)
        if v is None:
            return
        if not s and fx_forme.crosses({**v, key: x}) and fx.add(bpy.context, o, "forme") is not None:
            s = fx_forme.of(o)
        if s:
            fx.set_param(o, s[0], next(q for q in FX["forme"][3] if q[0] == key), x)
            if T():
                T().key_if_animated(bpy.context, o, fx_pile.path(s[0], key), None)
        else:
            redraw(o, {**v, key: x})
    return put


def draw(l, o):
    v = of(o)
    if v is None:
        return
    s, star = fx_forme.of(o), v["genre"] == fx_forme.STAR
    for key, name, prop in ROWS:
        if key in {"creux", "rondi"} and not star:
            continue

        def watch(r, key=key):
            p = s and fx_pile.path(s[0], key)
            on = bool(s and T() and T().curves_for(o, p))
            if s:
                r.operator("nemo_kit.stopwatch", text="", icon="PREVIEW_RANGE", emboss=on, depress=on).path = p
            else:
                r.operator("nemo_kit.forme_chrono", text="", icon="PREVIEW_RANGE", emboss=False).key = key
        panes.line(l, name, watch).prop(o, prop, text="")


class AK_OT_forme_chrono(bpy.types.Operator):
    "Animer ce réglage à partir d'ici"
    bl_idname, bl_label, bl_options = "nemo_kit.forme_chrono", "Chronomètre", {"REGISTER", "UNDO"}
    key: EnumProperty(items=[(k, n, "") for k, n, _p in ROWS])

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and of(context.object) is not None

    def execute(self, context):
        o = context.object
        s = fx_forme.of(o)
        i = s[0] if s else fx.add(context, o, "forme")
        if i is None:
            self.report({"WARNING"}, "Ce calque a déjà le plus d'effets possible")
            return {"CANCELLED"}
        return bpy.ops.nemo_kit.stopwatch(path=fx_pile.path(i, self.key))


def register():
    bpy.utils.register_class(AK_OT_forme_chrono)
    O, skip = bpy.types.Object, {"options": {"SKIP_SAVE"}}
    O.ak_forme_n = IntProperty(name="Branches", description="Nombre de branches de l'étoile, ou de côtés du polygone", min=3, max=100, get=lambda o: int(getter("branches")(o) or 3), set=setter("branches"), **skip)
    O.ak_forme_creux = FloatProperty(name="Rayon intérieur", description="Où tombent les creux de l'étoile, en pourcentage du rayon", min=0, max=500, soft_max=100, precision=1, step=100, subtype="PERCENTAGE", get=getter("creux"), set=setter("creux"), **skip)
    O.ak_forme_rond = FloatProperty(name="Arrondi des pointes", description="Adoucit les pointes. En dessous de zéro, elles se vrillent", soft_min=0, soft_max=200, precision=1, step=100, subtype="PERCENTAGE", get=getter("rond"), set=setter("rond"), **skip)
    O.ak_forme_rondi = FloatProperty(name="Arrondi des creux", description="Adoucit les creux de l'étoile", soft_min=0, soft_max=200, precision=1, step=100, subtype="PERCENTAGE", get=getter("rondi"), set=setter("rondi"), **skip)


def unregister():
    O = bpy.types.Object
    del O.ak_forme_n, O.ak_forme_creux, O.ak_forme_rond, O.ak_forme_rondi
    bpy.utils.unregister_class(AK_OT_forme_chrono)
