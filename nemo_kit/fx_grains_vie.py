"""La vie d'un grain : sa taille, son opacité et sa couleur de la naissance à la fin. Deux courbes et un dégradé, dans un petit groupe de nœuds
à part pour chaque effet : on les règle dans le panneau, et le calcul des grains les lit."""
import bpy
from .fx_grains_table import IN_OUT

FLAT = [(0, 1), (1, 1)]
RAMP = [(0, (1, 1, 1, 1)), (.45, (1, .62, .1, 1)), (1, (.9, .1, .2, 1))]
START = {"taille": FLAT, "opacite": IN_OUT, "couleur": RAMP}
NAMES = {"taille": "Taille", "opacite": "Opacité", "couleur": "Couleur"}


def key(i):
    return f"ak_vie{i}"


def tree(o, i):
    g = o.get(key(i))
    if g is not None:
        return g
    g = bpy.data.node_groups.new(".Vie des grains", "GeometryNodeTree")
    g.interface.new_socket("Vie", in_out="INPUT", socket_type="NodeSocketFloat")
    a, b = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput")
    for k, n in NAMES.items():
        g.interface.new_socket(n, in_out="OUTPUT", socket_type="NodeSocketColor" if k == "couleur" else "NodeSocketFloat")
        c = g.nodes.new("ShaderNodeValToRGB" if k == "couleur" else "ShaderNodeFloatCurve")
        c.name = c.label = k
        g.links.new(a.outputs[0], c.inputs["Factor" if k == "couleur" else "Value"])
        g.links.new(c.outputs[0], b.inputs[n])
    o[key(i)] = g
    write(g, START)
    return g


def write(g, shape):
    """shape : {"taille" ou "opacite": [(âge, valeur)], "couleur": [(âge, couleur)]}"""
    for k, P in shape.items():
        n = g.nodes[k]
        if k == "couleur":
            E = n.color_ramp.elements
            while len(E) > 1:
                E.remove(E[-1])
            for j, (x, c) in enumerate(P):
                e = E[0] if not j else E.new(x)
                e.position, e.color = x, c
            continue
        m = n.mapping
        m.use_clip = True
        L = m.curves[0].points
        while len(L) > 2:
            L.remove(L[1])
        L[0].location, L[-1].location = P[0], P[-1]
        for q in P[1:-1]:
            L.new(*q)
        for q in L:
            q.handle_type = "AUTO_CLAMPED"
        m.update()
    g.update_tag()


def read(o, i):
    g = tree(o, i)
    return {k: [(e.position, tuple(e.color)) for e in g.nodes[k].color_ramp.elements] if k == "couleur" else [tuple(p.location) for p in g.nodes[k].mapping.curves[0].points] for k in NAMES}


def drop(o, i):
    g = o.get(key(i))
    if g is not None:
        del o[key(i)]
        if not g.users:
            bpy.data.node_groups.remove(g)


def ui(l, o, i, k):
    g = o.get(key(i))
    if g is None:
        return
    if k == "couleur":
        l.label(text="Couleur au fil de la vie")
        l.template_color_ramp(g.nodes[k], "color_ramp", expand=True)
    else:
        l.label(text="Taille au fil de la vie" if k == "taille" else "Opacité au fil de la vie")
        l.template_curve_mapping(g.nodes[k], "mapping")
