"""Duplicateur animé : les copies d'un calque, rangées, variées et mises en mouvement sans clé sur chacune. Tout est calculé pour l'image demandée, en nœuds de Blender :
un projet se relit et se rend sans l'extension."""
import math
from .cloneur_table import FILL, FLOWER, GRID, LAYERS, LINE, MOST, PATH, RING, SPIRAL
from .fx_geo import border, join, position, px
from .fx_more import MID, keep, vector
from .fx_pieces import dice, named, store
from .fx_plus import TAU, N, dist, u, xy

TONE, SEEN = "ak_cl_ton", "ak_cl_vue"                   # couleur et opacité de chaque copie, lues par la matière
SOCKETS = {k: f"Dessin {n}" for n, k in enumerate(LAYERS[1:], 2)} | {LAYERS[0]: "Tracé"}
GOLD = math.pi * (3 - math.sqrt(5))


def pct(net, I, name):
    return N(net, I[name]) * .01


def surfaces(net, geo):
    """Tout ce que montre un calque, tracés compris, en surfaces ; et tous ses bords, en tracés"""
    sep = net("GeometryNodeSeparateComponents", {0: net("GeometryNodeRealizeInstances", {0: geo}).outputs[0]}).outputs
    return join(net, net("GeometryNodeFillCurve", {0: sep["Curve"]}).outputs[0], sep["Mesh"]), join(net, sep["Curve"], net("GeometryNodeMeshToCurve", {0: sep["Mesh"], 1: border(net)}).outputs[0])


def other(net, I, name):
    return net("GeometryNodeObjectInfo", {0: I[name]}, transform_space="RELATIVE").outputs["Geometry"]


def middle(net, geo):
    b = net("GeometryNodeBoundBox", {0: net("GeometryNodeRealizeInstances", {0: geo}).outputs[0]}).outputs
    return net.vec("MULTIPLY", net.vec("ADD", b["Min"], b["Max"]), (.5, .5, .5))


# ---------------------------------------------------------------- où vont les copies
def around(net, I, i, n, sort):
    """Cercle, spirale, tournesol → (x, y, angle)"""
    r, turn = u(net, I, "Rayon"), N(net, I["Tourner l'ensemble"]).rad()
    if sort == RING:
        arc, one = N(net, I["Arc"]), N(net, I["Copies"]).round()
        k, ring = i % one, ((i + 1e-3) / one).floor()
        full = abs(arc).over(359.99)                    # un tour complet : la dernière ne tombe pas sur la première
        a = turn + arc.rad() * k / (one - 1 + full).least(1)
        r = r + ring * u(net, I, "Écart des cercles")
    else:
        t = ((i + (.5 if sort == FLOWER else 0)) / (n - (0 if sort == FLOWER else 1)).least(1)).root()
        a, r = turn + (i * GOLD if sort == FLOWER else t * N(net, I["Tours"]) * TAU), r * t
    return a.sin() * r, a.cos() * r, -a


def rows(net, I, i, sort, centre):
    one = N(net, I["Copies"]).round()
    x, k = u(net, I, "Écart X"), i % one
    c = (one - 1) * .5 if centre else 0
    if sort == LINE:
        return (k - c) * x, (k - c) * u(net, I, "Écart Y") * -1
    row = ((i + 1e-3) / one).floor()
    d = (N(net, I["Rangées"]).round() - 1) * .5 if centre else 0
    odd = row % 2
    return (k - c + (odd - (.5 if centre else 0)) * pct(net, I, "Rangées en quinconce")) * x, (row - d) * u(net, I, "Écart des rangées") * -1


