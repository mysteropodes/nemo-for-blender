"""Petit constructeur de nœuds : net("Type", {entrée: valeur ou prise}, attribut=…) → nœud."""
import bpy
from . import net_proche


class Net:
    dehors = None                                       # dans le tour d'une boucle (net_boucle.py) : ce que devient une prise d'un autre arbre

    def __init__(self, tree, tag="", at=(0, 0)):
        self.tree, self.tag, self.x, self.y = tree, tag, *at

    def put(self, socket, v):
        if isinstance(v, bpy.types.NodeSocket):
            if self.dehors and v.id_data != self.tree:
                v = self.dehors(v)
            self.tree.links.new(v, socket)
        else:
            socket.default_value = v

    def __call__(self, kind, vals=None, **attrs):
        n = self.tree.nodes.new(kind)
        if self.tag:
            n.name = self.tag
        for k, v in attrs.items():
            setattr(n, k, v)
        self.x += 170
        n.location = (self.x, self.y)
        for k, v in (vals or {}).items():
            self.put(n.inputs[k], v)
        net_proche.sain(n)
        return n

    def math(self, op, *v):
        return self("ShaderNodeMath", dict(enumerate(v)), operation=op).outputs[0]

    def vec(self, op, *v):
        n = self("ShaderNodeVectorMath", dict(enumerate(v)), operation=op)
        return n.outputs["Value" if op in {"LENGTH", "DISTANCE", "DOT_PRODUCT"} else "Vector"]

    def xyz(self, x=0.0, y=0.0, z=0.0):
        return self("ShaderNodeCombineXYZ", {0: x, 1: y, 2: z}).outputs[0]

    def mix(self, fac, a, b, blend="MIX"):
        n = self("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for k, v in ((0, fac), (6, a), (7, b)):
            self.put(n.inputs[k], v)
        return n.outputs[2]
