"""L'effet Particules, assemblé : qui est né, d'où, à quelle vitesse, où il en est, ses enfants, puis le dessin.
Le même calcul donne toujours la même image : on saute où l'on veut dans la timeline, et le rendu n'a rien à précalculer."""
import math
from . import fx_grains_choc, fx_grains_dessin, fx_grains_trace, fx_grains_vie
from .fx_geo import join, position, split
from .fx_grains_table import KIND, LISTS, PARAMS
from .fx_grains_vol import Air, add, aim, blend, fly, num, pick, put, scale, vector
from .fx_pieces import dice, named
from .fx_plus import N, xy

MORE = {KIND: ()}
EPS, POOL = 1e-3, 4000                                  # réservoir de points posés sur le calque
SOCKETS = ("Dossier", "Calque", "Mur", "Émetteur")      # les calques que lit l'effet
SOLO = [q for q in PARAMS if q[2] == "nombre" and q[0] not in LISTS]


# ---------------------------------------------------------------- l'heure et les naissances
def clock(net, tr, names):
    """La valeur, maintenant, de ce que la trace a compté"""
    size = N(net, net("GeometryNodeAttributeDomainSize", {0: tr}, component="MESH").outputs["Point Count"])
    get = lambda name, at, kind="FLOAT": net("GeometryNodeSampleIndex", {0: tr, 1: named(net, name, kind), 2: at}, data_type=kind, domain="POINT", clamp=True).outputs[0]
    at = (N(net, net("GeometryNodeInputSceneTime").outputs["Frame"]) - N(net, get("g_img", 0))).least(0).most(size - 1)
    low, out = (at + EPS).floor(), []
    part = (at - low).least(0)
    for n in names:
        kind = "FLOAT_VECTOR" if n == "g_w" else "FLOAT"
        a, b = (get(n + k, low.v, kind) for k in "01")
        out.append(blend(net, part, a, b) if n == "g_w" else N(net, a) * (1 - part) + N(net, b) * part)
    return out, get("g_cadre", 0)


def born(net, I, tr, T, extra):
    """Un point par grain encore utile, avec son numéro, son âge et sa durée de vie"""
    pts = net("GeometryNodeMeshToPoints", {0: tr}, mode="VERTICES").outputs[0]
    a, b = (num(net, "g_n0") + EPS).floor(), (num(net, "g_n1") + EPS).floor()
    bad = (b - a).under(.5) + (T - num(net, "g_t1") - num(net, "g_vie") - extra).over(0) + (num(net, "g_t0") - T).over(0)
    pts = net("GeometryNodeDeleteGeometry", {0: pts, 1: bad.over(.5).v}, domain="POINT").outputs[0]
    d = net("GeometryNodeDuplicateElements", {0: pts, 2: (b - a).round().v}, domain="POINT")
    pts = put(net, d.outputs[0], "g_no", a + N(net, d.outputs[1]))
    no = num(net, "g_no")
    part = ((no + 1 - num(net, "g_n0")) / (num(net, "g_n1") - num(net, "g_n0")).least(1e-6)).least(0).most(1) * (1 - num(net, "g_salve"))
    pts = put(net, pts, "g_part", part)
    pts = put(net, pts, "g_tb", num(net, "g_t0") + (num(net, "g_t1") - num(net, "g_t0")) * num(net, "g_part"))
    draw = dice(net, I["Hasard"], net.math("ROUND", no.v), 40)
    pts = put(net, pts, "g_life", num(net, "g_vie") * (1 - N(net, I["Hasard de la durée de vie"]) * .01 * draw()))
    pts = put(net, pts, "g_old", T - num(net, "g_tb"))
    old = num(net, "g_old")
    bad = old.under(-1e-5) + (old - num(net, "g_life") - extra).over(0)
    return net("GeometryNodeDeleteGeometry", {0: pts, 1: bad.over(.5).v}, domain="POINT").outputs[0], draw


