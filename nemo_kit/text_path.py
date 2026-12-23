"""Options de tracé d'un texte, comme dans After : ses lettres se posent le long d'une forme ou d'un masque, après les animateurs.
Le texte reste le calque d'origine ; c'est un effet « chemin » de sa pile, donc ses marges ont leurs lignes et leurs clés dans la timeline."""
import bpy
from bpy.props import EnumProperty
from . import fx, text_range
from .comp import PX
from .langue import fr
from .units import T, in_comp

KIND, NAME, BARE = "chemin", "AK Tracé", "ak_nu"
SPEC = {q[0]: q for q in fx.FX[KIND][3]}
SWITCHES = ("c_inverse", "c_perp", "c_force")


def mine(o):
    """Le numéro de l'effet et s'il est allumé, ou None"""
    return next(((i, on) for i, k, on in fx.stack(o) if k == KIND), None)


def spec(o):
    """(numéro, forme suivie) ou None"""
    q = mine(o) if o.type == "FONT" else None
    x = o.get(fx.prop(q[0], "c_trace")) if q and q[1] else None
    return (q[0], x) if isinstance(x, bpy.types.Object) and x.type == "CURVE" and x.data.splines else None


def bare(x):
    """La forme sans ses effets ni son fond : un objet jamais affiché qui partage ses points, donc aussi leur animation"""
    h = x.get(BARE)
    if h is not None and h.get("ak_de") != x.name:
        other = bpy.data.objects.get(h.get("ak_de", ""))
        if other is not None and other != x and other.get(BARE) == h:       # forme dupliquée : elle reçoit le sien
            h = None
        else:
            h["ak_de"] = x.name
    if h is None:
        h = bpy.data.objects.new("AK tracé nu · " + x.name, x.data)
        h["ak_de"], h["ak_interne"] = x.name, 1
        m = h.modifiers.new("AK Nu", "NODES")
        m.node_group = text_range._tree("Tracé nu", [], naked)
        x[BARE] = h
    if h.data != x.data:
        h.data = x.data
    return h


# ---------------------------------------------------------------- nœuds
def naked(net, geo, _I):
    """La forme en points, dans l'ordre du dessin : lue d'un autre calque, elle n'arrive jamais en courbe (fermée, Blender l'a déjà remplie, dans le même ordre)"""
    return net("GeometryNodeCurveToMesh", {0: geo}).outputs[0]


def source(net, geo, I):
    """Les lettres, plus la place de chacune sur sa ligne de base : son milieu et ses deux bords"""
    from .text_range import PIV, _named, _source, _store
    g = _source(net, geo, I)
    where = net("GeometryNodeInputPosition").outputs[0]
    g = _store(net, g, "ak_av", net("ShaderNodeSeparateXYZ", {0: _named(net, PIV, "FLOAT_VECTOR")}).outputs[0], "FLOAT")
    where = net("ShaderNodeSeparateXYZ", {0: where}).outputs[0]
    main = next(n for n in net.tree.nodes if n.bl_idname == "GeometryNodeStringToCurves")
    for name, side in (("ak_g", "Bottom Left"), ("ak_dr", "Bottom Right")):
        n = net("GeometryNodeStringToCurves")
        for a in main.inputs:
            if a.links:
                net.put(n.inputs[a.identifier], a.links[0].from_socket)
        n.inputs["Pivot Point"].default_value = side
        x = net("ShaderNodeSeparateXYZ", {0: n.outputs["Pivot Point"]}).outputs[0]
        x = net("GeometryNodeSampleIndex", {0: n.outputs[0], 1: x, 2: net("GeometryNodeInputIndex").outputs[0]}, data_type="FLOAT", domain="INSTANCE").outputs[0]
        g = _store(net, g, name, net.math("ADD", x, where), "FLOAT")
    return g


ROAD = [("Tracé", "Object"), ("Calque", "Object"), ("Première marge", "Float"), ("Dernière marge", "Float"), ("Inverser", "Bool"), ("Perpendiculaire", "Bool"), ("Forcer", "Bool"), ("Ancrage", "Float"), ("Fermé", "Bool"), ("Points", "Int")]


