"""Animateurs de texte à la manière d'After et de Nemo : un sélecteur donne à chaque lettre, mot ou ligne un poids de 0 à 1,
et les propriétés de l'animateur s'appliquent selon ce poids. Le texte reste le calque d'origine : on peut le retaper sans rien casser.
Chaque animateur est un effet « texte » de la pile du calque : ses réglages ont donc leurs lignes et leurs clés dans la timeline."""
import json
import bpy
from bpy.props import EnumProperty, IntProperty
from . import fx
from .langue import fr
from .net import Net
from .units import T, in_comp

KIND = "texte"
V = "2"
A, COL, PIV = "ak_lettre", "ak_lcoul", "ak_piv"          # sur chaque lettre : opacité, couleur (déjà multipliée par sa part), pivot
BY = ("Lettres", "Mots", "Lignes")
SHAPES = ("Carré", "Rampe montante", "Rampe descendante", "Triangle", "Rond", "Lisse")
RANGE = ("t_debut", "t_fin", "t_decalage", "t_quantite", "t_haut", "t_bas")
WIG = ("t_vitesse", "t_correl")
PROPS = ("t_x", "t_y", "t_ech", "t_rot", "t_opacite", "t_approche", "t_couleur")
SPEC = {q[0]: q for q in fx.FX[KIND][3]}


# ---------------------------------------------------------------- réglages d'un animateur
def get(o, i, name, default=0):
    return o.get(f"fx{i}_{name}", default)


def used(o, i):
    try:
        return [p for p in PROPS if p in json.loads(get(o, i, "use", "[]"))]
    except (TypeError, ValueError):
        return []


def shown(o, i):
    """Réglages à montrer : le sélecteur, puis les propriétés qu'on a ajoutées"""
    return [SPEC[k] for k in RANGE + (WIG if get(o, i, "sel") else ()) + tuple(used(o, i))]


def animators(o):
    return [s for s in fx.stack(o) if s[1] == KIND]


def active(o):
    from .text_path import spec
    return o.type == "FONT" and (any(s[2] for s in animators(o)) or spec(o) is not None)


def start(o, i):
    """Réglages de départ, à la création par fx.add"""
    for k, v in (("by", 0), ("shape", 0), ("sel", 0), ("rand", 0), ("seed", 1), ("use", "[]")):
        o[f"fx{i}_{k}"] = v


# ---------------------------------------------------------------- nœuds
def _tree(name, sockets, body):
    full = f"Nemo Kit – {name} t{V}"
    g = bpy.data.node_groups.get(full)
    if g:
        return g
    g = bpy.data.node_groups.new(full, "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Géométrie", in_out="INPUT", socket_type="NodeSocketGeometry")
    for n, t in sockets:
        g.interface.new_socket(n, in_out="INPUT", socket_type="NodeSocket" + t)
    g.interface.new_socket("Géométrie", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    net = Net(g)
    gi = net("NodeGroupInput")
    net("NodeGroupOutput", {0: body(net, gi.outputs[0], {s.name: s for s in gi.outputs if s.name and s.name != "Géométrie"})})
    return g


def _store(net, geo, name, v, kind):
    return net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": name, "Value": v}, data_type=kind, domain="INSTANCE").outputs[0]


def _named(net, name, kind):
    return net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type=kind).outputs["Attribute"]


TEXT = [("Texte", "String"), ("Police", "Font"), ("Taille", "Float"), ("Aligner X", "Menu"), ("Aligner Y", "Menu"), ("Approche", "Float"), ("Mots", "Float"), ("Interligne", "Float"),
        ("Cadre L", "Float"), ("Cadre H", "Float"), ("Décalage X", "Float"), ("Décalage Y", "Float")]


def _source(net, _geo, I):
    s = net("GeometryNodeStringToCurves", {a: I[b] for a, b in (("String", "Texte"), ("Font", "Police"), ("Size", "Taille"), ("Align X", "Aligner X"), ("Align Y", "Aligner Y"), ("Character Spacing", "Approche"),
                                                                ("Word Spacing", "Mots"), ("Line Spacing", "Interligne"), ("Text Box Width", "Cadre L"), ("Text Box Height", "Cadre H"))})
    s.inputs["Pivot Point"].default_value = "Midpoint"
    g, o = s.outputs[0], s.outputs
    move = net.xyz(I["Décalage X"], I["Décalage Y"])
    for name, v, kind in (("ak_l0", net("GeometryNodeInputIndex").outputs[0], "INT"), ("ak_l1", o["Word"], "INT"), ("ak_l2", o["Line"], "INT"), (PIV, net.vec("ADD", net.vec("ADD", o["Pivot Point"], net("GeometryNodeInputPosition").outputs[0]), move), "FLOAT_VECTOR"),
                          (A, 1.0, "FLOAT"), (COL, (0, 0, 0, 0), "FLOAT_COLOR")):
        g = _store(net, g, name, v, kind)
    return net("GeometryNodeTranslateInstances", {0: g, "Translation": move, "Local Space": False}).outputs[0]