def spots(net, I, sort, centre, turned, mid):
    """Un point par copie, avec sa place et son angle. mid : le milieu du calque, d'où tout se compte"""
    one = N(net, I["Copies"]).round().least(1)
    if sort == FILL:
        solid = surfaces(net, other(net, I, SOCKETS["trace"]))[0]
        area = N(net, net("GeometryNodeAttributeStatistic", {0: solid, 2: net("GeometryNodeInputMeshFaceArea").outputs[0]}, data_type="FLOAT", domain="FACE").outputs["Sum"]).least(1e-6)
        pts = net("GeometryNodeDistributePointsOnFaces", {0: solid, "Distance Min": ((area / one).root() * .82).v, "Density Max": (one * 12 / area).v, "Seed": I["Tirage"]}, distribute_method="POISSON").outputs[0]
        p = net.vec("SUBTRACT", net.vec("MULTIPLY", position(net), (1, 1, 0)), mid)
        return store(net, keep(net, pts, "ak_cl_p", p), "ak_cl_a", 0.0, domain="POINT")
    count = one * (N(net, I["Rangées"]).round().least(1) if sort == GRID else N(net, I["Cercles"]).round().least(1) if sort == RING else 1)
    pts = net("GeometryNodePoints", {0: count.most(MOST).v}).outputs[0]
    i = N(net, net("GeometryNodeInputIndex").outputs[0])
    if sort == PATH:
        lines = surfaces(net, other(net, I, SOCKETS["trace"]))[1]
        ring = N(net, net("GeometryNodeAttributeStatistic", {0: lines, 2: net("GeometryNodeInputSplineCyclic").outputs[0]}, data_type="FLOAT", domain="CURVE").outputs["Mean"]).over(.5)
        a, b = pct(net, I, "Début"), pct(net, I, "Fin")
        whole = ring * abs(b - a).over(.9999)           # un tracé fermé parcouru en entier : pas deux copies au même endroit
        t = a + (b - a) * i / (one - 1 + whole).least(1) + pct(net, I, "Avancer le long du tracé")
        loop = t.fract()
        t = loop + (1 - loop) * loop.under(1e-6) * t.over(.5)      # tout au bout, et non revenu au début
        s = net("GeometryNodeSampleCurve", {"Curves": lines, "Factor": t.v}, mode="FACTOR", use_all_curves=True).outputs
        p, (tx, ty) = net.vec("SUBTRACT", net.vec("MULTIPLY", s["Position"], (1, 1, 0)), mid), xy(net, s["Tangent"])
        angle = ty.op("ARCTAN2", tx)
    elif sort in (LINE, GRID):
        x, y = rows(net, I, i, sort, centre)
        p, angle = net.xyz(x.v, y.v), N(net, 0.0)
    else:
        x, y, angle = around(net, I, i, count, sort)
        p = net.xyz(x.v, y.v)
    return store(net, keep(net, pts, "ak_cl_p", p), "ak_cl_a", angle.v if turned and sort not in (LINE, GRID) else 0.0, domain="POINT")


# ---------------------------------------------------------------- quand elles arrivent, comment elles bougent
def order(net, pts, i, last, draw, way):
    """Le rang de chaque copie, de 0 à 1"""
    if way in (0, 1):
        return i / last if way == 0 else 1 - i / last
    if way == 6:
        return draw()
    p = xy(net, vector(net, "ak_cl_p"))
    v = p[0] if way == 4 else -p[1] if way == 5 else far(net, pts)
    s = net("GeometryNodeAttributeStatistic", {0: pts, 2: v.v}, data_type="FLOAT", domain="POINT").outputs
    k = (v - N(net, s["Min"])) / N(net, s["Range"]).least(1e-5)
    return 1 - k if way == 3 else k


def far(net, pts):
    """La distance de chaque copie au milieu de toutes"""
    p = vector(net, "ak_cl_p")
    b = [net("GeometryNodeAttributeStatistic", {0: pts, 2: v.v}, data_type="FLOAT", domain="POINT").outputs for v in xy(net, p)]
    c = net.xyz(*(((N(net, s["Min"]) + N(net, s["Max"])) * .5).v for s in b))
    return N(net, net.vec("LENGTH", net.vec("SUBTRACT", p, c)))


def come(net, I, k):
    """L'arrivée d'une copie de rang k : 0 pas encore là, 1 posée. Avec du rebond, elle dépasse sa place avant d'y revenir"""
    e = pct(net, I, "Étalement").most(.98)
    w = ((pct(net, I, "Avancement") - k * e) / (1 - e)).least(0).most(1)
    left = 1 - w
    return 1 - left * left * left * (w * math.pi * 3.2 * pct(net, I, "Rebond")).cos(), w


