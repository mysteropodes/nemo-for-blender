"""Duplicateur animé en 3D : la profondeur de chaque copie, la sphère, l'hélice, un tracé ou un volume suivis pour de bon, l'ensemble qui tourne.
Un calque se met à l'échelle en largeur et en hauteur, pas en profondeur : tout se calcule comme s'il l'était partout pareil, et la différence se rattrape à la fin."""
import math
from .cloneur_table import FLOWER, GRID, HELIX, LINE, RING, SPHERE, SPIRAL
from .fx_more import vector
from .fx_pieces import named
from .fx_plus import TAU, N, u, xy

GOLD = math.pi * (3 - math.sqrt(5))
BASE, TILT = "ak_cl_b", "ak_cl_t"                       # l'orientation donnée par la disposition ; les tours en X et Y de chaque copie
FACE = 2                                                # « Orienter les copies » : vers la caméra


def solid(opts):
    return bool(opts["espace"]) or opts["dispo"] in (SPHERE, HELIX)


def xyz(net, v):
    return [N(net, s) for s in net("ShaderNodeSeparateXYZ", {0: v}).outputs][:3]


def spin(net, *angles):
    """Des degrés → une rotation"""
    return net("FunctionNodeEulerToRotation", {0: net.xyz(*(a.v if isinstance(a, N) else a for a in angles))}).outputs[0]


def then(net, first, second):
    """Une rotation puis l'autre, comptée dans le repère de la première"""
    return net("FunctionNodeRotateRotation", {0: first, 1: second}, rotation_space="LOCAL").outputs[0]


def frame(net, main, up, main_axis, up_axis):
    return net("FunctionNodeAxesToRotation", {0: main, 1: up}, primary_axis=main_axis, secondary_axis=up_axis).outputs[0]


def me(net, thing):
    """L'emplacement, la rotation ou l'échelle du calque dans la compo"""
    return net("GeometryNodeObjectInfo", {0: net("GeometryNodeSelfObject").outputs[0]}, transform_space="ORIGINAL").outputs[thing]


def ratio(net):
    """Combien il manque à la profondeur du calque pour valoir sa largeur"""
    x, _y, z = xyz(net, me(net, "Scale"))
    return (abs(x) / abs(z).least(1e-6)).least(1e-6)


def even(net, p, way=1):
    """Un point du calque compté pareil dans les trois sens (way 1), ou une direction qui sort d'une surface (way -1)"""
    x, y, z = xyz(net, p)
    k = ratio(net)
    return net.xyz(x.v, y.v, (z / k if way == 1 else z * k).v)


# ---------------------------------------------------------------- les places
def ball(net, I, i, n):
    """Une sphère couverte régulièrement → (place, orientation)"""
    r, k = u(net, I, "Rayon"), (i + .5) / n
    y = 1 - 2 * k
    ring, a = (1 - y * y).least(0).root(), i * GOLD
    out = net.xyz((a.sin() * ring).v, y.v, (a.cos() * ring).v)
    return net.vec("MULTIPLY", out, net.xyz(r.v, r.v, r.v)), frame(net, out, (0, 1, 0), "Z", "Y")


def helix(net, I, i, n):
    """Une ou plusieurs hélices autour de la verticale, de haut en bas"""
    b = N(net, I["Brins"]).round().least(1)
    step, strand = ((i + 1e-3) / b).floor(), i % b
    t = step / (((n - 1e-3) / b).floor()).least(1)
    a = (t * N(net, I["Tours"]) + strand / b) * TAU
    out, r = net.xyz(a.sin().v, 0.0, a.cos().v), u(net, I, "Rayon")
    p = net.xyz((a.sin() * r).v, ((.5 - t) * u(net, I, "Hauteur de l'hélice")).v, (a.cos() * r).v)
    return p, frame(net, out, (0, 1, 0), "Z", "Y")