def _finish(net, geo, I):
    """Les lettres se remplissent une par une, puis redeviennent une seule surface : les autres effets du calque travaillent dessus"""
    f = net("GeometryNodeFillCurve", {0: geo}).outputs[0]
    f = net("GeometryNodeSetMaterial", {"Geometry": f, "Material": I["Matière"]}).outputs[0]
    return net("GeometryNodeRealizeInstances", {0: f}).outputs[0]


ANIM = [(fr(SPEC[k][1]), "Color" if SPEC[k][2] == fx.C else "Float") for k in RANGE + WIG + PROPS] + [("Selon", "Int"), ("Forme", "Int"), ("Trembler", "Bool"), ("Mélanger", "Bool"), ("Graine", "Int"), ("Colorer", "Bool"), ("Ancrage", "Float")]


def _along(net, geo, I):
    """Un animateur de texte posé sur un tracé : il note en plus de combien l'approche pousse chaque lettre"""
    return _animator(net, geo, I, True)


def _animator(net, geo, I, along=False):
    m, clamp = net.math, lambda v: net("ShaderNodeClamp", {0: v}).outputs[0]
    P = lambda k: m("MULTIPLY", I[fr(SPEC[k][1])], .01)
    pick = lambda i, vals, kind: _switch(net, i, vals, kind)
    lig = _named(net, "ak_l2", "INT")
    unit = pick(I["Selon"], [_named(net, "ak_l0", "INT"), _named(net, "ak_l1", "INT"), lig], "INT")
    count = m("ADD", net("GeometryNodeFieldMinAndMax", {0: unit}, data_type="INT", domain="INSTANCE").outputs["Max"], 1.0)
    luck = net("FunctionNodeRandomValue", {"ID": unit, "Seed": I["Graine"]}, data_type="FLOAT")
    at = net("GeometryNodeSwitch", {0: I["Mélanger"], 1: unit, 2: m("MULTIPLY", _out(luck), m("SUBTRACT", count, 1.0))}, input_type="FLOAT").outputs[0]
    # la plage, en nombre de lettres (formules de Lottie, reprises de Nemo)
    a, b = (m("MULTIPLY", m("ADD", P(k), P("t_decalage")), count) for k in ("t_debut", "t_fin"))
    lo, hi = m("MINIMUM", a, b), m("MAXIMUM", a, b)
    x = clamp(m("DIVIDE", m("SUBTRACT", m("ADD", at, .5), lo), m("MAXIMUM", m("SUBTRACT", hi, lo), 1e-4)))
    two = m("SUBTRACT", m("MULTIPLY", x, 2.0), 1.0)
    square = clamp(m("SUBTRACT", m("MINIMUM", m("ADD", at, 1.0), hi), m("MAXIMUM", at, lo)))
    w = pick(I["Forme"], [square, x, m("SUBTRACT", 1.0, x), m("SUBTRACT", 1.0, m("ABSOLUTE", two)), m("SQRT", m("MAXIMUM", m("SUBTRACT", 1.0, m("MULTIPLY", two, two)), 0.0)),
                          m("MULTIPLY", m("ADD", 1.0, m("COSINE", m("MULTIPLY", two, 3.14159265))), .5)], "FLOAT")
    # lissages : la pente à chaque bout de la courbe, 1 au repos, 0 à 100 %
    d0, d1 = m("SUBTRACT", 1.0, P("t_bas")), m("SUBTRACT", 1.0, P("t_haut"))
    w2, w3 = m("MULTIPLY", w, w), m("MULTIPLY", m("MULTIPLY", w, w), w)
    w = m("ADD", m("ADD", m("MULTIPLY", d0, m("ADD", m("SUBTRACT", w3, m("MULTIPLY", w2, 2.0)), w)), m("MULTIPLY", d1, m("SUBTRACT", w3, w2))), m("SUBTRACT", m("MULTIPLY", w2, 3.0), m("MULTIPLY", w3, 2.0)))
    t = m("MULTIPLY", net("GeometryNodeInputSceneTime").outputs["Seconds"], I[fr(SPEC["t_vitesse"][1])])
    n = net("ShaderNodeTexNoise", {"Vector": net.xyz(m("MULTIPLY", unit, m("MULTIPLY", m("SUBTRACT", 1.0, P("t_correl")), 1.37)), m("MULTIPLY", I["Graine"], 7.31), .5), "W": t, "Scale": 1.0, "Detail": 0.0}, noise_dimensions="4D").outputs[0]
    shake = m("MINIMUM", m("MAXIMUM", m("MULTIPLY", m("SUBTRACT", n, .5), 3.2), -1.0), 1.0)
    w = net("GeometryNodeSwitch", {0: I["Trembler"], 1: w, 2: m("MULTIPLY", w, shake)}, input_type="FLOAT").outputs[0]
    w = m("MULTIPLY", w, P("t_quantite"))
    # un mot ou une ligne tourne et grandit autour de son propre milieu
    piv = _named(net, PIV, "FLOAT_VECTOR")
    mid = net("GeometryNodeFieldAverage", {0: piv, 1: unit}, data_type="FLOAT_VECTOR", domain="INSTANCE").outputs["Mean"]
    c = net("GeometryNodeSwitch", {0: net("FunctionNodeCompare", {0: I["Selon"], 1: 0}, data_type="INT", operation="GREATER_THAN").outputs[0], 1: piv, 2: mid}, input_type="VECTOR").outputs[0]
    s = m("ADD", 1.0, m("MULTIPLY", m("SUBTRACT", P("t_ech"), 1.0), w))
    ang = m("MULTIPLY", m("RADIANS", I[fr(SPEC["t_rot"][1])]), m("MULTIPLY", w, -1.0))
    # approche : chaque lettre pousse les suivantes de sa ligne, selon l'alignement du texte
    push = m("MULTIPLY", P("t_approche"), w)
    before = net("GeometryNodeAccumulateField", {"Value": push, "Group ID": lig}, data_type="FLOAT", domain="INSTANCE").outputs["Trailing"]
    whole = net("GeometryNodeFieldMinAndMax", {0: before, 1: lig}, data_type="FLOAT", domain="INSTANCE").outputs
    whole = m("ADD", whole["Max"], whole["Min"])
    track = m("SUBTRACT", before, m("MULTIPLY", whole, I["Ancrage"]))
    d = net.xyz(m("ADD", m("MULTIPLY", P("t_x"), w), track), m("MULTIPLY", P("t_y"), m("MULTIPLY", w, -1.0)))
    # tout est mesuré avant de bouger : les champs se rangent d'abord sur les lettres
    if along:
        geo = _store(net, geo, "ak_av", m("ADD", _named(net, "ak_av", "FLOAT"), track), "FLOAT")
    for name, v, kind in (("ak_w", w, "FLOAT"), ("ak_s", s, "FLOAT"), ("ak_a", ang, "FLOAT"), ("ak_c", c, "FLOAT_VECTOR"), ("ak_d", d, "FLOAT_VECTOR")):
        geo = _store(net, geo, name, v, kind)
    w, s, ang, c, d = (_named(net, n, k) for n, k in (("ak_w", "FLOAT"), ("ak_s", "FLOAT"), ("ak_a", "FLOAT"), ("ak_c", "FLOAT_VECTOR"), ("ak_d", "FLOAT_VECTOR")))
    geo = net("GeometryNodeScaleInstances", {0: geo, "Scale": net.xyz(s, s, 1.0), "Center": c, "Local Space": False}).outputs[0]
    geo = net("GeometryNodeRotateInstances", {0: geo, "Rotation": net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, ang)}).outputs[0], "Pivot Point": c, "Local Space": False}).outputs[0]
    geo = net("GeometryNodeTranslateInstances", {0: geo, "Translation": d, "Local Space": False}).outputs[0]
    arm = net("ShaderNodeVectorMath", {0: net.vec("SUBTRACT", piv, c)}, operation="SCALE")
    net.put(arm.inputs["Scale"], s)
    arm = net("ShaderNodeVectorRotate", {"Vector": arm.outputs[0], "Angle": ang}, rotation_type="Z_AXIS").outputs[0]
    geo = _store(net, geo, PIV, net.vec("ADD", net.vec("ADD", c, arm), d), "FLOAT_VECTOR")
    dim = clamp(m("ADD", 1.0, m("MULTIPLY", m("SUBTRACT", P("t_opacite"), 1.0), w)))
    geo = _store(net, geo, A, m("MULTIPLY", _named(net, A, "FLOAT"), dim), "FLOAT")
    k = net("GeometryNodeSwitch", {0: I["Colorer"], 1: 0.0, 2: clamp(w)}, input_type="FLOAT").outputs[0]
    old, new = net("FunctionNodeSeparateColor", {0: _named(net, COL, "FLOAT_COLOR")}).outputs, net("FunctionNodeSeparateColor", {0: I["Couleur"]}).outputs
    mix = lambda u, v: m("ADD", m("MULTIPLY", u, m("SUBTRACT", 1.0, k)), m("MULTIPLY", v, k))
    return _store(net, geo, COL, net("FunctionNodeCombineColor", {0: mix(old[0], new[0]), 1: mix(old[1], new[1]), 2: mix(old[2], new[2]), 3: mix(old[3], 1.0)}).outputs[0], "FLOAT_COLOR")


