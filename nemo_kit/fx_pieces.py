"""Briser en morceaux et Particules. Rien n'est simulé d'image en image : chaque morceau, chaque grain sait où il est à l'instant demandé.
On peut donc sauter n'importe où dans la timeline, revenir en arrière et rendre sans rien précalculer."""
import math
from .comp import PX
from .fx_geo import border, join, letter, position, split
from .fx_plus import N, dist, u, xy

SHARDS = ("Éclats", "Triangles", "Carreaux", "Briques")
FROM = ("Toute la surface", "Le contour", "Le centre")
LOOKS = ("Ronds", "Carrés", "Étoiles", "Traits", "Un calque")
CELL, MID, AGE, GONE = "ak_eclat", "ak_eclat_c", "ak_age", "ak_eteint"
PIECES, GRAINS, POOL = 3000, 20000, 3000                # au plus


def named(net, name, kind="FLOAT"):
    return net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type=kind).outputs["Attribute"]


def store(net, geo, name, v, kind="FLOAT", domain="FACE"):
    return net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": name, "Value": v}, data_type=kind, domain=domain).outputs[0]


def dice(net, seed, who, n):
    """→ tirage(petit, grand) : un nombre au hasard par morceau, toujours le même pour le même morceau"""
    k = [n]

    def draw(lo=0.0, hi=1.0):
        k[0] += 1
        return N(net, net("FunctionNodeRandomValue", {"Min": lo, "Max": hi, "ID": who, "Seed": net.math("ADD", seed, k[0] * 101.0)}, data_type="FLOAT").outputs["Value"])
    return draw


# ---------------------------------------------------------------- fragmenter
def cells(net, I, sort, lo, hi):
    """Le découpage : un maillage qui déborde du calque, un morceau par face"""
    size, irr = N(net, I["Taille des morceaux"]).least(2) / PX, (N(net, I["Irrégularité"]) * .01).least(0).most(1)
    (x0, y0), (x1, y1) = lo, hi
    w, h = (x1 - x0).least(1e-3), (y1 - y0).least(1e-3)
    size = size.least((w * h / PIECES).root())
    wide = size * (1.6 if sort == "Briques" else 1.0)
    tall = size * (.8 if sort == "Briques" else 1.0)
    nx, ny = (w / wide).op("CEIL") + 4, (h / tall).op("CEIL") + 4
    g = net("GeometryNodeMeshGrid", {0: (nx * wide).v, 1: (ny * tall).v, 2: (nx + 1).v, 3: (ny + 1).v}).outputs[0]
    mid = net.xyz(((x0 + x1) * .5).v, ((y0 + y1) * .5).v)
    if sort == "Briques":
        g = net("GeometryNodeSplitEdges", {0: g}).outputs[0]
        row = N(net, net("GeometryNodeFieldOnDomain", {0: xy(net, position(net))[1].v}, data_type="FLOAT", domain="FACE").outputs[0]) / tall
        odd = ((row - .25).round() % 2).round()
        return net("GeometryNodeSetPosition", {0: g, "Offset": net.vec("ADD", mid, net.xyz((odd * wide * .5).v))}).outputs[0]
    draw = dice(net, I["Hasard des formes"], net("GeometryNodeInputIndex").outputs[0], 0)
    k = size * irr * (.42 if sort != "Éclats" else .7)
    g = net("GeometryNodeSetPosition", {0: g, "Offset": net.vec("ADD", mid, net.xyz((draw(-1.0) * k).v, (draw(-1.0) * k).v))}).outputs[0]
    if sort != "Carreaux":
        g = net("GeometryNodeTriangulate", {0: g}).outputs[0]
    return net("GeometryNodeDualMesh", {0: g}).outputs[0] if sort == "Éclats" else g


