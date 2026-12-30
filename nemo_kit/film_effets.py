"""Les calques d'effets d'une compo filmée, dans la vue : la scène qui la filme (filmed.py) porte leur compositeur, et film_vue.py la dessine à travers lui.
Au rendu, fusion.py coupe la pile à leur hauteur. La vue ne la coupe pas ici : un calque d'effets y touche aussi ceux qui sont au-dessus de lui, comme dans les compos ordinaires de Blender 5.2."""
import bpy
from . import fx_calques, fx_comp
from .fusion_ecran import _turn
from .fusion_ordre import kinds
from .net import Net

NOM = "Nemo Kit – prise"                        # pas celui de fx_calques : cet arbre se jette avec sa scène


def signe(c):
    """Ce qui oblige à refaire l'arbre : un calque d'effets de plus ou de moins, déplacé, ou d'autres effets"""
    return [[o.session_uid, o.ak_ordre, _turn(o)] for o in c.all_objects if "ak_adjust" in o]


def habille(t):
    """Donne à la scène qui filme les effets de ses calques d'effets, du bas vers le haut"""
    L = [(o, kinds(o)) for o in fx_calques.adjusts(t)]
    if not any(fx for _o, fx in L):
        return
    g = bpy.data.node_groups.new(NOM, "CompositorNodeTree")
    g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    net = Net(g)
    rl = net("CompositorNodeRLayers")
    rl.scene = t
    img = rl.outputs["Image"]
    for o, fx in L:
        if fx:
            img = fx_comp.layer(net, o, fx, img, t, True)
    net("NodeGroupOutput", {0: img})
    t.compositing_node_group, t.render.use_compositing = g, True


def range_(t):
    """L'arbre part avec sa scène : à appeler avant de la jeter"""
    g = t.compositing_node_group
    if g is not None and g.name.startswith(NOM):
        t.compositing_node_group = None
        bpy.data.node_groups.remove(g)
