"""Calque de peinture : des traits de Grease Pencil, convertis à la volée en vraie matière de calque.
Sans cette conversion, Blender dessine les traits par-dessus tout le reste, sans tenir compte de l'ordre des calques."""
import bpy
from . import fx_geo
from .aplats import flat_material
from .empile import add_layer
from .net import Net
from .reperes import T

MOD, GROUP = "Encre", "Encre étagée"                    # le modificateur, et son groupe : le renommer refait l'affichage des vieux dessins
LINE, FILL = 0, 1                                       # matières : trait, aplat
ENCRE = "ak_encre"                                      # sur le calque : le nom de son groupe quand ce n'est pas celui de tous (brosse_texture.py)


def body(net, geo, I, more=None):
    """Traits → rubans et disques à plat, aplats → surfaces. Le trait dessiné en dernier passe devant. more : d'autres façons de montrer un trait, (net, traits) → (ceux qui restent, [formes])"""
    A = lambda n, t: net("GeometryNodeInputNamedAttribute", {"Name": n}, data_type=t).outputs
    near = lambda a, b, op="EQUAL": net("FunctionNodeCompare", {0: a, 1: b}, data_type="FLOAT", operation=op).outputs[0]
    keep = lambda g, name, v, t, d: net("GeometryNodeStoreNamedAttribute", {"Geometry": g, "Name": name, "Value": v}, data_type=t, domain=d).outputs[0]
    part = lambda g, sel: net("GeometryNodeSeparateGeometry", {0: g, 1: sel}, domain="CURVE").outputs[0]
    lift = lambda g: net("GeometryNodeSetPosition", {0: g, "Offset": net.xyz(0.0, 0.0, A("ak_i", "FLOAT")["Attribute"])}).outputs[0]
    cur = net("GeometryNodeRealizeInstances", {0: net("GeometryNodeGreasePencilToCurves", {0: geo}).outputs[0]}).outputs[0]
    cur = keep(cur, "ak_i", net.math("MULTIPLY", net("GeometryNodeInputIndex").outputs[0], net.math("MINIMUM", 5e-4, net.math("DIVIDE", 4e-3, net("GeometryNodeAttributeDomainSize", {0: cur}, component="CURVE").outputs["Spline Count"]))), "FLOAT", "CURVE")
    mat, fid = A("material_index", "INT")["Attribute"], A("fill_id", "INT")["Attribute"]
    grouped = near(fid, 0.0, "NOT_EQUAL")
    # aplats : un tracé par surface, sauf ceux que Blender a groupés (trous)
    fills = part(cur, net("FunctionNodeBooleanMath", {0: near(mat, float(FILL)), 1: grouped}, operation="OR").outputs[0])
    fc, fa = A("fill_color", "FLOAT_COLOR")["Attribute"], A("fill_opacity", "FLOAT")
    alpha = net("GeometryNodeSwitch", {0: fa["Exists"], 1: 1.0, 2: fa["Attribute"]}, input_type="FLOAT").outputs[0]
    gid = net("GeometryNodeSwitch", {0: grouped, 1: net.math("ADD", net("GeometryNodeInputIndex").outputs[0], 100000.0), 2: fid}, input_type="INT").outputs[0]
    fills = net("GeometryNodeSetSplineCyclic", {0: keep(fills, "ak_g", gid, "INT", "CURVE")})
    fills.inputs["Cyclic"].default_value = True
    fills = fills.outputs[0]
    # un passage par surface : le remplissage oublie les couleurs, on les repose après
    g = A("ak_g", "INT")["Attribute"]
    order = net("GeometryNodeAccumulateField", {"Value": 1, "Group ID": g}, data_type="INT", domain="CURVE").outputs["Leading"]
    zone, end = net("GeometryNodeForeachGeometryElementInput"), net("GeometryNodeForeachGeometryElementOutput")
    zone.pair_with_output(end)
    end.domain = "CURVE"
    for kind, n in (("INT", "g"), ("RGBA", "c"), ("FLOAT", "a"), ("FLOAT", "z"), ("RGBA", "c2"), ("VECTOR", "p0"), ("VECTOR", "p1")):
        end.input_items.new(kind, n)
    net.put(zone.inputs["Geometry"], fills)
    net.put(zone.inputs["Selection"], near(order, 1.0))
    for n, v in (("g", g), ("c", fc), ("a", alpha), ("z", A("ak_i", "FLOAT")["Attribute"]), ("c2", A("pot_couleur2", "FLOAT_COLOR")["Attribute"]), ("p0", A("pot_debut", "FLOAT_VECTOR")["Attribute"]), ("p1", A("pot_fin", "FLOAT_VECTOR")["Attribute"])):
        net.put(zone.inputs[n], v)
    one = net("GeometryNodeFillCurve", {0: part(fills, near(A("ak_g", "INT")["Attribute"], zone.outputs["g"]))}).outputs[0]
    one = net("GeometryNodeSetPosition", {0: one, "Offset": net.xyz(0.0, 0.0, zone.outputs["z"])}).outputs[0]
    one = keep(keep(one, "ak_ink", zone.outputs["c"], "FLOAT_COLOR", "POINT"), "ak_ink_a", zone.outputs["a"], "FLOAT", "POINT")
    # dégradé : la place de chaque point le long du geste, que la matière lit (x, y : place ; z : 1 linéaire, 2 radial)
    flat2 = lambda v: net.vec("MULTIPLY", v, (1.0, 1.0, 0.0))
    kind = net("ShaderNodeSeparateXYZ", {0: zone.outputs["p0"]}).outputs[2]
    way = net.vec("SUBTRACT", flat2(zone.outputs["p1"]), flat2(zone.outputs["p0"]))
    here = net.vec("SUBTRACT", flat2(fx_geo.position(net)), flat2(zone.outputs["p0"]))
    long = net.math("MAXIMUM", net.vec("LENGTH", way), 1e-4)
    line = net.math("DIVIDE", net.vec("DOT_PRODUCT", here, way), net.math("MULTIPLY", long, long))
    ring = net("ShaderNodeSeparateXYZ", {0: here}).outputs
    round_ = net.math("GREATER_THAN", kind, 1.5)
    pick = lambda a, b: net("GeometryNodeSwitch", {0: round_, 1: a, 2: b}, input_type="FLOAT").outputs[0]
    one = keep(one, "ak_deg", net.xyz(pick(line, net.math("DIVIDE", ring[0], long)), pick(0.0, net.math("DIVIDE", ring[1], long)), kind), "FLOAT_VECTOR", "POINT")
    one = keep(one, "ak_ink2", zone.outputs["c2"], "FLOAT_COLOR", "POINT")
    if not end.generation_items:
        end.generation_items.new("GEOMETRY", "Geometry")
    net.put(next(i for i in end.inputs if i.type == "GEOMETRY" and i.name == end.generation_items[0].name and i != end.inputs[0]), one)
    fills = next(o for o in reversed(end.outputs) if o.type == "GEOMETRY")
    # traits : ruban + un disque par point, à l'épaisseur du stylet
    hide = net("FunctionNodeBooleanMath", {0: near(mat, float(LINE), "NOT_EQUAL"), 1: A("hide_stroke", "BOOLEAN")["Attribute"]}, operation="OR").outputs[0]
    lines = part(cur, net("FunctionNodeBooleanMath", {0: hide}, operation="NOT").outputs[0])
    lines = keep(keep(lines, "ak_ink", A("vertex_color", "FLOAT_COLOR")["Attribute"], "FLOAT_COLOR", "POINT"), "ak_ink_a", A("opacity", "FLOAT")["Attribute"], "FLOAT", "POINT")
    lines, extra = more(net, lines) if more else (lines, ())
    flat = net("GeometryNodeSetCurveNormal", {0: lines})
    flat.inputs["Mode"].default_value = "Z Up"
    rad = A("radius", "FLOAT")["Attribute"]
    prof = net("GeometryNodeCurvePrimitiveLine", {0: (-1, 0, 0), 1: (1, 0, 0)}).outputs[0]
    band = net("GeometryNodeCurveToMesh", {0: flat.outputs[0], 1: prof, "Scale": rad}).outputs[0]
    disc = net("GeometryNodeMeshCircle", {0: 20, 1: 1.0}, fill_type="NGON").outputs[0]
    dots = net("GeometryNodeInstanceOnPoints", {0: lines, 2: disc, "Scale": rad}).outputs[0]
    dots = net("GeometryNodeRealizeInstances", {0: dots}).outputs[0]
    every = fx_geo.join(net, fills, lift(fx_geo.join(net, band, dots, *extra)))
    # de face, l'écart de profondeur ne suffit pas toujours : les faces se dessinent aussi dans l'ordre des traits
    every = net("GeometryNodeSortElements", {"Geometry": every, "Sort Weight": net("ShaderNodeSeparateXYZ", {0: fx_geo.position(net)}).outputs[2]}, domain="FACE").outputs[0]
    out = net("GeometryNodeSetMaterial", {"Geometry": every, "Material": I["Matière"]}).outputs[0]
    # les traits bruts restent, invisibles : c'est sur eux que Blender mesure le cadre du calque
    return fx_geo.join(net, out, keep(keep(geo, "opacity", 0.0, "FLOAT", "POINT"), "fill_opacity", 0.0, "FLOAT", "CURVE"))


