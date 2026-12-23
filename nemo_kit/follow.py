"""Suivre un tracé : un calque attaché au début, à la fin ou à une position d'une forme, orienté dans le sens du chemin.
Il lit les réglages de « Réduire les tracés » (ou du Contour) de cette forme : quand le trait pousse, la flèche reste au bout.
Tout passe par deux contraintes natives, donc le rendu marche sans Nemo Kit."""
import bpy
from bpy.props import EnumProperty, StringProperty
from . import anchor, fx
from .comp import PX
from .units import T, in_comp

ON, FLAT, GAP, SEAM = "AK Suivre", "AK Suivre · rang", "AK Suivre · écart", "ak_couture"
BACK = "ak_envers"


def spec(o):
    """(numéro de l'effet, forme suivie) du premier effet actif, ou None"""
    for i, k, on in fx.stack(o):
        if k == "follow" and on:
            x = o.get(fx.prop(i, "trace"))
            if isinstance(x, bpy.types.Object) and x.type == "CURVE" and x.data.splines:
                return i, x
    return None


def source(x):
    """Où la forme garde son début et sa fin : [(effet, réglage)] pour début, fin, décalage"""
    st = [(i, k) for i, k, on in fx.stack(x) if on]
    i = next((i for i, k in st if k == "trim"), None)
    if i:
        return [fx.prop(i, "debut"), fx.prop(i, "fin"), fx.prop(i, "decal")]
    i = next((i for i, k in st if k == "stroke"), None)
    return [fx.prop(i, "debut"), fx.prop(i, "fin"), None] if i else [None, None, None]


def spot(where, s, e, turn, pos):
    """Place de 0 à 1 le long du tracé — même calcul que l'expression du pilote"""
    x = (s if where == 0 else e if where == 1 else s + (e - s) * pos / 100) / 100 + turn / 360
    return x if 0 <= x <= 1 else x % 1


def pieces(x, n=0):
    """Le tracé n, segment par segment, en points"""
    from mathutils.geometry import interpolate_bezier
    sp = x.data.splines[n] if len(x.data.splines) > n else None
    if sp is None or sp.type != "BEZIER":
        return []
    P = list(sp.bezier_points)
    out = []
    for a, b in zip(P, [*P[1:], P[0]] if sp.use_cyclic_u else P[1:]):
        flat_ = (a.handle_right - a.co).length + (b.handle_left - b.co).length < 1e-6
        out.append([a.co, b.co] if flat_ else interpolate_bezier(a.co, a.handle_right, b.handle_left, b.co, 24))
    return out


def reversed_(x):
    """Blender parcourt les contours fermés d'une forme plate dans le sens des aiguilles d'une montre, et les trous à l'inverse, quel que soit le sens du dessin"""
    ring = lambda n: [p for L in pieces(x, n) for p in L[:-1]]
    V = ring(0)
    if len(V) < 3:
        return False
    area = sum(a.x * b.y - b.x * a.y for a, b in zip(V, V[1:] + V[:1]))
    p, hole = V[0], False
    for n in range(1, len(x.data.splines)):
        if x.data.splines[n].use_cyclic_u:
            W = ring(n)
            for a, b in zip(W, W[1:] + W[:1]):
                if (a.y > p.y) != (b.y > p.y) and p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x:
                    hole = not hole
    return (area > 0) != hole


def at(o, f):
    """Où la contrainte emmène le calque à l'image f : matrice à poser devant la sienne, ou None. Sert à la trace de l'écho et aux calculs de position"""
    from math import atan2, pi
    from mathutils import Matrix
    from . import exprs
    q = spec(o)
    if q is None:
        return None
    i, x = q

    def val(who, p, default):
        if p is None:
            return default
        v = who.get(p, default)
        for fc in T().curves_for(who, f'["{p}"]'):
            v = fc.evaluate(f)
        return v
    (s, e, t), where = source(x), int(o.get(fx.prop(i, "ou"), 1))
    k = spot(where, val(x, s, 0), val(x, e, 100), val(x, t, 0), val(o, fx.prop(i, "pos"), 50))
    V = [v for n, L in enumerate(pieces(x)) for v in (L if n == 0 else L[1:])]
    if len(V) < 2:
        return None
    left = k * sum((b - a).length for a, b in zip(V, V[1:]))
    for a, b in zip(V, V[1:]):
        d = (b - a).length
        if left <= d and d > 1e-9:
            break
        left -= d
    else:
        left = d
    p = a.lerp(b, left / max(d, 1e-9))
    gap = val(o, fx.prop(i, "ecart"), 0) / PX
    M = exprs.matrix(x, f)
    way = b - a
    turn = atan2(way.y, way.x) + (pi if where == 0 else 0) if o.get(fx.prop(i, "orient"), 1) > .5 else 0.0
    sc = M.to_scale()
    return M @ Matrix.Translation(p) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Translation((gap / max(abs(sc.x * sc.y) ** .5, .001), 0, 0))


