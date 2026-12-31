"""Les flous fins d'une image : chaque échantillon lit l'image en beaucoup d'endroits bien répartis, au lieu d'un seul au hasard. Leur moyenne ne laisse presque plus de grain.
Les effets de couleur posés avant le flou sont calculés à chaque endroit lu : une découpe par la couleur fond avec le reste."""
import math
from . import fx_dedans, fx_dosage, fx_dosage_images, fx_edge, fx_pluie, fx_plus, fx_table_090, legeres
from .fx_alpha import alpha_step
from .fx_flou import fine
from .fx_noeuds import attr, instead, lookup
from .fx_pile import prop
from .fx_plus import N, rgb

TAPS = 32                                               # endroits lus par échantillon : une puissance de deux
KINDS = ("blur", "dblur", "rblur")
ELSEWHERE = {"mosaic", "tile", "disp", "choke", "rough", "shift", "croise", "craie"} | fx_table_090.VOISINS - {"secousse"} | fx_plus.UV | fx_dedans.IMAGE      # lisent l'image ailleurs, ou ce qui l'entoure : placés après un flou, ils doivent voir ses échantillons un par un
GOLD = math.pi * (3 - 5 ** .5)


def soft(o, i, kind, home):
    """Un flou en qualité fine"""
    return kind in KINDS and fine(o, i, home)


def wanted(fx, o):
    """fx : les effets actifs. → combien d'entre eux passent dans la lecture fine, jusqu'au dernier flou fin ; 0 : aucun flou fin ici"""
    good = [n for n, (i, kind, _on, home) in enumerate(fx) if kind == fx_pluie.KIND or soft(o, i, kind, home)]
    if not good or any(s[1] in ELSEWHERE for s in fx[good[0]:]) or any(s[1] == "shift" for s in fx):
        return 0
    return good[-1] + 1


def reach(net, kind, i, at, k, xi, size):
    """Le point où lire l'image pour ce flou. at : le point de départ ; k : le rang de cette lecture ; xi : deux nombres au hasard, les mêmes pour toutes"""
    a = lambda key: N(net, attr(net, prop(i, key)))
    w, h = size
    t = (k + xi[0]) / TAPS
    if kind == "blur":                                  # en cloche : autant de lectures dans chaque anneau, tournées d'un angle d'or
        far = N(net, net.math("SQRT", net.math("MULTIPLY", net.math("LOGARITHM", t.least(1e-6).v, math.e), -2.0))) * a("rayon") * .5
        turn = k * GOLD + xi[1] * 2 * math.pi
        go = net.xyz((far * N(net, net.math("COSINE", turn.v)) / w).v, (far * N(net, net.math("SINE", turn.v)) / h).v)
        return net.vec("ADD", at, go)
    r = t - .5
    if kind == "dblur":
        far, turn = r * a("rayon") * 2, net.math("RADIANS", a("angle").v)
        return net.vec("ADD", at, net.xyz((far * N(net, net.math("SINE", turn)) / w).v, (far * N(net, net.math("COSINE", turn)) / h).v))
    mid = net.xyz((a("x") / w + .5).v, (a("y") / h * -1 + .5).v)
    v = net.vec("MULTIPLY", net.vec("SUBTRACT", at, mid), (w, h, 0.0))
    v = net("ShaderNodeVectorRotate", {"Vector": v, "Angle": (r * N(net, net.math("RADIANS", a("rot").v))).v}, rotation_type="Z_AXIS").outputs[0]
    s = (r * a("zoom") * .01 + 1).v
    return net.vec("ADD", net.vec("DIVIDE", net.vec("MULTIPLY", v, net.xyz(s, s, 1.0)), (w, h, 1.0)), mid)


def apres(net, o, fx, i, x, y, w, h):
    """Où regarder l'eau d'une pluie quand un flou ou une mosaïque la suivent : un endroit au hasard dans le flou, un autre à chaque échantillon du rendu ; le centre du bloc pour la mosaïque.
    x, y : la place dans le calque, en pixels → la nouvelle place, et ce que la mosaïque y a ajouté"""
    bx = by = N(net, 0.0)
    uv = lambda a, b: net.xyz((a / w + .5).v, (b / h * -1 + .5).v)
    for j, kind, _on, home in reversed(fx[next(n for n, s in enumerate(fx) if s[0] == i) + 1:]):      # du dernier effet au premier : l'inverse de l'ordre où ils passent
        part = fx_dosage.du_calque(net, o, j, home)
        if kind not in KINDS + ("mosaic",) or kind == "mosaic" and part is not None:
            continue
        at = uv(x, y)
        if kind == "mosaic":
            many = [N(net, net.math("ROUND", attr(net, prop(j, k)))).least(1).v for k in "hv"]
            n = net.xyz(*many, 1.0)
            go = net.vec("DIVIDE", net.vec("ADD", net.vec("FLOOR", net.vec("MULTIPLY", at, n)), (.5, .5, 0)), n)
        else:
            a, b, c = rgb(net, net("ShaderNodeTexWhiteNoise", {0: net.xyz((x * 917).v, (y * 853).v, float(j))}, noise_dimensions="3D").outputs["Color"])
            go = reach(net, kind, j, at, a * TAPS, (N(net, 0.0), b), (w, h))
        d = net("ShaderNodeSeparateXYZ", {0: net.vec("SUBTRACT", go, at)}).outputs
        dx, dy = N(net, d[0]) * w, N(net, d[1]) * -h
        if part is not None:
            dx, dy = dx * c.under(part), dy * c.under(part)
        x, y = x + dx, y + dy
        if kind == "mosaic":
            bx, by = bx + dx, by + dy
    return x, y, bx, by


