"""Les grains qui se cognent : ils avancent pas à pas depuis leur naissance, et regardent à chaque pas ce qu'ils vont toucher.
Le pas est fixe : on retombe sur le même chemin quelle que soit l'image demandée. Le calque touché est pris là où il est maintenant."""
from .fx_geo import border, position
from .fx_grains_vol import Air, add, around, blend, lazy, num, pick, put, scale, swirl, vector
from .fx_plus import N, u

PAS, MAXI = 1 / 30, 360                                 # un pas, en secondes ; pas au plus
RIEN, REBONDIR, GLISSER, COLLER, DISPARAITRE = range(5)


def walls(net, I, floor):
    """Ce qu'on touche : le bord du calque choisi, dressé en mur, et le sol"""
    out = net("GeometryNodeJoinGeometry")
    tall = 40.0
    if floor:
        y = u(net, I, "Hauteur du sol") - N(net, I["Demi-hauteur"])
        quad = net("GeometryNodeMeshLine", {"Count": 2, "Start Location": (-2000.0, 0.0, 0.0), "Offset": (4000.0, 0.0, 0.0)}).outputs[0]
        quad = net("GeometryNodeSetPosition", {0: quad, "Offset": net.xyz(0.0, y.v, -tall)}).outputs[0]
        net.tree.links.new(quad, out.inputs[0])
    else:
        n = net("GeometryNodeObjectInfo", {0: I["Mur"]}, transform_space="ORIGINAL").outputs
        g = net("GeometryNodeRealizeInstances", {0: n["Geometry"]}).outputs[0]
        sep = net("GeometryNodeSeparateComponents", {0: g}).outputs
        edge = net("GeometryNodeMeshToCurve", {0: sep["Mesh"], 1: border(net)}).outputs[0]
        for c in (sep["Curve"], edge):
            m = net("GeometryNodeCurveToMesh", {0: c}).outputs[0]
            m = net("GeometryNodeTransform", {0: m, "Mode": "Matrix", "Transform": n["Transform"]}).outputs[0]
            m = net("GeometryNodeSetPosition", {0: m, "Offset": (0.0, 0.0, -tall)}).outputs[0]
            net.tree.links.new(m, out.inputs[0])
    up = net.xyz(0.0, 0.0, 1.0)                         # branché : une valeur seulement posée serait remplacée par la normale
    return net("GeometryNodeExtrudeMesh", {0: out.outputs[0], "Offset": up, "Offset Scale": tall * 2}, mode="EDGES").outputs[0]


def forces(net, I, geo, air, dt):
    """La vitesse après un pas : gravité, tourbillons, sphère, puis frein"""
    push = lambda q, v: put(net, q, "g_v", add(net, vector(net, "g_v"), v), "FLOAT_VECTOR")
    a = num(net, "g_pas")
    geo = push(geo, net.xyz(0.0, (num(net, "g_g") * dt).v, 0.0))
    geo = lazy(net, I["Force des tourbillons"], geo, push(geo, scale(net, swirl(net, I, position(net), num(net, "g_tb") + a, a), dt * 9)))
    inside, q = around(net, I, position(net))
    geo = lazy(net, I["Force de la sphère"], geo, push(geo, scale(net, net.vec("SUBTRACT", q, position(net)), inside * dt * 60)))
    return put(net, geo, "g_v", scale(net, vector(net, "g_v"), air.fade(dt)), "FLOAT_VECTOR")


def walk(net, I, geo, a, mode, floor):
    """Comme fx_grains_vol.fly, mais pas à pas. Laisse en plus « g_hit », l'âge au premier contact, et « g_ph », sa place ; -1 : pas encore"""
    wall, air = walls(net, I, floor), Air(net, I)
    geo = put(net, geo, "g_age", a)
    for name, v, kind in (("g_v", vector(net, "g_v0"), "FLOAT_VECTOR"), ("g_hit", -1.0, "FLOAT"), ("g_ph", vector(net, "g_p0"), "FLOAT_VECTOR"), ("g_pas", 0.0, "FLOAT"), ("g_fini", 0.0, "FLOAT")):
        geo = put(net, geo, name, v, kind)
    geo = net("GeometryNodeSetPosition", {0: geo, "Position": vector(net, "g_p0")}).outputs[0]
    most = net("GeometryNodeAttributeStatistic", {0: geo, 2: num(net, "g_age").v}, data_type="FLOAT", domain="POINT").outputs["Max"]
    first, last = net("GeometryNodeRepeatInput"), net("GeometryNodeRepeatOutput")
    first.pair_with_output(last)
    for it in list(last.repeat_items):
        last.repeat_items.remove(it)
    last.repeat_items.new("GEOMETRY", "Grains")
    net.put(first.inputs[0], (N(net, most) / PAS).op("CEIL").most(MAXI).v)
    net.put(first.inputs[1], geo)
    net.put(last.inputs[0], step(net, I, first.outputs[1], wall, air, mode))
    return last.outputs[0]


def step(net, I, geo, wall, air, mode):
    dt = (num(net, "g_age") - num(net, "g_pas")).most(PAS).least(0) * (1 - num(net, "g_fini"))
    r = (num(net, "g_size") * .5).least(1e-4)
    geo = forces(net, I, geo, air, dt)
    v = vector(net, "g_v")
    path = scale(net, add(net, v, vector(net, "g_w")), dt)
    far = N(net, net.vec("LENGTH", path))
    ray = net("GeometryNodeRaycast", {0: wall, "Source Position": position(net), "Ray Direction": path, "Ray Length": (far + r).v}).outputs
    keep = net("GeometryNodeCaptureAttribute", domain="POINT")
    for kind, name in (("BOOLEAN", "touche"), ("VECTOR", "ou"), ("VECTOR", "face"), ("VECTOR", "chemin")):
        keep.capture_items.new(kind, name)
    got = {"Geometry": geo, "touche": ray["Is Hit"], "ou": ray["Hit Position"], "face": ray["Hit Normal"], "chemin": path}
    for name, s in got.items():
        net.put(keep.inputs[name], s)
    geo, hit, at, face, path = (keep.outputs[name] for name in got)
    k = N(net, hit) * dt.over(1e-7)
    side = N(net, net.vec("DOT_PRODUCT", face, path)).over(0) * -2 + 1       # la face tournée vers le grain
    face = scale(net, face, side)
    into = scale(net, face, N(net, net.vec("DOT_PRODUCT", v, face)))
    along = net.vec("SUBTRACT", v, into)
    slide = 1 - N(net, I["Frottement"]) * .01
    if mode == REBONDIR:
        after = add(net, scale(net, along, slide), scale(net, into, N(net, I["Rebond"]) * -.01))
    elif mode == GLISSER:
        after = scale(net, along, slide)
    else:
        after = (0.0, 0.0, 0.0)
    new = k * num(net, "g_hit").under(0)
    geo = put(net, geo, "g_hit", N(net, pick(net, new, num(net, "g_hit"), num(net, "g_pas"))))
    geo = put(net, geo, "g_ph", blend(net, new, vector(net, "g_ph"), at), "FLOAT_VECTOR")
    if mode in (COLLER, DISPARAITRE):
        geo = put(net, geo, "g_fini", num(net, "g_fini").least(k))
    geo = net("GeometryNodeSetPosition", {0: geo, "Position": blend(net, k, add(net, position(net), path), add(net, at, scale(net, face, r)))}).outputs[0]
    geo = put(net, geo, "g_pas", num(net, "g_pas") + dt)
    return put(net, geo, "g_v", blend(net, k, v, after), "FLOAT_VECTOR")