def seam(x):
    """Sur un tracé fermé, Blender part du dernier point : la part du dernier segment, à rajouter pour partir du premier"""
    k, sp = 0.0, x.data.splines[0] if x.data.splines else None
    if sp and sp.use_cyclic_u:
        L = [sum((q - p).length for p, q in zip(V, V[1:])) for V in pieces(x)]
        k = L[-1] / (sum(L) or 1) if L else 0.0
    back = int(bool(sp and sp.use_cyclic_u and reversed_(x)))
    if back:                                            # à l'envers, il part un pas plus tôt : la fin du segment qui arrive au dernier point
        P, n = sp.bezier_points, max(x.data.resolution_u, 1)
        a, b = P[-2], P[-1]
        if a.handle_right_type == b.handle_left_type == "VECTOR":
            step = (b.co - a.co).length
        else:
            t = 1 - 1 / n
            step = (b.co - (a.co * (1 - t) ** 3 + a.handle_right * 3 * t * (1 - t) ** 2 + b.handle_left * 3 * t * t * (1 - t) + b.co * t ** 3)).length
        k += step / (sum(L) or 1)
    turned = x.get(BACK, 0) != back
    if turned or abs(x.get(SEAM, -1.0) - k) > 1e-6:
        x[SEAM], x[BACK] = k, back
        x.update_tag()
    return turned


def settle(s):
    todo = set()
    for o in s.objects:
        c = o.constraints.get(ON)
        if c:
            flat(o)
            if c.target and seam(c.target):
                todo.add(c.target)
    for o in s.objects if todo else ():                 # le tracé s'est retourné : ses calques changent d'axe
        if ON in o.constraints and o.constraints[ON].target in todo:
            build(o)


def build(o):
    ad = o.animation_data
    for p in [d.data_path for d in ad.drivers if d.data_path.startswith(f'constraints["{ON}')] if ad else ():
        o.driver_remove(p)
    for n in (GAP, ON, FLAT):
        c = o.constraints.get(n)
        if c:
            o.constraints.remove(c)
    q = spec(o)
    if q is None:
        return
    i, x = q
    where, turned = int(o.get(fx.prop(i, "ou"), 1)), o.get(fx.prop(i, "orient"), 1) > .5
    x.data.use_path = True
    seam(x)
    g = o.constraints.new("TRANSFORM")                  # l'écart : une avance fixe, avant d'être porté par le tracé
    g.name, g.target, g.owner_space, g.target_space, g.map_to, g.mix_mode = GAP, x, "LOCAL", "LOCAL", "LOCATION", "ADD"
    c = o.constraints.new("FOLLOW_PATH")
    c.name, c.target, c.use_fixed_location, c.use_curve_follow = ON, x, True, turned
    c.forward_axis, c.up_axis = "TRACK_NEGATIVE_X" if (where == 0) != bool(x.get(BACK)) else "FORWARD_X", "UP_Z"
    d = c.driver_add("offset_factor").driver
    d.type = "SCRIPTED"

    def var(d, name, who, path):
        v = d.variables.new()
        v.name = name
        v.targets[0].id, v.targets[0].data_path = who, path
    s, e, turn = source(x)
    for name, p in (("s", s), ("e", e), ("t", turn)):
        if p:
            var(d, name, x, f'["{p}"]')
    var(d, "p", o, fx.path(i, "pos"))
    A, B = "s" if s else "0", "e" if e else "100"
    at = A if where == 0 else B if where == 1 else f"({A}+({B}-{A})*p/100)"
    var(d, "k", x, f'["{SEAM}"]')
    var(d, "r", x, f'["{BACK}"]')
    at = f"(1-2*r)*({at}/100+k" + ("+t/360)" if turn else ")")
    d.expression = f"{at} if {at}>=0 and {at}<=1 else {at}-floor({at})"
    for k in ("to_min_x", "to_max_x"):
        d = o.constraints[GAP].driver_add(k).driver
        d.type = "SCRIPTED"
        var(d, "g", o, fx.path(i, "ecart"))
        for n, c in (("x", "SCALE_X"), ("y", "SCALE_Y")):       # en pixels de la compo, même si la forme est agrandie
            v = d.variables.new()
            v.name, v.type = n, "TRANSFORMS"
            v.targets[0].id, v.targets[0].transform_type = x, c
        d.expression = f"g/{PX:g}/max(sqrt(abs(x*y)),.001)"
    c = o.constraints.new("LIMIT_LOCATION")             # la place dans la pile ne dépend pas de la forme suivie
    c.name, c.use_min_z, c.use_max_z = FLAT, True, True
    anchor.last(o)
    flat(o)


