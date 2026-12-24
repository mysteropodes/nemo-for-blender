"""Les nœuds qui découpent un texte en lettres"""
import bpy
from .net import Net

A, COL, PIV = "ak_lettre", "ak_lcoul", "ak_piv"          # sur chaque lettre : opacité, couleur (déjà multipliée par sa part), pivot


def _store(net, geo, name, v, kind):
    return net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": name, "Value": v}, data_type=kind, domain="INSTANCE").outputs[0]


def _named(net, name, kind):
    return net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type=kind).outputs["Attribute"]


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


def _cut(net, geo, I):
    """Un texte dans un cadre : ce qui en dépasse ne se voit pas"""
    return _source(net, geo, I, True)


V = "2"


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


def inputs(m):
    return {it.name: getattr(m.properties.inputs, it.identifier) for it in m.node_group.interface.items_tree if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name != "Géométrie"}