def arrange(net, around, *curves):
    """Toutes les faces que ces tracés découpent en se croisant. Des cadres emboîtés entourent le tout : quel que soit le sens des tracés, le remplissage ne voit jamais un trou ; on retire ensuite ce qui dépasse"""
    b = net("GeometryNodeBoundBox", {0: around}).outputs
    w, h = xy(net, net.vec("SUBTRACT", b["Max"], b["Min"]))
    frames = [net("GeometryNodeCurvePrimitiveQuadrilateral", {"Width": (w + k * .02).v, "Height": (h + k * .02).v}).outputs[0] for k in range(1, 7)]
    frames = net("GeometryNodeSetPosition", {0: join(net, *frames), "Offset": net.vec("MULTIPLY", net.vec("ADD", b["Min"], b["Max"]), (.5, .5, 0.0))}).outputs[0]
    f = net("GeometryNodeFillCurve", {0: join(net, *curves, frames)})
    f.inputs["Fill Rule"].default_value = "Non-Zero"
    return f.outputs[0]


def ribbon(net, curve, thick):
    """Un trait d'épaisseur égale, même dans les pentes : un rectangle par segment, un rond par point"""
    m = net("GeometryNodeCurveToMesh", {0: curve}).outputs[0]
    ends = net("GeometryNodeInputMeshEdgeVertices").outputs
    x, y = xy(net, net.vec("SUBTRACT", ends["Position 2"], ends["Position 1"]))
    m = store(net, m, "ak_l", (x * x + y * y).root().v, domain="EDGE")
    m = store(net, m, "ak_an", y.op("ARCTAN2", x + 1e-9).v, domain="EDGE")
    turn = net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, named(net, "ak_an"))}).outputs[0]
    bars = net("GeometryNodeInstanceOnPoints", {"Points": net("GeometryNodeMeshToPoints", {0: m}, mode="EDGES").outputs[0], "Instance": net("GeometryNodeMeshGrid", {0: 1.0, 1: 1.0, 2: 2, 3: 2}).outputs[0], "Rotation": turn, "Scale": net.xyz(named(net, "ak_l"), thick.v, 1.0)}).outputs[0]
    dots = net("GeometryNodeInstanceOnPoints", {"Points": net("GeometryNodeMeshToPoints", {0: m}, mode="VERTICES").outputs[0], "Instance": net("GeometryNodeMeshCircle", {"Vertices": 16, "Radius": .5}, fill_type="NGON").outputs[0], "Scale": net.xyz(thick.v, thick.v, 1.0)}).outputs[0]
    return join(net, bars, dots)