CORPS = {GROUP: body}


def groupe(o):
    """Le groupe de nœuds qui montre l'encre de ce calque"""
    n = o.get(ENCRE, GROUP)
    return n if n in CORPS else GROUP


def vieux(o):
    """L'affichage de ce calque vient-il d'une autre version ?"""
    return not (o.modifiers[MOD].node_group or o).name.startswith(fx_geo.NAME.format(groupe(o)))


def material(name):
    """La même matière sert au trait brut (pendant qu'on dessine) et au calque fini"""
    m = flat_material(name, (.9, .9, .9))
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    c, a = (nt.nodes.new("ShaderNodeAttribute") for _ in range(2))
    c.attribute_name, a.attribute_name = "ak_ink", "ak_ink_a"
    c.location, a.location = (p.location.x - 700, p.location.y + 200), (p.location.x - 900, p.location.y - 380)
    mix = nt.nodes.new("ShaderNodeMix")                 # sans couleur propre au trait : celle du calque
    mix.data_type, mix.location = "RGBA", (p.location.x - 200, p.location.y + 300)
    for a_, b_ in ((c.outputs["Alpha"], 0), (nt.nodes["Couleur"].outputs[0], 6), (c.outputs["Color"], 7)):
        nt.links.new(a_, mix.inputs[b_])
    nt.links.new(mix.outputs[2], p.inputs["Emission Color"])
    nt.links.new(a.outputs["Fac"], p.inputs["Alpha"])
    gradient(m)
    m.use_transparency_overlap = False                  # un trait qui se recoupe ne se voit pas à travers lui-même
    tmp = bpy.data.objects.new("tmp", bpy.data.meshes.new("tmp"))
    tmp.data.materials.append(m)
    T().prepare_opacity(tmp)
    me = tmp.data
    bpy.data.objects.remove(tmp)
    bpy.data.meshes.remove(me)
    bpy.data.materials.create_gpencil_data(m)
    return m


