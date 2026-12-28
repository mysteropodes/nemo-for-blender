"""Animateurs de texte à la manière d'After et de Nemo : un sélecteur donne à chaque lettre, mot ou ligne un poids de 0 à 1,
et les propriétés de l'animateur s'appliquent selon ce poids. Le texte reste le calque d'origine : on peut le retaper sans rien casser.
Chaque animateur est un effet « texte » de la pile du calque : ses réglages ont donc leurs lignes et leurs clés dans la timeline."""
from . import ecrire_pose, fx_pile, fx_table, lettres, sous_texte
from .langue import fr
from .reperes import T
from .text_lu import KIND, PROPS, RANGE, SPEC, WIG, get, used
from .text_noeuds import A, COL, PIV, _cut, _named, _source, _store, _tree, inputs

SHAPES = ("Carré", "Rampe montante", "Rampe descendante", "Triangle", "Rond", "Lisse")


def animators(o):
    return [s for s in fx_pile.stack(o) if s[1] == KIND]


def active(o):
    from .text_path import spec
    return o.type == "FONT" and (any(s[2] and s[1] in {KIND, "vertical", "boite", "souligne", "ecrire"} for s in fx_pile.stack(o)) or lettres.on(o) or spec(o) is not None)


def start(o, i):
    """Réglages de départ, à la création par fx.add"""
    for k, v in (("by", 0), ("shape", 0), ("sel", 0), ("rand", 0), ("seed", 1), ("use", "[]")):
        o[f"fx{i}_{k}"] = v


TEXT = [("Texte", "String"), ("Police", "Font"), ("Taille", "Float"), ("Aligner X", "Menu"), ("Aligner Y", "Menu"), ("Approche", "Float"), ("Mots", "Float"), ("Interligne", "Float"),
        ("Cadre L", "Float"), ("Cadre H", "Float"), ("Décalage X", "Float"), ("Décalage Y", "Float")]


def _finish(net, geo, I):
    """Les lettres se remplissent une par une, puis redeviennent une seule surface : les autres effets du calque travaillent dessus"""
    f = net("GeometryNodeFillCurve", {0: geo}).outputs[0]
    f = net("GeometryNodeSetMaterial", {"Geometry": f, "Material": I["Matière"]}).outputs[0]
    return net("GeometryNodeRealizeInstances", {0: f}).outputs[0]


ANIM = [(fr(SPEC[k][1]), "Color" if SPEC[k][2] == fx_table.C else "Float") for k in RANGE + WIG + PROPS] + [("Selon", "Int"), ("Forme", "Int"), ("Trembler", "Bool"), ("Mélanger", "Bool"), ("Graine", "Int"), ("Colorer", "Bool"), ("Ancrage", "Float")]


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
        return True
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
    from . import text_vertical
    styled, moved = lettres.follow(o, facts(o)), text_vertical.follow(o, facts(o)) or moved
    moved = ecrire_pose.follow(o) or moved
    if sous_texte.follow(o) or moved or styled:
        o.update_tag()
    return styled is not None                           # faux : un style ou une police de plus, il faut d'autres nœuds


def build(o, mat):
    """Pose les modificateurs du texte ; appelé par fx_geo, avant les autres effets → vrai si le texte est animé"""
    if not active(o):
        return False
    from . import text_path, text_vertical
    from .fx_noeuds import drive
    road = text_path.spec(o)

    def add(name, g):
        m = o.modifiers.new(name, "NODES")
        m.node_group, m.show_in_editmode = g, False
        return m, {it.name: it.identifier for it in g.interface.items_tree if it.item_type == "SOCKET" and it.in_out == "INPUT"}
    add(FIRST, _tree("Texte sur tracé", TEXT, text_path.source) if road else _tree("Texte coupé", TEXT, _cut) if o.data.overflow == "TRUNCATE" else _tree("Texte", TEXT, _source))
    lettres.build(o, add, text_path.source if road else None, TEXT)
    text_vertical.pose(o, add)
    if sous_texte.boxes(o):
        sous_texte.landmarks(add)
    for i, _k, on in animators(o):
        if not on:
            continue
        m, ids = add(f"AK Animateur {i}", _tree("Animateur sur tracé", ANIM, _along) if road else _tree("Animateur", ANIM, _animator))
        I, use = inputs(m), used(o, i)
        for k in RANGE + WIG + PROPS:
            q = SPEC[k]
            if k in PROPS and k not in use:             # propriété absente : sa valeur neutre
                if q[2] != fx_table.C:
                    I[fr(q[1])].value = float(q[3])
            elif q[2] == fx_table.C:
                for c in range(4):
                    drive(o, m, ids[fr(q[1])], fx_pile.prop(i, k), c)
            else:
                drive(o, m, ids[fr(q[1])], fx_pile.prop(i, k))
        for n, v in (("Selon", int(get(o, i, "by"))), ("Forme", int(get(o, i, "shape"))), ("Trembler", bool(get(o, i, "sel"))), ("Mélanger", bool(get(o, i, "rand"))), ("Graine", int(get(o, i, "seed", 1))), ("Colorer", "t_couleur" in use)):
            I[n].value = v
    if road:
        text_path.pose(o, add)
    sous_texte.landed(o, add)
    ecrire_pose.pose(o, add)
    m, _ids = add(LAST, ecrire_pose.ecrire.tree(True) if ecrire_pose.mine(o) is not None else _tree("Lettres", [("Matière", "Material")], _finish))
    inputs(m)["Matière"].value = mat
    follow(o)
    return True