def layers_of(net, I, sort):
    """Combien d'épaisseurs : une grille devient un volume, des cercles un tube"""
    return N(net, I["Épaisseurs"]).round().least(1) if sort in (GRID, RING) else 1


def depth(net, I, i, n, sort, each):
    """La profondeur d'une copie d'une disposition à plat. each : combien de copies par épaisseur"""
    z = u(net, I, "Écart en profondeur")
    if sort in (GRID, RING):
        return (((i + 1e-3) / each).floor() - (layers_of(net, I, sort) - 1) * .5) * z * -1
    if sort == LINE:
        return (i - (n - 1) * .5) * z * -1
    if sort in (SPIRAL, FLOWER):                        # un cône, du cœur vers le bord
        return (i / (n - 1).least(1) - .5) * z * -1
    return N(net, 0.0)


# ---------------------------------------------------------------- chaque copie, puis l'ensemble
def tilt(net, I, draw, t, up, out):
    """Les sens des champs du calque : Z s'éloigne, Y et Z tournent comme une montre. → (ce qui s'ajoute à la profondeur, les tours en X et Y). t : le rang, up : la vague, out : ce qui reste à faire de l'arrivée"""
    far = draw(-1.0) * u(net, I, "Profondeur au hasard") - up * u(net, I, "Profondeur dans la vague")
    turn = []
    for axis in "XY":
        a = N(net, I[f"Rotation {axis} de chaque copie"]) + N(net, I[f"Rotation {axis} de la dernière"]) * t + draw(-1.0) * N(net, I["Rotation 3D au hasard"])
        if axis == "Y":
            a = a + up * N(net, I["Rotation Y dans la vague"])
        turn.append((a + out * N(net, I[f"Rotation {axis} avant"])).rad())
    return far, net.xyz(turn[0].v, (-turn[1]).v, 0.0)


def whole(net, I):
    """L'ensemble, tourné à la main et de lui-même"""
    x, y, z = (N(net, I[f"Tourner l'ensemble en {a}"]).rad() for a in "XYZ")
    s = N(net, net("GeometryNodeInputSceneTime").outputs["Seconds"]) * N(net, I["Tours par seconde de l'ensemble"]) * TAU
    return then(net, spin(net, x, 0.0, -z), spin(net, 0.0, -(y + s), 0.0))


def haze(net, I, pts, p):
    """Ce qu'il reste d'une copie posée en p : la plus proche de la caméra garde tout, la plus lointaine s'efface"""
    eye = net("GeometryNodeObjectInfo", {0: net("GeometryNodeInputActiveCamera").outputs[0]}, transform_space="RELATIVE").outputs["Location"]
    d = N(net, net.vec("DISTANCE", net("FunctionNodeRotateVector", {0: p, 1: whole(net, I)}).outputs[0], even(net, eye)))
    s = net("GeometryNodeAttributeStatistic", {0: pts, 2: d.v}, data_type="FLOAT", domain="POINT").outputs
    return 1 - (d - N(net, s["Min"])) / N(net, s["Range"]).least(1e-3) * N(net, I["Estomper au loin"]) * .01


def placed(net, I, d, facing):
    """→ (place, orientation) d'une copie, l'ensemble tourné"""
    x, y = xy(net, vector(net, TILT))
    own, all_ = spin(net, x, y, named(net, "ak_cl_a")), whole(net, I)
    d = net("FunctionNodeRotateVector", {0: d, 1: all_}).outputs[0]
    if facing:
        eye = net("GeometryNodeObjectInfo", {0: net("GeometryNodeInputActiveCamera").outputs[0]}, transform_space="ORIGINAL").outputs["Rotation"]
        return d, then(net, then(net, net("FunctionNodeInvertRotation", {0: me(net, "Rotation")}).outputs[0], eye), own)
    return d, then(net, then(net, all_, named(net, BASE, "QUATERNION")), own)


def stretch(net, k):
    return net("FunctionNodeCombineTransform", {"Scale": net.xyz(1.0, 1.0, k)}).outputs[0]