def road(net, geo, I):
    """Pose chaque lettre à sa distance sur le tracé. Tout ce que les animateurs ont fait tourne avec elle"""
    from .text_range import _named, _store
    m = net.math
    line = net("GeometryNodeMeshToPoints", {0: net("GeometryNodeObjectInfo", {0: I["Tracé"]}, transform_space="ORIGINAL").outputs["Geometry"]}).outputs[0]
    line = net("GeometryNodeDeleteGeometry", {0: line, 1: net("FunctionNodeCompare", {"A": net("GeometryNodeInputIndex").outputs[0], "B": I["Points"]}, data_type="INT", operation="GREATER_EQUAL").outputs[0]}, domain="POINT").outputs[0]
    line = net("GeometryNodePointsToCurves", {0: line, "Weight": net("GeometryNodeInputIndex").outputs[0]}).outputs[0]
    line = net("GeometryNodeSetSplineCyclic", {0: line, "Cyclic": I["Fermé"]}).outputs[0]
    there = net("GeometryNodeObjectInfo", {0: I["Calque"]}, transform_space="RELATIVE").outputs["Transform"]
    pos = net("GeometryNodeInputPosition").outputs[0]
    pos = net("FunctionNodeTransformPoint", {0: pos, 1: there}).outputs[0]
    line = net("GeometryNodeSetPosition", {0: line, "Position": net.vec("MULTIPLY", pos, (1, 1, 0))}).outputs[0]
    # Blender fond la direction d'un point au suivant : juste sur une courbe, faux sur un côté droit. Près d'un angle vif, on coupe donc le côté en petits bouts
    tan = net("GeometryNodeInputTangent").outputs[0]
    after = net("GeometryNodeOffsetPointInCurve", {"Offset": 1}).outputs["Point Index"]
    at_next = lambda v: net("GeometryNodeFieldAtIndex", {"Index": after, "Value": v}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
    here = net("GeometryNodeInputPosition").outputs[0]
    to = net.vec("NORMALIZE", net.vec("SUBTRACT", at_next(here), here))
    sharp = m("LESS_THAN", m("MINIMUM", net.vec("DOT_PRODUCT", to, tan), net.vec("DOT_PRODUCT", to, at_next(tan))), .985)
    line = net("GeometryNodeSubdivideCurve", {0: line, "Cuts": m("MULTIPLY", sharp, 64.0)}).outputs[0]
    one = lambda v, kind: net("GeometryNodeSampleIndex", {0: line, 1: v, 2: 0}, data_type=kind, domain="CURVE").outputs[0]
    long, ring = one(net("GeometryNodeSplineLength").outputs["Length"], "FLOAT"), one(net("GeometryNodeInputSplineCyclic").outputs[0], "BOOLEAN")
    first, last = m("MULTIPLY", I["Première marge"], 1 / PX), m("MULTIPLY", I["Dernière marge"], 1 / PX)
    span = m("SUBTRACT", m("ADD", long, last), first)
    at = _named(net, "ak_av", "FLOAT")
    lig, chars, words = (_named(net, n, "INT") for n in ("ak_l2", "ak_l0", "ak_l1"))
    ends = lambda v: net("GeometryNodeFieldMinAndMax", {0: v, 1: lig}, data_type="FLOAT", domain="INSTANCE").outputs
    left, right = ends(_named(net, "ak_g", "FLOAT"))["Min"], ends(_named(net, "ak_dr", "FLOAT"))["Max"]
    rank = m("ADD", chars, words)                       # une espace compte comme une lettre
    q = ends(rank)
    extra = m("DIVIDE", m("SUBTRACT", span, m("SUBTRACT", right, left)), m("MAXIMUM", m("SUBTRACT", q["Max"], q["Min"]), 1.0))
    spread = m("ADD", m("SUBTRACT", at, left), m("MULTIPLY", m("SUBTRACT", rank, q["Min"]), extra))
    plain = m("ADD", at, m("MULTIPLY", span, I["Ancrage"]))
    s = m("ADD", first, net("GeometryNodeSwitch", {0: I["Forcer"], 1: plain, 2: spread}, input_type="FLOAT").outputs[0])
    flip = m("SUBTRACT", 1.0, m("MULTIPLY", I["Inverser"], 2.0))           # à l'envers : même départ sur un tracé fermé, l'autre bout sur un tracé ouvert
    s = m("ADD", m("MULTIPLY", s, flip), m("MULTIPLY", I["Inverser"], long))
    held = m("MINIMUM", m("MAXIMUM", s, 0.0), long)
    turn = m("FLOORED_MODULO", s, m("MAXIMUM", long, 1e-5))
    over = net("GeometryNodeSwitch", {0: ring, 1: m("SUBTRACT", s, held), 2: 0.0}, input_type="FLOAT").outputs[0]
    k = net("GeometryNodeSampleCurve", {"Curves": line, "Length": net("GeometryNodeSwitch", {0: ring, 1: held, 2: turn}, input_type="FLOAT").outputs[0], "Curve Index": 0}, mode="LENGTH")
    way = net.vec("NORMALIZE", net.vec("MULTIPLY", k.outputs["Tangent"], (1, 1, 0)))
    goal = net.vec("ADD", k.outputs["Position"], net.vec("MULTIPLY", way, net.xyz(over, over, 0.0)))       # au-delà d'un tracé ouvert : tout droit
    x, y, _z = net("ShaderNodeSeparateXYZ", {0: way}).outputs
    ang = net("GeometryNodeSwitch", {0: I["Perpendiculaire"], 1: 0.0, 2: m("ARCTAN2", m("MULTIPLY", y, flip), m("MULTIPLY", x, flip))}, input_type="FLOAT").outputs[0]
    base = net.xyz(at, 0.0, 0.0)
    for name, v, kind in (("ak_ta", ang, "FLOAT"), ("ak_td", net.vec("SUBTRACT", goal, base), "FLOAT_VECTOR")):        # mesuré avant de bouger
        geo = _store(net, geo, name, v, kind)
    geo = net("GeometryNodeRotateInstances", {0: geo, "Rotation": net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, _named(net, "ak_ta", "FLOAT"))}).outputs[0], "Pivot Point": base, "Local Space": False}).outputs[0]
    return net("GeometryNodeTranslateInstances", {0: geo, "Translation": _named(net, "ak_td", "FLOAT_VECTOR"), "Local Space": False}).outputs[0]