def flat(o):
    c = o.constraints.get(FLAT)
    from .index import mine
    if c and not mine(o) and abs(c.min_z - o.delta_location.z) > 1e-6:
        c.min_z = c.max_z = o.delta_location.z


def attach(context, o, x, where=1):
    """Pose « Suivre un tracé » sur o. Sa position repart de zéro : elle devient un écart par rapport au tracé"""
    st = fx.stack(o)
    i = next((i for i, k, _on in st if k == "follow"), None) or fx.add(context, o, "follow")
    if i is None or not fx.able(o, "follow", x):
        return False
    o[fx.prop(i, "trace")], o[fx.prop(i, "ou")] = x, float(where)
    if not T().curves_for(o, "location"):
        o["ak_avant"] = list(o.location)
        o.location = (0, 0, o.location.z)
    fx.rebuild(o)
    return True


def _targets(self, context):
    global _kept
    x = context.object
    _kept = [(o.name, o.name, "") for o in T().layers(context) if o != x and fx.fits(o, "follow") and fx.able(o, "follow", x)] or [("", "Aucun calque à attacher", "")]
    return _kept


class AK_OT_attach(bpy.types.Operator):
    "Attacher un calque au bout de ce tracé : il le suit quand il se dessine, tourné dans le sens du chemin"
    bl_idname = "nemo_kit.attach"
    bl_label = "Attacher au tracé"
    bl_options = {"REGISTER", "UNDO"}
    bl_property = "to"
    where: EnumProperty(name="Où", items=[("1", "À la fin", ""), ("0", "Au début", ""), ("2", "À une position", "")])
    new: EnumProperty(items=[("NONE", "Un calque de la compo", ""), ("ARROW", "Nouvelle flèche", ""), ("DOT", "Nouveau point", "")])
    to: EnumProperty(name="Calque", items=_targets)

    @classmethod
    def poll(cls, context):
        o = context.object
        return in_comp(context.scene) and context.mode == "OBJECT" and o is not None and o.type == "CURVE" and bool(o.get("ak_calque"))

    def invoke(self, context, event):
        if self.new != "NONE":
            return self.execute(context)
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    def execute(self, context):
        x = context.object
        o = tip(context, x, self.new) if self.new != "NONE" else bpy.data.objects.get(self.to)
        if o is None:
            return {"CANCELLED"}
        if not attach(context, o, x, int(self.where)):
            self.report({"WARNING"}, "Ce calque ne peut pas suivre ce tracé")
            return {"CANCELLED"}
        T().pick(context, [o])
        fx.show_controls(context)
        return {"FINISHED"}


class AK_OT_attach_to(bpy.types.Operator):
    "Les calques choisis suivent le tracé du calque actif, au bout qui se dessine"
    bl_idname = "nemo_kit.attach_to"
    bl_label = "Attacher la sélection au tracé actif"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return AK_OT_attach.poll(context) and len(context.selected_objects) > 1

    def execute(self, context):
        x = context.object
        n = sum(attach(context, o, x) for o in context.selected_objects if o != x and fx.fits(o, "follow"))
        if not n:
            self.report({"WARNING"}, "Aucun de ces calques ne peut suivre ce tracé")
            return {"CANCELLED"}
        return {"FINISHED"}


def tip(context, x, kind):
    """Une flèche ou un point à la taille et à la couleur du trait. La flèche pointe vers la droite : le sens du chemin"""
    from . import tools
    from .pen import write
    from mathutils import Vector
    i = next((i for i, k, _on in fx.stack(x) if k == "stroke"), None)
    w = max(x.get(fx.prop(i, "largeur"), 8), 3) / PX if i else .1
    col = tuple(x[fx.prop(i, "couleur")]) if i else None
    o = tools.new_shape(context, "ELLIPSE")
    if kind == "DOT":
        o.data.splines.clear()
        tools.write_shape(o.data, "ELLIPSE", w * 2.4, w * 2.4)
    else:
        P = [Vector((w * 2.2, 0, 0)), Vector((-w * 1.4, w * 1.9, 0)), Vector((-w * .7, 0, 0)), Vector((-w * 1.4, -w * 1.9, 0))]
        write(o.data, [{"closed": True, "pts": [[p.copy(), p.copy(), p.copy(), False] for p in P]}])
    o.data.name = o.name = "Point" if kind == "DOT" else "Flèche"
    from .script_host import paint
    if col:
        paint(o, col)
    return o


classes = (AK_OT_attach, AK_OT_attach_to)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
