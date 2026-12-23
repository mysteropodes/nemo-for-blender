"""Animateurs de texte à la manière d'After et de Nemo : un sélecteur donne à chaque lettre, mot ou ligne un poids de 0 à 1,
et les propriétés de l'animateur s'appliquent selon ce poids. Le texte reste le calque d'origine : on peut le retaper sans rien casser.
Chaque animateur est un effet « texte » de la pile du calque : ses réglages ont donc leurs lignes et leurs clés dans la timeline."""
import json
import bpy
from bpy.props import EnumProperty
from . import fx
from .langue import fr
from .net import Net
from .units import T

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


def _cut(net, geo, I):
    """Un texte dans un cadre : ce qui en dépasse ne se voit pas"""
    return _source(net, geo, I, True)


def _source(net, _geo, I, cut=False):
    s = net("GeometryNodeStringToCurves", {a: I[b] for a, b in (("String", "Texte"), ("Font", "Police"), ("Size", "Taille"), ("Align X", "Aligner X"), ("Align Y", "Aligner Y"), ("Character Spacing", "Approche"),
                                                                ("Word Spacing", "Mots"), ("Line Spacing", "Interligne"), ("Text Box Width", "Cadre L"), ("Text Box Height", "Cadre H"))})
    s.inputs["Pivot Point"].default_value = "Midpoint"
    if cut and "Overflow" in s.inputs:                  # un menu ou un réglage du nœud, selon la version de Blender
        s.inputs["Overflow"].default_value = "Truncate"
    elif cut:
        s.overflow = "TRUNCATE"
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
    add(FIRST, _tree("Texte sur tracé", TEXT, text_path.source) if road else _tree("Texte coupé", TEXT, _cut) if o.data.overflow == "TRUNCATE" else _tree("Texte", TEXT, _source))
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


HOOKS = ("depsgraph_update_post", "frame_change_post")


def register():
    W = bpy.types.WindowManager
    W.ak_txt_by = EnumProperty(name="Selon", items=[(str(n), v, "") for n, v in enumerate(BY)])
    W.ak_txt_out = EnumProperty(name="Sens", items=[("IN", "Apparition", "Le texte arrive à partir de la tête de lecture"), ("OUT", "Disparition", "Le texte s'en va à partir de la tête de lecture")])
    for h in HOOKS:
        getattr(bpy.app.handlers, h).append(_tick)


def unregister():
    for h in HOOKS:
        if _tick in getattr(bpy.app.handlers, h):
            getattr(bpy.app.handlers, h).remove(_tick)
    del bpy.types.WindowManager.ak_txt_by, bpy.types.WindowManager.ak_txt_out
