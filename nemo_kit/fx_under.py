"""Ombre, lueur, contour et répétition d'un dossier entier : un objet posé sous ses calques, bâti sur la silhouette de tout ce qu'on y voit."""
import bpy
from .comp_lu import frames
from . import fx_dosage, fx_flou, fx_juste
from .fx_geo import border, join, px, soft
from .fx_build import material
from .fx_pile import prop
from .net import Net

NAME = "AK Dossier · "


def outline(net, c):
    """→ (contenu en instances, silhouette plate). Les bords fondus d'un flou comptent à partir de la moitié"""
    from .mattes_image import flat, parts
    inst = net("GeometryNodeCollectionInfo", {0: c, "Separate Children": True}, transform_space="RELATIVE").outputs[0]
    mesh, _l = parts(net, inst)
    a = net("GeometryNodeInputNamedAttribute", {"Name": "ak_a"}, data_type="FLOAT").outputs
    clear = net("FunctionNodeBooleanMath", {0: a["Exists"], 1: net.math("LESS_THAN", a["Attribute"], .5)}, operation="AND").outputs[0]
    return inst, flat(net, net("GeometryNodeDeleteGeometry", {0: mesh, 1: clear}, domain="FACE").outputs[0])


def build(b, c, want):
    old = bpy.data.node_groups.get(NAME + c.name)
    if old:
        bpy.data.node_groups.remove(old)
    g = bpy.data.node_groups.new(NAME + c.name, "GeometryNodeTree")
    g.is_modifier = True
    for way in ("INPUT", "OUTPUT"):
        g.interface.new_socket("Géométrie", in_out=way, socket_type="NodeSocketGeometry")
    net = Net(g)
    net("NodeGroupInput")
    inst, solid = outline(net, c)
    b["ak_haut"] = .02
    own = b if frames(b) else None                      # dans une compo posée : rognée à son cadre
    vals = {}

    def val(name):
        """Un nombre du groupe qui suit une propriété de l'objet"""
        if name not in vals:
            n = net("ShaderNodeValue")
            d = n.outputs[0].driver_add("default_value").driver
            d.type = "SUM"
            v = d.variables.new()
            v.targets[0].id, v.targets[0].data_path = b, f'["{name}"]'
            vals[name] = n.outputs[0]
        return vals[name]
    out = []

    def lay(geo, x=0.0, y=0.0, z=0.0):
        """En instance : Blender la trie à sa propre profondeur"""
        i = net("GeometryNodeGeometryToInstance", {0: geo}).outputs[0]
        out.append(net("GeometryNodeTranslateInstances", {0: i, "Translation": net.xyz(x, y, z), "Local Space": False}).outputs[0])
    for rank, (i, kind, _on) in enumerate(sorted(want, key=lambda w: ("repeat", "shadow", "glow", "stroke").index(w[1]))):
        v = lambda k: val(prop(i, k))
        if kind in ("shadow", "glow"):
            blur = px(net, v("lissage" if kind == "shadow" else "rayon"))
            plain = net("GeometryNodeStoreNamedAttribute", {0: solid, "Name": "ak_a", "Value": 1.0}, data_type="FLOAT", domain="POINT").outputs[0]
            hazy = net("FunctionNodeCompare", {0: blur, 1: .005}, data_type="FLOAT", operation="GREATER_THAN").outputs[0]
            fine, wide, large = fx_flou.fine(b.parent or b, i), net.math("MAXIMUM", blur, .005), float(kind == "glow")
            s = net("GeometryNodeSwitch", {0: hazy, 1: plain, 2: fx_flou.soft(net, solid, wide, large, 0.0) if fine else soft(net, solid, wide, large)}, input_type="GEOMETRY").outputs[0]
            s = net("GeometryNodeSetMaterial", {"Geometry": s, "Material": material(kind, i, own, extra=({"fin"} if fine else set()) | fx_dosage.marque(b, i))}).outputs[0]
            x = y = 0.0
            if kind == "shadow":
                t, d = net.math("RADIANS", v("direction")), px(net, v("distance"))
                x, y = net.math("MULTIPLY", net.math("SINE", t), d), net.math("MULTIPLY", net.math("COSINE", t), d)
            if kind == "shadow" and fx_juste.est(b.parent or b, i):
                out.append(fx_juste.dessous(net, s, inst, net.xyz(x, y, rank * .0005)))
            else:
                lay(s, x, y, rank * .0005)
        elif kind == "stroke":
            half = net.math("MULTIPLY", v("largeur"), .005)
            edge = net("GeometryNodeMeshToCurve", {0: solid, 1: border(net)}).outputs[0]
            # deux calques qui se chevauchent : leurs bords intérieurs ne doivent pas se voir
            res = net("GeometryNodeResampleCurve", {0: edge})
            res.inputs["Mode"].default_value = "Length"
            res.inputs["Length"].default_value = .04
            trim = net("GeometryNodeTrimCurve", {0: res.outputs[0], 2: net.math("MULTIPLY", v("debut"), .01), 3: net.math("MULTIPLY", v("fin"), .01)}).outputs[0]
            disc = net("GeometryNodeMeshCircle", {0: 20, 1: half}, fill_type="NGON").outputs[0]
            s = net("GeometryNodeRealizeInstances", {0: net("GeometryNodeInstanceOnPoints", {0: trim, 2: disc}).outputs[0]}).outputs[0]
            some = net("FunctionNodeCompare", {0: net.math("MULTIPLY", half, net.math("SUBTRACT", v("fin"), v("debut"))), 1: 1e-5}, data_type="FLOAT", operation="GREATER_THAN").outputs[0]
            s = net("GeometryNodeSwitch", {0: some, 2: s}, input_type="GEOMETRY").outputs[0]
            lay(net("GeometryNodeSetMaterial", {"Geometry": s, "Material": material(kind, i, own, extra=fx_dosage.marque(b, i))}).outputs[0], 0.0, 0.0, rank * .0005)
        elif kind == "repeat":
            n = net.math("SUBTRACT", net.math("ROUND", v("n")), 1.0)
            thin = net("GeometryNodeTransform", {0: net("GeometryNodeGeometryToInstance", {0: inst}).outputs[0], "Scale": (1, 1, .002)}).outputs[0]
            dup = net("GeometryNodeDuplicateElements", {0: thin}, domain="INSTANCE")
            net.put(dup.inputs["Amount"], n)
            k = net.math("ADD", dup.outputs["Duplicate Index"], 1.0)
            s = net.math("POWER", net.math("MULTIPLY", v("ech"), .01), k)
            q = net("GeometryNodeScaleInstances", {0: dup.outputs[0], "Scale": net.xyz(s, s, 1.0), "Local Space": False}).outputs[0]
            ang = net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, net.math("MULTIPLY", net.math("RADIANS", v("rot")), net.math("MULTIPLY", k, -1.0)))}).outputs[0]
            q = net("GeometryNodeRotateInstances", {0: q, "Rotation": ang, "Local Space": False}).outputs[0]
            at = net.xyz(net.math("MULTIPLY", px(net, v("x")), k), net.math("MULTIPLY", px(net, v("y")), net.math("MULTIPLY", k, -1.0)), net.math("MULTIPLY", k, -.0004))
            out.append(net("GeometryNodeTranslateInstances", {0: q, "Translation": at, "Local Space": False}).outputs[0])
    net("NodeGroupOutput", {0: join(net, *out)})
    b.modifiers.new("AK Dossier", "NODES").node_group = g
