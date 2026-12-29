"""Les nœuds d'une police variable : le dessin de chaque lettre est mélangé entre la police de départ et une police fixe par zone, puis les lettres suivantes sont poussées d'autant.
Chaque lettre a sa propre place dans les axes : celle du calque, plus ce que les animateurs lui ajoutent. Lisible et rendu sans le kit."""
import bpy
from .net import Net
from .text_noeuds import PIV, _named, _store

V = "1"
PLUS = "ak_dv_"                                         # sur chaque lettre : ce que les animateurs ajoutent à cet axe
REPRIS = ("Texte", "Taille", "Approche", "Mots", "Interligne")


def _segments(net, x, pts):
    """Une ligne brisée passant par ces points, plate au-delà"""
    m = net.math
    out = pts[0][1]
    for (a, u), (b, w) in zip(pts, pts[1:]):
        if b > a and w != u:
            out = m("ADD", out, net("ShaderNodeMapRange", {0: x, 1: a, 2: b, 3: 0.0, 4: w - u}, clamp=True).outputs[0])
    return out


def _coude(axe, avar):
    """[(réglage, place)] : les bouts de l'axe, son départ, et chaque coude que la police demande"""
    lo, mid, hi = axe[2:]
    L = {lo: -1.0 if lo < mid else 0.0, mid: 0.0, hi: 1.0 if hi > mid else 0.0}
    L |= {(mid + a * (hi - mid if a > 0 else mid - lo)): u for a, u in avar if (a > 0 and hi > mid) or (a < 0 and lo < mid)}
    return sorted(L.items())


def _zone(net, zone, places):
    """Ce que pèse une zone, pour les places de cette lettre"""
    m, out = net.math, None
    for k, lo, peak, hi in zone:
        pts = sorted({(lo, 0.0), (peak, 1.0), *(((hi, 0.0),) if hi != peak else ())} if lo != peak else {(peak, 1.0), (hi, 0.0)})
        w = _segments(net, places[k], pts)
        out = w if out is None else m("MULTIPLY", out, w)
    return out


def _ecrit(net, I, police, cote="Left"):
    s = net("GeometryNodeStringToCurves", {"String": I["Texte"], "Font": police, "Size": I["Taille"], "Character Spacing": I["Approche"], "Word Spacing": I["Mots"], "Line Spacing": I["Interligne"]})
    s.inputs["Align X"].default_value, s.inputs["Pivot Point"].default_value = cote, "Midpoint"
    return s


def _lu(net, geo, champ, kind, domaine, i):
    n = net("GeometryNodeSampleIndex", {0: geo, 1: champ, 2: i}, data_type=kind, domain=domaine)
    return n.outputs[0]


def _mesures(net, I, police):
    """Une police, sans cadre : (lettres, points mis bout à bout, place d'une lettre, milieu depuis sa place, largeur)"""
    s, d, i = _ecrit(net, I, police), _ecrit(net, I, police, "Right"), net("GeometryNodeInputIndex").outputs[0]
    pos = net("GeometryNodeInputPosition").outputs[0]
    o = net.vec("ADD", pos, (0, 0, 0))
    g = _store(net, s.outputs[0], "ak_n", i, "INT")
    g = _store(net, g, "ak_o", o, "FLOAT_VECTOR")
    g = _store(net, g, "ak_m", net.vec("SUBTRACT", s.outputs["Pivot Point"], (0, 0, 0)), "FLOAT_VECTOR")
    g = _store(net, g, "ak_t", s.outputs["Line"], "INT")
    droite = lambda k: net("ShaderNodeSeparateXYZ", {0: _lu(net, d.outputs[0], pos, "FLOAT_VECTOR", "INSTANCE", k)}).outputs[0]
    # rangées à droite, les lettres disent ce qui les sépare du bout de la ligne : la dernière y donne sa propre largeur
    k = net.math("ADD", i, 1)
    pareil = net("FunctionNodeCompare", {0: _lu(net, g, _named(net, "ak_t", "INT"), "INT", "INSTANCE", k), 1: s.outputs["Line"]}, data_type="INT", operation="EQUAL").outputs[0]
    reste = net("GeometryNodeSwitch", {0: net("FunctionNodeBooleanMath", {0: pareil, 1: net("FunctionNodeCompare", {0: k, 1: net("GeometryNodeAttributeDomainSize", {0: s.outputs[0]}, component="INSTANCES").outputs["Instance Count"]}, data_type="INT", operation="LESS_THAN").outputs[0]}).outputs[0],
                                         1: 0.0, 2: droite(k)}, input_type="FLOAT").outputs[0]
    g = _store(net, g, "ak_l", net.math("SUBTRACT", reste, droite(i)), "FLOAT")
    return g, net("GeometryNodeRealizeInstances", {0: g}).outputs[0]