def pose(net, pts, I, opts):
    """Range dans chaque point la place, l'angle, l'échelle, l'opacité et la couleur de sa copie"""
    i = N(net, net("GeometryNodeInputIndex").outputs[0])
    n = N(net, net("GeometryNodeAttributeDomainSize", {0: pts}, component="POINTCLOUD").outputs["Point Count"])
    last = (n - 1).least(1)
    draw = dice(net, I["Tirage"], net("GeometryNodeInputIndex").outputs[0], 3)
    t = i / last
    x, y = xy(net, vector(net, "ak_cl_p"))
    s = pct(net, I, "Taille des copies") * (1 + t * (pct(net, I, "Échelle de la dernière") - 1))
    a = N(net, named(net, "ak_cl_a")) - N(net, I["Rotation de la dernière"]).rad() * t
    o = 1 + t * (pct(net, I, "Opacité de la dernière") - 1)
    if opts["teinte"]:
        pts = store(net, pts, TONE, (t if opts["teinte"] == 1 else order(net, pts, i, last, draw, 2 if opts["teinte"] == 2 else 6)).v, domain="POINT")
    spread = u(net, I, "Place au hasard")
    jx, jy = draw(-1.0) * spread, draw(-1.0) * spread
    a = a + draw(-1.0) * N(net, I["Rotation au hasard"]).rad()
    s = s * (1 - draw() * pct(net, I, "Échelle au hasard"))
    o = o * (1 - draw() * pct(net, I, "Opacité au hasard"))
    run = far(net, pts) if opts["wsens"] else x
    up = ((run / u(net, I, "Longueur de la vague").least(.05) - N(net, net("GeometryNodeInputSceneTime").outputs["Seconds"]) * N(net, I["Vagues par seconde"])) * TAU).sin()
    jy, a = jy + up * u(net, I, "Hauteur de la vague"), a - up * N(net, I["Rotation dans la vague"]).rad()
    s = s * (1 - (1 - up) * .5 * pct(net, I, "Échelle dans la vague"))
    f, w = come(net, I, order(net, pts, i, last, draw, opts["ordre"]))
    out = 1 - f
    s = s * (1 - out * (1 - pct(net, I, "Échelle avant")))
    a = a - out * N(net, I["Rotation avant"]).rad()
    o = o * (1 - (1 - w) * (1 - pct(net, I, "Opacité avant")))
    near = 1 - out * pct(net, I, "Partir du centre")
    x, y = (x + jx) * near + out * u(net, I, "Position X avant"), (y + jy) * near - out * u(net, I, "Position Y avant")
    z = (i / last if opts["pile"] else 1 - i / last) * (n * .0004).most(.04)
    pts = store(net, pts, SEEN, o.least(0).most(1).v, domain="POINT")
    pts = store(net, pts, "ak_cl_a", a.v, domain="POINT")
    pts = store(net, pts, "ak_cl_s", s.least(.0001).v, domain="POINT")
    return keep(net, pts, "ak_cl_p", net.xyz(x.v, y.v, z.v))      # en dernier : les autres lisent la place d'avant


def late(net, I, i):
    """→ la plus grande échelle du calque, qui donne la mesure des écarts ; et la place qu'avait le calque un peu plus tôt, vue d'où il est maintenant ; un peu plus à chaque copie"""
    tr = net("GeometryNodeObjectInfo", {0: I["Dossier"]}, transform_space="ORIGINAL").outputs["Geometry"]
    last = N(net, net("GeometryNodeAttributeDomainSize", {0: tr}, component="MESH").outputs["Point Count"]) - 1
    first = net("GeometryNodeSampleIndex", {0: tr, 1: named(net, "ak_image"), 2: 0}, data_type="FLOAT", domain="POINT").outputs[0]
    now, place = N(net, net("GeometryNodeInputSceneTime").outputs["Frame"]) - N(net, first), named(net, "ak_place", "FLOAT4X4")
    at = lambda f: net("GeometryNodeSampleIndex", {0: tr, 1: place, 2: f.round().most(last).least(0).v}, data_type="FLOAT4X4", domain="POINT").outputs[0]
    big = net("GeometryNodeAttributeStatistic", {0: tr, 2: xy(net, net("FunctionNodeSeparateTransform", {0: place}).outputs["Scale"])[0].v}, data_type="FLOAT", domain="POINT").outputs["Max"]
    return big, net("FunctionNodeInvertMatrix", {0: at(now)}).outputs[0], at(now - i * N(net, I["Retard en images"]))


