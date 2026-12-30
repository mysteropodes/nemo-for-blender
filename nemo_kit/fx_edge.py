"""Rétrécir ou élargir ce qu'on voit d'un calque : son bord recule ou avance, sa couleur suit.
Une image lit sa transparence tout autour de chaque point ; un calque d'effets mesure la distance au bord ; un tracé se décale (fx_path.py)."""
import math
from . import legeres
from .fx_pile import prop
from .fx_plus import N
from .media_noeuds import lue
from .reperes import scenes

TAPS = 16                                               # points lus sur le cercle, puis la moitié à mi-rayon : un trait fin n'y échappe pas
KEYED = {"key", "luma", "sansnoir"}                                 # effets qui creusent l'image avant celui-ci


def noeud(net, o, node, at):
    """Un nœud de plus sur l'image du calque, qui lit ailleurs ; une vidéo, au même moment"""
    n = net("ShaderNodeTexImage", {0: at}, image=node.image, extension=node.extension, interpolation=node.interpolation)
    n.name = "AK_fx_cache_soi"
    if node.image and node.image.source in {"MOVIE", "SEQUENCE"}:
        import bpy
        from . import temps_video
        s = bpy.context.scene if o.name in bpy.context.scene.objects else next(iter(scenes(o)), bpy.context.scene)
        for k in ("frame_duration", "frame_start", "frame_offset", "use_auto_refresh", "use_cyclic"):
            setattr(n.image_user, k, getattr(node.image_user, k))
        temps_video.adopt(o, s)
        temps_video.wire(s, o, n)
    return n


def tap(net, o, node, at):
    """L'image du calque, lue ailleurs"""
    return lue(net, noeud(net, o, node, at))


