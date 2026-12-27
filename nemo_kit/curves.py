"""Effet Courbes : la courbe vit dans un petit groupe de nœuds par effet, branché dans toutes les matières qui la suivent."""
import bpy


def key(i):
    return f"ak_crb{i % 100}"


def curve(tree):
    return next(n for n in tree.nodes if n.bl_idname in {"ShaderNodeRGBCurve", "CompositorNodeCurveRGB"})


def tree(o, i):
    g = o.get(key(i))
    if g is not None:
        return g
    comp = bool(o.get("ak_adjust"))
    g = bpy.data.node_groups.new(".Courbes", "CompositorNodeTree" if comp else "ShaderNodeTree")
    for way in ("INPUT", "OUTPUT"):
        g.interface.new_socket("Image", in_out=way, socket_type="NodeSocketColor")
    a, b = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput")
    one, two = g.nodes.new("ShaderNodeGamma"), g.nodes.new("ShaderNodeGamma")
    c = g.nodes.new("ShaderNodeRGBCurve")
    one.inputs[1].default_value, two.inputs[1].default_value = 1 / 2.2, 2.2         # la courbe agit sur l'image telle qu'on la voit
    for s, d in ((a.outputs[0], one.inputs[0]), (one.outputs[0], c.inputs["Color"]), (c.outputs[0], two.inputs[0]), (two.outputs[0], b.inputs[0])):
        g.links.new(s, d)
    c.mapping.extend = "HORIZONTAL"
    c.mapping.use_clip = True
    c.mapping.update()
    o[key(i)] = g
    return g


def drawn(net, o, i, src):
    """Les mêmes nœuds, posés un à un : le compositeur ne prend pas un groupe fait pour une matière"""
    one, c, two = net("ShaderNodeGamma", {0: src, 1: 1 / 2.2}), net("ShaderNodeRGBCurve"), net("ShaderNodeGamma", {1: 2.2})
    m = c.mapping
    m.extend, m.use_clip = "HORIZONTAL", True
    for a, b in zip(curve(tree(o, i)).mapping.curves, m.curves):
        trace(b.points, [tuple(p.location) for p in a.points])
        for p, q in zip(a.points, b.points):
            q.handle_type = p.handle_type
    m.update()
    net.put(c.inputs["Color"], one.outputs[0])
    net.put(two.inputs[0], c.outputs[0])
    return two.outputs[0]


def group(net, o, i, src):
    comp, g = net.tree.bl_idname == "CompositorNodeTree", tree(o, i)
    if comp and g.bl_idname != "CompositorNodeTree":
        return drawn(net, o, i, src)
    n = net("CompositorNodeGroup" if comp else "ShaderNodeGroup")
    n.node_tree = g
    net.put(n.inputs[0], src)
    return n.outputs[0]


def own(o):
    """Un calque copié a ses propres courbes"""
    for k in [k for k in o.keys() if k.startswith(("ak_crb", "ak_vie"))]:
        if o[k] is not None:
            o[k] = o[k].copy()


def drop(o, i):
    g = o.get(key(i))
    if g is not None:
        del o[key(i)]
        if not g.users:
            bpy.data.node_groups.remove(g)


def trace(P, points):
    while len(P) > 2:
        P.remove(P[1])
    for n, q in enumerate(sorted(points)):
        if n in (0, len(points) - 1):
            P[0 if n == 0 else -1].location = q
        else:
            P.new(*q)


def mark(o):
    """Ce que dessinent les courbes de ce calque, pour savoir si une image faite à part est encore bonne"""
    return "".join(str([[tuple(p.location) for p in c.points] for c in curve(o[k]).mapping.curves]) for k in o.keys() if k.startswith("ak_crb") and o[k] is not None)


def shape(o, i, points, channel=3):
    """Pose les points d'une courbe (0 rouge, 1 vert, 2 bleu, 3 toutes)"""
    m = curve(tree(o, i)).mapping
    trace(m.curves[channel].points, points)
    m.update()
    curve(tree(o, i)).id_data.update_tag()


def points(o, i, new=None):
    """Tous les points des quatre courbes ; new : les poser"""
    if new is None:
        return [[tuple(p.location) for p in c.points] for c in curve(tree(o, i)).mapping.curves]
    for c, P in enumerate(new):
        shape(o, i, P, c)


def ui(l, o, i):
    g = o.get(key(i))
    if g is not None:
        l.template_curve_mapping(curve(g), "mapping", type="COLOR", levels=False)