def body(opts, others):
    """opts : les listes, qui changent le montage. others : les autres dessins choisis"""
    mul = lambda net, a, b: net("FunctionNodeMatrixMultiply", {0: a, 1: b}).outputs[0]
    move = lambda net, v: net("FunctionNodeCombineTransform", {"Translation": v}).outputs[0]

    def run(net, geo, I):
        mid = net.vec("MULTIPLY", middle(net, geo), (1, 1, 0))
        pts = pose(net, spots(net, I, opts["dispo"], not opts["centre"], opts["oriente"], mid), I, opts)
        i = N(net, net("GeometryNodeInputIndex").outputs[0])
        k = (dice(net, I["Tirage"], net("GeometryNodeInputIndex").outputs[0], 60)() * (len(others) + 1)).floor() if opts["melange"] else i % (len(others) + 1)
        pts = store(net, store(net, pts, "ak_cl_k", k.v, domain="POINT"), "ak_cl_n", i.v, domain="POINT")
        out = []
        for m, src in enumerate([geo] + [other(net, I, SOCKETS[q]) for q in others]):
            c = middle(net, src) if m else mid
            who = (abs(N(net, named(net, "ak_cl_k")) - m)).under(.5)
            g = net("GeometryNodeInstanceOnPoints", {"Points": pts, "Selection": who.v, "Instance": src}).outputs[0]
            g = keep(net, g, MID, c, "INSTANCE")
            s = named(net, "ak_cl_s")
            turn = net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, named(net, "ak_cl_a"))}).outputs[0]
            own = net("FunctionNodeCombineTransform", {"Rotation": turn, "Scale": net.xyz(s, s, 1.0)}).outputs[0]
            d = vector(net, "ak_cl_p")
            if opts["suite"]:                           # chaque copie refait, à sa place, le mouvement du calque
                big, back, then = late(net, I, N(net, named(net, "ak_cl_n")))
                T = mul(net, mul(net, mul(net, back, move(net, net.vec("MULTIPLY", d, net.xyz(big, big, 1.0)))), then), mul(net, move(net, mid), mul(net, own, move(net, net.vec("MULTIPLY", c, (-1, -1, -1))))))
            else:
                T = mul(net, move(net, net.vec("ADD", mid, d)), mul(net, own, move(net, net.vec("MULTIPLY", c, (-1, -1, -1)))))
            out.append(net("GeometryNodeSetInstanceTransform", {0: g, "Transform": T}).outputs[0])
        g = join(net, *out)
        for name in ("ak_cl_p", "ak_cl_a", "ak_cl_s", "ak_cl_k", "ak_cl_n"):
            g = net("GeometryNodeRemoveAttribute", {0: g, "Name": name}).outputs[0]
        return g
    return run


def recipe(o, i, name):
    """→ (corps, nom du groupe)"""
    from .cloneur_table import LISTS
    from .fx_pile import prop
    opts = {k: int(o.get(prop(i, k), 0)) for k in LISTS}
    if opts["dispo"] in (PATH, FILL) and not given(o, i, "trace"):       # pas encore de tracé choisi
        opts["dispo"] = RING
    others = [k for k in LAYERS[1:] if given(o, i, k)]
    return body(opts, others), f"{name} " + "".join(str(int(v)) for v in opts.values()) + "".join(k[-1] for k in others)


def given(o, i, k):
    import bpy
    from .fx_pile import prop
    x = o.get(prop(i, k))
    return x if isinstance(x, bpy.types.Object) and x != o else None


# ---------------------------------------------------------------- dans la matière
def shade(net, name):
    return net("ShaderNodeAttribute", attribute_type="INSTANCER", attribute_name=name).outputs["Fac"]