def image(net, node, i, o, before):
    """→ ce qui reste visible. before : [(numéro, sorte, dossier)], ce qui a déjà creusé l'image"""
    from .fx_alpha import alpha_step
    from .fx_noeuds import attr, chained, lookup
    if node.image is None:
        return None
    old = lookup(net, node)
    w, h = (float(v or n) for v, n in zip(legeres.taille(node.image), (1920, 1080)))
    a = lambda k: N(net, attr(net, prop(i, k)))
    noise = N(net, net("ShaderNodeTexWhiteNoise", {0: net.vec("MULTIPLY", net("ShaderNodeTexCoord").outputs["Window"], (4787.0, 9029.0, 1.0))}, noise_dimensions="3D").outputs["Value"])
    r = a("quantite") + (noise - .5) * a("doux")        # chaque échantillon a son rayon : leur moyenne fait le bord doux
    size = abs(r).v

    def alpha(at):
        t = tap(net, o, node, at)
        v = N(net, t.outputs["Alpha"])
        for n, kind, home in before:
            v = v * N(net, alpha_step(net, kind, n, t.outputs["Color"], True, home, (1, 1), home or o))
        return v
    here = alpha(old)
    low = high = here
    sx = sy = weight = N(net, 0.0)
    for count, k in ((TAPS, 1.0), (TAPS // 2, .5)):
        for n in range(count):
            t = (n + (.5 if k < 1 else 0)) * 2 * math.pi / count
            x, y = k * math.cos(t), k * math.sin(t)
            v = alpha(net.vec("ADD", old, net.vec("MULTIPLY", (x / w, y / h, 0.0), net.xyz(size, size))))
            low, high = low.most(v), high.least(v)
            sx, sy, weight = sx + v * x, sy + v * y, weight + v
    grow = r.under(0)
    # hors de l'image, la couleur vient du bord le plus proche : on lit vers le milieu de ce qui est plein
    pull = (1 - here) * grow * abs(r) / weight.least(.01)
    last = chained(net("ShaderNodeVectorMath", {0: old, 1: net.xyz((sx * pull / w).v, (sy * pull / h).v)}, operation="ADD"), 0)
    net.put(node.inputs[0], last.outputs[0])
    out = low + grow * (high - low)
    # la transparence d'origine est déjà comptée ailleurs : on la rend, on met la nouvelle
    return (out / here.least(.004) * (1 - grow) + out * grow).most(1).v


def ground(net, scene, apart):
    """→ (couleur du fond de la compo, 1 s'il est peint dans l'image). Un fond peint n'est pas un calque : il ne compte pas dans la silhouette"""
    c, on = net("CompositorNodeCombineColor"), net("ShaderNodeValue")
    c.inputs[3].default_value = 1.0
    on.outputs[0].default_value = 0.0
    nt = scene.world.node_tree if scene.world else None
    b = next((n for n in nt.nodes if n.type == "BACKGROUND"), None) if nt else None
    if b is None or apart:
        return c.outputs[0], on.outputs[0]

    def drive(s, kind, ident, path, expr=None):
        d = s.driver_add("default_value").driver
        d.type = "SCRIPTED" if expr else "SUM"
        v = d.variables.new()
        v.name = "v"
        v.targets[0].id_type = kind
        v.targets[0].id, v.targets[0].data_path = ident, path
        if expr:
            d.expression = expr
    for k in range(3):
        drive(c.inputs[k], "WORLD", scene.world, f'node_tree.nodes["{b.name}"].inputs[0].default_value[{k}]')
    drive(on.outputs[0], "SCENE", scene, "render.film_transparent", "1-v")
    return c.outputs[0], on.outputs[0]


def step(net, img, v, size, scene):
    """Calque d'effets : tout ce qui est dessous, d'un seul tenant. La fusion des bords soude les formes voisines"""
    n = lambda k: N(net, size(v(k)))
    q, soft, melt = n("quantite"), n("doux").least(0), n("fusion").least(0)
    back, painted = ground(net, scene, getattr(net, "apart", False))
    split = lambda c: [N(net, x) for x in net("CompositorNodeSeparateColor", {0: c}).outputs][:4]
    c, b = split(img), split(back)
    off = abs(c[0] - b[0]).least(abs(c[1] - b[1])).least(abs(c[2] - b[2]))
    a = c[3] * (1 - off.under(.004) * N(net, painted))

    def deep(m):                                        # distance au bord, en pixels, comptée vers l'intérieur
        m = (m - .5).over(0)
        part = N(net, net("CompositorNodeLevels", {0: m.v}).outputs["Mean"])      # rien, ou tout : il n'y a pas de bord à mesurer
        none, full = part.under(1e-8), part.over(1 - 1e-7)
        return N(net, net("CompositorNodeMaskToSDF", {0: m.v}).outputs[0]) * (none + full - 1) + (full - none) * 4000
    blur = lambda x, r: N(net, net("CompositorNodeBlur", {"Image": x.v, "Size": net.xyz(r, r)}).outputs[0])
    raw = deep(a)
    # fusion : on élargit de tant de pixels, puis on revient d'autant. Ce qui s'est touché reste soudé, le reste retrouve sa place
    near = deep(raw.over(melt * -1)) - melt
    d = blur((raw + (near - raw) * melt.over(.01)).most(4000).least(-4000), 1.0) - q      # la marche d'escalier du masque s'adoucit
    half = soft * .5 + .5
    new = d.span(half * -1, half)
    # la couleur du dehors vient du bord le plus proche, sans le dernier pixel, déjà mêlé au fond
    reach = (half - q).least(0) + melt
    flat = net("CompositorNodePremulKey", {"Image": img, "Type": "To Straight"}).outputs[0]
    cut = net("CompositorNodeSetAlpha", {"Image": flat, "Alpha": raw.over(1.5).v, "Type": "Apply Mask"}).outputs[0]
    fill = net("CompositorNodeInpaint", {"Image": cut, "Size": (reach + 3).v}).outputs[0]
    whole = lambda x: net("CompositorNodeSetAlpha", {"Image": x, "Alpha": 1.0, "Type": "Replace Alpha"}).outputs[0]
    fill = net.mix((reach.over(.6) * raw.under(1.5)).v, whole(flat), whole(fill))
    out = net("CompositorNodeSetAlpha", {"Image": fill, "Alpha": new.v, "Type": "Apply Mask"}).outputs[0]
    under = net("CompositorNodeSetAlpha", {"Image": back, "Alpha": painted, "Type": "Apply Mask"}).outputs[0]
    out = net("CompositorNodeAlphaOver", {"Background": under, "Foreground": out}).outputs[0]
    return net.mix((abs(q) + soft + melt).most(1).v, img, out)