def first(x):
    """(fermé, nombre de points) du premier tracé d'une forme, tel que Blender le découpe : un côté droit ne compte que pour un"""
    sp = x.data.splines[0]
    if len(x.data.splines) == 1 or sp.type != "BEZIER":
        return sp.use_cyclic_u, 10 ** 6
    P, n = sp.bezier_points, 0
    for i, p in enumerate(P):
        if i + 1 < len(P) or sp.use_cyclic_u:
            n += 1 if p.handle_right_type == P[(i + 1) % len(P)].handle_left_type == "VECTOR" else sp.resolution_u
        else:
            n += 1
    return sp.use_cyclic_u, n


def inward(x):
    """Un tracé fermé dessiné dans le sens contraire des aiguilles d'une montre : le texte y serait dedans, celui d'After se lit dehors"""
    sp = x.data.splines[0]
    if not sp.use_cyclic_u:
        return False
    P = [q for p in sp.bezier_points for q in (p.handle_left, p.co, p.handle_right)] if sp.type == "BEZIER" else [p.co for p in sp.points]
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, [*P[1:], P[0]])) > 0


def feed(I, x, back):
    """Ce que les nœuds ne savent pas lire de la forme. Vrai si quelque chose a changé"""
    new = {"Tracé": bare(x), "Calque": x, "Inverser": back != inward(x), **dict(zip(("Fermé", "Points"), first(x)))}
    diff = [k for k, v in new.items() if I[k].value != v]
    for k in diff:
        I[k].value = new[k]
    return bool(diff)


def pose(o, add):
    """Le modificateur du tracé, après les animateurs ; add vient de text_range.build"""
    from .fx_geo import drive
    i, x = spec(o)
    m, ids = add(NAME, text_range._tree("Tracé", ROAD, road))
    I = text_range.inputs(m)
    feed(I, x, o.get(fx.prop(i, "c_inverse"), 0) > .5)
    for k, n in (("c_debut", "Première marge"), ("c_fin", "Dernière marge")):
        drive(o, m, ids[n], fx.prop(i, k))
    for k, n in (("c_perp", "Perpendiculaire"), ("c_force", "Forcer")):
        I[n].value = o.get(fx.prop(i, k), SPEC[k][3]) > .5


def frame(o):
    """Le cadre du texte là où ses lettres sont posées ; Blender, lui, garde celui du texte droit"""
    import numpy as np
    from mathutils import Vector
    dg = bpy.context.view_layer.depsgraph
    e = o.evaluated_get(dg) if dg else o
    g = e.evaluated_geometry() if e.is_evaluated else None          # à garder : la surface disparaît avec lui
    me = g.mesh if g else None
    if me is None or not len(me.vertices):
        return None
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    a, b = v.reshape(-1, 3).min(0), v.reshape(-1, 3).max(0)
    return [Vector((float(x), float(y), float(z))) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])]


def tick(o):
    """La forme suivie a changé de données, ou elle a disparu"""
    q, m = spec(o), o.modifiers.get(NAME)
    if (q is None) != (m is None):
        fx.rebuild(o)
    elif q and m.node_group and feed(text_range.inputs(m), q[1], o.get(fx.prop(q[0], "c_inverse"), 0) > .5):
        o.update_tag()


# ---------------------------------------------------------------- choix du tracé
def attach(context, o, x):
    """Le texte prend ce tracé ; x None : il redevient droit"""
    q = mine(o)
    if x is None:
        if q:
            fx.drop(o, q[0])
            fx.save(o, [s for s in fx.stack(o) if s[0] != q[0]])
        return True
    if not fx.able(o, KIND, x):
        return False
    i = q[0] if q else fx.add(context, o, KIND)
    if i is None:
        return False
    fx.set_param(o, i, SPEC["c_trace"], x)
    o.update_tag()
    return True