def gradient(m):
    """Ajoute le dégradé du pot de peinture à la matière d'encre, une seule fois"""
    nt = m.node_tree
    if nt.nodes.get("AK Dégradé"):
        return
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    net = Net(nt)
    old, alpha = p.inputs["Emission Color"].links[0].from_socket, p.inputs["Alpha"].links[0].from_socket
    was = [l for l in nt.links if l.from_socket == alpha and l.to_node == p]
    deg = net("ShaderNodeSeparateXYZ", {0: net("ShaderNodeAttribute", attribute_name="ak_deg").outputs["Vector"]}).outputs
    end = net("ShaderNodeAttribute", attribute_name="ak_ink2").outputs
    far = net.math("SQRT", net.math("ADD", net.math("MULTIPLY", deg[0], deg[0]), net.math("MULTIPLY", deg[1], deg[1])))
    blend = lambda f, x, y: net("ShaderNodeMix", {0: f, 2: x, 3: y}, data_type="FLOAT").outputs[0]
    t = blend(net.math("GREATER_THAN", deg[2], 1.5), deg[0], far)
    t = net.math("MULTIPLY", net("ShaderNodeClamp", {0: t}).outputs[0], net.math("GREATER_THAN", deg[2], .5))
    g = lambda c, e: net("ShaderNodeGamma", {0: c, 1: e}).outputs[0]
    mix = net("ShaderNodeMix", data_type="RGBA")        # mélange des couleurs comme on les voit, sans passage sombre au milieu
    mix.name = "AK Dégradé"
    for i, v in ((0, t), (6, g(old, 1 / 2.2)), (7, g(end["Color"], 1 / 2.2))):
        net.put(mix.inputs[i], v)
    nt.links.new(g(mix.outputs[2], 2.2), p.inputs["Emission Color"])
    a = net.math("MULTIPLY", alpha, blend(t, 1.0, end["Alpha"]))
    for l in was:
        nt.links.remove(l)
    nt.links.new(a, p.inputs["Alpha"])