# ---------------------------------------------------------------- d'où ils partent
def skin(net, I, pts, draw, source, solid, curves, picture):
    """Une place tirée au hasard sur le calque, et la couleur qu'il a là"""
    if source == 5:
        n = net("GeometryNodeCurveLength", {0: curves}).outputs[0]
        pool = net("GeometryNodeCurveToPoints", {0: curves, "Length": (N(net, n) / POOL).least(1e-4).v}, mode="LENGTH").outputs[0]
    else:
        area = net("GeometryNodeAttributeStatistic", {0: solid, 2: net("GeometryNodeInputMeshFaceArea").outputs[0]}, data_type="FLOAT", domain="FACE").outputs["Sum"]
        pool = net("GeometryNodeDistributePointsOnFaces", {0: solid, "Density": (POOL * (5 if picture else 1) / N(net, area).least(1e-6)).v, "Seed": 3}, distribute_method="RANDOM").outputs[0]
        if picture:                                     # là où l'image est transparente, rien ne naît
            t = net("GeometryNodeImageTexture", {"Image": picture[0], "Vector": named(net, picture[1], "FLOAT_VECTOR")}).outputs
            pool = put(net, pool, "g_peau", t["Color"], "FLOAT_COLOR")
            pool = net("GeometryNodeDeleteGeometry", {0: pool, 1: N(net, t["Alpha"]).under(.35).v}, domain="POINT").outputs[0]
    count = N(net, net("GeometryNodeAttributeDomainSize", {0: pool}, component="POINTCLOUD").outputs["Point Count"])
    at = (draw() * count).floor().most(count - 1).v
    get = lambda v, kind: net("GeometryNodeSampleIndex", {0: pool, 1: v, 2: at}, data_type=kind, domain="POINT", clamp=True).outputs[0]
    pts = put(net, pts, "g_home", get(position(net), "FLOAT_VECTOR"), "FLOAT_VECTOR")
    return put(net, pts, "g_peau", get(named(net, "g_peau", "FLOAT_COLOR"), "FLOAT_COLOR") if picture and source == 4 else named(net, "g_couleur", "FLOAT_COLOR"), "FLOAT_COLOR")


def shape(net, pts, draw, source):
    """Une place dans l'émetteur dessiné : point, boîte, disque ou anneau"""
    w, h = num(net, "g_large"), num(net, "g_haut")
    x = y = z = N(net, 0.0)
    if source == 1:
        x, y, z = w * draw(-.5, .5), h * draw(-.5, .5), num(net, "g_prof") * draw(-.5, .5)
    elif source:
        t, r = draw(-math.pi, math.pi), draw().root() if source == 2 else 1
        x, y = t.cos() * r * w * .5, t.sin() * r * h * .5
    pts = put(net, pts, "g_home", net.xyz((x + num(net, "g_ex")).v, (y - num(net, "g_ey")).v, z.v), "FLOAT_VECTOR")
    return put(net, pts, "g_peau", named(net, "g_couleur", "FLOAT_COLOR"), "FLOAT_COLOR")


def thrown(net, I, pts, draw, pose, now):
    """La place et la vitesse de départ dans la compo, et ce que la gravité et le vent ont fait depuis"""
    _T, An, Bn, Wn = now
    m = [named(net, n, "FLOAT4X4") for n in ("g_m0", "g_m1")]
    put_at = lambda v, k: net("FunctionNodeTransformPoint", {"Vector": v, "Transform": m[k]}).outputs[0]
    home, part = vector(net, "g_home"), num(net, "g_part")
    pts = put(net, pts, "g_p0", blend(net, part, put_at(home, 0), put_at(home, 1)), "FLOAT_VECTOR")
    core = (0.0, 0.0, 0.0) if pose["source"] in (4, 5) else net.xyz(num(net, "g_ex").v, (num(net, "g_ey") * -1).v)
    pts = put(net, pts, "g_mid", blend(net, part, put_at(core, 0), put_at(core, 1)), "FLOAT_VECTOR")
    step = (num(net, "g_t1") - num(net, "g_t0")).least(1e-6)
    drift = scale(net, net.vec("SUBTRACT", put_at(home, 1), put_at(home, 0)), num(net, "g_herite") * .01 / step)
    way = aim(net, I, pose["sens"], draw, net.vec("SUBTRACT", vector(net, "g_p0"), vector(net, "g_mid")), m[0])
    speed = num(net, "g_elan") * (1 - N(net, I["Hasard de la vitesse"]) * .01 * draw())
    pts = put(net, pts, "g_v0", add(net, scale(net, way, speed), drift), "FLOAT_VECTOR")
    old, d = num(net, "g_old").least(1e-3), step * part
    a = num(net, "g_a0") * (1 - part) + num(net, "g_a1") * part
    b = num(net, "g_b0") + num(net, "g_a0") * d + (num(net, "g_a1") - num(net, "g_a0")) * part * d * .5
    pts = put(net, pts, "g_g", (Bn - b - a * old) * 2 / (old * old))
    w = net.vec("SUBTRACT", Wn, blend(net, part, vector(net, "g_w0"), vector(net, "g_w1")))
    pts = put(net, pts, "g_w", scale(net, w, 1 / old), "FLOAT_VECTOR")
    return put(net, pts, "g_size", num(net, "g_taille"))