def cut(net, solid, grid, mat, uv, letters):
    """La surface, coupée le long du découpage"""
    solid = store(net, solid, "ak_z", net("ShaderNodeSeparateXYZ", {0: position(net)}).outputs[2], domain="POINT")      # un contour est posé un peu devant : tout se coupe à plat, chacun retrouve ensuite sa hauteur
    solid = net("GeometryNodeSetPosition", {0: solid, "Position": net.vec("MULTIPLY", position(net), (1.0, 1.0, 0.0))}).outputs[0]
    line = net("GeometryNodeMeshToCurve", {0: solid, 1: border(net)}).outputs[0]
    loops = net("GeometryNodeMeshToCurve", {0: net("GeometryNodeSplitEdges", {0: grid}).outputs[0]}).outputs[0]
    f = arrange(net, grid, line, loops)
    far = net("GeometryNodeProximity", {0: solid}, target_element="FACES").outputs["Distance"]
    none = N(net, net("GeometryNodeAttributeDomainSize", {0: solid}, component="MESH").outputs["Face Count"]).under(.5)      # loin de rien : une distance nulle
    f = net("GeometryNodeDeleteGeometry", {0: f, 1: (N(net, far).over(2e-4) + none).over(.5).v}, domain="FACE").outputs[0]
    near = lambda src, name, kind: net("GeometryNodeSampleNearestSurface", {"Mesh": src, "Value": named(net, name, kind), "Sample Position": position(net)}, data_type=kind).outputs[0]
    f = store(net, f, CELL, near(grid, CELL, "FLOAT"))
    f = store(net, f, MID, near(grid, MID, "FLOAT_VECTOR"), "FLOAT_VECTOR")
    f = store(net, f, "ak_z", near(solid, "ak_z", "FLOAT"), domain="CORNER")
    if uv:
        f = store(net, f, uv, near(solid, uv, "FLOAT_VECTOR"), "FLOAT2", "CORNER")
    if letters:
        f = letter(net, f, solid)
    f = net("GeometryNodeSetMaterial", {"Geometry": f, "Material": mat}).outputs[0]
    # une arête entre deux morceaux : la moyenne des carrés y diffère du carré de la moyenne. Le numéro est coupé en deux petits nombres, pour rester exact
    c, gap = N(net, named(net, CELL)).round(), None
    for k, v in enumerate((c % 64, (c / 64 + 1e-4).floor())):
        f = store(net, store(net, f, f"ak_t{k}", v.v), f"ak_t{k}{k}", (v * v).v)
        m, q = N(net, named(net, f"ak_t{k}")), N(net, named(net, f"ak_t{k}{k}"))
        gap = q - m * m if gap is None else gap + q - m * m
    f = net("GeometryNodeSplitEdges", {0: f, 1: net("GeometryNodeFieldOnDomain", {0: gap.over(.1).v}, data_type="FLOAT", domain="EDGE").outputs[0]}).outputs[0]
    for n in ("ak_t0", "ak_t00", "ak_t1", "ak_t11"):
        f = net("GeometryNodeRemoveAttribute", {0: f, "Name": n}).outputs[0]
    return net("GeometryNodeSetPosition", {0: f, "Offset": net.xyz(0.0, 0.0, named(net, "ak_z"))}).outputs[0]


def shatter(sort, uv, letters):
    def body(net, geo, I):
        _main, solid, _curves, halos = split(net, geo, I["Matière"])
        b = net("GeometryNodeBoundBox", {0: solid}).outputs
        grid = cells(net, I, sort, xy(net, b["Min"]), xy(net, b["Max"]))
        grid = store(net, grid, CELL, net("GeometryNodeInputIndex").outputs[0])
        grid = store(net, grid, MID, position(net), "FLOAT_VECTOR")
        rest, parts = solid, []
        for m in ("Matière 2", "Matière 3"):            # contours et relief gardent leur couleur
            q = net("GeometryNodeSeparateGeometry", {0: rest, 1: net("GeometryNodeMaterialSelection", {0: I[m]}).outputs[0]}, domain="FACE").outputs
            rest = q[1]
            parts.append(cut(net, q[0], grid, I[m], None, letters))
        out = join(net, cut(net, rest, grid, I["Matière"], uv, letters), *parts)

        t0 = N(net, I["Temps"])
        cen, who = named(net, MID, "FLOAT_VECTOR"), net.math("ROUND", named(net, CELL))
        draw = dice(net, I["Hasard des formes"], who, 10)
        cx, cy = xy(net, cen)
        dx, dy = cx - u(net, I, "Impact X"), cy + u(net, I, "Impact Y")
        d = dist(dx, dy).least(1e-4)
        wave = N(net, I["Vitesse de l'onde"]) / PX
        t = (t0 - wave.over(1e-4) * d / wave.least(1e-4)).least(0) * N(net, I["Vitesse"]) * .01
        chance = N(net, I["Désordre"]) * .01
        push = u(net, I, "Force") * (1 - chance * draw())
        side = draw(-math.pi, math.pi)
        ox = (dx / d + side.cos() * chance * .6) * push * t
        oy = (dy / d + side.sin() * chance * .6) * push * t - u(net, I, "Gravité") * t * t * .5
        turn = N(net, I["Rotation"]).rad() * t * draw(-1.0)
        axis = net.xyz((draw(-1.0)).v, (draw(-1.0)).v, .6)
        q = net("FunctionNodeAxisAngleToRotation", {"Axis": axis, "Angle": turn.v}).outputs[0]
        life = N(net, I["Disparition"])
        k = 1 - life.over(1e-3) * (t / life.least(1e-3)).most(1)
        arm = net("FunctionNodeRotateVector", {"Vector": net.vec("SUBTRACT", position(net), cen), "Rotation": q}).outputs[0]
        x, y = xy(net, arm)
        out = net("GeometryNodeSetPosition", {0: out, "Position": net.xyz((cx + x * k + ox).v, (cy + y * k + oy).v, net("ShaderNodeSeparateXYZ", {0: position(net)}).outputs[2])}).outputs[0]
        out = net("GeometryNodeDeleteGeometry", {0: out, 1: k.under(.002).v}, domain="POINT").outputs[0]
        return join(net, out, halos)
    return body