def fresh(o):
    """Un dessin fait avec une version d'avant reçoit l'affichage d'aujourd'hui"""
    md = o.modifiers.get(MOD)
    m = o.data.materials[LINE] if o.data.materials else None
    if md is None or m is None or not m.node_tree:
        return
    g = fx_geo.group(groupe(o), [], CORPS[groupe(o)])
    if md.node_group != g:
        md.node_group = g
        for it in g.interface.items_tree:
            if it.in_out == "INPUT" and it.name == "Matière":
                getattr(md.properties.inputs, it.identifier).value = m
    gradient(m)


def own(o):
    """L'encre d'un dessin posé dans une autre compo se sert de la matière de cette copie : c'est elle qui est rognée au cadre"""
    md = o.modifiers.get(MOD) if o.type == "GREASEPENCIL" else None
    if md is None or md.node_group is None or len(o.material_slots) <= LINE or o.material_slots[LINE].link != "OBJECT":
        return
    for it in md.node_group.interface.items_tree:
        if it.in_out == "INPUT" and it.name == "Matière":
            s = getattr(md.properties.inputs, it.identifier)
            if s.value != o.material_slots[LINE].material:
                s.value = o.material_slots[LINE].material


def sheet(name, start):
    """Un objet de dessin prêt à peindre, avec ses matières et une première image vide, pas encore dans la compo"""
    d = bpy.data.grease_pencils.new(name)
    lay = d.layers.new(name)
    lay.use_lights = False
    lay.frames.new(start)
    m = material(name)
    m.grease_pencil.color = (.9, .9, .9, 1)
    f = bpy.data.materials.new(name + " – aplat")
    bpy.data.materials.create_gpencil_data(f)
    f.grease_pencil.show_fill, f.grease_pencil.show_stroke = True, False
    f.grease_pencil.fill_color = (.9, .9, .9, 1)
    d.materials.append(m)
    d.materials.append(f)
    o = bpy.data.objects.new(name, d)
    T().ensure_opacity(o)
    o["ak_paint"] = True
    md = o.modifiers.new(MOD, "NODES")
    md.node_group = fx_geo.group(GROUP, [], body)
    for it in md.node_group.interface.items_tree:
        if it.in_out == "INPUT" and it.name == "Matière":
            getattr(md.properties.inputs, it.identifier).value = m
    return o


def new_layer(context, name="Peinture"):
    return add_layer(context, sheet(name, context.scene.frame_start))


def get_layer(context):
    """Le calque de peinture choisi, ou un nouveau"""
    o = context.object
    return o if o and o.type == "GREASEPENCIL" and o.select_get() else new_layer(context)


def bake_view(o, on):
    """on : le calque tel qu'au rendu ; sinon les traits bruts, plus rapides à dessiner"""
    m = o.modifiers.get(MOD)
    if m and m.show_viewport != on:
        m.show_viewport = on


def register():
    pass


def unregister():
    pass
