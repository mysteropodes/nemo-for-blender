"""Un texte animé lettre par lettre sous un cache : redécoupées le long du cache, ses lettres gardent leur opacité, leur couleur et leur flou"""
from .fx_geo import position
from .lettres_etirees import RESTE
from .text_noeuds import A, COL

# ce que la matière lit sur les lettres, et de combien on le lit en dedans de chaque coin : le voile d'une traînée change d'un point à l'autre, il se lit presque sur place
LUES = {A: ("FLOAT", .02), COL: ("FLOAT_COLOR", .02), RESTE: ("FLOAT", .002)}
FLOUE = "ak_flo"                                        # vrai sur la grille d'une lettre floue


def on(o):
    """Les lettres de ce texte sont-elles animées une par une ? (le modificateur est posé par text_range.py)"""
    return o.type == "FONT" and "AK Texte" in o.modifiers


def floues(net, o, geo):
    """→ (les lettres floues ou None, le reste). Une lettre floue est une grille fine : la redécouper n'en garderait que le bord, où il n'y a plus rien à voir"""
    if not on(o):
        return None, geo
    q = net("GeometryNodeInputNamedAttribute", {"Name": FLOUE}, data_type="BOOLEAN").outputs["Attribute"]
    return net("GeometryNodeSeparateGeometry", {0: geo, 1: q}, domain="FACE").outputs[:2]


def teinte(net, mat, was, new):
    """Sans l'opacité de sa lettre, un morceau redécoupé est invisible. Il la reprend, avec sa couleur, à la lettre qui passe devant, vue d'en haut ; sinon à la plus proche"""
    read = {n.attribute_name for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeAttribute"} if mat and mat.node_tree else set()
    on_ = lambda domain: net("GeometryNodeFieldOnDomain", {0: position(net)}, data_type="FLOAT_VECTOR", domain=domain).outputs[0]
    for name, (kind, k) in LUES.items():
        if name in read:
            a = net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type=kind).outputs["Attribute"]
            at = net.vec("ADD", net.vec("MULTIPLY", on_("CORNER"), (1 - k,) * 3), net.vec("MULTIPLY", on_("FACE"), (k,) * 3))
            hit = net("GeometryNodeRaycast", {"Target Geometry": was, "Attribute": a, "Source Position": net.vec("ADD", at, (0.0, 0.0, 10.0)), "Ray Direction": (0.0, 0.0, -1.0), "Ray Length": 20.0}, data_type=kind).outputs
            near = net("GeometryNodeSampleNearestSurface", {"Mesh": was, "Value": a, "Sample Position": at}, data_type=kind).outputs[0]
            v = net("GeometryNodeSwitch", {0: hit["Is Hit"], 1: near, 2: hit["Attribute"]}, input_type="RGBA" if kind == "FLOAT_COLOR" else "FLOAT").outputs[0]
            new = net("GeometryNodeStoreNamedAttribute", {0: new, "Name": name, "Value": v}, data_type=kind, domain="CORNER").outputs[0]
    return new