def _lettres(net, geo, morceaux):
    """Rend à chaque lettre son nouveau dessin ; une lettre sans dessin, comme l'espace, garde le sien"""
    k = _named(net, "ak_n", "INT")
    sep = net("GeometryNodeSplitToInstances", {0: morceaux, "Group ID": k}, domain="CURVE")
    num = _store(net, sep.outputs[0], "ak_n", sep.outputs["Group ID"], "INT")
    rang = net("GeometryNodeInstancesToPoints", {0: num, "Position": net.xyz(_named(net, "ak_n", "INT"))}).outputs[0]
    i = net("GeometryNodeInputIndex").outputs[0]
    pres = net("GeometryNodeSampleNearest", {0: rang, 1: net.xyz(i)}, domain="POINT").outputs[0]
    bon = net("FunctionNodeCompare", {0: _lu(net, rang, _named(net, "ak_n", "INT"), "INT", "POINT", pres), 1: i}, data_type="INT", operation="EQUAL").outputs[0]
    pts = net("GeometryNodeInstancesToPoints", {0: geo}).outputs[0]
    pts = net("GeometryNodeStoreNamedAttribute", {0: pts, "Name": "ak_pris", "Value": pres}, data_type="INT", domain="POINT").outputs[0]
    pts = net("GeometryNodeStoreNamedAttribute", {0: pts, "Name": "ak_bon", "Value": bon}, data_type="BOOLEAN", domain="POINT").outputs[0]
    pose = net("GeometryNodeInstanceOnPoints", {0: pts, "Selection": _named(net, "ak_bon", "BOOLEAN"), "Instance": num, "Pick Instance": True, "Instance Index": _named(net, "ak_pris", "INT")}).outputs[0]
    vides = net("GeometryNodeDeleteGeometry", {0: geo, 1: bon}, domain="INSTANCE").outputs[0]
    return net("GeometryNodeSortElements", {0: _joint(net, pose, vides), "Sort Weight": _named(net, "ak_l0", "INT")}, domain="INSTANCE").outputs[0]


def _joint(net, *geos):
    n = net("GeometryNodeJoinGeometry")
    for g in reversed(geos):
        net.tree.links.new(g, n.inputs[0])
    return n.outputs[0]


