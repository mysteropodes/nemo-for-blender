"""Les modes de fusion d'After, dans la vue : l'écran posé devant la caméra, et la petite scène à part de chaque calque d'effets"""
import bpy
from . import curves, fx_comp
from .comp import drop_scene
from .dossier import LOW
from .film_marques import shots
from .fusion_ordre import ASIDE, EXACT, NAME, PLAN, SCREEN, TURN, kinds
from .net import Net


def _find(scene):
    return next((o for o in scene.objects if o is not None and SCREEN in o), None)


def _picture(o):
    return next(n.image for n in o.active_material.node_tree.nodes if n.type == "TEX_IMAGE")


def _fit(scene):
    """Distance de l'écran, son centre et sa demi-taille quand la focale (ou l'échelle) de la caméra vaut 1"""
    d = scene.camera.data
    z, L = d.clip_start * 1.2, [v * d.clip_start * 1.2 / -v.z if d.type != "ORTHO" else v for v in d.view_frame(scene=scene)]
    x, y, k = [v.x for v in L], [v.y for v in L], 1 / d.ortho_scale if d.type == "ORTHO" else d.lens
    return [z, (min(x) + max(x)) / 2, (min(y) + max(y)) / 2, (max(x) - min(x)) * .501 * k, (max(y) - min(y)) * .501 * k, float(d.type == "ORTHO")]


def _ready(scene, o, size):
    """L'écran est-il déjà en place ? Sinon c'est un minuteur qui s'en charge : on ne crée ni ne change rien pendant que Blender calcule la scène"""
    return o is not None and not o.hide_viewport and o.parent == scene.camera and o.active_material.get(PLAN) and EXACT in scene and tuple(_picture(o).size) == size and all(abs(a - b) < 1e-5 * max(1, abs(b)) for a, b in zip(o[SCREEN], _fit(scene)))


# Les effets d'un calque, dans la vue : une petite scène à part (un plan qui montre l'image, l'arbre du calque), dessinée par le compositeur de la vue. Rien n'est écrit dans la copie de travail de la compo.
def _aside(o):
    return next((s for s in bpy.data.scenes if s.get(ASIDE) == o), None)


def _asides(scene, size, fx):
    """Minuteur : une scène d'effets par calque qui coupe la pile, à jour"""
    zoom = size[0] / scene.render.resolution_x
    away = shots(scene)                                 # une compo filmée a les siennes (film_pile.py)
    for s in [s for s in bpy.data.scenes if ASIDE in s and s[ASIDE] not in fx and (s[ASIDE] is None or s[ASIDE].name in scene.objects and s[ASIDE] not in away)]:
        _drop(s)
    for o in fx:
        s = _aside(o)
        if s is None:
            s = bpy.data.scenes.new(NAME + " " + o.name)
            s[ASIDE], s.world, s.view_settings.view_transform = o, None, "Standard"
            s.render.film_transparent, s.render.use_compositing, s.render.filter_size, s.eevee.taa_samples = True, True, 0.0, 1
            me = bpy.data.meshes.new(NAME)
            me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
            q = bpy.data.objects.new(NAME, me)
            me.materials.append(_shown(lambda net: net.vec("MULTIPLY_ADD", net("ShaderNodeTexCoord").outputs["Object"], (.5, .5, 0), (.5, .5, 0))))
            s.collection.objects.link(q)
            s.compositing_node_group = bpy.data.node_groups.new(NAME, "CompositorNodeTree")
            s.compositing_node_group.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        g, img = s.compositing_node_group, _picture(s.collection.objects[0])
        if tuple(img.size) != size:
            img.scale(*size)
            s.render.resolution_x, s.render.resolution_y = size
        if s.get(TURN) != _turn(o):
            if g.animation_data:
                g.animation_data_clear()
            g.nodes.clear()
            net = Net(g)
            rl = net("CompositorNodeRLayers")
            rl.scene = s
            px = net("ShaderNodeValue")
            px.name = "ak_zoom"
            net("NodeGroupOutput", {0: fx_comp.layer(net, o, kinds(o), rl.outputs["Image"], scene, True, px.outputs[0])})
            s[TURN] = _turn(o)
        if abs(g.nodes["ak_zoom"].outputs[0].default_value - zoom) > 1e-6:
            g.nodes["ak_zoom"].outputs[0].default_value = zoom
    _follow(scene)


