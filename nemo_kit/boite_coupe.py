"""Le texte et sa boîte se découpent l'un l'autre : texte visible seulement dans la boîte, boîte trouée par le texte, couleur qui change, texte découvert au passage.
Premier temps (boite.drawn) : la découpe voyage cachée avec le texte. Second temps, après les contours : on coupe pour de bon."""
from . import boite
from .boite import CUTTER, OWN, PART, F, laid, leant, note, placed, stamp, when
from .fx_geo import border, join, letter, position, split
from .fx_path import flatten, greater
from .fx_pieces import arrange, named
from .fx_plus import N

ONLY, HOLES, TINT, REVEAL = 1, 2, 3, 4                  # réglage « Le texte »


# ---------------------------------------------------------------- premier temps
def rects(net, pts, sides):
    """Un rectangle par boîte ; sides : ses quatre bords"""
    g = stamp(net, pts, net("GeometryNodeMeshCircle", {"Vertices": 4, "Radius": 1.0}, fill_type="NGON").outputs[0])
    k = N(net, net("GeometryNodeInputIndex").outputs[0]) % 4
    right, up = abs(k - 1.5).under(1), k.under(1.5)
    x0, y0, x1, y1 = sides
    return g, x0 + (x1 - x0) * right, y0 + (y1 - y0) * up


def cutter(net, pts, fond, I, C):
    """Ce qui coupera : la boîte, ou ce que son passage n'a pas encore découvert ; et la place de chaque morceau de texte, pour savoir à qui il est"""
    own, tx, ty = rects(net, pts, [F(net, f"ak_t{k}") for k in ("x0", "y0", "x1", "y1")])
    own = note(net, placed(net, own, *leant(net, C, tx, ty)), {PART: 4.0})
    if C["cache"] != REVEAL:
        return join(net, note(net, fond, {PART: 3.0}), own)
    x0, y0, x1, y1, f = (F(net, k) for k in ("ak_x0", "ak_y0", "ak_x1", "ak_y1", "ak_pf"))
    far = (y1 - y0) * 3 + abs(F(net, "ak_tx1") - F(net, "ak_tx0")) + 1
    lo, hi, low, top = x0 - far, x1 + far, y0 - far, y1 + far
    way = C["sortie"]
    side = {0: (x0, low, hi, top), 1: (lo, low, x1, top), 2: (x0, low, x1, top), 3: (lo, y0, hi, top), 4: (lo, low, hi, y1), 5: (lo, y0, hi, y1)}.get(way, (lo, low, hi, top))
    early = f.under(1e-4 if way < 6 else .5)
    side = [when(net, early, a, b) for a, b in zip(side, (lo, low, hi, top))]
    todo = net("GeometryNodeDeleteGeometry", {0: pts, 1: f.over(.9999 if way < 6 else .4999).v}, domain="POINT").outputs[0]
    g, x, y = rects(net, todo, side)
    return join(net, note(net, placed(net, g, *laid(net, I, {**C, "main": 0}, x, y)), {PART: 3.0}), own)


# ---------------------------------------------------------------- second temps
def pull(net, geo, mark):
    """→ (ce qui porte la marque, le reste)"""
    sep = net("GeometryNodeSeparateComponents", {0: geo}).outputs
    on = net("GeometryNodeInputNamedAttribute", {"Name": mark}, data_type="BOOLEAN").outputs["Attribute"]
    p = net("GeometryNodeSeparateGeometry", {0: sep["Instances"], 1: on}, domain="INSTANCE").outputs
    return net("GeometryNodeRealizeInstances", {0: p[0]}).outputs[0], join(net, sep["Curve"], sep["Mesh"], p[1], sep["Grease Pencil"])


def only(net, g, part):
    return net("GeometryNodeSeparateGeometry", {0: g, 1: net.math("COMPARE", named(net, PART), part, .4)}, domain="FACE").outputs[0]


def faces(net, solid, knife):
    """La surface coupée le long d'une autre, à plat → (facettes, hauteur d'origine à remettre)"""
    lines = [net("GeometryNodeMeshToCurve", {0: g, 1: border(net)}).outputs[0] for g in (solid, knife)]
    f = arrange(net, solid, *lines)
    return net("GeometryNodeDeleteGeometry", {0: f, 1: (1 - within(net, solid)).over(.5).v}, domain="FACE").outputs[0]


def within(net, surface, group=None, mine=None):
    """1 pour une facette posée sur cette surface ; group, mine : seulement sur la partie qui porte le même numéro"""
    more = {} if group is None else {"Group ID": group, "Sample Group ID": mine}
    q = net("GeometryNodeProximity", {0: surface, **more}, target_element="FACES").outputs
    return N(net, q["Distance"]).under(6e-4) * N(net, q["Is Valid"])


def near(net, src, name, kind="FLOAT"):
    return net("GeometryNodeSampleNearestSurface", {"Mesh": src, "Value": named(net, name, kind), "Sample Position": position(net)}, data_type=kind).outputs[0]