# ---------------------------------------------------------------- particules
def stamp(net, I, look):
    """Le dessin d'un grain, de taille 1"""
    if look == "Un calque":
        g = net("GeometryNodeObjectInfo", {0: I["Calque"]}, transform_space="ORIGINAL").outputs["Geometry"]
        g = net("GeometryNodeRealizeInstances", {0: g}).outputs[0]
        sep = net("GeometryNodeSeparateComponents", {0: g}).outputs
        g = join(net, net("GeometryNodeFillCurve", {0: sep["Curve"]}).outputs[0], sep["Mesh"])
        b = net("GeometryNodeBoundBox", {0: g}).outputs
        mid, (w, h) = net.vec("MULTIPLY", net.vec("ADD", b["Min"], b["Max"]), (.5, .5, .5)), xy(net, net.vec("SUBTRACT", b["Max"], b["Min"]))
        k = (1 / w.least(h).least(1e-4)).v
        return net("GeometryNodeSetPosition", {0: g, "Position": net.vec("MULTIPLY", net.vec("SUBTRACT", position(net), mid), net.xyz(k, k, k))}).outputs[0]
    if look == "Ronds":
        g = net("GeometryNodeMeshCircle", {"Vertices": 20, "Radius": .5}, fill_type="NGON").outputs[0]
    elif look == "Étoiles":
        g = net("GeometryNodeFillCurve", {0: net("GeometryNodeCurveStar", {"Points": 5, "Inner Radius": .22, "Outer Radius": .5}).outputs[0]}).outputs[0]
    else:
        g = net("GeometryNodeMeshGrid", {0: 1.0, 1: .12 if look == "Traits" else 1.0, 2: 2, 3: 2}).outputs[0]
    return net("GeometryNodeSetMaterial", {"Geometry": g, "Material": I["Matière 2"]}).outputs[0]