_kept = []


def _shapes(self, context):
    global _kept
    o, s = context.object, context.scene
    L = [x for x in T().ordered_layers(context) if x.type == "CURVE" and x != o]
    L += [x for x in s.objects if x.type == "CURVE" and x not in L and x != o and x.get("ak_calque") and not x.get("ak_interne")]       # un masque caché de la timeline
    _kept = [("NONE", "Aucun", "Texte droit"), *((x.name, x.name, "") for x in L if fx.able(o, KIND, x))]
    return _kept


class AK_OT_text_path(bpy.types.Operator):
    "Poser ce texte sur une forme ou un masque de la composition. Le texte suit le tracé, même animé ; pour le déplacer, déplacer le tracé"
    bl_idname = "nemo_kit.text_path"
    bl_label = "Tracé du texte"
    bl_options = {"REGISTER", "UNDO"}
    bl_property = "to"
    to: EnumProperty(name="Tracé", items=_shapes)

    @classmethod
    def poll(cls, context):
        o = context.object
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT" and o is not None and o.type == "FONT" and bool(o.get("ak_calque"))

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    def execute(self, context):
        x = None if self.to == "NONE" else bpy.data.objects.get(self.to)
        L = [o for o in {context.object, *context.selected_objects} if o.type == "FONT" and o.get("ak_calque")]
        if not all([attach(context, o, x) for o in L]):
            self.report({"WARNING"}, "Ce texte ne peut pas suivre ce tracé")
            return {"CANCELLED"}
        T().redraw()
        return {"FINISHED"}


class AK_OT_text_path_set(bpy.types.Operator):
    "Options de tracé"
    bl_idname = "nemo_kit.text_path_set"
    bl_label = "Options de tracé"
    bl_options = {"REGISTER", "UNDO"}
    key: EnumProperty(items=[("c_inverse", "Inverser le tracé", "Le texte part dans l'autre sens et passe de l'autre côté : dedans pour un tracé fermé"), ("c_perp", "Perpendiculaire au tracé", "Chaque lettre tourne avec le tracé ; sinon elle reste droite"),
                             ("c_force", "Forcer l'alignement", "Étale les lettres d'une marge à l'autre")])

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["key"].enum_items[p.key].description

    def execute(self, context):
        o = context.object
        q = mine(o) if o else None
        if not q:
            return {"CANCELLED"}
        fx.set_param(o, q[0], SPEC[self.key], 0.0 if o.get(fx.prop(q[0], self.key), 0) > .5 else 1.0)
        return {"FINISHED"}


def draw(self, context):
    o, l, t = context.object, self.layout, T()
    if o is None or o.type != "FONT" or not o.select_get():
        c = l.column()
        c.enabled = False
        c.label(text="Sélectionner un calque texte")
        return
    q = mine(o)
    x = o.get(fx.prop(q[0], "c_trace")) if q else None
    r = l.row(align=True)
    s = r.split(factor=.38, align=True)
    s.label(text="Tracé")
    s.operator("nemo_kit.text_path", text=x.name if x else "Aucun", icon="CURVE_BEZCURVE", translate=False)
    if not q:
        return
    b = r.operator("nemo_kit.fx_edit", text="", icon="HIDE_OFF" if q[1] else "HIDE_ON", emboss=False)
    b.do, b.i = "TOGGLE", q[0]
    b = r.operator("nemo_kit.fx_edit", text="", icon="X", emboss=False)
    b.do, b.i = "REMOVE", q[0]
    c = l.column(align=True)
    c.active = q[1] and x is not None
    for k in SWITCHES:
        on = o.get(fx.prop(q[0], k), 0) > .5
        r = c.row(align=True)
        r.alignment = "LEFT"
        r.operator("nemo_kit.text_path_set", text=SPEC[k][1], icon="CHECKBOX_HLT" if on else "CHECKBOX_DEHLT", emboss=False).key = k
    c.separator()
    for k in ("c_debut", "c_fin"):
        text_range.slider(c, o, q[0], SPEC[k], t, kind=KIND)
    if x is not None:
        l.label(text="Pour déplacer le texte, déplacer son tracé", icon="INFO")
    if x is not None and len(x.data.splines) > 1:
        l.label(text="Seul le premier tracé de cette forme sert", icon="INFO")


class AK_PT_text_path(text_range._Text):
    bl_label = "Options de tracé"
    bl_order = 22
    draw = draw


classes = (AK_OT_text_path, AK_OT_text_path_set, *text_range._both(AK_PT_text_path))


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
