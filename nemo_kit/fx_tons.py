"""Couleurs et lumières arrivées avec la 0.8.2 : verre coloré, équilibre des couleurs, ondes en anneaux, reflets d'eau, mélange avec un autre calque.
Comme dans fx_plus.py, une formule sert à la matière d'un calque et au composite d'un calque d'effets."""
import math
from . import fx_plus
from .fx_plus import N, dist, lum, rgb, seen, times, turned


def clock(net):
    """L'heure de la compo, en secondes, dans les nœuds où l'on se trouve"""
    kind = net.tree.bl_idname
    if kind != "ShaderNodeTree":
        return N(net, net("CompositorNodeSceneTime" if kind == "CompositorNodeTree" else "GeometryNodeInputSceneTime").outputs["Seconds"])
    f = net("ShaderNodeValue")
    d = f.outputs[0].driver_add("default_value").driver
    d.type = "SCRIPTED"
    for name, path in (("f", "render.fps"), ("b", "render.fps_base")):      # la cadence de la compo qui s'affiche, sans la nommer : une copie de la compo garde la sienne
        v = d.variables.new()
        v.name, v.type = name, "CONTEXT_PROP"
        v.targets[0].context_property, v.targets[0].data_path = "ACTIVE_SCENE", path
    d.expression = "frame*b/f"
    return N(net, f.outputs[0])


def turns(net, v):
    """Combien de tours l'effet a faits : sa vitesse, et ce qu'ajoute son évolution (360 = un tour)"""
    return clock(net) * v("vitesse") * .01 + v("evolution") / 360


def kept(net, c, old, k):
    """La couleur c, avec la lumière de old"""
    y = lambda q: N(net, net.vec("DOT_PRODUCT", q, (.299, .587, .114)))
    d = (y(old) - y(c)) * k
    return net.vec("MAXIMUM", net.vec("ADD", c, fx_plus.grey(net, d)), (0, 0, 0))


def photo(net, src, v, col):
    c = net.vec("MAXIMUM", seen(net, net.vec("MAXIMUM", src, (0, 0, 0))), (0, 0, 0))
    glass = net.mix((v("densite") * .01).v, (1, 1, 1, 1), seen(net, col("couleur")))
    return seen(net, kept(net, net.vec("MULTIPLY", c, glass), c, v("garde") * .01), True)


def balance(net, src, v, col):
    c = net.vec("MAXIMUM", seen(net, net.vec("MAXIMUM", src, (0, 0, 0))), (0, 0, 0))
    y = lum(net, src).most(1)
    dark, bright = 1 - y.span(0, .62, True), y.span(.38, 1, True)
    parts = {"s": dark, "m": (1 - abs(y - .5) * 2).least(0) ** .7, "c": bright}      # chaque ton déborde un peu sur le suivant : aucun palier
    add = [sum((v(z + k) * w for z, w in parts.items()), N(net, 0.0)) * .0032 for k in "rvb"]
    out = net.vec("MAXIMUM", net.vec("ADD", c, net.xyz(*(q.v for q in add))), (0, 0, 0))
    return seen(net, kept(net, out, c, v("garde") * .01), True)


def ondes(net, src, v, col, x, y, opt):
    X, Y = x - v("x"), y - v("y")
    d = dist(X, Y)
    if opt.get("forme"):                                         # distance à un polygone : ses côtés avancent à la même vitesse
        X, Y = turned(X, Y, -v("rot").rad())
        half = math.pi / v("cotes").round().least(3)
        f = (X.op("ARCTAN2", -Y) + half) % (half * 2) - half
        d = d * (abs(f) - half).cos()
    far, gap = v("portee").least(1), v("ecart").least(1)
    back = d / gap - turns(net, v)
    off = abs(back - back.round()) * gap                # distance à l'onde la plus proche
    t = (d / far).most(1)
    wide = (v("largeur") + (v("fin") - v("largeur")) * t).least(0) * .5
    on = (1 - off.span(wide - .6, wide + .6)) * wide.over(.01) * (1 - t.span(.35, 1, True)) * d.span(0, gap * .4, True)
    return net.mix((on * v("opacite") * .01).v, src, col("couleur"))