# ---------------------------------------------------------------- les enfants
def children(net, I, pts, moved, pose, walk):
    """pts : les parents avant de bouger ; moved : les mêmes, en place. Rend les enfants en place, avec leur âge"""
    mode, many, span = pose["enfants"], N(net, I["Enfants par grain"]), N(net, I["Vie des enfants (secondes)"])
    old, life = num(net, "g_old"), num(net, "g_life")
    if mode == 1:                                       # semés le long du chemin : on refait le chemin jusqu'à la naissance de chacun
        d = net("GeometryNodeDuplicateElements", {0: pts, 2: ((span * many).op("CEIL") + 1).most(400).v}, domain="POINT")
        k = N(net, d.outputs[1])
        geo = put(net, d.outputs[0], "g_rang", (old.most(life) * many).floor() - k)
        geo = put(net, geo, "g_ne", num(net, "g_rang") / many.least(1e-3))
        bad = num(net, "g_rang").under(-.5) + (old - num(net, "g_ne") - span).over(0)
        geo = net("GeometryNodeDeleteGeometry", {0: geo, 1: bad.over(.5).v}, domain="POINT").outputs[0]
        geo = walk(geo, num(net, "g_ne"))
    else:
        moment = num(net, "g_hit") if mode == 2 else life
        geo = put(net, moved, "g_ne", moment)
        bad = num(net, "g_ne").under(0) + (num(net, "g_ne") - old).over(0) + (num(net, "g_ne") - life).over(1e-4)
        geo = net("GeometryNodeDeleteGeometry", {0: geo, 1: bad.over(.5).v}, domain="POINT").outputs[0]
        if mode == 2:
            geo = net("GeometryNodeSetPosition", {0: geo, "Position": vector(net, "g_ph")}).outputs[0]
        d = net("GeometryNodeDuplicateElements", {0: geo, 2: many.round().v}, domain="POINT")
        geo = put(net, d.outputs[0], "g_rang", N(net, d.outputs[1]))
    geo = put(net, geo, "g_who", num(net, "g_no") * 499 + num(net, "g_rang") % 499)
    draw = dice(net, I["Hasard"], net.math("ROUND", num(net, "g_who").v), 90)
    geo = put(net, geo, "g_age", num(net, "g_old") - num(net, "g_ne"))
    c, air = num(net, "g_age"), Air(net, I)
    t, lift, S = draw(-math.pi, math.pi), num(net, "g_relief") * .01 * draw(-math.pi / 2, math.pi / 2), air.run(c)
    way = net.xyz((t.cos() * lift.cos()).v, (t.sin() * lift.cos()).v, lift.sin().v)
    g = N(net, I["Gravité des enfants"]) * -.01
    speed = N(net, I["Vitesse des enfants"]) * .01 * draw(.25, 1.0)
    geo = put(net, geo, "g_v", add(net, scale(net, way, speed * air.fade(c)), net.xyz(0.0, (g * S).v)), "FLOAT_VECTOR")
    geo = net("GeometryNodeSetPosition", {0: geo, "Offset": add(net, scale(net, way, speed * S), net.xyz(0.0, (g * air.fall(c, S)).v))}).outputs[0]
    geo = put(net, geo, "g_tour", span * (1 - draw() * .35))
    return net("GeometryNodeDeleteGeometry", {0: geo, 1: num(net, "g_tour").under(c).v}, domain="POINT").outputs[0], draw, c / num(net, "g_tour")


