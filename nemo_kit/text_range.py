"""Animateurs de texte à la manière d'After et de Nemo : un sélecteur donne à chaque lettre, mot ou ligne un poids de 0 à 1,
et les propriétés de l'animateur s'appliquent selon ce poids. Le texte reste le calque d'origine : on peut le retaper sans rien casser.
Chaque animateur est un effet « texte » de la pile du calque : ses réglages ont donc leurs lignes et leurs clés dans la timeline."""
from . import axes, axes_pose, curseur_frappe, ecrire_pose, fx_pile, fx_table, lettres, lettres_3d, lettres_etirees, lettres_flou, lettres_hasard, paragraphes, sous_texte
from .langue import fr
from .reperes import T
from .text_lu import A_PART, KIND, PROPS, RANGE, SPEC, WIG, get, used
from .text_poids import poids
from .text_noeuds import A, COL, PIV, _cut, _named, _source, _store, _tree, inputs

SHAPES = ("Carré", "Rampe montante", "Rampe descendante", "Triangle", "Rond", "Lisse")


def animators(o):
    return [s for s in fx_pile.stack(o) if s[1] == KIND]


def active(o):
    from .text_path import spec
    return o.type == "FONT" and (any(s[2] and s[1] in {KIND, "vertical", "boite", "souligne", "ecrire", "frappe"} for s in fx_pile.stack(o)) or lettres.on(o) or paragraphes.on(o) or bool(axes.choix(o)) or spec(o) is not None)


def start(o, i):
    """Réglages de départ, à la création par fx.add"""
    for k, v in (("by", 0), ("shape", 0), ("sel", 0), ("rand", 0), ("seed", 1), ("use", "[]")):
        o[f"fx{i}_{k}"] = v


TEXT = [("Texte", "String"), ("Police", "Font"), ("Taille", "Float"), ("Aligner X", "Menu"), ("Aligner Y", "Menu"), ("Approche", "Float"), ("Mots", "Float"), ("Interligne", "Float"),
        ("Cadre L", "Float"), ("Cadre H", "Float"), ("Décalage X", "Float"), ("Décalage Y", "Float")]


def _pleines(net, geo, I):
    """Une police variable dessine ses lettres en morceaux qui se recouvrent : ils se remplissent ensemble, sans trou"""
    return _finish(net, geo, I, True)


def _finish(net, geo, I, plein=False):
    """Les lettres se remplissent une par une, puis redeviennent une seule surface : les autres effets du calque travaillent dessus"""
    f = net("GeometryNodeFillCurve", {0: geo})
    if plein:
        f.inputs["Fill Rule"].default_value = "Non-Zero"
    f = f.outputs[0]
    f = net("GeometryNodeSetMaterial", {"Geometry": f, "Material": I["Matière"]}).outputs[0]
    return net("GeometryNodeRealizeInstances", {0: f}).outputs[0]


ANIM = [(fr(SPEC[k][1]), "Color" if SPEC[k][2] == fx_table.C else "Float") for k in RANGE + WIG + PROPS if k not in A_PART] + [("Selon", "Int"), ("Forme", "Int"), ("Trembler", "Bool"), ("Mélanger", "Bool"), ("Graine", "Int"), ("Colorer", "Bool"), ("Ancrage", "Float")]


def _along(net, geo, I):
    """Un animateur de texte posé sur un tracé : il note en plus de combien l'approche pousse chaque lettre"""
    return _animator(net, geo, I, True)


def _animator(net, geo, I, along=False):
    m, clamp = net.math, lambda v: net("ShaderNodeClamp", {0: v}).outputs[0]
    P = lambda k: m("MULTIPLY", I[fr(SPEC[k][1])], .01)
    w, unit, lig = poids(net, I)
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
        return {"Texte": lettres.montre(o), "Police": d.font, "Taille": d.size, "Aligner X": {"CENTER": "Center", "RIGHT": "Right"}.get(d.align_x, "Left"), "Aligner Y": "Top Baseline", "Approche": d.space_character, "Mots": d.space_word,
                "Interligne": d.space_line, "Cadre L": 0.0, "Cadre H": 0.0, "Décalage X": 0.0, "Décalage Y": 0.0}
    return {"Texte": lettres.montre(o), "Police": d.font, "Taille": d.size, "Aligner X": ALIGN.get(d.align_x, "Left"), "Aligner Y": ALIGN_Y.get(d.align_y, "Top Baseline"), "Approche": d.space_character, "Mots": d.space_word, "Interligne": d.space_line,
            "Cadre L": b.width if b else 0.0, "Cadre H": b.height if b else 0.0, "Décalage X": d.offset_x + (b.x if b else 0), "Décalage Y": d.offset_y + (b.y if b else 0)}


def follow(o):
    """Le texte a été retapé, agrandi, aligné autrement : les lettres suivent"""
    m = o.modifiers.get(FIRST)
    if not m or not m.node_group:
        return True
    I, moved = inputs(m), False
    if paragraphes.on(o) != ("Avant" in I):
        return False
    for k, v in paragraphes.faits(o, facts(o)).items():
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
    moved = axes_pose.suit(o, facts(o)) or moved
    moved = lettres_hasard.suit(o, facts(o)) or moved
    styled, moved = lettres.follow(o, facts(o)), text_vertical.follow(o, facts(o)) or moved
    moved = ecrire_pose.follow(o) or moved
    moved = curseur_frappe.follow(o) or moved
    if sous_texte.follow(o) or moved or styled:
        o.update_tag()
    return styled is not None and not axes_pose.perdu(o)                           # faux : un style ou une police de plus, il faut d'autres nœuds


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
    add(FIRST, _tree("Texte sur tracé", TEXT, text_path.source) if road else paragraphes.arbre(TEXT, o.data.overflow == "TRUNCATE") if paragraphes.on(o) else _tree("Texte coupé", TEXT, _cut) if o.data.overflow == "TRUNCATE" else _tree("Texte", TEXT, _source))
    axes_pose.pose(o, add, animators(o))
    lettres.build(o, add, text_path.source if road else None, TEXT)
    lettres_hasard.pose(o, add, animators(o), facts(o))
    curseur_frappe.avant(o, add)
    text_vertical.pose(o, add)
    lettres_3d.avant(o, add, animators(o))
    if sous_texte.boxes(o):
        sous_texte.landmarks(add)
    for i, _k, on in animators(o):
        if not on:
            continue
        m, ids = add(f"AK Animateur {i}", _tree("Animateur sur tracé", ANIM, _along) if road else _tree("Animateur", ANIM, _animator))
        I, use = inputs(m), used(o, i)
        for k in (k for k in RANGE + WIG + PROPS if k not in A_PART):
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
        lettres_3d.apres(o, add, i)
        lettres_flou.apres(o, add, i)
        lettres_etirees.apres(o, add, i)
    if road:
        text_path.pose(o, add)
    sous_texte.landed(o, add)
    ecrire_pose.pose(o, add)
    curseur_frappe.pose(o, add)
    lettres_etirees.avant_remplir(o, add, bool(axes.choix(o)))
    m, _ids = add(LAST, ecrire_pose.ecrire.tree(True) if ecrire_pose.mine(o) is not None else _tree("Lettres pleines", [("Matière", "Material")], _pleines) if axes.choix(o) else _tree("Lettres", [("Matière", "Material")], _finish))
    inputs(m)["Matière"].value = mat
    lettres_3d.fin(o, add, animators(o))
    follow(o)
    return True