def caustic(net, src, v, col, x, y, _opt):
    """Des filets de lumière : les murs de cellules qui bougent, tordus par un bruit ; deux filets se croisent, l'un plus fin que l'autre"""
    s, t = v("taille").least(1), turns(net, v)
    p, q = x / s, y / s

    def bent(k, z, much):
        n = net("ShaderNodeTexNoise", {"Vector": net.xyz((p * k).v, (q * k).v, z.v), "Scale": 1.0, "Detail": 1.0}, noise_dimensions="3D").outputs["Color"]
        a, b, c = rgb(net, n)
        return p + (a - .5) * much, q + (b - .5) * much, c
    sharp = 1 + v("finesse") * .05

    def veil(k, turn, z, z2):
        a, b, glow = bent(1.3, z2, 1.1)
        a, b = a * math.cos(turn) - b * math.sin(turn), a * math.sin(turn) + b * math.cos(turn)
        d = N(net, net("ShaderNodeTexVoronoi", {"Vector": net.xyz((a * k).v, (b * k).v, z.v), "Scale": 1.0}, voronoi_dimensions="3D", feature="DISTANCE_TO_EDGE").outputs["Distance"])
        wall = 1 / (1 + (d * (sharp * 5)) ** 1.5)       # un trait clair, et sa lueur qui s'étale
        return wall * (.35 + glow * 1.3)
    one, two = veil(1.0, 0.0, t * .3, t * .21), veil(1.7, 1.1, t * -.26 + 7.3, t * .17 + 3.1)
    k = one * two * 1.6 + one ** 1.6 * .75 + two ** 2 * .3
    return net.vec("ADD", src, times(net, net.mix((k * .8 - .2).least(0).most(1).v, col("couleur"), (1, 1, 1, 1)), k * v("force") * .006))


def couche(net, i, src, owner, a):
    """Un autre calque, posé là où il est dans la compo, fondu dans celui-ci"""
    from .aplats import color_source
    from .fx_noeuds import image_node
    from .fx_pile import prop
    from .fx_table_plus import MODES
    from .mattes_image import image_at
    x = owner.get(prop(fx_plus.rank(owner, i, "mode"), "carte")) if owner else None
    if x is None or x == owner or not hasattr(x, "material_slots"):
        return src
    if image_node(x):
        t = image_at(net, x)
        color, k = t.outputs["Color"], N(net, t.outputs["Alpha"])
    else:
        n = color_source(x)
        if n is None or n.type != "RGB":
            return src
        color, k = flat(net, x, n), N(net, 1.0)
    mode = MODES[fx_plus.opts(owner, i, "couche")["mode"]][1]
    k = (k * N(net, a("opacite")) * .01).v
    top = net.vec("MINIMUM", net.vec("MAXIMUM", seen(net, net.vec("MAXIMUM", src, (0, 0, 0))), (0, 0, 0)), (1, 1, 1))
    out = net.mix(k, top, seen(net, color), mode)       # comme à l'écran : le mode donne la même chose que celui d'un calque
    return seen(net, net.vec("MINIMUM", net.vec("MAXIMUM", out, (0, 0, 0)), (1, 1, 1)), True)


def flat(net, x, n):
    """Couleur unie d'un calque, suivie même animée"""
    tree = n.id_data
    owner = next((s.material for s in x.material_slots if s.material and s.material.node_tree == tree), None)
    c = []
    for j in range(3):
        v = net("ShaderNodeValue")
        d = v.outputs[0].driver_add("default_value").driver
        d.type = "SUM"
        k = d.variables.new()
        k.targets[0].id_type, k.targets[0].id = "MATERIAL", owner
        k.targets[0].data_path = f'node_tree.nodes["{n.name}"].outputs[0].default_value[{j}]'
        c.append(v.outputs[0])
    return net.xyz(*c)


fx_plus.TONES.update(photo=photo, balance=balance)
fx_plus.LIGHTS.update(ondes=ondes, caustic=caustic)