def _out(node):
    return next(s for s in node.outputs if s.enabled)


def _switch(net, i, vals, kind):
    n = net("GeometryNodeIndexSwitch", data_type=kind)
    while len(n.index_switch_items) < len(vals):
        n.index_switch_items.new()
    for s, v in zip([n.inputs[0], *[q for q in n.inputs if q.name.isdigit()]], [i, *vals]):
        net.put(s, v)
    return n.outputs[0]


# ---------------------------------------------------------------- pose sur le calque
FIRST, LAST = "AK Texte", "AK Lettres"
ALIGN = {"LEFT": "Left", "CENTER": "Center", "RIGHT": "Right", "JUSTIFY": "Justify", "FLUSH": "Flush"}
ALIGN_Y = {"TOP_BASELINE": "Top Baseline", "TOP": "Top", "CENTER": "Middle", "BOTTOM_BASELINE": "Bottom Baseline", "BOTTOM": "Bottom"}


def inputs(m):
    return {it.name: getattr(m.properties.inputs, it.identifier) for it in m.node_group.interface.items_tree if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name != "Géométrie"}


def facts(o):
    """Ce que le calque texte dit de lui-même, et que ses lettres reprennent"""
    d = o.data
    b = d.text_boxes[0] if len(d.text_boxes) else None
    from .text_path import spec
    if spec(o):                                         # sur un tracé : une seule ligne de base, jamais de cadre
        return {"Texte": d.body, "Police": d.font, "Taille": d.size, "Aligner X": {"CENTER": "Center", "RIGHT": "Right"}.get(d.align_x, "Left"), "Aligner Y": "Top Baseline", "Approche": d.space_character, "Mots": d.space_word,
                "Interligne": d.space_line, "Cadre L": 0.0, "Cadre H": 0.0, "Décalage X": 0.0, "Décalage Y": 0.0}
    return {"Texte": d.body, "Police": d.font, "Taille": d.size, "Aligner X": ALIGN.get(d.align_x, "Left"), "Aligner Y": ALIGN_Y.get(d.align_y, "Top Baseline"), "Approche": d.space_character, "Mots": d.space_word, "Interligne": d.space_line,
            "Cadre L": b.width if b else 0.0, "Cadre H": b.height if b else 0.0, "Décalage X": d.offset_x + (b.x if b else 0), "Décalage Y": d.offset_y + (b.y if b else 0)}