def _corps(net, geo, I, axes, avar, polices, base):
    m = net.math
    places = {k: _segments(net, m("ADD", I[axes[k][0]], _named(net, PLUS + axes[k][0], "FLOAT")), _coude(axes[k], avar[k])) for k in sorted({z[0] for zone, _f in polices for z in zone})}
    L = []
    for n, (zone, _f) in enumerate(polices):
        geo = _store(net, geo, f"ak_z{n}", _zone(net, zone, places), "FLOAT")
    g0, r0 = _mesures(net, I, base)
    pos, i = net("GeometryNodeInputPosition").outputs[0], net("GeometryNodeInputIndex").outputs[0]
    A = lambda n, k: _named(net, n, k)
    local = lambda: net.vec("SUBTRACT", net("GeometryNodeInputPosition").outputs[0], A("ak_o", "FLOAT_VECTOR"))
    main = lambda c: net("GeometryNodeInputCurveHandlePositions", {0: False}).outputs[c]
    # tout est lu avant de bouger
    par = lambda n: _lu(net, geo, A(f"ak_z{n}", "FLOAT"), "FLOAT", "INSTANCE", A("ak_n", "INT"))
    champs = {"ak_p": lambda: local(), "ak_g": lambda: net.vec("SUBTRACT", main("Left"), A("ak_o", "FLOAT_VECTOR")), "ak_d": lambda: net.vec("SUBTRACT", main("Right"), A("ak_o", "FLOAT_VECTOR"))}
    tot = {k: f() for k, f in champs.items()}
    part0 = dict(tot)
    large, milieu = 0.0, (0, 0, 0)
    depuis = lambda: net.vec("SUBTRACT", A("ak_m", "FLOAT_VECTOR"), A("ak_x0", "FLOAT_VECTOR"))
    for n, (_z, f) in enumerate(polices):
        g, r = _mesures(net, I, f)
        w = par(n)
        for k, champ in champs.items():
            e = net("ShaderNodeVectorMath", {0: net.vec("SUBTRACT", _lu(net, r, champ(), "FLOAT_VECTOR", "POINT", i), part0[k])}, operation="SCALE")
            net.put(e.inputs["Scale"], w)
            tot[k] = net.vec("ADD", tot[k], e.outputs[0])
        z = A(f"ak_z{n}", "FLOAT")
        dl = lambda q, a, t: _lu(net, q, A(a, t), t, "INSTANCE", i)
        large = m("ADD", large, m("MULTIPLY", z, m("SUBTRACT", dl(g, "ak_l", "FLOAT"), dl(g0, "ak_l", "FLOAT"))))
        e = net("ShaderNodeVectorMath", {0: net.vec("SUBTRACT", dl(g, "ak_m", "FLOAT_VECTOR"), dl(g0, "ak_m", "FLOAT_VECTOR"))}, operation="SCALE")
        net.put(e.inputs["Scale"], z)
        milieu = net.vec("ADD", milieu, e.outputs[0])
    for k, v in tot.items():
        r0 = net("GeometryNodeStoreNamedAttribute", {0: r0, "Name": k, "Value": v}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
    courbe = lambda cote: net("FunctionNodeBooleanMath", {0: net("GeometryNodeCurveHandleTypeSelection", handle_type="VECTOR", mode={cote}).outputs[0]}, operation="NOT").outputs[0]
    for cote in ("LEFT", "RIGHT"):                      # un bord droit garde ses poignées droites : rien à découper entre ses deux bouts
        r0 = net("GeometryNodeCurveSetHandles", {0: r0, "Selection": courbe(cote)}, handle_type="FREE", mode={cote}).outputs[0]
    r0 = net("GeometryNodeSetPosition", {0: r0, "Position": A("ak_p", "FLOAT_VECTOR")}).outputs[0]
    for cote, k in (("LEFT", "ak_g"), ("RIGHT", "ak_d")):
        r0 = net("GeometryNodeSetCurveHandlePositions", {0: r0, "Selection": courbe(cote), "Position": A(k, "FLOAT_VECTOR")}, mode=cote).outputs[0]
    # les lettres suivantes de la ligne se poussent, selon l'alignement
    lig = A("ak_l2", "INT")
    cumul = net("GeometryNodeAccumulateField", {"Value": large, "Group ID": lig}, data_type="FLOAT", domain="INSTANCE").outputs
    pousse = m("SUBTRACT", cumul["Trailing"], m("MULTIPLY", cumul["Total"], I["Ancrage"]))
    geo = _store(net, geo, "ak_pv", pousse, "FLOAT")
    geo = _store(net, geo, PIV, net.vec("ADD", net.vec("ADD", A(PIV, "FLOAT_VECTOR"), milieu), net.xyz(A("ak_pv", "FLOAT"))), "FLOAT_VECTOR")
    geo = _store(net, geo, "ak_av", m("ADD", A("ak_av", "FLOAT"), A("ak_pv", "FLOAT")), "FLOAT")
    geo = net("GeometryNodeTranslateInstances", {0: geo, "Translation": net.xyz(A("ak_pv", "FLOAT")), "Local Space": False}).outputs[0]
    return _lettres(net, geo, r0)


def arbre(nom, axes, avar, polices, base):
    """Le groupe de nœuds d'une police et de ses axes réglés ; polices : [(zone, police fixe)]"""
    full = f"Nemo Kit – Police variable {nom} v{V}"
    g = bpy.data.node_groups.get(full)
    if g:
        return g
    g = bpy.data.node_groups.new(full, "GeometryNodeTree")
    g.is_modifier = True
    new = lambda n, t, d="INPUT": g.interface.new_socket(n, in_out=d, socket_type="NodeSocket" + t)
    new("Géométrie", "Geometry")
    for n, t in (("Texte", "String"), ("Taille", "Float"), ("Approche", "Float"), ("Mots", "Float"), ("Interligne", "Float"), ("Ancrage", "Float")):
        new(n, t)
    for k in sorted({z[0] for zone, _f in polices for z in zone}):
        new(axes[k][0], "Float")
    new("Géométrie", "Geometry", "OUTPUT")
    net = Net(g)
    gi = net("NodeGroupInput")
    net("NodeGroupOutput", {0: _corps(net, gi.outputs[0], {s.name: s for s in gi.outputs if s.name and s.name != "Géométrie"}, axes, avar, polices, base)})
    return g
