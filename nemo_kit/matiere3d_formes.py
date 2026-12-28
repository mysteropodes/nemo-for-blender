"""Les effets d'un objet 3D qui déplacent ses points : torsion, remous, éclatement. Ce sont des modificateurs de Blender, réglés par des liens natifs : ils tiennent sans l'extension, et l'objet garde sa forme."""
import bpy
from . import fx_pile
from .fx_noeuds import drive
from .fx_table_3d import FORMES, FX
from .net import Net

MOD = "AK 3D "                                          # suivi du numéro et de la sorte de l'effet
GEO, ANCIEN = "Géométrie", 1                            # ANCIEN : à monter si le dessin des nœuds change


def pose(o, pile):
    """Met sur cet objet les modificateurs que demande la pile, après les siens"""
    V = [(f"{MOD}{i} {k}", i, k) for i, k in pile if k in FORMES]
    la = [m for m in o.modifiers if m.name.startswith(MOD)]
    G = {n: groupe(k, int(o.get(fx_pile.prop(i, "axe"), 2))) for n, i, k in V}
    if [(m.name, m.node_group) for m in la] == list(G.items()):
        return
    for m in la:
        for d in [d for d in o.animation_data.drivers if d.data_path.startswith(f'modifiers["{m.name}"]')] if o.animation_data else ():
            o.animation_data.drivers.remove(d)
        o.modifiers.remove(m)
    for nom, i, k in V:
        m = o.modifiers.new(nom, "NODES")
        m.node_group = G[nom]
        rang = {q[0]: q for q in FX[k][3]}
        for it in m.node_group.interface.items_tree:
            if it.in_out == "INPUT" and it.name in rang:
                drive(o, m, it.identifier, fx_pile.prop(i, it.name))


def menage():
    for g in [g for g in bpy.data.node_groups if g.name.startswith(MOD) and not g.users]:
        bpy.data.node_groups.remove(g)


def groupe(kind, axe):
    nom = f"{MOD}{kind}" + (f" {'XYZ'[axe]}" if kind == "torsion" else "") + f" v{ANCIEN}"
    g = bpy.data.node_groups.get(nom)
    if g is not None:
        return g
    g = bpy.data.node_groups.new(nom, "GeometryNodeTree")
    for way in ("INPUT", "OUTPUT"):
        g.interface.new_socket(GEO, in_out=way, socket_type="NodeSocketGeometry")
    for q in FX[kind][3]:
        if q[0] != "axe":
            g.interface.new_socket(q[0], in_out="INPUT", socket_type="NodeSocketFloat")
    net = Net(g)
    I = net("NodeGroupInput").outputs
    boite = net("GeometryNodeBoundBox", {0: I[0]}).outputs
    bas, haut = boite[1], boite[2]
    out = {"torsion": _torsion, "remous": _remous, "eclat": _eclat}[kind](net, I, bas, haut, axe)
    net("NodeGroupOutput", {0: out})
    return g


def _taille(net, bas, haut):
    """La longueur de l'objet, de coin à coin : les réglages en pour cent s'y rapportent"""
    return net.vec("LENGTH", net.vec("SUBTRACT", haut, bas))


def _torsion(net, I, bas, haut, axe):
    p = net("GeometryNodeInputPosition").outputs[0]
    k = [net("ShaderNodeSeparateXYZ", {0: v}).outputs[axe] for v in (p, bas, haut)]
    part = net.math("SUBTRACT", net.math("DIVIDE", net.math("SUBTRACT", k[0], k[1]), net.math("MAXIMUM", net.math("SUBTRACT", k[2], k[1]), 1e-6)), .5)
    milieu = net.vec("MULTIPLY", net.vec("ADD", bas, haut), (.5, .5, .5))
    r = net("ShaderNodeVectorRotate", {0: p, 1: milieu, 2: tuple(float(n == axe) for n in range(3)), 3: net.math("MULTIPLY", part, net.math("RADIANS", I[1]))}).outputs[0]
    return net("GeometryNodeSetPosition", {0: I[0], 2: r}).outputs[0]


def _remous(net, I, bas, haut, _axe):
    p, t = net("GeometryNodeInputPosition").outputs[0], _taille(net, bas, haut)
    n = net("ShaderNodeTexNoise", {0: p, 1: net.math("DIVIDE", I[3], 360.0), 2: net.math("DIVIDE", 200.0, net.math("MULTIPLY", net.math("MAXIMUM", I[2], 1.0), net.math("MAXIMUM", t, 1e-6))), 3: 2.0}, noise_dimensions="4D").outputs[1]
    v = net("ShaderNodeVectorMath", {0: net.vec("SUBTRACT", n, (.5, .5, .5)), "Scale": net.math("MULTIPLY", net.math("MULTIPLY", I[1], .01), t)}, operation="SCALE").outputs[0]
    return net("GeometryNodeSetPosition", {0: I[0], 3: v}).outputs[0]


def _face(net, v, sorte):
    """La valeur prise sur la facette entière"""
    return net("GeometryNodeFieldOnDomain", {0: v}, domain="FACE", data_type=sorte).outputs[0]


def _eclat(net, I, bas, haut, _axe):
    p, ici = net("GeometryNodeInputPosition").outputs[0], net("GeometryNodeInputIndex").outputs[0]
    g = net("GeometryNodeSplitEdges", {0: I[0]}).outputs[0]
    c = _face(net, p, "FLOAT_VECTOR")
    n = _face(net, net("GeometryNodeInputNormal").outputs[0], "FLOAT_VECTOR")
    blanc = net("ShaderNodeTexWhiteNoise", {1: ici}, noise_dimensions="1D").outputs
    au = net.math("ADD", net.math("SUBTRACT", 1.0, net.math("MULTIPLY", I[4], .01)), net.math("MULTIPLY", _face(net, blanc[0], "FLOAT"), net.math("MULTIPLY", I[4], .01)))      # chaque facette part plus ou moins loin
    q = net("ShaderNodeVectorRotate", {0: p, 1: c, 2: net.vec("SUBTRACT", _face(net, blanc[1], "FLOAT_VECTOR"), (.5, .5, .5)), 3: net.math("MULTIPLY", net.math("RADIANS", I[2]), au)}).outputs[0]
    petit = net("ShaderNodeVectorMath", {0: net.vec("SUBTRACT", q, c), "Scale": net.math("SUBTRACT", 1.0, net.math("MULTIPLY", I[3], .01))}, operation="SCALE").outputs[0]
    loin = net("ShaderNodeVectorMath", {0: n, "Scale": net.math("MULTIPLY", net.math("MULTIPLY", net.math("MULTIPLY", I[1], .01), _taille(net, bas, haut)), au)}, operation="SCALE").outputs[0]
    return net("GeometryNodeSetPosition", {0: g, 2: net.vec("ADD", net.vec("ADD", c, petit), loin)}).outputs[0]