def follow(o):
    """Le texte a été retapé, agrandi, aligné autrement : les lettres suivent"""
    m = o.modifiers.get(FIRST)
    if not m or not m.node_group:
        return
    I, moved = inputs(m), False
    for k, v in facts(o).items():
        old = I[k].value
        if (abs(old - v) > 1e-6) if isinstance(v, float) else old != v:
            I[k].value = v
            moved = True
    side = {"CENTER": .5, "RIGHT": 1.0}.get(o.data.align_x, 0.0)
    for m in o.modifiers:
        if m.name.startswith(("AK Animateur ", "AK Tracé")) and m.node_group:
            q = inputs(m)["Ancrage"]
            if abs(q.value - side) > 1e-6:
                q.value, moved = side, True
    if moved:
        o.update_tag()


def build(o, mat):
    """Pose les modificateurs du texte ; appelé par fx_geo, avant les autres effets → vrai si le texte est animé"""
    if not active(o):
        return False
    from . import text_path
    from .fx_build import drive
    road = text_path.spec(o)

    def add(name, g):
        m = o.modifiers.new(name, "NODES")
        m.node_group, m.show_in_editmode = g, False
        return m, {it.name: it.identifier for it in g.interface.items_tree if it.item_type == "SOCKET" and it.in_out == "INPUT"}
    add(FIRST, _tree("Texte sur tracé", TEXT, text_path.source) if road else _tree("Texte", TEXT, _source))
    for i, _k, on in animators(o):
        if not on:
            continue
        m, ids = add(f"AK Animateur {i}", _tree("Animateur sur tracé", ANIM, _along) if road else _tree("Animateur", ANIM, _animator))
        I, use = inputs(m), used(o, i)
        for k in RANGE + WIG + PROPS:
            q = SPEC[k]
            if k in PROPS and k not in use:             # propriété absente : sa valeur neutre
                if q[2] != fx.C:
                    I[fr(q[1])].value = float(q[3])
            elif q[2] == fx.C:
                for c in range(4):
                    drive(o, m, ids[fr(q[1])], fx.prop(i, k), c)
            else:
                drive(o, m, ids[fr(q[1])], fx.prop(i, k))
        for n, v in (("Selon", int(get(o, i, "by"))), ("Forme", int(get(o, i, "shape"))), ("Trembler", bool(get(o, i, "sel"))), ("Mélanger", bool(get(o, i, "rand"))), ("Graine", int(get(o, i, "seed", 1))), ("Colorer", "t_couleur" in use)):
            I[n].value = v
    if road:
        text_path.pose(o, add)
    m, _ids = add(LAST, _tree("Lettres", [("Matière", "Material")], _finish))
    inputs(m)["Matière"].value = mat
    follow(o)
    return True


