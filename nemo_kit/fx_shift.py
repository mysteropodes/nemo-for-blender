"""Décalage temporel : chaque endroit d'une vidéo montre un autre moment, selon la lumière d'une carte.
La matière lit la même vidéo à plusieurs instants et passe de l'un à l'autre ; tout est natif."""
from types import SimpleNamespace
import bpy
from .fx_noeuds import able
from .fx_pile import prop
from .fx_plus import N, xy
from . import reperes

KEY, NODE = "ak_decale", "AK_fx_cache_moment"
COUNTS = (8, 16, 24)
EEVEE = 12                                              # les images que Blender garde pour lui dans une matière


def moments(o, i, nt):
    """Combien de moments lire : ce que dit Finesse, sans dépasser ce que la carte graphique peut lire à la fois (32 images sous OpenGL, 64 sur Mac). Au-delà, la matière sortirait rose"""
    n = COUNTS[int(o.get(prop(i, "paliers"), 1))]
    try:
        import gpu
        most = gpu.capabilities.max_textures_frag_get()
    except (SystemError, RuntimeError):                 # sans fenêtre, Blender ne le sait pas toujours
        return n
    return max(2, min(n, most - EEVEE - len({x.image for x in nt.nodes if x.type == "TEX_IMAGE" and x.image})))


def twin(img, k):
    """La même vidéo, ouverte une fois de plus : Blender ne sait montrer qu'un moment à la fois d'une même vidéo"""
    if k == 0:
        return img
    who = f"{img.name}|{k}"
    j = next((i for i in bpy.data.images if i.get(KEY) == who and i.filepath == img.filepath), None)
    if j is None:
        j = img.copy()
        j[KEY] = who
    return j


def wire(o, scene, node=None):
    """Règle le moment lu par chacun ; à refaire quand le départ ou le temps de la vidéo change"""
    from . import temps_video
    for s in o.material_slots:
        nt = s.material.node_tree if s.material else None
        for n in [n for n in nt.nodes if n.name.startswith(NODE)] if nt else ():
            i, j, k = n[KEY]
            if node is not None:
                n.image = twin(node.image, j + 1)
            temps_video.wire(scene, o, n)
            at = n.image_user.path_from_id("frame_offset")
            d = next(c for c in nt.animation_data.drivers if c.data_path == at).driver
            v = d.variables.new()
            v.name = "m"
            v.targets[0].id, v.targets[0].data_path = o, f'["{prop(i, "maxi")}"]'
            d.expression = d.expression.replace("max(floor(", f"max(floor(m*s*{2.0 * j / (k - 1) - 1.0:.5f}+.5)+floor(", 1)


def level(net, o, i):
    """De 0 à 1 : la lumière de la carte ; sans carte, du haut vers le bas du calque"""
    from .fx_noeuds import image_node
    from .mattes_image import gradient, read_image
    x = o.get(prop(i, "carte"))
    if isinstance(x, bpy.types.Object) and x != o and (image_node(x) or gradient(x)):
        return N(net, read_image(net, SimpleNamespace(obj=x, mode="LUMA")))
    return 1 - xy(net, net("ShaderNodeTexCoord").outputs["Generated"])[1]


def shader(net, node, i, o):
    """La couleur et la transparence du calque deviennent celles d'autres moments"""
    from .fx_noeuds import attr, chained, lookup
    if not able(o):
        return
    f = level(net, o, i).least(0).most(1)
    nt, count = net.tree, moments(o, i, net.tree)
    f = (f + (1 - f * 2) * N(net, attr(net, prop(i, "inverse"))).over(.5)) * (count - 1)
    at, color, alpha = lookup(net, node), [N(net, 0.0)] * 3, N(net, 0.0)
    for j in range(count):
        t = net("ShaderNodeTexImage", {0: at}, image=twin(node.image, j + 1), extension=node.extension, interpolation=node.interpolation)
        t.name = f"{NODE} {i} {j}"
        t[KEY] = [i, j, count]
        for k in ("frame_duration", "frame_start", "frame_offset", "use_auto_refresh", "use_cyclic"):
            setattr(t.image_user, k, getattr(node.image_user, k))
        w = (1 - abs(f - j)).least(0)
        c = net("ShaderNodeSeparateColor", {0: t.outputs["Color"]}).outputs
        color = [a + N(net, b) * w for a, b in zip(color, c)]
        alpha = alpha + N(net, t.outputs["Alpha"]) * w
    new = net("ShaderNodeCombineColor", dict(enumerate(v.v for v in color))).outputs[0]
    for s, v in ((node.outputs["Color"], new), (node.outputs["Alpha"], alpha.v)):
        to = [l.to_socket for l in s.links]
        if s.name == "Color":
            m = chained(net("ShaderNodeMix", {0: 1.0, 6: s, 7: v}, data_type="RGBA"), 6)
            out = m.outputs[2]
        else:
            m = chained(net("ShaderNodeMix", {0: 1.0, 2: s, 3: v}, data_type="FLOAT"), 2)
            out = m.outputs[0]
        m["ak_rend"] = 1
        for q in to:
            nt.links.new(out, q)
    s = bpy.context.scene if o.name in bpy.context.scene.objects else next(iter(reperes.scenes(o)), bpy.context.scene)
    wire(o, s)


def sweep():
    """Les vidéos ouvertes en plus ne restent pas dans le projet quand l'effet est retiré"""
    for i in [i for i in bpy.data.images if KEY in i and i.users == 0]:
        bpy.data.images.remove(i)