def particles(origin, look):
    def body(net, geo, I):
        main, solid, curves, halos = split(net, geo, I["Matière"])
        T, rate, life = N(net, I["Temps"]), N(net, I["Naissances par seconde"]).least(.01), N(net, I["Durée de vie"]).least(.01)
        stop = N(net, I["Durée d'émission"])
        until = T - stop.over(1e-3) * (T - stop).least(0)
        pts = net("GeometryNodePoints", {0: ((rate * life).op("CEIL") + 1).most(GRAINS).v}).outputs[0]
        birth = (until * rate + 1e-3).floor() - N(net, net("GeometryNodeInputIndex").outputs[0])      # numéro du grain depuis le début : son hasard le suit
        pts = store(net, pts, "ak_no", birth.v, domain="POINT")
        no = N(net, named(net, "ak_no"))
        age = T - no / rate
        bad = no.under(-.5) + age.over(life) + T.under(0)
        pts = net("GeometryNodeDeleteGeometry", {0: pts, 1: bad.over(.5).v}, domain="POINT").outputs[0]
        draw = dice(net, I["Hasard des grains"], net.math("ROUND", no.v), 40)

        # d'où ils partent : un réservoir de points posés sur le calque, chaque grain en tire un
        if origin == "Le centre":
            b = net("GeometryNodeBoundBox", {0: solid}).outputs
            home = net.vec("MULTIPLY", net.vec("ADD", b["Min"], b["Max"]), (.5, .5, .5))
        else:
            if origin == "Le contour":
                n = net("GeometryNodeCurveLength", {0: curves}).outputs[0]
                pool = net("GeometryNodeCurveToPoints", {0: curves, "Length": (N(net, n) / POOL).least(1e-4).v}, mode="LENGTH").outputs[0]
            else:
                area = net("GeometryNodeAttributeStatistic", {0: solid, 2: net("GeometryNodeInputMeshFaceArea").outputs[0]}, data_type="FLOAT", domain="FACE").outputs["Sum"]
                pool = net("GeometryNodeDistributePointsOnFaces", {0: solid, "Density": (POOL / N(net, area).least(1e-6)).v, "Seed": 3}, distribute_method="RANDOM").outputs[0]
            count = net("GeometryNodeAttributeDomainSize", {0: pool}, component="POINTCLOUD").outputs["Point Count"]
            home = net("GeometryNodeSampleIndex", {0: pool, 1: position(net), 2: (draw() * N(net, count)).floor().most(N(net, count) - 1).v}, data_type="FLOAT_VECTOR", domain="POINT", clamp=True).outputs[0]

        # la place du calque quand le grain est né, vue d'où il est maintenant
        tr = net("GeometryNodeObjectInfo", {0: I["Dossier"]}, transform_space="ORIGINAL").outputs["Geometry"]
        last = N(net, net("GeometryNodeAttributeDomainSize", {0: tr}, component="MESH").outputs["Point Count"]) - 1
        first = net("GeometryNodeSampleIndex", {0: tr, 1: named(net, "ak_image"), 2: 0}, data_type="FLOAT", domain="POINT").outputs[0]
        now = N(net, net("GeometryNodeInputSceneTime").outputs["Frame"]) - N(net, first)
        place = named(net, "ak_place", "FLOAT4X4")
        at = lambda f: net("GeometryNodeSampleIndex", {0: tr, 1: place, 2: f.round().most(last).least(0).v}, data_type="FLOAT4X4", domain="POINT").outputs[0]
        back = net("FunctionNodeInvertMatrix", {0: at(now)}).outputs[0]
        then = now - age * N(net, I["Cadence"]) * (1 - (N(net, I["Suivre le calque"]) * .01).over(.5))
        low = then.floor()
        rel = [net("FunctionNodeMatrixMultiply", {0: back, 1: at(f)}).outputs[0] for f in (low, low + 1)]
        spot = [net("FunctionNodeTransformPoint", {"Vector": home, "Transform": m}).outputs[0] for m in rel]
        spot = net("ShaderNodeMix", {0: (then - low).v, 4: spot[0], 5: spot[1]}, data_type="VECTOR").outputs[1]      # né entre deux images

        chance = N(net, I["Désordre"]) * .01
        way = N(net, I["Direction"]).rad() + N(net, I["Ouverture"]).rad() * draw(-.5, .5)
        aim = net.vec("NORMALIZE", net("FunctionNodeTransformDirection", {"Direction": net.xyz(way.sin().v, way.cos().v), "Transform": rel[0]}).outputs[0])
        down = net.vec("NORMALIZE", net("FunctionNodeTransformDirection", {"Direction": (0.0, -1.0, 0.0), "Transform": back}).outputs[0])
        speed = u(net, I, "Vitesse de départ") * (1 - chance * draw())
        drag = (N(net, I["Frein"]) * .05).least(1e-3)
        slow = (drag * age * -1).op("EXPONENT")
        run, fall = speed * (1 - slow) / drag, u(net, I, "Gravité")
        (ax, ay), (gx, gy), (sx, sy) = xy(net, aim), xy(net, down), xy(net, spot)
        t = net("ShaderNodeTexNoise", {"Vector": net.xyz((no * .731).v, (no * .173).v, (age * .9).v), "Scale": 1.0, "Detail": 1.0}, noise_dimensions="3D").outputs["Color"]
        jx, jy = ((v - .5) * 4 * u(net, I, "Turbulence") * age.most(1) for v in xy(net, t))
        x = sx + ax * run + gx * fall * age * age * .5 + jx
        y = sy + ay * run + gy * fall * age * age * .5 + jy
        vx, vy = ax * speed * slow + gx * fall * age, ay * speed * slow + gy * fall * age

        ratio = (age / life).most(1)
        pts = store(net, pts, AGE, ratio.v, domain="POINT")
        pts = net("GeometryNodeSetPosition", {0: pts, "Position": net.xyz(x.v, y.v, .0006)}).outputs[0]
        size = (u(net, I, "Taille à la naissance") * (1 - ratio) + u(net, I, "Taille à la fin") * ratio) * (1 - chance * .7 * draw())
        spin = vy.op("ARCTAN2", vx + 1e-6) if look == "Traits" else N(net, I["Rotation"]).rad() * age * draw(-1.0) * -1 + (draw(0.0, 2 * math.pi) * chance if look != "Ronds" else 0)
        turn = net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, spin.v)}).outputs[0]
        out = net("GeometryNodeInstanceOnPoints", {"Points": pts, "Instance": stamp(net, I, look), "Rotation": turn, "Scale": net.xyz(size.v, size.v, 1.0)}).outputs[0]
        out = net("GeometryNodeRealizeInstances", {0: out}).outputs[0]
        a, fade = N(net, named(net, AGE)), (N(net, I["Fondu de fin"]) * .01).least(1e-3).most(1)
        out = store(net, out, GONE, ((a - 1 + fade) / fade).least(0).v, domain="POINT")
        keep = net("FunctionNodeCompare", {0: I["Garder le calque"], 1: 50.0}, data_type="FLOAT", operation="GREATER_EQUAL").outputs[0]
        kept = net("GeometryNodeSwitch", {0: keep, 2: main}, input_type="GEOMETRY").outputs[0]
        return join(net, kept, out, halos)
    return body