@bpy.app.handlers.persistent
def _tick(scene, *_a):
    from . import text_path
    for o in scene.objects:
        if o.type == "FONT" and (FIRST in o.modifiers or text_path.mine(o)):
            text_path.tick(o)
            follow(o)


# ---------------------------------------------------------------- animations prêtes à l'emploi
# nom, forme, propriétés, part du texte en mouvement (%), mélangé, [apparition seulement ?]
SOFT = 1
PRESETS = {
    "UP": ("Monte", SOFT, {"t_y": 90, "t_opacite": 0}, 45, 0), "FADE": ("Fondu", SOFT, {"t_opacite": 0}, 60, 0), "POP": ("Grossit", SOFT, {"t_ech": 0}, 40, 0),
    "TURN": ("Pivote", SOFT, {"t_y": 60, "t_rot": 35, "t_opacite": 0}, 45, 0), "SLIDE": ("Glisse", SOFT, {"t_x": -140, "t_opacite": 0}, 50, 0), "DROP": ("Tombe", SOFT, {"t_y": -160, "t_opacite": 0}, 40, 0),
    "TRACK": ("Se resserre", SOFT, {"t_approche": 60, "t_opacite": 0}, 100, 0), "TYPE": ("Machine à écrire", 0, {"t_opacite": 0}, 0, 0), "MIX": ("En désordre", SOFT, {"t_opacite": 0, "t_y": 40}, 35, 1),
    "WAVE": ("Vague", 3, {"t_y": -50}, 45, 0), "LIGHT": ("Couleur qui passe", 3, {"t_couleur": (1, .35, .05, 1)}, 45, 0), "SHAKE": ("Tremble", 0, {"t_x": 8, "t_y": 14, "t_rot": 6}, 0, 0)}


def set_use(o, i, keys):
    o[f"fx{i}_use"] = json.dumps([k for k in PROPS if k in keys])


def _keys(o, i, key, pts, soft):
    p = fx.path(i, key)
    for f, v in pts:
        o[fx.prop(i, key)] = float(v)
        o.keyframe_insert(p, frame=f)
    for fc in T().curves_for(o, p):
        ks = fc.keyframe_points
        for k in ks:
            k.interpolation = "BEZIER" if soft else "LINEAR"
        if soft and len(ks) == 2:                       # part franchement, se pose longuement
            (x0, y0), (x1, y1) = ks[0].co, ks[1].co
            for k in ks:
                k.handle_left_type = k.handle_right_type = "FREE"
            ks[0].handle_right, ks[0].handle_left = (x0 + (x1 - x0) * .25, y0 + (y1 - y0) * .3), (x0 - 1, y0)
            ks[1].handle_left, ks[1].handle_right = (x1 - (x1 - x0) * .55, y1), (x1 + 1, y1)
        fc.update()