# ---------------------------------------------------------------- l'ensemble
def body(pose, vie, picture, far, floor):
    """pose : {liste: choix} ; vie : ses courbes ; picture : (image, dépliage) du calque ; far : part d'un autre calque ; floor : rebondit sur le sol"""
    def make(net, geo, I):
        main, solid, curves, halos = split(net, geo, I["Matière"])
        if far and pose["source"] in (4, 5):
            g = net("GeometryNodeObjectInfo", {0: I["Émetteur"]}, transform_space="ORIGINAL").outputs["Geometry"]
            _m, solid, curves, _h = split(net, g, I["Matière"])
        tr = net("GeometryNodeObjectInfo", {0: I["Dossier"]}, transform_space="ORIGINAL").outputs["Geometry"]
        now, I["Demi-hauteur"] = clock(net, tr, ("g_t", "g_a", "g_b", "g_w"))
        T = now[0]
        kids = pose["enfants"] if pose["enfants"] != 2 or pose["choc"] else 0
        extra = N(net, I["Vie des enfants (secondes)"]) if kids else N(net, 0.0)
        pts, draw = born(net, I, tr, T, extra)
        pts = skin(net, I, pts, draw, pose["source"], solid, curves, picture) if pose["source"] in (4, 5) else shape(net, pts, draw, pose["source"])
        pts = thrown(net, I, pts, draw, pose, now)
        walk = (lambda q, a: fx_grains_choc.walk(net, I, q, a, pose["choc"], floor)) if pose["choc"] else lambda q, a: fly(net, I, q, a)
        moved = walk(pts, num(net, "g_old").most(num(net, "g_life")))
        gone = (num(net, "g_old") - num(net, "g_life")).over(0)
        if pose["choc"] == fx_grains_choc.DISPARAITRE:
            gone = gone + num(net, "g_fini")
        out = net("GeometryNodeDeleteGeometry", {0: moved, 1: gone.over(.5).v}, domain="POINT").outputs[0]
        out = fx_grains_dessin.looks(net, I, out, pose, draw, num(net, "g_age") / num(net, "g_life").least(1e-4), vie)
        if kids:
            q, throw, ratio = children(net, I, pts, moved, pose, walk)
            out = join(net, fx_grains_dessin.looks(net, I, q, pose, throw, ratio, vie, True), out)
        out = fx_grains_dessin.draw(net, I, out, pose)
        me = net("GeometryNodeObjectInfo", {0: net("GeometryNodeSelfObject").outputs[0]}, transform_space="ORIGINAL").outputs["Transform"]
        back = net("FunctionNodeInvertMatrix", {0: me}).outputs[0]
        out = net("GeometryNodeTransform", {0: out, "Mode": "Matrix", "Transform": back}).outputs[0]
        out = net("GeometryNodeSetPosition", {0: out, "Offset": (0.0, 0.0, .0006)}).outputs[0]
        return join(net, *([main] if pose["fond"] else []), out, halos)
    return make


def lists(o, i):
    return {k: int(fx_grains_trace.value(o, i, k)) for k in LISTS}


def recipe(o, i, kind, name, letters):
    """→ (corps, nom du groupe). Le nom dit tout ce qui change les nœuds : deux effets pareils ne se partagent que s'ils ont la même vie"""
    from .fx_noeuds import image_node
    pose, vie, src = lists(o, i), fx_grains_vie.tree(o, i), fx_grains_trace.source(o, i)
    fx_grains_trace.now(o, i)
    pic = image_node(src) if src.type == "MESH" and src.data.uv_layers.active else None
    picture = (pic.image, src.data.uv_layers.active.name) if pic else None
    floor = fx_grains_trace.value(o, i, "mur") is None
    code = "-".join(str(v) for v in pose.values()) + ("-sol" if floor else "") + ("-loin" if src != o else "")
    return body(pose, vie, picture, src != o, floor), f"{name} ({code}{', ' + picture[0].name if picture else ''}, {vie.name})"
