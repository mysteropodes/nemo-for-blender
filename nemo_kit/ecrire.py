"""L'effet Écriture, en nœuds. Un maillage caché, préparé par ecrire_pose.py, porte la partition (quand chaque lettre commence, combien elle dure) et chaque lettre découpée en tranches de temps.
Une lettre finie reste celle du texte ; celle qui s'écrit est remplacée par sa découpe, dont seules les tranches déjà passées se voient ; une lettre à venir n'est pas là."""
from .fx_geo import join
from .fx_plus import N
from .text_noeuds import A, COL, _named, _store, _tree

NAME, PACK, SIZE, SOFT, MARKS, DONE, COUNT = "AK Écriture", "Partition", "Taille", "Douceur", "Repères", "Avancement", "Lettres différentes"
SOCKETS = [(PACK, "Object"), (SIZE, "Float"), (DONE, "Float"), (SOFT, "Float"), (MARKS, "Float"), (COUNT, "Int")]
START, LAST, GLYPH, LONG = "ak_ecr_d", "ak_ecr_f", "ak_ecr_g", "ak_ecr_l"           # la partition, un point par caractère : début, durée (sur 1), lettre, longueur
GROUP, SLICE, TIME, FROM, FTIME, TINT = "ak_ecr_q", "ak_ecr_0", "ak_ecr_t", "ak_ecr_a", "ak_ecr_b", "ak_ecr_c"      # les découpes : lettre et départ de chaque case ; moment, trajet et départ de chaque point ; couleur d'un repère
NOW, MAT, REST = "ak_ecr_n", "ak_ecr_m", "ak_ecr_r"


def _keep(net, geo, on, domain):
    out = net("GeometryNodeSeparateGeometry", {0: geo, 1: on}, domain=domain).outputs
    return out[0], out[1]


def _put(net, geo, name, v, kind="FLOAT"):
    return net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": name, "Value": v}, data_type=kind, domain="POINT").outputs[0]


def _swapped(net, letters, cuts, which, size):
    """À la place de chaque lettre, sa découpe : même endroit, même angle, même échelle"""
    p = net("GeometryNodeInstancesToPoints", {0: letters}).outputs[0]
    g = net("GeometryNodeInstanceOnPoints", {0: p, "Instance": cuts, "Pick Instance": True, "Instance Index": which}).outputs[0]
    g = net("GeometryNodeSetInstanceTransform", {0: g, "Transform": _named(net, MAT, "FLOAT4X4")}).outputs[0]
    g = net("GeometryNodeScaleInstances", {0: g, "Scale": net.xyz(size, size, 1.0), "Local Space": True}).outputs[0]
    return net("GeometryNodeRealizeInstances", {0: g}).outputs[0]


def _flowing(net, g, size, soft):
    """Garde les tranches passées, avance le bord de la dernière, et adoucit l'encre qui vient de se poser"""
    now, m = N(net, _named(net, NOW, "FLOAT")), net.math
    g = _keep(net, g, now.over(N(net, _named(net, SLICE, "FLOAT"))).v, "FACE")[0]
    t, t0 = N(net, _named(net, TIME, "FLOAT")), N(net, _named(net, FTIME, "FLOAT"))
    left = 1 - ((now - t0) / (t - t0).least(1e-6)).least(0).most(1)
    way = net("FunctionNodeTransformDirection", {"Direction": _named(net, FROM, "FLOAT_VECTOR"), "Transform": _named(net, MAT, "FLOAT4X4")}).outputs[0]
    move = net("ShaderNodeVectorMath", {0: way}, operation="SCALE")
    net.put(move.inputs["Scale"], (left * N(net, size)).v)
    fresh = ((now - t) / soft.least(1e-4)).least(0).most(1)
    g = _put(net, g, A, m("MULTIPLY", _named(net, A, "FLOAT"), net("GeometryNodeSwitch", {0: soft.over(1e-3).v, 1: 1.0, 2: fresh.v}, input_type="FLOAT").outputs[0]))
    return net("GeometryNodeSetPosition", {0: g, "Offset": move.outputs[0]}).outputs[0]


def written(net, geo, I):
    pack = net("GeometryNodeObjectInfo", {0: I[PACK]}, transform_space="ORIGINAL").outputs["Geometry"]
    who = _named(net, "ak_l0", "INT")

    def told(name, kind="FLOAT"):
        return net("GeometryNodeSampleIndex", {0: pack, 1: _named(net, name, kind), 2: who}, data_type=kind, domain="POINT").outputs[0]
    soft = N(net, I[SOFT]) * .01
    done = ((N(net, I[DONE]) * .01 - N(net, told(START))) / N(net, told(LAST)).least(1e-6)).least(0).most(1)
    geo = _store(net, geo, NOW, (done * (N(net, told(LONG)) + soft)).v, "FLOAT")
    geo = _store(net, geo, REST, done.v, "FLOAT")
    geo = _store(net, geo, GLYPH, told(GLYPH, "INT"), "INT")
    geo = _store(net, geo, MAT, net("GeometryNodeInstanceTransform").outputs[0], "FLOAT4X4")
    far, known = N(net, _named(net, REST, "FLOAT")), N(net, _named(net, GLYPH, "INT")).over(-.5)
    cuts = net("GeometryNodeSplitToInstances", {0: pack, "Group ID": _named(net, GROUP, "INT")}, domain="FACE").outputs[0]
    drawn = _keep(net, geo, known.v, "INSTANCE")[0]
    begun = _keep(net, geo, far.over(1e-6).v, "INSTANCE")[0]
    ready, wet = _keep(net, begun, (far.over(1 - 1e-6) + (1 - known)).over(.5).v, "INSTANCE")
    wet = _flowing(net, _swapped(net, wet, cuts, _named(net, GLYPH, "INT"), I[SIZE]), I[SIZE], soft)
    marks = _swapped(net, drawn, cuts, net.math("ADD", _named(net, GLYPH, "INT"), I[COUNT]), I[SIZE])
    marks = _put(net, _put(net, marks, COL, _named(net, TINT, "FLOAT_COLOR"), "FLOAT_COLOR"), A, 1.0)
    show = N(net, I[MARKS])
    show = (show.over(1.5) + show.over(.5) * N(net, net("GeometryNodeIsViewport").outputs[0])).over(.5)
    marks = net("GeometryNodeSetPosition", {0: marks, "Offset": net.xyz(0.0, 0.0, 2e-3)}).outputs[0]
    marks = net("GeometryNodeSwitch", {0: show.v, 2: marks}, input_type="GEOMETRY").outputs[0]
    ready = net("GeometryNodeRealizeInstances", {0: net("GeometryNodeFillCurve", {0: ready}).outputs[0]}).outputs[0]
    return join(net, ready, wet, marks)


def painted(net, geo, I):
    """À la place de « Lettres » : l'écriture a déjà rempli le texte"""
    return net("GeometryNodeSetMaterial", {"Geometry": geo, "Material": I["Matière"]}).outputs[0]


def tree(last=False):
    return _tree("Lettres écrites", [("Matière", "Material")], painted) if last else _tree("Écriture", SOCKETS, written)