def units_of(o, by):
    s = o.data.body
    return max(1, len(s) if by == 0 else len(s.split()) if by == 1 else len(s.splitlines()))


def animate(context, o, style, by=0, out=False):
    """Pose un animateur avec ses clés de Décalage (ou de Début), à partir de la tête de lecture"""
    scene, t = context.scene, T()
    name, shape, props, part, rand = PRESETS[style]
    i = fx.add(context, o, KIND)
    if i is None:
        return None
    o[f"fx{i}_by"], o[f"fx{i}_rand"] = by, rand
    set_use(o, i, props)
    for k, v in props.items():
        fx.set_param(o, i, SPEC[k], v)
    n, fps = units_of(o, by), scene.render.fps / (scene.render.fps_base or 1)
    f = scene.frame_current
    if style == "SHAKE":
        o[f"fx{i}_sel"], o[f"fx{i}_shape"], keyed = 1, 0, []
    elif style == "TYPE":
        d = max(2, round(n * fps / 14))                 # quatorze lettres par seconde
        o[f"fx{i}_shape"], keyed = 0, ["t_fin" if out else "t_debut"]
        _keys(o, i, keyed[0], [(f, 0), (f + d, 100)], False)
    else:
        o[f"fx{i}_shape"], keyed = 2 if out and shape == SOFT else shape, ["t_decalage"]
        fx.set_param(o, i, SPEC["t_fin"], part)
        if shape == SOFT:
            fx.set_param(o, i, SPEC["t_bas"], 100)
            fx.set_param(o, i, SPEC["t_haut"], 20)
        else:
            fx.set_param(o, i, SPEC["t_haut"], 60)
            fx.set_param(o, i, SPEC["t_bas"], 60)
        d = round((min(1.8, .7 + .035 * n) if n > 1 else .6) * fps)
        _keys(o, i, "t_decalage", [(f, -part), (f + d, 100)], shape == SOFT and not out)
    fx.save(o, fx.stack(o))
    if t:
        t.show(o, {fx.path(i, k) for k in keyed or ["t_quantite"]} | set(t.shown(o)))
        t.redraw()
    scene.frame_set(f)
    return i