def owner(net, text, places, C):
    """À quelle boîte est chaque facette : celle de sa lettre ; si un effet a refait les lettres, celle dont la place est la plus proche"""
    if not C["par"]:
        return 0
    name = boite.UNIT[C["par"]]
    known = net("GeometryNodeAttributeStatistic", {0: text, 2: net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type="INT").outputs["Exists"]}, data_type="FLOAT", domain="POINT").outputs["Max"]
    return net.math("ROUND", when(net, N(net, known).over(.5), near(net, places, OWN), near(net, text, name)).v)


def carved(net, solid, text, knife, places, mat, I, C):
    """Un morceau du texte (son fond, ou l'un de ses contours), coupé par les boîtes"""
    solid = note(net, solid, {"ak_z": N(net, net("ShaderNodeSeparateXYZ", {0: position(net)}).outputs[2])})
    flat = flatten(net, solid)
    f = faces(net, flat, knife)
    f = note(net, f, {"ak_qui": owner(net, text, places, C)}, "FACE")
    who = net.math("ROUND", named(net, "ak_qui"))
    inside = within(net, knife, net.math("ROUND", named(net, OWN)) if C["par"] else None, who)
    if C["cache"] == TINT:
        f = note(net, f, {"ak_dans": inside}, "FACE")
        f = letter(net, f, flat)
        f = net("GeometryNodeSplitEdges", {0: f, 1: N(net, net("GeometryNodeFieldOnDomain", {0: named(net, "ak_dans")}, data_type="FLOAT", domain="EDGE").outputs[0]).op("PINGPONG", 1.0).over(.01).v}).outputs[0]
        from .text_noeuds import COL
        tint = net("GeometryNodeInputNamedAttribute", {"Name": COL}, data_type="FLOAT_COLOR").outputs["Attribute"]
        on = net("GeometryNodeFieldOnDomain", {0: named(net, "ak_dans")}, data_type="FLOAT", domain="FACE").outputs[0]
        new = net("GeometryNodeSwitch", {0: greater(net, on, .5), 1: tint, 2: I["Couleur dedans"]}, input_type="RGBA").outputs[0]
        f = net("GeometryNodeStoreNamedAttribute", {0: f, "Name": COL, "Value": new}, data_type="FLOAT_COLOR", domain="POINT").outputs[0]
    else:
        bad = 1 - inside if C["cache"] == ONLY else inside
        f = letter(net, net("GeometryNodeDeleteGeometry", {0: f, 1: bad.over(.5).v}, domain="FACE").outputs[0], flat)
    f = note(net, f, {"ak_z": N(net, near(net, flat, "ak_z")), "ak_gr": N(net, near(net, flat, "ak_gr"))})
    f = net("GeometryNodeSetMaterial", {"Geometry": f, "Material": mat}).outputs[0]
    return net("GeometryNodeSetPosition", {0: f, "Offset": net.xyz(0.0, 0.0, named(net, "ak_z"))}).outputs[0]


def pierced(net, box, text, I):
    """La boîte, trouée par le texte ; son ombre aussi : par le trou, on voit ce qu'il y a derrière le calque"""
    out = [only(net, box, 1.0)]
    for part in (0.0, 2.0):
        one = flatten(net, only(net, box, part))
        f = faces(net, one, text)
        f = net("GeometryNodeDeleteGeometry", {0: f, 1: within(net, text).over(.5).v}, domain="FACE").outputs[0]
        out.insert(0 if part else len(out) - 1, note(net, f, {**{k: N(net, near(net, one, k)) for k in ("ak_gr", "ak_a")}, PART: part}))
    return net("GeometryNodeSetMaterial", {"Geometry": join(net, *out), "Material": I["Matière 2"]}).outputs[0]


def cut(C, i):
    """→ corps du groupe du second passage"""
    def body(net, geo, I):
        blades, rest = pull(net, geo, CUTTER + str(i))
        main, solid, _curves, halos = split(net, rest, I["Matière"])
        knife, places = flatten(net, only(net, blades, 3.0)), only(net, blades, 4.0)
        if C["cache"] == HOLES:
            box, others = pull(net, halos, f"ak_boite{i}")
            box = pierced(net, box, flatten(net, solid), I)
            return join(net, others, boite.adrift(net, box, (boite.DEPTH if C["plan"] else -boite.DEPTH) + i * 5e-5, f"ak_boite{i}"))
        left, parts = solid, []
        for m in ("Matière 2", "Matière 3"):                # les contours gardent leur couleur
            q = net("GeometryNodeSeparateGeometry", {0: left, 1: net("GeometryNodeMaterialSelection", {0: I[m]}).outputs[0]}, domain="FACE").outputs
            left = q[1]
            parts.append((q[0], I[m]))
        fill = carved(net, left, left, knife, places, I["Matière"], I, C)
        if C["cache"] == TINT:                          # seul le remplissage change de couleur
            return join(net, halos, fill, *(g for g, _m in parts))
        return join(net, halos, fill, *(carved(net, g, left, knife, places, m, I, C) for g, m in parts))
    return body