def _turn(o):
    return f"{fx_comp.turn} {o.get('ak_fx')} {curves.mark(o)}"


def _drop(s):
    for q in list(s.collection.objects):
        me, m = q.data, q.active_material
        img = _picture(q)
        bpy.data.objects.remove(q)
        bpy.data.meshes.remove(me)
        bpy.data.materials.remove(m)
        bpy.data.images.remove(img)
    g = s.compositing_node_group
    drop_scene(s)
    if g and not g.users:
        bpy.data.node_groups.remove(g)


def _follow(scene):
    """Les scènes d'effets lisent les réglages du calque à la même image que la compo"""
    for s in bpy.data.scenes:
        if ASIDE in s:
            if s.frame_current != scene.frame_current:
                s.frame_current = scene.frame_current
            s.view_layers[0].update()


def _shown(uv):
    """La matière qui montre une image telle quelle, trous compris"""
    m = bpy.data.materials.new(NAME)
    m.surface_render_method = "BLENDED"
    m.node_tree.nodes.clear()
    net = Net(m.node_tree)
    t = net("ShaderNodeTexImage", {0: uv(net)}, interpolation="Closest", extension="EXTEND")
    t.image = bpy.data.images.new(NAME, 8, 8, alpha=True, float_buffer=True)
    t.image.colorspace_settings.name, t.image.alpha_mode = "Linear Rec.709", "PREMUL"
    x = net("ShaderNodeMixShader", {0: t.outputs[1], 1: net("ShaderNodeHoldout").outputs[0], 2: net("ShaderNodeEmission", {0: t.outputs[0]}).outputs[0]})
    net("ShaderNodeOutputMaterial", {0: x.outputs[0]})
    return m


def _sur_plan(net):
    """L'écran couvre le cadre et le suit, même dans une vue tournée ou en miroir : sa place dans l'image se lit sur lui"""
    return net.vec("MULTIPLY_ADD", net("ShaderNodeTexCoord").outputs["Object"], (.501, .501, 0), (.5, .5, 0))


def _set(o, size):
    s = _aside(o)
    return s is not None and s.get(TURN) == _turn(o) and tuple(_picture(s.collection.objects[0]).size) == size


def _screen(scene, size):
    """L'écran devant la caméra : un plan qui montre l'image fondue"""
    o = _find(scene)
    if o is None:
        me = bpy.data.meshes.new(NAME)
        me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
        o = bpy.data.objects.new(NAME, me)
        o[SCREEN], o[LOW] = [0.0] * 6, 1
        o.hide_render = o.hide_select = o.show_in_front = True
        me.materials.append(_shown(_sur_plan))
        me.materials[0][PLAN] = True
        scene.collection.objects.link(o)
    if not o.active_material.get(PLAN):                 # un projet d'avant la 0.8.5 : cet écran-là restait droit dans une vue tournée
        old, img = o.active_material, _picture(o)
        o.data.materials[0] = _shown(_sur_plan)
        o.active_material[PLAN] = True
        bpy.data.materials.remove(old)
        bpy.data.images.remove(img)
    if EXACT not in scene:
        scene[EXACT] = 0.0
    if o.parent != scene.camera:
        o.parent = scene.camera
    if list(o[SCREEN]) != _fit(scene):
        o[SCREEN] = f = _fit(scene)
        o.location = f[1], f[2], -f[0]
        for i in (0, 1):                                # la focale peut être animée : l'écran la suit seul
            o.driver_remove("scale", i)
            d = o.driver_add("scale", i).driver
            v = d.variables.new()
            v.name, v.type = "v", "SINGLE_PROP"
            v.targets[0].id_type, v.targets[0].id, v.targets[0].data_path = "CAMERA", scene.camera.data, "ortho_scale" if f[5] else "lens"
            d.expression = f"{f[3 + i]:.9g}{'*' if f[5] else '/'}v"
    if tuple(_picture(o).size) != size:
        _picture(o).scale(*size)
    if o.hide_viewport:
        o.hide_viewport = False
    return o