class AK_OT_animate_text(bpy.types.Operator):
    "Texte animé lettre par lettre, mot par mot ou ligne par ligne. Reprend les calques texte sélectionnés, ou en crée un"
    bl_idname = "nemo_kit.animate_text"
    bl_label = "Texte animé"
    bl_options = {"REGISTER", "UNDO"}
    style: EnumProperty(name="Style", items=[(k, v[0], "") for k, v in PRESETS.items()])
    by: EnumProperty(name="Selon", items=[("AUTO", "Comme dans le panneau", ""), ("0", BY[0], ""), ("1", BY[1], ""), ("2", BY[2], "")], options={"SKIP_SAVE"})
    out: EnumProperty(name="Sens", items=[("AUTO", "Comme dans le panneau", ""), ("IN", "Apparition", ""), ("OUT", "Disparition", "")], options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return f"{PRESETS[p.style][0]} : pose un animateur et ses clés à partir de la tête de lecture"

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and in_comp(context.scene)

    def execute(self, context):
        wm, objs = context.window_manager, [o for o in context.selected_objects if o.type == "FONT" and o.get("ak_calque") and not o.hide_select]
        if not objs:
            bpy.ops.nemo_kit.add_layer(kind="TEXT")
            objs = [context.object]
        by, out = int(wm.ak_txt_by if self.by == "AUTO" else self.by), (wm.ak_txt_out if self.out == "AUTO" else self.out) == "OUT"
        for o in objs:
            if animate(context, o, self.style, by, out) is None:
                self.report({"WARNING"}, f"{o.name} a déjà {fx.SLOTS} effets")
        show(context)
        return {"FINISHED"}


class AK_OT_animator(bpy.types.Operator):
    "Animateur de texte"
    bl_idname = "nemo_kit.animator"
    bl_label = "Animateur de texte"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("NEW", "Ajouter un animateur", ""), ("PROP", "Ajouter cette propriété", ""), ("UNPROP", "Enlever cette propriété", ""), ("BY", "Selon", ""), ("SHAPE", "Forme du sélecteur", ""),
                            ("SEL", "Plage ou tremblement", ""), ("RAND", "Ordre mélangé", "Prendre les lettres dans le désordre"), ("SEED", "Autre tirage", "Mélanger autrement")])
    i: IntProperty()
    key: bpy.props.StringProperty()
    n: IntProperty()

    @classmethod
    def description(cls, context, p):
        q = p.bl_rna.properties["do"].enum_items[p.do]
        return q.description or (f"{SPEC[p.key][1]} : {q.name.lower()}" if p.key in SPEC else q.name)

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.object.type == "FONT" and bool(context.object.get("ak_calque"))

    def execute(self, context):
        o, i, t = context.object, self.i, T()
        if self.do == "NEW":
            i = fx.add(context, o, KIND)
            if i is None:
                self.report({"WARNING"}, f"{o.name} a déjà {fx.SLOTS} effets")
                return {"CANCELLED"}
            set_use(o, i, [self.key] if self.key else [])
            show(context)
        elif not any(s[0] == i for s in animators(o)):
            return {"CANCELLED"}
        elif self.do == "PROP":
            set_use(o, i, used(o, i) + [self.key])
        elif self.do == "UNPROP":
            from .courbes import _drop
            if o.animation_data and o.animation_data.action:
                _drop(o, fx.path(i, self.key))
            set_use(o, i, [k for k in used(o, i) if k != self.key])
        elif self.do == "SEED":
            o[f"fx{i}_seed"] = int(get(o, i, "seed", 1)) + 1
        else:
            k = {"BY": "by", "SHAPE": "shape", "SEL": "sel", "RAND": "rand"}[self.do]
            o[f"fx{i}_{k}"] = self.n
        fx.save(o, fx.stack(o))
        if t:
            if self.do in ("NEW", "PROP") and self.key:
                t.show(o, set(t.shown(o)) | {fx.path(i, self.key)})
            t.redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- panneau
def show(context):
    from . import panes
    panes.show(context, "Texte", "R")


def _menus():
    """Forme et propriétés à ajouter : un menu par emplacement d'effet, puisque un menu ne sait pas d'où on l'ouvre"""
    def pair(i):
        def forms(self, context):
            for n, name in enumerate(SHAPES):
                b = self.layout.operator("nemo_kit.animator", text=name)
                b.do, b.i, b.n = "SHAPE", i, n

        def props(self, context):
            for k in PROPS:
                if context.object and k not in used(context.object, i):
                    b = self.layout.operator("nemo_kit.animator", text=SPEC[k][1])
                    b.do, b.i, b.key = "PROP", i, k
        return [type(f"AK_MT_txt_{w}{i}", (bpy.types.Menu,), {"bl_idname": f"AK_MT_txt_{w}{i}", "bl_label": label, "draw": f}) for w, label, f in (("shape", "Forme", forms), ("prop", "Propriété", props))]
    return [m for i in range(1, fx.SLOTS + 1) for m in pair(i)]


def slider(c, o, i, q, t, gone=False, kind=KIND):
    p, j = fx.path(i, q[0]), [x[0] for x in fx.FX[kind][3]].index(q[0])
    r = c.row(align=True)
    on = bool(t and t.curves_for(o, p))
    r.operator("nemo_kit.stopwatch", text="", icon="PREVIEW_RANGE", emboss=on, depress=on).path = p
    s = r.split(factor=.5, align=True)
    s.label(text=q[1])
    s.prop(o, f"ak_{'c' if q[2] == fx.C else 'f'}{i}_{j}", text="")
    if gone:
        b = r.operator("nemo_kit.animator", text="", icon="X", emboss=False)
        b.do, b.i, b.key = "UNPROP", i, q[0]


def choice(l, i, do, names, now):
    r = l.row(align=True)
    for n, name in enumerate(names):
        b = r.operator("nemo_kit.animator", text=name, depress=n == now)
        b.do, b.i, b.n = do, i, n


class _Text:
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Texte"

    @classmethod
    def poll(cls, context):
        from . import docking
        return (context.area.type == "VIEW_3D" or docking.here(cls, context)) and in_comp(context.scene)


