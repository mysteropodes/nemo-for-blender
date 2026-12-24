"""Des groupes de nœuds dans un groupe. Blender revoit tout l'arbre à chaque nœud qu'on y ajoute : dix petits se montent bien plus vite qu'un grand, et un petit déjà monté resservira"""
import bpy
from .net import Net

NAME = "Nemo Kit – {} n1"
KINDS = {"VALUE": "Float", "INT": "Int", "BOOLEAN": "Bool", "STRING": "String", "RGBA": "Color", "VECTOR": "Vector", "MATERIAL": "Material", "OBJECT": "Object", "GEOMETRY": "Geometry"}


class Asked(dict):
    """Les réglages tels que le corps du petit groupe les demande : chacun a sa prise dès la première fois"""

    def __init__(self, tree, start, outer):
        super().__init__()
        self.tree, self.start, self.outer = tree, start, outer

    def __missing__(self, name):
        self.tree.interface.new_socket(name, in_out="INPUT", socket_type="NodeSocket" + KINDS[self.outer[name].type])
        self[name] = self.start.outputs[name]
        return self[name]


def nested(net, name, geos, I, C, body):
    """Le nœud d'un petit groupe → sa géométrie. geos : les géométries qui y entrent ; I : les réglages du grand ; C : les seules listes dont il dépend, son nom les retient ; body(net, *géométries, I, C) → géométrie"""
    full = NAME.format(f"{name} {'-'.join(str(v) for v in C.values())}".strip())
    g = bpy.data.node_groups.get(full)
    if g is None:
        g = bpy.data.node_groups.new(full, "GeometryNodeTree")
        for n in range(len(geos)):
            g.interface.new_socket(f"Géométrie {n + 1}", in_out="INPUT", socket_type="NodeSocketGeometry")
        g.interface.new_socket("Géométrie", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        inner = Net(g)
        start = inner("NodeGroupInput")
        out = body(inner, *(start.outputs[n] for n in range(len(geos))), Asked(g, start, I), C)
        inner("NodeGroupOutput", {0: out})
    n = net("GeometryNodeGroup", node_tree=g)
    for k, geo in enumerate(geos):
        net.put(n.inputs[k], geo)
    for q in n.inputs[len(geos):]:
        net.put(q, I[q.name])
    return n.outputs[0]