def shader(net, lues, o, fx, size, step, colors):
    """Remplace la couleur et la transparence de l'image par leur moyenne tout autour. lues : les lectures de l'image (fx_dosage_images) ; fx : les effets jusqu'au dernier flou fin ; size, step, colors : la taille de la compo, et de quoi calculer un effet de couleur"""
    node, some = lues.node, None
    if node.extension == "REPEAT":
        node.extension = "EXTEND"
    at = lookup(net, node)
    wh = [float(v or n) for v, n in zip(legeres.taille(node.image) if node.image else (0, 0), (1920, 1080))]
    window = net("ShaderNodeTexCoord").outputs["Window"]
    start, end = net("GeometryNodeRepeatInput", {"Iterations": TAPS}), net("GeometryNodeRepeatOutput")
    start.pair_with_output(end)
    end.repeat_items.new("VECTOR", "Couleur")
    end.repeat_items.new("FLOAT", "Transparence")
    start.inputs["Couleur"].default_value, start.inputs["Transparence"].default_value = (0, 0, 0), 0.0
    k = N(net, start.outputs["Iteration"])
    if len(lues.L) > 1 or any(fx_dosage.on(o, s[0]) for s in fx):
        some = [N(net, q) for q in net("ShaderNodeSeparateColor", {0: net("ShaderNodeTexWhiteNoise", {0: net.vec("MULTIPLY", window, (5231.0, 8513.0, 1.0))}, noise_dimensions="3D").outputs["Color"]}).outputs]
    left = None
    if len(lues.L) > 1:
        at, left = lues.tire((k * .6180339887 + some[2]).fract())
    good = [s for s in fx if s[1] == fx_pluie.KIND or soft(o, s[0], s[1], s[3])]
    for n, (i, kind, _on, home) in enumerate(good):
        xi = net("ShaderNodeSeparateColor", {0: net("ShaderNodeTexWhiteNoise", {0: net.vec("MULTIPLY", window, (7919.0 - 838 * n, 6271.0 + 948 * n, 1.0))}, noise_dimensions="3D").outputs["Color"]}).outputs
        rank = k * (1, 11, 19, 27)[n % 4] % TAPS if n else k      # deux flous ne lisent pas dans le même ordre, sinon ils avanceraient ensemble
        xi = N(net, xi[0]), N(net, xi[1])
        if kind == fx_pluie.KIND:
            far = fx_pluie.ailleurs(net, node, i, home, at, ((rank + xi[0]) / TAPS, (rank * GOLD / fx_plus.TAU + xi[1]).fract()))
        else:
            far = reach(net, kind, i, at, rank, xi, wh)
        at = fx_dosage_images.fin(net, o, i, home, k, some[n % 2], at, far) if some else far
    t = fx_edge.tap(net, o, node, at)
    color, alpha = t.outputs["Color"], N(net, t.outputs["Alpha"])
    alpha = alpha if left is None else alpha * left
    for i, kind, _on, home in fx:
        part, old, hole = fx_dosage.du_calque(net, o, i, home), color, []
        if kind in fx_edge.KEYED:
            hole = [alpha_step(net, kind, i, color, True, home, size, home or o)]
        if kind in colors | fx_edge.KEYED:
            color = step(net, kind, i, color, home, size, home or o)
        if part is not None and kind in colors | fx_edge.KEYED:
            color, hole = fx_dosage.melange(net, part, old, color, hole)
        for h in hole:
            alpha = alpha * N(net, h)
    net.put(end.inputs["Couleur"], net.vec("ADD", start.outputs["Couleur"], net.vec("MULTIPLY", color, net.xyz(alpha.v, alpha.v, alpha.v))))
    net.put(end.inputs["Transparence"], (N(net, start.outputs["Transparence"]) + alpha).v)
    whole = N(net, end.outputs["Transparence"])
    low = whole.least(1e-5).v
    instead(net, node, net.vec("DIVIDE", end.outputs["Couleur"], net.xyz(low, low, low)), (whole / TAPS).v)