class AK_PT_text_presets(_Text):
    bl_label = "Animer un texte"
    bl_order = 20

    def draw_header_preset(self, context):
        from . import floating
        if context.area.type == "NLA_EDITOR":
            floating.button(self.layout, context, "R")

    def draw(self, context):
        l, wm = self.layout, context.window_manager
        l.row(align=True).prop(wm, "ak_txt_out", expand=True)
        l.row(align=True).prop(wm, "ak_txt_by", expand=True)
        g = l.grid_flow(columns=2, even_columns=True, align=True)
        for k, v in PRESETS.items():
            g.operator("nemo_kit.animate_text", text=v[0]).style = k


class AK_PT_animators(_Text):
    bl_label = "Animateurs"
    bl_order = 21

    def draw(self, context):
        o, l, t = context.object, self.layout, T()
        if o is None or o.type != "FONT" or not o.select_get():
            c = l.column(align=True)
            c.enabled = False
            c.label(text="Sélectionner un calque texte")
            c.label(text="pour voir ses animateurs.")
            return
        l.label(text=o.name, icon="FONT_DATA")
        for n, (i, _kind, on) in enumerate(animators(o)):
            box = l.box().column(align=True)
            r = box.row(align=True)
            b = r.operator("nemo_kit.fx_edit", text="", icon="HIDE_OFF" if on else "HIDE_ON", emboss=False)
            b.do, b.i = "TOGGLE", i
            r.label(text=f"Animateur {n + 1}")
            b = r.operator("nemo_kit.fx_edit", text="", icon="X", emboss=False)
            b.do, b.i = "REMOVE", i
            c = box.column(align=True)
            c.active = on
            choice(c, i, "BY", BY, get(o, i, "by"))
            choice(c, i, "SEL", ("Plage", "Tremblement"), get(o, i, "sel"))
            r = c.row(align=True)
            s = r.split(factor=.38, align=True)
            s.label(text="Forme")
            s.menu(f"AK_MT_txt_shape{i}", text=SHAPES[int(get(o, i, "shape"))])
            b = r.operator("nemo_kit.animator", text="", icon="SORTSIZE" if not get(o, i, "rand") else "MOD_NOISE", depress=bool(get(o, i, "rand")))
            b.do, b.i, b.n = "RAND", i, 0 if get(o, i, "rand") else 1
            if get(o, i, "rand") or get(o, i, "sel"):
                b = r.operator("nemo_kit.animator", text="", icon="FILE_REFRESH")
                b.do, b.i = "SEED", i
            for q in shown(o, i):
                if q[0] not in PROPS:
                    slider(c, o, i, q, t)
            c.separator()
            for k in used(o, i):
                slider(c, o, i, SPEC[k], t, True)
            if len(used(o, i)) < len(PROPS):
                c.menu(f"AK_MT_txt_prop{i}", text="Ajouter une propriété", icon="ADD")
        b = l.operator("nemo_kit.animator", text="Ajouter un animateur", icon="ADD")
        b.do, b.key = "NEW", "t_y"


def _both(c):
    """Colonne de droite, et volet N des vues 3D"""
    return [type(c.__name__ + end, (c, bpy.types.Panel), {"bl_label": c.bl_label, "bl_idname": c.__name__ + end, **more}) for end, more in (("", {}), ("_3d", {"bl_space_type": "VIEW_3D", "bl_category": "Texte"}))]


classes = (AK_OT_animate_text, AK_OT_animator, *_menus(), *_both(AK_PT_text_presets), *_both(AK_PT_animators))
HOOKS = ("depsgraph_update_post", "frame_change_post")


def register():
    W = bpy.types.WindowManager
    W.ak_txt_by = EnumProperty(name="Selon", items=[(str(n), v, "") for n, v in enumerate(BY)])
    W.ak_txt_out = EnumProperty(name="Sens", items=[("IN", "Apparition", "Le texte arrive à partir de la tête de lecture"), ("OUT", "Disparition", "Le texte s'en va à partir de la tête de lecture")])
    for c in classes:
        bpy.utils.register_class(c)
    for h in HOOKS:
        getattr(bpy.app.handlers, h).append(_tick)


def unregister():
    for h in HOOKS:
        if _tick in getattr(bpy.app.handlers, h):
            getattr(bpy.app.handlers, h).remove(_tick)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.ak_txt_by, bpy.types.WindowManager.ak_txt_out