# ---------------------------------------------------------------- branchement
MORE = {"shatter": ("Temps",), "particles": ("Temps", "Cadence")}      # entrées qui ne sont pas des réglages : l'heure de l'effet
# les choix des menus, dans leur ordre : ici jamais traduits
LOOKS = {"motif": ("Éclats", "Triangles", "Carreaux", "Briques"), "source": ("Toute la surface", "Le contour", "Le centre"), "dessin": ("Ronds", "Carrés", "Étoiles", "Traits", "Un calque")}


def recipe(o, i, kind, name, letters):
    """→ (corps, nom du groupe)"""
    from .fx_pile import prop
    pick = lambda k: LOOKS[k][int(o.get(prop(i, k), 0))]
    if kind == "shatter":
        uv = o.data.uv_layers.active.name if o.type == "MESH" and o.data.uv_layers.active else None
        s = pick("motif")
        return shatter(s, uv, letters), f"{name} ({s}{', ' + uv if uv else ''}{', lettres' if letters else ''})"
    a, b = pick("source"), pick("dessin")
    return particles(a, b), f"{name} ({a}, {b})"


def clock(o, m, sid, name, i, scene):
    """Le temps de l'effet : celui de la compo, moins son départ"""
    from .fx_pile import prop
    c = o.driver_add(f'modifiers["{m.name}"].properties.inputs.{sid}.value')
    for k in list(c.modifiers):
        c.modifiers.remove(k)
    d = c.driver
    d.type = "SCRIPTED"

    def var(n, ident, path, kind="OBJECT"):
        v = d.variables.new()
        v.name = n
        v.targets[0].id_type = kind
        v.targets[0].id, v.targets[0].data_path = ident, path
    var("f", scene, "render.fps", "SCENE")
    var("b", scene, "render.fps_base", "SCENE")
    if name == "Cadence":
        d.expression = "f/b"
        return
    var("a", scene, "frame_start", "SCENE")
    var("z", o, f'["{prop(i, "depart")}"]')
    d.expression = "(frame-a)*b/f-z"
